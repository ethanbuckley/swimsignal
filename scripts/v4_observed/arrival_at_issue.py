"""v4-observed-spills: can a discharge-arrival day be told at issue time? (docs/V4-OBSERVED-SPILLS-2026-12.md,
"Discharge arrival at issue time"). Reads no outcome.

    (the environment of features.py)
    python scripts/v4_observed/arrival_at_issue.py <features.parquet> [ea|extension]

A row is a *discharge-arrival day* when discharge from any upstream overflow arrives at the place in the 48 hours
before the sample time t (`obs_nsrc48 > 0`, on the arrival clock: start/stop shifted by the travel time). This asks
how well that flag is known from records visible at an issue time T = t - lead, for leads of 1, 6, 24 and 48 hours:

- `known`: only discharge that had started by T, each cut at T (a spill still running at T is taken to stop then);
- `persist`: as `known`, but a spill still running at T is taken to run on until t (what a live status says).

Water that reaches the place by t left the overflow travel_h earlier, so wherever travel_h >= lead the discharge has
already started by T. The flag can only be missed for discharge that starts after T and arrives by t.
Writes docs/v4-observed/arrival_at_issue.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import features as fx  # noqa: E402

LEADS_H = (1, 6, 24, 48)
H = 3600e9


def flags(g: pd.DataFrame, up: pd.DataFrame, ev_by_site: dict, lead_h: float) -> dict[str, np.ndarray]:
    t = fx.ns(g["sample_time"])
    T = t - int(lead_h * H)
    out = {"truth": np.zeros(len(g), bool), "known": np.zeros(len(g), bool), "persist": np.zeros(len(g), bool)}
    for _, o in up.iterrows():
        st, en = ev_by_site.get(o["site_id"], (np.empty(0, np.int64), np.empty(0, np.int64)))
        if not len(st):
            continue
        lag = int(float(o["travel_h"]) * H)
        a1 = t - lag                       # source-clock window whose water arrives in (t - 48 h, t]
        a0 = a1 - int(48 * H)
        seen = st[None, :] <= T[:, None]   # started by the issue time
        overlap = (st[None, :] < a1[:, None]) & (en[None, :] > a0[:, None])
        out["truth"] |= overlap.any(axis=1)
        en_known = np.minimum(en[None, :], T[:, None])
        out["known"] |= (seen & (st[None, :] < a1[:, None]) & (en_known > a0[:, None])
                         & (en_known > st[None, :])).any(axis=1)
        running = seen & (en[None, :] > T[:, None])
        en_persist = np.where(running, np.iinfo(np.int64).max, en_known)
        out["persist"] |= (seen & (st[None, :] < a1[:, None]) & (en_persist > a0[:, None])).any(axis=1)
    return out


def scores(truth: np.ndarray, guess: np.ndarray) -> dict:
    tp, fp, fn = int((truth & guess).sum()), int((~truth & guess).sum()), int((truth & ~guess).sum())
    return {"found": tp, "false": fp, "missed": fn,
            "sensitivity": round(tp / (tp + fn), 4) if tp + fn else None,
            "precision": round(tp / (tp + fp), 4) if tp + fp else None}


def main(argv: list[str]) -> None:
    which = argv[1] if len(argv) > 1 else "ea"
    d = pd.read_parquet(argv[0])
    d = d[d["obs_cover"] >= 0.95].sort_values(["bw_id", "sample_time"]).copy()
    d["sample_time"] = pd.to_datetime(d["sample_time"], utc=True)
    ups = fx.upstream_of(d)
    ev = fx.events(which)
    want = set().union(*[set(u["site_id"]) for u in ups.values()])
    ev = ev[ev["site_id"].isin(want)].sort_values(["site_id", "event_start"])
    ev_by_site = {k: (fx.ns(g["event_start"]), fx.ns(g["event_end"])) for k, g in ev.groupby("site_id")}
    min_travel = d["bw_id"].map({k: float(u["travel_h"].min()) if len(u) else np.nan for k, u in ups.items()})
    res = {"which": which, "rows": int(len(d)), "places": int(d["bw_id"].nunique()),
           "arrival_rows": int((d["obs_nsrc48"] > 0).sum()),
           "nearest_overflow_travel_h": {q: round(float(np.nanpercentile(min_travel, p)), 1)
                                         for q, p in (("p10", 10), ("median", 50), ("p90", 90))},
           "by_lead": {}}
    for lead in LEADS_H:
        f = {"truth": [], "known": [], "persist": []}
        for bw_id, g in d.groupby("bw_id"):
            r = flags(g, ups[bw_id], ev_by_site, lead)
            for k in f:
                f[k].append(r[k])
        tr = np.concatenate(f["truth"])
        assert int(tr.sum()) == res["arrival_rows"], "the flag here must equal features.py's obs_nsrc48 > 0"
        res["by_lead"][f"{lead} h"] = {"known": scores(tr, np.concatenate(f["known"])),
                                       "persist": scores(tr, np.concatenate(f["persist"]))}
    out = REPO / "docs" / "v4-observed" / f"arrival_at_issue{'' if which == 'ea' else '_' + which}.json"
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
