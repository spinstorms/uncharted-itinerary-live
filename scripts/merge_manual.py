"""Merge hand-written batch files into data/i18n-manual/<lang>.json.

Batch file: pairs of lines -- the English text, then its translations separated by "|" in the order given on the
first line "#langs ja|zh-Hans|ko|fa|id" (default that order). A literal pipe is written as &#124;.
Usage: python3 scripts/merge_manual.py batch1.txt [batch2.txt ...]
"""
import html, json, sys
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "data" / "i18n-manual"
langs_default = ["ja", "zh-Hans", "ko", "fa", "id"]
out: dict[str, dict[str, str]] = {}
for f in sys.argv[1:]:
    lines = [l.rstrip("\n") for l in open(f, encoding="utf-8") if l.strip()]
    langs = langs_default
    if lines and lines[0].startswith("#langs "):
        langs = lines.pop(0)[7:].split("|")
    if len(lines) % 2:
        sys.exit(f"{f}: odd number of lines")
    for en, tr in zip(lines[::2], lines[1::2]):
        parts = tr.split("|")
        if len(parts) != len(langs):
            sys.exit(f"{f}: {len(parts)} translations for {en[:60]!r}")
        for l, t in zip(langs, parts):
            out.setdefault(l, {})[html.unescape(en)] = html.unescape(t.strip())
for l, d in out.items():
    p = D / f"{l}.json"
    cur = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    cur.update(d)
    p.write_text(json.dumps(cur, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    print(l, len(cur))
