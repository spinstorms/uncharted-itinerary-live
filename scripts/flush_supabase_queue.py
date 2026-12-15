#!/usr/bin/env python3
"""Send the held Supabase writes (data/supabase-queue/*.jsonl) in the order they were made, then empty the queue.

Run only when Oliver says everything is finished. --dry-run lists what would be sent.
--only-runs <id,id> sends just the writes queued by those GitHub run ids (the file name holds the run id) and leaves
the rest of the queue held (Oliver approves one batch at a time, e.g. 10 Dec 2026: the WhataHotel! Miami/Orlando hotels).
Env: SUPABASE_URL, SUPABASE_SECRET_KEY
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QDIR = ROOT / "data" / "supabase-queue"


def main() -> int:
    dry = "--dry-run" in sys.argv
    only = ""
    if "--only-runs" in sys.argv:
        only = sys.argv[sys.argv.index("--only-runs") + 1]
    runs = {x.strip() for x in only.split(",") if x.strip()}
    files = sorted(f for f in QDIR.glob("*.jsonl") if f.name != "failed.jsonl" and (not runs or f.name.split("-")[1] in runs))
    rows = [json.loads(l) for f in files for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    rows.sort(key=lambda r: r.get("at", ""))
    # the same write queued more than once (same table, row and values; only the time stamp differs) is sent once,
    # the latest copy, so repeats never reach Supabase (Oliver, 15 Dec 2026: one review was queued 31 times)
    def _sig(r: dict) -> str:
        body = r.get("body")
        try:
            def strip(o):
                if isinstance(o, dict):
                    return {k: strip(v) for k, v in o.items() if k != "updated_at"}
                if isinstance(o, list):
                    return [strip(v) for v in o]
                return o
            body = json.dumps(strip(json.loads(body)), sort_keys=True) if body else ""
        except (TypeError, ValueError):
            pass
        return f"{r['method']} {r['path']} {body}"
    latest = {}
    for r in rows:
        latest[_sig(r)] = r
    repeats = len(rows) - len(latest)
    rows = sorted(latest.values(), key=lambda r: r.get("at", ""))
    print(f"{len(rows)} held write(s) in {len(files)} file(s)" + (f", {repeats} repeat(s) dropped" if repeats else ""))
    if dry:
        for r in rows:
            print(f"  {r['at']} {r['method']} {r['path'][:120]}  ({r.get('workflow')})")
        return 0
    os.environ["SUPABASE_FLUSHING"] = "1"
    base = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_SECRET_KEY"]
    failed = []
    for i, r in enumerate(rows, 1):
        headers = dict(r.get("headers") or {})
        headers.update({"apikey": key, "Authorization": f"Bearer {key}"})
        body = r.get("body")
        req = urllib.request.Request(base + r["path"], data=body.encode("utf-8") if body is not None else None,
                                     headers=headers, method=r["method"])
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                resp.read()
        except urllib.error.HTTPError as e:
            failed.append({**r, "error": f"{e.code} {e.read().decode('utf-8', 'replace')[:300]}"})
        except Exception as e:  # noqa: BLE001
            failed.append({**r, "error": str(e)})
    for f in files:
        f.unlink()
    for x in failed:
        print(f"  FAILED {x['method']} {x['path'][:120]} -> {x['error'][:300]}")
    if failed:
        (QDIR / "failed.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in failed), encoding="utf-8")
    print(f"sent {len(rows) - len(failed)}, failed {len(failed)}" + (" (kept in data/supabase-queue/failed.jsonl)" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
