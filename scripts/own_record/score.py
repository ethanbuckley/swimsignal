"""OWN-RECORD: score the frozen offsets once on the live labels, as docs/OWN-RECORD-2026-12.md states. Off CI, by
hand. Never wired into the build: nothing here writes to the model, the forecast log or the site.

    gh release download state -p dipcast.duckdb -D <scratch>
    PYTHONPATH=src:scripts python scripts/own_record/score.py --scored <verification_live.csv> \\
        --db <scratch>/dipcast.duckdb --out <dir>

The helpers (map matching, the candidate transform, the two-way bootstrap, "shown better", "not clearly worse")
are A8's, imported unchanged from scripts/company_calibration.py.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

import company_calibration as cc  # A8's harness (scripts/), unchanged

REPO = Path(__file__).resolve().parents[2]
OFFSETS = REPO / "docs" / "OWN-RECORD-2026-12-offsets.csv"
OFFSETS_SHA = "adee2ce25e464a0213c53e5c52e4c47cf83a9a38103be1d633f6502a91ffd956"
MAP_FILES = {REPO / "data" / "processed" / "lead_calibration.json":
             "734202bc7f22af38fd72d65c4038bb51828b11f5436ed1de40ffa0f381ad0f09",
             REPO / "docs" / "LEAD-CALIBRATION-B-TEST-2026-10-map.json": None}
SPILL_STAMP = "808da63d"               # md5 prefix of spill_model.pkl, SHA-256 faa7917e...
EXCLUDED = "United Utilities"
WINDOW = ("2026-09-29", "2026-12-12")  # target days
LEADS = range(5)
ARMS = {"C1_own": "off_c1_own", "C2_neighbours": "off_c2_neighbours",
        "R_company": "off_ref_company", "R_pooled": "off_ref_pooled"}
DECIDING = ["C1_own", "C2_neighbours"]
MIN_POOLED_SPILLS = 1000
MIN_COMPANY_SPILLS = 50
N_BOOT, SEED = 2000, 20261214
NEED = ["company", "overflow_id", "day", "lead", "issued_at", "forecast_raw", "forecast_calibrated", "observed"]


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_offsets() -> dict[str, dict[str, float]]:
    if sha256(OFFSETS) != OFFSETS_SHA:
        raise SystemExit("the offsets file is not the frozen one")
    f = pd.read_csv(OFFSETS, dtype={"site_id": str})
    return {arm: dict(zip(f["site_id"], f[col], strict=True)) for arm, col in ARMS.items()}


def window_rows(rows: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    missing = [c for c in NEED if c not in rows.columns]
    if missing:
        raise SystemExit(f"scored file lacks {missing}")
    info = {"file_rows": len(rows), "file_days": [str(rows["day"].min()), str(rows["day"].max())]}
    w = rows[(rows["day"] >= WINDOW[0]) & (rows["day"] <= WINDOW[1]) & rows["lead"].isin(LEADS)].copy()
    info["window_rows_all_companies"] = len(w)
    info["united_utilities_rows"] = int((w["company"] == EXCLUDED).sum())
    info["no_company_rows"] = int(w["company"].isna().sum())
    w = w[w["company"].notna() & (w["company"] != EXCLUDED)]
    info["stamps"] = {str(k): int(v) for k, v in w["spill"].value_counts().items()}
    w = w[w["spill"].isin([SPILL_STAMP, cc.NOT_IN_LOG])].reset_index(drop=True)
    info["rows_kept_stamp"] = len(w)
    return w, info


def run(rows: pd.DataFrame, maps: list[dict], offs: dict[str, dict[str, float]]) -> dict:
    w, out = window_rows(rows)
    which = cc.match_maps(w, maps)
    out["unmatched_rows"] = int((which < 0).sum())
    out["unmatched_share"] = float((which < 0).mean()) if len(w) else 0.0
    out["map_rows"] = {str(i): int((which == i).sum()) for i in range(len(maps))}
    if out["unmatched_share"] > cc.MAX_UNMATCHED:
        out["verdict"] = "stopped: more than 10% of window rows on issue days no lead map matches"
        return out
    w = w[which >= 0].reset_index(drop=True)
    which = which[which >= 0]
    zero = cc.candidate(w, {}, maps, which)
    out["face_mae"] = float(np.abs(zero - w["forecast_calibrated"].to_numpy(dtype=float)).mean())
    if out["face_mae"] > 0.0001:
        out["verdict"] = "stopped: with every offset 0 the transform does not rebuild the published forecast"
        return out
    fit_ids = set(offs["C1_own"])
    out["window_overflows"] = int(w["overflow_id"].nunique())
    out["window_overflows_with_offset"] = int(w["overflow_id"].isin(fit_ids).groupby(w["overflow_id"]).first().sum())
    out["window_rows_with_offset"] = int(w["overflow_id"].isin(fit_ids).sum())
    y = w["observed"].to_numpy(dtype=float)
    cur = w["forecast_calibrated"].to_numpy(dtype=float)
    p = {"current": cur}
    for arm, o in offs.items():
        p[arm] = cc.candidate(w, o, maps, which)
    p["flat_hindsight"] = w.groupby("company")["observed"].transform("mean").to_numpy(dtype=float)
    wk = cc.week_codes(w["day"])
    ov = pd.factorize(w["overflow_id"], sort=True)[0]
    oc, wc = cc.two_way_draws(int(ov.max()) + 1, int(wk.max()) + 1, N_BOOT, SEED)
    se = {k: (v - y) ** 2 for k, v in p.items()}

    def block(m: np.ndarray) -> dict:
        r = {"rows": int(m.sum()), "spills": int(y[m].sum()), "observed": float(y[m].mean()) if m.any() else None}
        for k in p:
            r[f"brier_{k}"] = float(se[k][m].mean()) if m.any() else None
            r[f"mean_{k}"] = float(p[k][m].mean()) if m.any() else None
        for k in [*ARMS, "flat_hindsight"]:
            d = se[k] - se["current"]
            r[f"diff_{k}"] = float(d[m].mean()) if m.any() else None
            r[f"interval_{k}"] = cc.two_way_interval(d[m], ov[m], wk[m], oc, wc) if m.any() else [None, None]
        for k in DECIDING:
            d = se[k] - se["R_company"]
            r[f"diff_{k}_vs_R_company"] = float(d[m].mean()) if m.any() else None
        return r

    allm = np.ones(len(w), bool)
    out["pooled"] = block(allm)
    out["by_company"] = {c: block((w["company"] == c).to_numpy()) for c in sorted(w["company"].unique())}
    out["by_lead"] = {int(k): block((w["lead"] == k).to_numpy()) for k in LEADS}
    out["days_with_rows"] = int(w["day"].nunique())
    out["spill_rows_by_iso_week"] = {int(k): int(v) for k, v in pd.Series(y).groupby(wk).sum().items()}

    verdicts = {}
    pooled = out["pooled"]
    for arm in DECIDING:
        a = cc.shown_better(pooled[f"brier_{arm}"], pooled["brier_current"], pooled[f"interval_{arm}"])
        worse = [c for c, r in out["by_company"].items() if r["spills"] >= MIN_COMPANY_SPILLS
                 and not cc.not_clearly_worse(r[f"brier_{arm}"], r["brier_current"], r[f"interval_{arm}"])]
        short = sorted(c for c, r in out["by_company"].items() if r["spills"] < MIN_COMPANY_SPILLS)
        if pooled["spills"] < MIN_POOLED_SPILLS:
            v = "inconclusive: fewer than 1,000 spill rows"
        elif a and not worse:
            v = "passes"
        elif not a:
            v = "not shown better"
        else:
            v = "fails: a company clearly worse"
        verdicts[arm] = {"A_shown_better_pooled": a, "B_clearly_worse": sorted(worse),
                         "companies_too_few_spills": short, "verdict": v}
    out["verdicts"] = verdicts
    out["verdict"] = verdicts["C1_own"]["verdict"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scored", required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for f, h in MAP_FILES.items():
        if h and sha256(f) != h:
            raise SystemExit(f"{f.name} is not the stated map")
    maps = [json.loads(f.read_text()) for f in MAP_FILES]
    offs = load_offsets()
    rows, sha = cc.read_scored(a.scored)
    rows = cc.attach_stamps(rows, a.db, WINDOW[0], WINDOW[1])
    res = {"scored_sha256": sha, "db_sha256": sha256(Path(a.db)), "offsets_sha256": OFFSETS_SHA,
           "map_sha256": {f.name: sha256(f) for f in MAP_FILES}, "window": WINDOW, **run(rows, maps, offs)}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "own-record-read.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(res["verdict"], json.dumps(res["verdicts"], indent=1))


if __name__ == "__main__":
    main()
