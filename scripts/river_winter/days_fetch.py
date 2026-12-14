"""The forecast rain for docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md, from this Mac, never from CI.

    export DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache PYTHONPATH=src
    python scripts/river_winter/days_fetch.py <scratch cache> <shared rain cache>

For each cell in docs/river-winter-days/cells.csv: when the shared cache's lead files cover both date spans at every
lead, they are copied into the scratch cache; otherwise the spans are requested from Open-Meteo's previous-runs API
(rainfall_leads.py's variables, 5 cells a request, 5 s apart). The shared cache is read, never written. One ledger
line per request in docs/river-winter-days/fetch_ledger.jsonl; a refusal stops the fetch; at most 1,000 weighted
calls a UTC day (Open-Meteo's rule: variables / 10 x days / 14 a cell)."""

from __future__ import annotations

import json
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "docs" / "river-winter-days"
SPANS = {"a": ("2024-01-01", "2024-04-30"), "b": ("2024-08-15", "2025-04-30")}
LEADS_FROM = "2024-02-08"     # the archive's leads 1 to 4 start between 3 and 6 February 2024
BATCH, PACE_S, DAY_CAP = 5, 5.0, 1000.0
FULL = 0.99


def weight(n_cells: int, start: str, end: str, n_vars: int = 5) -> float:
    days = (pd.Timestamp(end) - pd.Timestamp(start)).days + 1
    return n_cells * n_vars / 10 * days / 14


def covered(shared: Path, key: str) -> bool:
    files = [shared / f"leads_{key}_{y}.parquet" for y in (2024, 2025)]
    if not all(f.exists() for f in files):
        return False
    d = pd.concat(pd.read_parquet(f) for f in files)
    d["time"] = pd.to_datetime(d["time"], utc=True)
    for a, b in SPANS.values():
        idx = pd.date_range(pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC") + pd.Timedelta(hours=23), freq="h")
        for k in range(5):
            want = idx if k == 0 else idx[idx >= pd.Timestamp(LEADS_FROM, tz="UTC")]
            v = d[d["lead"] == k].set_index("time")["precip_mm"].reindex(want)
            if np.isfinite(v.to_numpy(dtype=float)).mean() < FULL:
                return False
    return True


def spent_today(ledger: Path) -> float:
    if not ledger.exists():
        return 0.0
    today = datetime.now(UTC).date().isoformat()
    return sum(json.loads(x)["weight"] for x in ledger.read_text().splitlines() if x.startswith('{"at": "' + today))


def main(cache: Path, shared: Path) -> None:
    from dipcast.ingest.rainfall import _request, cell_key
    from dipcast.ingest.rainfall_leads import LEADS, PREVIOUS_RUNS, VARS
    assert cache.resolve() != shared.resolve(), "the scratch cache must not be the shared cache"
    rain = cache / "rain"
    rain.mkdir(parents=True, exist_ok=True)
    cells = pd.read_csv(OUT / "cells.csv")
    ledger = OUT / "fetch_ledger.jsonl"
    todo = []
    for _, r in cells.iterrows():
        key = cell_key(float(r["cell_lat"]), float(r["cell_lon"]))
        if covered(shared, key):
            for y in (2024, 2025):
                shutil.copyfile(shared / f"leads_{key}_{y}.parquet", rain / f"leads_{key}_{y}.parquet")
        else:
            todo.append((float(r["cell_lat"]), float(r["cell_lon"])))
    print(f"{len(cells) - len(todo)} cells copied from the shared cache, {len(todo)} to request")
    for span, (start, end) in SPANS.items():
        for i in range(0, len(todo), BATCH):
            chunk = todo[i:i + BATCH]
            names = [rain / f"leads_{cell_key(*c)}_{span}.parquet" for c in chunk]
            if all(p.exists() for p in names):
                continue
            w = weight(len(chunk), start, end)
            if spent_today(ledger) + w > DAY_CAP:
                raise SystemExit("today's cap is reached: run again after midnight UTC")
            params = {"latitude": ",".join(f"{c[0]:.3f}" for c in chunk), "longitude": ",".join(f"{c[1]:.3f}" for c in chunk),
                      "start_date": start, "end_date": end, "hourly": ",".join(VARS), "timezone": "UTC"}
            line = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "span": span, "cells": [cell_key(*c) for c in chunk],
                    "start": start, "end": end, "weight": round(w, 2)}
            try:
                res = _request(PREVIOUS_RUNS, params, retry_429=False)
            except Exception as e:  # noqa: BLE001 - a refusal or failure stops the fetch, logged
                line["status"] = f"failed: {type(e).__name__}"
                with ledger.open("a") as f:
                    f.write(json.dumps(line) + "\n")
                raise SystemExit(f"request refused or failed: {type(e).__name__}") from None
            results = res if isinstance(res, list) else [res]
            hours = 0
            for c, r, p in zip(chunk, results, names, strict=True):
                h = r["hourly"]
                t = pd.to_datetime(h["time"], utc=True)
                df = pd.concat([pd.DataFrame({"cell_lat": c[0], "cell_lon": c[1], "time": t, "lead": k,
                                              "precip_mm": np.asarray(h[v], dtype=float)}) for k, v in zip(LEADS, VARS, strict=True)],
                               ignore_index=True)
                df.to_parquet(p, index=False)
                hours += len(t)
            line.update({"status": "ok", "hours": hours})
            with ledger.open("a") as f:
                f.write(json.dumps(line) + "\n")
            print(json.dumps(line))
            time.sleep(PACE_S)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
