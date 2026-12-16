"""A synthetic day of the forecast engine at 15-minute steps (docs/FORECAST-ENGINE-2026-12.md, "Synthetic day").

Synthetic places and inputs only: no request, no real outcome, no state file. Writes to a scratch database given on
the command line and a JSON summary. What it measures: how many rows each cadence adds, how often unchanged inputs
skip an issue, how the injected failures show up as fallbacks, how long an issue takes, how much the log grows, and
that every logged row replays to the same figure.

Injected failures (UTC):
  10:00-13:00  the observed-rain feed stops: rain_obs_24h goes stale, then missing
  all day      one place's rain gauge reports readings stamped 20 minutes after it was fetched (inconsistent)
  12:00 run    the 12z weather run arrives 4 hours late, so rain_fcst_day goes stale for its slot
  14:00-15:00  production's forecast is missing at every place (a failed build): every model has no fallback

Usage: python scripts/engine/synthetic_day.py OUT_DIR [--places 120]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from dipcast.engine import engine, models, replay  # noqa: E402
from dipcast.engine.inputs import Snapshot, Value  # noqa: E402

DAY = pd.Timestamp("2026-12-16T00:00:00Z")
LEADS = (0, 1, 2, 3, 4)


def inputs_at(t: pd.Timestamp, i: int, rng: np.random.Generator) -> dict[str, Value]:
    h = (t - DAY).total_seconds() / 3600
    vals = {}
    # production: the site build, every 30 minutes, holding its own figure
    if not 14 <= h < 15:
        b = t.floor("30min")
        vals["production_p"] = Value("production_p", float(np.clip(0.08 + 0.002 * i + 0.05 * np.sin(h / 4), 0, 1)), b, b)
    # observed rain: a 15-minute feed, 30 minutes behind; stops 10:00-13:00
    if not 10 <= h < 13:
        obs = (t - pd.Timedelta(minutes=30)).floor("15min")
        late = pd.Timedelta(minutes=20) if i == 7 else pd.Timedelta(0)   # place 7's gauge clock runs ahead
        vals["rain_obs_24h"] = Value("rain_obs_24h", float(2 + (i % 5) + 0.1 * (obs - DAY).total_seconds() / 3600),
                                     obs + late, obs + pd.Timedelta(minutes=10))
    # weather model: 6-hourly runs, available 4 h after the run time; the 12z run is 4 h later still
    runs = [DAY + pd.Timedelta(hours=k) for k in (-6, 0, 6, 12, 18)]
    avail = {r: r + pd.Timedelta(hours=4 + (4 if r.hour == 12 else 0)) for r in runs}
    held = [r for r in runs if avail[r] <= t]
    run = max(held)
    vals["rain_fcst_day"] = Value("rain_fcst_day", float(3 + (i % 3) + run.hour / 6), run, avail[run])
    # the build's 48-hour rain, as production used it
    b = t.floor("30min")
    vals["rain_48h"] = Value("rain_48h", float(6 + (i % 7)), b - pd.Timedelta(minutes=40), b)
    # flow: hourly gauge, an hour behind
    f = (t - pd.Timedelta(hours=1)).floor("1h")
    vals["flow_ratio"] = Value("flow_ratio", float(1 + 0.05 * i), f, f + pd.Timedelta(minutes=50))
    vals["base_rate"] = Value("base_rate", 0.15, DAY - pd.Timedelta(days=30), DAY - pd.Timedelta(days=30))
    return vals


def parquet_bytes(db: Path, out: Path) -> dict:
    """The day's two tables as zstd Parquet, the form a monthly state file would take."""
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    try:
        sizes = {}
        for t in (engine.TABLE, engine.INPUTS_TABLE):
            p = out / f"{t}.parquet"
            con.execute(f"COPY {t} TO '{p}' (FORMAT parquet, COMPRESSION zstd)")
            sizes[t] = p.stat().st_size
    finally:
        con.close()
    return sizes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--places", type=int, default=120)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    db = a.out / "engine_synthetic.duckdb"
    if db.exists():
        db.unlink()
    rng = np.random.default_rng(20261216)
    reg = models.load()
    times = pd.date_range(DAY, DAY + pd.Timedelta(hours=24), freq="15min", inclusive="left")
    per_issue, sizes = [], []
    totals = {"rows": 0, "not_due": {}, "fallback": {}}
    for t in times:
        snaps = []
        for i in range(a.places):
            for lead in LEADS:
                day = (t.tz_convert("Europe/London").normalize() + pd.Timedelta(days=lead)).date().isoformat()
                snaps.append(Snapshot(t, f"syn-{i:03d}", 54.0 + i * 0.01, -2.0, "river", day, lead,
                                      inputs_at(t, i, rng)))
        t0 = time.perf_counter()
        last = engine.last_issues(db, now=t)
        rows, sn, s = engine.issue(snaps, reg, last)
        engine.write(rows, sn, db)
        per_issue.append({"t": t.isoformat(), "seconds": round(time.perf_counter() - t0, 3), "rows": len(rows),
                          "by_model": rows["model"].value_counts().to_dict() if len(rows) else {}})
        totals["rows"] += len(rows)
        for k in ("not_due", "fallback"):
            for kk, v in s[k].items():
                totals[k][kk] = totals[k].get(kk, 0) + v
        sizes.append(db.stat().st_size)
    logged, stored = replay.read_log(db)
    check = replay.verify(logged.sample(min(len(logged), 2000), random_state=1), stored, reg)
    reasons = (logged.loc[logged["fallback_reason"].notna(), "fallback_reason"]
               .map(lambda r: "; ".join(x.split(" (")[0] for x in r.split("; ")))
               .value_counts().head(12).to_dict())
    secs = [p["seconds"] for p in per_issue]
    out = {"places": a.places, "leads": len(LEADS), "issue_times": len(times), "rows": int(len(logged)),
           "rows_by_model": logged["model"].value_counts().to_dict(),
           "used_by_model": {m: g["used"].value_counts().to_dict() for m, g in logged.groupby("model")},
           "not_due": totals["not_due"], "fallback_reasons_top": reasons,
           "issue_seconds": {"median": float(np.median(secs)), "max": float(np.max(secs)), "sum": float(np.sum(secs))},
           "db_bytes_end_of_day": sizes[-1], "parquet_zstd_bytes": parquet_bytes(db, a.out),
           "replay_check_on_sample": check}
    (a.out / "synthetic_day_summary.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
