"""WATER-TEMP-SUMMER spot identity check: the river spots within 50 m of a C1 offset point, with the EA point's label,
type, purposes, grid reference and years, read from the cached EA pages (offline). Record: docs/WATER-TEMP-SUMMER-2026-12.md."""
import glob, json, sys
import numpy as np
import pandas as pd
W = str(__import__('pathlib').Path(__file__).resolve().parents[1]) + '/'
sys.path.insert(0, W + 'scripts')
import water_temp_offset_distance as t
so = t.so
offs = so.load_offsets()
pts = pd.read_parquet(so.wd.POINT_TABLES[0])
pts = pts[pts.point.isin(list(offs))]
spots = pd.concat([pd.read_csv(W + f) for f in ('spots.csv', 'spots-osm.csv')], ignore_index=True)
spots = spots[spots.kind == 'river'].drop_duplicates('id')
km = t.km_between(spots.lat.to_numpy()[:, None], spots.lon.to_numpy()[:, None], pts.lat.to_numpy()[None, :], pts.lon.to_numpy()[None, :])
rows = []
for i, s in enumerate(spots.itertuples(index=False)):
    for j in np.where(km[i] <= 0.05)[0]:
        p = pts.iloc[j]
        rows.append({'spot': s.id, 'name': s.name, 'river': s.river, 'source': s.source, 'slat': s.lat, 'slon': s.lon,
                     'point': p.point, 'group': p.group, 'm': round(km[i, j] * 1000), 'plat': p.lat, 'plon': p.lon,
                     'upstream_km': p.upstream_km, 'offset': offs[p.point]})
r = pd.DataFrame(rows)
want = set(r.point)
labels = {}
for f in sorted(glob.glob('/Users/ethanbuckley/Documents/GitHub/swimsignal-private/water-temperature/ea/fresh_*.csv')) + \
        sorted(glob.glob('/Users/ethanbuckley/Documents/GitHub/swimsignal-private/water-temperature/ea-2026/fresh_*.csv')):
    d = pd.read_csv(f, dtype=str, usecols=lambda c: c in ('samplingPoint.notation', 'samplingPoint.prefLabel', 'samplingPoint.samplingPointType',
                                                            'samplingPoint.easting', 'samplingPoint.northing', 'phenomenonTime', 'samplingPurpose'))
    d = d[d['samplingPoint.notation'].isin(want)]
    for n, g in d.groupby('samplingPoint.notation'):
        L = labels.setdefault(n, {'label': set(), 'type': set(), 'purpose': set(), 'years': set(), 'en': set()})
        L['label'] |= set(g['samplingPoint.prefLabel'])
        L['type'] |= set(g['samplingPoint.samplingPointType'])
        L['purpose'] |= set(g['samplingPurpose'].dropna())
        L['years'] |= set(g['phenomenonTime'].str[:4])
        L['en'] |= set(zip(g['samplingPoint.easting'], g['samplingPoint.northing']))
tr = pd.read_parquet(so.FEATURES, columns=['point', 'type', 'season', 'year'])
n = tr[(tr.type == 'river') & (tr.season == 'train')].groupby('point').agg(n=('year', 'size'), y0=('year', 'min'), y1=('year', 'max'))
pd.set_option('display.width', 250)
for x in r.itertuples(index=False):
    L = labels.get(x.point, {})
    print(f"{x.spot} | {x.name} | {x.river} | {x.source} | pin {x.slat},{x.slon}")
    print(f"   EA {x.point} {sorted(L.get('label', []))} type {sorted(L.get('type', []))} purpose {sorted(L.get('purpose', []))[:4]}")
    print(f"   EN {sorted(L.get('en', []))[:2]} pt {x.plat:.5f},{x.plon:.5f} dist {x.m} m group {x.group[:50]} up {x.upstream_km:.1f} km offset {x.offset:+.2f} "
          f"train rows {n.loc[x.point].to_dict() if x.point in n.index else None} years {min(L.get('years', ['?']))}-{max(L.get('years', ['?']))}")
