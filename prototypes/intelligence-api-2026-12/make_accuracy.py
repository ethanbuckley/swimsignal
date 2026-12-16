"""Build fixtures/accuracy.json: how the published spill forecast has done at each fixture place.

Run once by hand; the result is committed. Inputs are public: the state release's forecast log and live feed
history (DIPCAST state folder), scored under forecast_log.verify_live's rules, plus an overflow table with
long-run spill counts for the climatology baseline. Per place the figures are the plain sum of its upstream
overflows' rows, as dipcast.spot_scores does for the site's own spot pages.

    DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch> python make_accuracy.py --state <state> --overflows <parquet>
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

from dipcast import forecast_log as fl, spot_scores  # noqa: E402

UPSTREAM = REPO / "tests/fixtures/smoke/data/upstream"

def scored_rows(state: Path, cutoff: date) -> pd.DataFrame:
    con = duckdb.connect(str(state / "dipcast.duckdb"), read_only=True)
    rows = fl.select_decision_forecasts(con, cutoff)
    con.close()
    rows = rows[rows["before_cutoff"]].copy()
    hist = pd.read_parquet(state / "live_history.parquet")
    cov = fl.load_coverage(state / "live_coverage.parquet")
    polls = fl.load_poll_log(state / "poll_log.parquet")
    keys = rows[["site_id", "target_day"]].rename(columns={"target_day": "day"})
    rows["reason"] = fl.uncovered_reasons(keys, fl.coverage_checks(cov), fl.not_current_days(hist, polls),
                                          fl.observations_from(cov)).to_numpy()
    rows = rows[rows["reason"].isna()]
    obs = fl.observed_spill_days(hist).assign(y=1)
    rows = rows.merge(obs, left_on=["site_id", "target_day"], right_on=["site_id", "day"], how="left")
    rows["y"] = rows["y"].fillna(0).astype(int)
    return rows[["site_id", "target_day", "lead", "p_cal", "y"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", type=Path, required=True)
    ap.add_argument("--overflows", type=Path, required=True)
    a = ap.parse_args()
    live = json.loads((a.state / "verification_live.json").read_text())
    rows = scored_rows(a.state, date.fromisoformat(live["scoring_window"]["to_day"]))
    if len(rows) != live["n_scored"]:
        raise SystemExit(f"{len(rows)} rows, but verification_live.json scored {live['n_scored']}")
    up = {}
    for f in sorted(UPSTREAM.glob("*.json")):
        d = json.loads(f.read_text())
        up[d["id"]] = d["overflows"]
    df = pd.DataFrame({"overflow_id": rows["site_id"].astype(str), "day": rows["target_day"].astype(str),
                       "lead": rows["lead"], "observed": rows["y"], "forecast_calibrated": rows["p_cal"]})
    out = spot_scores.summarise(df, up)
    df["climatology"] = fl._site_climatology(df["overflow_id"], a.overflows)
    by_lead = {}
    for pid, ups in up.items():
        ids = {str(o["site_id"]) for o in ups}
        g = df[df["overflow_id"].isin(ids)]
        by_lead[pid] = [{"lead": int(k), "n": len(x), "spill_share": round(float(x["observed"].mean()), 4),
                         "brier": round(float(((x["forecast_calibrated"] - x["observed"]) ** 2).mean()), 5),
                         "climatology_brier": round(float(((x["climatology"] - x["observed"]) ** 2).mean()), 5)}
                        for k, x in g.groupby("lead")]
    out = {"note": ("Built by make_accuracy.py from the public state release of 15 Dec 2026, scored under "
                    "forecast_log.verify_live's rules (the Accuracy page's). Counts are of forecasts at the High "
                    "risk line, as on the site's spot pages; by_lead adds Brier scores for the API."),
           **out, "by_lead": by_lead,
           "service": {"generated_at": live["generated_at"], "n_scored": live["n_scored"],
                       "first_scored_day": live["scoring_window"]["first_scored_day"],
                       "last_scored_day": live["scoring_window"]["last_scored_day"],
                       "by_lead": [{k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()
                                    if k in ("lead", "n", "base_rate", "brier_cal", "climatology_brier")}
                                   for r in live["by_lead"]]}}
    (HERE / "fixtures/accuracy.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "service"}, indent=1, default=str)[:3000])
    assert np.isfinite(df["climatology"]).all()


if __name__ == "__main__":
    main()
