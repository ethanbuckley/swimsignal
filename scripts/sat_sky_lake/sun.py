"""SAT-SUN (docs/SAT-SUN-ECMWF-LAKE-TEMP-2026-12.md): ECMWF IFS radiation as a residual input to the lake model.

    python scripts/sat_sky_lake/sun.py plan  --out "$OUT"
    python scripts/sat_sky_lake/sun.py fetch --out "$OUT"
    python scripts/sat_sky_lake/sun.py score --out "$OUT"

Raw daily values stay in $OUT (scratch). The repo gets aggregates in data/research/sat_sun_lake.v1.json.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sky  # noqa: E402

YEARS = range(2017, 2026)
STAGE2_YEARS = range(2017, 2022)
TEST_YEARS = range(2022, 2026)
WINDOWS = {"k3": 3, "k7": 7, "k14": 14}          # mean clearness over d-n .. d-1
PLACEBO_SHIFT = 4
SEED = 20261225
GSC = 1367.0
HOST = "historical-forecast-api.open-meteo.com"
URL = f"https://{HOST}/v1/forecast"
BATCH = 25
FIRST, LAST = (4, 15), (9, 30)
MAX_REQUESTS, MAX_WEIGHT, MAX_BYTES = 130, 3600.0, 20 * 1024 ** 2
PACE_S = 6.0


def cell(lat: float, lon: float) -> tuple[float, float]:
    """Centre of the 0.1 degree cell holding the point."""
    return (round(math.floor(lat * 10) / 10 + 0.05, 2), round(math.floor(lon * 10) / 10 + 0.05, 2))


def toa_mj(lat: float, d: date) -> float:
    """Daily top-of-atmosphere insolation, MJ/m2 (Duffie and Beckman)."""
    n = d.timetuple().tm_yday
    phi = math.radians(lat)
    dec = math.radians(23.45) * math.sin(2 * math.pi * (284 + n) / 365)
    e0 = 1 + 0.033 * math.cos(2 * math.pi * n / 365)
    ws = math.acos(max(-1.0, min(1.0, -math.tan(phi) * math.tan(dec))))
    return 86400 / math.pi * GSC * e0 * (math.cos(phi) * math.cos(dec) * math.sin(ws)
                                         + ws * math.sin(phi) * math.sin(dec)) / 1e6


def weight(n_vars: int, days: int, locations: int) -> float:
    """Open-Meteo's call weight: max(vars/10, vars/10 * days/14) per location, each location at least 1."""
    return max(1.0, max(n_vars / 10, n_vars / 10 * days / 14)) * locations


def placebo_year(y: int) -> int:
    return YEARS.start + (y - YEARS.start + PLACEBO_SHIFT) % len(YEARS)


def window_mean(series: dict, d: date, n: int, lat: float) -> float:
    """Mean clearness over d-n .. d-1; NaN if any day is missing."""
    vals = []
    for i in range(1, n + 1):
        day = d - timedelta(days=i)
        v = series.get(day)
        if v is None or not np.isfinite(v):
            return float("nan")
        vals.append(v / toa_mj(lat, day))
    return float(np.mean(vals))


def rows() -> pd.DataFrame:
    d = sky.load_rows()
    d = d[d.year.isin(list(YEARS))].copy()
    d["cell"] = [cell(a, b) for a, b in zip(d.lat, d.lon)]
    return d.reset_index(drop=True)


def cmd_plan(out: Path) -> dict:
    d = rows()
    cells = sorted(set(d.cell))
    days = (date(2017, *LAST) - date(2017, *FIRST)).days + 1
    n_req = len(YEARS) * math.ceil(len(cells) / BATCH)
    plan = {"rows": len(d), "points": int(d.point.nunique()), "waters": int(d.group.nunique()),
            "rows_stage2_years": int(d.year.isin(list(STAGE2_YEARS)).sum()),
            "rows_test_years": int(d.year.isin(list(TEST_YEARS)).sum()),
            "cells": len(cells), "requests": n_req, "weight": weight(1, days, len(cells)) * len(YEARS)}
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(json.dumps(plan, indent=1))
    return plan


def cmd_fetch(out: Path) -> None:
    d = rows()
    cells = sorted(set(d.cell))
    ledger = out / "ledger.jsonl"
    done = [json.loads(x) for x in ledger.read_text().splitlines()] if ledger.exists() else []
    n_req, wsum, nbytes = len(done), sum(x["weight"] for x in done), sum(x["bytes"] for x in done)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    for y in YEARS:
        for b in range(0, len(cells), BATCH):
            f = out / "raw" / f"{y}_{b:04d}.json"
            if f.exists():
                continue
            batch = cells[b:b + BATCH]
            s, e = date(y, *FIRST), date(y, *LAST)
            w = weight(1, (e - s).days + 1, len(batch))
            if n_req + 1 > MAX_REQUESTS or wsum + w > MAX_WEIGHT:
                raise SystemExit(f"cap reached: {n_req} requests, weight {wsum:.0f}")
            q = urllib.parse.urlencode({"latitude": ",".join(f"{c[0]:.2f}" for c in batch),
                                        "longitude": ",".join(f"{c[1]:.2f}" for c in batch),
                                        "start_date": s.isoformat(), "end_date": e.isoformat(),
                                        "daily": "shortwave_radiation_sum", "models": "ecmwf_ifs",
                                        "timezone": "Europe/London"})
            body = None
            for attempt in (1, 2):
                n_req += 1
                try:
                    with urllib.request.urlopen(f"{URL}?{q}", timeout=60) as r:
                        body = r.read()
                    status = 200
                except Exception as ex:  # noqa: BLE001
                    status = str(ex)[:80]
                rec = {"t": time.time(), "year": y, "batch": b, "attempt": attempt, "status": status,
                       "bytes": len(body or b""), "weight": w}
                wsum += w
                nbytes += rec["bytes"]
                with ledger.open("a") as fh:
                    fh.write(json.dumps(rec) + "\n")
                time.sleep(PACE_S)
                if body:
                    break
            if nbytes > MAX_BYTES:
                raise SystemExit("byte cap reached")
            if body:
                ans = json.loads(body)
                ans = ans if isinstance(ans, list) else [ans]
                f.write_text(json.dumps([{"cell": list(c), "daily": a.get("daily", {})} for c, a in zip(batch, ans)]))
    print(json.dumps({"requests": n_req, "weight": round(wsum, 1), "bytes": nbytes}))


def load_series(out: Path) -> dict:
    s: dict = {}
    for f in sorted((out / "raw").glob("*.json")):
        for rec in json.loads(f.read_text()):
            c = tuple(rec["cell"])
            dd = rec["daily"]
            for t, v in zip(dd.get("time", []), dd.get("shortwave_radiation_sum", [])):
                s.setdefault(c, {})[date.fromisoformat(t)] = float(v) if v is not None else float("nan")
    return s


def features(d: pd.DataFrame, series: dict) -> pd.DataFrame:
    recs = []
    for r in d[["cell", "day", "lat"]].itertuples(index=False):
        ser = series.get(r.cell, {})
        rec = {}
        for k, n in WINDOWS.items():
            rec[k] = window_mean(ser, r.day, n, r.cell[0])
            try:
                pd_ = r.day.replace(year=placebo_year(r.day.year))
            except ValueError:
                pd_ = r.day.replace(year=placebo_year(r.day.year), day=28)
            rec[f"{k}_p"] = window_mean(ser, pd_, n, r.cell[0])
        recs.append(rec)
    return pd.DataFrame(recs, index=d.index)


def ols(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    X = np.column_stack([np.ones(len(y)), x]) if x.size else np.ones((len(y), 1))
    return np.linalg.lstsq(X, y, rcond=None)[0]


def ols_predict(beta: np.ndarray, x: np.ndarray) -> np.ndarray:
    X = np.column_stack([np.ones(len(x)), x]) if x.size else np.ones((len(x), 1))
    return X @ beta


def cmd_score(out: Path) -> dict:
    d = rows()
    f = features(d, load_series(out))
    cols = list(WINDOWS) + [f"{k}_p" for k in WINDOWS]
    keep = f[cols].notna().all(axis=1)
    dropped = {"rows_missing_radiation": int((~keep).sum()),
               "by_year": {int(k): int(v) for k, v in d[~keep].groupby("year").size().items()}}
    d, f = d[keep].copy(), f[keep]
    full = sky.load_rows()
    arms = ["B", "C0", "R", "P"]
    pred = {a: pd.Series(np.nan, index=d.index) for a in arms}
    coefs = {}
    for k in sorted(d.fold.unique()):
        m = sky.fit_arm(full[(full.fold != k) & full.year.isin(sky.TRAIN_YEARS)], [])
        base = pd.Series(sky.predict_arm(m, d), index=d.index)
        tr = d.index[(d.fold != k) & d.year.isin(list(STAGE2_YEARS))]
        te = d.index[(d.fold == k) & d.year.isin(list(TEST_YEARS))]
        res = d.loc[tr, "temp"] - base.loc[tr]
        b0 = ols(np.zeros((len(tr), 0)), res.to_numpy(float))
        br = ols(f.loc[tr, list(WINDOWS)].to_numpy(float), res.to_numpy(float))
        bp = ols(f.loc[tr, [f"{c}_p" for c in WINDOWS]].to_numpy(float), res.to_numpy(float))
        pred["B"].loc[te] = base.loc[te]
        pred["C0"].loc[te] = base.loc[te] + ols_predict(b0, np.zeros((len(te), 0)))
        pred["R"].loc[te] = base.loc[te] + ols_predict(br, f.loc[te, list(WINDOWS)].to_numpy(float))
        pred["P"].loc[te] = base.loc[te] + ols_predict(bp, f.loc[te, [f"{c}_p" for c in WINDOWS]].to_numpy(float))
        coefs[int(k)] = {"stage2_rows": int(len(tr)), "test_rows": int(len(te)), "C0": b0.round(4).tolist(),
                         "R": br.round(4).tolist(), "P": bp.round(4).tolist()}
    t = d[d.year.isin(list(TEST_YEARS))]
    e = {a: (pred[a].loc[t.index] - t.temp).to_numpy(float) for a in arms}
    g = t.group.to_numpy()

    def sub(mask):
        mask = np.asarray(mask)
        return {"rows": int(mask.sum()), "r_minus_c0": sky.boot_diff(e["R"][mask], e["C0"][mask], g[mask], seed=SEED)}

    r_c0 = sky.boot_diff(e["R"], e["C0"], g, seed=SEED)
    r_p = sky.boot_diff(e["R"], e["P"], g, seed=SEED)
    verdict = "supported (development)" if r_c0["hi"] < 0 and r_p["hi"] < 0 else "not supported: archive"
    res = {"label": "development on seen rows; not independent evidence",
           "statement_commit": "740cbdb6", "seed": SEED, "dropped": dropped,
           "test": {"rows": int(len(t)), "waters": int(t.group.nunique()), "points": int(t.point.nunique())},
           "rmse": {a: sky.rmse(e[a]) for a in arms},
           "r_minus_c0": r_c0, "r_minus_p": r_p, "c0_minus_b": sky.boot_diff(e["C0"], e["B"], g, seed=SEED),
           "verdict": verdict,
           "too_small_to_change_a_range": bool(verdict.startswith("supported") and r_c0["diff"] > -0.05),
           "subgroups_deciding_nothing": {
               "lake_1km2_plus": sub(t.lake_area_km2.fillna(0) >= 1),
               "may": sub(pd.to_datetime(t.date).dt.month == 5),
               "north_53_5": sub(t.lat >= 53.5)},
           "clearness_test_rows": {k: {"mean": round(float(f.loc[t.index, k].mean()), 3),
                                       "sd": round(float(f.loc[t.index, k].std()), 3)} for k in WINDOWS},
           "stage2_coefficients_by_fold": coefs}
    p = sky.REPO / "data" / "research" / "sat_sun_lake.v1.json"
    p.write_text(json.dumps(res, indent=1, default=float) + "\n")
    return res


def cmd_freeze(out: Path) -> dict:
    """The statement's next step after 'supported': stage 2 refitted on all 2017-2025 rows, frozen for 2027."""
    import hashlib
    d = rows()
    f = features(d, load_series(out))
    full = sky.load_rows()
    m = sky.fit_arm(full[full.year.isin(sky.TRAIN_YEARS)], [])
    res = (d.temp - sky.predict_arm(m, d)).to_numpy(float)
    x = f[list(WINDOWS)].to_numpy(float)
    frozen = {"what": "SAT-SUN stage 2, frozen 20 December 2026 for scoring on May-September 2027 EA lake rows",
              "record": "docs/SAT-SUN-ECMWF-LAKE-TEMP-2026-12.md",
              "baseline": "sky.fit_arm on all lake-test rows 2000-2012 with no extra inputs (lt_protocol, random_state 0)",
              "baseline_air_window": m["w3"], "baseline_line": [round(v, 6) for v in m["line"]],
              "feature": "mean of ECMWF IFS (Open-Meteo models=ecmwf_ifs) daily shortwave_radiation_sum / TOA over d-n..d-1",
              "windows": WINDOWS, "rows": int(len(d)), "waters": int(d.group.nunique()),
              "C0": [round(float(v), 6) for v in ols(np.zeros((len(d), 0)), res)],
              "R": [round(float(v), 6) for v in ols(x, res)],
              "R_terms": ["intercept", *WINDOWS]}
    p = sky.REPO / "data" / "research" / "sat_sun_frozen.v1.json"
    txt = json.dumps(frozen, indent=1) + "\n"
    p.write_text(txt)
    (p.parent / (p.name + ".sha256")).write_text(hashlib.sha256(txt.encode()).hexdigest() + "  " + p.name + "\n")
    return frozen


def main(argv=None) -> None:
    a = argparse.ArgumentParser()
    a.add_argument("stage", choices=["plan", "fetch", "score", "freeze"])
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args(argv)
    r = {"plan": cmd_plan, "fetch": cmd_fetch, "score": cmd_score, "freeze": cmd_freeze}[ns.stage](ns.out)
    if r is not None:
        print(json.dumps({k: v for k, v in r.items() if k != "stage2_coefficients_by_fold"}))


if __name__ == "__main__":
    main()
