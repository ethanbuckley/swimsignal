"""ML-COMBINED read 2, after the read (exploratory, hindsight): is the river gain only the average level?

    python scripts/ml_combined/river_level_check.py docs/ml-combined/river_level_check.json

Each model's chances are moved by one constant on the logit scale until their mean equals the share of held-out
results over 900, using those results (hindsight, so no model could do this at issue time). What Brier difference is
left after that is the part that is not the average level: the sharpness and order of the chances. Refuses until
docs/ml-combined/reads.jsonl holds the river read.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import river_read as rr  # noqa: E402


def relevel(p: np.ndarray, target: float) -> np.ndarray:
    z = logit(np.clip(p, 1e-6, 1 - 1e-6))
    c = brentq(lambda c: expit(z + c).mean() - target, -20, 20)
    return expit(z + c)


def main() -> None:
    if not (REPO / "docs" / "ml-combined" / "reads.jsonl").exists():
        raise SystemExit("no river read logged yet")
    st = rr.store()
    seen = pd.read_parquet(st / "seen_river_rows_era5land.parquet")
    held = pd.read_parquet(st / "heldout_rows_era5land.parquet")
    d = rr.figures(seen, held)
    out = {"note": "exploratory, hindsight: each model's level matched to the held-out share using the outcomes"}
    for name, m in (("all", np.ones(len(d), bool)), *((f"band {b}", (d["band"] == b).to_numpy())
                                                       for b in sorted(d["band"].unique()))):
        g = d[m].copy()
        share = float(g["y"].mean())
        for c in ("candidate", "production_deployed", "rain_rule"):
            g[c + "_lev"] = relevel(g[c].to_numpy(), share)
        out[name] = {"rows": int(len(g)), "share_over": round(share, 4),
                     "brier_as_issued": {c: round(float(((g[c] - g["y"]) ** 2).mean()), 5)
                                         for c in ("candidate", "production_deployed", "rain_rule")},
                     "brier_level_matched": {c: round(float(((g[c + "_lev"] - g["y"]) ** 2).mean()), 5)
                                             for c in ("candidate", "production_deployed", "rain_rule")},
                     "difference_level_matched_vs_deployed": {
                         "mean": round(float(((g["candidate_lev"] - g["y"]) ** 2).mean()
                                             - ((g["production_deployed_lev"] - g["y"]) ** 2).mean()), 5),
                         "ci95": rr.block_draws(g, "candidate_lev", "production_deployed_lev")}}
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "docs" / "ml-combined" / "river_level_check.json"
    path.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
