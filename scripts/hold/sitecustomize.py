"""Hold Supabase writes until Oliver says everything is finished (Oliver, 5 Dec 2026).

Loaded automatically by every Python step in the workflows (PYTHONPATH=scripts/hold). While data/supabase-hold.json
says {"hold": true}, any request to the Supabase REST API that is not a read (POST, PATCH, PUT, DELETE, and RPC calls)
is NOT sent. It is written to data/supabase-queue/<run>.jsonl instead, and the script gets a harmless empty reply so it
carries on. Reads (GET/HEAD) go through as normal. The queue is committed to GitHub when the script ends.

Send everything later with: python3 scripts/flush_supabase_queue.py (workflow: flush-supabase-queue.yml), which replays
the queue in order and then empties it. Set "hold": false in data/supabase-hold.json to switch holding off.
"""
from __future__ import annotations

import atexit
import io
import json
import os
import subprocess
import time
import urllib.request
import urllib.response
from email.message import Message
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
_CFG = ROOT / "data" / "supabase-hold.json"
_QDIR = ROOT / "data" / "supabase-queue"


def _holding() -> bool:
    if os.environ.get("SUPABASE_FLUSHING") == "1":
        return False
    try:
        return bool(json.loads(_CFG.read_text(encoding="utf-8")).get("hold"))
    except Exception:
        return False


_orig_open = urllib.request.OpenerDirector.open
_queued = 0
_qfile = _QDIR / f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}-{os.environ.get('GITHUB_RUN_ID', 'local')}-{os.getpid()}.jsonl"


def _is_supabase_write(req) -> bool:
    base = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    url = req.full_url if hasattr(req, "full_url") else str(req)
    if not base or not url.startswith(base):
        return False
    method = req.get_method() if hasattr(req, "get_method") else "GET"
    return method not in ("GET", "HEAD", "OPTIONS")


def _open(self, fullurl, data=None, timeout=None, *a, **kw):  # noqa: ANN001
    req = fullurl if isinstance(fullurl, urllib.request.Request) else urllib.request.Request(fullurl, data=data)
    if data is not None and isinstance(fullurl, urllib.request.Request):
        req.data = data
    if _holding() and _is_supabase_write(req):
        global _queued
        base = os.environ["SUPABASE_URL"].rstrip("/")
        body = req.data
        if isinstance(body, bytes):
            body = body.decode("utf-8", "replace")
        headers = {k: v for k, v in req.header_items() if k.lower() not in ("apikey", "authorization")}
        _QDIR.mkdir(parents=True, exist_ok=True)
        with _qfile.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "method": req.get_method(),
                                "path": req.full_url[len(base):], "headers": headers, "body": body,
                                "workflow": os.environ.get("GITHUB_WORKFLOW", "local")}, ensure_ascii=False) + "\n")
        _queued += 1
        # reply as if it worked: echo the rows for "return=representation", otherwise empty
        reply = b""
        if "return=representation" in json.dumps(headers).lower() and isinstance(body, str):
            reply = body.encode("utf-8") if body.lstrip().startswith("[") else ("[" + body + "]").encode("utf-8")
        msg = Message()
        msg["Content-Type"] = "application/json"
        resp = urllib.response.addinfourl(io.BytesIO(reply), msg, req.full_url, 201 if reply else 204)
        return resp
    return _orig_open(self, fullurl, data, timeout, *a, **kw) if timeout is not None else _orig_open(self, fullurl, data, *a, **kw)


urllib.request.OpenerDirector.open = _open
# urlopen() keeps a module-level opener; make sure it is a normal OpenerDirector so the patch applies
urllib.request._opener = None


@atexit.register
def _commit_queue() -> None:
    if not _queued or not os.environ.get("GITHUB_ACTIONS"):
        if _queued:
            print(f"[supabase-hold] {_queued} database write(s) held in {_qfile.relative_to(ROOT)}")
        return
    print(f"[supabase-hold] {_queued} database write(s) held, saving to GitHub ({_qfile.name})")
    try:
        run = lambda *c: subprocess.run(c, cwd=ROOT, check=False, capture_output=True, text=True)  # noqa: E731
        run("git", "config", "user.name", "github-actions[bot]")
        run("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
        run("git", "add", str(_qfile))
        run("git", "commit", "-m", f"Held Supabase writes ({_queued}) from {os.environ.get('GITHUB_WORKFLOW', 'run')}", "--", str(_qfile))
        for _ in range(5):
            run("git", "pull", "--rebase", "--autostash", "origin", os.environ.get("GITHUB_REF_NAME", "main"))
            if run("git", "push", "origin", f"HEAD:{os.environ.get('GITHUB_REF_NAME', 'main')}").returncode == 0:
                return
            time.sleep(5)
        print("[supabase-hold] could not push the queue; it is in the run's workspace only")
    except Exception as e:  # noqa: BLE001
        print(f"[supabase-hold] queue not committed: {e}")
