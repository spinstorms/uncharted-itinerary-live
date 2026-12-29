#!/usr/bin/env python3
"""Copy the site's share card drawing code into the stayodds-card function, so the connector draws the very same card.

The function (supabase/functions/stayodds-card) can only use files in its own folder. This writes share-card.js there from
assets/stayodds-share-card.js without changing its drawing; only the page's names (document, window, Image, fetch) are handed
in. Run by .github/workflows/mcp-connector-data.yml, which deploys the function again when the card has changed.
Usage: python3 scripts/mcp_copy_share_card.py [--check]    (--check: exit 1 when the copy is out of date)
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "stayodds-share-card.js"
OUT = ROOT / "supabase" / "functions" / "stayodds-card" / "share-card.js"

src = SRC.read_text(encoding="utf-8")
body = re.sub(r"^export \{[^}]*\};?\s*$", "", src, flags=re.M)
body = re.sub(r"^export (?=function|const|let|async)", "", body, flags=re.M)
out = ("// Made by scripts/mcp_copy_share_card.py from assets/stayodds-share-card.js: never edit by hand.\n"
       "// deno-lint-ignore-file\n// @ts-nocheck\n"
       "export function shareCard({ document, window, Image, fetch }) {\n" + body +
       "\nreturn { v2Prep, renderSingleHotelCanvas };\n}\n")
if "--check" in sys.argv:
    sys.exit(0 if OUT.exists() and OUT.read_text(encoding="utf-8") == out else 1)
OUT.write_text(out, encoding="utf-8")
print("share-card.js written,", len(out), "characters")
