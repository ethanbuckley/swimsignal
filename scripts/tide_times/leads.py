"""Tide times for five days, not two: does high and low water hold as well three, four and five days ahead?
(docs/TIDE-TIMES-2026-12.md, "Days 3 to 5, 11 December 2026"; DESIGN.md, "Tide times at the nearest gauge").

    python scripts/tide_times/leads.py fetch --out "$SCRATCH/tide-leads" --meta "$HOME/dipcast-scratch/tide-times/meta"
    python scripts/tide_times/leads.py score --gaps "$HOME/dipcast-scratch/tide-times/gauges-gaps" \
        --fresh "$SCRATCH/tide-leads" --meta "$HOME/dipcast-scratch/tide-times/meta"

The page's times are tide-v1's turning points at a gauge moved by that gauge's own offset (tide_gauge.times). Nothing in
that sum depends on the day it is worked out: a lead is only how far the shown day is from the build's day. So the
check scores the same gauges, matching and bars as tide-v2's read of the own offset (score.match and score.stats,
median absolute time error 15 minutes or less and 90th percentile 30 or less, at least 100 tides), split by lead:

- **The gap days** (tide-v2's unseen days, already read: 20th of a month to 4th of the next, December 2025 to
  November 2026). A build on each day of a gap shows that day and the four after it, inside the gap. Lead L holds
  every tide on a day at least L days into its gap. These are the days the shown gauges were chosen on, so they say
  whether the bar holds by lead, like for like with days 1 and 2. Not a new test of the choice.
- **Fresh days** never read by anything: 5 to 9 December 2026, after the last gap (4 December), from the EA archive
  and ERDDAP. One build on 5 December, leads 0 to 4. Too few tides for the per-gauge bar; pooled only.

Writes docs/tide-times/leads.json. The fetch writes only to --out, one request at a time, a second apart.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys

from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import carry  # noqa: E402
import fetch_gauges  # noqa: E402
import score  # noqa: E402

DOCS = REPO / "docs" / "tide-times"
GAUGES = REPO / "data" / "raw" / "tide_gauges.json"
LEADS = range(5)
FRESH = (date(2026, 12, 5), date(2026, 12, 9))   # after tide-v2's last gap day (4 Dec); 10 Dec not yet archived


def fresh_blocks() -> list[tuple[date, date]]:
    return [FRESH]


def do_fetch(a) -> int:
    fetch_gauges.blocks = fresh_blocks          # main() walks these days, one request at a time
    sys.argv = ["fetch_gauges.py", "--out", str(a.out), "--meta", str(a.meta)]
    return fetch_gauges.main()


def readings(folder: Path, gauges: dict, used: dict, best: dict) -> dict:
    rows = {r["station"]: r for r in csv.DictReader(open(DOCS / "gauges.csv"))}
    measure = {sid: rows[sid]["measure"] if used[sid] == sid else best[used[sid]] for sid in gauges if gauges[sid]["network"] != "ie"}
    ea = score.ea_readings(folder / "ea", set(measure.values())) if (folder / "ea").exists() else {}
    out = {}
    for sid, g in gauges.items():
        t, z = score.ie_readings(folder / "ie", sid) if g["network"] == "ie" else ea.get(measure[sid], score._arr({}))
        out[sid] = score.despike(t, z)[:2]
    return out


def matched(gauges: dict, series: dict, which) -> dict[str, list[dict]]:
    score.blocks = which
    out = {}
    for sid, g in gauges.items():
        t, z = series[sid]
        # A block with no readings at all gives rows with no predicted time: skipped, as score.stats skips them.
        rows = [r for r in score.match(np.array(g["coef"]), t, z, carry.shifted(g["offset"])) if "t_pred" in r]
        for r in rows:
            day = datetime.fromtimestamp(r["t_pred"], UTC).date()
            r["day"] = day
            r["into"] = next((day - b0).days for b0, b1 in which() if b0 <= day <= b1)
        out[sid] = rows
    return out


def pooled(rows: list[dict], kind: str) -> dict:
    xs = [r for r in rows if r["kind"] == kind and "err_min" in r]
    if not xs:
        return {"n": 0}
    a, h = np.abs([r["err_min"] for r in xs]), np.abs([r["err_h"] for r in xs])
    return {"n": len(xs), "median_abs_min": round(float(np.median(a)), 1), "p90_abs_min": round(float(np.percentile(a, 90)), 1),
            "median_signed_min": round(float(np.median([r["err_min"] for r in xs])), 1),
            "median_abs_height_m": round(float(np.median(h)), 3), "p90_abs_height_m": round(float(np.percentile(h, 90)), 3)}


def by_lead(gauges: dict, m: dict, per_gauge: bool, exact: bool = False) -> dict:
    out = {}
    for lead in LEADS:
        # Gap days: every tile a build inside the gap shows at this lead (a day at least `lead` into its gap). Fresh days:
        # the one build on 5 December, so the lead is the day itself.
        rows = {sid: [r for r in rs if (r["into"] == lead if exact else r["into"] >= lead)] for sid, rs in m.items()}
        every = [r for rs in rows.values() for r in rs]
        res = {"high": pooled(every, "high"), "low": pooled(every, "low")}
        if per_gauge:
            st = {sid: score.stats(rs, np.array([])) for sid, rs in rows.items()}
            lows = [sid for sid, g in gauges.items() if g["low"]["pass"]]
            res["gauges_pass_high"] = [sum(st[s]["high"]["pass"] for s in gauges), len(gauges)]
            # The drying flag needs the whole series; the shown gauges' low water was judged on it already, so here
            # low water is the time bars alone.
            res["gauges_pass_low"] = [sum(st[s]["low"]["n"] >= score.MIN_TIDES and st[s]["low"]["median_abs_min"] <= 15
                                          and st[s]["low"]["p90_abs_min"] <= 30 for s in lows), len(lows)]
            res["median_of_gauge_medians_high"] = round(float(np.median([st[s]["high"]["median_abs_min"] for s in gauges])), 1)
            res["median_of_gauge_p90s_high"] = round(float(np.median([st[s]["high"]["p90_abs_min"] for s in gauges])), 1)
            res["failing_high"] = sorted(gauges[s]["name"] for s in gauges if not st[s]["high"]["pass"])
        out[str(lead)] = res
    return out


def do_score(a) -> int:
    doc = json.loads(GAUGES.read_text())
    gauges = doc["gauges"]
    v2 = json.loads((DOCS / "read_v2.json").read_text())["sites"]
    used = {sid: v2[sid]["station_used"] for sid in gauges}
    best = fetch_gauges.best_measures(a.meta)
    gap = matched(gauges, readings(a.gaps, gauges, used, best), fetch_gauges.gap_blocks)
    fresh = matched(gauges, readings(a.fresh, gauges, used, best), fresh_blocks)
    res = {"made": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), "gauges": len(gauges),
           "bar": "median absolute time error <= 15 min and 90th percentile <= 30 min, at least 100 tides a gauge",
           "gap_days": by_lead(gauges, gap, True), "fresh_days": {"days": [str(FRESH[0]), str(FRESH[1])], **by_lead(gauges, fresh, False, exact=True)}}
    (DOCS / "leads.json").write_text(json.dumps(res, indent=1) + "\n")
    for name in ("gap_days", "fresh_days"):
        for lead in map(str, LEADS):
            r = res[name][lead]
            print(name, lead, "HW", r["high"], "LW", r["low"].get("median_abs_min"), r["low"].get("p90_abs_min"),
                  r.get("gauges_pass_high", ""), r.get("gauges_pass_low", ""), r.get("failing_high", ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--out", type=Path, required=True)
    f.add_argument("--meta", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--gaps", type=Path, required=True)
    s.add_argument("--fresh", type=Path, required=True)
    s.add_argument("--meta", type=Path, required=True)
    a = ap.parse_args()
    return do_fetch(a) if a.cmd == "fetch" else do_score(a)


if __name__ == "__main__":
    raise SystemExit(main())
