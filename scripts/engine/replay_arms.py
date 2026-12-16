"""Offline four-arm replay (src/dipcast/engine/arm_replay.py; docs/ENGINE-ARM-REPLAY-2026-12.md).

Run with a scratch state and cache, never the build's:

  DIPCAST_STATE=/tmp/replay/state DIPCAST_CACHE=/tmp/replay/cache \\
    python scripts/engine/replay_arms.py run --db <copy of dipcast.duckdb> --out <dir> [--first D] [--last D] [--budget S]
  ... replay_arms.py score --db <copy> --out <dir>

`run` is resumable: days already written are skipped, and it stops starting new days after --budget seconds, so it
can be run in short pieces. `score` writes summary.json, fallback.csv, issue_times.csv and scored.parquet to --out.
The state folder must hold live_history.parquet, live_coverage.parquet and poll_log.parquet from the state release.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd

from dipcast import config
from dipcast import forecast_log as fl
from dipcast.engine import arm_replay as replay


def _ref(db: Path, last) -> pd.DataFrame:
    con = duckdb.connect(str(db), read_only=True)
    try:
        fc = fl.select_decision_forecasts(con, last)
    finally:
        con.close()
    fc = fc[fc["before_cutoff"] & (fc["issue_day"] >= replay.FIRST_DAY) & fc["lead"].isin(replay.LEADS)]
    fc = fc[fc["version"].fillna("").str.contains(f"spill={replay.SPILL_HASH};cal={replay.CAL_HASH}", regex=False)]
    return fc.reset_index(drop=True)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:12]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "score"])
    ap.add_argument("--db", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--first", type=lambda s: pd.Timestamp(s).date(), default=replay.FIRST_DAY)
    ap.add_argument("--last", type=lambda s: pd.Timestamp(s).date(), default=pd.Timestamp("2026-12-14").date())
    ap.add_argument("--budget", type=float, default=480.0)
    a = ap.parse_args(argv)
    if Path(config.STATE).resolve() == Path(config.PROCESSED).resolve():
        sys.exit("set DIPCAST_STATE to a scratch folder: the replay must not read or write the build's state")
    a.out.mkdir(parents=True, exist_ok=True)
    ref = _ref(a.db, a.last)
    ref = ref[(ref["issue_day"] >= a.first) & (ref["issue_day"] <= a.last)]
    if a.cmd == "run":
        from dipcast.model import forecast as fc
        model = fc._model()
        t0 = time.monotonic()
        for _, row in replay.issue_times(ref).iterrows():
            if time.monotonic() - t0 > a.budget:
                print("budget used; run again to continue")
                break
            info = replay.run_day(row, ref, a.out, model)
            if not info.get("skipped"):
                print(info["issue_day"], info["seconds"], info["ledger"]["requests"],
                      {r["name"]: r["state"] for r in info["times"] if r["kind"] == "arm"}, flush=True)
        return 0
    arms = replay.load_arms(a.out)
    st = Path(config.STATE)
    hist = pd.read_parquet(st / "live_history.parquet")
    cov = fl.load_coverage(st / "live_coverage.parquet")
    poll = fl.load_poll_log(st / "poll_log.parquet")
    ref_d = ref[ref["issue_day"].isin(set(arms["issue_day"]))] if len(arms) else ref.iloc[:0]
    fb = replay.fallback_table(arms, ref_d)
    fb.to_csv(a.out / "fallback.csv", index=False)
    it = replay.issue_table(a.out)
    it.to_csv(a.out / "issue_times.csv", index=False)
    scored, counts = replay.scored_frame(ref_d, hist, cov, poll)
    scored = scored.merge(arms, how="left", on=["site_id", "issue_day", "target_day", "lead"])
    scored.to_parquet(a.out / "scored.parquet", index=False)
    summary = {"inputs": {"db_sha256_12": _sha(a.db), **{f: _sha(st / f) for f in
                          ("live_history.parquet", "live_coverage.parquet", "poll_log.parquet")}},
               "issue_days": [str(min(ref_d["issue_day"])), str(max(ref_d["issue_day"]))] if len(ref_d) else None,
               "counts": counts, "compare": replay.compare(scored)}
    # The frozen candidate's plan (docs/ENGINE-WX-PROSPECTIVE-2026-12.md): every scored row, the candidate as it
    # would have been published (production's figure where it has none), overall and in storm periods, and any
    # change since the freeze.
    from dipcast.engine import freeze
    from dipcast.ingest.rainfall import cells_for_sites
    plan = freeze.load()
    summary["freeze"] = {"manifest": plan["id"], "deviations": freeze.check()}
    summary["published"] = replay.compare_published(scored)
    ov = replay.overflow_table(scored["site_id"].unique())
    cells = sorted({(float(x), float(y)) for x, y in cells_for_sites(ov["lat"], ov["lon"])})
    rain = replay.chain_daily_rain(sorted(set(scored["target_day"])), cells)
    sd = replay.storm_days(rain, plan["storm"]["threshold_mm"], plan["storm"]["min_run_days"])
    sd.to_csv(a.out / "storm_days.csv", index=False)
    periods = set(sd.loc[sd["storm_period"], "day"])
    summary["storm"] = {"days_without_chain_rain": int(rain.isna().sum()), "storm_days": int(sd["storm"].sum()),
                        "storm_period_days": len(periods),
                        "published": replay.compare_published(scored, mask=scored["target_day"].isin(periods))}
    (a.out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({k: v for k, v in summary.items() if k != "compare"}, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
