"""ML-COMBINED read 2 (docs/ML-COMBINED-2026-12.md, amendment 2): the frozen ml-combined-v1 code, refitted on the
bench's seen river rows rebuilt on ERA5-Land, scored once on RIVER-UNSEEN's held-out river samples (2012-22, 59 EA
points), against production as deployed.

    python scripts/ml_combined/river_read.py            # THE read: refuses unless committed and unchanged
    python scripts/ml_combined/river_read.py --dev      # scores the seen rows on themselves: a test of the script

Deciding: Brier score for over 900, candidate minus production as deployed, on every held-out row; the 95% interval
from 2,000 resamples of river-system seasons (RIVER-UNSEEN's unit, seed 20261115) must lie wholly below zero.
Without --dev it writes docs/ml-combined/river_result.json and appends a line to docs/ml-combined/reads.jsonl,
whatever the result.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts" / "river_unseen"))
CANDIDATE = REPO / "scripts" / "backtest_bench" / "candidates" / "ml_combined_v1.py"
STATEMENT = REPO / "docs" / "ML-COMBINED-2026-12.md"
FROZEN = {"candidate": "94d25fc41824bfdc8e5ac6481df1c1a5251b20cd8c99de0bbc7d1cd915f0bcf1",
          "heldout_rows_era5land.parquet": "382a335e0d6b010e8611bedf7d7fa409cab0c8ba56bb8a8bc9d9ad3ae20b3678",
          "seen_river_rows_era5land.parquet": "7fac233ddea292fae7a0e036ebb2c05f1b3d66af9e1df5b079118959fe927629",
          "ecoli_model.json": "7daf7c8e407a82ba1344ab1b925092953791c138d690d5dc18093221d49ca09c"}
OUTCOMES = ["ecoli", "log_ecoli", "over", "ecoli_qual"]
DRAWS, SEED = 2000, 20261115


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def store() -> Path:
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=REPO,
                            capture_output=True, text=True, check=True).stdout.strip()
    return Path(common).parent.parent / "swimsignal-private" / "river-unseen"


def check_committed(paths: list[Path]) -> str:
    for p in paths:
        rel = str(p.relative_to(REPO))
        if subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO, capture_output=True).returncode:
            raise SystemExit(f"{rel} is not committed")
        if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=REPO).returncode:
            raise SystemExit(f"{rel} differs from HEAD")
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()


def block_draws(d: pd.DataFrame, a: str, b: str, rng_seed: int = SEED) -> list[float]:
    """Interval of Brier(a) - Brier(b) over resamples of river-system seasons, with replacement. Brier is a mean over
    rows, so a resample's value is the sum of its blocks' squared-error differences over their summed rows."""
    y = d["y"].to_numpy()
    diff = (d[a].to_numpy() - y) ** 2 - (d[b].to_numpy() - y) ** 2
    key = (d["system"].astype(str) + "|" + d["season"].astype(str)).to_numpy()
    blocks, inv = np.unique(key, return_inverse=True)
    s = np.bincount(inv, weights=diff, minlength=len(blocks))
    n = np.bincount(inv, minlength=len(blocks)).astype(float)
    rng = np.random.default_rng(rng_seed)
    pick = rng.integers(0, len(blocks), size=(DRAWS, len(blocks)))
    v = s[pick].sum(1) / n[pick].sum(1)
    return [round(float(x), 5) for x in np.percentile(v, [2.5, 97.5])]


def rho_points(d: pd.DataFrame, col: str) -> float:
    from scipy.stats import spearmanr
    r = [spearmanr(g[col], g["log_ecoli"])[0] for _, g in d.groupby("bw_id")
         if len(g) >= 15 and g[col].nunique() > 1 and g["log_ecoli"].nunique() > 1]
    return round(float(np.mean(r)), 4) if r else float("nan")


def figures(seen: pd.DataFrame, held: pd.DataFrame) -> pd.DataFrame:
    import read as ru   # scripts/river_unseen/read.py: production as deployed and the references, unchanged
    spec = importlib.util.spec_from_file_location("ml_combined_v1", CANDIDATE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    # Amendment 2's variant, stated before the read: no held-out river point has soil moisture, so `sm` leaves group
    # P (an all-missing column cannot be fitted, and a model fitted with it would meet only missing values here).
    # Every row is a river, so `lake` is 0. The design reads prev_over_3d although group L is not used; none here.
    mod.FEATURES_BY_GROUP = {**mod.FEATURES_BY_GROUP, "P": [c for c in mod.FEATURES_BY_GROUP["P"] if c != "sm"]}
    seen = seen.assign(lake=0.0, prev_over_3d=np.nan)
    held = held.assign(lake=0.0, prev_over_3d=np.nan)
    model = mod.fit(seen.reset_index(drop=True))
    d = held.reset_index(drop=True).copy()
    d["candidate"] = mod.predict(model, d.drop(columns=[c for c in OUTCOMES if c in d]))["p900"]
    prod = json.loads((REPO / "data" / "processed" / "ecoli_model.json").read_text())
    refs = ru.references(seen.reset_index(drop=True), d, prod)
    for c in refs:
        d[c] = refs[c].to_numpy()
    d["y"] = (d["ecoli"] > 900).astype(float)
    return d


REFS = ["production_deployed", "production_refit", "rain_rule", "month_rate"]


def summarise(d: pd.DataFrame) -> dict:
    out = {"rows": int(len(d)), "points": int(d["bw_id"].nunique()), "over_900": int(d["y"].sum()),
           "system_seasons": int((d["system"].astype(str) + "|" + d["season"].astype(str)).nunique()),
           "brier900": {c: round(float(((d[c] - d["y"]) ** 2).mean()), 5) for c in ["candidate", *REFS]},
           "mean_chance": {c: round(float(d[c].mean()), 4) for c in ["candidate", *REFS]},
           "share_over": round(float(d["y"].mean()), 4),
           "rho_points": {c: rho_points(d, c) for c in ["candidate", "production_deployed", "rain_rule"]}}
    out["differences"] = {f"candidate-{r}": {"mean": round(out["brier900"]["candidate"] - out["brier900"][r], 5),
                                             "ci95": block_draws(d, "candidate", r)} for r in REFS}
    return out


def main(argv: list[str]) -> None:
    dev = "--dev" in argv
    st = store()
    for name in ("heldout_rows_era5land.parquet", "seen_river_rows_era5land.parquet"):
        if sha(st / name) != FROZEN[name]:
            raise SystemExit(f"{name} is not the frozen file")
    if sha(CANDIDATE) != FROZEN["candidate"]:
        raise SystemExit("the candidate is not the frozen ml-combined-v1")
    if sha(REPO / "data" / "processed" / "ecoli_model.json") != FROZEN["ecoli_model.json"]:
        raise SystemExit("ecoli_model.json is not the deployed model the statement names")
    seen = pd.read_parquet(st / "seen_river_rows_era5land.parquet")
    if dev:
        held = seen.assign(system=seen["bw_id"], purpose="seen", band="seen")
        res = summarise(figures(seen, held))
        print(json.dumps(res, indent=1))
        return
    commit = check_committed([CANDIDATE, STATEMENT, Path(__file__).resolve()])
    held = pd.read_parquet(st / "heldout_rows_era5land.parquet")
    d = figures(seen, held)
    res = {"read": "ML-COMBINED read 2, river points 2012-22", "at": datetime.now(UTC).isoformat(),
           "commit": commit, "frozen": FROZEN, "all": summarise(d)}
    res["passes"] = bool(res["all"]["differences"]["candidate-production_deployed"]["ci95"][1] < 0)
    for name, m in (("seasons_to_2016", d["season"] <= 2016), ("seasons_from_2017", d["season"] >= 2017)):
        res[name] = summarise(d[m])
    res["by_band"] = {str(k): summarise(g) for k, g in d.groupby("band")}
    res["by_purpose"] = {str(k): summarise(g) for k, g in d.groupby("purpose")}
    out = REPO / "docs" / "ml-combined" / "river_result.json"
    out.write_text(json.dumps(res, indent=1))
    with (REPO / "docs" / "ml-combined" / "reads.jsonl").open("a") as f:
        f.write(json.dumps({"at": res["at"], "read": res["read"], "commit": commit, "candidate": FROZEN["candidate"],
                            "brier900": res["all"]["brier900"],
                            "difference_vs_deployed": res["all"]["differences"]["candidate-production_deployed"],
                            "passes": res["passes"]}) + "\n")
    print(json.dumps({k: res[k] for k in ("passes",)} | {"all": res["all"]}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
