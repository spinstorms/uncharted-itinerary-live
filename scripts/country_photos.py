#!/usr/bin/env python3
"""A landmark photo for every country without one in data/regional-photos (Oliver 25 Dec: "not some random house").

Each country names one famous place; its picture is the free-licence lead picture of that place's Wikipedia article
(or a named Commons file), saved to assets/country-photos/<ISO>.jpg with the author and licence in data/country-photos.json.
Usage: python3 scripts/country_photos.py [ISO ...]   (only what is missing, or the countries named)
"""
from __future__ import annotations
import io, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT, CRED = ROOT / "assets" / "country-photos", ROOT / "data" / "country-photos.json"
UA = {"User-Agent": "country-photos/1.0"}
PLACES = dict(x.split("=", 1) for x in """AF=Band-e Amir National Park|AG=English Harbour|AI=Sandy Ground, Anguilla|AL=Berat|AM=Khor Virap|AO=Kalandula Falls|AS=National Park of American Samoa|AW=Eagle Beach
AX=Kastelholm Castle|AZ=?Baku skyline|BA=Stari Most|BB=Bathsheba, Barbados|BD=Lalbagh Fort|BF=?Sindou Peaks Burkina Faso|BG=Rila Monastery|BH=?Qal'at al-Bahrain fort|BI=Bujumbura|BJ=Ganvie|BL=Gustavia, Saint Barthélemy
BM=Horseshoe Bay, Bermuda|BN=Omar Ali Saifuddien Mosque|BO=Salar de Uyuni|BQ=Washington Slagbaai National Park|BS=Pig Beach|BW=Okavango Delta|BY=Mir Castle Complex|BZ=Great Blue Hole|CD=Mount Nyiragongo|CF=?Dzanga Bai|CG=?Congo River Brazzaville
CI=?Grand-Bassam beach|CK=?Aitutaki lagoon|CM=Mount Cameroon|CU=El Capitolio|CV=Pico do Fogo|CW=Willemstad|CY=Petra tou Romiou|DJ=?Lac Assal Djibouti|DM=Trafalgar Falls|DZ=Constantine, Algeria|EC=Cotopaxi|EE=Tallinn Town Hall
EH=Dakhla, Western Sahara|ER=?Asmara cathedral|ET=Church of Saint George, Lalibela|FI=Helsinki Cathedral|FJ=Mamanuca Islands|FK=?King penguins Volunteer Point|FM=Nan Madol|FO=?Mulafossur Gasadalur waterfall|GA=?Loango elephant beach|GD=?St. George's Grenada harbour
GE=Gergeti Trinity Church|GF=Salvation Islands|GG=Castle Cornet|GH=Cape Coast Castle|GI=?Rock of Gibraltar|GL=Ilulissat Icefjord|GM=Wassu stone circles|GN=?Fouta Djallon|GP=Îles des Saintes|GQ=St. Elizabeth's Cathedral, Malabo|GT=Tikal|GU=Two Lovers Point|GW=?Bijagos
GY=Kaieteur Falls|HN=Copán|HT=Citadelle Laferrière|IL=Masada|IM=Peel Castle|IQ=Great Mosque of Samarra|IR=Naqsh-e Jahan Square|JE=Mont Orgueil|JO=Al-Khazneh|KG=Issyk-Kul|KI=?Tarawa beach Kiribati|KM=Mount Karthala|KN=Brimstone Hill Fortress National Park
KP=Ryugyong Hotel|KW=?Kuwait City skyline|KY=Seven Mile Beach, Grand Cayman|KZ=?Charyn Canyon|LA=Pha That Luang|LB=Baalbek|LC=Pitons (Saint Lucia)|LR=Monrovia|LS=Maletsunyane Falls|LT=Trakai Island Castle|LU=Vianden Castle|LV=House of the Blackheads (Riga)|LY=Leptis Magna
MD=Orheiul Vechi|MG=Avenue of the Baobabs|MH=Majuro|MK=Church of St. John at Kaneo|ML=Great Mosque of Djenné|MM=Shwedagon Pagoda|MN=Gorkhi-Terelj National Park|MP=Managaha|MQ=Diamond Rock|MR=Chinguetti|MS=Soufrière Hills|MT=Valletta|MW=Lake Malawi National Park|MZ=Bazaruto Archipelago
NA=Sossusvlei|NC=Jean-Marie Tjibaou Cultural Centre|NE=Agadez Mosque|NF=Kingston and Arthurs Vale Historic Area|NG=Zuma Rock|NI=Concepción (volcano)|NP=Ama Dablam|NR=Buada Lagoon|NU=?Niue coast|OM=?Muttrah Muscat|PA=Biomuseo|PG=Mount Hagen|PK=Badshahi Mosque|PR=Castillo San Felipe del Morro|PW=Rock Islands
PY=Jesuit Missions of La Santísima Trinidad de Paraná and Jesús de Tavarangue|RE=Piton de la Fournaise|RO=Bran Castle|RS=Church of Saint Sava|SB=?Solomon Islands beach|SD=Meroë|SH=Jacob's Ladder (Saint Helena)|SI=Lake Bled|SJ=Longyearbyen|SK=Bratislava Castle|SL=Freetown|SN=Gorée|SO=Mogadishu|SR=?Paramaribo waterfront|SS=Juba|ST=Pico Cão Grande
SV=Santa Ana Volcano|SX=Maho Beach|SY=Krak des Chevaliers|SZ=Mlilwane Wildlife Sanctuary|TC=?Grace Bay beach|TD=Ennedi Plateau|TG=Koutammakou|TJ=Iskanderkul|TL=Cristo Rei of Dili|TM=Darvaza gas crater|TN=Sidi Bou Said|TO=Haʻamonga ʻa Maui|TT=?Pigeon Point Tobago|TV=?Funafuti lagoon
UA=Saint Sophia Cathedral, Kyiv|UG=Murchison Falls|UY=Punta del Este|UZ=Registan|VC=Tobago Cays|VE=Angel Falls|VG=The Baths|VI=Trunk Bay|VU=Mount Yasur|WF=?Futuna island coast|WS=?To Sua Ocean Trench Samoa|YE=Shibam|YT=?Mayotte plage|ZM=Victoria Falls|ZW=Great Zimbabwe""".replace("\n", "|").split("|"))


def api(host, **p):
    u = f"https://{host}/w/api.php?format=json&formatversion=2&" + urllib.parse.urlencode(p)
    for wait in (20, 60, 120, 0):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30))
            if "error" not in r or not wait:
                return r
            time.sleep(wait)  # the search asks for a rest after a few questions
        except urllib.error.HTTPError as e:
            if e.code != 429 or not wait:
                raise
            time.sleep(max(wait, int(e.headers.get("Retry-After") or 0)))


def batched(host: str, titles: list[str], **p) -> dict:
    """title as asked -> page, 40 at a time, so Wikimedia is asked a handful of times rather than hundreds"""
    out = {}
    for n in range(0, len(titles), 40):
        part = titles[n:n + 40]
        q = api(host, action="query", titles="|".join(part), **p)["query"]
        step = {}
        for r in q.get("normalized", []) + q.get("redirects", []):
            step[r["from"]] = r["to"]
        pages = {g["title"]: g for g in q["pages"]}
        for t in part:
            u = t
            for _ in range(4):
                u = step.get(u, u)
            out[t] = pages.get(u, {})
        time.sleep(2)
    return out


def search(q: str) -> str:
    """the first wide, large photo Commons has for these words ("?words" in the table); each one is looked at by hand"""
    r = api("commons.wikimedia.org", action="query", generator="search", gsrsearch=q + " filetype:bitmap -map -flag -logo", gsrnamespace=6, gsrlimit=20, prop="imageinfo", iiprop="size|mime")
    for g in sorted(r.get("query", {}).get("pages", []), key=lambda g: g["index"]):
        i = g["imageinfo"][0]
        if i["mime"] == "image/jpeg" and i["width"] >= 1200 and 1.25 <= i["width"] / i["height"] <= 2.2:
            return g["title"]
    print(q, "nothing suitable", flush=True)
    return "File:"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    cred = json.loads(CRED.read_text()) if CRED.exists() else {}
    want = sys.argv[1:] or [c for c in PLACES if c not in cred]
    found = {}
    for c in [c for c in want if PLACES[c].startswith("?")]:
        found[c] = search(PLACES[c][1:])
        time.sleep(5)
    arts = batched("en.wikipedia.org", [PLACES[c] for c in want if c not in found and not PLACES[c].startswith("File:")], redirects=1, prop="pageimages", piprop="name", pilicense="free", pilimit="max")
    files = {c: found[c] if c in found else PLACES[c] if PLACES[c].startswith("File:") else "File:" + arts[PLACES[c]].get("pageimage", "").replace("_", " ") for c in want}
    infos = batched("commons.wikimedia.org", sorted({f for f in files.values() if f != "File:"}), prop="imageinfo", iiprop="url|size|extmetadata", iiurlwidth=1280)
    for c in want:
        f = files[c]
        ii = (infos.get(f, {}).get("imageinfo") or [None])[0]
        if not ii:
            print(c, PLACES[c], f, "NO PICTURE", flush=True)
            continue
        m = {k: re.sub(r"<[^>]+>", "", v["value"]).strip() for k, v in ii["extmetadata"].items() if isinstance(v.get("value"), str)}
        for wait in (0, 15, 40):
            time.sleep(wait)
            try:
                raw = urllib.request.urlopen(urllib.request.Request(ii.get("thumburl") or ii["url"], headers=UA), timeout=60).read()
                im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
                ImageOps.fit(im, (1000, 625), Image.LANCZOS, centering=(0.5, 0.45)).save(OUT / f"{c}.jpg", quality=80, optimize=True, progressive=True)
                cred[c] = {"place": "" if PLACES[c].startswith(("File:", "?")) else PLACES[c], "author": re.sub(r"\s+", " ", m.get("Artist", ""))[:80], "licence": m.get("LicenseShortName", ""), "page": ii["descriptionurl"].split("?")[0]}
                CRED.write_text(json.dumps(cred, ensure_ascii=False, indent=1), encoding="utf-8")
                break
            except Exception as e:  # noqa: BLE001
                print(c, "retry", str(e)[:60], flush=True)
        time.sleep(1.2)
    print(len(cred), "countries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
