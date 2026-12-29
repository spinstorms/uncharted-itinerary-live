#!/usr/bin/env python3
"""Apply the hand corrections in data/property-corrections.json to the database (PATCH by property id).

A value of "from data/hotels.json" copies that field from the first-hand hotel list (used for Shorts lists).
Env: SUPABASE_URL, SUPABASE_SECRET_KEY. CORRECTIONS_SINCE=<commit>: only what was added or changed after that commit
(the last run), so an approval for a few hotels never resends the whole file. DRY_RUN=1 prints and writes nothing.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_award_hotels import sb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KEY = {"properties": "id", "property_facts": "property_id", "first_hand_reviews": "property_id"}


def only_new(cfg: dict, commit: str) -> dict:
    """The corrections that were not in the file at `commit`, whole entries."""
    old = json.loads(subprocess.check_output(["git", "show", f"{commit}:data/property-corrections.json"], cwd=ROOT))
    out = {t: {k: v for k, v in (cfg.get(t) or {}).items() if (old.get(t) or {}).get(k) != v} for t in KEY}
    for t in ("upsert", "delete"):
        out[t] = [x for x in cfg.get(t) or [] if x not in (old.get(t) or [])]
    return out


def main() -> int:
    cfg = json.loads((ROOT / "data" / "property-corrections.json").read_text(encoding="utf-8"))
    since = os.environ.get("CORRECTIONS_SINCE", "").strip()
    if since:
        cfg = only_new(cfg, since)
        print(f"Only what is new since {since}: " + ", ".join(f"{t} {len(cfg[t])}" for t in (*KEY, "upsert", "delete")))
    if os.environ.get("DRY_RUN"):
        print("Dry run: nothing written")
        return 0
    visited = {h["id"]: h for h in json.loads((ROOT / "data" / "hotels.json").read_text(encoding="utf-8"))["hotels"]}
    n = 0
    for table, col in KEY.items():
        for pid, fields in (cfg.get(table) or {}).items():
            body = {k: (visited.get(pid, {}).get(k) if v == "from data/hotels.json" else v) for k, v in fields.items()}
            try:
                if table == "property_facts":  # upsert: a hotel may not have a facts row yet (PATCH would change nothing)
                    sb("POST", f"/rest/v1/{table}?on_conflict={col}", [{col: pid, **body}],
                       {"Prefer": "resolution=merge-duplicates,return=minimal"})
                else:
                    sb("PATCH", f"/rest/v1/{table}?{col}=eq.{urllib.parse.quote(pid)}", body, {"Prefer": "return=minimal"})
                n += 1
                print(f"  {table} {pid}: {', '.join(body)}")
            except Exception as e:  # noqa: BLE001
                print(f"  {table} {pid}: failed ({e})")
    # rows to add or replace in any table: {"table", "on_conflict": "col,col", "row": {...}}
    for u in cfg.get("upsert") or []:
        try:
            sb("POST", f"/rest/v1/{u['table']}?on_conflict={u['on_conflict']}", [u["row"]],
               {"Prefer": "resolution=merge-duplicates,return=minimal"})
            print(f"  upserted {u['table']}: {u['row'].get('property_id', '')}")
        except Exception as e:  # noqa: BLE001
            print(f"  upsert {u['table']}: failed ({e})")
    for row in cfg.get("delete") or []:
        q = "&".join(f"{k}=eq.{urllib.parse.quote(str(v))}" for k, v in row.items() if k != "table")
        try:
            sb("DELETE", f"/rest/v1/{row['table']}?{q}", None, {"Prefer": "return=minimal"})
            n += 1
            print(f"  deleted from {row['table']}: {q}")
        except Exception as e:  # noqa: BLE001
            print(f"  delete {row['table']} {q}: failed ({e})")
    print(f"Corrections: {n} applied")
    return 0


if __name__ == "__main__":
    sys.exit(main())
