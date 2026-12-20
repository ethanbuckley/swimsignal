"""Independent check of which overflows a river page counts, old rule against new (PR #1068).

For every river page planned from the live build, every overflow that either rule counts is classified:
  old_in, new_in        the page code's own answer under the old rule (any stem node, mouth included) and the new one
  fwd_stem              an independent walk DOWN from the overflow, along every outgoing link (distributaries
                        included), within MAX_UPSTREAM_KM: does any path run along a stem link?
  fwd_comp              the same walk: does any path run along any link of the river's own (stem, arms, braids)?
  split                 the walk passed a node with two or more ways out before it entered (some water may go elsewhere)
plus flags for geometry and naming. Writes a CSV per overflow-page pair and prints a summary.
"""
import heapq
import json
import re
import sys

from pathlib import Path as _P

import pandas as pd
from shapely.geometry import Point

from dipcast import config
from dipcast import river_pages as rp
from dipcast.network.rivers import RiverNetwork
from dipcast.overflows import load_overflows
from dipcast.scotland_trial import england_only

LIVE, OUT = sys.argv[1], sys.argv[2]
MAX_M = config.MAX_UPSTREAM_KM * 1000
net = RiverNetwork.load()
g = net.graph
NOW = pd.Timestamp(sys.argv[3]).tz_convert("UTC")
table = rp.with_bng(rp.with_live(england_only(load_overflows(net)), rp.live_table(json.load(open(f"{LIVE}/overflows.geojson")))))
eidx, names = rp.edge_index(net), rp._names(net)
SPILLS = rp.Spills.read(_P(f"{LIVE}/live_history.parquet"), _P(f"{LIVE}/live_latest.parquet"), _P(f"{LIVE}/poll_log.parquet"),
                        set(table["site_id"]), NOW)


def marked(joins):
    for j in joins:
        j.spills = SPILLS.of(j.site_id, j.row)
    rp.mark_recent(joins, NOW)


plan = rp.plan_rivers(net, eidx, names, json.load(open(f"{LIVE}/levels.json")), table, min_overflows=rp.MIN_OVERFLOWS)
geom = net.links.geometry
by_link = table[table["link_id"].map(lambda x: isinstance(x, str) and x in eidx)]


def core(name):
    if not name:
        return None
    n = re.sub(r"^(River|Afon|The)\s+|\s+(River|Brook|Beck|Burn)$", "", name, flags=re.I).strip().upper()
    n = re.sub(r"\s*\(.*\)$", "", n)
    return n if len(n) >= 3 else None


def mentions(text, name):
    c = core(name)
    return bool(c and isinstance(text, str) and re.search(rf"\b{re.escape(c)}\b", text.upper()))


def forward(lid, frac, stem_links, comp):
    """Walk down from the overflow's place on its link: first stem link and first own link reached, and splits."""
    u, v, L = eidx[lid]
    start = (1 - frac) * L
    res = dict(fwd_stem=lid in stem_links, fwd_comp=lid in comp, d_stem=0.0 if lid in stem_links else None,
               d_comp=0.0 if lid in comp else None, split=False, sink_named=None)
    if res["fwd_stem"]:
        return res
    best, heap = {v: start}, [(start, v, False)]
    while heap:
        d, n, split = heapq.heappop(heap)
        if d > best.get(n, 1e18):
            continue
        outs = list(g.successors(n))
        if not outs and res["sink_named"] is None:
            res["sink_named"] = "(dead end)"
        sp = split or len(outs) > 1
        for s in outs:
            e = g.edges[n, s]
            l = e["link"]
            if l in stem_links:
                if res["d_stem"] is None or d < res["d_stem"]:
                    res.update(fwd_stem=True, d_stem=d)
                    res["split"] = split or len(outs) > 1   # a split on the way, or water partly leaving where it enters
                continue   # entered: stop this path
            if l in comp and (res["d_comp"] is None or d < res["d_comp"]):
                res.update(fwd_comp=True, d_comp=d)
            nd = d + e["length"]
            if nd <= MAX_M and nd < best.get(s, 1e18):
                best[s] = nd
                heapq.heappush(heap, (nd, s, sp))
    return res


rows = []
keep_e, keep_m = rp.stem_entries, rp.stem_mouth
for stem, _ in plan:
    stem_links, comp = set(stem.links), stem.comp
    new = {j.site_id: j for j in rp.overflow_joins(net, eidx, names, stem, table)}
    marked(list(new.values()))
    rp.stem_entries, rp.stem_mouth = (lambda net, stem: list(stem.node_km)), (lambda net, stem: None)
    old = {j.site_id: j for j in rp.overflow_joins(net, eidx, names, stem, table)}
    marked(list(old.values()))
    rp.stem_entries, rp.stem_mouth = keep_e, keep_m
    mouth = rp.stem_mouth(net, stem)
    mouth_xy = geom.loc[stem.links[-1]].coords[-1] if stem.links[-1] in geom.index else None
    stem_geom = geom.loc[[l for l in stem.links if l in geom.index]].union_all()
    mouth_outs = len(list(g.successors(mouth))) if mouth else 0
    for sid in set(old) | set(new):
        j = new.get(sid) or old[sid]
        r = j.row
        lid = r["link_id"]
        frac = float(r["frac"]) if pd.notna(r["frac"]) else 1.0
        f = forward(lid, frac, stem_links, comp)
        pt = Point(r["_x"], r["_y"])
        lname = names.get(lid) or ""
        rows.append(dict(
            slug=stem.slug, river=stem.name, end_kind=stem.end_kind, into=stem.into, site_id=sid,
            site_name=r.get("site_name"), company=r.get("company"), live_state=rp.live_state(j),
            link_id=lid, link_name=lname, link_in_comp=lid in comp, link_on_stem=lid in stem_links,
            receiving_watercourse=r.get("receiving_watercourse"),
            old_in=sid in old, new_in=sid in new,
            old_km=round(old[sid].km, 3) if sid in old else None, new_km=round(new[sid].km, 3) if sid in new else None,
            to_stem_m=round((new.get(sid) or old[sid]).to_stem_m),
            fwd_stem=f["fwd_stem"], fwd_comp=f["fwd_comp"],
            fwd_d_stem=None if f["d_stem"] is None else round(f["d_stem"]),
            fwd_d_comp=None if f["d_comp"] is None else round(f["d_comp"]),
            split_before_entry=f["split"],
            at_mouth_old=sid in old and abs(old[sid].km - stem.length_km) < 1e-6,
            straight_to_stem_m=round(stem_geom.distance(pt)),
            straight_to_mouth_m=round(Point(mouth_xy).distance(pt)) if mouth_xy else None,
            snap_dist_m=round(float(r["snap_dist_m"])) if pd.notna(r.get("snap_dist_m")) else None,
            snap_confidence=r.get("snap_confidence"), position_source=r.get("position_source"),
            same_name_off_river=lname == stem.name and lid not in comp,
            rw_names_river=mentions(r.get("receiving_watercourse"), stem.name),
            rw_names_into=mentions(r.get("receiving_watercourse"), stem.into),
            mouth_ways_out=mouth_outs,
        ))
df = pd.DataFrame(rows)
df.to_csv(f"{OUT}/overflow_attribution.csv.gz", index=False)

# ---- summary
s = {}
s["pages"] = df.slug.nunique()
s["pairs_old"], s["pairs_new"] = int(df.old_in.sum()), int(df.new_in.sum())
s["new_not_subset_of_old"] = int((df.new_in & ~df.old_in).sum())
kept, gone = df[df.new_in], df[df.old_in & ~df.new_in]
s["retained"], s["excluded"] = len(kept), len(gone)
# agreement with the independent walk: new rule == (walk enters a stem link) or (walk enters an own arm ending at mouth)
s["retained_walk_enters_stem"] = int(kept.fwd_stem.sum())
s["retained_walk_only_own_arm"] = int((~kept.fwd_stem & kept.fwd_comp).sum())
s["retained_walk_neither"] = int((~kept.fwd_stem & ~kept.fwd_comp).sum())
s["excluded_walk_enters_stem"] = int(gone.fwd_stem.sum())
s["excluded_walk_enters_own_link"] = int(gone.fwd_comp.sum())
s["excluded_all_were_at_mouth_km"] = bool(gone.at_mouth_old.all())
s["retained_split_before_entry"] = int(kept.split_before_entry.sum())
s["retained_within_1km_of_60km_limit"] = int((kept.to_stem_m > MAX_M - 1000).sum())
s["excluded_near_stem_line_250m"] = int((gone.straight_to_stem_m <= 250).sum())
s["excluded_near_mouth_500m"] = int((gone.straight_to_mouth_m <= 500).sum())
s["excluded_rw_names_river"] = int(gone.rw_names_river.sum())
s["excluded_rw_names_river_not_into"] = int((gone.rw_names_river & ~gone.rw_names_into).sum())
s["retained_rw_names_into_not_river"] = int((kept.rw_names_into & ~kept.rw_names_river).sum())
s["excluded_same_name_off_river"] = int(gone.same_name_off_river.sum())
s["retained_same_name_off_river"] = int(kept.same_name_off_river.sum())
s["excluded_spilled_48h"] = int(gone.live_state.isin(["discharging", "recent"]).sum())
s["retained_spilled_48h"] = int(kept.live_state.isin(["discharging", "recent"]).sum())
s["pages_mouth_has_2plus_ways_out"] = int(df.drop_duplicates("slug").mouth_ways_out.ge(2).sum())
s["by_end_kind"] = {k: dict(pages=int(v.slug.nunique()), old=int(v.old_in.sum()), new=int(v.new_in.sum()))
                    for k, v in df.groupby("end_kind")}
json.dump(s, open(f"{OUT}/summary.json", "w"), indent=1)
print(json.dumps(s, indent=1))
