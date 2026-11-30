#!/usr/bin/env python3
"""Tiny check of which Gemini models the key can use (one 5-word call each, a fraction of a penny)."""
import json, os, urllib.request, urllib.error
key = os.environ["GEMINI_API_KEY"].strip()
for m in ["gemini-2.5-flash-lite", "gemini-flash-lite-latest", "gemini-2.0-flash-lite", "gemini-2.0-flash", "gemini-2.5-flash", "gemini-flash-latest", "gemini-3-flash-preview", "gemini-3.1-flash-lite-preview"]:
    body = json.dumps({"contents": [{"parts": [{"text": "Translate to French: good morning"}]}]}).encode()
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", data=body,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            d = json.loads(r.read())
        print(f"OK   {m}: {d['candidates'][0]['content']['parts'][0]['text'].strip()[:40]!r}")
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "ignore")
        try:
            err = json.loads(msg)["error"]
            det = [v.get("quotaMetric") or v.get("quotaId") for d in err.get("details", []) for v in d.get("violations", [])]
            print(f"FAIL {m}: HTTP {e.code} {err.get('status')} | {err.get('message','')[:220]} | {det}")
        except Exception:
            print(f"FAIL {m}: HTTP {e.code} {msg[:200]}")
req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": key})
with urllib.request.urlopen(req, timeout=60) as r:
    names = [x["name"].split("/")[-1] for x in json.loads(r.read())["models"] if "generateContent" in x.get("supportedGenerationMethods", [])]
print("Models this key lists:", ", ".join(n for n in names if "flash" in n))
