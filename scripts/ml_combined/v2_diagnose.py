"""ml-combined-v2, after the read (exploratory, on rows now seen): where the gain comes from.

    python scripts/ml_combined/v2_diagnose.py

- Per-point level match (hindsight): each model's chances at a point moved by one logit constant until their mean
  equals that point's share over 900 (half a sample in from 0 or 1 where a point's results were all over or all
  under). What Brier difference is left is information within a point's days. Points
  with fewer than 15 scored rows are matched to the share of all such points together.
- Between points: the correlation across points of each model's mean chance with the point's share over 900.
- Calibration of v2 by tenths of its chance, and the gain by how long the own record is.

Refuses until docs/ml-combined/reads.jsonl holds the v2 read. Writes docs/ml-combined/v2/diagnosis.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v2_read as R  # noqa: E402


def main() -> None:
    if not any(json.loads(x).get("read") == R.READ_NAME for x in R.READS.read_text().splitlines() if x):
        raise SystemExit("the v2 read is not logged yet")
    _, m2, m0 = R.frozen()
    seen, _, both = R.fit_rows()
    scored = pd.read_parquet(R.rr.store() / R.SCORED)
    history = pd.concat([both[["bw_id", "sample_time", "ecoli"]], R.utc(scored)[["bw_id", "sample_time", "ecoli"]]],
                        ignore_index=True)
    d = R.score_frame(seen, history, scored, m2, m0)
    target = R.utc(scored.reset_index(drop=True))
    own = R.v2.own_record(target, history, tuple(m2["pooled"]))
    d["own_n"] = np.expm1(own["own_n"].to_numpy()).round().astype(int)
    models = ["v2", "production_deployed", "v2_noown", "v1e"]
    n = d.groupby("bw_id")["y"].transform("size")
    d["unit"] = np.where(n >= 15, d["bw_id"], "small points")
    for c in models:
        d[c + "_pt"] = np.nan
        for _, idx in d.groupby("unit").groups.items():
            k = len(idx)   # a point with every result over 900, or none, is matched half a sample in from 0 or 1
            share = min(max(float(d.loc[idx, "y"].mean()), 0.5 / k), 1 - 0.5 / k)
            d.loc[idx, c + "_pt"] = R.relevel(d.loc[idx, c].to_numpy(), share)
    out = {"note": "exploratory, after the read: rows now seen; per-point matching uses the results (hindsight)"}
    out["per_point_level_matched"] = {
        "brier": {c: round(float(((d[c + "_pt"] - d["y"]) ** 2).mean()), 5) for c in models},
        "v2-production_deployed": {"mean": round(float(((d["v2_pt"] - d["y"]) ** 2).mean()
                                                       - ((d["production_deployed_pt"] - d["y"]) ** 2).mean()), 5),
                                   "ci95": R.rr.block_draws(d, "v2_pt", "production_deployed_pt")},
        "v2-v2_noown": {"ci95": R.rr.block_draws(d, "v2_pt", "v2_noown_pt")}}
    pts = d.groupby("bw_id").agg(share=("y", "mean"), rows=("y", "size"), **{c: (c, "mean") for c in models})
    pts = pts[pts["rows"] >= 15]
    out["between_points"] = {"points": int(len(pts)),
                             "spearman_mean_chance_vs_share": {c: round(float(pts[c].corr(pts["share"],
                                                                                          method="spearman")), 3)
                                                               for c in models},
                             "share_range": [round(float(pts["share"].min()), 3), round(float(pts["share"].max()), 3)]}
    d["tenth"] = pd.qcut(d["v2"], 10, labels=False, duplicates="drop")
    out["calibration_v2"] = [{"mean_chance": round(float(g["v2"].mean()), 3), "share_over": round(float(g["y"].mean()), 3),
                              "rows": int(len(g))} for _, g in d.groupby("tenth")]
    bands = pd.cut(d["own_n"], [-1, 0, 10, 30, 10_000], labels=["none", "1-10", "11-30", "over 30"])
    out["by_own_record_length"] = {str(k): {"rows": int(len(g)), "points": int(g["bw_id"].nunique()),
                                            "brier_v2": round(float(((g["v2"] - g["y"]) ** 2).mean()), 4),
                                            "brier_v2_noown": round(float(((g["v2_noown"] - g["y"]) ** 2).mean()), 4),
                                            "brier_production": round(float(((g["production_deployed"] - g["y"]) ** 2)
                                                                            .mean()), 4)}
                                   for k, g in d.groupby(bands, observed=True)}
    path = R.OUT / "diagnosis.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
