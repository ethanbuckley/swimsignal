"""Refit the spill model on GFS rain only (docs/GFS-RAIN-BACKTEST-2025.md, amendment 1), run once.

Runs scripts/train.py's held-out recipe unchanged (United Utilities, edm_events.parquet, train 2023-24, test
2025, NEG_FRAC 0.25, RECENCY 0.25) with one change: the hourly rain is the GFS short-range chain from NOAA's open
bucket instead of the Open-Meteo archive. Needs a scratch DIPCAST_ROOT whose data/processed holds
edm_events.parquet and annual_returns.parquet; the models it writes go there and nowhere else.
Usage: refit_gfs.py --chain DIR
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if Path(os.environ.get("DIPCAST_ROOT", REPO)).resolve() == REPO:
    sys.exit("Set DIPCAST_ROOT to a scratch folder first (AGENTS.md).")
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

chain = Path(sys.argv[sys.argv.index("--chain") + 1])
sys.argv = [sys.argv[0]]                     # train.py reads its own flags from argv: give it none

import pandas as pd  # noqa: E402

from backtest_2025 import chain_hourly  # noqa: E402
from dipcast import config  # noqa: E402
from dipcast.ingest.rainfall import grid_cell  # noqa: E402

spec = importlib.util.spec_from_file_location("train", REPO / "scripts" / "train.py")
train = importlib.util.module_from_spec(spec)
spec.loader.exec_module(train)


def gfs_rain() -> pd.DataFrame:
    ar = pd.read_parquet(config.PROCESSED / "annual_returns.parquet")
    a = ar[(ar.company == train.COMPANY) & ar.lat.notna()]
    cl, cn = grid_cell(a["lat"].to_numpy(), a["lon"].to_numpy())
    cells = sorted(set(zip(cl.tolist(), cn.tolist())))
    train.log.info("GFS chain rain for %d cells", len(cells))
    return chain_hourly(chain, cells, "2022-11-25", "2025-12-31 18:00")


train.load_rain_archive = gfs_rain
assert config.PROCESSED.resolve() != (REPO / "data" / "processed").resolve()
train.main()
