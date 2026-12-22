"""What the forecast said at each spot the day before, against what the spills later gave.

The spot page's "How reliable is this forecast?" (site/reliability.js) reads data/spot_record.json, written by
the build from the published data/verification_spots_live.csv (one row per spot, target day and lead). Each
spot's counts are its own days: nothing is added up across spots.

Misses and false alarms are given only where a spot has at least MIN_EACH checked days that turned out High
risk and as many that did not (spot_scores.MIN_SPILLS, the site's line for giving a share). Below it the file
holds the sample sizes alone.

May to September 2027, the window of the 2027 primary evaluation, is left out until that evaluation is read.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast.forecast_log import SPOTS_CSV
from dipcast.spot_scores import MIN_SPILLS

log = logging.getLogger(__name__)

FILE = "spot_record.json"
LEAD = 1   # the forecast made the day before
HIGH = 40  # the High risk line, on the 0-100 scale the CSV's header defines
MIN_EACH = MIN_SPILLS
HELD_BACK = (pd.Timestamp("2027-05-01"), pd.Timestamp("2027-09-30"))
SUMMER = range(5, 10)   # May to September


def _high(x: pd.Series) -> pd.Series:
    """The CSV's level rule: rounded to 3 places, times 100, rounded half up, High from 40."""
    return np.floor(x.round(3) * 100 + 0.5) >= HIGH


def _record(rows: pd.DataFrame) -> dict:
    g = rows.dropna(subset=["forecast", "observed"])
    y, f = _high(g["observed"]), _high(g["forecast"])
    r = {"days_forecast": int(rows["forecast"].notna().sum()), "days_checked": len(g),
         "first_day": str(g["day"].min().date()) if len(g) else None,
         "last_day": str(g["day"].max().date()) if len(g) else None,
         "summer_days": int(g["day"].dt.month.isin(SUMMER).sum()),
         "high_days": int(y.sum()), "other_days": int((~y).sum())}
    if r["high_days"] >= MIN_EACH and r["other_days"] >= MIN_EACH:
        r |= {"hits": int((f & y).sum()), "misses": int((~f & y).sum()), "false_alarms": int((f & ~y).sum())}
    return r


def summarise(rows: pd.DataFrame) -> dict:
    """`rows` is the CSV with `day` parsed. Returns the file's fields apart from generated_at and credits."""
    mine = rows[rows["lead"] == LEAD]
    held = mine["day"].between(*HELD_BACK)
    spots = {str(sid): _record(g) for sid, g in mine[~held].groupby("spot_id")}
    return {"lead": LEAD, "high_from": HIGH, "min_each": MIN_EACH, "held_back": bool(held.any()), "spots": spots}


def write(site: Path, generated: pd.Timestamp, credits: dict) -> int | None:
    """data/spot_record.json, from the spot-level CSV this build has just published (build_site.publish_spots_csv
    publishes it only when it agrees with verification.json). Without that file any old copy is removed.
    Returns the number of spots written, or None."""
    src, dst = site / "data" / SPOTS_CSV, site / "data" / FILE
    if not src.exists():
        dst.unlink(missing_ok=True)
        log.info("no spot-level rows published: %s not written", FILE)
        return None
    rows = pd.read_csv(src, comment="#", parse_dates=["day"], dtype={"spot_id": str})
    out = {"generated_at": generated.isoformat(), **summarise(rows), "credits": credits}
    dst.write_text(json.dumps(out, separators=(",", ":")))
    return len(out["spots"])
