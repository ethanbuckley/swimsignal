"""Scotland coverage audit, December 2026: how far the free Scottish sources reach, counted by independent river system.

Answers the counting questions in Ethan's per-nation report list for Scotland
(docs/SCOTLAND-COVERAGE-AUDIT-2026-12.md): monitored overflows and their published history, by year and season;
SEPA's river level gauges; the trial's spots; SEPA's bathing waters; and how many independent river systems each
of those covers. It reads files already fetched and makes no request.

A **river system** here is one connected piece of OS Open Rivers, as the site's mended network holds it, with canal
links left out (the Forth and Clyde and Union canals would otherwise join the Forth, the Clyde and the Almond into one
system). Each system usually drains to the sea at one mouth; it is named after the watercourse with most length in it.
Two places in different systems share no river water, so they are independent in the sense the research workflow
needs: neither can leak information about the other through the river. Places in the same system are not independent,
even far apart (Loch Tay and Perth are both in the Tay).

What it reads, all offline:
- the mended river network (`RiverNetwork.load()` under `DIPCAST_ROOT`);
- one stored answer of Scottish Water's near-real-time API (`--sw-api`), snapped by the shadow's own rule
  (`scottish_shadow.overflow_table`: Scotland's marine rule, emergency overflows not forecast);
- Scottish Water's published annual event files as `sw_events_yearly.parquet` and `sw_events.parquet`
  (`ingest/sw_history.py`), already used by Gate A and the 2021 backtest: no unseen outcome is read;
- SEPA's bathing water points and 15-minute river level series list (`--sepa-bw`, `--sepa-levels`), copied by hand
  from SEPA's open services on 15 Dec 2026 into `data/raw/scotland_audit/`;
- `spots-scotland.csv`.

It writes `scotland_coverage_audit.json` (the counts) and `scotland_river_systems.csv` (one row per system that holds
at least one overflow, gauge, spot or inland bathing water) to `--out`. Run from a worktree with a scratch
`DIPCAST_ROOT`, `DIPCAST_STATE` and `DIPCAST_CACHE` (AGENTS.md).
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger("scotland_coverage_audit")

GAUGE_SNAP_M = 250.0          # a gauge sits on its river; a wider snap would reach the wrong burn
COAST_NEAR_KM = 5.0           # monitored overflows this close to a bathing water, straight line, any receiving water
HISTORY_YEARS_MIN = 3         # overflow-years with a published record (events or "no events") to count as history
SEASON = {5, 6, 7, 8, 9}      # May to September: SEPA's season runs 15 May to 15 September
# One gauge on each river Ethan's brief names (15 Dec 2026), used only to find that river's system. A gauge, not a town,
# because a gauge is on the river by construction.
ANCHORS = {
    "Tay (Loch Tay, Tummel, Garry)": "14937",   # Ballathie
    "Spey": "234167",                           # Boat o Brig
    "Aberdeenshire Dee": "234291",              # Park
    "Clyde": "133074",                          # Daldowie
    "Tweed": "9514",                            # Norham
    "Forth (Teith, Allan)": "4638",             # Craigforth
    "Ness (Loch Ness)": "234287",               # Ness-side
    "Leven (Loch Lomond)": "133108",            # Luss
    "Water of Leith (Edinburgh)": "14868",      # Murrayfield
    "Almond (Lothian)": "14869",                # Almondell
    "Don (Aberdeenshire)": "234292",            # Parkhill
    "Nith": "133156",                           # Friars Carse
}


# ------------------------------------------------------------------ river systems
def river_systems(net) -> tuple[dict[str, str], dict[str, str]]:
    """({node: system id}, {system id: name}). A system is a weakly connected piece of the graph with canal edges
    left out; its id is its outlet node (out-degree 0) with the most network above it, and its name is the watercourse name
    with the most length in it ('' if none). Also sets `net._system_km`, each system's total link length."""
    g = net.graph
    parent: dict[str, str] = {}

    def find(a: str) -> str:
        while parent.get(a, a) != a:
            parent[a] = parent.get(parent[a], parent[a])
            a = parent[a]
        return a

    for n in g.nodes:
        parent[n] = n
    for a, b, d in g.edges(data=True):
        if d.get("form") == "canal":
            continue
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    groups: dict[str, list[str]] = {}
    for n in g.nodes:
        groups.setdefault(find(n), []).append(n)
    up = net.upstream_m
    node_sys: dict[str, str] = {}
    names: dict[str, str] = {}
    for members in groups.values():
        outlets = [n for n in members if g.out_degree(n) == 0] or members
        sid = max(outlets, key=lambda n: (up.get(n, 0.0), n))
        for n in members:
            node_sys[n] = sid
        names[sid] = ""
    lk = net.links
    # Names: the watercourse name with the most length in the system (the outlet's own name is often an estuary
    # channel, such as "South Deep" for the Tay). Total length is summed from the links, not from upstream_m, which
    # counts braided reaches more than once.
    lk = lk[lk["form"] != "canal"]                    # a canal belongs to no system (it was left out above)
    sys_of_link = lk["end_node"].map(node_sys)
    named = lk.assign(sys=sys_of_link).dropna(subset=["watercourse_name"])
    best = (named.groupby(["sys", "watercourse_name"])["length"].sum().reset_index()
            .sort_values(["sys", "length"], ascending=[True, False]).drop_duplicates("sys"))
    for sid, nm in zip(best["sys"], best["watercourse_name"]):
        names[sid] = str(nm)
    net._system_km = (lk.assign(sys=sys_of_link).groupby("sys")["length"].sum() / 1000.0).to_dict()
    return node_sys, names


def link_system(net, node_sys: dict[str, str], link_ids: pd.Series) -> pd.Series:
    """The system of each link (its downstream node's); NaN where the link is missing or not in the network."""
    ends = net.links["end_node"]
    return link_ids.map(lambda lid: node_sys.get(ends.get(lid)) if isinstance(lid, str) else np.nan)


# ------------------------------------------------------------------ inputs
def read_psv(path: Path, cols: list[str], header: bool) -> pd.DataFrame:
    return pd.read_csv(path, sep="|", header=0 if header else None, names=None if header else cols, dtype=str)


def sepa_bathing_waters(path: Path) -> pd.DataFrame:
    df = read_psv(path, ["location", "name", "year", "rating", "lat", "lon"], header=False)
    df[["lat", "lon"]] = df[["lat", "lon"]].astype(float)
    return df


def sepa_level_stations(path: Path, as_of: str) -> pd.DataFrame:
    df = read_psv(path, [], header=True).rename(columns={"station_latitude": "lat", "station_longitude": "lon"})
    df[["lat", "lon"]] = df[["lat", "lon"]].astype(float)
    df["current"] = df["to"] >= (pd.Timestamp(as_of) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    return df


def overflow_history(yearly: pd.DataFrame) -> pd.DataFrame:
    """Per overflow: years with a published record ('events' or 'no events'), first and last such year."""
    rec = yearly[yearly["status"].isin(["events", "no events"])]
    out = rec.groupby("site_id")["year"].agg(record_years="nunique", first_year="min", last_year="max")
    return out.reset_index()


def spill_days(events: pd.DataFrame) -> pd.DataFrame:
    """Distinct (overflow, UTC start date) pairs, with year and season: a spill-day by the day an event started.
    Events running past midnight count on their first day only, so this undercounts long events' days."""
    d = events.assign(day=events["event_start"].dt.tz_convert("UTC").dt.date)
    d = d.drop_duplicates(["site_id", "day"])
    d["year"] = pd.to_datetime(d["day"]).dt.year
    d["season"] = np.where(pd.to_datetime(d["day"]).dt.month.isin(SEASON), "may_sep", "oct_apr")
    return d[["site_id", "day", "year", "season"]]


def haversine_km(lat1, lon1, lat2, lon2) -> np.ndarray:
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


# ------------------------------------------------------------------ audit
def audit(net, api_body: dict, api_fetched_at: str, yearly: pd.DataFrame, events: pd.DataFrame, spots: pd.DataFrame,
          bw: pd.DataFrame, levels: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    from dipcast import scottish_shadow
    from dipcast.ingest import scottish_water as sw

    node_sys, names = river_systems(net)
    snap = sw.parse(api_body, pd.Timestamp(api_fetched_at))
    table, _arm = scottish_shadow.overflow_table(net, snap, year=2026)
    table["system"] = link_system(net, node_sys, table["link_id"])
    hist = overflow_history(yearly)
    table = table.merge(hist, on="site_id", how="left")
    table["record_years"] = table["record_years"].fillna(0).astype(int)
    river = table[table["link_id"].notna()]           # snapped to a river or loch, not marine
    fc = river[river["forecast"]]

    # gauges and spots
    s = net.snap_many(levels["lon"].to_numpy(), levels["lat"].to_numpy(), max_m=GAUGE_SNAP_M)
    levels = levels.assign(link_id=s["link_id"].to_numpy())
    levels["system"] = link_system(net, node_sys, levels["link_id"])
    s = net.snap_many(spots["lon"].astype(float).to_numpy(), spots["lat"].astype(float).to_numpy(), max_m=750.0)
    spots = spots.assign(link_id=s["link_id"].to_numpy())
    spots["system"] = link_system(net, node_sys, spots["link_id"])

    # history by year and season, for overflows in the API table (published ids are matched on the API's ids)
    sd = spill_days(events)
    yr = (sd.groupby(["year", "season"]).size().unstack(fill_value=0)
          .assign(overflows=sd.groupby("year")["site_id"].nunique()))
    recs = yearly[yearly["status"].isin(["events", "no events"])].groupby("year")["site_id"].nunique()

    def systems(df) -> int:
        return int(df["system"].dropna().nunique())

    # coastal bathing waters: monitored overflows within COAST_NEAR_KM, straight line, marine ones included
    allpos = table.dropna(subset=["lat", "lon"])
    near = []
    for _, b in bw.iterrows():
        d = haversine_km(b["lat"], b["lon"], allpos["lat"].to_numpy(), allpos["lon"].to_numpy())
        near.append(int((d <= COAST_NEAR_KM).sum()))
    bw = bw.assign(overflows_within_5km=near)
    inland_ids = {"200305", "366986", "125079"}
    coast = bw[~bw["location"].isin(inland_ids)]

    anchors = {}
    for label, st in ANCHORS.items():
        row = levels[levels["station_no"] == st]
        sid = row["system"].iloc[0] if len(row) and isinstance(row["system"].iloc[0], str) else None
        if sid is None:
            anchors[label] = None
            continue
        f = fc[fc["system"] == sid]
        anchors[label] = {
            "system_name": names.get(sid, ""),
            "monitored_overflows_forecastable": int(len(f)),
            "with_history_3y": int((f["record_years"] >= HISTORY_YEARS_MIN).sum()),
            "with_any_history": int((f["record_years"] >= 1).sum()),
            "live_now": int(f["data_state"].eq("live").sum()) if "data_state" in f else None,
            "level_gauges_current": int(levels[(levels["system"] == sid) & levels["current"]].shape[0]),
            "trial_spots": int((spots["system"] == sid).sum()),
        }

    counts = {
        "api_answer": {"fetched_at": api_fetched_at, "assets": int(len(snap)),
                       "by_status": snap["status_text"].value_counts().to_dict(),
                       "by_type": snap["asset_type"].value_counts().to_dict(),
                       "emergency": int(snap["emergency"].sum()),
                       "receiving_waters_named": int(snap["receiving_watercourse"].dropna().str.casefold().nunique())},
        "snapped": {"river_or_loch": int(len(river)), "marine": int(table["abstain"].eq("marine").sum()),
                    "not_snapped": int(table["abstain"].eq("not snapped").sum()),
                    "forecastable": int(len(fc)), "forecastable_systems": systems(fc)},
        "history": {
            "overflows_with_any_record": int(hist["site_id"].nunique()),
            "record_overflows_by_year": {int(k): int(v) for k, v in recs.items()},
            "spill_days_by_year_season": {int(y): {"may_sep": int(r.get("may_sep", 0)), "oct_apr": int(r.get("oct_apr", 0)),
                                                   "overflows_with_a_spill": int(r["overflows"])} for y, r in yr.iterrows()},
            "forecastable_with_history_3y": int((fc["record_years"] >= HISTORY_YEARS_MIN).sum()),
            "forecastable_with_history_3y_systems": systems(fc[fc["record_years"] >= HISTORY_YEARS_MIN]),
            "forecastable_with_any_history": int((fc["record_years"] >= 1).sum()),
            "forecastable_with_any_history_systems": systems(fc[fc["record_years"] >= 1]),
            "forecastable_2025_only": int(((fc["record_years"] == 1) & (fc["first_year"] == 2025)).sum()),
            "forecastable_no_history": int((fc["record_years"] == 0).sum()),
        },
        "sepa_levels": {"series_15min": int(len(levels)), "current": int(levels["current"].sum()),
                        "snapped": int(levels["link_id"].notna().sum()),
                        "systems_current": systems(levels[levels["current"]]),
                        "systems_with_gauge_and_forecastable_overflow": int(len(
                            set(levels.loc[levels["current"], "system"].dropna()) & set(fc["system"].dropna())))},
        "trial_spots": {"spots": int(len(spots)), "systems": systems(spots),
                        "by_system": {names.get(k, k): int(v) for k, v in spots["system"].value_counts().items()}},
        "sepa_bathing_waters": {"waters": int(len(bw)), "inland": int(len(bw) - len(coast)), "coast": int(len(coast)),
                                "ratings": bw["rating"].value_counts().to_dict(), "rating_year": sorted(bw["year"].unique().tolist()),
                                "coast_with_overflow_within_5km": int((coast["overflows_within_5km"] > 0).sum()),
                                "coast_overflows_within_5km_median": float(coast["overflows_within_5km"].median())},
        "named_rivers": anchors,
    }

    # one row per system that holds something
    keys = set(fc["system"].dropna()) | set(levels["system"].dropna()) | set(spots["system"].dropna())
    rows = []
    for sid in keys:
        f = fc[fc["system"] == sid]
        rows.append({"system_id": sid, "name": names.get(sid, ""),
                     "network_km": round(getattr(net, "_system_km", {}).get(sid, 0.0), 1),
                     "forecastable_overflows": len(f),
                     "with_history_3y": int((f["record_years"] >= HISTORY_YEARS_MIN).sum()),
                     "with_any_history": int((f["record_years"] >= 1).sum()),
                     "level_gauges_current": int(levels[(levels["system"] == sid) & levels["current"]].shape[0]),
                     "trial_spots": int((spots["system"] == sid).sum())})
    sysdf = pd.DataFrame(rows).sort_values(["forecastable_overflows", "network_km"], ascending=False)
    counts["systems_listed"] = int(len(sysdf))
    counts["systems_with_10plus_forecastable"] = int((sysdf["forecastable_overflows"] >= 10).sum())
    return counts, sysdf


def main(argv: list[str] | None = None) -> None:
    from dipcast import config
    from dipcast.network.rivers import RiverNetwork

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sw-api", type=Path, required=True, help="a stored answer of Scottish Water's near-real-time API")
    ap.add_argument("--sw-api-fetched-at", required=True, help="when that answer was read (ISO time, UTC)")
    ap.add_argument("--sepa-bw", type=Path, default=Path("data/raw/scotland_audit/sepa_bathing_waters_2026-12-15.psv"))
    ap.add_argument("--sepa-levels", type=Path, default=Path("data/raw/scotland_audit/sepa_level_15min_2026-12-15.psv"))
    ap.add_argument("--as-of", default="2026-12-15")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    net = RiverNetwork.load()
    counts, sysdf = audit(
        net, json.loads(a.sw_api.read_text()), a.sw_api_fetched_at,
        pd.read_parquet(config.PROCESSED / "sw_events_yearly.parquet"),
        pd.read_parquet(config.PROCESSED / "sw_events.parquet"),
        pd.read_csv(Path(__file__).resolve().parents[1] / "spots-scotland.csv", dtype=str),
        sepa_bathing_waters(a.sepa_bw), sepa_level_stations(a.sepa_levels, a.as_of))
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "scotland_coverage_audit.json").write_text(json.dumps(counts, indent=2, default=str) + "\n")
    sysdf.to_csv(a.out / "scotland_river_systems.csv", index=False)
    log.info("wrote %s", a.out)


if __name__ == "__main__":
    main()
