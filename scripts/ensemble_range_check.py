"""The ensemble range check in docs/RAIN-NORM-CHECK-2026-12.md ("The ensemble range check, stated before reading"):
does the three members' lowest-to-highest rain for a day hold the rain an EA gauge measured, about half the time as
a 3-member ensemble should?

Inputs, prepared off CI into a scratch folder:
  --members  parquet: cell_lat, cell_lon, issue_day, target_day, lead, r0, r1, r2, one row per square, issue day
             and lead (the first build of the issue day with members), from the state release's forecast_overflows
             and overflows.parquet's positions.
  --gauges   CSV: ref, name, lat, lon, cell_lat, cell_lon (the places' gauges inside a member square).
  --readings folder of <ref>.json, the EA Hydrology API's 15-minute readings (rainfall-t-900-mm-qualified).

A reading's dateTime is taken as the start of its 15 minutes, in UTC: each date's readings run 00:00 to 23:45 (read
in the files). The members' day is the model day, the hours stamped 00:00 to 23:00 UTC (features.daily_rain_features),
so the 24 hours from 23:00 UTC the day before: the gauge day is the readings starting from 23:00 the day before to
22:45. UK days are reported beside it. A day needs COVER of its 96 readings.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

COVER = 0.9
TIP = 0.2
LEADS = (1, 2, 3, 4)
WET_MM = 1.0
N_BOOT = 2000
SEED = 20261219
FIRST, LAST = "2026-10-19", "2026-12-15"
BARS = {"inside_low": 0.40, "inside_high": 0.60, "ci_low": 0.30, "ci_high": 0.70, "wet_inside": 0.35, "rho": 0.20}


def gauge_days(path: Path) -> dict[str, pd.Series]:
    items = json.loads(path.read_text()).get("items") or []
    rows = [(x["dateTime"], float(x["value"])) for x in items if x.get("value") is not None
            and str(x.get("quality", "")).lower() not in ("missing", "rejected")]
    if not rows:
        return {"model": pd.Series(dtype=float), "uk": pd.Series(dtype=float)}
    s = pd.Series([v for _, v in rows], index=pd.to_datetime([t for t, _ in rows]).tz_localize("UTC"))
    s = s[~s.index.duplicated()].sort_index()
    out = {}
    # model day: readings starting 23:00 UTC the day before to 22:45 → shift by +1 h and take the UTC date
    for name, key in (("model", (s.index + pd.Timedelta(hours=1)).normalize().tz_localize(None)),
                      ("uk", s.index.tz_convert("Europe/London").normalize().tz_localize(None))):
        g = s.groupby(key)
        n = g.size()
        slots = pd.Series([int(round((pd.Timestamp(d, tz="Europe/London") + pd.Timedelta(days=1)
                                      - pd.Timestamp(d, tz="Europe/London")).total_seconds() / 900))
                           if name == "uk" else 96 for d in n.index], index=n.index)
        tot = g.sum()
        out[name] = tot[n >= COVER * slots]
    return out


def score(x: pd.DataFrame) -> dict:
    lo = x[["r0", "r1", "r2"]].min(axis=1) - TIP
    hi = x[["r0", "r1", "r2"]].max(axis=1) + TIP
    x = x.assign(inside=((x.obs >= lo) & (x.obs <= hi)).astype(float), width=hi - lo,
                 err=(x[["r0", "r1", "r2"]].mean(axis=1) - x.obs).abs(),
                 below=(x.obs < lo).astype(float), above=(x.obs > hi).astype(float))
    rng = np.random.default_rng(SEED)
    out = {}
    for lead in LEADS:
        d = x[x["lead"] == lead]
        if d.empty:
            continue
        by = {r: g for r, g in d.groupby("ref")}
        refs = list(by)
        boot = []
        for _ in range(N_BOOT):
            pick = rng.choice(len(refs), len(refs))
            b = pd.concat([by[refs[i]] for i in pick])
            boot.append(b.inside.mean())
        wet = d[d.obs >= WET_MM]
        rho = spearmanr(d.width, d.err).statistic if d.width.nunique() > 1 else float("nan")
        out[lead] = {"gauge_days": len(d), "gauges": len(refs), "inside": round(d.inside.mean(), 3),
                     "ci95": [round(float(np.percentile(boot, 2.5)), 3), round(float(np.percentile(boot, 97.5)), 3)],
                     "gauge_below_range": round(d.below.mean(), 3), "gauge_above_range": round(d.above.mean(), 3),
                     "wet_days": len(wet), "wet_inside": round(wet.inside.mean(), 3) if len(wet) else None,
                     "rho_width_error": round(float(rho), 3),
                     "median_width_mm": round(float(d.width.median()), 1),
                     "mean_members_mm": round(float(d[["r0", "r1", "r2"]].mean(axis=1).mean()), 2),
                     "mean_gauge_mm": round(float(d.obs.mean()), 2)}
    return out


def verdict(res: dict) -> dict:
    fails = []
    for lead in LEADS:
        r = res.get(lead)
        if r is None:
            fails.append(f"lead {lead}: no rows")
            continue
        if not BARS["inside_low"] <= r["inside"] <= BARS["inside_high"]:
            fails.append(f"lead {lead}: inside {r['inside']}")
        if r["ci95"][0] < BARS["ci_low"] or r["ci95"][1] > BARS["ci_high"]:
            fails.append(f"lead {lead}: interval {r['ci95']}")
        if r["wet_inside"] is None or r["wet_inside"] < BARS["wet_inside"]:
            fails.append(f"lead {lead}: wet days inside {r['wet_inside']}")
        if not r["rho_width_error"] >= BARS["rho"]:
            fails.append(f"lead {lead}: rho {r['rho_width_error']}")
    return {"pass": not fails, "failed": fails}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--members", type=Path, required=True)
    ap.add_argument("--gauges", type=Path, required=True)
    ap.add_argument("--readings", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    m = pd.read_parquet(a.members)
    m["target_day"] = pd.to_datetime(m["target_day"])
    m = m[(m.target_day >= FIRST) & (m.target_day <= LAST) & m["lead"].isin(LEADS)]
    g = pd.read_csv(a.gauges, dtype={"ref": str})
    res, used = {}, {}
    for day_kind in ("model", "uk"):
        rows = []
        for r in g.itertuples():
            f = a.readings / f"{r.ref}.json"
            if not f.exists():
                continue
            obs = gauge_days(f)[day_kind].rename("obs").rename_axis("target_day").reset_index()
            mm = m[(m.cell_lat == r.cell_lat) & (m.cell_lon == r.cell_lon)]
            rows.append(mm.merge(obs, on="target_day").assign(ref=r.ref))
            used[r.ref] = r.name
        x = pd.concat(rows, ignore_index=True)
        res[day_kind] = {"by_lead": score(x), "rows": len(x)}
        res[day_kind]["verdict"] = verdict(res[day_kind]["by_lead"])
    out = {"check": "ensemble range, docs/RAIN-NORM-CHECK-2026-12.md", "days": [FIRST, LAST], "tip_mm": TIP,
           "cover": COVER, "bars": BARS, "deciding": "model", "gauges_used": len(used), "results": res}
    a.out.write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: v["verdict"] for k, v in res.items()}, indent=1))
    for k, v in res["model"]["by_lead"].items():
        print(k, v)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
