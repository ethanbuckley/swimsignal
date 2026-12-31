"""A copy of the forecast log in which `p_cal` is the forecast without live status, for the weather test
(docs/ENGINE-WX-PROSPECTIVE-2026-12.md, amendment 1).

Live status was switched on on 15 December 2026, so since then `p_cal` counts each overflow's own status where it is
known. The frozen arms do not. This rewrites only those rows, in a new copy, from what the same log row holds:
`p_cal_single` at leads 0 and 1, and the members' mean at leads 2 to 4 where all three exist
(forecast.ensemble_headline). Nothing frozen changes: run the frozen `replay_arms.py score` on the copy.

    python scripts/engine/no_status_reference.py <copy of dipcast.duckdb> <new file>
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import duckdb

TOL = 1e-5   # members are stored to 5 decimal places
REBUILT = """CASE WHEN lead >= 2 AND len(p_cal_members) = 3
    AND len(list_filter(p_cal_members, lambda x: x IS NOT NULL AND NOT isnan(x))) = 3
    THEN list_avg(p_cal_members) ELSE p_cal_single END"""
SWITCHED = "contains(coalesce(version, ''), 'status=live-status-v1')"


def rewrite(src: Path, dst: Path) -> dict:
    """Copy `src` to `dst` and set p_cal to the rebuild on rows with a known status. Stops, leaving no copy, if the
    rebuild differs from p_cal on a row whose status was not known (there the two are the same forecast), or if a
    known row has no rebuild."""
    if dst.exists() or src.resolve() == dst.resolve():
        raise ValueError(f"{dst} exists: give a new file")
    shutil.copyfile(src, dst)
    con = duckdb.connect(str(dst))
    try:
        unknown = con.execute(f"""SELECT count(*), count(*) FILTER (WHERE abs(p_cal - ({REBUILT})) > {TOL})
            FROM forecast_overflows WHERE {SWITCHED} AND NOT coalesce(status_known, FALSE)
            AND p_cal_single IS NOT NULL""").fetchall()[0]
        lost = con.execute(f"""SELECT count(*) FROM forecast_overflows WHERE {SWITCHED} AND status_known
            AND coalesce(rain_available, TRUE) AND ({REBUILT}) IS NULL""").fetchall()[0][0]
        changed = None
        if not unknown[1] and not lost:
            changed = con.execute(f"""UPDATE forecast_overflows SET p_cal = ({REBUILT})
                WHERE {SWITCHED} AND status_known AND ({REBUILT}) IS NOT NULL""").fetchall()[0][0]
    finally:
        con.close()
    if changed is None:
        dst.unlink()
        raise ValueError(f"the rebuild does not hold: {unknown[1]} of {unknown[0]} unknown rows differ, "
                         f"{lost} known rows have none")
    return {"unknown_rows_checked": unknown[0], "rows_rewritten": changed}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path)
    a = ap.parse_args(argv)
    try:
        print(rewrite(a.src, a.dst))
    except ValueError as e:
        sys.exit(str(e))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
