"""Write river pages (src/dipcast/river_pages.py) for named rivers, from a live build's files (draft, December 2026).

    node scripts/river_page_levels.cjs spots-lite.json 2026-12-14 > levels.json
    DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch>/state PYTHONPATH=src python scripts/make_river_pages.py \
        --overflows overflows.geojson --levels levels.json --generated 2026-12-14T08:11:52Z \
        --history live_history.parquet --latest live_latest.parquet --poll-log poll_log.parquet \
        --sitemap sitemap.xml --out <dir> "River Wharfe" "River Dart" ...

The river network and the overflow table (each overflow's link and place along it) are the build's, read from
DIPCAST_ROOT; the live state of each overflow (discharging, last spill) is the live build's overflows.geojson; the
listed places' levels are levels.js's, worked out by river_page_levels.cjs. Every spill in the window comes from the
poll history of the same build (the state release's live_history.parquet, live_latest.parquet and poll_log.parquet),
through the catchment replay's own code; without --history only each overflow's latest event is drawn. Each river
starts from its listed places:
the river of most of them, when two rivers share the name. Nothing is fetched and nothing under DIPCAST_ROOT is written.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

from dipcast import config
from dipcast import replay
from dipcast import river_pages as rp

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site  # noqa: E402  (the shared header and phone bar)

WATER_HTML = Path(__file__).resolve().parents[1] / "src" / "dipcast" / "site" / "water.html"
FOOT = re.search(r'<footer class="site-foot">.*?</footer>', WATER_HTML.read_text(), re.S).group(0)
from dipcast.network.rivers import RiverNetwork
from dipcast.overflows import load_overflows

# Two rivers share a name: the usual way of telling them apart, by one of their listed places. A draft stand-in;
# all rivers would need a rule (the county the river reaches the sea or another river in, from OS Open Names).
QUALIFIER = {"avon-warleigh-weir": "Bristol", "avon-barton-farm": "Bristol", "bw-ukj3308-19001": "Hampshire",
             "bw-ukk1500-19002": "Hampshire", "osm-wye-chee-dale": "Derbyshire"}

LIVE_COLS = ["status", "data_state", "has_live", "latest_event_start", "latest_event_end", "site_name", "company"]


def live_table(path: Path) -> pd.DataFrame:
    g = json.loads(path.read_text())
    rows = [f["properties"] for f in g["features"]]
    df = pd.DataFrame(rows).set_index("site_id")
    for c in ("latest_event_start", "latest_event_end"):
        df[c] = pd.to_datetime(df[c], utc=True, errors="coerce")
    return df[LIVE_COLS]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("rivers", nargs="+")
    ap.add_argument("--overflows", type=Path, required=True)
    ap.add_argument("--levels", type=Path, required=True)
    ap.add_argument("--generated", required=True, help="the live build's time, which the page calls now")
    ap.add_argument("--sitemap", type=Path, help="the live sitemap, to link overflows that have a page")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--history", type=Path, help="the build's live_history.parquet: every spill in the window")
    ap.add_argument("--latest", type=Path, help="the build's live_latest.parquet (each overflow's current poll)")
    ap.add_argument("--poll-log", type=Path, help="the build's poll_log.parquet (when each feed was read)")
    a = ap.parse_args(argv)

    now = pd.Timestamp(a.generated).tz_convert("UTC")
    net = RiverNetwork.load()
    eidx, names = rp.edge_index(net), rp._names(net)
    table = load_overflows(net)
    live = live_table(a.overflows)
    table = table.drop(columns=[c for c in LIVE_COLS if c in table.columns]).join(live, on="site_id", how="inner")
    levels = json.loads(a.levels.read_text())
    pages = set(re.findall(r"/overflow/([^/<]+)/", a.sitemap.read_text())) if a.sitemap else set()
    spills = None
    if a.history:
        if not (a.latest and a.poll_log):
            ap.error("--history needs --latest and --poll-log from the same build")
        spills = Spills(a.history, a.latest, a.poll_log, set(table["site_id"]), now)

    summary, used = [], set()
    welsh = rp.welsh_names(net)
    english = pd.Series(names).reindex(net.links.index)
    for name in a.rivers:
        seeds = [(k, v) for k, v in levels.items() if v.get("river") == name and v.get("kind") == "river"]
        if not seeds:
            print(f"{name}: no listed place", file=sys.stderr)
            continue
        snaps = {}
        named = net.links[english == name]
        for k, v in seeds:
            # the nearest link carrying the river's name, within 1.5 km of the pin
            pt = rp.Point(*rp.lonlat_to_bng(v["lon"], v["lat"]))
            idx = named.sindex.nearest(pt, return_all=False, max_distance=1500.0) if not named.empty else None
            if idx is None or idx.shape[1] == 0:
                print(f"{name}: {k} is not within 1.5 km of a link of that name", file=sys.stderr)
                continue
            snaps[k] = named.index[idx[1, 0]]
        if not snaps:
            print(f"{name}: no place snaps to a link of that name", file=sys.stderr)
            continue
        groups: list[tuple[set[str], list[str]]] = []      # (river links, its places), one per river of the name
        for k, lid in snaps.items():
            g = next((g for g in groups if lid in g[0]), None)
            if g is None:
                g = (rp.grow_river(net, eidx, names, rp.river_component(net, eidx, names, lid)), [])
                groups.append(g)
            g[1].append(k)
        # a braided river can carry its name on a side channel as well: a group whose places all lie within
        # PLACE_SNAP_M of a longer group's main stem is that river
        stems = [rp.main_stem(net, eidx, names, c, name) for c, _ in groups]
        order = sorted(range(len(groups)), key=lambda i: -stems[i].length_km)
        kept: list[int] = []
        for i in order:
            host = next((j for j in kept if all(rp.place_km(net, stems[j], levels[k]["lon"], levels[k]["lat"], eidx)
                                                is not None for k in groups[i][1])), None)
            if host is None:
                kept.append(i)
            else:
                groups[host][1].extend(groups[i][1])
        print(f"{name}: " + "; ".join(f"{stems[i].length_km:.0f} km, {', '.join(groups[i][1])}" for i in kept),
              file=sys.stderr)
        for i in kept:
            keys, stem = groups[i][1], stems[i]
            if len(kept) == 1:
                keys = []   # one river of the name: no qualifier
            qual = next((QUALIFIER[k] for k in keys if k in QUALIFIER), None)
            stem.title = f"{name} ({qual})" if qual else name
            if rp.slug(stem.title) in used:   # two rivers of the name and no qualifier: the first place names it
                qual = re.sub(rf"^{re.escape(name)}(,| at)\s*", "", levels[keys[0]]["name"])
                stem.title = f"{name} ({qual})"
            stem.welsh = welsh.get(name)
            stem.slug = rp.slug(stem.title)
            if stem.slug in used:
                continue
            used.add(stem.slug)
            write_one(a, net, eidx, names, stem, table, levels, pages, now, summary, spills)
    (a.out / "river" / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    return 0


class Spills:
    """Each overflow's reported spills, as the catchment replay reads them (replay.spill_intervals): its poll history,
    its current poll, and its company's poll gaps in the window."""

    def __init__(self, history: Path, latest: Path, poll_log: Path, sites: set[str], now: pd.Timestamp):
        self.now = now
        # replay.load_history's columns and first_fetched_at, the first poll that saw a state (close_spills)
        cols = ["site_id", "status", "status_start", "latest_event_start", "latest_event_end", "fetched_at", "first_fetched_at"]
        self.by_site = replay.group_history(pd.read_parquet(history, columns=cols), sites)
        cur = pd.read_parquet(latest)
        self.current = {str(r["site_id"]): r for r in cur.to_dict("records")}
        since = now - pd.Timedelta(hours=config.RECENT_SPILL_HOURS)
        self.coverage = replay.poll_coverage(replay.load_poll_log(poll_log), set(cur["company"].dropna()), since, now)

    def of(self, site_id: str, row: dict) -> list[dict]:
        current = self.current.get(site_id, row)
        gaps = replay._gap_spans(self.coverage.get(current.get("company")))
        rows = self.by_site.get(site_id) or []
        return rp.close_spills(replay.spill_intervals(rows, current, self.now, gaps), [*rows, current])


def write_one(a, net, eidx, names, stem, table, levels, pages, now, summary, spills=None) -> None:
    name = stem.name
    joins = rp.overflow_joins(net, eidx, names, stem, table)
    if spills is not None:
        for j in joins:
            j.spills = spills.of(j.site_id, j.row)
    rp.mark_recent(joins, now)
    water = rp.spill_water(joins, stem, now)
    tribs = rp.tributaries(net, eidx, names, stem)
    places = []
    for k, v in levels.items():
        if v.get("kind") != "river" or v.get("river") != name:
            continue
        km = rp.place_km(net, stem, v["lon"], v["lat"], eidx)
        if km is None:
            continue
        short = re.sub(rf"^{re.escape(name)}(,| at| in)\s*|,\s*{re.escape(name)}$", "", v["name"])
        short = re.sub(rf"^{re.escape(name.removeprefix('River '))} at\s+", "", short)
        places.append(dict(id=k, name=short, km=km, level=v.get("level"), days=v.get("days", [])))
    html = build_site.with_phone_nav(rp.page(stem, joins, water, places, tribs, now, pages, FOOT))
    d = a.out / "river" / stem.slug
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(html)
    states = Counter(rp.live_state(j) for j in joins)
    summary.append(dict(river=name, slug=stem.slug, km=round(stem.length_km, 1), into=stem.into,
                        overflows=len(joins), on_river=sum(1 for j in joins if not j.via), states=dict(states),
                        places=[p["name"] for p in places], tributaries=len(tribs),
                        spills_in_window=sum(len(rp.window_spills(j, now)) for j in joins
                                             if rp.live_state(j) in ("discharging", "recent")),
                        water=[w for w in water if w["from_km"] is not None or w["eta_h"] is not None]))
    print(f"{name}: {stem.length_km:.0f} km into {stem.into}, {len(joins)} overflows {dict(states)}, "
          f"{len(places)} places", file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
