#!/usr/bin/env python3
"""The lowest return fares people found lately, by month, for the app's route and place pages (Oliver, 2 Jan 2027: "add the flight information with prices").
Free: Aviasales' own price data through our Travelpayouts account. Every day all of it again, so no price is ever kept longer than three days (they allow seven).
One small file per home city: stayodds.com/data/flight-prices/LON.json
{"v":1,"at":"2027-01-02","p":{"BKK":{"u":"2027-01-02","m":{"2027-02":[391,"HU",1,"2027-02-24","2027-03-10"]},"n":[573,"BA","2027-04-06","2027-04-27"]}}}: pounds for one adult there and back;
m = month: price, airline, stops on the way out, the day it leaves and the day it comes back; n = the lowest without stopping. A month nobody looked at is not there: the app says so, it never guesses."""
import datetime as dt, json, os, pathlib, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT = pathlib.Path(__file__).resolve().parents[1]; OUT = ROOT / 'data' / 'flight-prices'
P = json.loads((ROOT / 'data/flight-price-places.json').read_text()); TOKEN = os.environ.get('TRAVELPAYOUTS_API_TOKEN', '')
TODAY = dt.date.today(); END = time.time() + 60 * float(os.environ.get('MINUTES', '62')); gate = threading.Lock(); last = [0.0]; STEP = 1 / float(os.environ.get('RATE', '8')); tally = {}

def ask(path, **q):
    """the answer, {} for nothing found, None when it could not be asked"""
    url = 'https://api.travelpayouts.com/aviasales/v3/' + path + '?' + urllib.parse.urlencode(q)
    for go in range(4):
        if time.time() > END: return None
        with gate:
            wait = last[0] + STEP - time.time()
            if wait > 0: time.sleep(wait)
            last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'X-Access-Token': TOKEN}), timeout=20) as a: j = json.load(a)
            return (j.get('data') or {}) if j.get('success') else None
        except urllib.error.HTTPError as e:
            tally[e.code] = tally.get(e.code, 0) + 1
            if e.code in (400, 404): return {}
            time.sleep(15 if e.code == 429 else 2 * (go + 1))
        except Exception as e:
            tally[type(e).__name__] = tally.get(type(e).__name__, 0) + 1; time.sleep(2 * (go + 1))
    return None

def fair(v): return isinstance(v.get('price'), (int, float)) and 15 <= v['price'] <= 9000 and v.get('airline')
def route(o, d, market):
    q = dict(origin=o, destination=d, currency='gbp', market=market)
    g = ask('grouped_prices', group_by='month', min_trip_duration=4, max_trip_duration=22, **q)
    if g is None: return None
    m = {k: [round(v['price']), v['airline'], v.get('transfers') or 0, v['departure_at'][:10], (v.get('return_at') or '')[:10]] for k, v in sorted(g.items()) if fair(v) and v.get('departure_at', '') >= TODAY.isoformat()}
    if not m: return {}
    n = ask('prices_for_dates', direct='true', one_way='false', sorting='price', limit=12, **q)
    n = next((v for v in n or [] if fair(v) and v.get('return_at') and v['departure_at'][:10] >= TODAY.isoformat() and 3 <= (dt.date.fromisoformat(v['return_at'][:10]) - dt.date.fromisoformat(v['departure_at'][:10])).days <= 31), None)
    r = {'u': TODAY.isoformat(), 'm': m}
    if n: r['n'] = [round(n['price']), n['airline'], n['departure_at'][:10], n['return_at'][:10]]
    return r

def city(o):
    f = OUT / f'{o}.json'; old = json.loads(f.read_text())['p'] if f.exists() else {}; p = {}; asked = 0
    for d in P['to']:
        if d == o: continue
        r = route(o, d, P['from'][o])
        if r is None: # could not be asked today: yesterday's for two more days, then gone
            was = old.get(d)
            if was and (TODAY - dt.date.fromisoformat(was['u'])).days <= 2: p[d] = was
            continue
        asked += 1
        if r: p[d] = r
    if p: f.write_text(json.dumps({'v': 1, 'at': TODAY.isoformat(), 'p': p}, separators=(',', ':')) + '\n')
    elif f.exists() and not asked and (TODAY - dt.date.fromisoformat(json.loads(f.read_text())['at'])).days > 2: f.unlink()
    print(f"{o}: {len(p)} places, {sum(len(x['m']) for x in p.values())} months, {sum('n' in x for x in p.values())} without stopping, asked {asked}", flush=True); return len(p)

if __name__ == '__main__':
    OUT.mkdir(exist_ok=True); who = sys.argv[1:] or list(P['from'])
    with ThreadPoolExecutor(16) as x: got = list(x.map(city, who))
    print('cities', sum(1 for g in got if g), 'routes', sum(got), 'faults', tally)
    sys.exit(0 if sum(got) else 1)
