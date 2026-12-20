"""SAT-SUN amendment A1 (docs/SAT-SUN-ECMWF-LAKE-TEMP-2026-12.md): strict-lead check on the 2024-25 test rows.
Post-hoc and exploratory; decides nothing.

    python scripts/sat_sky_lake/sun_strict.py fetch --out "$OUT"
    python scripts/sat_sky_lake/sun_strict.py score --out "$OUT"     # $OUT also holds SAT-SUN's raw/ (9 km lead-0)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sky  # noqa: E402
import sun  # noqa: E402

YEARS = (2024, 2025)
SEED = 20261226
URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
VAR = "shortwave_radiation_previous_day1"
MAX_REQUESTS, MAX_WEIGHT, MAX_BYTES = 40, 800.0, 40 * 1024 ** 2


def daily_sums(times: list[str], values: list) -> dict:
    """Local-day sums in MJ/m2 from hourly means in W/m2; a day with any hour missing is NaN."""
    out: dict = {}
    for t, v in zip(times, values):
        d = datetime.fromisoformat(t).date()
        s, bad = out.get(d, (0.0, False))
        out[d] = (s + (v or 0.0) * 3600 / 1e6, bad or v is None)
    return {d: (float("nan") if bad else s) for d, (s, bad) in out.items()}


def cells(d: pd.DataFrame) -> list:
    return sorted(set(d[d.year.isin(YEARS)].cell))


def cmd_fetch(out: Path) -> None:
    cs = cells(sun.rows())
    raw = out / "strict"
    raw.mkdir(parents=True, exist_ok=True)
    ledger = out / "strict_ledger.jsonl"
    done = [json.loads(x) for x in ledger.read_text().splitlines()] if ledger.exists() else []
    n, w_sum, nb = len(done), sum(x["weight"] for x in done), sum(x["bytes"] for x in done)
    for y in YEARS:
        for b in range(0, len(cs), sun.BATCH):
            f = raw / f"{y}_{b:04d}.json"
            if f.exists():
                continue
            batch = cs[b:b + sun.BATCH]
            s, e = date(y, *sun.FIRST), date(y, *sun.LAST)
            w = sun.weight(1, (e - s).days + 1, len(batch))
            if n + 1 > MAX_REQUESTS or w_sum + w > MAX_WEIGHT or nb > MAX_BYTES:
                raise SystemExit(f"cap reached: {n} requests, weight {w_sum:.0f}, {nb} bytes")
            q = urllib.parse.urlencode({"latitude": ",".join(f"{c[0]:.2f}" for c in batch),
                                        "longitude": ",".join(f"{c[1]:.2f}" for c in batch),
                                        "start_date": s.isoformat(), "end_date": e.isoformat(),
                                        "hourly": VAR, "models": "ecmwf_ifs025", "timezone": "Europe/London"})
            body = None
            for attempt in (1, 2):
                n += 1
                try:
                    with urllib.request.urlopen(f"{URL}?{q}", timeout=90) as r:
                        body = r.read()
                    status = 200
                except Exception as ex:  # noqa: BLE001
                    status = str(ex)[:80]
                w_sum += w
                nb += len(body or b"")
                with ledger.open("a") as fh:
                    fh.write(json.dumps({"t": time.time(), "year": y, "batch": b, "attempt": attempt, "status": status,
                                         "bytes": len(body or b""), "weight": w}) + "\n")
                time.sleep(sun.PACE_S)
                if body:
                    break
            if body:
                ans = json.loads(body)
                ans = ans if isinstance(ans, list) else [ans]
                f.write_text(json.dumps([{"cell": list(c), "daily": {k: v for k, v in zip(
                    ("time", "sum"), zip(*sorted(daily_sums(a["hourly"]["time"], a["hourly"][VAR]).items())))}}
                    for c, a in zip(batch, ans)], default=str))
    print(json.dumps({"requests": n, "weight": round(w_sum, 1), "bytes": nb, "cells": len(cs)}))


def load_strict(out: Path) -> dict:
    s: dict = {}
    for f in sorted((out / "strict").glob("*.json")):
        for rec in json.loads(f.read_text()):
            c = tuple(rec["cell"])
            for t, v in zip(rec["daily"].get("time", []), rec["daily"].get("sum", [])):
                s.setdefault(c, {})[date.fromisoformat(t)] = float(v) if v is not None else float("nan")
    return s


def cmd_score(out: Path) -> dict:
    d = sun.rows()
    f9 = sun.features(d, sun.load_series(out))
    fs = sun.features(d, load_strict(out))
    full = sky.load_rows()
    k = list(sun.WINDOWS)
    pred = {a: pd.Series(np.nan, index=d.index) for a in ("C0", "R9", "RS")}
    for fold in sorted(d.fold.unique()):
        m = sky.fit_arm(full[(full.fold != fold) & full.year.isin(sky.TRAIN_YEARS)], [])
        base = pd.Series(sky.predict_arm(m, d), index=d.index)
        tr = d.index[(d.fold != fold) & d.year.isin(list(sun.STAGE2_YEARS))]
        te = d.index[(d.fold == fold) & d.year.isin(YEARS)]
        res = (d.loc[tr, "temp"] - base.loc[tr]).to_numpy(float)
        b0 = sun.ols(np.zeros((len(tr), 0)), res)
        br = sun.ols(f9.loc[tr, k].to_numpy(float), res)
        pred["C0"].loc[te] = base.loc[te] + b0[0]
        pred["R9"].loc[te] = base.loc[te] + sun.ols_predict(br, f9.loc[te, k].to_numpy(float))
        pred["RS"].loc[te] = base.loc[te] + sun.ols_predict(br, fs.loc[te, k].to_numpy(float))
    t = d[d.year.isin(YEARS)]
    ok = f9.loc[t.index, k].notna().all(axis=1) & fs.loc[t.index, k].notna().all(axis=1)
    tm = t[ok]
    e = {a: (pred[a].loc[tm.index] - tm.temp).to_numpy(float) for a in pred}
    g = tm.group.to_numpy()
    agree = {c: {"r": round(float(np.corrcoef(f9.loc[tm.index, c], fs.loc[tm.index, c])[0, 1]), 3),
                 "strict_minus_9km": round(float((fs.loc[tm.index, c] - f9.loc[tm.index, c]).mean()), 4)} for c in k}
    res = {"label": "amendment A1: post-hoc and exploratory, decides nothing", "seed": SEED,
           "rows_2024_25": int(len(t)), "matched_rows": int(len(tm)), "dropped": int((~ok).sum()),
           "waters": int(tm.group.nunique()),
           "rmse": {a: sky.rmse(e[a]) for a in e},
           "r9_minus_c0": sky.boot_diff(e["R9"], e["C0"], g, seed=SEED),
           "rstrict_minus_c0": sky.boot_diff(e["RS"], e["C0"], g, seed=SEED),
           "rstrict_minus_r9": sky.boot_diff(e["RS"], e["R9"], g, seed=SEED),
           "clearness_agreement": agree}
    p = sky.REPO / "data" / "research" / "sat_sun_lake.v1.json"
    doc = json.loads(p.read_text())
    doc["amendment_a1_strict_lead"] = res
    p.write_text(json.dumps(doc, indent=1, default=float) + "\n")
    return res


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("stage", choices=["fetch", "score"])
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args()
    r = {"fetch": cmd_fetch, "score": cmd_score}[ns.stage](ns.out)
    if r:
        print(json.dumps(r))
