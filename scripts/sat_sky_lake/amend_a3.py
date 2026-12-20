"""SAT-SKY amendment A3 (docs/SAT-SKY-LAKE-TEMP-2026-12.md): A2's windows ending 2 and 3 days before the reading.
Post-hoc and exploratory; decides nothing. Offline, from the saved blocks.

    python scripts/sat_sky_lake/amend_a3.py --out "$OUT"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import amend_a2  # noqa: E402
import sky  # noqa: E402

SEED = 20261224
WINDOWS = {"D2": [(2, 4), (2, 8), (2, 15)], "D3": [(3, 5), (3, 9), (3, 16)]}


def run(out: Path) -> dict:
    d = sky.load_rows()
    d = d[d.year.isin(list(sky.TRAIN_YEARS) + list(sky.TEST_YEARS))]
    ds = amend_a2.DaySky(out)
    recs = []
    for r in d[["lat", "lon", "day"]].itertuples(index=False):
        cells = [sky.tile_of(gr, gc) for gr, gc in sky.box_cells(*sky.global_cell(r.lat, r.lon))]
        starts = sorted(ds.starts.get(cells[len(cells) // 2][0], []))
        rec = {}
        for arm, wins in WINDOWS.items():
            for name, lags in zip(amend_a2.NAMES, wins):
                rec[f"{name}_{arm}"] = amend_a2.window_share(starts, r.day, lags, lambda s, i: ds.day_value(cells, s, i))
        recs.append(rec)
    f = pd.DataFrame(recs, index=d.index)
    arms = ["B", *WINDOWS]
    preds = {a: pd.Series(np.nan, index=d.index) for a in arms}

    def frame(x, a):
        x = x.copy()
        for n in amend_a2.NAMES:
            x[n] = f.loc[x.index, f"{n}_{a}"] if a != "B" else np.nan
        return x

    for k in sorted(d.fold.unique()):
        tr = d[(d.fold != k) & d.year.isin(sky.TRAIN_YEARS)]
        te = d[(d.fold == k) & d.year.isin(sky.TEST_YEARS)]
        for a in arms:
            m = sky.fit_arm(frame(tr, a), [] if a == "B" else amend_a2.NAMES)
            preds[a].loc[te.index] = sky.predict_arm(m, frame(te, a))
    test = d[d.year.isin(sky.TEST_YEARS)]
    e = {a: (preds[a].loc[test.index] - test["temp"]).to_numpy(float) for a in arms}
    g = test.group.to_numpy()
    res = {"label": "amendment A3: post-hoc and exploratory, decides nothing", "seed": SEED,
           "test": {"rows": int(len(test)), "waters": int(test.group.nunique())},
           "rmse": {a: sky.rmse(e[a]) for a in arms},
           **{f"{a.lower()}_minus_b": sky.boot_diff(e[a], e["B"], g, seed=SEED) for a in WINDOWS},
           "coverage_test": {a: int(f.loc[test.index, [f"{n}_{a}" for n in amend_a2.NAMES]].notna().all(axis=1).sum())
                             for a in WINDOWS}}
    p = sky.REPO / "data" / "research" / "sat_sky_lake.v1.json"
    doc = json.loads(p.read_text())
    doc["amendment_a3_exploratory"] = res
    p.write_text(json.dumps(doc, indent=1, default=float) + "\n")
    return res


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    print(json.dumps(run(a.parse_args().out)))
