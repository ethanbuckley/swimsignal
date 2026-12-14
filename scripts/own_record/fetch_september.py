"""OWN-RECORD Read 2, September part (docs/OWN-RECORD-2026-12.md, Amendment 1): fetch 1 to 30 September 2026 hourly
rain from the Open-Meteo archive (no model named, as the fitting rows' files) for every cell of the frozen offsets'
overflows, into a scratch folder. Off CI, by hand, from the Mac:

    PYTHONPATH=src:scripts python scripts/own_record/fetch_september.py --out <scratch rain folder> [--dry-run]

Strict: one attempt per request; the first HTTP 429 or any other error stops the fetch. One request every 20 seconds.
A cell whose file is already in --out is skipped, so the same command resumes. Every request is logged, one JSON line.
Never writes to data/cache.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import httpx
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import live_status_test as lst  # noqa: E402  (cells_of, as the fit's rain loader uses it)

from dipcast import config  # noqa: E402
from dipcast.ingest import rainfall  # noqa: E402
from dipcast.ingest.rainfall import _request, _to_frame, cell_key  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", force=True)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("own_record.fetch_september")

START, END = "2026-09-01", "2026-09-30"
DAYS = 30
GAP_S = 20.0
OFFSETS = Path(__file__).resolve().parents[2] / "docs" / "OWN-RECORD-2026-12-offsets.csv"


def cells() -> list[tuple[float, float]]:
    f = pd.read_csv(OFFSETS, dtype={"site_id": str})
    return sorted(lst.cells_of(f[["site_id", "lat", "lon"]]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    allc = cells()
    todo = [c for c in allc if not (out / f"archive_{cell_key(*c)}_2026sep.parquet").exists()]
    chunks = [todo[i:i + rainfall.BATCH] for i in range(0, len(todo), rainfall.BATCH)]
    weight = sum(rainfall.call_weight(len(ch), DAYS) for ch in chunks)
    print(json.dumps({"cells": len(allc), "to_fetch": len(todo), "requests": len(chunks), "weight": round(weight, 1),
                      "minutes_at_pace": round(len(chunks) * GAP_S / 60, 1)}))
    if a.dry_run:
        return
    host = httpx.URL(config.OPEN_METEO_ARCHIVE).host
    with open(out / "requests_2026sep.jsonl", "a") as logf:
        for i, chunk in enumerate(chunks):
            t0 = time.time()
            params = {"latitude": ",".join(f"{c[0]:.3f}" for c in chunk),
                      "longitude": ",".join(f"{c[1]:.3f}" for c in chunk),
                      "start_date": START, "end_date": END, "hourly": "precipitation", "timezone": "UTC"}
            before = rainfall._requests.get(host, 0)
            entry = {"at": pd.Timestamp.now("UTC").isoformat(), "cells": len(chunk), "days": DAYS,
                     "weight": round(rainfall.call_weight(len(chunk), DAYS), 3), "first_cell": cell_key(*chunk[0])}
            try:
                res = _request(config.OPEN_METEO_ARCHIVE, params, attempts=1, retry_429=False)
            except Exception as e:
                entry.update(status="failed", error=str(e)[:300], attempts=rainfall._requests.get(host, 0) - before)
                logf.write(json.dumps(entry) + "\n")
                logf.flush()
                log.error("stopped at request %d of %d: %s", i + 1, len(chunks), e)
                raise SystemExit(1) from e
            for (cl, cn), r in zip(chunk, res if isinstance(res, list) else [res], strict=True):
                _to_frame(r, cl, cn).to_parquet(out / f"archive_{cell_key(cl, cn)}_2026sep.parquet", index=False)
            entry.update(status="ok", attempts=rainfall._requests.get(host, 0) - before)
            logf.write(json.dumps(entry) + "\n")
            logf.flush()
            log.info("request %d/%d ok", i + 1, len(chunks))
            time.sleep(max(0.0, GAP_S - (time.time() - t0)))


if __name__ == "__main__":
    main()
