"""RIVER-NEIGHBOUR (docs/RIVER-NEIGHBOUR-2026-12.md): does an earlier E. coli result at a connected upstream river
point add information about a river point's day beyond its own history, its own last result, rain and season?

Development evidence on seen rows: every May-to-September F6 row 2012-26 was read before (RIVER-UNSEEN's held-out
2012-22 and development 2023-26 reads, and v3's held-back half). No October-to-April row is fetched or read.

    python rn.py points <raw dir> <out dir>                 # point columns only, no result read
    python rn.py pairs <out dir> <river_network.pkl>        # who is upstream of whom; no result read
    python rn.py gauges <out dir>                           # EA hydrology daily rain for the points' gauges
    python rn.py counts <raw dir> <out dir>                 # eligible rows by date only; no result read
    python rn.py run <raw dir> <out dir> <result.json>      # refuses until the statement and this file are committed

Data: Environment Agency Water Quality Archive and Hydrology API, Open Government Licence v3.0.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
STATEMENT = REPO / "docs" / "RIVER-NEIGHBOUR-2026-12.md"

# Fixed before any result is joined (the statement repeats them).
# RIVER-UNSEEN's kept purposes, word for word from scripts/river_unseen/stage.py (spaces squashed as it does)
PURPOSE_WORDS = {
    "ENVIRONMENTAL MONITORING STATUTORY (EU DIRECTIVES)": "MS",
    "ENVIRONMENTAL MONITORING (GQA & RE ONLY)": "MP",
    "MONITORING (UK GOVT POLICY - NOT GQA OR RE)": "MU",
    "MONITORING (NATIONAL AGENCY POLICY)": "MN",
    "PLANNED INVESTIGATION (LOCAL MONITORING)": "PI",
    "PLANNED INVESTIGATION (NATIONAL AGENCY POLICY)": "PN",
}
MONTHS = (5, 6, 7, 8, 9)
CAP_KM, NEAR_KM = 60.0, 20.0                         # V4's connected and unconnected pair rules, unchanged
LAG_D, WINDOW_D = 3, 14                              # available: sampled 3 to 14 days before the target day
SENS_LAGS = (0, 1, 7)                                # reported only; 0 is a same-day hindsight reference
SHRINK_M = 10                                        # ml-combined-v2's own-history shrinkage
GAUGE_KM = 15.0
SEED, DRAWS = 20261220, 2000
MIN_ROWS, MIN_CLUSTERS = 300, 8
MARGIN = 0.01                                        # practical: 1% of the baseline's mean squared error
K_FOLDS = 5
TZ_NOTE = "times have no zone in the archive; read as UK local time"

HYDRO = "https://environment.data.gov.uk/hydrology"
RAIN_FROM, RAIN_TO = "2012-04-20", "2026-09-30"
CAP_GAUGE_REQ, CAP_GAUGE_BYTES, PACE_S = 400, 120 * 2**20, 1.0  # bytes cap is per call


# ---------------------------------------------------------------- inputs without results

def _pages(raw: Path) -> list[Path]:
    return sorted((raw / "raw").glob("ecoli_F6_*_summer_s*.csv"))


def read_meta(raw: Path) -> pd.DataFrame:
    """Every kept sample's point and time, without its result."""
    cols = ["samplingPoint.notation", "samplingPoint.prefLabel", "samplingPoint.easting", "samplingPoint.northing",
            "phenomenonTime", "samplingPurpose", "sampleMaterialType"]
    df = pd.concat([pd.read_csv(p, usecols=cols, dtype=str) for p in _pages(raw)], ignore_index=True)
    df.columns = ["point", "label", "easting", "northing", "time", "purpose", "material"]
    return keep(df)


def keep(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["material"].str.upper().str.startswith("RIVER", na=False)].copy()
    code = df["purpose"].fillna("").str.upper().str.split().str.join(" ").map(PURPOSE_WORDS)
    df = df[code.notna()].copy()
    df["time"] = pd.to_datetime(df["time"], errors="coerce")
    df = df[df["time"].notna()]
    if not df["time"].dt.month.isin(MONTHS).all():
        raise SystemExit("a row outside May to September reached the reader: stop")
    df["day"] = df["time"].dt.normalize()
    return df


def points(raw: Path, out: Path) -> pd.DataFrame:
    from pyproj import Transformer
    m = read_meta(raw)
    p = (m.groupby("point").agg(label=("label", "first"), easting=("easting", "first"),
                                northing=("northing", "first"), days=("day", "nunique")).reset_index())
    lon, lat = Transformer.from_crs(27700, 4326, always_xy=True).transform(p["easting"].astype(float).to_numpy(),
                                                                           p["northing"].astype(float).to_numpy())
    p["lon"], p["lat"] = lon, lat
    out.mkdir(parents=True, exist_ok=True)
    p.to_parquet(out / "points.parquet")
    print(f"{len(p)} points, {int(p['days'].sum())} point-days (dates only)")
    return p


def pairs(out: Path, net_path: Path) -> pd.DataFrame:
    """V4's map rule on this file's points: (a, b) connected when a is upstream of b within CAP_KM along the river;
    unconnected when neither is upstream of the other and they lie within NEAR_KM in a straight line."""
    sys.path.insert(0, str(REPO / "src"))
    from dipcast import config
    from dipcast.model.transport import locate_pin
    from dipcast.network.rivers import RiverNetwork
    net = RiverNetwork.load(net_path)
    pts = pd.read_parquet(out / "points.parquet")
    pins = {r.point: locate_pin(net, float(r.lon), float(r.lat), kind_hint="river") for r in pts.itertuples()}
    pins = {k: p for k, p in pins.items() if p.mode == "river" and p.snap is not None and p.trace_node is not None}
    cap, length = CAP_KM * 1000.0, net.links["length"]
    rows = []
    for b, pb in pins.items():
        up = net.upstream_edges(pb.trace_node, cap)
        for a, pa in pins.items():
            if a == b:
                continue
            la, fa = pa.snap.link_id, pa.snap.frac
            if la == pb.snap.link_id:
                d = (pb.snap.frac - fa) * float(length.get(la, 0.0)) if fa < pb.snap.frac else None
            elif la in up:
                d = up[la] + (1 - fa) * float(length.get(la, 0.0)) + pb.trace_offset_m
            else:
                d = None
            if d is not None and d <= cap:
                rows.append({"a": a, "b": b, "kind": "connected", "river_km": d / 1000.0,
                             "travel_h": d / config.RIVER_VELOCITY_MS / 3600.0})
    con = pd.DataFrame(rows, columns=["a", "b", "kind", "river_km", "travel_h"])
    linked = set(zip(con["a"], con["b"], strict=True)) | set(zip(con["b"], con["a"], strict=True))
    xy = pts.set_index("point").loc[list(pins)]
    e, n = xy["easting"].astype(float).to_numpy(), xy["northing"].astype(float).to_numpy()
    ids = list(xy.index)
    near = []
    for i, a in enumerate(ids):
        km = np.hypot(e - e[i], n - n[i]) / 1000.0
        for j in np.flatnonzero(km <= NEAR_KM):
            b = ids[j]
            if a != b and (a, b) not in linked:
                near.append({"a": a, "b": b, "kind": "unconnected", "line_km": float(km[j])})
    out_df = pd.concat([con, pd.DataFrame(near)], ignore_index=True)
    out_df["line_km"] = out_df.apply(
        lambda r: float(np.hypot(*(xy.loc[r["a"], ["easting", "northing"]].astype(float).to_numpy()
                                   - xy.loc[r["b"], ["easting", "northing"]].astype(float).to_numpy())) / 1000.0),
        axis=1)
    # River systems: points joined by connected water only (not V4's rule, which also joined unconnected pairs within
    # 20 km and here put 64% of rows in one South West group). Systems are the holdout folds' units.
    parent = {p: p for p in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in zip(con["a"], con["b"], strict=True):
        parent[find(a)] = find(b)
    sq = (xy["easting"].astype(float) // 50000).astype(int).astype(str) + "_" + \
        (xy["northing"].astype(float) // 50000).astype(int).astype(str)
    clusters = pd.DataFrame({"point": ids, "cluster": [find(x) for x in ids], "square": sq.to_numpy()})
    out_df.to_parquet(out / "pairs.parquet")
    clusters.to_parquet(out / "clusters.parquet")
    print(f"placed {len(pins)} of {len(pts)} points; {len(con)} connected, {len(near)} unconnected ordered pairs; "
          f"{clusters['cluster'].nunique()} river systems; {clusters['square'].nunique()} 50 km squares")
    return out_df


def analysis_points(out: Path) -> list[str]:
    """Points placed on a river with at least one partner of either kind."""
    pr = pd.read_parquet(out / "pairs.parquet")
    return sorted(set(pr["a"]) | set(pr["b"]))


def units(out: Path) -> tuple[pd.Series, pd.Series]:
    c = pd.read_parquet(out / "clusters.parquet").set_index("point")
    return c["cluster"], c["square"]


# ---------------------------------------------------------------- rain

def gauges(out: Path, user_agent: str) -> None:
    """Nearest EA hydrology rain gauge with a daily total within GAUGE_KM of each analysis point, and its daily
    totals for RAIN_FROM to RAIN_TO. One request a gauge; every request in rain/ledger.jsonl. Only the nearest
    gauge: the first run also fetched second and third gauges until its 150 MB cap and those files are not read."""
    import httpx
    rain = out / "rain"
    rain.mkdir(exist_ok=True)
    ledger = rain / "ledger.jsonl"
    sent = sum(1 for _ in ledger.open()) if ledger.exists() else 0
    got = 0
    st_file = rain / "stations.json"
    with httpx.Client(timeout=120, headers={"User-Agent": user_agent}) as c:
        if not st_file.exists():
            r = c.get(f"{HYDRO}/id/stations.json", params={"observedProperty": "rainfall", "_limit": 10000})
            sent += 1
            _log(ledger, {"n": sent, "what": "stations", "status": r.status_code, "bytes": len(r.content)})
            r.raise_for_status()
            st_file.write_bytes(r.content)
        items = json.loads(st_file.read_text())["items"]
        st = []
        for s in items:
            daily = [m["@id"] for m in s.get("measures", []) if m.get("period") == 86400]
            if daily and s.get("easting") is not None:
                st.append({"station": s["notation"], "label": s.get("label"), "easting": float(_one(s["easting"])),
                           "northing": float(_one(s["northing"])), "measure": daily[0]})
        st = pd.DataFrame(st)
        pts = pd.read_parquet(out / "points.parquet").set_index("point").loc[analysis_points(out)]
        pick = []
        for p, r in pts.iterrows():
            km = np.hypot(st["easting"] - float(r["easting"]), st["northing"] - float(r["northing"])) / 1000.0
            order = np.argsort(km.to_numpy())[:1]
            pick.append({"point": p, "gauges": [st.iloc[i]["station"] for i in order if km.iloc[i] <= GAUGE_KM],
                         "km": [round(float(km.iloc[i]), 2) for i in order if km.iloc[i] <= GAUGE_KM]})
        pd.DataFrame(pick).to_json(rain / "point_gauges.json", orient="records")
        need = sorted({g for x in pick for g in x["gauges"]})
        mid = st.set_index("station")["measure"]
        last = 0.0
        for g in need:
            f = rain / f"{g}.csv"
            if f.exists():
                continue
            if sent >= CAP_GAUGE_REQ or got >= CAP_GAUGE_BYTES:
                raise SystemExit(f"rain cap reached after {sent} requests")
            time.sleep(max(0.0, PACE_S - (time.monotonic() - last)))
            mid_id = mid[g].rsplit("/", 1)[-1]
            r = c.get(f"{HYDRO}/id/measures/{mid_id}/readings.csv",
                      params={"mineq-date": RAIN_FROM, "max-date": RAIN_TO, "_limit": 100000})
            last, sent, got = time.monotonic(), sent + 1, got + len(r.content)
            _log(ledger, {"n": sent, "what": g, "status": r.status_code, "bytes": len(r.content),
                          "sha256": hashlib.sha256(r.content).hexdigest()})
            if r.status_code in (401, 403, 429):
                raise SystemExit(f"refused {r.status_code} at {g}")
            if r.status_code == 200:
                f.write_bytes(r.content)
    print(f"{len(need)} gauges, {sent} requests")


def _one(v):
    return v[0] if isinstance(v, list) else v


def _log(ledger: Path, row: dict) -> None:
    row["at"] = datetime.now(UTC).isoformat(timespec="seconds")
    with ledger.open("a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def rain_table(out: Path) -> pd.DataFrame:
    """Daily totals by point from its nearest gauge only; a missing day stays missing (the row is then dropped
    for every arm alike)."""
    rain = out / "rain"
    pg = pd.read_json(rain / "point_gauges.json")
    series = {}
    for g in {x[0] for x in pg["gauges"] if len(x)}:
        f = rain / f"{g}.csv"
        if not f.exists() or f.stat().st_size == 0:
            continue
        d = pd.read_csv(f, usecols=["date", "value"])
        series[g] = d.groupby("date")["value"].sum(min_count=1)
    days = pd.date_range("2012-04-20", "2026-09-30", freq="D").strftime("%Y-%m-%d")
    out_rows = {}
    for r in pg.itertuples():
        v = pd.Series(np.nan, index=days)
        for g in r.gauges[:1]:
            if g in series:
                v = v.fillna(series[g].reindex(days))
        out_rows[r.point] = v
    t = pd.DataFrame(out_rows)
    t.index = pd.to_datetime(t.index)
    return t


# ---------------------------------------------------------------- rows

def read_results(raw: Path) -> pd.DataFrame:
    cols = ["samplingPoint.notation", "phenomenonTime", "samplingPurpose", "sampleMaterialType", "result"]
    df = pd.concat([pd.read_csv(p, usecols=cols, dtype=str) for p in _pages(raw)], ignore_index=True)
    df.columns = ["point", "time", "purpose", "material", "result"]
    df = keep(df)
    df["value"] = pd.to_numeric(df["result"].str.replace(r"[<>]", "", regex=True), errors="coerce")
    df = df[df["value"].notna()]
    df["y"] = np.log10(df["value"].clip(lower=1))
    return df.groupby(["point", "day"], as_index=False)["y"].mean()


def point_days(raw: Path, out: Path) -> pd.DataFrame:
    """Dates only (for counts): one row per point and day at analysis points."""
    m = read_meta(raw)
    pts = set(analysis_points(out))
    return m[m["point"].isin(pts)].drop_duplicates(["point", "day"])[["point", "day"]].reset_index(drop=True)


def latest_before(days: pd.DataFrame, partners: dict, t_col="day", lag=LAG_D, window=WINDOW_D) -> pd.DataFrame:
    """For each (point, day) row, the latest partner day in [day - window, day - lag], with its partner. Ties on the
    day go to the partner listed first (nearest along the river or in a straight line)."""
    by_point = {p: np.sort(g[t_col].to_numpy()) for p, g in days.groupby("point")}
    out = []
    for r in days.itertuples():
        best = None
        for q in partners.get(r.point, []):
            arr = by_point.get(q)
            if arr is None:
                continue
            hi = np.datetime64(r.day - pd.Timedelta(days=lag))
            lo = np.datetime64(r.day - pd.Timedelta(days=window))
            i = np.searchsorted(arr, hi, side="right") - 1
            if i >= 0 and arr[i] >= lo and (best is None or arr[i] > best[1]):
                best = (q, arr[i])
        out.append((best[0], pd.Timestamp(best[1])) if best else (None, pd.NaT))
    return pd.DataFrame(out, columns=["partner", "partner_day"], index=days.index)


def partner_lists(out: Path) -> dict:
    pr = pd.read_parquet(out / "pairs.parquet")
    con = pr[pr["kind"] == "connected"]
    unc = pr[pr["kind"] == "unconnected"]
    up = {b: list(g.sort_values("river_km")["a"]) for b, g in con.groupby("b")}
    down = {a: list(g.sort_values("river_km")["b"]) for a, g in con.groupby("a")}
    near = {a: list(g.sort_values("line_km")["b"]) for a, g in unc.groupby("a")}
    return {"up": up, "down": down, "unc": near}


def counts(raw: Path, out: Path) -> dict:
    d = point_days(raw, out)
    pl = partner_lists(out)
    cl, _ = units(out)
    res = {"point_days": int(len(d)), "points": int(d["point"].nunique()), "clusters": int(cl.loc[d["point"]].nunique())}
    for k in ("up", "down", "unc"):
        e = latest_before(d, pl[k])
        ok = e["partner"].notna()
        res[f"eligible_{k}"] = {"rows": int(ok.sum()), "clusters": int(cl.loc[d.loc[ok, "point"]].nunique())}
    eu, ex = latest_before(d, pl["up"])["partner"].notna(), latest_before(d, pl["unc"])["partner"].notna()
    ed = latest_before(d, pl["down"])["partner"].notna()
    res["eligible_up_and_unc"] = int((eu & ex).sum())
    res["eligible_up_and_down"] = int((eu & ed).sum())
    res["rows_at_points_with_an_upstream_partner"] = int(d["point"].isin(pl["up"]).sum())
    (out / "counts.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return res


# ---------------------------------------------------------------- features and scoring

def history(y: pd.DataFrame, lag: int) -> pd.DataFrame:
    """Each point-day's own earlier results on days at least `lag` days before: their sum and count (across all
    earlier years), and its latest such day within WINDOW_D with that day's value."""
    out = []
    for p, g in y.groupby("point"):
        g = g.sort_values("day")
        days, vals = g["day"].to_numpy(), g["y"].to_numpy()
        cs = np.concatenate([[0.0], np.cumsum(vals)])
        for i, (d, _) in enumerate(zip(days, vals, strict=True)):
            # days[:j] are at least `lag` days before; with lag 0 (the same-day reference) strictly earlier days
            j = np.searchsorted(days, d - np.timedelta64(lag, "D"), side="right" if lag > 0 else "left")
            last_val, last_day = np.nan, pd.NaT
            if j > 0 and days[j - 1] >= d - np.timedelta64(WINDOW_D, "D"):
                last_val, last_day = vals[j - 1], days[j - 1]
            out.append((g.index[i], cs[j], j, last_val, last_day))
    h = pd.DataFrame(out, columns=["idx", "h_sum", "h_n", "own_last", "own_last_day"]).set_index("idx")
    return h.reindex(y.index)


def prior_mean(y: pd.DataFrame) -> pd.Series:
    """A point's mean on strictly earlier days, for a partner's deviation on its own day."""
    out = pd.Series(np.nan, index=y.index)
    for _, g in y.groupby("point"):
        g = g.sort_values("day")
        cs = np.cumsum(g["y"].to_numpy())
        n = np.arange(1, len(g) + 1)
        prev = np.concatenate([[np.nan], cs[:-1] / n[:-1]])
        out.loc[g.index] = prev
    return out


def rain_feats(rows: pd.DataFrame, rain: pd.DataFrame) -> pd.DataFrame:
    def total(offsets):
        vals = []
        for r in rows.itertuples():
            if r.point not in rain.columns:
                vals.append(np.nan)
                continue
            s = rain[r.point].reindex([r.day - pd.Timedelta(days=o) for o in offsets])
            vals.append(s.sum() if s.notna().all() else np.nan)
        return np.array(vals)
    return pd.DataFrame({"r1": total([1]), "r23": total([2, 3]), "r47": total([4, 5, 6, 7])}, index=rows.index)


def build(y: pd.DataFrame, rain: pd.DataFrame, pl: dict, lag: int) -> pd.DataFrame:
    rows = y.copy()
    rows = rows.join(history(y, lag))
    rows = rows.join(rain_feats(rows, rain))
    pm = prior_mean(y)
    key = {(p, d): (v, m) for p, d, v, m in zip(y["point"], y["day"], y["y"], pm, strict=True)}
    for k in ("up", "down", "unc"):
        e = latest_before(y, pl[k], lag=lag) if lag > 0 else _same_day(y, pl[k])
        rows[f"{k}_point"], rows[f"{k}_day"] = e["partner"], e["partner_day"]
        dev = []
        for q, d in zip(e["partner"], e["partner_day"], strict=True):
            if q is None or pd.isna(d):
                dev.append(np.nan)
            else:
                v, m = key[(q, pd.Timestamp(d))]
                dev.append(v - m if np.isfinite(m) else np.nan)
        rows[f"{k}_dev"] = dev
    doy = rows["day"].dt.dayofyear.to_numpy()
    rows["s1"], rows["c1"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    return rows


def _same_day(y: pd.DataFrame, partners: dict) -> pd.DataFrame:
    have = set(zip(y["point"], y["day"], strict=True))
    out = []
    for p, d in zip(y["point"], y["day"], strict=True):
        q = next((q for q in partners.get(p, []) if (q, d) in have), None)
        out.append((q, d if q else pd.NaT))
    return pd.DataFrame(out, columns=["partner", "partner_day"], index=y.index)


BASE = ["hist", "own_last", "own_last_missing", "r1", "r23", "r47", "s1", "c1"]


def design(rows: pd.DataFrame, mu: float, extra: list[str]) -> np.ndarray:
    hist = (rows["h_sum"] + SHRINK_M * mu) / (rows["h_n"] + SHRINK_M)
    own = (rows["own_last"] - hist).fillna(0.0)
    cols = {"hist": hist, "own_last": own, "own_last_missing": rows["own_last"].isna().astype(float),
            "r1": np.log1p(rows["r1"]), "r23": np.log1p(rows["r23"]), "r47": np.log1p(rows["r47"]),
            "s1": rows["s1"], "c1": rows["c1"]}
    for k in extra:
        v = rows[k]
        cols[k] = v.fillna(0.0)
        cols[k + "_missing"] = v.isna().astype(float)
    X = pd.DataFrame(cols).to_numpy(float)
    return np.column_stack([np.ones(len(X)), X])


# No residual arm for the unconnected partner: it can sit in another fold, and its out-of-fold prediction would then
# come from a model fitted on the target's fold.
ARMS = {"B": [], "U": ["up_dev"], "D": ["down_dev"], "X": ["unc_dev"], "Ur": ["up_res"], "Dr": ["down_res"]}


def folds(rows: pd.DataFrame, cl: pd.Series) -> np.ndarray:
    """Whole clusters to K_FOLDS folds: clusters in a seeded random order, each to the fold with fewest rows."""
    sizes = rows["point"].map(cl).value_counts()
    order = np.random.default_rng(SEED).permutation(sorted(sizes.index))
    load, assign = np.zeros(K_FOLDS), {}
    for c in order:
        f = int(np.argmin(load))
        assign[c] = f
        load[f] += sizes[c]
    return rows["point"].map(cl).map(assign).to_numpy()


def oof(rows: pd.DataFrame, fold: np.ndarray, extra: list[str]) -> np.ndarray:
    pred = np.full(len(rows), np.nan)
    y = rows["y"].to_numpy()
    for f in range(K_FOLDS):
        tr, te = fold != f, fold == f
        mu = float(y[tr].mean())
        Xtr, Xte = design(rows[tr], mu, extra), design(rows[te], mu, extra)
        beta, *_ = np.linalg.lstsq(Xtr, y[tr], rcond=None)
        pred[te] = Xte @ beta
    return pred


def add_residuals(rows: pd.DataFrame, base_pred: np.ndarray) -> pd.DataFrame:
    """A partner's residual on its day: its result minus the baseline's out-of-fold prediction for that point-day."""
    res = dict(zip(zip(rows["point"], rows["day"], strict=True), rows["y"].to_numpy() - base_pred, strict=True))
    for k in ("up", "down"):
        rows[f"{k}_res"] = [res.get((q, pd.Timestamp(d)), np.nan) if q is not None and not pd.isna(d) else np.nan
                            for q, d in zip(rows[f"{k}_point"], rows[f"{k}_day"], strict=True)]
    return rows


def boot(rows: pd.DataFrame, cl: pd.Series, sq: dict, mask: np.ndarray, pairs_: list[tuple],
         square: pd.Series | None = None) -> dict:
    """Mean squared error differences with 95% intervals from DRAWS resamples of (50 km square, season) blocks:
    nearby rivers share weather, so a square is the unit. `cl` (river systems) is reported."""
    sub = rows[mask]
    block = sub["point"].map(square if square is not None else cl).astype(str) + "|" + sub["day"].dt.year.astype(str)
    ids, inv = np.unique(block.to_numpy(), return_inverse=True)
    rng = np.random.default_rng(SEED)
    sums = {k: np.bincount(inv, weights=v[mask], minlength=len(ids)) for k, v in sq.items()}
    cnt = np.bincount(inv, minlength=len(ids)).astype(float)
    out = {"rows": int(mask.sum()), "blocks": int(len(ids)), "clusters": int(sub["point"].map(cl).nunique())}
    for k in sq:
        out[f"mse_{k}"] = float(sums[k].sum() / cnt.sum())
    draws = rng.integers(0, len(ids), size=(DRAWS, len(ids)))
    for name, terms in pairs_:
        point = sum(sgn * sums[k].sum() for k, sgn in terms) / cnt.sum()
        bs = np.array([sum(sgn * sums[k][d].sum() for k, sgn in terms) / cnt[d].sum() for d in draws])
        out[name] = {"diff": float(point), "low95": float(np.percentile(bs, 2.5)), "high95": float(np.percentile(bs, 97.5))}
    return out


def spearman_within(rows, mask, a, b, min_n=15):
    from scipy.stats import spearmanr
    sub = rows[mask]
    diffs = []
    for _, g in sub.groupby("point"):
        if len(g) >= min_n:
            ra = spearmanr(g[a], g["y"]).correlation
            rb = spearmanr(g[b], g["y"]).correlation
            if np.isfinite(ra) and np.isfinite(rb):
                diffs.append(ra - rb)
    return {"points": len(diffs), "mean_diff": float(np.mean(diffs)) if diffs else None}


def score(rows: pd.DataFrame, cl: pd.Series, square: pd.Series, lag: int) -> dict:
    keep_ = rows[["r1", "r23", "r47"]].notna().all(axis=1)
    rows = rows[keep_].reset_index(drop=True)
    fold = folds(rows, cl)
    pred = {"B": oof(rows, fold, [])}
    rows = add_residuals(rows, pred["B"])
    for k, extra in ARMS.items():
        if k != "B":
            pred[k] = oof(rows, fold, extra)
    y = rows["y"].to_numpy()
    sq = {k: (y - v) ** 2 for k, v in pred.items()}
    has = {k: rows[f"{k}_dev"].notna().to_numpy() for k in ("up", "down", "unc")}
    at_up = rows["point"].isin(set(rows.loc[has["up"], "point"])).to_numpy()
    res = {"lag_days": lag, "rows_with_rain": int(len(rows)), "dropped_no_rain": int((~keep_).sum()),
           "folds": K_FOLDS, "clusters": int(rows["point"].map(cl).nunique())}
    def b(mask, contrasts):
        return boot(rows, cl, sq, mask, contrasts, square)
    res["P_up"] = b(has["up"], [("U_minus_B", [("U", 1), ("B", -1)]),
                                ("Ur_minus_B", [("Ur", 1), ("B", -1)])])
    res["P_unc"] = b(has["unc"], [("X_minus_B", [("X", 1), ("B", -1)])])
    both = has["up"] & has["unc"]
    res["P_up_and_unc"] = b(both, [("U_minus_B", [("U", 1), ("B", -1)]),
                                   ("X_minus_B", [("X", 1), ("B", -1)]),
                                   ("U_minus_X", [("U", 1), ("X", -1)])])
    ud = has["up"] & has["down"]
    res["P_up_and_down"] = b(ud, [("U_minus_D", [("U", 1), ("D", -1)]),
                                  ("Ur_minus_Dr", [("Ur", 1), ("Dr", -1)])])
    res["P_all_at_upstream_points"] = b(at_up, [("U_minus_B", [("U", 1), ("B", -1)])])
    res["spearman_within_P_up"] = spearman_within(rows.assign(pU=pred["U"], pB=pred["B"]), has["up"], "pU", "pB")
    return res


def committed() -> str:
    for p in (Path(__file__), STATEMENT):
        rel = str(p.relative_to(REPO))
        if subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO, capture_output=True).returncode:
            raise SystemExit(f"{rel} is not committed: state the plan first")
        if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=REPO).returncode:
            raise SystemExit(f"{rel} differs from HEAD")
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()


def verdict(p: dict) -> dict:
    u = p["P_up"]["U_minus_B"]
    c1 = u["high95"] < 0
    c2 = -u["diff"] >= MARGIN * p["P_up"]["mse_B"]
    c3 = p["P_up_and_unc"]["U_minus_X"]["high95"] < 0
    return {"C1_adds_information": bool(c1), "C2_practical_1pct": bool(c2), "C3_more_than_unconnected": bool(c3)}


def run(raw: Path, out: Path, result: Path) -> dict:
    head = committed()
    c = json.loads((out / "counts.json").read_text())
    if c["eligible_up"]["rows"] < MIN_ROWS or c["eligible_up"]["clusters"] < MIN_CLUSTERS:
        raise SystemExit("not enough eligible rows or clusters: the statement says stop before scoring")
    y = read_results(raw)
    y = y[y["point"].isin(set(analysis_points(out)))].reset_index(drop=True)
    rain = rain_table(out)
    pl = partner_lists(out)
    cl, square = units(out)
    res = {"step": "river-neighbour", "commit": head, "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "statement": str(STATEMENT.relative_to(REPO)), "inputs": _hashes(raw, out), "counts": c}
    res["primary"] = score(build(y, rain, pl, LAG_D), cl, square, LAG_D)
    res["verdict"] = verdict(res["primary"])
    res["sensitivity"] = {str(lag): score(build(y, rain, pl, lag), cl, square, lag) for lag in SENS_LAGS}
    result.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res["verdict"]))
    return res


def _hashes(raw: Path, out: Path) -> dict:
    h = hashlib.sha256()
    for p in _pages(raw):
        h.update(p.name.encode())
        h.update(hashlib.sha256(p.read_bytes()).digest())
    g = hashlib.sha256()
    for p in sorted((out / "rain").glob("*.csv")):
        g.update(p.name.encode())
        g.update(hashlib.sha256(p.read_bytes()).digest())
    return {"wq_pages": len(_pages(raw)), "wq_pages_sha256": h.hexdigest(), "rain_files_sha256": g.hexdigest(),
            "pairs_sha256": hashlib.sha256((out / "pairs.parquet").read_bytes()).hexdigest()}


def main(argv: list[str]) -> int:
    step = argv[0]
    if step == "points":
        points(Path(argv[1]), Path(argv[2]))
    elif step == "pairs":
        pairs(Path(argv[1]), Path(argv[2]))
    elif step == "gauges":
        sys.path.insert(0, str(REPO / "src"))
        from dipcast import config
        gauges(Path(argv[1]), config.USER_AGENT)
    elif step == "counts":
        counts(Path(argv[1]), Path(argv[2]))
    elif step == "run":
        run(Path(argv[1]), Path(argv[2]), Path(argv[3]))
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
