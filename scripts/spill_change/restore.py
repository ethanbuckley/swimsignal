"""RESTORE first check (docs/RESTORE-2025-STATEMENT-2026-12.md): did overflows with an improvement recorded as
completed in their 2024 annual return report fewer 2025 spills than comparable unimproved overflows, allowing for the
year? Exploratory; the plan was committed before this was run. Reads committed files; writes only --out."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spill_change import RETURNS, core  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / "data" / "processed" / "overflow_record.parquet"
BASE, TARGET = (2022, 2023), 2025
BANDS = (0.0, 10.0, 30.0, 60.0)   # base-year mean spills a year, lower edges
CAP = ("UWWTR improvement completed", "Env Act (SODRP) improvement completed",
       "Bathing Water and/or Shellfish Water improvement completed")
OP = "Operational improvement completed"
NONE = "No improvement action in reporting period"


def groups(record: pd.DataFrame) -> pd.Series:
    """CAP, OP, NONE or OTHER per site_id, from the 2024 return (NONE also needs no action in 2025)."""
    r24 = record[record["year"] == 2024].drop_duplicates("site_id").set_index("site_id")["improvement"].fillna("")
    r25 = record[record["year"] == 2025].drop_duplicates("site_id").set_index("site_id")["improvement"].fillna("")
    out = {}
    for sid, t in r24.items():
        if any(c in t for c in CAP):
            out[sid] = "CAP"
        elif OP in t:
            out[sid] = "OP"
        elif t == NONE and r25.get(sid, "") == NONE:
            out[sid] = "NONE"
        else:
            out[sid] = "OTHER"
    return pd.Series(out, name="group")


def panel(clean: pd.DataFrame) -> pd.DataFrame:
    years = (*BASE, TARGET)
    sub = clean[clean["year"].isin(years) & (clean["edm_operational_pct"] >= core.USABLE_PCT)]
    n = sub.groupby("site_id")["year"].nunique()
    sub = sub[sub["site_id"].isin(n[n == 3].index)]
    t = sub[sub["year"] == TARGET].set_index("site_id")
    t = t[t["ngr_easting"].notna() & t["ngr_northing"].notna()]
    b = sub[sub["year"].isin(BASE)].groupby("site_id")["spills"].sum()
    return pd.DataFrame({"company": t["company"], "x_km": t["ngr_easting"] / 1000, "y_km": t["ngr_northing"] / 1000,
                         "o": t["spills"].astype(float), "b": b.reindex(t.index).astype(float)})


def expect_from_none(p: pd.DataFrame) -> np.ndarray:
    """E = (b + 0.5) x S_2025 / S_base over the same company's NONE overflows, excluding itself."""
    none = (p["group"] == "NONE").to_numpy()
    o, b, comp = p["o"].to_numpy(), p["b"].to_numpy(), p["company"].to_numpy()
    ot = pd.Series(o[none]).groupby(comp[none]).sum()
    bt = pd.Series(b[none]).groupby(comp[none]).sum()
    s_t = ot.reindex(comp).fillna(0).to_numpy() - np.where(none, o, 0)
    s_b = bt.reindex(comp).fillna(0).to_numpy() - np.where(none, b, 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        e = (b + core.PSEUDO) * s_t / s_b
    return np.where(s_b > 0, e, (b + core.PSEUDO) / 2)


def band(p: pd.DataFrame) -> np.ndarray:
    return np.digitize(p["b"].to_numpy() / 2, BANDS[1:])


def measures(p: pd.DataFrame, g: str) -> dict:
    """Primary band-adjusted ratio and the plain ratio of ratios for group g against NONE."""
    o, e, bd = p["o"].to_numpy(), p["e"].to_numpy(), band(p)
    isg, isn = (p["group"] == g).to_numpy(), (p["group"] == "NONE").to_numpy()
    like = 0.0
    for k in range(len(BANDS)):
        m = isn & (bd == k)
        r = o[m].sum() / e[m].sum() if e[m].sum() > 0 else np.nan
        sel = isg & (bd == k)
        if sel.any():
            if not np.isfinite(r):
                return {"primary": np.nan, "plain": np.nan}
            like += (e[sel] * r).sum()
    prim = o[isg].sum() / like if like > 0 else np.nan
    plain = (o[isg].sum() / e[isg].sum()) / (o[isn].sum() / e[isn].sum())
    return {"primary": float(prim), "plain": float(plain)}


def boot(p: pd.DataFrame, g: str, n: int = core.N_BOOT, seed: int = core.SEED) -> dict:
    cl = core.clusters(p)
    ids = np.unique(cl)
    rng = np.random.default_rng(seed)
    idx = {c: np.flatnonzero(cl == c) for c in ids}
    prim, plain = [], []
    for _ in range(n):
        take = np.concatenate([idx[c] for c in rng.choice(ids, len(ids))])
        m = measures(p.iloc[take], g)
        prim.append(m["primary"])
        plain.append(m["plain"])
    q = lambda v: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]
    return {"primary_95": q(prim), "plain_95": q(plain), "resamples": n, "clusters": int(len(ids)), "seed": seed}


def run(out: Path) -> dict:
    raw = pd.read_parquet(RETURNS)
    clean, info = core.clean(raw)
    rec = pd.read_parquet(RECORD)
    p = panel(clean)
    p["group"] = groups(rec).reindex(p.index).fillna("OTHER")
    p["e"] = expect_from_none(p)
    res = {"step": "restore-2025", "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "statement": "docs/RESTORE-2025-STATEMENT-2026-12.md", "base_years": list(BASE), "target": TARGET,
           "inputs": {"annual_returns.parquet": core.file_sha256(RETURNS), "overflow_record.parquet": core.file_sha256(RECORD)},
           "counts": p["group"].value_counts().to_dict(), "groups": {}}
    for g in ("CAP", "OP", "NONE", "OTHER"):
        s = p[p["group"] == g]
        res["groups"][g] = {"n": int(len(s)), "observed": float(s["o"].sum()), "expected": float(s["e"].sum()),
                            "base_mean": float(s["b"].sum() / 2),
                            "ratio": float(s["o"].sum() / s["e"].sum()) if len(s) else None,
                            "by_band": {str(BANDS[k]): int((band(s) == k).sum()) for k in range(len(BANDS))}}
    for g in ("CAP", "OP"):
        res["groups"][g].update(measures(p, g))
        res["groups"][g].update(boot(p, g))
        res["groups"][g]["by_company"] = {c: {"n": int(len(s)), "ratio": float(s["o"].sum() / s["e"].sum())}
                                          for c, s in p[p["group"] == g].groupby("company")}
    cap = res["groups"]["CAP"]
    res["outcome"] = ("case notes only: CAP under 30" if cap["n"] < 30 else
                      "shown: CAP below comparable" if cap["primary_95"][1] < 1 else "not shown in 2025")
    out.write_text(json.dumps(res, indent=1) + "\n")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = run(Path(a.out))
    print(json.dumps({k: v for k, v in r.items() if k != "groups"}, indent=1))
    for g, v in r["groups"].items():
        print(g, {k: v[k] for k in v if k in ("n", "observed", "expected", "ratio", "primary", "plain", "primary_95", "plain_95")})
    return 0


if __name__ == "__main__":
    sys.exit(main())
