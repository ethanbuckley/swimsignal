"""SAT-SKY amendment A2 (docs/SAT-SKY-LAKE-TEMP-2026-12.md): the sky before the reading, split by day. Post-hoc and
exploratory; decides nothing.

    python scripts/sat_sky_lake/amend_a2.py features --out "$OUT"   # offline, from the saved blocks
    python scripts/sat_sky_lake/amend_a2.py score    --out "$OUT"   # offline
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sky  # noqa: E402

SEED = 20261223
WINDOWS = {"Q": [(1, 3), (1, 7), (1, 14)], "L": [(4, 6), (4, 10), (4, 17)]}   # (first lag, last lag) in days
NAMES = ["q3", "q7", "q14"]


def day_bits(v: np.ndarray) -> np.ndarray:
    """Clear_sky_days bytes -> per-day clear flags, last axis = day of the composite (bit i = day i, checked)."""
    return np.unpackbits(np.asarray(v, np.uint8)[..., None], axis=-1, bitorder="little").astype(float)


def holder(starts: list[date], day: date) -> date | None:
    for s in starts:
        a, b = sky.composite_days(s)
        if a <= day <= b:
            return s
    return None


def window_share(starts: list[date], d: date, lags: tuple[int, int], day_value) -> float:
    """Mean clear share over days d-lags[1] .. d-lags[0]; NaN if any day's composite or value is missing.
    day_value(start, i) -> box mean of bit i of that composite, or None."""
    vals = []
    for k in range(lags[0], lags[1] + 1):
        day = d - timedelta(days=k)
        s = holder(starts, day)
        if s is None:
            return float("nan")
        v = day_value(s, (day - s).days)
        if v is None:
            return float("nan")
        vals.append(v)
    return float(np.mean(vals))


class DaySky(sky.Sky):
    def day_value(self, cells, start: date, i: int):
        k = (tuple(cells), start)
        if k not in self.memo:
            vecs = []
            for t, r, c in cells:
                f = self.dir / f"{t}_{start.isoformat()}.npz"
                if not f.exists():
                    self.memo[k] = None
                    break
                b = self.raw(t, start)
                a = b.get(f"{r // sky.BLOCK}_{c // sky.BLOCK}")
                if a is None:
                    self.memo[k] = None
                    break
                vecs.append(day_bits(a[r % sky.BLOCK, c % sky.BLOCK]))
            else:
                self.memo[k] = np.mean(vecs, axis=0) if vecs else None
        m = self.memo[k]
        return None if m is None else float(m[i])

    def raw(self, tile: str, start: date):
        k = ("raw", tile, start)
        if k not in self.cache:
            self.cache[k] = dict(np.load(self.dir / f"{tile}_{start.isoformat()}.npz").items())
        return self.cache[k]


def cmd_features(out: Path) -> None:
    d = sky.load_rows()
    d = d[d.year.isin(list(sky.TRAIN_YEARS) + list(sky.TEST_YEARS))]
    ds = DaySky(out)
    recs = []
    for r in d[["lat", "lon", "day"]].itertuples(index=False):
        cells = [sky.tile_of(gr, gc) for gr, gc in sky.box_cells(*sky.global_cell(r.lat, r.lon))]
        starts = sorted(ds.starts.get(cells[len(cells) // 2][0], []))
        rec = {}
        for arm, day in (("Q", r.day), ("L", r.day), ("PQ", r.day.replace(year=sky.placebo_year(r.day.year)))):
            for name, lags in zip(NAMES, WINDOWS["L" if arm == "L" else "Q"]):
                rec[f"{name}_{arm}"] = window_share(starts, day, lags, lambda s, i: ds.day_value(cells, s, i))
        recs.append(rec)
    f = pd.DataFrame(recs, index=d.index)
    f.to_parquet(out / "a2_features.parquet")
    print(json.dumps({c: int(f[c].notna().sum()) for c in f.columns}))


def cmd_score(out: Path) -> None:
    d = sky.load_rows()
    d = d[d.year.isin(list(sky.TRAIN_YEARS) + list(sky.TEST_YEARS))]
    f = pd.read_parquet(out / "a2_features.parquet").loc[d.index]
    arms = ["B", "Q", "L", "PQ"]
    preds = {a: pd.Series(np.nan, index=d.index) for a in arms}

    def frame(x, a):
        x = x.copy()
        for n in NAMES:
            x[n] = f.loc[x.index, f"{n}_{a}"] if a != "B" else np.nan
        return x

    for k in sorted(d.fold.unique()):
        tr = d[(d.fold != k) & d.year.isin(sky.TRAIN_YEARS)]
        te = d[(d.fold == k) & d.year.isin(sky.TEST_YEARS)]
        for a in arms:
            m = sky.fit_arm(frame(tr, a), [] if a == "B" else NAMES)
            preds[a].loc[te.index] = sky.predict_arm(m, frame(te, a))
    test = d[d.year.isin(sky.TEST_YEARS)]
    e = {a: (preds[a].loc[test.index] - test["temp"]).to_numpy(float) for a in arms}
    g = test.group.to_numpy()
    res = {"label": "amendment A2: post-hoc and exploratory, decides nothing", "seed": SEED,
           "test": {"rows": int(len(test)), "waters": int(test.group.nunique())},
           "rmse": {a: sky.rmse(e[a]) for a in arms},
           "q_minus_b": sky.boot_diff(e["Q"], e["B"], g, seed=SEED),
           "l_minus_b": sky.boot_diff(e["L"], e["B"], g, seed=SEED),
           "q_minus_pq": sky.boot_diff(e["Q"], e["PQ"], g, seed=SEED),
           "coverage_test": {c: int(f.loc[test.index, c].notna().sum()) for c in f.columns}}
    p = sky.REPO / "data" / "research" / "sat_sky_lake.v1.json"
    doc = json.loads(p.read_text())
    doc["amendment_a2_exploratory"] = res
    p.write_text(json.dumps(doc, indent=1, default=float) + "\n")
    print(json.dumps(res))


def main(argv: list[str]) -> None:
    a = argparse.ArgumentParser()
    a.add_argument("stage", choices=["features", "score"])
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args(argv)
    {"features": cmd_features, "score": cmd_score}[ns.stage](ns.out)


if __name__ == "__main__":
    main(sys.argv[1:])
