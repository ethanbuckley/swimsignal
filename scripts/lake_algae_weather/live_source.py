"""ALGAE-WEATHER: is Open-Meteo's forecast weather a fair stand-in for ERA5-Land? (docs/LAKE-ALGAE-WEATHER-2027.md)

Development check on seen seasons, written before the 2027 shadow log starts. It changes no frozen file.

  fetch    Open-Meteo's archive of past forecasts (best_match, the build's default) at the 12 grid cells of the 18
           lake bathing waters, hourly temperature, wind and sunshine, 24 April to 30 September 2025 and 2026.
           Two requests, about 82 of Open-Meteo's calls, from this Mac. Kept under OUT.
  compare  The daily inputs by the shadow's rules (lake_algae_weather_shadow.daily) beside ERA5-Land's, and the frozen
           W and R2 applied to the 2025-26 checks with each source. Writes docs/lake-algae-weather/live_source.json.

No dipcast module is imported. The checks file and ERA5-Land table are read only and their hashes checked.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import lake_algae_weather_shadow as sh  # noqa: E402
import model as md  # noqa: E402

OUT_DOC = md.DOCS / "live_source.json"
URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
SEASONS = {2025: ("2025-04-24", "2025-09-30"), 2026: ("2026-04-24", "2026-09-30")}
MAX_REQUESTS = 2
SEED = 20261215


def _cells() -> pd.DataFrame:
    s = md.pr.lake_sites(md.SITES_JSON)
    cl = [sh.cell(r.lat, r.lon) for r in s.itertuples()]
    return s.assign(cell_lat=[c[0] for c in cl], cell_lon=[c[1] for c in cl])


def fetch(out: Path) -> None:
    import httpx
    out.mkdir(parents=True, exist_ok=True)
    cells = sorted(set(zip(_cells()["cell_lat"], _cells()["cell_lon"], strict=True)))
    ledger = out / "ledger.jsonl"
    done = len(ledger.read_text().splitlines()) if ledger.exists() else 0
    for season, (a, b) in SEASONS.items():
        dest = out / f"openmeteo_{season}.json"
        if dest.exists():
            continue
        if done >= MAX_REQUESTS:
            raise SystemExit("request cap reached")
        params = {"latitude": ",".join(f"{c[0]:.3f}" for c in cells),
                  "longitude": ",".join(f"{c[1]:.3f}" for c in cells),
                  "hourly": sh.HOURLY, "wind_speed_unit": "ms", "timezone": "UTC", "start_date": a, "end_date": b}
        t0 = time.time()
        r = httpx.get(URL, params=params, timeout=120)
        done += 1
        with ledger.open("a") as f:
            f.write(json.dumps({"season": season, "status": r.status_code, "bytes": len(r.content),
                                "seconds": round(time.time() - t0, 1), "cells": len(cells)}) + "\n")
        r.raise_for_status()
        res = r.json()
        res = res if isinstance(res, list) else [res]
        dest.write_text(json.dumps([{"cell": list(c), "hourly": x["hourly"]} for c, x in zip(cells, res, strict=True)]))
        print(season, r.status_code, len(r.content), "bytes")


def live_daily(out: Path) -> pd.DataFrame:
    parts = []
    for season in SEASONS:
        for x in json.loads((out / f"openmeteo_{season}.json").read_text()):
            d = sh.daily(x["hourly"]).assign(cell_lat=x["cell"][0], cell_lon=x["cell"][1])
            parts.append(d)
    return pd.concat(parts, ignore_index=True)


def compare(out: Path, checks: Path, era5_out: Path) -> None:
    spec = json.loads(md.FROZEN.read_text())
    if spec["weather_sha256"] != md.sha(era5_out / "weather.parquet"):
        raise SystemExit("ERA5-Land weather.parquet differs from the frozen hash")
    sites = _cells()
    live = live_daily(out)
    live["day_utc"] = live["day_utc"].astype(str)
    lw = sites[["wqa_point", "cell_lat", "cell_lon"]].merge(live, on=["cell_lat", "cell_lon"])
    era = pd.read_parquet(era5_out / "weather.parquet")
    both = era.merge(lw, on=["wqa_point", "day_utc"], suffixes=("_era", "_live"))
    both = both[pd.to_datetime(both["day_utc"]).dt.month.isin(md.MONTHS)]
    cells_once = both.drop_duplicates(["cell_lat", "cell_lon", "day_utc"])
    inputs = {}
    for k in md.WEATHER:
        dd = (cells_once[f"{k}_live"] - cells_once[f"{k}_era"]).dropna()
        inputs[k] = {"cell_days": int(len(dd)), "mean_live_minus_era": float(dd.mean()), "sd": float(dd.std()),
                     "corr": float(cells_once[[f"{k}_live", f"{k}_era"]].corr().iloc[0, 1]),
                     "fit_sd": float(spec["models"]["W"]["scale"][spec["models"]["W"]["names"].index(k)])}
    # The checks with each source's weather.
    allr = md.rows(checks, era5_out)
    te = allr[allr["season"].isin(md.READ_SEASONS)].reset_index(drop=True)
    lwi = lw.set_index(["wqa_point", "day_utc"])
    feats = {k: [] for k in md.WEATHER}
    for r in te.itertuples():
        days = [str(r.date - pd.Timedelta(days=k).to_pytimedelta()) for k in range(1, md.WINDOW_DAYS + 1)]
        sub = lwi.reindex([(r.wqa_point, d) for d in days])
        for k in md.WEATHER:
            x = sub[k].to_numpy(dtype=float)
            feats[k].append(float(x.mean()) if np.isfinite(x).all() else np.nan)
    tl = te.copy()
    for k in md.WEATHER:
        tl[k] = feats[k]
    ok = np.isfinite(te[list(md.WEATHER)]).all(axis=1) & np.isfinite(tl[list(md.WEATHER)]).all(axis=1)
    te, tl = te[ok].reset_index(drop=True), tl[ok].reset_index(drop=True)
    y = te["y"].to_numpy()
    rates, pooled = spec["own_rates"], spec["pooled_rate"]
    p = {"R2": md.predict(spec["models"]["R2"], te, rates, pooled),
         "W_era": md.predict(spec["models"]["W"], te, rates, pooled),
         "W_live": md.predict(spec["models"]["W"], tl, rates, pooled)}
    rng = np.random.default_rng(SEED)
    res = {"note": "development: 2025-26 were the record's read seasons, so these rows are seen",
           "url": URL, "model": "best_match", "inputs": inputs, "rows": int(len(te)), "events": int(y.sum()),
           "dropped_no_weather": int((~ok).sum()), "B": spec["B"],
           "brier": {k: md.brier(v, y) for k, v in p.items()}, "auc": {k: md.auc(v, y) for k, v in p.items()},
           "calibration_ratio": {k: float(v.mean() / y.mean()) for k, v in p.items()}}
    for arm in ("W_era", "W_live"):
        bs = md.boot(te, p["R2"], p[arm], rng)
        res[f"{arm}_vs_R2"] = {
            "gain": md.brier(p["R2"], y) - md.brier(p[arm], y),
            "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
            "by_season": {int(s): md.brier(p["R2"][te["season"] == s], y[te["season"] == s])
                          - md.brier(p[arm][te["season"] == s], y[te["season"] == s]) for s in md.READ_SEASONS}}
    res["live_minus_era_chance"] = {"mean": float((p["W_live"] - p["W_era"]).mean()),
                                    "mean_abs": float(np.abs(p["W_live"] - p["W_era"]).mean())}
    res["sources_sha256"] = {f"openmeteo_{s}.json": md.sha(out / f"openmeteo_{s}.json") for s in SEASONS}
    res["checks_sha256"] = md.CHECKS_SHA
    OUT_DOC.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("fetch", "compare"))
    ap.add_argument("--out", type=Path, required=True, help="scratch folder for the Open-Meteo answers")
    ap.add_argument("--era5-out", type=Path, help="the record's OUT (weather.parquet)")
    ap.add_argument("--checks", type=Path, help="#377's checks.parquet")
    a = ap.parse_args(argv)
    if a.command == "fetch":
        fetch(a.out)
    else:
        if md.sha(a.checks) != md.CHECKS_SHA:
            raise SystemExit("checks.parquet is not #377's file")
        compare(a.out, a.checks, a.era5_out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
