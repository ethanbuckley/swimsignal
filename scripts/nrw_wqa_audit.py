"""NRW Water Quality Archive: which Welsh river points could test a river E. coli model? Off CI; publishes nothing.

Eligibility audit for section 5 of Ethan's December 2026 plan ("Where to find genuinely new test data"). It reads
NRW's archive zips (NRW_DS124903, Open Government Licence v3) and counts, for E. coli:

- river points, their sampling frequency, months, reasons, lab methods and reporting limits;
- the river system each point drains to (the outlet node of the network, as RIVER-UNSEEN's systems.py), and whether
  any place already read in England (ML-COMBINED-V3's places.csv) drains to the same outlet;
- whether the point's rows were already scored (W10 and the soil-moisture Wales check: 2023 onwards in the Wye and
  Carmarthen Bay zips).

**No E. coli result is read as a result.** The only `sample_value` the script keeps is the limit of a row whose sign
is '<' or '>' (a reporting limit, not a measured count). It computes no share over a line, no mean, no median and no
correlation, and writes no sample row.

    DIPCAST_ROOT=<scratch root with data/processed/river_network.pkl, overflows.parquet, wales_annual.parquet> \
    DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache \
        uv run python scripts/nrw_wqa_audit.py english docs/ml-combined/v3/places.csv <out>/english_outlets.csv
        uv run python scripts/nrw_wqa_audit.py audit --wqa <dir of zips> --english <out>/english_outlets.csv --out <dir>
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
FIRST_YEAR = 2012          # before 2012 the archive's bacteria rows count faecal coliforms (WALES-SAMPLE-HISTORY)
SEEN_FROM = pd.Timestamp("2023-01-01")
SEEN_ZIPS = ("Wye_", "Carmarthen_Bay_and_the_Gower_")   # W10 and the soil-moisture Wales check read these, 2023 on
MIN_ROWS = 15              # ML-COMBINED-V3's "place with 15 or more rows"
BACTERIA = re.compile(r"coli|coliform|enterococ|streptococ", re.IGNORECASE)
ECOLI = re.compile(r"^Escherichia coli : Confirmed", re.IGNORECASE)   # the presumptive rows (2011-21) pair with confirmed ones
KEEP = ["station_number", "station_name", "station_type", "easting", "northing", "sampling_datetime",
        "sampling_reason", "reason_group", "sampling_medium", "sampling_mechanism", "parameter_name",
        "method_name", "unit_name", "sign", "deviating_result"]


def _w10():
    spec = importlib.util.spec_from_file_location("check_ecoli_wales", HERE / "check_ecoli_wales.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def outlet(graph, node: str) -> str:
    """As scripts/river_unseen/systems.py: the terminal node downstream; the smallest id if several."""
    seen, stack, ends = {node}, [node], []
    while stack:
        n = stack.pop()
        nxt = list(graph.successors(n))
        if not nxt:
            ends.append(n)
        for s in nxt:
            if s not in seen:
                seen.add(s)
                stack.append(s)
    return min(ends)


def tidal_limit(graph, node: str) -> str:
    """The node where the river reaches tidal water (or its outlet, if it never does): downstream along links that
    are not tidal. Where a braid or a side channel reaches several ends, an end with tidal water below it is
    preferred to a dead end (an inland link with nothing below it), then the smallest id. Rivers that share an estuary (the Taf, Tywi and Gwendraeth in
    Carmarthen Bay; the Wye and the Severn) get different nodes here, though `outlet` joins them."""
    seen, stack, ends = {node}, [node], []
    while stack:
        n = stack.pop()
        nxt = [(v, d.get("form")) for _, v, d in graph.out_edges(n, data=True)]
        inland = [v for v, f in nxt if f != "tidalRiver"]
        if not inland:
            ends.append((0 if nxt else 1, n))   # a node with tidal links below it beats a dead end
        for v in inland:
            if v not in seen:
                seen.add(v)
                stack.append(v)
    return min(ends)[1]


# ---------------------------------------------------------------------------
# England: the outlets of every place earlier reads used
# ---------------------------------------------------------------------------

def english(places_csv: Path, out: Path) -> None:
    from dipcast.model.forecast import _net
    from dipcast.model.transport import locate_pin
    net = _net()
    p = pd.read_csv(places_csv, dtype={"river": str}).fillna({"river": ""})
    rows = []
    for r in p.itertuples():
        pin = locate_pin(net, float(r.lon), float(r.lat), kind_hint="river", river_hint=r.river or None)
        node = pin.trace_node or pin.outlet_node
        rows.append({"place": r.place, "role": r.role, "river": r.river, "lat": r.lat, "lon": r.lon,
                     "mode": pin.mode, "outlet": outlet(net.graph, node) if node else None,
                     "basin": tidal_limit(net.graph, node) if node else None})
    d = pd.DataFrame(rows)
    d.to_csv(out, index=False)
    print("english places", len(d), "| with an outlet", int(d["outlet"].notna().sum()), "| outlets", d["outlet"].nunique())


# ---------------------------------------------------------------------------
# Wales: the archive's bacteria rows, metadata only
# ---------------------------------------------------------------------------

def read_zips(wqa: Path) -> tuple[pd.DataFrame, list[dict]]:
    frames, files = [], []
    paths = sorted(wqa.glob("*_Water_Quality_Archive.zip")) + sorted(wqa.glob("*_Water_Quality_Archive.csv"))
    for z in paths:
        info = {"file": z.name, "bytes": z.stat().st_size}
        if z.suffix == ".zip":
            with zipfile.ZipFile(z) as zf:
                names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
                info["csv_modified"] = "{:04d}-{:02d}-{:02d}".format(*zf.getinfo(names[0]).date_time[:3]) if names else None
                for n in names:
                    with zf.open(n) as f:
                        frames.append(_bacteria(pd.read_csv(f, dtype=str, encoding="utf-8-sig", encoding_errors="replace"), z.name))
        else:
            frames.append(_bacteria(pd.read_csv(z, dtype=str, encoding="utf-8-sig", encoding_errors="replace"), z.name))
        info["bacteria_rows"] = len(frames[-1]) if frames else 0
        files.append(info)
    return pd.concat(frames, ignore_index=True), files


def _bacteria(d: pd.DataFrame, fname: str) -> pd.DataFrame:
    d = d[d["parameter_name"].fillna("").str.contains(BACTERIA)].copy()
    sign = d["sign"].fillna("---").str.strip()
    # The only value kept: the limit printed with '<' or '>'. A plain count is dropped here, unread.
    d["limit"] = np.where(sign.isin(["<", ">"]), pd.to_numeric(d["sample_value"], errors="coerce"), np.nan)
    d["sign"] = sign
    d = d[[c for c in KEEP if c in d] + ["limit"]]
    d["zip"] = fname
    return d


def _to_wgs(e: np.ndarray, n: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    from pyproj import Transformer
    return Transformer.from_crs(27700, 4326, always_xy=True).transform(e, n)


def audit(wqa: Path, english_csv: Path, out: Path) -> None:
    w10 = _w10()
    out.mkdir(parents=True, exist_ok=True)
    raw, files = read_zips(wqa)
    raw["time"] = pd.to_datetime(raw["sampling_datetime"], errors="coerce")
    summary: dict = {"files": files, "bacteria_rows": len(raw)}

    # Every bacteria parameter, method and unit in the archive, all years (names and counts only).
    summary["parameters"] = (raw.groupby(["parameter_name", "method_name", "unit_name"], dropna=False).size()
                             .reset_index(name="rows").sort_values("rows", ascending=False)
                             .astype({"rows": int}).to_dict("records"))
    summary["parameter_years"] = {k: [int(v.min()), int(v.max())] for k, v in
                                  raw.dropna(subset=["time"]).groupby("parameter_name")["time"].apply(lambda t: t.dt.year)
                                  .groupby(level=0)}

    ec = raw[raw["parameter_name"].fillna("").str.contains(ECOLI)].copy()
    summary["ecoli_parameters"] = raw.loc[raw["parameter_name"].fillna("").str.startswith("Escherichia coli"), "parameter_name"].value_counts().to_dict()
    ec = ec[ec["time"].notna() & (ec["time"].dt.year >= FIRST_YEAR)]
    why = {"ecoli_rows_2012_on": len(ec)}
    # The December 2026 export has no station_type column (the October one had). Where a row has a type, W10's
    # rule applies; where it has none, the sampling medium alone decides, and rule 4 (an inland river link within
    # 250 m) removes coastal points.
    st = ec["station_type"].fillna("") if "station_type" in ec else pd.Series("", index=ec.index)
    fresh = (st.str.startswith("FRESHWATER -") | (st == "")) & ~st.str.contains("CANAL|LAND DRAIN", case=False)
    summary["rows_without_station_type"] = int((st == "").sum())
    medium = ec["sampling_medium"].fillna("").isin(w10.RIVER_MEDIA)
    name = ec["station_name"].fillna("")
    discharge = name.str.contains(w10.DISCHARGE_NAME) & ~name.str.contains(w10.UPSTREAM_OF)
    flagged = ec["deviating_result"].fillna("").str.strip().str.lower() == "yes"
    why["by_station_type"] = st.replace("", "(none)").value_counts().to_dict()
    why["by_medium"] = ec["sampling_medium"].fillna("(none)").value_counts().to_dict()
    why["lab_flagged"] = int(flagged.sum())
    why["not_fresh_river_type"] = int((~fresh).sum())
    why["fresh_but_not_river_medium"] = int((fresh & ~medium).sum())
    why["discharge_by_name"] = int((fresh & medium & discharge).sum())
    rv = ec[fresh & medium & ~discharge & ~flagged].copy()
    why["kept_rules_2_3"] = len(rv)
    rv["easting"], rv["northing"] = (pd.to_numeric(rv[c], errors="coerce") for c in ("easting", "northing"))
    rv = rv.dropna(subset=["easting", "northing"])
    rv["lon"], rv["lat"] = _to_wgs(rv["easting"].to_numpy(float), rv["northing"].to_numpy(float))
    rv["seen"] = rv["zip"].str.startswith(SEEN_ZIPS) & (rv["time"] >= SEEN_FROM)
    rv["day"] = rv["time"].dt.normalize()
    summary["screen"] = why

    # One row per station: metadata only.
    def per_station(g: pd.DataFrame) -> pd.Series:
        days = np.sort(g["day"].unique())
        gaps = np.diff(days).astype("timedelta64[D]").astype(int) if len(days) > 1 else np.array([])
        years = g["time"].dt.year
        months = g["time"].dt.month
        return pd.Series({
            "station_name": g["station_name"].iloc[0],
            "station_type": g["station_type"].dropna().iloc[0] if "station_type" in g and g["station_type"].notna().any() else None,
            "medium": "; ".join(sorted(g["sampling_medium"].dropna().unique())),
            "lat": round(float(g["lat"].iloc[0]), 5), "lon": round(float(g["lon"].iloc[0]), 5),
            "zip_catchment": g["zip"].iloc[0].split("_20")[0],
            "rows": len(g), "sample_days": len(days), "first_year": int(years.min()), "last_year": int(years.max()),
            "years_sampled": int(years.nunique()),
            "rows_2023_on": int((g["time"] >= SEEN_FROM).sum()), "rows_seen": int(g["seen"].sum()),
            "may_sep_rows": int(months.between(5, 9).sum()), "oct_apr_rows": int((~months.between(5, 9)).sum()),
            "max_rows_one_year": int(years.value_counts().max()),
            "median_gap_days": float(np.median(gaps)) if len(gaps) else np.nan,
            "reasons": "; ".join(f"{k} ({v})" for k, v in g["sampling_reason"].fillna("(none)").value_counts().items()),
            "methods": "; ".join(f"{k} ({v})" for k, v in g["method_name"].fillna("(none)").value_counts().items()),
            "below_limit_rows": int((g["sign"] == "<").sum()), "above_limit_rows": int((g["sign"] == ">").sum()),
            "below_limits": " ".join(f"<{v:g}" for v in sorted(g.loc[g["sign"] == "<", "limit"].dropna().unique())),
            "above_limits": " ".join(f">{v:g}" for v in sorted(g.loc[g["sign"] == ">", "limit"].dropna().unique())),
        })

    stations = rv.groupby("station_number").apply(per_station, include_groups=False).reset_index()

    # Network: placement (W10 rule 4), river versus stream, Welsh overflows upstream, outlet.
    from dipcast.model.forecast import _net
    net = _net()
    wa = pd.read_parquet(Path(os.environ["DIPCAST_ROOT"]) / "data" / "processed" / "wales_annual.parquet")
    # Welsh-return overflows only (Dŵr Cymru and Hafren Dyfrdwy in Wales). The scratch overflow table was built on an
    # older network key, so English overflows are left out: a count, not a model input, and stated in the record.
    import dipcast.overflows as _ovm
    _load = _ovm.load_overflows
    _ovm.load_overflows = lambda _net: pd.DataFrame(columns=["company", "link_id", "lta_spills", "spill_hours",
                                                             "edm_operational_pct"])
    try:
        ov, ov_info = w10.welsh_overflows(net, wa)
    finally:
        _ovm.load_overflows = _load
    tr, _ = w10.trace_stations(net, ov, stations[["station_number", "station_name", "lat", "lon"]])
    stations = stations.merge(tr, on="station_number", how="left")
    from dipcast.model.transport import locate_pin
    outs, basins = [], []
    for s in stations.itertuples():
        pin = locate_pin(net, float(s.lon), float(s.lat), river_hint=w10.river_hint(s.station_name))
        node = pin.trace_node or pin.outlet_node
        ok = bool(s.on_network and node)
        outs.append(outlet(net.graph, node) if ok else None)
        basins.append(tidal_limit(net.graph, node) if ok else None)
    stations["outlet"], stations["basin"] = outs, basins

    eng = pd.read_csv(english_csv)
    eng_by_outlet = eng.dropna(subset=["outlet"]).groupby("outlet").apply(
        lambda g: "; ".join(f"{p} ({r}, {rv_ or '?'})" for p, r, rv_ in zip(g["place"], g["role"], g["river"].fillna(""), strict=True)),
        include_groups=False)
    stations["english_places_same_outlet"] = stations["outlet"].map(eng_by_outlet)
    eng_by_basin = eng.dropna(subset=["basin"]).groupby("basin")["place"].apply(lambda v: "; ".join(v))
    stations["english_places_same_basin"] = stations["basin"].map(eng_by_basin)
    bon = stations[stations["basin"].notna()]
    border = {b: f"B{i + 1:03d}" for i, b in enumerate(sorted(bon["basin"].unique()))}
    stations["basin_label"] = stations["basin"].map(border)
    stations["basin_main_river"] = stations["basin"].map(bon.sort_values("upstream_km").groupby("basin")["watercourse"].last())
    # System label and the system's main watercourse: the watercourse of its point with most channel upstream.
    on = stations[stations["outlet"].notna()]
    order = {o: i + 1 for i, o in enumerate(sorted(on["outlet"].unique()))}
    stations["system"] = stations["outlet"].map(lambda o: f"W{order[o]:03d}" if o in order else None)
    main = on.sort_values("upstream_km").groupby("outlet")["watercourse"].last()
    stations["system_main_river"] = stations["outlet"].map(main)
    stations.sort_values(["system", "upstream_km"]).to_csv(out / "stations.csv", index=False)

    # Summaries by group, metadata only. Two groupings: `system` (the network outlet, RIVER-UNSEEN's rule, which joins
    # rivers that share an estuary) and `basin` (the tidal limit, which keeps them apart).
    k = stations[stations["on_network"].fillna(False).astype(bool)].copy()
    k["unseen_rows"] = k["rows"] - k["rows_seen"]
    k["unseen_2023_on"] = k["rows_2023_on"] - k["rows_seen"]
    k["followup_rows"] = k["reasons"].str.findall(r"STATUTORY FAILURES \(FOLLOW UPS[^)]*\) \((\d+)\)").map(
        lambda v: sum(int(x) for x in v))
    k["is_river"] = k["river"].fillna(False).astype(bool)
    tiers = {
        "T1_any_point_15_rows": k["rows"] >= MIN_ROWS,
        "T2_river_point_15_rows": k["is_river"] & (k["rows"] >= MIN_ROWS),
        "T3_T2_unseen_not_shared": k["is_river"] & (k["unseen_rows"] >= MIN_ROWS),
        "T4_T3_with_15_rows_2023_on": k["is_river"] & (k["unseen_2023_on"] >= MIN_ROWS),
    }
    for t, m in tiers.items():
        k[t] = m
    summary["stations"] = {
        "river_water_points": len(stations), "on_network": len(k), "rivers_20km_plus": int(k["is_river"].sum()),
        "points_with_seen_rows": int((k["rows_seen"] > 0).sum()),
    }
    summary["tiers"] = {}
    for key, shared_col in (("system", "english_places_same_outlet"), ("basin_label", "english_places_same_basin")):
        k["shared"] = k[shared_col].notna()
        tiers["T3_T2_unseen_not_shared"] = k["is_river"] & (k["unseen_rows"] >= MIN_ROWS) & ~k["shared"]
        tiers["T4_T3_with_15_rows_2023_on"] = k["is_river"] & (k["unseen_2023_on"] >= MIN_ROWS) & ~k["shared"]
        for t, m in tiers.items():   # the CSV keeps the last grouping's tiers: the basin's
            k[t] = m
        main = "system_main_river" if key == "system" else "basin_main_river"
        g = k.groupby(key).agg(main_river=(main, "first"), points=("station_number", "size"),
                               river_points=("is_river", "sum"), rows=("rows", "sum"), rows_seen=("rows_seen", "sum"),
                               followup_rows=("followup_rows", "sum"), max_upstream_km=("upstream_km", "max"),
                               shared_with_england=("shared", "any"), english_places=(shared_col, "first"),
                               first_year=("first_year", "min"), last_year=("last_year", "max"),
                               **{t: (t, "sum") for t in ("T1_any_point_15_rows", "T2_river_point_15_rows")}).reset_index()
        g.sort_values("rows", ascending=False).to_csv(out / f"groups_by_{key}.csv", index=False)
        res = {}
        for t, m in tiers.items():
            sel = k[m]
            res[t] = {"groups": int(sel[key].nunique()), "points": len(sel), "rows": int(sel["rows"].sum()),
                      "unseen_rows": int(sel["unseen_rows"].sum()), "rows_2023_on": int(sel["rows_2023_on"].sum()),
                      "followup_share": round(float(sel["followup_rows"].sum() / max(sel["rows"].sum(), 1)), 3),
                      "may_sep_share": round(float(sel["may_sep_rows"].sum() / max(sel["rows"].sum(), 1)), 3),
                      "median_gap_days": None if sel.empty else float(sel["median_gap_days"].median()),
                      "median_rows_per_point": None if sel.empty else float(sel["rows"].median()),
                      "groups_list": sorted(f"{a} {b}" for a, b in sel.groupby(key)[main].first().items())}
        res["groups_shared_with_england"] = g.loc[g["shared_with_england"], ["main_river", "points", "rows"]].to_dict("records")
        summary["tiers"][key] = res
    k.drop(columns=["shared"]).sort_values(["basin_label", "upstream_km"]).to_csv(out / "stations_placed.csv", index=False)
    by_year = rv.groupby(rv["time"].dt.year).agg(rows=("station_number", "size"), points=("station_number", "nunique"))
    summary["river_rows_by_year"] = {int(y): {"rows": int(r.rows), "points": int(r.points)} for y, r in by_year.iterrows()}
    summary["river_rows_by_month"] = {int(m): int(n) for m, n in rv["time"].dt.month.value_counts().sort_index().items()}
    summary["reasons"] = rv["sampling_reason"].fillna("(none)").value_counts().to_dict()
    summary["methods"] = rv["method_name"].fillna("(none)").value_counts().to_dict()
    summary["units"] = rv["unit_name"].fillna("(none)").value_counts().to_dict()
    summary["signs"] = rv["sign"].value_counts().to_dict()
    summary["limits"] = {s: {f"{v:g}": int(n) for v, n in rv.loc[rv["sign"] == s, "limit"].value_counts().sort_index().items()}
                         for s in ("<", ">")}
    summary["overflows"] = {k_: (int(v) if isinstance(v, (int, np.integer)) else v) for k_, v in ov_info.items()}
    summary["english_outlets_file"] = str(english_csv)
    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print(json.dumps(summary["stations"]))
    for key, res in summary["tiers"].items():
        for t, v in res.items():
            if isinstance(v, dict):
                print(key, t, {a: b for a, b in v.items() if a != "groups_list"})


def main() -> None:
    assert "DIPCAST_ROOT" in os.environ and "DIPCAST_STATE" in os.environ, "set a scratch DIPCAST_ROOT and DIPCAST_STATE"
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("english")
    e.add_argument("places", type=Path)
    e.add_argument("out", type=Path)
    a = sub.add_parser("audit")
    a.add_argument("--wqa", type=Path, required=True)
    a.add_argument("--english", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if args.cmd == "english":
        english(args.places, args.out)
    else:
        audit(args.wqa, args.english, args.out)


if __name__ == "__main__":
    sys.exit(main())
