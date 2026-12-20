"""Evidence for each of the 65 conflicts in docs/river-mouth-audit-2026-12 (29 excluded, 36 retained).

Company records only: the live feed (position, receiving watercourse) and the annual returns (position, receiving
water, WFD water body), with the OS Open Rivers network. The EA consents register is not used: the project treats it
as internal use only (docs/AMBITIOUS-RESEARCH-SCOPING-2026-11.md).

For each overflow: where the company says it discharges (feed and every annual return), whether the positions agree,
the link it is snapped to, and the nearest link whose name carries the company's own water (overflows.own_water),
with that link's distance and whether its water enters the page's river (excluded) or the river below (retained).
"""
import json
import sys

import numpy as np
import pandas as pd
from shapely.geometry import Point

from dipcast import river_pages as rp
from dipcast.network.rivers import RiverNetwork, lonlat_to_bng
from dipcast.overflows import _tokens, load_overflows, own_water

AUDIT, OUT = sys.argv[1], sys.argv[2]
net = RiverNetwork.load()
g = net.graph
eidx, names = rp.edge_index(net), rp._names(net)
table = load_overflows(net).set_index("site_id", drop=False)
ar = pd.read_parquet("data/processed/annual_returns.parquet")
links = net.links
alt = links.get("watercourse_name_alternative", pd.Series(None, index=links.index, dtype=object)).fillna("")
link_tokens = {lid: _tokens(n) | _tokens(a) for lid, n, a in zip(links.index, links["watercourse_name"].fillna(""), alt)}
sindex = links.sindex

exc = pd.read_csv(f"{AUDIT}/check_excluded_named_for_this_river.csv").assign(kind="excluded")
ret = pd.read_csv(f"{AUDIT}/check_kept_named_for_river_below_near_mouth.csv").assign(kind="retained")
cases = pd.concat([exc, ret], ignore_index=True)

plans = {}


def stem_of(slug):
    if not plans:
        lv = json.load(open(sys.argv[3]))
        for s, _ in rp.plan_rivers(net, eidx, names, lv, table.reset_index(drop=True), min_overflows=rp.MIN_OVERFLOWS):
            plans[s.slug] = s
    return plans[slug]


def km(a, b):
    return float(np.hypot(a[0] - b[0], a[1] - b[1]))


rows = []
for c in cases.itertuples():
    t = table.loc[c.site_id]
    feed_rw = t["receiving_watercourse"]
    pos_live = lonlat_to_bng(float(t["lon"]), float(t["lat"]))
    a = ar[ar.site_id == c.site_id].sort_values("year")
    ar_rw = "; ".join(f"{int(y)}: {w}" for y, w in zip(a.year, a.receiving_water) if isinstance(w, str))
    ar_wb = a.wfd_waterbody_name.dropna().iloc[-1] if a.wfd_waterbody_name.notna().any() else None
    last = a.dropna(subset=["lat", "lon"]).tail(1)
    d_live_ar = round(km(pos_live, lonlat_to_bng(float(last.lon.iloc[0]), float(last.lat.iloc[0])))) if len(last) else None
    own = own_water(feed_rw)
    ar_own = set().union(*[own_water(w) for w in a.receiving_water.dropna()]) if len(a) else set()
    is_trib = "TRIB" in str(feed_rw).upper()
    pt = Point(*pos_live)
    near = []
    if own:
        for i in sindex.query(pt.buffer(1500)):
            lid = links.index[i]
            if own & link_tokens.get(lid, set()):
                near.append((links.geometry.iloc[i].distance(pt), lid))
    near.sort()
    stem = stem_of(c.slug)
    stem_links = set(stem.links)
    target = None
    if near:
        d, lid = near[0]
        lid_in_comp = lid in stem.comp
        target = dict(own_link=lid, own_link_name=names.get(lid), own_link_m=round(d), own_link_in_page_river=lid_in_comp,
                      own_link_on_stem=lid in stem_links)
    rows.append(dict(kind=c.kind, slug=c.slug, river=c.river, into=c.into, site_id=c.site_id, site_name=c.site_name,
                     company=c.company, live_state=c.live_state, feed_receiving=feed_rw, ar_receiving=ar_rw,
                     ar_waterbody=ar_wb, feed_vs_ar_m=d_live_ar, position_source=t.get("position_source"),
                     feed_says_trib=is_trib, own_words=" ".join(sorted(own)), ar_agrees=bool(own & ar_own) if own else None,
                     snapped_link_name=c.link_name, snap_m=c.snap_dist_m, to_mouth_m=c.straight_to_mouth_m,
                     **(target or dict(own_link=None, own_link_name=None, own_link_m=None, own_link_in_page_river=None,
                                       own_link_on_stem=None))))
df = pd.DataFrame(rows)
df.to_csv(f"{OUT}/conflict_evidence.csv", index=False)
pd.set_option("display.width", 260); pd.set_option("display.max_colwidth", 30)
print(df[["kind", "slug", "site_id", "feed_receiving", "ar_receiving", "feed_vs_ar_m", "feed_says_trib", "ar_agrees",
          "snapped_link_name", "snap_m", "own_link_name", "own_link_m", "own_link_in_page_river"]].to_string(index=False))
