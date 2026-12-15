"""NOISE-CEILING, part 2: an operational ceiling from development-only models given inputs a forecast cannot have
(docs/NOISE-CEILING-2026-12.md). Development only, on rows every earlier read has seen.

    python scripts/noise_ceiling/hindsight.py <dev_oof.parquet> <river-unseen dir> <out.json>

Inputs:
- `dev_oof.parquet`: ml-combined-v3's development run (`scripts/ml_combined/v3.py dev`), out-of-fold chances for
  production, v2-live and v3's variants R0 to R5, five folds of whole river systems. Its R1 to R4 use the archive
  (quality-checked) river level at the sample's own time and reanalysis rain, sunshine and air temperature up to the
  sample's own time: all hindsight compared with a forecast issued that morning.
- The four seen row files v3 used (hashes checked), to give each row its time and river system. The 1,003 bathing-water
  rows of the bench are left out: their row file is not in this session.

The hindsight step added here: the same-day results at other monitoring points in the same river system (each as its
deviation from that point's usual level on other days). No forecast can know these; they show how much of a place's
day is shared along its river.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "scripts" / "ml_combined"))
sys.path.insert(0, str(REPO / "src"))
import v3  # noqa: E402


SEED, DRAWS, FOLDS = 20261215, 1000, 5
MODELS = {"production": "production_deployed", "v2-live": "v2_live", "R0 (v2-live inputs, deviation target)":
          "R0 target only (v2-live's inputs)", "R1 + level": "R1 + level",
          "R4 + level + sunshine + air temperature": "R4 + level + sunshine + air temperature",
          "R5 (v3 as frozen)": "R5 as R3, the own record only as the usual level"}


def rows(oof: Path, private: Path) -> pd.DataFrame:
    parts = []
    for name, f in v3.SEEN_FILES.items():
        if hashlib.sha256((private / f).read_bytes()).hexdigest() != v3.SEEN_SHA[f]:
            raise SystemExit(f"{f} is not the file read before")
        d = v3.utc(pd.read_parquet(private / f))
        d["set"] = name
        d["system"] = ("ru:" if name.startswith("fit") else "u:") + d["system"].astype(str)
        parts.append(d)
    r = pd.concat([p[v3.KEEP + ["set"]] for p in parts], ignore_index=True)
    r = r.sort_values(["bw_id", "sample_time"], kind="stable").reset_index(drop=True)
    o = pd.read_parquet(oof)
    o = o[o["set"] != "bathing waters"].reset_index(drop=True)
    if not ((r["bw_id"].astype(str).to_numpy() == o["bw_id"].astype(str).to_numpy()).all()
            and np.allclose(np.log10(r["ecoli"].clip(lower=1)).to_numpy(), o["log_ecoli"].to_numpy())):
        raise SystemExit("dev_oof rows do not line up with the seen row files")
    o["sample_time"] = r["sample_time"].to_numpy()
    o["day"] = o["sample_time"].dt.tz_convert("Europe/London").dt.date
    o["system"] = r["system"].to_numpy()
    return o


def neighbour(o: pd.DataFrame) -> pd.Series:
    """For each row: the mean, over other points in its river system sampled the same local day, of that point's
    result minus its own mean on other days. Missing where no other point was sampled that day."""
    pd_mean = o.groupby(["bw_id", "day"])["log_ecoli"].mean().rename("v").reset_index()
    tot = pd_mean.groupby("bw_id")["v"].agg(["sum", "count"])
    pd_mean = pd_mean.join(tot, on="bw_id")
    pd_mean["dev"] = np.where(pd_mean["count"] > 1, pd_mean["v"] - (pd_mean["sum"] - pd_mean["v"]) / (pd_mean["count"] - 1).clip(lower=1), np.nan)
    sysmap = o.drop_duplicates("bw_id").set_index("bw_id")["system"]
    pd_mean["system"] = pd_mean["bw_id"].map(sysmap)
    g = pd_mean.dropna(subset=["dev"]).groupby(["system", "day"])["dev"].agg(["sum", "count"])
    x = o[["bw_id", "system", "day"]].merge(pd_mean[["bw_id", "day", "dev"]], on=["bw_id", "day"], how="left")
    x = x.join(g, on=["system", "day"])
    own = x["dev"].fillna(0.0)
    n_own = x["dev"].notna().astype(int)
    others = (x["sum"] - own) / (x["count"] - n_own)
    return pd.Series(np.where((x["count"] - n_own) > 0, others, np.nan), index=o.index)


def folds(systems: pd.Series, k: int = FOLDS) -> np.ndarray:
    """Whole river systems to folds, in the order of SHA-256 of their label, each to the fold with fewest rows (as v3)."""
    sizes = systems.value_counts()
    order = sorted(sizes.index, key=lambda s: hashlib.sha256(str(s).encode()).hexdigest())
    load, where = [0] * k, {}
    for s in order:
        f = int(np.argmin(load))
        where[s] = f
        load[f] += int(sizes[s])
    return systems.map(where).to_numpy()


def hindsight_score(o: pd.DataFrame, base: str, nb: pd.Series) -> np.ndarray:
    """log10 count, demeaned within point, regressed on [logit(base), neighbour, has neighbour] (both sides demeaned
    within point), fitted on the other folds; the score is the fitted combination."""
    f = folds(o["system"])
    z = logit(np.clip(o[base].to_numpy(), 1e-6, 1 - 1e-6))
    has = nb.notna().to_numpy().astype(float)
    X = np.column_stack([z, np.nan_to_num(nb.to_numpy()), has])
    y = o["log_ecoli"].to_numpy()
    g = o["bw_id"].astype(str).to_numpy()

    def demean(a):
        return a - pd.DataFrame(a).groupby(g).transform("mean").to_numpy()
    Xd, yd = demean(X), demean(y[:, None])[:, 0]
    out, coefs = np.zeros(len(o)), []
    for k in range(FOLDS):
        tr = f != k
        b, *_ = np.linalg.lstsq(Xd[tr], yd[tr], rcond=None)
        coefs.append(b.round(4).tolist())
        out[~tr] = X[~tr] @ b
    return out, coefs


def rho_points(d: pd.DataFrame, col: str) -> float:
    r = [spearmanr(g[col], g["log_ecoli"])[0] for _, g in d.groupby("bw_id")
         if len(g) >= 15 and g[col].nunique() > 1 and g["log_ecoli"].nunique() > 1]
    return float(np.mean(r)) if r else float("nan")


def interval(d: pd.DataFrame, a: str, b: str, rng) -> list[float]:
    key = (d["system"].astype(str) + "|" + d["season"].astype(str)).to_numpy()
    blocks, inv = np.unique(key, return_inverse=True)
    members = [np.flatnonzero(inv == i) for i in range(len(blocks))]
    v = []
    for _ in range(DRAWS):
        idx = np.concatenate([members[i] for i in rng.integers(0, len(blocks), len(blocks))])
        x = d.iloc[idx]
        v.append(rho_points(x, a) - rho_points(x, b))
    return [round(float(q), 4) for q in np.nanpercentile(v, [2.5, 97.5])]


def main(oof: Path, private: Path, out: Path) -> dict:
    o = rows(oof, private)
    nb = neighbour(o)
    o["neighbour"] = nb
    res = {"rows": int(len(o)), "points": int(o["bw_id"].nunique()), "systems": int(o["system"].nunique()),
           "dev_oof_sha256": hashlib.sha256(oof.read_bytes()).hexdigest(),
           "rows_with_neighbour": int(nb.notna().sum()), "seed": SEED, "draws": DRAWS}
    cols = dict(MODELS)
    for base_name, base in (("R4", MODELS["R4 + level + sunshine + air temperature"]), ("production", "production_deployed")):
        s, c = hindsight_score(o, base, nb)
        name = f"H: {base_name} + same-day results upstream and downstream"
        o[name] = s
        cols[name] = name
        res[f"coefs {name}"] = c
    o["neighbour only"] = nb.fillna(0.0)
    cols["neighbour only (same-day results elsewhere on the river)"] = "neighbour only"
    rng = np.random.default_rng(SEED)
    for label, d in (("all rows", o), ("rows with a same-day neighbour", o[nb.notna()])):
        r = {"rows": int(len(d)), "points_15_or_more": int((d.groupby("bw_id").size() >= 15).sum()),
             "rho_points": {k: round(rho_points(d, v), 4) for k, v in cols.items()}}
        hn = "H: R4 + same-day results upstream and downstream"
        r["H(R4) minus production"] = {"mean": round(r["rho_points"][hn] - r["rho_points"]["production"], 4),
                                       "ci95": interval(d, hn, "production_deployed", rng)}
        r["R4 minus production"] = {"mean": round(r["rho_points"]["R4 + level + sunshine + air temperature"]
                                                  - r["rho_points"]["production"], 4),
                                    "ci95": interval(d, MODELS["R4 + level + sunshine + air temperature"],
                                                     "production_deployed", rng)}
        res[label] = r
    out.write_text(json.dumps(res, indent=1) + "\n")
    return res


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    print(json.dumps(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])), indent=1))
