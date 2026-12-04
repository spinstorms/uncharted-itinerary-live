#!/usr/bin/env python3
"""Regional fallback photos for the apps (shown when a hotel has no photo of its own).

Candidates come from Wikimedia Commons featured / quality pictures (free licences, credited). For each destination
the script saves up to 4 landscape candidates at 1600px wide in data/regional-candidates/, plus candidates.json with
the author, licence and source page for each. A person then picks one per destination (data/regional-picks.json),
and --final writes the chosen ones to data/regional-photos/<key>.jpg (1600x1000) with data/regional-photos.json
credits. Run in GitHub Actions (Commons is reachable there).
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
UA = "StayOddsRegionalPhotos/1.0 (https://stayodds.com; hello@uncharteditinerary.com)"
API = "https://commons.wikimedia.org/w/api.php"

# key, country names it covers, Commons search (place words), featured/quality categories to try
DEST = [
    ("united-states", ["United States", "USA"], "Manhattan skyline", ["Featured pictures of New York City", "Quality images of New York City"]),
    ("italy", ["Italy"], "Positano Amalfi coast", ["Featured pictures of Campania", "Quality images of Campania", "Featured pictures of Italy"]),
    ("france", ["France"], "Paris Eiffel tower Seine", ["Featured pictures of Paris", "Quality images of Paris"]),
    ("spain", ["Spain"], "Mallorca coast cove", ["Featured pictures of the Balearic Islands", "Quality images of Majorca", "Featured pictures of Spain"]),
    ("united-kingdom", ["United Kingdom", "UK", "England", "Scotland"], "London Westminster Thames", ["Featured pictures of London", "Quality images of London"]),
    ("japan", ["Japan"], "Kyoto temple autumn", ["Featured pictures of Kyoto", "Quality images of Kyoto"]),
    ("germany", ["Germany"], "Bavaria castle alps", ["Featured pictures of Bavaria", "Quality images of Bavaria"]),
    ("mexico", ["Mexico"], "Tulum beach Caribbean", ["Featured pictures of Quintana Roo", "Quality images of Quintana Roo", "Featured pictures of Mexico"]),
    ("thailand", ["Thailand"], "Phi Phi island Krabi beach", ["Featured pictures of Thailand", "Quality images of Thailand"]),
    ("china", ["China"], "Shanghai Bund skyline", ["Featured pictures of Shanghai", "Quality images of Shanghai", "Featured pictures of China"]),
    ("switzerland", ["Switzerland"], "Matterhorn Zermatt", ["Featured pictures of Switzerland", "Quality images of Valais"]),
    ("indonesia", ["Indonesia"], "Bali rice terraces temple", ["Featured pictures of Bali", "Quality images of Bali"]),
    ("greece", ["Greece"], "Santorini Oia", ["Featured pictures of Santorini", "Quality images of Santorini", "Featured pictures of Greece"]),
    ("austria", ["Austria"], "Hallstatt lake", ["Featured pictures of Upper Austria", "Quality images of Hallstatt", "Featured pictures of Austria"]),
    ("portugal", ["Portugal"], "Lisbon Alfama tram", ["Featured pictures of Lisbon", "Quality images of Lisbon"]),
    ("india", ["India"], "Taj Mahal Agra", ["Featured pictures of Uttar Pradesh", "Quality images of the Taj Mahal", "Featured pictures of India"]),
    ("australia", ["Australia"], "Sydney Opera House harbour", ["Featured pictures of Sydney", "Quality images of Sydney"]),
    ("south-africa", ["South Africa"], "Cape Town Table Mountain", ["Featured pictures of Cape Town", "Quality images of Cape Town"]),
    ("united-arab-emirates", ["United Arab Emirates", "UAE"], "Dubai skyline Burj", ["Featured pictures of Dubai", "Quality images of Dubai"]),
    ("canada", ["Canada"], "Moraine Lake Banff", ["Featured pictures of Alberta", "Quality images of Banff National Park", "Featured pictures of Canada"]),
    ("maldives", ["Maldives"], "Maldives atoll island beach", ["Featured pictures of the Maldives", "Quality images of the Maldives"]),
    ("morocco", ["Morocco"], "Marrakech Atlas desert", ["Featured pictures of Morocco", "Quality images of Morocco"]),
    ("vietnam", ["Vietnam"], "Ha Long Bay", ["Featured pictures of Vietnam", "Quality images of Ha Long Bay"]),
    ("new-zealand", ["New Zealand"], "Milford Sound Queenstown", ["Featured pictures of New Zealand", "Quality images of New Zealand"]),
    ("turkey", ["Turkey"], "Istanbul Bosphorus mosque", ["Featured pictures of Istanbul", "Quality images of Istanbul"]),
    ("costa-rica", ["Costa Rica"], "Costa Rica beach rainforest", ["Featured pictures of Costa Rica", "Quality images of Costa Rica"]),
    ("netherlands", ["Netherlands"], "Amsterdam canal", ["Featured pictures of Amsterdam", "Quality images of Amsterdam"]),
    ("brazil", ["Brazil"], "Rio de Janeiro Sugarloaf", ["Featured pictures of Rio de Janeiro", "Quality images of Rio de Janeiro"]),
    ("macau", ["Macau", "Macao"], "Macau skyline", ["Featured pictures of Macau", "Quality images of Macau"]),
    ("ireland", ["Ireland"], "Cliffs of Moher", ["Featured pictures of Ireland", "Quality images of Ireland"]),
    ("saudi-arabia", ["Saudi Arabia"], "AlUla Hegra desert rock", ["Featured pictures of Saudi Arabia", "Quality images of Saudi Arabia"]),
    ("malaysia", ["Malaysia"], "Kuala Lumpur Petronas Langkawi", ["Featured pictures of Malaysia", "Quality images of Malaysia"]),
    ("chile", ["Chile"], "Torres del Paine Atacama", ["Featured pictures of Chile", "Quality images of Chile"]),
    ("egypt", ["Egypt"], "Giza pyramids Nile", ["Featured pictures of Egypt", "Quality images of Egypt"]),
    ("south-korea", ["South Korea", "Korea"], "Seoul palace Gyeongbokgung", ["Featured pictures of South Korea", "Quality images of Seoul"]),
    ("peru", ["Peru"], "Machu Picchu", ["Featured pictures of Peru", "Quality images of Machu Picchu"]),
    ("dominican-republic", ["Dominican Republic"], "Punta Cana beach palm", ["Featured pictures of the Dominican Republic", "Quality images of the Dominican Republic"]),
    ("singapore", ["Singapore"], "Marina Bay Singapore skyline", ["Featured pictures of Singapore", "Quality images of Singapore"]),
    ("belgium", ["Belgium"], "Bruges canal", ["Featured pictures of Belgium", "Quality images of Bruges"]),
    ("croatia", ["Croatia"], "Dubrovnik old town", ["Featured pictures of Croatia", "Quality images of Dubrovnik"]),
    ("argentina", ["Argentina"], "Patagonia Fitz Roy", ["Featured pictures of Argentina", "Quality images of Argentina"]),
    ("qatar", ["Qatar"], "Doha skyline", ["Featured pictures of Qatar", "Quality images of Doha"]),
    ("czech-republic", ["Czech Republic", "Czechia"], "Prague Charles Bridge", ["Featured pictures of Prague", "Quality images of Prague"]),
    ("sri-lanka", ["Sri Lanka"], "Sri Lanka tea Sigiriya", ["Featured pictures of Sri Lanka", "Quality images of Sri Lanka"]),
    ("poland", ["Poland"], "Krakow old town", ["Featured pictures of Poland", "Quality images of Kraków"]),
    ("tanzania", ["Tanzania"], "Serengeti Kilimanjaro", ["Featured pictures of Tanzania", "Quality images of Tanzania"]),
    ("norway", ["Norway"], "Geirangerfjord Lofoten", ["Featured pictures of Norway", "Quality images of Norway"]),
    ("hong-kong", ["Hong Kong"], "Victoria Harbour Hong Kong skyline", ["Featured pictures of Hong Kong", "Quality images of Hong Kong"]),
    ("kenya", ["Kenya"], "Masai Mara savanna", ["Featured pictures of Kenya", "Quality images of Kenya"]),
    ("mauritius", ["Mauritius"], "Le Morne Mauritius", ["Featured pictures of Mauritius", "Quality images of Mauritius"]),
    ("cambodia", ["Cambodia"], "Angkor Wat", ["Featured pictures of Cambodia", "Quality images of Angkor Wat"]),
    ("hungary", ["Hungary"], "Budapest parliament Danube", ["Featured pictures of Budapest", "Quality images of Budapest"]),
    ("philippines", ["Philippines"], "Palawan El Nido", ["Featured pictures of the Philippines", "Quality images of Palawan"]),
    ("jamaica", ["Jamaica"], "Jamaica beach", ["Featured pictures of Jamaica", "Quality images of Jamaica"]),
    ("colombia", ["Colombia"], "Cartagena old city", ["Featured pictures of Colombia", "Quality images of Cartagena, Colombia"]),
    ("seychelles", ["Seychelles"], "Anse Source d'Argent La Digue", ["Featured pictures of Seychelles", "Quality images of Seychelles"]),
    ("russia", ["Russia"], "Saint Petersburg Moscow Kremlin", ["Featured pictures of Saint Petersburg", "Quality images of Saint Petersburg"]),
    ("fiji", ["Fiji"], "Fiji island beach", ["Featured pictures of Fiji", "Quality images of Fiji"]),
    ("sweden", ["Sweden"], "Stockholm Gamla stan", ["Featured pictures of Stockholm", "Quality images of Stockholm"]),
    ("oman", ["Oman"], "Muscat Oman mountains", ["Featured pictures of Oman", "Quality images of Oman"]),
    ("taiwan", ["Taiwan"], "Taipei 101", ["Featured pictures of Taiwan", "Quality images of Taipei"]),
    ("caribbean", ["Saint Barthélemy", "Bahamas", "Turks and Caicos Islands", "Antigua and Barbuda", "Saint Lucia", "Grenada", "Barbados", "Anguilla", "British Virgin Islands", "Saint Vincent and the Grenadines", "Aruba", "Puerto Rico", "Cayman Islands", "Bermuda", "Martinique", "Guadeloupe"], "Caribbean beach turquoise", ["Featured pictures of Saint Lucia", "Featured pictures of the Bahamas", "Quality images of the Caribbean"]),
    ("denmark", ["Denmark"], "Copenhagen Nyhavn", ["Featured pictures of Copenhagen", "Quality images of Copenhagen"]),
    ("french-polynesia", ["French Polynesia"], "Bora Bora lagoon", ["Featured pictures of French Polynesia", "Quality images of French Polynesia"]),
    ("iceland", ["Iceland"], "Iceland waterfall", ["Featured pictures of Iceland", "Quality images of Iceland"]),
    ("bhutan", ["Bhutan"], "Paro Taktsang", ["Featured pictures of Bhutan", "Quality images of Bhutan"]),
    ("rwanda", ["Rwanda", "Uganda"], "Volcanoes National Park gorilla", ["Featured pictures of Rwanda", "Quality images of Rwanda"]),
    ("botswana", ["Botswana", "Namibia", "Zambia", "Zimbabwe"], "Okavango Delta Sossusvlei", ["Featured pictures of Botswana", "Featured pictures of Namibia"]),
    ("montenegro", ["Montenegro", "Slovenia", "Malta", "Georgia"], "Kotor bay Lake Bled", ["Featured pictures of Montenegro", "Featured pictures of Slovenia"]),
    ("uruguay", ["Uruguay", "Panama", "Belize", "Ecuador", "Bolivia"], "Belize reef caye", ["Featured pictures of Belize", "Featured pictures of Panama"]),
    # region fallbacks (anything not listed above)
    ("region-europe", [], "Alps village lake", ["Featured pictures of the Alps"]),
    ("region-asia", [], "Asian temple landscape", ["Featured pictures of Asia"]),
    ("region-americas", [], "Grand Canyon sunset", ["Featured pictures of the Grand Canyon"]),
    ("region-africa", [], "African savanna sunset", ["Featured pictures of Africa"]),
    ("region-middle-east", [], "desert dunes sunset", ["Featured pictures of deserts"]),
    ("region-pacific", [], "Pacific island lagoon", ["Featured pictures of Oceania"]),
    ("region-indian-ocean", [], "tropical beach Indian Ocean", ["Featured pictures of beaches"]),
]


def api(params: dict) -> dict:
    params = {**params, "format": "json", "formatversion": "2"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read())


def search(query: str, limit: int = 30) -> list[dict]:
    d = api({"action": "query", "generator": "search", "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": limit,
             "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1600})
    return (d.get("query") or {}).get("pages") or []


def strip(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html or "").strip()


PLACES = {'united-states': 'Manhattan skyline|Golden Gate Bridge|Grand Canyon', 'italy': 'Positano|Amalfi Coast|Lake Como', 'france': 'Eiffel Tower|Mont-Saint-Michel|Gordes Provence', 'spain': 'Formentor|Cala Mallorca|Alhambra Granada', 'united-kingdom': 'Palace of Westminster|Tower Bridge|Cotswolds village', 'japan': 'Mount Fuji|Kiyomizu-dera|Fushimi Inari', 'germany': 'Neuschwanstein|Königssee|Rothenburg ob der Tauber', 'mexico': 'Tulum|Isla Mujeres beach|Cabo San Lucas arch', 'thailand': 'Phi Phi Islands|Railay|Wat Arun', 'china': 'Shanghai Lujiazui skyline|Guilin Li River|Great Wall Mutianyu', 'switzerland': 'Matterhorn|Lauterbrunnen|Lake Lucerne', 'indonesia': 'Tegallalang|Pura Ulun Danu Bratan|Bali beach', 'greece': 'Oia Santorini|Navagio|Mykonos windmills', 'austria': 'Hallstatt|Salzburg old town|Zell am See', 'portugal': 'Lisbon Alfama|Ponta da Piedade|Porto Ribeira', 'india': 'Taj Mahal|Udaipur Lake Pichola|Hawa Mahal', 'australia': 'Sydney Opera House|Whitehaven Beach|Uluru', 'south-africa': 'Table Mountain Cape Town|Camps Bay|Cape of Good Hope', 'united-arab-emirates': 'Burj Khalifa skyline|Burj Al Arab|Dubai Marina', 'canada': 'Moraine Lake|Lake Louise|Peyto Lake', 'maldives': 'Maldives resort water villas|Maldives island aerial|Maldives beach', 'morocco': 'Jemaa el-Fnaa|Chefchaouen|Erg Chebbi', 'vietnam': 'Ha Long Bay|Hoi An old town|Trang An', 'new-zealand': 'Milford Sound|Lake Tekapo|Queenstown Lake Wakatipu', 'turkey': 'Sultan Ahmed Mosque|Cappadocia balloons|Bosphorus', 'costa-rica': 'Arenal Volcano|Manuel Antonio beach|Costa Rica rainforest', 'netherlands': 'Amsterdam canal|Kinderdijk|Keukenhof', 'brazil': 'Sugarloaf Mountain|Copacabana beach|Iguazu Falls', 'macau': "Macau skyline|Ruins of St. Paul's|Macau Tower", 'ireland': 'Cliffs of Moher|Ring of Kerry|Connemara', 'saudi-arabia': "Hegra Mada'in Salih|AlUla|Riyadh skyline", 'malaysia': 'Petronas Towers|Langkawi|Perhentian Islands', 'chile': 'Torres del Paine|Atacama Desert|Valle de la Luna', 'egypt': 'Giza pyramids|Nile Aswan felucca|Abu Simbel', 'south-korea': 'Gyeongbokgung|Bukchon Hanok Village|Seoul skyline', 'peru': 'Machu Picchu|Rainbow Mountain Vinicunca|Cusco Plaza de Armas', 'dominican-republic': 'Punta Cana beach|Saona Island|Samaná beach', 'singapore': 'Marina Bay Sands|Gardens by the Bay|Singapore skyline', 'belgium': 'Bruges canal|Grand-Place Brussels|Ghent Graslei', 'croatia': 'Dubrovnik old town|Plitvice Lakes|Hvar', 'argentina': 'Fitz Roy|Perito Moreno Glacier|Iguazu Falls Argentina', 'qatar': 'Doha skyline|Museum of Islamic Art Doha|Doha Corniche', 'czech-republic': 'Charles Bridge Prague|Prague Castle|Český Krumlov', 'sri-lanka': 'Sigiriya|Nine Arch Bridge Ella|Galle Fort', 'poland': 'Kraków Main Square|Gdańsk Long Market|Wawel Castle', 'tanzania': 'Serengeti|Mount Kilimanjaro|Zanzibar beach', 'norway': 'Geirangerfjord|Lofoten Reine|Preikestolen', 'hong-kong': 'Victoria Harbour Hong Kong|Hong Kong skyline night|Victoria Peak view', 'kenya': 'Maasai Mara|Amboseli Kilimanjaro|Lamu dhow', 'mauritius': 'Le Morne Brabant|Mauritius lagoon|Chamarel', 'cambodia': 'Angkor Wat|Ta Prohm|Bayon', 'hungary': "Hungarian Parliament Building|Fisherman's Bastion|Budapest Danube", 'philippines': 'El Nido Palawan|Chocolate Hills|Boracay', 'jamaica': "Seven Mile Beach Negril|Dunn's River Falls|Jamaica beach", 'colombia': 'Cartagena walled city|Cocora Valley|Guatapé', 'seychelles': "Anse Source d'Argent|Seychelles beach granite|Praslin", 'russia': "Saint Basil's Cathedral|Saint Petersburg Neva|Church of the Savior on Blood", 'fiji': 'Fiji island|Fiji beach|Mamanuca', 'sweden': 'Gamla stan|Stockholm City Hall|Stockholm skyline', 'oman': 'Sultan Qaboos Grand Mosque|Wadi Shab|Muscat Mutrah', 'taiwan': 'Taipei 101|Jiufen|Sun Moon Lake', 'caribbean': 'Grace Bay|Pitons Saint Lucia|Bahamas beach', 'denmark': 'Nyhavn|Copenhagen|Kronborg', 'french-polynesia': 'Bora Bora|Moorea|Mount Otemanu', 'iceland': 'Skógafoss|Kirkjufell|Jökulsárlón', 'bhutan': 'Paro Taktsang|Punakha Dzong|Bhutan valley', 'rwanda': 'Volcanoes National Park Rwanda|Lake Kivu|mountain gorilla', 'botswana': 'Okavango Delta|Sossusvlei|Victoria Falls', 'montenegro': 'Kotor|Lake Bled|Sveti Stefan', 'uruguay': 'Belize barrier reef|Ambergris Caye|Panama City skyline', 'region-europe': 'Alps lake village|Alpine panorama|Mediterranean coast village', 'region-asia': 'Himalaya|Asian rice terraces|pagoda sunset', 'region-americas': 'Monument Valley|Grand Canyon|Rocky Mountains', 'region-africa': 'African savanna|Serengeti sunset|Namib desert', 'region-middle-east': 'Arabian desert dunes|Wadi Rum|Petra Treasury', 'region-pacific': 'Pacific atoll|Tahiti lagoon|Fiji islands', 'region-indian-ocean': 'tropical island beach|Indian Ocean beach palm|Zanzibar beach'}


def candidates(key: str, words: str, cats: list[str]) -> list[dict]:
    seen, out = set(), []
    places = (PLACES.get(key) or words).split("|")
    queries = []
    for pl in places:
        queries += [f'"{pl}" hastemplate:Assessments', f'"{pl}" hastemplate:QualityImage', f"{pl} hastemplate:QualityImage"]
    for q in queries:
        try:
            pages = search(q, 20)
        except Exception:
            continue
        for p in pages:
            ii = (p.get("imageinfo") or [{}])[0]
            w, h = ii.get("width") or 0, ii.get("height") or 0
            if p["title"] in seen or not w or ii.get("mime") not in ("image/jpeg", "image/png"):
                continue
            if w < 2000 or not (1.3 <= w / h <= 2.1):
                continue
            em = ii.get("extmetadata") or {}
            lic = strip((em.get("LicenseShortName") or {}).get("value", ""))
            if not re.search(r"CC0|CC BY|Public domain|PD", lic, re.I) or "NC" in lic or "ND" in lic:
                continue
            seen.add(p["title"])
            out.append({"title": p["title"], "thumb": ii.get("thumburl"), "w": w, "h": h, "page": ii.get("descriptionurl"),
                        "author": strip((em.get("Artist") or {}).get("value", ""))[:120], "licence": lic})
            if len(out) >= 6:
                return out
            break  # at most one per query, so every place gets a turn
        time.sleep(0.4)
    return out


def fetch(url: str) -> Image.Image:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return Image.open(io.BytesIO(r.read())).convert("RGB")


def crop(im: Image.Image, W: int = 1600, H: int = 1000) -> Image.Image:
    r = W / H
    w, h = im.size
    if w / h > r:
        nw = int(h * r)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / r)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    return im.resize((W, H), Image.LANCZOS)


def main() -> int:
    out = ROOT / "data" / "regional-candidates"
    out.mkdir(parents=True, exist_ok=True)
    if "--final" in sys.argv:
        picks = json.loads((ROOT / "data" / "regional-picks.json").read_text())
        cand = json.loads((out / "candidates.json").read_text())
        dest = ROOT / "data" / "regional-photos"
        dest.mkdir(parents=True, exist_ok=True)
        credits = {}
        for key, idx in picks.items():
            c = cand[key][idx]
            im = crop(fetch(c["thumb"]))
            im.save(dest / f"{key}.jpg", quality=84, optimize=True, progressive=True)
            credits[key] = {k: c[k] for k in ("title", "page", "author", "licence")}
            time.sleep(0.4)
        (ROOT / "data" / "regional-photos.json").write_text(json.dumps({"countries": {d[0]: d[1] for d in DEST}, "credits": credits}, ensure_ascii=False, indent=1))
        return 0
    allc = {}
    for key, _countries, words, cats in DEST:
        cs = candidates(key, words, cats)
        allc[key] = cs
        for i, c in enumerate(cs):
            try:
                im = crop(fetch(c["thumb"]), 480, 300)
                im.save(out / f"{key}_{i}.jpg", quality=80)
            except Exception as e:
                c["error"] = str(e)[:80]
            time.sleep(0.3)
        print(key, len(cs), flush=True)
    (out / "candidates.json").write_text(json.dumps(allc, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
