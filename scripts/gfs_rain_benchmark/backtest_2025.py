"""GFS against Open-Meteo forecast rain in a frozen-model backtest on 2025 (docs/GFS-RAIN-BACKTEST-2025.md), run once.

Builds the rows and features exactly as scripts/verify_leads.py does for 2025, with a GFS arm beside the archived
Open-Meteo lead forecasts. Needs, in a scratch DIPCAST_ROOT: data/processed (EA start/stop files, annual returns,
spill_model_holdout_2025.pkl) and data/cache/rain{,_nine} (archive and leads files); --gfs is the folder of
fetch_gfs_uk.py boxes (00z cycles, hours 1-120). Writes rows.parquet and result.json to --out.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
if Path(os.environ.get("DIPCAST_ROOT", REPO)).resolve() == REPO:
    sys.exit("Set DIPCAST_ROOT to a scratch folder first (AGENTS.md).")
sys.path.insert(0, str(REPO / "src"))

from scipy.stats import pearsonr  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from dipcast import config  # noqa: E402
from dipcast.model.features import ALL_FEATURES, build_site_days, daily_rain_features, spill_days  # noqa: E402
from dipcast.model.spill_model import SpillModel  # noqa: E402
from dipcast.model.training import NINE, RAIN_DIRS, load_events, load_rain, site_years  # noqa: E402
from dipcast.ingest.rainfall import grid_cell  # noqa: E402

YEAR = 2025
LEADS = [0, 1, 2, 3, 4]
SEED = 20261216
MARGIN = 0.05
KEY = ["cell_lat", "cell_lon", "day"]


def load_leads() -> pd.DataFrame:
    files = sorted(f for d in RAIN_DIRS for f in (config.CACHE / d).glob(f"leads_*_{YEAR}.parquet"))
    return pd.concat((pd.read_parquet(f) for f in files), ignore_index=True)


def gfs_hourly(gfs: Path, cells: list, lead: int) -> pd.DataFrame:
    """Hourly GFS rain per cell for every UTC day of YEAR at `lead`: the 00z run of the day `lead` days before,
    each hour labelled by its end (as Open-Meteo's hourly precipitation is)."""
    d0 = np.load(next(gfs.glob("*.npz")))
    lat, lon = d0["lat"], d0["lon"]
    cl = np.array([c[0] for c in cells]); cn = np.array([c[1] for c in cells])
    fy = (lat[0] - cl) / 0.25; fx = (cn - lon[0]) / 0.25
    y0 = np.floor(fy).astype(int); x0 = np.floor(fx).astype(int); wy = fy - y0; wx = fx - x0
    frames = []
    for day in pd.date_range(f"{YEAR - 1}-12-01", f"{YEAR}-12-31", freq="D"):
        run = day - pd.Timedelta(days=lead)
        p = gfs / f"{run:%Y%m%d}00.npz"
        if not p.exists():
            continue
        d = np.load(p)
        hours = list(d["hours"])
        acc = d["acc"].astype("float64")
        g = ((1 - wy) * (1 - wx) * acc[:, y0, x0] + (1 - wy) * wx * acc[:, y0, x0 + 1]
             + wy * (1 - wx) * acc[:, y0 + 1, x0] + wy * wx * acc[:, y0 + 1, x0 + 1])
        bad = set(d["missing"].tolist())
        lo, hi = 24 * lead, 24 * lead + 23          # hour ends on `day`, 00:00 to 23:00
        for f in range(max(lo, 1), hi + 1):
            if f in bad or (f - 1 in bad and f > 1):
                v = np.full(len(cells), np.nan)
            else:
                v = g[hours.index(f)] - (g[hours.index(f - 1)] if f > 1 else 0.0)
            frames.append(pd.DataFrame({"cell_lat": cl, "cell_lon": cn,
                                        "time": run + pd.Timedelta(hours=f), "precip_mm": np.clip(v, 0, None)}))
    h = pd.concat(frames, ignore_index=True)
    h["time"] = h["time"].dt.tz_localize("UTC")
    return h


def chain_hourly(chain: Path, cells: list, start: str, end: str) -> pd.DataFrame:
    """Hourly 'as it happened' GFS rain per cell from the short-range chain: hours f001-f006 of each 00z, 06z, 12z
    and 18z run, labelled by hour end (amendment 1). Missing records give NaN hours."""
    d0 = np.load(next(chain.glob("*.npz")))
    lat, lon = d0["lat"], d0["lon"]
    cl = np.array([c[0] for c in cells]); cn = np.array([c[1] for c in cells])
    fy = (lat[0] - cl) / 0.25; fx = (cn - lon[0]) / 0.25
    y0 = np.floor(fy).astype(int); x0 = np.floor(fx).astype(int); wy = fy - y0; wx = fx - x0
    times, vals = [], []
    for t0 in pd.date_range(start, end, freq="6h"):
        p = chain / f"{t0:%Y%m%d%H}.npz"
        if not p.exists():
            v = np.full((6, len(cells)), np.nan)
        else:
            d = np.load(p)
            acc = d["acc"].astype("float64")
            g = ((1 - wy) * (1 - wx) * acc[:, y0, x0] + (1 - wy) * wx * acc[:, y0, x0 + 1]
                 + wy * (1 - wx) * acc[:, y0 + 1, x0] + wy * wx * acc[:, y0 + 1, x0 + 1])
            v = np.clip(np.diff(np.vstack([np.zeros(len(cells)), g]), axis=0), 0, None)
            for f in d["missing"].tolist():
                v[f - 1] = np.nan
                if f < 6:
                    v[f] = np.nan
        for i in range(6):
            times.append(t0 + pd.Timedelta(hours=i + 1)); vals.append(v[i])
    arr = np.array(vals)
    h = pd.DataFrame({"cell_lat": np.tile(cl, len(times)), "cell_lon": np.tile(cn, len(times)),
                      "time": np.repeat(pd.DatetimeIndex(times).tz_localize("UTC"), len(cells)),
                      "precip_mm": arr.reshape(-1)})
    return h


def with_lead(base: pd.DataFrame, daily_lead: dict, k: int) -> pd.DataFrame:
    """scripts/verify_leads.py's with_lead, unchanged."""
    df = base.copy()
    same = daily_lead[k][KEY + ["rain_d", "max1h_d", "max3h_d", "max6h_d"]]
    df = df.drop(columns=["rain_d", "max1h_d", "max3h_d", "max6h_d"]).merge(same, on=KEY, how="left")
    for shift, col in ((1, "rain_d1"), (2, "rain_d2")):
        src = daily_lead[max(k - shift, 0)][KEY + ["rain_d"]].copy()
        src["day"] = src["day"] + pd.Timedelta(days=shift)
        df = df.drop(columns=[col]).merge(src.rename(columns={"rain_d": col}), on=KEY, how="left")
    df["rain_3d"] = df["rain_d"].fillna(0) + df["rain_d1"].fillna(0) + df["rain_d2"].fillna(0)
    return df


def predict(model, df):
    return model.predict(df.astype({f: np.float32 for f in ALL_FEATURES}).fillna({f: 0.0 for f in ALL_FEATURES}))


def boot(day, y, a, b, n=2000):
    u, inv = np.unique(day, return_inverse=True)
    sa = np.bincount(inv, (a - y) ** 2, len(u)); sb = np.bincount(inv, (b - y) ** 2, len(u))
    cnt = np.bincount(inv, None, len(u))
    rng = np.random.default_rng(SEED)
    d = []
    for _ in range(n):
        w = np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u))
        d.append((w @ sa - w @ sb) / (w @ cnt))
    return [float(np.quantile(d, 0.025)), float(np.quantile(d, 0.975))]


def block(r, a, b):
    y = r["y"].to_numpy(); pa = r[a].to_numpy(); pb = r[b].to_numpy()
    ba, bb = float(np.mean((pa - y) ** 2)), float(np.mean((pb - y) ** 2))
    ci = boot(r["day"].to_numpy(), y, pa, pb)
    return {"n": len(r), "days": int(r["day"].nunique()), "base_rate": float(y.mean()), f"brier_{a}": ba,
            f"brier_{b}": bb, "diff": ba - bb, "ci95": ci, "margin": MARGIN * bb, "no_worse": bool(ci[1] <= MARGIN * bb),
            f"auc_{a}": float(roc_auc_score(y, pa)), f"auc_{b}": float(roc_auc_score(y, pb))}


def cross_iso(r, col):
    odd = (r["day"].dt.month % 2).to_numpy()
    out = np.full(len(r), np.nan)
    for k in LEADS:
        for fold in (0, 1):
            tr = (r["lead"].to_numpy() == k) & (odd != fold)
            te = (r["lead"].to_numpy() == k) & (odd == fold)
            iso = IsotonicRegression(y_min=0.001, y_max=0.99, out_of_bounds="clip").fit(r.loc[tr, col], r.loc[tr, "y"])
            out[te] = iso.predict(r.loc[te, col])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gfs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dry", action="store_true", help="build rows and rain only; no score")
    ap.add_argument("--chain", type=Path, help="GFS chain boxes, for amendment 1's arm GR")
    ap.add_argument("--refit-model", type=Path, help="the spill model refitted on GFS chain rain (arm GR)")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    model = SpillModel.load(config.PROCESSED / "spill_model_holdout_2025.pkl")
    assert model.trained_on.startswith("United Utilities 2023-2024"), model.trained_on
    ev = load_events(NINE)
    ar = pd.read_parquet(config.PROCESSED / "annual_returns.parquet")
    all_labels = spill_days(ev)
    labels = all_labels[all_labels.day.dt.year == YEAR]
    leads = load_leads()
    cells = sorted(map(tuple, leads[["cell_lat", "cell_lon"]].drop_duplicates().to_numpy()))
    era = load_rain(set(cells), tags=(str(YEAR - 1), str(YEAR)), start=f"{YEAR - 1}-12-01")
    daily_era = daily_rain_features(era)
    daily_om = {k: daily_rain_features(leads[leads.lead == k].drop(columns="lead")) for k in LEADS}
    daily_g = {k: daily_rain_features(gfs_hourly(a.gfs, cells, k)) for k in LEADS}

    sites, _ = site_years(ar, ev, NINE, YEAR)
    cset = set(cells)
    sites = sites[[c in cset for c in zip(*grid_cell(sites["lat"].to_numpy(), sites["lon"].to_numpy()), strict=True)]]
    days = pd.date_range(f"{YEAR}-01-01", f"{YEAR}-12-31", freq="D", tz="UTC")
    base = build_site_days(sites, daily_era, days, labels)
    base = base[base["rain_d"].notna()].copy()
    covered, _ = site_years(ar, ev, NINE, YEAR - 1)
    n_days = 366 if (YEAR - 1) % 4 == 0 else 365
    spilled = all_labels[all_labels.day.dt.year == YEAR - 1].groupby("site_id").size()
    covered["rate"] = covered["site_id"].map(spilled).fillna(0) / n_days
    comp = dict(zip(sites["site_id"], sites["company"], strict=True))
    base["company"] = base["site_id"].map(comp)
    rate = base["site_id"].map(dict(zip(covered["site_id"], covered["rate"], strict=True)))
    base["p_clim"] = rate.fillna(base["company"].map(covered.groupby("company")["rate"].mean())).to_numpy()
    base["p_era"] = predict(model, base)

    gr = None
    if a.chain and a.refit_model:
        gr = SpillModel.load(a.refit_model)
        daily_chain = daily_rain_features(chain_hourly(a.chain, cells, f"{YEAR - 1}-12-01", f"{YEAR}-12-31 18:00"))
        base_c = build_site_days(sites, daily_chain, days)
        base_c = base[["site_id", "day"]].merge(base_c, on=["site_id", "day"], how="left")
        base_c.index = base.index
    rows = []
    rain = {}
    for k in LEADS:
        o = with_lead(base, daily_om, k)
        g = with_lead(base, daily_g, k)
        ok = (o["rain_d"].notna() & o["rain_d1"].notna() & o["rain_d2"].notna()
              & g["rain_d"].notna() & g["rain_d1"].notna() & g["rain_d2"].notna()).to_numpy()
        if gr is not None:
            c = with_lead(base_c, daily_g, k)
            ok = ok & (c["rain_7d"].notna() & c["rain_30d"].notna()).to_numpy()
        r = base.loc[ok, ["site_id", "company", "day", "y", "p_clim", "p_era", "rain_d"]].copy()
        r["lead"] = k
        r["p_om"] = predict(model, o)[ok]
        r["p_gfs"] = predict(model, g)[ok]
        r["rain_om"] = o["rain_d"].to_numpy()[ok]
        r["rain_gfs"] = g["rain_d"].to_numpy()[ok]
        if gr is not None:
            r["p_gr"] = predict(gr, c)[ok]
        rows.append(r)
    r = pd.concat(rows, ignore_index=True)
    print("rows by lead:", r.groupby("lead").size().to_dict(), "sites", r["site_id"].nunique(), flush=True)
    # daily rain against reanalysis, one row per cell-day
    for k in LEADS:
        q = daily_era[KEY + ["rain_d"]].merge(daily_om[k][KEY + ["rain_d"]], on=KEY, suffixes=("", "_om")) \
            .merge(daily_g[k][KEY + ["rain_d"]].rename(columns={"rain_d": "rain_d_gfs"}), on=KEY)
        q = q[q["day"].dt.year == YEAR].dropna()
        rain[k] = {"cell_days": len(q),
                   **{f"{s}_{m}": v for s in ("om", "gfs") for m, v in (
                       ("mae", float(np.abs(q[f"rain_d_{s}"] - q["rain_d"]).mean())),
                       ("bias", float((q[f"rain_d_{s}"] - q["rain_d"]).mean())),
                       ("corr", float(pearsonr(q[f"rain_d_{s}"], q["rain_d"]).statistic)))}}
    print(json.dumps(rain), flush=True)
    if a.dry:
        return
    r["om_iso"] = cross_iso(r, "p_om")
    r["gfs_iso"] = cross_iso(r, "p_gfs")
    r.to_parquet(a.out / "rows.parquet")
    adv = r[r["lead"] >= 1]
    res = {"plan": "docs/GFS-RAIN-BACKTEST-2025.md", "label": "development (frozen model, year not used to fit it)",
           "model": model.trained_on, "rows": len(r), "overflows": int(r["site_id"].nunique()),
           "primary": block(adv, "p_gfs", "p_om"), "secondary": {"rain_vs_reanalysis": rain}}
    s = res["secondary"]
    s["by_lead"] = {int(k): block(g, "p_gfs", "p_om") for k, g in r.groupby("lead")}
    s["recalibrated_advance"] = block(adv, "gfs_iso", "om_iso")
    yv = adv["y"].to_numpy()
    cb = float(np.mean((adv["p_clim"].to_numpy() - yv) ** 2))
    s["climatology_brier_advance"] = cb
    s["skill_vs_climatology_advance"] = {c: 1 - float(np.mean((adv[c].to_numpy() - yv) ** 2)) / cb
                                         for c in ("p_om", "p_gfs", "om_iso", "gfs_iso", "p_era")}
    uu = adv["company"] == "United Utilities"
    s["united_utilities_advance"] = block(adv[uu], "p_gfs", "p_om")
    s["other_eight_advance"] = block(adv[~uu], "p_gfs", "p_om")
    season = adv["day"].dt.month.map({12: "DJF", 1: "DJF", 2: "DJF", 3: "MAM", 4: "MAM", 5: "MAM", 6: "JJA", 7: "JJA",
                                      8: "JJA", 9: "SON", 10: "SON", 11: "SON"})
    s["by_season_advance"] = {k: block(g, "p_gfs", "p_om") for k, g in adv.groupby(season)}
    s["by_company_advance"] = {c: {"n": len(g), "brier_om": float(np.mean((g["p_om"] - g["y"]) ** 2)),
                                   "brier_gfs": float(np.mean((g["p_gfs"] - g["y"]) ** 2))}
                               for c, g in adv.groupby("company")}
    if gr is not None:
        res["amendment_1"] = {"refit_model": gr.trained_on, "GR_vs_O_advance": block(adv, "p_gr", "p_om"),
                              "GR_vs_G_advance": block(adv, "p_gr", "p_gfs"),
                              "by_lead_GR_vs_O": {int(k): block(g, "p_gr", "p_om") for k, g in r.groupby("lead")},
                              "skill_vs_climatology_advance": 1 - float(np.mean((adv["p_gr"].to_numpy() - yv) ** 2)) / cb,
                              "united_utilities_advance": block(adv[uu], "p_gr", "p_om"),
                              "other_eight_advance": block(adv[~uu], "p_gr", "p_om")}
    (a.out / "result.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps(res["primary"], indent=2))


if __name__ == "__main__":
    main()
