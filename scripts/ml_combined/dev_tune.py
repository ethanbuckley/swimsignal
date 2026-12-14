"""ML-COMBINED tuning on the bench's seen rows only (docs/ML-COMBINED-2026-12.md, "The model").

    python scripts/ml_combined/dev_tune.py docs/ml-combined/dev.json

Leave one season out over 2023-26, pooled Brier score for over 900. First the 16 settings with every group; the
lowest wins, with settings within TIE of it tied and the smallest chosen (depth, then trees, then the larger leaf).
Then the groups: with that setting, drop whichever of S, L and W lowers the dev Brier most when dropped, if any does,
and repeat. P always stays. Never opens the held-out file. Development evidence only: production was fitted on
these rows.
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))
CANDIDATE = REPO / "scripts" / "backtest_bench" / "candidates" / "ml_combined_v1.py"
TIE = 0.0001
GRID = [{"max_depth": d, "max_iter": n, "min_samples_leaf": leaf, "monotonic": mono}
        for d, n, leaf, mono in itertools.product((2, 3), (100, 250), (30, 80), (True, False))]


def load_candidate():
    spec = importlib.util.spec_from_file_location("ml_combined_v1", CANDIDATE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def loso(mod, seen: pd.DataFrame, config: dict, groups: tuple) -> dict:
    import bench
    p = np.full(len(seen), np.nan)
    for y in sorted(seen["season"].unique()):
        tr, te = seen["season"] != y, seen["season"] == y
        m = mod.fit(seen[tr].reset_index(drop=True), config=config, groups=groups)
        p[te.to_numpy()] = mod.predict(m, bench.blind(seen[te]).reset_index(drop=True))["p900"]
    return scores(seen, p)


def scores(seen: pd.DataFrame, p: np.ndarray) -> dict:
    y = (seen["ecoli"] > 900).to_numpy(dtype=float)
    out = {"brier900": round(float(np.mean((p - y) ** 2)), 6)}
    for k in ("lake", "river"):
        m = (seen["kind"] == k).to_numpy()
        out[f"brier900_{k}"] = round(float(np.mean((p[m] - y[m]) ** 2)), 6)
    out["by_season"] = {int(s): round(float(np.mean((p[m] - y[m]) ** 2)), 6)
                        for s, m in ((s, (seen["season"] == s).to_numpy()) for s in sorted(seen["season"].unique()))}
    return out


def references(seen: pd.DataFrame) -> dict:
    import bench
    out = {}
    for name, f in bench.REFERENCES.items():
        p = np.full(len(seen), np.nan)
        for y in sorted(seen["season"].unique()):
            tr, te = seen["season"] != y, seen["season"] == y
            p[te.to_numpy()] = f(seen[tr].reset_index(drop=True), seen[te].reset_index(drop=True))["p900"]
        out[name] = scores(seen, p)
    out["production_deployed"]["note"] = "in-sample: deployed production was fitted on these rows"
    return out


def size_key(c: dict) -> tuple:
    return (c["max_depth"], c["max_iter"], -c["min_samples_leaf"], not c["monotonic"])


def main() -> None:
    import bench
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "docs" / "ml-combined" / "dev.json"
    seen = bench.load("seen").reset_index(drop=True)
    mod = load_candidate()
    t0 = time.time()
    res: dict = {"rows": int(len(seen)), "over_900": int((seen["ecoli"] > 900).sum()),
                 "split": "leave one season out, seen rows 2023-26 only", "references": references(seen)}
    grid = []
    for c in GRID:
        grid.append({"config": c, **loso(mod, seen, c, ("P", "S", "L", "W"))})
    best = min(g["brier900"] for g in grid)
    tied = [g for g in grid if g["brier900"] <= best + TIE]
    chosen = min(tied, key=lambda g: size_key(g["config"]))["config"]
    res["grid"] = grid
    res["grid_best_brier900"] = best
    res["grid_tied"] = [g["config"] for g in tied]
    res["chosen_config"] = chosen
    groups = ["P", "S", "L", "W"]
    current = next(g for g in grid if g["config"] == chosen)["brier900"]
    steps = []
    while True:
        trials = {}
        for g in [g for g in groups if g != "P"]:
            trials[g] = loso(mod, seen, chosen, tuple(x for x in groups if x != g))
        steps.append({"groups": list(groups), "brier900": current,
                      "drop_one": {g: v["brier900"] for g, v in trials.items()}})
        if not trials:
            break
        g_best = min(trials, key=lambda g: trials[g]["brier900"])
        if trials[g_best]["brier900"] < current:
            groups.remove(g_best)
            current = trials[g_best]["brier900"]
        else:
            break
    res["group_steps"] = steps
    res["chosen_groups"] = groups
    res["chosen"] = loso(mod, seen, chosen, tuple(groups))
    # Reported, deciding nothing: each group alone added to P.
    res["each_group_with_P"] = {g: loso(mod, seen, chosen, ("P", g))["brier900"] for g in ("S", "L", "W")}
    res["P_only"] = loso(mod, seen, chosen, ("P",))["brier900"]
    res["seconds"] = round(time.time() - t0, 1)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("chosen_config", "chosen_groups", "chosen", "grid_best_brier900",
                                          "group_steps", "each_group_with_P", "P_only", "seconds")}, indent=1))
    print(json.dumps({k: v["brier900"] for k, v in res["references"].items()}))


if __name__ == "__main__":
    main()
