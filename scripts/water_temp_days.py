"""WATER-TEMP-DAYS: the water-temperature estimate for the next four days, scored as a frozen-method backtest.
Statement, pushed before any request or reading: docs/WATER-TEMP-DAYS-2026-12.md (commit 48a6d4ce).

The estimate is water_temp.estimate_any, called as the build calls it, with the air a build at 06:00 Europe/London on
day T - k would have held: the latest run for hours up to then, Open-Meteo's previous-runs forecasts after it. Nothing
is refitted. Stages, from this Mac, never CI, with scratch DIPCAST_ROOT and DIPCAST_STATE:

    python scripts/water_temp_days.py ea    --out ~/dipcast-scratch/water-temp-days [--fetch]
    python scripts/water_temp_days.py plan  --out ...      # cells; reads which point was sampled when, no result
    python scripts/water_temp_days.py air   --out ... [--dry-run]
    python scripts/water_temp_days.py build --out ... --work <scratch>   # estimates; no result read
    python scripts/water_temp_days.py score --out ... --work <scratch>   # the only stage that reads a result
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (REPO / "src", HERE, HERE / "water_temperature_model_eval", HERE / "coastal_c1"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

STATEMENT = REPO / "docs" / "WATER-TEMP-DAYS-2026-12.md"
STATEMENT_COMMIT = "48a6d4ce"
MODEL_FILE = REPO / "data" / "processed" / "water_temp_model.json"
WINTER_FILE = REPO / "data" / "processed" / "water_temp_winter.json"
CODE_FILE = REPO / "src" / "dipcast" / "model" / "water_temp.py"
FROZEN = {CODE_FILE: "29306b88330f064e478fd8fda224ef4f53a14d50943d74cbc11acd35133cd139",
          MODEL_FILE: "637674ae2b60631d0589a9eceec1ef4fd7fc9ed21d344c397dff7820e0e2087d",
          WINTER_FILE: "4444fa139d1d36b7644f462177ada0c187fba12e92c275b8caeb2ff0c1f8764d"}
PRIVATE = Path.home() / "Documents" / "GitHub" / "swimsignal-private" / "water-temperature"
POINT_TABLES = (PRIVATE / "work" / "points.parquet", PRIVATE / "lake-test" / "work" / "points.parquet")
SUMMER_EA = PRIVATE / "ea-2026"
TZ = "Europe/London"

WINTER_RANGES = (("2026-10-01", "2026-11-01"), ("2026-11-01", "2026-12-01"), ("2026-12-01", "2026-12-11"))
EA_CAP, EA_MAX_BYTES, EA_MAX_PAGES = 40, 200 * 1024 * 1024, 12
SUMMER_MONTHS, WINTER_MONTHS = (5, 6, 7, 8, 9), (10, 11, 12)
LAST_DAY = "2026-12-10"

CELLS_MAX, LAKE_CELLS_MAX = 200, 50
AIR_START, AIR_END = "2026-03-28", "2026-12-10"
URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
FORECAST_DAYS = (1, 2, 3, 4, 5)
VARS = ("temperature_2m", *(f"temperature_2m_previous_day{k}" for k in FORECAST_DAYS))
BATCH, PACE_S, DAILY_CAP = 5, 10.0, 2300.0
FIRST_DAY = date(2026, 12, 11)
ISSUE_HOUR = 6                      # 06:00 Europe/London

LEADS = (0, 1, 2, 3, 4)
SEED, DRAWS = 20261211, 2000
GATE_GROUPS, GATE_ROWS = 30, 300
A_MAX_C = 3.0                       # condition A: the upper end of G_k's interval
B_MARGIN_C = 0.10                   # condition B: RMSE minus persistence's, upper end
Q = 0.90


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def check_frozen() -> None:
    for p, want in FROZEN.items():
        got = sha256(p)
        if got != want:
            raise SystemExit(f"{p.relative_to(REPO)} is {got[:12]}, not the stated {want[:12]}: refusing")


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def cell_hash(cell: str) -> str:
    return hashlib.sha256(f"water-temp-days:{cell}".encode()).hexdigest()


def choose_cells(rows: pd.DataFrame) -> dict:
    """Cells with a row (columns type, cell): lake cells first in hash order up to LAKE_CELLS_MAX, then river cells in
    hash order up to CELLS_MAX in all. A cell with both counts as a lake cell."""
    lake = sorted(rows.loc[rows["type"].eq("lake"), "cell"].unique(), key=cell_hash)
    river = sorted(set(rows.loc[rows["type"].eq("river"), "cell"].unique()) - set(lake), key=cell_hash)
    lp = lake[:LAKE_CELLS_MAX]
    rp = river[:CELLS_MAX - len(lp)]
    return {"lake_cells": lp, "river_cells": rp, "cells": sorted(lp + rp),
            "candidates": {"lake": len(lake), "river": len(river)}}


def issue_time(day) -> pd.Timestamp:
    """06:00 Europe/London on `day`, in UTC."""
    d = pd.Timestamp(pd.Timestamp(day).date())
    return (d + pd.Timedelta(hours=ISSUE_HOUR)).tz_localize(TZ).tz_convert("UTC")


def issued(air: pd.DataFrame, issue: pd.Timestamp) -> pd.DataFrame:
    """The hourly air a build at `issue` would hold: lead0 (the latest run) for hours at or before it; after it the
    forecast issued N days before the hour, N = ceil(hours from issue / 24), from lead1 to lead5; NaN beyond.
    `air` has time (UTC) and lead0 to lead5. Returns time and air_c, as water_temp.daily_air reads them."""
    t = air["time"]
    dh = (t - issue).dt.total_seconds().to_numpy() / 3600.0
    n = np.where(dh <= 0, 0, np.ceil(dh / 24.0)).astype(int)
    vals = np.full(len(air), np.nan)
    for k in range(0, 6):
        m = n == k
        vals[m] = air[f"lead{k}"].to_numpy(float)[m]
    return pd.DataFrame({"time": t.reset_index(drop=True), "air_c": vals})


def wquantile(x: np.ndarray, w: np.ndarray, q: float) -> float:
    """The weighted q-quantile: the smallest x whose cumulative weight reaches q of the total."""
    x, w = np.asarray(x, float), np.asarray(w, float)
    o = np.argsort(x)
    c = np.cumsum(w[o])
    if c[-1] <= 0:
        return float("nan")
    return float(x[o][np.searchsorted(c, q * c[-1])])


def wrmse(e: np.ndarray, w: np.ndarray) -> float:
    return float(math.sqrt((w * e * e).sum() / w.sum()))


def two_way(groups, blocks, errs: dict[str, np.ndarray], refs: dict[str, str], draws: int = DRAWS,
            seed: int = SEED) -> dict:
    """For each key in errs: the 90th percentile of |e| (G) and the RMSE, point and 95% interval; for each pair in refs
    (key -> reference key), the RMSE difference key minus reference. A two-way cluster bootstrap: groups and blocks
    drawn with replacement independently, a row weighted by its group's count times its block's count."""
    gc, gu = pd.factorize(pd.Series(groups).astype(str))
    bc, bu = pd.factorize(pd.Series(blocks).astype(str))
    rng = np.random.default_rng(seed)
    keys = list(errs)
    G = {k: np.empty(draws) for k in keys}
    R = {k: np.empty(draws) for k in keys}
    for i in range(draws):
        wg = np.bincount(rng.integers(0, len(gu), len(gu)), minlength=len(gu)).astype(float)
        wb = np.bincount(rng.integers(0, len(bu), len(bu)), minlength=len(bu)).astype(float)
        w = wg[gc] * wb[bc]
        for k in keys:
            if w.sum() == 0:
                G[k][i] = R[k][i] = np.nan
                continue
            e = errs[k]
            G[k][i] = wquantile(np.abs(e), w, Q)
            R[k][i] = wrmse(e, w)
    out = {}
    ones = np.ones(len(gc))
    for k in keys:
        e = errs[k]
        out[k] = {"g90": wquantile(np.abs(e), ones, Q), "g90_lo": float(np.nanpercentile(G[k], 2.5)),
                  "g90_hi": float(np.nanpercentile(G[k], 97.5)), "rmse": wrmse(e, ones),
                  "rmse_lo": float(np.nanpercentile(R[k], 2.5)), "rmse_hi": float(np.nanpercentile(R[k], 97.5)),
                  "bias": float(np.mean(e)), "mae": float(np.mean(np.abs(e))),
                  "within_2": float(np.mean(np.abs(e) <= 2)), "within_3": float(np.mean(np.abs(e) <= 3))}
    for k, ref in refs.items():
        d = R[k] - R[ref]
        out[f"{k}-{ref}"] = {"rmse_diff": out[k]["rmse"] - out[ref]["rmse"],
                             "lo": float(np.nanpercentile(d, 2.5)), "hi": float(np.nanpercentile(d, 97.5))}
    return out


def lead_verdict(g90_hi: float, diff_hi: float) -> dict:
    a = bool(g90_hi <= A_MAX_C)
    b = bool(diff_hi <= B_MARGIN_C)
    return {"A": a, "B": b, "holds": a and b, "give_or_take": int(math.ceil(g90_hi)) if a else None}


def leads_shown(verdicts: dict[int, dict]) -> int:
    """The last lead L such that leads 1 to L all hold (0 if lead 1 does not)."""
    last = 0
    for k in sorted(verdicts):
        if not verdicts[k]["holds"]:
            break
        last = k
    return last


# ------------------------------------------------------------------ EA readings
def ea_rows(folder: Path, months: tuple, with_result: bool) -> tuple[pd.DataFrame, dict]:
    """The winter backtest's cleaning (one row per point and local day), for the given months."""
    import water_temp_winter_backtest as wtb
    raw = wtb.read_ea(folder, with_result=with_result)
    keep = wtb.WINTER_MONTHS
    try:
        wtb.WINTER_MONTHS = tuple(months)
        rows, counts = wtb.winter_rows(raw, with_result=with_result)
    finally:
        wtb.WINTER_MONTHS = keep
    return rows.drop(columns=["winter"]), counts


def all_rows(out: Path, with_result: bool) -> tuple[pd.DataFrame, dict]:
    import water_temp_winter_backtest as wtb
    s, cs = ea_rows(SUMMER_EA, SUMMER_MONTHS, with_result)
    w, cw = ea_rows(out / "ea", WINTER_MONTHS, with_result)
    s = s[s["date"].dt.year.eq(2026)].assign(season="summer")
    w = w[w["date"].dt.year.eq(2026) & (w["date"] <= pd.Timestamp(LAST_DAY))].assign(season="winter")
    pts = wtb.load_points(list(POINT_TABLES))
    rows = pd.concat([s, w], ignore_index=True).merge(
        pts[["point", "type", "cell", "group", "upstream_km", "lake_area_km2"]], on="point", how="inner")
    return rows, {"summer": cs, "winter": cw, "points_matched_rows": int(len(rows))}


def cmd_ea(out: Path, fetch: bool) -> None:
    import wt_fetch as wf
    c = wf.EAClient(out / "ea", fetch, max_requests=EA_CAP, max_bytes=EA_MAX_BYTES)
    pages = rows = 0
    for date_from, date_to in WINTER_RANGES:
        for k in range(EA_MAX_PAGES + 1):
            if k == EA_MAX_PAGES:
                raise wf.Stop(f"{date_from}: more than {EA_MAX_PAGES} pages")
            n = wf.data_rows(c.page("fresh", date_from, date_to, k * wf.PAGE))
            pages, rows = pages + 1, rows + n
            if n < wf.PAGE:
                break
    print(json.dumps({"pages": pages, "rows": rows, "requests_in_log": c.n, "bytes_in_log": c.bytes}))


def cmd_plan(out: Path) -> None:
    rows, counts = all_rows(out, with_result=False)
    plan = choose_cells(rows)
    plan["counts"] = counts
    plan["rows_in_cells"] = {s: {t: int(((rows["season"] == s) & (rows["type"] == t)
                                          & rows["cell"].isin(plan["cells"])).sum()) for t in ("river", "lake")}
                             for s in ("summer", "winter")}
    plan["inputs"] = {str(p): sha256(p) for p in POINT_TABLES}
    (out / "plan.json").write_text(json.dumps(plan, indent=1) + "\n")
    print(json.dumps({k: plan[k] for k in ("candidates", "rows_in_cells")}), len(plan["cells"]), "cells")


# ------------------------------------------------------------------ Open-Meteo previous runs
def _plan_cells(out: Path) -> list[tuple[float, float]]:
    plan = json.loads((out / "plan.json").read_text())
    return [(float(c.split("_")[0]), float(c.split("_")[1])) for c in plan["cells"]]


def statement_pushed() -> bool:
    rel = str(STATEMENT.relative_to(REPO))
    git = ["git", "-C", str(REPO)]
    if subprocess.run(git + ["status", "--porcelain", rel], capture_output=True, text=True).stdout.strip():
        return False
    last = subprocess.run(git + ["log", "-1", "--format=%H", "--", rel], capture_output=True, text=True).stdout.strip()
    remote = subprocess.run(git + ["branch", "-r", "--contains", last], capture_output=True, text=True).stdout
    return bool(last and remote.strip())


def install(out: Path) -> None:
    """Point the coastal fetch's run (ledger, cap, refusal rule, retries, resume) at this fetch."""
    import fetch_rain as base
    days = (date.fromisoformat(AIR_END) - date.fromisoformat(AIR_START)).days + 1

    def season_days(_s):
        return AIR_START, AIR_END, days

    def job_weight(_s, chunk):
        return base.call_weight(len(chunk), days, variables=len(VARS))

    def params(_s, chunk):
        return {"latitude": ",".join(f"{c[0]:.3f}" for c in chunk),
                "longitude": ",".join(f"{c[1]:.3f}" for c in chunk),
                "start_date": AIR_START, "end_date": AIR_END, "hourly": ",".join(VARS), "timezone": "UTC"}

    def frames(body, _s, chunk):
        data = json.loads(body)
        items = data if isinstance(data, list) else [data]
        if len(items) != len(chunk):
            raise ValueError(f"{len(items)} locations in the answer for {len(chunk)} asked")
        want = pd.date_range(AIR_START, periods=days * 24, freq="h", tz="UTC")
        fs = []
        for (cl, cn), it in zip(chunk, items, strict=True):
            h = it["hourly"]
            t = pd.to_datetime(h["time"], utc=True)
            if len(t) != len(want) or not (t == want).all():
                raise ValueError(f"cell {base.cell_key(cl, cn)}: {len(t)} hours, expected {len(want)}")
            cols = {"cell_lat": cl, "cell_lon": cn, "time": t}
            for k, v in enumerate(VARS):
                a = np.array([np.nan if x is None else x for x in h[v]], dtype=float)
                if len(a) != len(want):
                    raise ValueError(f"cell {base.cell_key(cl, cn)}: {v} has {len(a)} hours")
                cols[f"lead{k}"] = a
            cols["elevation_m"] = float(it["elevation"]) if isinstance(it.get("elevation"), (int, float)) else np.nan
            cols["grid_lat"], cols["grid_lon"] = float(it.get("latitude", np.nan)), float(it.get("longitude", np.nan))
            fs.append(pd.DataFrame(cols))
        return fs

    base.URL, base.SEASONS, base.BATCH, base.PACE_S, base.FIRST_DAY = URL, (2026,), BATCH, PACE_S, FIRST_DAY
    base.FIT_SEASONS, base.BACKTEST_SEASONS = (2026,), ()
    base.MODEL = "previous runs, default model"
    base.USER_AGENT = "swimsignal-research (water temperature days, previous runs)"
    base.season_days, base.job_weight, base.params, base.frames = season_days, job_weight, params, frames
    base.cells = lambda _sites=None: _plan_cells(out)


def cmd_air(out: Path, dry_run: bool) -> int:
    import fetch_rain as base
    install(out)
    cells = _plan_cells(out)
    left = base.todo(out / "air", cells)
    w = sum(base.job_weight(s, c) for s, c in left)
    print(f"{len(cells)} cells, {len(left)} requests left, {w:.1f} weighted calls; cap {DAILY_CAP:.0f} a UTC day")
    if dry_run:
        return 0
    if not statement_pushed():
        print("The statement is not committed and pushed: no request sent.")
        return 2
    (out / "air").mkdir(parents=True, exist_ok=True)
    return base.run(out / "air", cap=DAILY_CAP)


def load_air(out: Path, cell: str) -> pd.DataFrame | None:
    import fetch_rain as base
    lat, lon = (float(x) for x in cell.split("_"))
    f = base.cell_file(out / "air", 2026, (lat, lon))
    return pd.read_parquet(f) if f.exists() else None


# ------------------------------------------------------------------ the estimates (no result read)
def cmd_build(out: Path, work: Path) -> dict:
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    check_frozen()
    from dipcast.model import water_temp as wt
    model = wt.load(MODEL_FILE, WINTER_FILE)
    assert model is not None and model.winter is not None, "model or winter curves not loaded"
    plan = json.loads((out / "plan.json").read_text())
    shared = {str(p): sha256(p) for p in POINT_TABLES} | {"ea-2026": _folder_hash(SUMMER_EA),
                                                         "ea-winter": _folder_hash(out / "ea"),
                                                         "air": _folder_hash(out / "air")}
    rows, counts = all_rows(out, with_result=False)
    rows = rows[rows["cell"].isin(plan["cells"])].reset_index(drop=True)
    recs, air_err, elevs = [], [], {}
    for cell, g in rows.groupby("cell"):
        air = load_air(out, cell)
        if air is None:
            continue
        air = air.sort_values("time").reset_index(drop=True)
        elev = float(air["elevation_m"].iloc[0])
        elevs[cell] = elev
        perfect = air[["time"]].assign(air_c=air["lead0"].to_numpy(float))
        perfect_daily = wt.daily_air(perfect)
        frames: dict = {}

        def frame(d):
            if d not in frames:
                i = issue_time(d)
                lo, hi = i - pd.Timedelta(days=32), i + pd.Timedelta(days=6)
                sub = air[(air["time"] >= lo) & (air["time"] < hi)]
                frames[d] = issued(sub, i)
            return frames[d]

        for r in g.itertuples(index=False):
            T = pd.Timestamp(r.date).normalize()
            kw = dict(kind=r.type, upstream=None if pd.isna(r.upstream_km) else float(r.upstream_km),
                      elevation=elev, lake_area_km2=None if pd.isna(r.lake_area_km2) else float(r.lake_area_km2))
            rec = {"point": r.point, "date": T, "season": r.season, "type": r.type, "cell": cell, "group": r.group,
                   "lake_area_km2": r.lake_area_km2}
            for k in LEADS:
                D = T - pd.Timedelta(days=k)
                e = wt.estimate_any(model, frame(D), T, **kw)
                rec[f"est{k}"] = np.nan if e is None else e["temp_c"]
                rec[f"route{k}"] = None if e is None else e["route"]
                if k:
                    p = wt.estimate_any(model, frame(D), D, **kw)
                    rec[f"pers{k}"] = np.nan if p is None else p["temp_c"]
                    # the forecast's daily-mean air for day T against the latest run's
                    air_err.append({"lead": k, "season": r.season,
                                    "err": wt.daily_air(frame(D)).get(T, np.nan) - perfect_daily.get(T, np.nan)})
            i = issue_time(T)
            pe = wt.estimate_any(model, perfect[(perfect["time"] >= i - pd.Timedelta(days=32))
                                                & (perfect["time"] < i + pd.Timedelta(days=2))], T, **kw)
            rec["perfect"] = np.nan if pe is None else pe["temp_c"]
            recs.append(rec)
    est = pd.DataFrame(recs)
    work.mkdir(parents=True, exist_ok=True)
    est.to_parquet(work / "estimates.parquet", index=False)
    pd.DataFrame(air_err).to_parquet(work / "air_error.parquet", index=False)
    after = {str(p): sha256(p) for p in POINT_TABLES} | {"ea-2026": _folder_hash(SUMMER_EA),
                                                        "ea-winter": _folder_hash(out / "ea"),
                                                        "air": _folder_hash(out / "air")}
    assert after == shared, "a shared input changed"
    cols = [f"est{k}" for k in LEADS] + [f"pers{k}" for k in LEADS[1:]]
    full = est[cols].notna().all(axis=1)
    # the cell elevation from these answers against the model test's, where the test had the cell
    ft = pd.read_parquet(PRIVATE / "work" / "features.parquet", columns=["cell", "elevation"]).drop_duplicates("cell")
    both = pd.Series(elevs, name="new").to_frame().join(ft.set_index("cell")["elevation"], how="inner")
    meta_elev = {"cells_compared": int(len(both)), "max_abs_diff_m": float((both["new"] - both["elevation"]).abs().max())
                 if len(both) else None}
    meta = {"statement_commit": STATEMENT_COMMIT, "elevation_check": meta_elev,
            "frozen": {str(p.relative_to(REPO)): h for p, h in FROZEN.items()},
            "inputs": shared, "inputs_unchanged": True, "rows_in_cells": int(len(est)), "rows_complete": int(full.sum()),
            "by_set": {f"{s}/{t}": [int(((est.season == s) & (est.type == t)).sum()),
                                    int((full & (est.season == s) & (est.type == t)).sum())]
                       for s in ("summer", "winter") for t in ("river", "lake")},
            "estimates_sha256": sha256(work / "estimates.parquet")}
    (work / "build.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(json.dumps({k: meta[k] for k in ("rows_in_cells", "rows_complete", "by_set")}))
    return meta


def _folder_hash(folder: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(Path(folder).rglob("*")):
        if f.is_file() and f.suffix in (".csv", ".parquet"):
            h.update(f.relative_to(folder).as_posix().encode())
            h.update(sha256(f).encode())
    return h.hexdigest()


# ------------------------------------------------------------------ the score (reads the readings)
def score_set(d: pd.DataFrame, draws: int = DRAWS) -> dict:
    errs = {f"lead{k}": (d[f"est{k}"] - d["temp"]).to_numpy(float) for k in LEADS}
    errs |= {f"pers{k}": (d[f"pers{k}"] - d["temp"]).to_numpy(float) for k in LEADS[1:]}
    errs["perfect"] = (d["perfect"] - d["temp"]).to_numpy(float)
    refs = {f"lead{k}": f"pers{k}" for k in LEADS[1:]}
    weeks = d["date"].dt.isocalendar()
    blocks = weeks["year"].astype(str) + "-" + weeks["week"].astype(str)
    s = two_way(d["group"], blocks, errs, refs, draws=draws)
    out = {"rows": int(len(d)), "groups": int(d["group"].nunique()), "weeks": int(blocks.nunique()), "stats": s}
    if out["groups"] < GATE_GROUPS or out["rows"] < GATE_ROWS:
        out["verdict"] = "too few to judge"
        return out
    v = {k: lead_verdict(s[f"lead{k}"]["g90_hi"], s[f"lead{k}-pers{k}"]["hi"]) for k in LEADS[1:]}
    out["leads"] = v
    out["leads_shown"] = leads_shown(v)
    out["verdict"] = f"leads 1 to {out['leads_shown']} hold" if out["leads_shown"] else "lead 1 does not hold"
    return out


def cmd_score(out: Path, work: Path) -> dict:
    check_frozen()
    est = pd.read_parquet(work / "estimates.parquet")
    before = {"estimates": sha256(work / "estimates.parquet"), "ea-2026": _folder_hash(SUMMER_EA),
              "ea-winter": _folder_hash(out / "ea")}
    rows, _ = all_rows(out, with_result=True)
    d = est.merge(rows[["point", "date", "temp"]], on=["point", "date"], how="inner")
    cols = [f"est{k}" for k in LEADS] + [f"pers{k}" for k in LEADS[1:]] + ["perfect", "temp"]
    d = d.dropna(subset=cols).reset_index(drop=True)
    res = {"statement_commit": STATEMENT_COMMIT}
    for (s, t), g in d.groupby(["season", "type"]):
        r = score_set(g)
        r["by_month"] = {int(m): {f"lead{k}": float(np.sqrt(np.mean((h[f"est{k}"] - h["temp"]) ** 2))) for k in LEADS}
                         | {"rows": int(len(h))} for m, h in g.groupby(g["date"].dt.month)}
        if t == "lake":
            band = np.where(g["lake_area_km2"].isna(), "unknown", np.where(g["lake_area_km2"] >= 1, "1 km2 and over",
                                                                             "under 1 km2"))
            r["by_size"] = {b: {f"lead{k}": float(np.sqrt(np.mean((h[f"est{k}"] - h["temp"]) ** 2))) for k in LEADS}
                            | {"rows": int(len(h))} for b, h in g.groupby(band)}
        res[f"{s}/{t}"] = r
    ae = pd.read_parquet(work / "air_error.parquet").dropna()
    res["air_error"] = {f"{s}/lead{k}": {"bias": float(h["err"].mean()), "rmse": float(np.sqrt((h["err"] ** 2).mean())),
                                         "n": int(len(h))} for (s, k), h in ae.groupby(["season", "lead"])}
    after = {"estimates": sha256(work / "estimates.parquet"), "ea-2026": _folder_hash(SUMMER_EA),
             "ea-winter": _folder_hash(out / "ea")}
    assert after == before, "an input changed"
    res["inputs"], res["inputs_unchanged"], res["fetches"] = before, True, 0
    (work / "score.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    for k, r in res.items():
        if isinstance(r, dict) and "verdict" in r:
            print(k, r["rows"], r["groups"], r["verdict"])
            for lead in LEADS:
                st = r["stats"][f"lead{lead}"]
                line = f"  lead{lead} rmse {st['rmse']:.2f} g90 {st['g90']:.2f} [{st['g90_lo']:.2f},{st['g90_hi']:.2f}]"
                if lead:
                    p, df = r["stats"][f"pers{lead}"], r["stats"][f"lead{lead}-pers{lead}"]
                    line += f" | pers {p['rmse']:.2f} diff {df['rmse_diff']:+.2f} [{df['lo']:+.2f},{df['hi']:+.2f}]"
                print(line)
            print("  perfect", round(r["stats"]["perfect"]["rmse"], 2))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("ea", "plan", "air", "build", "score"))
    ap.add_argument("--out", type=Path, required=True, help="cache folder outside every checkout")
    ap.add_argument("--work", type=Path, help="scratch folder for estimates and scores")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    out = a.out.expanduser().resolve()
    assert not out.is_relative_to(REPO.resolve()), "caches go outside the checkout"
    out.mkdir(parents=True, exist_ok=True)
    if a.stage == "ea":
        cmd_ea(out, a.fetch)
    elif a.stage == "plan":
        cmd_plan(out)
    elif a.stage == "air":
        return cmd_air(out, a.dry_run)
    elif a.stage == "build":
        cmd_build(out, a.work)
    else:
        cmd_score(out, a.work)
    return 0


if __name__ == "__main__":
    sys.exit(main())
