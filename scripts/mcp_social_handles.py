#!/usr/bin/env python3
"""Official Instagram, Threads and Facebook names of hotels and brands, for the StayOdds connector (get_hotel > social).

Two sources only, so nothing is ever guessed:
  wikidata      the official-account properties (P2003 Instagram, P11892 Threads, P2013 Facebook). A hotel's entry must be the
                same place: within 400 m of our pin, with the same name. A brand's must have our brand's name and be about hotels.
  official site the hotel's own website (data/official-sites.json): the accounts its home page links to. An account that several
                hotels' sites share is the group's, so it is left out of the hotel and only given when it is the brand's.
Reads each site's robots.txt first and asks for one page. Sites that refuse automated reading are skipped (REFUSE).
An account with two different answers is left out. Writes assets/connector/social.json. Free; no keys. Run by hand now and then:
  python3 scripts/mcp_social_handles.py
"""
from __future__ import annotations

import html
import json
import math
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_insights import canonical_brand  # noqa: E402

OUT = ROOT / "assets" / "connector" / "social.json"
UA = "hotel-data-checker/1.0"
REFUSE = re.compile(r"(marriott|anantara|minorhotels|ritzcarlton|stregis|editionhotels|instagram|facebook|threads|reddit|amazon|tripadvisor|booking|expedia)\.", re.I)
NETS = {"instagram": re.compile(r"https?:(?:\\?/){2}(?:www\.)?instagram\.com(?:\\?/)([A-Za-z0-9_.]{2,30})(?=[\\/?\"'#&\s]|$)", re.I),
        "threads": re.compile(r"https?:(?:\\?/){2}(?:www\.)?threads\.(?:net|com)(?:\\?/)@([A-Za-z0-9_.]{2,30})", re.I),
        "facebook": re.compile(r"https?:(?:\\?/){2}(?:[a-z-]+\.)?facebook\.com(?:\\?/)([A-Za-z0-9_.-]{3,60})(?=[\\/?\"'#&\s]|$)", re.I)}
NOT_A_NAME = {"p", "reel", "reels", "explore", "stories", "tv", "accounts", "share", "sharer", "sharer.php", "tr", "plugins", "dialog", "pages",
              "people", "profile.php", "groups", "events", "watch", "login", "hashtag", "photo", "photo.php", "video.php", "home.php", "policy.php",
              "privacy", "legal", "business", "help", "about", "v2.0", "embed.js", "wix", "squarespace", "wordpress"}
GENERIC = {"hotel", "hotels", "the", "a", "and", "resort", "resorts", "spa", "by", "of", "at", "in", "de", "la", "le", "el", "an", "collection", "luxury"}
# one of these in only one of the two names means two different hotels of the same family
TELLS = {"grand", "park", "regency", "place", "centric", "residence", "residences", "garden", "inn", "tower", "towers", "villas", "suites", "express",
         "north", "south", "east", "west", "old", "new", "downtown", "airport", "beach", "club", "lodge", "palace", "plaza", "house"}


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def core(s: str) -> set[str]:
    return {w for w in fold(s).split() if w not in GENERIC}


def same_name(a: str, b: str) -> bool:
    x, y = core(a), core(b)
    if not x or not y:
        return False
    if x == y:
        return True
    small, big = (x, y) if len(x) <= len(y) else (y, x)
    return small < big and len(small) >= 2 and len(small) / len(big) >= 0.6 and not (big - small) & TELLS


def km(a, b, c, d) -> float:
    a, b, c, d = map(math.radians, (a, b, c, d))
    return 12742 * math.asin(math.sqrt(math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2))


def sparql(q: str) -> list[dict[str, str]]:
    body = urllib.parse.urlencode({"query": q, "format": "json"}).encode()  # sent as a form: a long list of names is too long for an address
    r = urllib.request.urlopen(urllib.request.Request("https://query.wikidata.org/sparql", data=body, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=90)
    return [{k: v["value"] for k, v in x.items()} for x in json.load(r)["results"]["bindings"]]


def gather(rows: list[dict[str, str]]) -> dict[str, dict]:
    items: dict[str, dict] = {}
    for r in rows:
        it = items.setdefault(r["i"], {"names": set(), "at": None, "about": r.get("about", ""), "instagram": set(), "threads": set(), "facebook": set()})
        it["names"].add(r.get("iLabel", ""))
        if r.get("c"):
            m = re.match(r"Point\((\S+) (\S+)\)", r["c"])
            it["at"] = (float(m[2]), float(m[1])) if m else None
        for k, net in (("ig", "instagram"), ("th", "threads"), ("fb", "facebook")):
            if r.get(k):
                it[net].add(r[k].strip().lstrip("@"))
    return items


def one(it: dict) -> dict[str, str]:
    """an account only where there is exactly one answer"""
    return {n: next(iter(it[n])) for n in NETS if len({x.lower() for x in it[n]}) == 1 and re.fullmatch(r"[A-Za-z0-9_.\-]{2,60}", next(iter(it[n])))}


def taggable(net: str, name: str) -> bool:
    """a name people can tag, not a page number"""
    return not re.search(r"^\d+$|-\d{8,}$|[a-z](NA|USA?|UK)$", name)  # nor one country's own account (fairmonthotelsNA)


def own_account(name: str, h: dict, url: str) -> bool:
    """from the hotel's website: its own account, not its group's. It carries a word of the hotel's name that is not the brand's;
    without one, the hotel has no brand, the page is the site's front page and the account is not called a group"""
    flat = re.sub(r"[^a-z0-9]", "", name.lower())
    words = {w for w in core(h["name"]) if len(w) >= 4} - set(fold(canonical_brand(h.get("brand")) or "").split())
    if any(w in flat for w in words):
        return True
    front = re.fullmatch(r"/?([a-z]{2}([-_][a-zA-Z]{2})?/?)?(index\.\w+)?", urllib.parse.urlparse(url).path or "")
    branded = canonical_brand(h.get("brand")) not in (None, "", "Independent", "Boutique", "Independent & Boutique")
    return bool(front) and not branded and not re.search(r"group|hotels|resorts|collection|travel", flat)


def main() -> None:
    hotels = json.loads((ROOT / "data" / "stayodds-index.json").read_text(encoding="utf-8"))["hotels"]
    sites = json.loads((ROOT / "data" / "official-sites.json").read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    svc = 'SERVICE wikibase:label { bd:serviceParam wikibase:language "en,mul,fr,de,es,it,pt,nl,id". }'
    out: dict = {"checked": now, "hotels": {}, "brands": {}}

    # 1. hotels on Wikidata
    wd = gather(sparql("SELECT ?i ?iLabel ?c ?ig ?fb ?th WHERE { ?i wdt:P31/wdt:P279* wd:Q27686 . { ?i wdt:P2003 ?ig } UNION { ?i wdt:P2013 ?fb } "
                       "UNION { ?i wdt:P11892 ?th } ?i wdt:P625 ?c " + svc + " }"))
    used: dict[str, list[str]] = defaultdict(list)
    for h in hotels:
        if h.get("lat") is None:
            continue
        near = [(q, it) for q, it in wd.items() if it["at"] and abs(it["at"][0] - h["lat"]) < 0.005 and km(*it["at"], h["lat"], h["lng"]) <= 0.4
                and any(same_name(h["name"], n) for n in it["names"])]
        if len(near) == 1 and (acc := one(near[0][1])):
            used[near[0][0]].append(h["id"])
            out["hotels"][h["id"]] = {**acc, "source": near[0][0].replace("http://", "https://").replace("/entity/", "/wiki/")}
    for ids in used.values():  # one entry cannot be two hotels
        if len(ids) > 1:
            for i in ids:
                out["hotels"].pop(i, None)
    print("hotels on Wikidata:", len(out["hotels"]))

    # 2. brands on Wikidata
    brands = sorted({b for h in hotels if (b := canonical_brand(h.get("brand"))) and b not in ("Independent", "Boutique", "Independent & Boutique")})
    names = sorted({n for b in brands for base in {b, re.sub(r"^The ", "", b)} for n in (base, "The " + base, base + " Hotels", base + " Resorts", base + " Hotels & Resorts",
                    base + " Hotels and Resorts", base + " Hotel", base + " Hotels Group", base + " Hotel Group", base + " Resorts & Hotels", base + " Collection")})
    rows = []
    for i in range(0, len(names), 400):
        vals = " ".join(json.dumps(n, ensure_ascii=False) + l for n in names[i:i + 400] for l in ("@en", "@mul"))
        rows += sparql(f"SELECT ?i ?iLabel ?about ?ig ?fb ?th WHERE {{ VALUES ?l {{ {vals} }} ?i rdfs:label ?l . {{ ?i wdt:P2003 ?ig }} UNION {{ ?i wdt:P2013 ?fb }} UNION {{ ?i wdt:P11892 ?th }} "
                       f'MINUS {{ ?i wdt:P625 ?c . ?i wdt:P31 wd:Q27686 }} OPTIONAL {{ ?i schema:description ?about . FILTER(LANG(?about) = "en") }} {svc} }}')
    found = {q: it for q, it in gather(rows).items() if re.search(r"hotel|resort|hospitality|lodge|safari", it["about"], re.I) and not re.search(r"\bhotel in\b|building", it["about"], re.I)}
    strip = lambda s: re.sub(r"^the | (hotels?|resorts?|group|collection|and)\b", "", fold(s)).strip()
    for b in brands:
        hit = [(q, it) for q, it in found.items() if any(strip(n) == strip(b) for n in it["names"])]
        if len(hit) == 1 and (acc := one(hit[0][1])):
            out["brands"][b] = {**{n: v for n, v in acc.items() if taggable(n, v)}, "source": hit[0][0].replace("http://", "https://").replace("/entity/", "/wiki/")}
    print("brands on Wikidata:", len(out["brands"]), "of", len(brands))

    # 3. the hotels' own websites
    def read(job):
        hid, url = job
        try:
            u = urllib.parse.urlparse(url)
            if REFUSE.search(u.netloc):
                return hid, None
            get = lambda x, n: urllib.request.urlopen(urllib.request.Request(x, headers={"User-Agent": UA, "Accept": "text/html,*/*"}), timeout=12).read(n).decode("utf-8", "replace")
            rp = urllib.robotparser.RobotFileParser()
            try:
                rp.parse(get(f"{u.scheme}://{u.netloc}/robots.txt", 200_000).splitlines())
            except urllib.error.HTTPError as e:
                if e.code not in (404, 410):
                    return hid, None
                rp.parse([])
            if not rp.can_fetch(UA, url):
                return hid, None
            page = html.unescape(get(url, 1_500_000))
            acc = {}
            for net, pat in NETS.items():
                names = {m.rstrip(".").lower(): m.rstrip(".") for m in pat.findall(page) if m.lower().rstrip(".") not in NOT_A_NAME and not m.isdigit()}
                if len(names) == 1:
                    acc[net] = next(iter(names.values()))
            return hid, acc or None
        except Exception:  # noqa: BLE001  (a site that does not answer is simply left out)
            return hid, None

    ids = {h["id"]: h for h in hotels}
    with ThreadPoolExecutor(12) as ex:
        got = {i: a for i, a in ex.map(read, [(i, u) for i, u in sites.items() if i in ids]) if a}
    shared = Counter((n, v.lower()) for a in got.values() for n, v in a.items())
    brand_names = {(n, v.lower()) for b in out["brands"].values() for n, v in b.items() if n != "source"}
    added = 0
    for i, a in got.items():
        own = {n: v for n, v in a.items() if shared[(n, v.lower())] == 1 and (n, v.lower()) not in brand_names and own_account(v, ids[i], sites[i])}
        had = out["hotels"].get(i, {})
        merged = {**{k: v for k, v in had.items() if k != "source"}, **own}  # the hotel's own site is the newest word
        if own:
            out["hotels"][i] = {**merged, "source": sites[i]}
            added += 1
    print("from official sites:", added)
    clean = {}
    for i, a in sorted(out["hotels"].items()):  # the brand's account belongs under the brand, not the hotel
        a = {n: v for n, v in a.items() if n == "source" or (taggable(n, v) and (n, v.lower()) not in brand_names)}
        if len(a) > 1:
            clean[i] = a
    out["hotels"] = clean
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print("wrote", OUT.name, len(out["hotels"]), "hotels,", len(out["brands"]), "brands")


if __name__ == "__main__":
    main()
