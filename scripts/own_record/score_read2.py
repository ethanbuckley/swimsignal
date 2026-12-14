"""OWN-RECORD Read 2, September part (docs/OWN-RECORD-2026-12.md, Amendment 1): score the frozen offsets once on
1 to 30 September 2026, rows rebuilt from rain and the EA's "2026 Year to Sept" event file. Off CI, by hand. Never
wired into the build: nothing here writes to the model, the forecast log, data/cache or the site.

    DIPCAST_ROOT=<scratch root> DIPCAST_STATE=<scratch state> DIPCAST_CACHE=<main checkout data/cache, read only> \\
        PYTHONPATH=src:scripts python scripts/own_record/score_read2.py \\
        --events <dir with ea_events_<company>.parquet from the Sept file> --zip <the Sept zip> \\
        --rain <fetch_september.py's --out> --out <file.json>

Rows: the frozen offsets' overflows, 2025 return covariates, UTC days 1 to 30 September 2026; a row with no rain
that day is dropped and counted. Rain: December 2025 to August 2026 from the files the fit read
(`live_status_backtest_2026.load_rain_2026`, unchanged) so the antecedent terms match the fit, then September from
fetch_september.py's files (Open-Meteo archive, no model named, as the fit's). Labels: spill_days over every event in
the file; September days kept; no event is 0. Forecasts at lead 0: current = production's layer 1 through the lead-0
map of lead_calibration.json; each arm adds its offset before the map. Conditions, bootstrap and seed as Read 1
(scripts/own_record/score.py, A8's helpers in scripts/company_calibration.py).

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
sys.path.insert(0, str(HERE))
import company_calibration as cc  # noqa: E402  (A8's harness, unchanged)
import live_status_backtest_2026 as lsb  # noqa: E402  (the fit's rain loader, unchanged)
import live_status_test as lst  # noqa: E402

from dipcast.ingest.rainfall import cell_key  # noqa: E402
from dipcast.model.features import ALL_FEATURES, build_site_days, daily_rain_features, spill_days  # noqa: E402
from dipcast.model.spill_model import SpillModel  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", force=True)
log = logging.getLogger("own_record.score_read2")


def _load(name: str):
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"own_record_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fit = _load("fit")
score = _load("score")

ZIP_SEPT_SHA = "a6207715e0468e16fe4a0be7e2b239cf711721c2b1c964c47f3da4ca0afe323d"
FIRST, LAST = "2026-09-01", "2026-09-30"
SEPT0, SEPT_END = pd.Timestamp(FIRST, tz="UTC"), pd.Timestamp("2026-10-01", tz="UTC")
ARMS, DECIDING = score.ARMS, score.DECIDING
MIN_POOLED_SPILLS, MIN_COMPANY_SPILLS = score.MIN_POOLED_SPILLS, score.MIN_COMPANY_SPILLS
N_BOOT, SEED = score.N_BOOT, score.SEED


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_rain(sites: pd.DataFrame, sept_dir: Path) -> tuple[pd.DataFrame, dict]:
    before, info = lsb.load_rain_2026(sites)          # 1 Dec 2025 .. 31 Aug 2026, the fit's files
    files = []
    for cl, cn in sorted(lst.cells_of(sites)):
        f = sept_dir / f"archive_{cell_key(cl, cn)}_2026sep.parquet"
        if not f.exists():
            raise SystemExit(f"no September rain for cell {cell_key(cl, cn)}")
        files.append(f)
    sept = pd.concat((r[(r["time"] >= SEPT0) & (r["time"] < SEPT_END)] for r in map(pd.read_parquet, files)),
                     ignore_index=True)
    sept["precip_mm"] = sept["precip_mm"].astype(np.float32)
    info["september_files"] = len(files)
    info["september_hours"] = len(sept)
    info["september_null_hours"] = int(sept["precip_mm"].isna().sum())
    info["september_file_list_sha256"] = hashlib.sha256(
        "\n".join(sorted(f"{f.name} {f.stat().st_size}" for f in files)).encode()).hexdigest()
    return pd.concat([before, sept], ignore_index=True), info


def september_rows(sites: pd.DataFrame, daily: pd.DataFrame, labels: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    days = pd.date_range(FIRST, LAST, freq="D", tz="UTC")
    lab = labels[(labels["day"] >= SEPT0) & (labels["day"] < SEPT_END)]
    sd = build_site_days(sites, daily, days, lab)
    dropped = int(sd["rain_d"].isna().sum())
    sd = sd[sd["rain_d"].notna()].copy()
    sd["company"] = sd["site_id"].map(dict(zip(sites["site_id"], sites["company"], strict=True)))
    return sd.astype({f: np.float32 for f in ALL_FEATURES}).reset_index(drop=True), dropped


def run(w: pd.DataFrame, maps: list[dict], offs: dict[str, dict[str, float]]) -> dict:
    """w: overflow_id, company, day, lead (0), forecast_raw (production layer 1), observed. Read 1's arms, bootstrap
    and conditions on rows that carry no published forecast: current is the raw chance through the lead-0 map."""
    out: dict = {}
    which = np.zeros(len(w), int)
    y = w["observed"].to_numpy(dtype=float)
    p = {"current": cc.candidate(w, {}, maps, which)}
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

    out["pooled"] = block(np.ones(len(w), bool))
    out["by_company"] = {c: block((w["company"] == c).to_numpy()) for c in sorted(w["company"].unique())}
    out["days_with_rows"] = int(w["day"].nunique())
    iso = pd.to_datetime(w["day"]).dt.isocalendar()["week"].astype(int).to_numpy()
    out["spill_rows_by_iso_week"] = {int(k): int(v) for k, v in pd.Series(y).groupby(iso).sum().items()}
    out["overflows"] = int(w["overflow_id"].nunique())
    out["overflows_with_a_spill"] = int(w.loc[w["observed"] > 0, "overflow_id"].nunique())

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
    ap.add_argument("--events", required=True)
    ap.add_argument("--zip", required=True)
    ap.add_argument("--rain", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    leadcal = next(iter(score.MAP_FILES))
    inputs = {"offsets_sha256": sha256(score.OFFSETS), "spill_model_sha256": sha256(lsb.PROD),
              "lead_calibration_sha256": sha256(leadcal), "zip_sept_sha256": sha256(a.zip),
              "annual_returns_sha256": sha256(lsb.AR)}
    for k, want in [("offsets_sha256", score.OFFSETS_SHA), ("spill_model_sha256", lsb.PROD_SHA),
                    ("lead_calibration_sha256", score.MAP_FILES[leadcal]), ("zip_sept_sha256", ZIP_SEPT_SHA)]:
        if inputs[k] != want:
            raise SystemExit(f"{k} is not the stated file")
    offs = score.load_offsets()
    ids = set(offs["C1_own"])

    ev = []
    for c in fit.COMPANIES:
        f = Path(a.events) / f"ea_events_{c.lower().replace(' ', '_')}.parquet"
        inputs[f.name] = sha256(f)
        ev.append(pd.read_parquet(f).assign(company=c))
    ev = pd.concat(ev, ignore_index=True)
    ev = ev[ev["site_id"].notna()]
    events_info = {"events": len(ev), "first_start": str(ev["event_start"].min()),
                   "last_start": str(ev["event_start"].max()),
                   "last_start_by_company": {c: str(g["event_start"].max()) for c, g in ev.groupby("company")}}
    labels = spill_days(ev)

    ar = pd.read_parquet(lsb.AR)
    sites = fit.fit_sites(ar)
    sites = sites[sites["site_id"].isin(ids)].reset_index(drop=True)
    log.info("overflows %d of %d with offsets", len(sites), len(ids))
    rain, rain_info = load_rain(sites, Path(a.rain))
    daily = daily_rain_features(rain)
    del rain
    rows, dropped = september_rows(sites, daily, labels)
    del daily
    prod = SpillModel.load(lsb.PROD)
    rows["p"] = prod.predict_pooled(rows)
    layer2 = float(np.abs(prod.predict(rows) - rows["p"]).max())
    log.info("rows %d (dropped %d), spill-days %d, expected %.1f", len(rows), dropped, int(rows["y"].sum()),
             rows["p"].sum())

    w = pd.DataFrame({"overflow_id": rows["site_id"].astype(str), "company": rows["company"],
                      "day": rows["day"].dt.strftime("%Y-%m-%d"), "lead": 0,
                      "forecast_raw": rows["p"].astype(float), "observed": rows["y"].astype(float)})
    maps = [json.loads(leadcal.read_text())]
    out = {"read": "Read 2, September part (Amendment 1)", "inputs": inputs, "events": events_info,
           "rain": rain_info, "sites": len(sites), "rows": len(w), "rows_dropped_no_rain": dropped,
           "layer2_max_abs_change_on_these_rows": layer2, "expected_spills_layer1": float(rows["p"].sum())}
    out |= run(w, maps, offs)
    out["run_seconds"] = round(time.time() - t0)
    Path(a.out).write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps({k: out[k] for k in ("rows", "rows_dropped_no_rain", "verdict", "verdicts")}, indent=1))
    print(json.dumps({k: out["pooled"][k] for k in out["pooled"] if "C1" in k or k in
                      ("rows", "spills", "brier_current")}, indent=1, default=str))


if __name__ == "__main__":
    main()
