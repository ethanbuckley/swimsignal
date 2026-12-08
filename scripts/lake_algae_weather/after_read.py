"""Exploratory checks run AFTER the one read (docs/LAKE-ALGAE-WEATHER-2026-12.md, "After the read").

Uses the frozen coefficients only; refits nothing; changes no verdict. Writes docs/lake-algae-weather/after_read.json.

    after_read.py --out OUT --checks F
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model as m  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--checks", type=Path, required=True)
    a = ap.parse_args()
    spec = json.loads(m.FROZEN.read_text())
    if spec["weather_sha256"] != m.sha(a.out / "weather.parquet"):
        raise SystemExit("weather.parquet differs from the frozen hash")
    te = m.usable(m.rows(a.checks, a.out).query("season in @m.READ_SEASONS"))
    y = te["y"].to_numpy()
    rates, pooled = spec["own_rates"], spec["pooled_rate"]
    p = {k: m.predict(v, te, rates, pooled) for k, v in spec["models"].items()}
    cells = pd.read_csv(a.out / "cells.csv")[["wqa_point", "i", "j"]]
    te = te.merge(cells, on="wqa_point", how="left")
    te["cell"] = te["i"].astype(str) + "," + te["j"].astype(str)

    # 1. interval resampling whole ERA5-Land cells, not water bodies
    rng = np.random.default_rng(m.SEED)
    ids = sorted(te["cell"].unique())
    idx = {c: np.flatnonzero(te["cell"].to_numpy() == c) for c in ids}
    draws = np.empty(m.DRAWS)
    for d in range(m.DRAWS):
        pick = np.concatenate([idx[c] for c in rng.choice(ids, size=len(ids), replace=True)])
        draws[d] = (np.mean((p["R2"][pick] - y[pick]) ** 2) - np.mean((p["W"][pick] - y[pick]) ** 2))
    # 2. gain with each water body left out
    drop = {}
    for w in sorted(te["water_body"].unique()):
        k = (te["water_body"] != w).to_numpy()
        drop[w] = m.brier(p["R2"][k], y[k]) - m.brier(p["W"][k], y[k])
    # 3. gain with each weather input set to its fit mean (frozen coefficients, one input silenced)
    names = spec["models"]["W"]["names"]
    silenced = {}
    for v in m.WEATHER:
        t = te.copy()
        t[v] = spec["models"]["W"]["mean"][names.index(v)]
        silenced[v] = m.brier(p["R2"], y) - m.brier(m.predict(spec["models"]["W"], t, rates, pooled), y)
    # 4. objectionable (level 3) as description: how the algae-seen chances order and score those rows
    obj = (te["level"] == 3).to_numpy().astype(int)
    objectionable = {"rows": int(obj.sum()),
                     "auc": {k: m.auc(p[k], obj) for k in ("R2", "W")},
                     "brier_of_seen_chance": {k: m.brier(p[k], obj) for k in ("R2", "W")}}
    res = {"label": "exploratory, after the read; changes no verdict",
           "cells": len(ids), "ci95_by_cell": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
           "gain_without_water_body": drop, "gain_with_input_at_fit_mean": silenced,
           "objectionable_description": objectionable,
           "read_rows": len(te)}
    (m.DOCS / "after_read.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
