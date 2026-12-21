"""How the forecast level has done at each spot, one spot at a time (docs/FORECAST-EVIDENCE-2026-12.md).

Reads the published data/verification_spots_live.csv (one row per spot, target day and lead: the forecast
index as issued, the index worked out from the spills that happened, and the long-run reference) and writes
one JSON record per spot and lead. Nothing here pools spots: a spot's record holds only its own days.

Exploratory, on data already published. It changes no forecast, rule or preregistered read, and it leaves
May to September 2027, the window of the 2027 primary evaluation, out.

    python scripts/forecast_evidence/record.py verification_spots_live.csv record.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HIGH = 40  # the High risk line, on the 0-100 scale the file's header defines
# A comparison with a reference is made only with this much at the one spot. MIN_EACH is the site's existing
# rule for giving a share (spot_scores.MIN_SPILLS); MIN_SPELLS was added after looking at the counts, so that
# one wet fortnight cannot make a comparison on its own.
MIN_EACH = 10
MIN_SPELLS = 5
BLOCK_DAYS = 7  # whole weeks are resampled together, as wet days come in runs
DRAWS = 4000
SEALED = (pd.Timestamp("2027-05-01"), pd.Timestamp("2027-09-30"))


def high(x: pd.Series) -> pd.Series:
    """The file's level rule: rounded to 3 places, times 100, rounded half up, High from 40."""
    return np.floor(x.round(3) * 100 + 0.5) >= HIGH


def read(path: Path) -> pd.DataFrame:
    d = pd.read_csv(path, comment="#", parse_dates=["day"], dtype={"spot_id": str})
    return d[~d["day"].between(*SEALED)]


def spells(days: pd.Series) -> int:
    """Runs of High days: a new one starts after any day that is not the next calendar day."""
    return int((days.sort_values().diff() != pd.Timedelta(days=1)).sum()) if len(days) else 0


def warned(flag: pd.Series, y: pd.Series) -> dict:
    return {"hits": int((flag & y).sum()), "false_alarms": int((flag & ~y).sum())}


def difference(g: pd.DataFrame, ref: str) -> dict | None:
    """Mean squared error of the forecast index minus that of `ref`, on the same days, with a 90% interval from
    resampling calendar weeks. Below zero: the forecast was closer to what happened. None under 4 weeks."""
    g = g.dropna(subset=[ref])
    if g.empty:
        return None
    loss = (g["forecast"] - g["observed"]) ** 2 - (g[ref] - g["observed"]) ** 2
    week = (g["day"] - pd.Timestamp("2026-01-05")).dt.days // BLOCK_DAYS
    blocks = loss.groupby(week).agg(["sum", "size"])
    if len(blocks) < 4:
        return None
    rng = np.random.default_rng(0)
    pick = rng.integers(0, len(blocks), (DRAWS, len(blocks)))
    draws = blocks["sum"].to_numpy()[pick].sum(1) / blocks["size"].to_numpy()[pick].sum(1)
    lo, hi = np.quantile(draws, [0.05, 0.95])
    return {"days": len(g), "weeks": len(blocks), "mse_difference": round(float(loss.mean()), 5),
            "interval_90": [round(float(lo), 5), round(float(hi), 5)],
            "verdict": "closer" if hi < 0 else "further" if lo > 0 else "unclear"}


def records(d: pd.DataFrame) -> dict:
    """spot_id -> lead -> record. `previous` is the persistence reference: the index observed on the last whole
    day before the issue day (the lead 0 rows hold each day's observed index), where that day was observed."""
    seen = d[d["lead"] == 0].dropna(subset=["observed"]).set_index(["spot_id", "day"])["observed"]
    d = d.copy()
    back = d["day"] - pd.to_timedelta(d["lead"] + 1, unit="D")
    d["previous"] = seen.reindex(pd.MultiIndex.from_arrays([d["spot_id"], back])).to_numpy()
    out: dict = {}
    for (spot, lead), all_days in d.groupby(["spot_id", "lead"]):
        g = all_days.dropna(subset=["forecast", "observed"])
        y, f = high(g["observed"]), high(g["forecast"])
        r = {"days_forecast": int(all_days["forecast"].notna().sum()), "days_checked": len(g),
             "first_day": str(g["day"].min().date()) if len(g) else None,
             "last_day": str(g["day"].max().date()) if len(g) else None,
             "high_days": int(y.sum()), "other_days": int((~y).sum()), "spells": spells(g.loc[y, "day"]),
             "misses": int((~f & y).sum()), **warned(f, y)}
        r["comparable"] = r["high_days"] >= MIN_EACH and r["other_days"] >= MIN_EACH and r["spells"] >= MIN_SPELLS
        if r["comparable"]:
            r["against_long_run"] = difference(g, "climatology")
            r["against_previous"] = difference(g, "previous")
        out.setdefault(str(spot), {})[str(int(lead))] = r
    return out


def build(path: Path) -> dict:
    d = read(path)
    spots = records(d)
    done = d.dropna(subset=["forecast", "observed"])
    return {"high_from": HIGH, "min_each": MIN_EACH, "min_spells": MIN_SPELLS,
            "first_day": str(done["day"].min().date()) if len(done) else None,
            "last_day": str(done["day"].max().date()) if len(done) else None, "spots": spots}


def main(argv: list[str]) -> None:
    out = build(Path(argv[0]))
    Path(argv[1]).write_text(json.dumps(out, separators=(",", ":")))
    for lead in ("0", "1", "4"):
        r = [s[lead] for s in out["spots"].values() if lead in s]
        print(f"lead {lead}: {len(r)} spots, {sum(x['high_days'] == 0 for x in r)} with no High day checked, "
              f"{sum(x['comparable'] for x in r)} comparable")


if __name__ == "__main__":
    main(sys.argv[1:])
