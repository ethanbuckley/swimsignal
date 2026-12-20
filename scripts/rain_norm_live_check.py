"""The second check of docs/RAIN-NORM-CHECK-2026-12.md: the forecast API's past 31 days (the live tile's source)
against the archive for the same days, at the squares of the places the first check scored. 7-day totals, their ratio
and their class against the cached archive norm (2023 to 2025). Requests: one forecast and one archive request per 50
squares, about one Open-Meteo call a square each. Writes docs/RAIN-NORM-CHECK-2026-12-live-readout.json.

    python scripts/rain_norm_live_check.py --weeks DIR/weeks.csv --start 2026-11-18 --end 2026-12-13
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rain_norm_check as rc  # noqa: E402

ROOT = rc.ROOT


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--weeks", type=Path, required=True, help="the first check's weeks.csv")
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--cache", type=Path, default=ROOT / "data" / "cache")
    ap.add_argument("--readout", type=Path, default=ROOT / "docs" / "RAIN-NORM-CHECK-2026-12-live-readout.json")
    a = ap.parse_args(argv)
    places = set(pd.read_csv(a.weeks).place)
    rows = [r for f in ("spots.csv", "spots-osm.csv") for r in csv.DictReader((ROOT / f).open())]
    cells = sorted({(rc.cell(float(r["lat"])), rc.cell(float(r["lon"]))) for r in rows if r["id"] in places})
    live, arc = {}, {}
    for i in range(0, len(cells), 50):
        ch = cells[i:i + 50]
        p = {"latitude": ",".join(c[0] for c in ch), "longitude": ",".join(c[1] for c in ch), "hourly": "precipitation", "timezone": "UTC"}
        x = httpx.get("https://api.open-meteo.com/v1/forecast", params={**p, "past_days": 31, "forecast_days": 1}, timeout=90).json()
        time.sleep(2)
        y = httpx.get("https://archive-api.open-meteo.com/v1/archive", params={**p, "start_date": a.start, "end_date": a.end}, timeout=90).json()
        time.sleep(2)
        for c, u, v in zip(ch, x if isinstance(x, list) else [x], y if isinstance(y, list) else [y], strict=True):
            live[c] = pd.Series(u["hourly"]["precipitation"], index=pd.to_datetime(u["hourly"]["time"], utc=True), dtype=float)
            arc[c] = pd.Series(v["hourly"]["precipitation"], index=pd.to_datetime(v["hourly"]["time"], utc=True), dtype=float)
    files = rc.archive_files(a.cache)
    weeks, pairs = [], []
    for c in cells:
        d = pd.concat([live[c].rename("f"), arc[c].rename("a")], axis=1).dropna()
        w = d.resample("D").sum().rolling(7).sum().dropna()
        weeks.append(w)
        yrs = {y: f for y, f in files.get(c, {}).items() if y in rc.YEARS}
        if len(yrs) < 3:
            continue
        mw = rc.week_totals(rc.model_days(yrs)).dropna()
        doy = mw.index.day_of_year.to_numpy()
        for e, row in w.iterrows():
            dv = np.abs(doy - e.day_of_year)
            lo, hi = np.percentile(mw.to_numpy()[np.minimum(dv, 366 - dv) <= rc.HALF_WINDOW], [rc.LOW, rc.HIGH])
            k = lambda v, lo=lo, hi=hi: "drier" if v < lo else "wetter" if v > hi else "usual"  # noqa: E731
            pairs.append((k(row.f), k(row.a)))
    W = pd.concat(weeks)
    res = {"squares": len(cells), "square_weeks": len(W), "ratio_live_to_archive": round(float(W.f.sum() / W.a.sum()), 3),
           "corr": round(float(W.corr().iloc[0, 1]), 3), "median_abs_diff_mm": round(float((W.f - W.a).abs().median()), 1),
           "class_pairs": len(pairs), "class_agreement": round(float(np.mean([x == y for x, y in pairs])), 3),
           "live_drier_archive_not": int(sum(x == "drier" and y != "drier" for x, y in pairs)),
           "live_wetter_archive_not": int(sum(x == "wetter" and y != "wetter" for x, y in pairs))}
    res["bars"] = {"ratio_0.90_to_1.10": 0.9 <= res["ratio_live_to_archive"] <= 1.1, "class_agreement_ge_0.80": res["class_agreement"] >= 0.8}
    res["passes"] = all(res["bars"].values())
    a.readout.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
