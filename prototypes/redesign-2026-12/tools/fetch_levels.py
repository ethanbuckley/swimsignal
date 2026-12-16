"""River levels at the nearest Environment Agency gauge on the same river, for the prototypes' hydrographs.
    python3 tools/fetch_levels.py shared/levels.js
Reads the EA flood-monitoring API (Open Government Licence v3.0). Prototype only."""
import json
import math
import sys
import urllib.request

B = 'https://environment.data.gov.uk/flood-monitoring'
PLACES = {'wharfe-burnsall': (54.047, -1.953, 'Wharfe'), 'lune-crook-o-lune': (54.0699, -2.7457, 'Lune'),
          'bw-ukh1201-09801': (52.19607, 0.11683, 'Cam'), 'bw-uke4100-08901': (53.93189, -1.81618, 'Wharfe')}


def get(u):
    with urllib.request.urlopen(u, timeout=120) as r:
        return json.load(r)


out = {}
for pid, (lat, lon, rv) in PLACES.items():
    try:
        st = get(f'{B}/id/stations?parameter=level&qualifier=Stage&lat={lat}&long={lon}&dist=15')['items']
        st = [x for x in st if rv.lower() in str(x.get('riverName', '')).lower()] or st
        st.sort(key=lambda s: (s['lat'] - lat) ** 2 + ((s['long'] - lon) * math.cos(math.radians(lat))) ** 2)
        s = st[0]
        ref = s['stationReference']
        det = get(f'{B}/id/stations/{ref}')['items']
        sc = det.get('stageScale')
        if isinstance(sc, str):
            sc = get(sc)['items']
        sc = sc if isinstance(sc, dict) else {}
        rd = get(f'{B}/id/stations/{ref}/readings?since=2026-12-08T00:00:00Z&_sorted&_limit=3000')['items']
        rd = sorted((r['dateTime'][:16], r['value']) for r in rd if isinstance(r.get('value'), (int, float)))
        hourly = [x for x in rd if x[0][14:16] == '00']
        km = math.hypot(s['lat'] - lat, (s['long'] - lon) * math.cos(math.radians(lat))) * 111.2
        out[pid] = {'station': s.get('label'), 'river': s.get('riverName'), 'ref': ref, 'km': round(km, 1),
                    'low': sc.get('typicalRangeLow'), 'high': sc.get('typicalRangeHigh'), 'readings': hourly}
        print(pid, s.get('label'), s.get('riverName'), round(km, 1), len(hourly), hourly[-1:], sc.get('typicalRangeLow'), sc.get('typicalRangeHigh'))
    except Exception as e:
        print(pid, 'failed', e)
open(sys.argv[1], 'w').write('/* River levels at the nearest Environment Agency gauge on the same river (flood-monitoring API, '
                             'Open Government Licence v3.0), hourly from 8 December 2026. tools/fetch_levels.py. */\n'
                             'window.SS_LEVELS = ' + json.dumps(out, separators=(',', ':')) + ';\n')
