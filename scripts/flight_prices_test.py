"""One look at the free Aviasales prices (Travelpayouts data service): how many months have a price on 20 routes. Prints prices only, writes nothing."""
import json, os, sys, time, urllib.parse, urllib.request
TOKEN = os.environ['TRAVELPAYOUTS_API_TOKEN']
ROUTES = [x.split('-') for x in 'LON-BKK LON-USM LON-DXB LON-NYC LON-TYO LON-SIN LON-MLE LON-CPT LON-SYD LON-SCL LON-HEL LON-RVN LON-DPS MAN-BKK EDI-DXB NYC-PAR SYD-DPS BER-BKK PAR-MLE BKK-USM'.split()]
def ask(path, **q):
    r = urllib.request.Request('https://api.travelpayouts.com' + path + '?' + urllib.parse.urlencode(q), headers={'X-Access-Token': TOKEN, 'Accept-Encoding': 'identity'})
    try:
        with urllib.request.urlopen(r, timeout=20) as a: return json.load(a)
    except urllib.error.HTTPError as e: return {'http': e.code, 'said': e.read(160).decode('utf8', 'replace')}
    except Exception as e: return {'http': type(e).__name__}
for o, d in ROUTES:
    g = ask('/aviasales/v3/grouped_prices', origin=o, destination=d, currency='gbp', group_by='month', direct='false', min_trip_duration=5, max_trip_duration=21, market='gb')
    data = g.get('data') or {}
    print(o, d, 'return by month:', {k: [v.get('price'), v.get('airline'), v.get('transfers'), (v.get('departure_at') or '')[:10]] for k, v in sorted(data.items())} if data else g)
    time.sleep(0.3)
    n = ask('/aviasales/v3/prices_for_dates', origin=o, destination=d, currency='gbp', direct='true', one_way='false', sorting='price', limit=5, market='gb')
    print('   nonstop:', [[v.get('price'), v.get('airline'), (v.get('departure_at') or '')[:10], (v.get('return_at') or '')[:10]] for v in (n.get('data') or [])] or n)
    time.sleep(0.3)
