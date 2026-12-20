"""Distributaries and representative pages, for the PR #1068 review.

For each retained overflow whose downstream walk passed a split, does some of its water have a path that never runs along
a stem link within MAX_UPSTREAM_KM (it leaves the river's catchment), or do all paths enter (a braid)? And the pages whose
mouth node has two or more ways out.
"""
import json
import sys

import pandas as pd

from dipcast import config
from dipcast import river_pages as rp
from dipcast.network.rivers import RiverNetwork
from dipcast.overflows import load_overflows
from dipcast.scotland_trial import england_only

LIVE, OUT = sys.argv[1], sys.argv[2]
MAX_M = config.MAX_UPSTREAM_KM * 1000
net = RiverNetwork.load()
g = net.graph
table = rp.with_bng(england_only(load_overflows(net)))
eidx, names = rp.edge_index(net), rp._names(net)
plan = {s.slug: s for s, _ in rp.plan_rivers(net, eidx, names, json.load(open(f"{LIVE}/levels.json")), table, min_overflows=rp.MIN_OVERFLOWS)}
df = pd.read_csv(f"{OUT}/overflow_attribution.csv.gz")
sp = df[df.new_in & df.split_before_entry]


_reach = {}


def reaches_river(stem):
    """Every node with some path, of any length, into the stem or an own arm into the mouth (cached per page)."""
    if stem.slug not in _reach:
        mouth = rp.stem_mouth(net, stem)
        seeds = set(rp.stem_entries(net, stem)) | {p for p in (g.predecessors(mouth) if mouth else ())
                                                    if rp.own_arm_to_mouth(stem, g.edges[p, mouth]["link"], mouth, mouth)}
        seen, stack = set(seeds), list(seeds)
        while stack:
            n = stack.pop()
            for p in g.predecessors(n):
                if p not in seen:
                    seen.add(p)
                    stack.append(p)
        _reach[stem.slug] = seen
    return _reach[stem.slug]


def escapes(lid, frac, stem):
    """True when some water from the overflow can take a path down from which the river cannot be reached at all (a
    distributary to another catchment, or a dead end in the network), before it enters the river."""
    stem_links, mouth = set(stem.links), rp.stem_mouth(net, stem)
    if lid in stem_links:
        return False
    u, v, L = eidx[lid]
    if rp.own_arm_to_mouth(stem, lid, v, mouth):
        return False
    R = reaches_river(stem)
    seen, stack = set(), [v]
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        if n not in R:
            return True
        for s in g.successors(n):
            l = g.edges[n, s]["link"]
            if l in stem_links or rp.own_arm_to_mouth(stem, l, s, mouth):
                continue
            if s not in R:
                return True
            stack.append(s)
    return False


res = []
for r in sp.itertuples():
    stem = plan[r.slug]
    row = table.loc[table.site_id == r.site_id].iloc[0]
    frac = float(row["frac"]) if pd.notna(row["frac"]) else 1.0
    res.append(escapes(r.link_id, frac, stem))
sp = sp.assign(some_water_escapes=res)
sp.to_csv(f"{OUT}/retained_with_split.csv", index=False)
mouths = []
for slug, stem in plan.items():
    m = rp.stem_mouth(net, stem)
    outs = list(g.successors(m)) if m else []
    if len(outs) >= 2:
        mouths.append(dict(slug=slug, end_kind=stem.end_kind, into=stem.into,
                           ways_out=[names.get(g.edges[m, s]["link"]) or "(unnamed)" for s in outs]))
out = dict(retained_split=len(sp), escapes=int(sp.some_water_escapes.sum()), escape_pages=int(sp[sp.some_water_escapes].slug.nunique()),
           escape_spilled_48h=int(sp[sp.some_water_escapes].live_state.isin(["discharging", "recent"]).sum()),
           mouth_with_2plus_ways_out=mouths)
json.dump(out, open(f"{OUT}/splits_summary.json", "w"), indent=1)
print(json.dumps(out, indent=1))
print(sp[sp.some_water_escapes].groupby("slug").size().sort_values(ascending=False).head(15).to_string())
