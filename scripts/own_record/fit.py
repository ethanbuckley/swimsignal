"""OWN-RECORD: fit each overflow's offset from its own January to August 2026 spill record, before any scored row
of the window is read. docs/OWN-RECORD-2026-12.md states the test. Off CI, by hand, offline (no download, no
Open-Meteo call):

    DIPCAST_ROOT=<scratch root> DIPCAST_STATE=<scratch state> DIPCAST_CACHE=<main checkout data/cache, read only> \\
        PYTHONPATH=src python scripts/own_record/fit.py --events2026 <dir with ea_events_<company>.parquet for 2026> \\
        --out docs/OWN-RECORD-2026-12-offsets.csv

What it does:
1. Overflows: the eight English companies other than United Utilities, each overflow with a position and an EDM
   operation of at least 50% in its 2025 annual return (the covariates production reads for 2026).
2. Rows: train.py's frame on UTC days, 1 January to 31 August 2026, ERA5-Land rain as PR #357 and #639 built it
   (`live_status_backtest_2026.load_rain_2026` and `frame`, used unchanged). Labels from the EA's 2026 file.
3. n = the overflow's spill-days; e = the sum of production's layer-1 chance (`predict_pooled`) on the same days.
4. Ratios, all with production's prior strength of 15 pseudo spill-days:
   - company r_c = sum n / sum e over the company's overflows;
   - neighbourhood r_nb = (sum n + 15 r_c) / (sum e + 15) over the company's other overflows within 10 km;
   - C1, own record against its company: ln((n + 15 r_c) / (e + 15)) - ln(r_c);
   - C2, own record against its neighbours: ln((n + 15 r_nb) / (e + 15)) - ln(r_c);
   - reference R_company, the company's level alone: ln(r_c);
   - reference R_pooled, layer 2's own rule (prior mean 1): ln((n + 15) / (e + 15)).
   C1 and C2 take the company's January-August level out, so they move an overflow only for spilling more or less
   than its company's other overflows on the same rain. Why: on these fitting rows r_c ran from 2 to 3 in January
   to March and near 1 in May and June, a season and weather level that autumn need not share.
5. Writes one row per overflow and a JSON beside it with the inputs' SHA-256s and the file's own SHA-256.

Contains Environment Agency data: © Environment Agency copyright and/or database right, licensed under the Open
Government Licence v3.0.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import live_status_backtest_2026 as lsb  # noqa: E402  (PR #639's 2026 rows, used unchanged)

from dipcast.model.features import daily_rain_features, spill_days  # noqa: E402
from dipcast.model.spill_model import PRIOR_STRENGTH, SpillModel  # noqa: E402
from dipcast.model.training import MIN_EDM_PCT, NINE  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", force=True)
log = logging.getLogger("own_record.fit")

EXCLUDED = "United Utilities"          # production already gives its overflows offsets (2023-25)
COMPANIES = [c for c in NINE if c != EXCLUDED]
NEIGHBOUR_KM = 10.0                    # about one ERA5-Land cell; fixed before any fit
PROD_SHA = lsb.PROD_SHA
ZIP2026_SHA = lsb.ZIP2026_SHA


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fit_sites(ar: pd.DataFrame) -> pd.DataFrame:
    prev = ar[ar["company"].isin(COMPANIES) & (ar["year"] == 2025) & ar["lat"].notna() & ar["site_id"].notna()]
    prev = prev.drop_duplicates("site_id", keep="last")
    prev = prev[prev["edm_operational_pct"].ge(MIN_EDM_PCT)].reset_index(drop=True)
    return prev[["site_id", "company", "lat", "lon", "lta_spills", "spill_hours", "edm_operational_pct"]]


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def offsets(agg: pd.DataFrame, prior: float = PRIOR_STRENGTH, km: float = NEIGHBOUR_KM) -> pd.DataFrame:
    """agg: one row per overflow with site_id, company, lat, lon, n, e. Returns it with the ratios and offsets."""
    out = agg.copy()
    comp = out.groupby("company").agg(N=("n", "sum"), E=("e", "sum"))
    out["r_company"] = out["company"].map(comp["N"] / comp["E"])
    nb_n, nb_e, nb_k = np.zeros(len(out)), np.zeros(len(out)), np.zeros(len(out), int)
    for _, idx in out.groupby("company").groups.items():
        g = out.loc[idx]
        lat, lon = g["lat"].to_numpy(), g["lon"].to_numpy()
        d = haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
        near = (d <= km) & ~np.eye(len(g), dtype=bool)
        pos = out.index.get_indexer(idx)
        nb_n[pos] = near @ g["n"].to_numpy()
        nb_e[pos] = near @ g["e"].to_numpy()
        nb_k[pos] = near.sum(1)
    out["neighbours"] = nb_k
    out["n_neighbours"], out["e_neighbours"] = nb_n, nb_e
    out["r_neighbours"] = (nb_n + prior * out["r_company"]) / (nb_e + prior)
    out["off_c1_own"] = np.log((out["n"] + prior * out["r_company"]) / (out["e"] + prior)) - np.log(out["r_company"])
    out["off_c2_neighbours"] = (np.log((out["n"] + prior * out["r_neighbours"]) / (out["e"] + prior))
                                - np.log(out["r_company"]))
    out["off_ref_company"] = np.log(out["r_company"])
    out["off_ref_pooled"] = np.log((out["n"] + prior) / (out["e"] + prior))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events2026", required=True)
    ap.add_argument("--zip2026", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    inputs = {"spill_model_sha256": sha256(lsb.PROD), "zip2026_sha256": sha256(a.zip2026),
              "annual_returns_sha256": sha256(lsb.AR)}
    if inputs["spill_model_sha256"] != PROD_SHA:
        raise SystemExit("spill_model.pkl is not production's stated file")
    if inputs["zip2026_sha256"] != ZIP2026_SHA:
        raise SystemExit("the 2026 zip is not the stated file")
    ev = []
    for c in COMPANIES:
        f = Path(a.events2026) / f"ea_events_{c.lower().replace(' ', '_')}.parquet"
        inputs[f.name] = sha256(f)
        ev.append(pd.read_parquet(f).assign(company=c))
    ev = pd.concat(ev, ignore_index=True)
    ev = ev[ev["site_id"].notna()]
    lo, hi = ev["event_start"].min(), ev["event_start"].max()
    if lo < pd.Timestamp("2026-01-01", tz="UTC") or hi >= pd.Timestamp("2026-09-01", tz="UTC"):
        raise SystemExit(f"events outside 2026 January to August: {lo} .. {hi}")
    log.info("events %d, %s .. %s", len(ev), lo, hi)

    ar = pd.read_parquet(lsb.AR)
    sites = fit_sites(ar)
    log.info("fit overflows %d", len(sites))
    labels = spill_days(ev)
    rain, rain_info = lsb.load_rain_2026(sites)
    daily = daily_rain_features(rain)
    del rain
    rows = lsb.frame(sites, daily, labels)
    del daily
    prod = SpillModel.load(lsb.PROD)
    rows["p"] = prod.predict_pooled(rows)
    log.info("rows %d, spill-days %d, expected %.1f", len(rows), int(rows["y"].sum()), rows["p"].sum())

    agg = rows.groupby("site_id").agg(n=("y", "sum"), e=("p", "sum"), days=("y", "size")).reset_index()
    agg = agg.merge(sites[["site_id", "company", "lat", "lon"]], on="site_id", how="left")
    fit = offsets(agg)
    cols = ["site_id", "company", "lat", "lon", "days", "n", "e", "neighbours", "n_neighbours", "e_neighbours",
            "r_company", "r_neighbours", "off_c1_own", "off_c2_neighbours", "off_ref_company", "off_ref_pooled"]
    fit = fit[cols].sort_values(["company", "site_id"]).reset_index(drop=True)
    out = Path(a.out)
    fit.to_csv(out, index=False, float_format="%.6f")
    comp = fit.groupby("company").agg(overflows=("site_id", "size"), n=("n", "sum"), e=("e", "sum"),
                                      r_company=("r_company", "first"))
    meta = {"written": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "inputs": inputs,
            "rain_2026": rain_info, "prior_strength": PRIOR_STRENGTH, "neighbour_km": NEIGHBOUR_KM,
            "first_day": lsb.FIRST, "last_day": lsb.LAST, "rows": len(rows), "overflows": len(fit),
            "by_company": {c: {k: (float(v) if k != "overflows" else int(v)) for k, v in r.items()}
                           for c, r in comp.iterrows()},
            "offset_quantiles": {c: {str(q): round(float(fit[c].quantile(q)), 4) for q in (0.05, 0.25, 0.5, 0.75, 0.95)}
                                 for c in cols if c.startswith("off_")},
            "offset_bands_abs": {c: {"under_0.05": int((fit[c].abs() < 0.05).sum()),
                                     "0.05_to_0.2": int(fit[c].abs().between(0.05, 0.2, inclusive="left").sum()),
                                     "0.2_and_over": int((fit[c].abs() >= 0.2).sum())}
                                 for c in cols if c.startswith("off_")},
            "offsets_csv": out.name, "offsets_csv_sha256": sha256(out), "run_seconds": round(time.time() - t0)}
    out.with_suffix(".json").write_text(json.dumps(meta, indent=1) + "\n")
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
