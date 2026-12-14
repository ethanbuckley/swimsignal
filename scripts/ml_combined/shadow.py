"""ml-combined-v1 shadow logger, built and tested, not wired into any build (docs/ML-COMBINED-2026-12.md, "Shadow").

    python scripts/ml_combined/shadow.py export docs/ml-combined/ml_combined_v1.model.json   # once, from the bench

`export` fits the frozen candidate on the bench's seen rows exactly as `bench.py final` did and writes its trees, site
figures and settings to JSON, so a build can compute the chance without scikit-learn's pickle or the private rows.
`chance` evaluates that JSON with numpy and reproduces scikit-learn's figure (checked by tests/test_ml_combined.py).
`records` makes one log line a spot and issue: the model's chance, production's chance on the same issue, which one
a fallback would use, and every input with its time. Nothing here writes a file a swimmer sees; the log belongs in
DIPCAST_STATE, apart from the issued forecast.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CANDIDATE = REPO / "scripts" / "backtest_bench" / "candidates" / "ml_combined_v1.py"
VERSION = "ml-combined-v1"
LOG_NAME = "shadow_ml_combined_v1.jsonl"


def candidate():
    spec = importlib.util.spec_from_file_location("ml_combined_v1", CANDIDATE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def export_model(model: dict) -> dict:
    """The fitted candidate as plain JSON: every tree's nodes, the baseline, the site figures and the settings."""
    import sklearn
    clf = model["clf"]
    trees = []
    for (t,) in clf._predictors:
        n = t.nodes
        if n["is_categorical"].any():
            raise ValueError("categorical splits are not exported")
        trees.append({k: n[f].tolist() for k, f in (("feature", "feature_idx"), ("threshold", "num_threshold"),
                                                     ("missing_left", "missing_go_to_left"), ("left", "left"),
                                                     ("right", "right"), ("leaf", "is_leaf"), ("value", "value"))})
    mod = candidate()
    return {"version": VERSION, "candidate_sha256": hashlib.sha256(CANDIDATE.read_bytes()).hexdigest(),
            "sklearn": sklearn.__version__, "columns": model["columns"], "groups": list(model["groups"]),
            "config": model["config"], "baseline": float(np.ravel(clf._baseline_prediction)[0]), "trees": trees,
            "site": {k: [float(r["site_rate900"]), float(r["site_meanlog"])] for k, r in model["site"].iterrows()},
            "pooled": [float(x) for x in model["pooled"]],
            "wet": {"lag_days": mod.WET_LAG_DAYS, "days": list(mod.WET_DAYS), "min_cover": mod.MIN_COVER,
                    "source": "ERA5-Land hourly precipitation, hour-ending labels"}}


def raw(model: dict, X: np.ndarray) -> np.ndarray:
    """Sum of leaf values plus the baseline, walking each tree as scikit-learn does: left when x <= threshold, and a
    missing value goes the way the tree learned."""
    out = np.full(len(X), model["baseline"], dtype=float)
    for t in model["trees"]:
        node = np.zeros(len(X), dtype=int)
        feat, thr = np.asarray(t["feature"]), np.asarray(t["threshold"], dtype=float)
        miss, left, right = np.asarray(t["missing_left"], bool), np.asarray(t["left"]), np.asarray(t["right"])
        leaf, value = np.asarray(t["leaf"], bool), np.asarray(t["value"], dtype=float)
        for _ in range(64):
            live = ~leaf[node]
            if not live.any():
                break
            i = np.flatnonzero(live)
            x = X[i, feat[node[i]]]
            go_left = np.where(np.isnan(x), miss[node[i]], x <= thr[node[i]])
            node[i] = np.where(go_left, left[node[i]], right[node[i]])
        out += value[node]
    return out


def design(model: dict, rows: pd.DataFrame, wet: pd.DataFrame) -> np.ndarray:
    """The feature matrix in the model's column order, from issue-time rows (production's inputs, `bw_id`,
    `upstream`) and the wet-week sums (log1p mm, missing when under-covered)."""
    pooled = model["pooled"]
    site = {"site_rate900": rows["bw_id"].map(lambda b: model["site"].get(b, pooled)[0]),
            "site_meanlog": rows["bw_id"].map(lambda b: model["site"].get(b, pooled)[1])}
    X = pd.DataFrame(index=rows.index)
    for c in model["columns"]:
        if c in site:
            X[c] = site[c].astype(float)
        elif c == "lupstream":
            X[c] = np.log1p(pd.to_numeric(rows["upstream"], errors="coerce").astype(float))
        elif c in wet:
            X[c] = pd.to_numeric(wet[c], errors="coerce").astype(float)
        else:
            X[c] = pd.to_numeric(rows[c], errors="coerce").astype(float) if c in rows else np.nan
    return X[model["columns"]].to_numpy(dtype=float)


def chance(model: dict, rows: pd.DataFrame, wet: pd.DataFrame) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-raw(model, design(model, rows, wet))))


REQUIRED = ["lrain48", "lrain24", "logit_risk", "lake", "doy_sin", "doy_cos"]


def records(model: dict, rows: pd.DataFrame, wet: pd.DataFrame, production: np.ndarray, issued_at: str,
            wet_end: pd.Series) -> list[dict]:
    """One log line a row. Fallback to production when a wet week or one of production's own inputs is missing
    (`sm` is allowed to be missing: lakes have none, and the model learned that)."""
    p = chance(model, rows, wet)
    out = []
    for i, (idx, r) in enumerate(rows.iterrows()):
        missing = [c for c in REQUIRED if pd.isna(r.get(c))] + \
                  [c for c in ("wet7", "wet30") if c in model["columns"] and pd.isna(wet.loc[idx, c])]
        out.append({"version": VERSION, "issued_at": issued_at, "spot": r.get("spot", r["bw_id"]),
                    "bw_id": r["bw_id"], "lead": int(r.get("lead", 0)), "valid_day": str(r.get("valid_day", "")),
                    "p_model": None if missing else round(float(p[i]), 6),
                    "p_production": round(float(production[i]), 6),
                    "used": "production" if missing else "model", "fallback_reason": missing or None,
                    "inputs": {c: (None if pd.isna(r.get(c)) else round(float(r[c]), 6))
                               for c in [*REQUIRED, "sm", "upstream"]}
                    | {c: (None if pd.isna(wet.loc[idx, c]) else round(float(wet.loc[idx, c]), 6))
                       for c in ("wet7", "wet30")},
                    "wet_window_end": str(wet_end.loc[idx])})
    return out


def append(state_dir: Path, recs: list[dict]) -> Path:
    path = Path(state_dir) / LOG_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    return path


def main(argv: list[str]) -> None:
    if not argv or argv[0] != "export":
        raise SystemExit(__doc__)
    sys.path.insert(0, str(REPO / "src"))
    sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))
    import bench
    seen = bench.load("seen")
    mod = candidate()
    model = mod.fit(seen.copy())
    out = export_model(model)
    sk_check = mod.predict(model, bench.blind(seen).copy())["p900"]
    rows = seen.reset_index(drop=True)
    wet = mod.wet_weeks(rows)
    mine = chance(out, rows, wet)
    out["check"] = {"rows": int(len(rows)), "max_abs_difference_from_sklearn": float(np.max(np.abs(mine - sk_check))),
                    "fitted_on_sha256": json.loads(bench.MANIFEST.read_text())["files"]["seen"]["sha256"]}
    Path(argv[1]).write_text(json.dumps(out, separators=(",", ":")))
    print(json.dumps(out["check"]))


if __name__ == "__main__":
    main(sys.argv[1:])
