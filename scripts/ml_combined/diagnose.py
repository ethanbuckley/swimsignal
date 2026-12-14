"""ML-COMBINED, after the read: where the frozen model gained and lost against production (docs/ML-COMBINED-2026-12.md).

    python scripts/ml_combined/diagnose.py docs/ml-combined/diagnosis.json

Refuses to run until the bench's ledger holds a final read of this candidate (same SHA-256), so it can never stand
in for the read. Refits the frozen candidate on the seen rows exactly as `bench.py final` does, and breaks the Brier
difference from production as deployed down by water type, water body, company, month and season band, with each
group's mean chance against its share over 900. Exploratory: these rows have been read.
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
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))
CANDIDATE = REPO / "scripts" / "backtest_bench" / "candidates" / "ml_combined_v1.py"


def read_done() -> dict:
    import bench
    h = hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
    reads = [json.loads(x) for x in bench.LEDGER.read_text().splitlines()]
    mine = [r for r in reads if r["candidate_sha256"] == h]
    if not mine:
        raise SystemExit("no final read of this candidate in the ledger: run bench.py final first")
    return mine[0]


def group_table(d: pd.DataFrame, by: str) -> list[dict]:
    out = []
    for k, g in d.groupby(by, dropna=False):
        out.append({by: str(k), "rows": int(len(g)), "over_900": int(g["y"].sum()),
                    "share_over": round(float(g["y"].mean()), 4),
                    "mean_p_model": round(float(g["p_model"].mean()), 4),
                    "mean_p_production": round(float(g["p_prod"].mean()), 4),
                    "brier_model": round(float(g["se_model"].mean()), 5),
                    "brier_production": round(float(g["se_prod"].mean()), 5),
                    "difference": round(float((g["se_model"] - g["se_prod"]).mean()), 5),
                    "difference_sum": round(float((g["se_model"] - g["se_prod"]).sum()), 3)})
    return sorted(out, key=lambda r: r["difference_sum"])


def main() -> None:
    import bench
    read = read_done()
    seen, held = bench.load("seen"), bench.load("heldout")
    spec = importlib.util.spec_from_file_location("ml_combined_v1", CANDIDATE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    p_model = bench.run_candidate(mod, seen, held)["p900"]
    p_prod = bench.production_deployed(seen, held)["p900"]
    p_site = bench.site_rate(seen, held)["p900"]
    d = held.assign(y=(held["ecoli"] > 900).astype(float), p_model=p_model, p_prod=p_prod, p_site=p_site)
    d["se_model"], d["se_prod"] = (d["p_model"] - d["y"]) ** 2, (d["p_prod"] - d["y"]) ** 2
    d["band"] = np.where(d["season"] <= 2016, "to 2016", "from 2017")
    d["outcome"] = np.where(d["y"] == 1, "over 900", "900 or under")
    d["read_before"] = np.where(d["prior_reads"].isna(), "not read before", "read before")
    res = {"read": read, "note": "exploratory: computed after the read, on rows now seen",
           "rows": int(len(d)), "over_900": int(d["y"].sum()),
           "check_brier_model": round(float(d["se_model"].mean()), 5),
           "check_brier_production": round(float(d["se_prod"].mean()), 5),
           "by": {b: group_table(d, b) for b in ("kind", "cluster", "undertaker", "month", "band", "season",
                                                 "outcome", "read_before")}}
    # The site's own rate alone, on the same rows: does the model add more than the site's record?
    res["brier_site_rate"] = round(float(((d["p_site"] - d["y"]) ** 2).mean()), 5)
    # Ten bins of the model's chance: calibration on held-out rows.
    q = pd.qcut(d["p_model"], 10, duplicates="drop")
    res["calibration_model"] = [{"bin": str(k), "rows": int(len(g)), "mean_p": round(float(g["p_model"].mean()), 4),
                                 "share_over": round(float(g["y"].mean()), 4)} for k, g in d.groupby(q, observed=True)]
    q = pd.qcut(d["p_prod"], 10, duplicates="drop")
    res["calibration_production"] = [{"bin": str(k), "rows": int(len(g)),
                                      "mean_p": round(float(g["p_prod"].mean()), 4),
                                      "share_over": round(float(g["y"].mean()), 4)}
                                     for k, g in d.groupby(q, observed=True)]
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "docs" / "ml-combined" / "diagnosis.json"
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("rows", "over_900", "check_brier_model", "check_brier_production",
                                          "brier_site_rate")}, indent=1))
    for b in ("kind", "cluster", "undertaker", "band", "outcome", "month"):
        print(f"\n{b}")
        print(pd.DataFrame(res["by"][b]).to_string(index=False))


if __name__ == "__main__":
    main()
