"""Forecast rain by lead time for BROWN-LEADS (docs/BROWN-WATER-2026-12.md, follow-up 2), from this Mac, never CI.

    uvx --with httpx --with pandas --with pyarrow --with numpy python scripts/brown_water/fetch_forecast_rain.py \
        --out "$HOME/dipcast-scratch/brown-water/leads" --dry-run      # or --status, or neither to fetch

It is the coastal C1 leads fetch (scripts/coastal_c1/fetch_leads.py) with other cells and dates: the same address,
variables, ledger, refusal rule, retries and resume, so none of that is written twice. What it asks for: hourly
`precipitation` and `precipitation_previous_day1` to `5` from Open-Meteo's previous-runs API, for the 57 rain cells
in docs/brown-water/lead_cells.csv, 28 Jan 2024 to 30 Sep 2026 in three yearly requests per batch of cells. Each
cell-year answer is <out>/rain/<year>/<cell>.parquet with columns time, lead0 to lead5. No sonde reading is read here.

It sends nothing unless the statement (follow-up 2 in the record) is committed and pushed. Its cap and pace differ
from the coastal fetch's and are set in the statement: at most DAILY_CAP weighted calls a UTC day, PACE_S seconds
between requests.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import UTC, date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO / "scripts" / "coastal_c1"))
import fetch_leads as coastal  # noqa: E402
import fetch_rain as base  # noqa: E402

CELLS = REPO / "docs" / "brown-water" / "lead_cells.csv"
STATEMENT = REPO / "docs" / "BROWN-WATER-2026-12.md"
YEARS = {2024: ("2024-01-28", "2024-12-31"), 2025: ("2025-01-01", "2025-12-31"), 2026: ("2026-01-01", "2026-09-30")}
BATCH = 5            # 5 cells a request: 58.5 to 78.2 weighted calls
PACE_S = 10.0        # so at most about 470 weighted calls a minute; Open-Meteo's free limit is 600
DAILY_CAP = 2500.0   # the whole fetch (2,386.7) fits in one UTC day
FIRST_DAY = date(2026, 12, 5)


def season_days(year: int) -> tuple[str, str, int]:
    start, end = YEARS[year]
    return start, end, (date.fromisoformat(end) - date.fromisoformat(start)).days + 1


def cells(_sites: Path | None = None) -> list[tuple[float, float]]:
    with CELLS.open() as f:
        return sorted({(float(r["lat"]) + 0.0, float(r["lon"]) + 0.0) for r in csv.DictReader(f)})


def statement_pushed() -> bool:
    """The record holds follow-up 2, has no uncommitted change, and its last commit is on a remote branch."""
    if "## Follow-up 2: BROWN-LEADS" not in STATEMENT.read_text():
        return False
    rel = str(STATEMENT.relative_to(REPO))
    git = ["git", "-C", str(REPO)]
    if subprocess.run(git + ["status", "--porcelain", rel], capture_output=True, text=True).stdout.strip():
        return False
    last = subprocess.run(git + ["log", "-1", "--format=%H", "--", rel], capture_output=True, text=True).stdout.strip()
    remote = subprocess.run(git + ["branch", "-r", "--contains", last], capture_output=True, text=True).stdout
    return bool(last and remote.strip())


def install() -> None:
    """The coastal leads fetch, pointed at these cells and years. fetch_rain's functions read these module names when
    they are called, and coastal.params, coastal.frames and coastal.job_weight call base.season_days."""
    coastal.install()
    base.SEASONS = base.FIT_SEASONS = tuple(YEARS)
    base.BACKTEST_SEASONS = ()
    base.season_days, base.cells = season_days, cells
    base.BATCH, base.PACE_S, base.FIRST_DAY = BATCH, PACE_S, FIRST_DAY
    base.MODEL = "previous runs, default model"
    base.USER_AGENT = "swimsignal-research (brown water leads, previous runs)"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="a folder outside every checkout; the ledger lives there")
    ap.add_argument("--dry-run", action="store_true", help="print the fetch's size; send nothing")
    ap.add_argument("--status", action="store_true", help="print progress and today's calls; send nothing")
    a = ap.parse_args(argv)
    install()
    out = a.out.expanduser()
    if a.dry_run:
        print(json.dumps(base.dry_run(cap=DAILY_CAP), indent=1))
        return base.OK
    if a.status:
        out.mkdir(parents=True, exist_ok=True)
        base.summary(out, cells(), datetime.now(UTC).date().isoformat(), cap=DAILY_CAP)
        return base.OK
    if not statement_pushed():
        print("The statement (follow-up 2) is not committed and pushed. No request sent.")
        return base.TOO_EARLY
    return base.run(out, cap=DAILY_CAP)


if __name__ == "__main__":
    sys.exit(main())
