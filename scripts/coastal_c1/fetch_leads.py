"""Forecast rain by lead time for the C1 leads test (docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md), from this Mac, never
from CI.

    uv run python scripts/coastal_c1/fetch_leads.py --out "$HOME/dipcast-scratch/coastal-c1-leads" --dry-run
    uv run python scripts/coastal_c1/fetch_leads.py --out "$HOME/dipcast-scratch/coastal-c1-leads" --status
    uv run python scripts/coastal_c1/fetch_leads.py --out "$HOME/dipcast-scratch/coastal-c1-leads"

It is fetch_rain.py's run with another address, other seasons and other variables: the same ledger, daily cap,
refusal rule, pacing and resume, so none of that is written twice. What it asks for: hourly `precipitation` (the
latest run for each hour) and `precipitation_previous_day1` to `5` (the forecast issued that many days before the
hour) from Open-Meteo's previous-runs API, for the same 185 cells, 24 April to 30 September of 2026, 2025 and 2024.
Each cell-season answer is <out>/rain/<season>/<cell>.parquet with columns time, lead0 to lead5. No sample result is
read here.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_rain as base  # noqa: E402

URL = "https://previous-runs-api.open-meteo.com/v1/forecast"
SEASONS = (2026, 2025, 2024)
LEADS = (0, 1, 2, 3, 4, 5)
VARS = ("precipitation", *(f"precipitation_previous_day{k}" for k in LEADS[1:]))
BATCH = 5                         # 5 cells a request is 34.3 weighted calls; 10 would be one 69-call request
FIRST_DAY = date(2026, 12, 4)     # the statement is pushed first; see its PR


def job_weight(season: int, chunk: list) -> float:
    return base.call_weight(len(chunk), base.season_days(season)[2], variables=len(VARS))


def params(season: int, chunk: list[tuple[float, float]]) -> dict:
    start, end, _ = base.season_days(season)
    return {"latitude": ",".join(f"{c[0]:.3f}" for c in chunk), "longitude": ",".join(f"{c[1]:.3f}" for c in chunk),
            "start_date": start, "end_date": end, "hourly": ",".join(VARS), "timezone": "UTC"}


def frames(body: bytes, season: int, chunk: list[tuple[float, float]]) -> list[pd.DataFrame]:
    """One frame per requested cell, in request order: time and lead0 to lead5. Raises ValueError for an answer that
    does not hold every hour of the season for every cell and every variable. A null hour stays NaN: the test's
    coverage rule deals with it, and a missing forecast is never zero rain."""
    data = json.loads(body)
    items = data if isinstance(data, list) else [data]
    if len(items) != len(chunk):
        raise ValueError(f"{len(items)} locations in the answer for {len(chunk)} asked")
    start, _, days = base.season_days(season)
    want = pd.date_range(start, periods=days * 24, freq="h", tz="UTC")
    out = []
    for (cl, cn), it in zip(chunk, items, strict=True):
        h = it["hourly"]
        t = pd.to_datetime(h["time"], utc=True)
        if len(t) != len(want) or not (t == want).all():
            raise ValueError(f"cell {base.cell_key(cl, cn)}: {len(t)} hours, expected {len(want)}")
        cols = {"cell_lat": cl, "cell_lon": cn, "time": t}
        for k, v in zip(LEADS, VARS, strict=True):
            a = np.array([np.nan if x is None else x for x in h[v]], dtype=float)
            if len(a) != len(want):
                raise ValueError(f"cell {base.cell_key(cl, cn)}: {v} has {len(a)} hours")
            cols[f"lead{k}"] = a
        cols["grid_lat"], cols["grid_lon"] = float(it.get("latitude", np.nan)), float(it.get("longitude", np.nan))
        out.append(pd.DataFrame(cols))
    return out


def install() -> None:
    """Point fetch_rain's run at this fetch. Its functions read these names from the module when they are called."""
    base.URL, base.SEASONS, base.BATCH, base.FIRST_DAY = URL, SEASONS, BATCH, FIRST_DAY
    base.FIT_SEASONS, base.BACKTEST_SEASONS = SEASONS, ()
    base.job_weight, base.params, base.frames = job_weight, params, frames
    base.USER_AGENT = "swimsignal-research (coastal C1 leads, previous runs)"


def main(argv: list[str] | None = None) -> int:
    install()
    return base.main(argv)


if __name__ == "__main__":
    sys.exit(main())
