"""The day's sea temperature file, made by the build itself when the Mac's has not come (sea_temp.attach).

The same dataset as scripts/make_sea_temp.py, read from Copernicus Marine's open store over plain HTTPS, with no login,
as coast_hours.py reads the waves. One file an hour covers every water, so six days are 144 files, about 145 MB and 20
seconds, once a day: the build keeps the result. No Open-Meteo call.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import numpy as np

from dipcast import coast_hours, sea_temp

STORE = ("https://s3.waw3-1.cloudferro.com/mdl-arco-time-041/arco/NWSHELF_ANALYSISFORECAST_PHY_004_013/"
         "cmems_mod_nws_phy-sst_anfc_1.5km-2D_PT1H-i_202511/timeChunked.zarr")
VARIABLE = "thetao"
DAYS = 6             # UK days from today, today included, as the Mac's file
BUDGET_S = 90.0
MOVED = (0.005, 0.01)   # degrees of latitude and longitude: further, and the model's grid has moved


def read(now: datetime, store: coast_hours.Store | None = None) -> dict:
    """The file, as scripts/make_sea_temp.py writes it. Raises when the store does not answer in time, or when fewer
    than half the waters get today."""
    store = store or coast_hours.Store(STORE, BUDGET_S)
    waters = sea_temp.waters()
    rows = {k: int(np.abs(store.lat - w["lat"]).argmin()) for k, w in waters.items()}
    cols = {k: int(np.abs(store.lon - w["lon"]).argmin()) for k, w in waters.items()}
    ids = [k for k, w in waters.items() if abs(store.lat[rows[k]] - w["lat"]) <= MOVED[0]
           and abs(store.lon[cols[k]] - w["lon"]) <= MOVED[1]]   # no value rather than a different square
    r, c = np.array([rows[k] for k in ids], dtype=int), np.array([cols[k] for k in ids], dtype=int)
    start = datetime.fromtimestamp(coast_hours.midnight(now), UTC)
    hours = [start + timedelta(hours=h) for h in range(24 * DAYS + 1)]   # one over, for the 25-hour day
    with ThreadPoolExecutor(coast_hours.WORKERS) as pool:
        got = np.array(list(pool.map(lambda t: store.at(VARIABLE, int(t.timestamp()), r, c), hours)))
    sites = {}
    for n, k in enumerate(ids):
        means = sea_temp.daily_means(hours, [float(v) if np.isfinite(v) else None for v in got[:, n]])
        if means:
            sites[k] = {d: round(v, 2) for d, v in means.items()}
    today = now.astimezone(sea_temp.UK).date().isoformat()
    have = sum(today in v for v in sites.values())
    if have < len(waters) / 2:
        raise ValueError(f"only {have} of {len(waters)} waters have today")
    return {"fetched_at": now.astimezone(UTC).isoformat(timespec="seconds"), "dataset": sea_temp.DATASET,
            "credit": sea_temp.CREDIT, "sites": sites}
