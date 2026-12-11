"""WATER-TEMP-LAKES-DAYS: the winter lake water-temperature estimate (W2) for the next four days, scored as a frozen-model
backtest on W2's own held-out lake rows (winters 2020-22). Statement, pushed before scoring:
docs/WATER-TEMP-LAKES-DAYS-2026-12.md (commit 8cc657f0).

No issued forecast exists for those winters, so the air after the issue time is a stand-in: the 24 hours before the
issue time, repeated. Condition S checks, on #902's cached 2026 forecasts and with no water reading, that the stand-in
moves the lake curve at least as much as the issued forecast does. No network request of any kind. Stages, from this
Mac, never CI, with scratch DIPCAST_ROOT and DIPCAST_STATE:

    python scripts/water_temp_lake_days.py check --work <scratch>   # condition S; reads no water reading
    python scripts/water_temp_lake_days.py build --work <scratch>   # estimates; reads no water reading
    python scripts/water_temp_lake_days.py score --work <scratch>   # the only stage that reads a result
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (REPO / "src", HERE, HERE / "water_temperature_model_eval", HERE / "coastal_c1"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import water_temp_days as wd  # noqa: E402

STATEMENT_COMMIT = "8cc657f0"
WINTER_DIR = wd.PRIVATE / "winter-2026-11"
EA_DIR = WINTER_DIR / "ea"
AIR_PRIMARY, AIR_LAKES = WINTER_DIR / "air", WINTER_DIR / "air-lakes"
DAYS_2026 = Path.home() / "dipcast-scratch" / "water-temp-days"
LEADS = wd.LEADS
TZ = wd.TZ
# W2's lake test (record "Held-out rows"): the reserved winter at plan.json's cells, and amendment 1's cells per winter
RESERVED = {"winter": 2022, "prefix": ""}
EXPECTED_ROWS = {"reserved": 266, "amendment": 634}


# ------------------------------------------------------------------ pure parts (tested on made-up series)
def local_midnight(day) -> pd.Timestamp:
    """00:00 Europe/London on `day`, in UTC."""
    return pd.Timestamp(pd.Timestamp(day).date()).tz_localize(TZ).tz_convert("UTC")


def stand_in(hourly: pd.Series, issue: pd.Timestamp) -> pd.Series:
    """The air a build at `issue` holds, with the stand-in forecast: each hour at or before `issue` keeps its value;
    an hour h after it takes the value at h - 24n hours, n = ceil(hours from issue to h / 24). So it never reads an
    hour after `issue`. `hourly` is indexed by UTC hour."""
    idx = hourly.index
    dh = (idx - issue).total_seconds().to_numpy() / 3600.0
    n = np.where(dh <= 0, 0, np.ceil(dh / 24.0)).astype(int)
    src = idx - pd.to_timedelta(24 * n, unit="h")
    return pd.Series(hourly.reindex(src).to_numpy(float), index=idx)


def window(hourly: pd.Series, first_day, last_day) -> pd.Series:
    """The hourly series over London days first_day..last_day, on a full hourly index (missing hours NaN)."""
    idx = pd.date_range(local_midnight(first_day), local_midnight(pd.Timestamp(last_day) + pd.Timedelta(days=1)),
                        freq="h", inclusive="left")
    return hourly.reindex(idx)


def a7_days(model, hourly: pd.Series) -> pd.Series:
    """The live estimate's 7-day air (water_temp.daily_air, the model's bridge, the mean of the 7 days to each day,
    all present) for every London day the series covers."""
    from dipcast.model import water_temp as wt
    day = wt.daily_air(pd.DataFrame({"time": hourly.index, "air_c": hourly.to_numpy(float)}).dropna())
    if day.empty:
        return day
    full = day.reindex(pd.date_range(day.index.min(), day.index.max(), freq="D"))
    c, d = model.bridge
    return (c + d * full).rolling(7, min_periods=7).mean()


def lake_curve(model, a7: float, month: int) -> float:
    """water_temp.estimate_any's lake value from October to April, unrounded: the W2 lake curve in the 7-day air."""
    from dipcast.model import water_temp as wt
    curve, _ = wt.off_season_curve(model, "lake", month)
    return float(wt.mohseni(a7, *curve))


def shown(t: float) -> float:
    return float("nan") if not np.isfinite(t) else float(int(round(max(0.0, t))))


def issue_table(model, hourly: pd.Series, issue_days, fill=stand_in) -> dict:
    """{(issue day D, j): 7-day air of day D + j}, j = 0..4, from the air a build at 06:00 London on D holds."""
    out = {}
    for D in issue_days:
        D = pd.Timestamp(D)
        w = window(hourly, D - pd.Timedelta(days=7), D + pd.Timedelta(days=4))
        a7 = a7_days(model, fill(w, wd.issue_time(D)))
        for j in LEADS:
            out[(D, j)] = float(a7.get(D + pd.Timedelta(days=j), np.nan))
    return out


# ------------------------------------------------------------------ inputs
def _fingerprints() -> dict:
    return {str(p): wd.sha256(p) for p in wd.POINT_TABLES} | {
        "winter-ea": wd._folder_hash(EA_DIR), "winter-air": _json_hash(AIR_PRIMARY / "check"),
        "winter-air-lakes": _json_hash(AIR_LAKES / "check"), "days-2026-air": wd._folder_hash(DAYS_2026 / "air")}


def _json_hash(folder: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(Path(folder).glob("*.json")):
        h.update(f.name.encode())
        h.update(wd.sha256(f).encode())
    return h.hexdigest()


def held_out_rows(with_result: bool) -> tuple[pd.DataFrame, dict]:
    """W2's held-out lake rows: one per point and day, with cell, group, size, winter and the air cache to read."""
    import water_temp_winter_backtest as wb
    rows, _ = wb.winter_rows(wb.read_ea(EA_DIR, with_result=with_result), with_result=with_result)
    rows = rows.merge(wb.load_points(list(wd.POINT_TABLES)), on="point", how="inner")
    rows = rows[rows["type"].eq("lake")]
    plan = json.loads((WINTER_DIR / "plan.json").read_text())
    ext = json.loads((WINTER_DIR / "plan-lakes.json").read_text())
    sets = [rows[rows["winter"].eq(RESERVED["winter"]) & rows["cell"].isin(plan["cells"])].assign(
        set="reserved", air=str(AIR_PRIMARY), prefix=RESERVED["prefix"])]
    for w, cells in ext["by_winter"].items():
        sets.append(rows[rows["winter"].eq(int(w)) & rows["cell"].isin(cells)].assign(
            set="amendment", air=str(AIR_LAKES), prefix="h"))
    out = pd.concat(sets, ignore_index=True)
    return out, {s: int((out["set"] == s).sum()) for s in ("reserved", "amendment")}


# ------------------------------------------------------------------ condition S (no water reading)
def cmd_check(work: Path) -> dict:
    """On #902's 2026 cells, 1 October to 10 December: the W2 lake curve with the issued forecast and with the stand-in,
    each minus the curve with archive air for every hour, by lead."""
    wd.check_frozen()
    from dipcast.model import water_temp as wt
    model = wt.load(wd.MODEL_FILE, wd.WINTER_FILE)
    plan = json.loads((DAYS_2026 / "plan.json").read_text())
    targets = pd.date_range("2026-10-01", wd.LAST_DAY, freq="D")
    issues = pd.date_range(targets[0] - pd.Timedelta(days=4), targets[-1], freq="D")
    diffs = {k: {"issued": [], "stand_in": []} for k in LEADS[1:]}
    for cell in plan["cells"]:
        air = wd.load_air(DAYS_2026, cell)
        if air is None:
            continue
        air = air.sort_values("time").reset_index(drop=True)
        archive = pd.Series(air["lead0"].to_numpy(float), index=pd.DatetimeIndex(air["time"]))
        perfect = a7_days(model, archive)

        def issued_fill(w: pd.Series, issue: pd.Timestamp, air=air) -> pd.Series:
            sub = air[(air["time"] >= w.index[0]) & (air["time"] <= w.index[-1])]
            got = wd.issued(sub, issue)
            return pd.Series(got["air_c"].to_numpy(float), index=pd.DatetimeIndex(got["time"])).reindex(w.index)

        tab_s = issue_table(model, archive, issues)
        tab_i = issue_table(model, archive, issues, fill=issued_fill)
        for T in targets:
            p = perfect.get(T, np.nan)
            if not np.isfinite(p):
                continue
            base = lake_curve(model, p, T.month)
            for k in LEADS[1:]:
                D = T - pd.Timedelta(days=k)
                s, i = tab_s.get((D, k), np.nan), tab_i.get((D, k), np.nan)
                if np.isfinite(s) and np.isfinite(i):
                    diffs[k]["stand_in"].append(lake_curve(model, s, T.month) - base)
                    diffs[k]["issued"].append(lake_curve(model, i, T.month) - base)
    out = {"statement_commit": STATEMENT_COMMIT, "cells": len(plan["cells"]), "leads": {}}
    for k, d in diffs.items():
        s, i = np.asarray(d["stand_in"]), np.asarray(d["issued"])
        out["leads"][str(k)] = {"n": int(len(s)), "rms_stand_in": float(np.sqrt(np.mean(s ** 2))),
                                "rms_issued": float(np.sqrt(np.mean(i ** 2))),
                                "S": bool(np.sqrt(np.mean(s ** 2)) >= np.sqrt(np.mean(i ** 2)))}
    work.mkdir(parents=True, exist_ok=True)
    (work / "check.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out["leads"]))
    return out


# ------------------------------------------------------------------ the estimates (no water reading)
def cmd_build(work: Path) -> dict:
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    wd.check_frozen()
    import water_temp_winter_backtest as wb
    from dipcast.model import water_temp as wt
    model = wt.load(wd.MODEL_FILE, wd.WINTER_FILE)
    assert model is not None and model.winter is not None, "model or winter curves not loaded"
    before = _fingerprints()
    rows, counts = held_out_rows(with_result=False)
    # the cached answers are named by the batch of cells they were asked for, so read them by the plans' own lists
    plan = json.loads((WINTER_DIR / "plan.json").read_text())
    ext = json.loads((WINTER_DIR / "plan-lakes.json").read_text())
    air = {("reserved", RESERVED["winter"]): wb.load_air(AIR_PRIMARY, plan["cells"], [RESERVED["winter"]],
                                                          RESERVED["prefix"])}
    for w, cells in ext["by_winter"].items():
        air[("amendment", int(w))] = wb.load_air(AIR_LAKES, cells, [int(w)], "h")
    recs = []
    for (set_, w, cell), g in rows.groupby(["set", "winter", "cell"]):
        series = air[(set_, int(w))].get((cell, int(w)))
        if series is None:
            continue
        perfect = a7_days(model, series)
        days = sorted(pd.Timestamp(d) for d in g["date"].unique())
        issues = sorted({d - pd.Timedelta(days=k) for d in days for k in LEADS})
        tab = issue_table(model, series, issues)
        for r in g.itertuples(index=False):
            T = pd.Timestamp(r.date)
            rec = {"point": r.point, "date": T, "set": r.set, "winter": int(w), "cell": cell, "group": r.group,
                   "lake_area_km2": r.lake_area_km2}
            for k in LEADS:
                D = T - pd.Timedelta(days=k)
                rec[f"est{k}"] = shown(lake_curve(model, tab[(D, k)], T.month))
                if k:
                    rec[f"pers{k}"] = shown(lake_curve(model, tab[(D, 0)], D.month))
            rec["perfect"] = shown(lake_curve(model, perfect.get(T, np.nan), T.month))
            recs.append(rec)
    est = pd.DataFrame(recs)
    work.mkdir(parents=True, exist_ok=True)
    est.to_parquet(work / "estimates.parquet", index=False)
    after = _fingerprints()
    assert after == before, "a shared input changed"
    cols = [f"est{k}" for k in LEADS] + [f"pers{k}" for k in LEADS[1:]]
    full = est[cols].notna().all(axis=1)
    meta = {"statement_commit": STATEMENT_COMMIT, "frozen": {str(p.relative_to(REPO)): h for p, h in wd.FROZEN.items()},
            "inputs": before, "inputs_unchanged": True, "point_days_by_set_before_cleaning": counts,
            "rows_estimated": int(len(est)), "rows_complete": int(full.sum()),
            "estimates_sha256": wd.sha256(work / "estimates.parquet")}
    (work / "build.json").write_text(json.dumps(meta, indent=1) + "\n")
    print(json.dumps({k: meta[k] for k in ("point_days_by_set_before_cleaning", "rows_estimated", "rows_complete")}))
    return meta


# ------------------------------------------------------------------ the score (reads the readings)
def _rmse(e) -> float:
    e = np.asarray(e, float)
    return float(np.sqrt(np.mean(e * e)))


def _breakdown(g: pd.DataFrame, by) -> dict:
    out = {}
    for key, h in g.groupby(by):
        out[str(key)] = {"rows": int(len(h)), **{f"lead{k}": _rmse(h[f"est{k}"] - h["temp"]) for k in LEADS},
                         **{f"pers{k}": _rmse(h[f"pers{k}"] - h["temp"]) for k in (1, 4)},
                         "perfect": _rmse(h["perfect"] - h["temp"])}
    return out


def score_rows(d: pd.DataFrame, s_ok: dict[int, bool], draws: int = wd.DRAWS) -> dict:
    """#902's score_set, with condition S added to each lead's verdict."""
    out = wd.score_set(d, draws=draws)
    if "leads" in out:
        for k, v in out["leads"].items():
            v["S"] = bool(s_ok.get(int(k), False))
            v["holds_with_stand_in"] = v["holds"]
            v["holds"] = v["holds"] and v["S"]
            if v["holds_with_stand_in"] and not v["S"]:
                v["inconclusive"] = True
        out["leads_shown"] = wd.leads_shown(out["leads"])
        out["verdict"] = f"leads 1 to {out['leads_shown']} hold" if out["leads_shown"] else "lead 1 does not hold"
    return out


def cmd_score(work: Path) -> dict:
    wd.check_frozen()
    build = json.loads((work / "build.json").read_text())
    check = json.loads((work / "check.json").read_text())
    assert wd.sha256(work / "estimates.parquet") == build["estimates_sha256"], "estimates changed since the build"
    est = pd.read_parquet(work / "estimates.parquet")
    temps, _ = held_out_rows(with_result=True)
    d = est.merge(temps[["point", "date", "temp"]], on=["point", "date"], how="inner")
    by_set_cleaned = {s: int((d["set"] == s).sum()) for s in ("reserved", "amendment")}
    cols = [f"est{k}" for k in LEADS] + [f"pers{k}" for k in LEADS[1:]]
    full = d[cols].notna().all(axis=1)
    lost = int((~full).sum())
    d = d[full].reset_index(drop=True)
    d["date"] = pd.to_datetime(d["date"])
    s_ok = {int(k): v["S"] for k, v in check["leads"].items()}
    res = {"statement_commit": STATEMENT_COMMIT, "rows_after_cleaning": by_set_cleaned,
           "expected_w2_rows": EXPECTED_ROWS, "rows_lost_to_complete_rule": lost, "condition_S": check["leads"],
           "pooled": score_rows(d, s_ok)}
    oct_dec = d[d["date"].dt.month.isin((10, 11, 12))]
    res["october_to_december"] = wd.score_set(oct_dec)
    band = np.where(d["lake_area_km2"].isna(), "unknown",
                    np.where(d["lake_area_km2"] >= 1, "1 km2 and over", "under 1 km2"))
    res["by_winter"] = _breakdown(d, d["winter"])
    res["by_month"] = _breakdown(d, d["date"].dt.month)
    res["by_size"] = _breakdown(d, band)
    res["bias"] = {f"lead{k}": float((d[f"est{k}"] - d["temp"]).mean()) for k in LEADS} | {
        f"pers{k}": float((d[f"pers{k}"] - d["temp"]).mean()) for k in LEADS[1:]}
    after = _fingerprints()
    res["inputs_unchanged"] = after == build["inputs"]
    (work / "score.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    p = res["pooled"]
    print(json.dumps({"rows": p["rows"], "groups": p["groups"], "verdict": p["verdict"],
                      "leads": p.get("leads")}, default=float))
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=("check", "build", "score"))
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    {"check": cmd_check, "build": cmd_build, "score": cmd_score}[a.stage](a.work)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
