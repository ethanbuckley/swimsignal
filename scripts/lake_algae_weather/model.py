"""ALGAE-WEATHER (docs/LAKE-ALGAE-WEATHER-2026-12.md): does the last week's weather tell you when the EA sampler will
see algae at a lake bathing water, beyond the month, the lake's own rate and the last check?

    model.py weather --era5 DIR --out OUT     outcome-blind: daily weather at each site's ERA5-Land point
    model.py dev     --out OUT --checks F     fit seasons only, leave one season out; reports, changes nothing
    model.py freeze  --out OUT --checks F     fits on 2020-2024, writes docs/lake-algae-weather/frozen.json
    model.py read    --out OUT --checks F     2025-2026, once; refuses if docs/lake-algae-weather/read.json exists

No network. No dipcast module is imported. Nothing is written outside OUT and docs/lake-algae-weather/.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "lake_algae_sat_eval"))
sys.path.insert(0, str(HERE.parent / "era5land"))
import era5land_core as core  # noqa: E402
import protocol as pr  # noqa: E402

DOCS = REPO / "docs" / "lake-algae-weather"
FROZEN, READ, DEV = DOCS / "frozen.json", DOCS / "read.json", DOCS / "dev.json"
SITES_JSON = REPO / "data" / "raw" / "bathing_waters_inland.json"
CHECKS_SHA = "f036b6ebf62e29a2569a9c6334f2305d1bed20068296b44322f29783e9a70413"   # #377's checks.parquet
FIT_SEASONS = (2020, 2021, 2022, 2023, 2024)
READ_SEASONS = (2025, 2026)
WINDOW_DAYS = 7
MIN_HOURS = 20
SEED, DRAWS = 20261207, 2000
MONTHS = (5, 6, 7, 8, 9)
LAST = ("0", "1", "2", "3", "none")
WEATHER = ("tmax", "wind", "sun")
MODELS = {
    "R1": ("month", "own"),
    "R2": ("month", "own", "last"),
    "W1": ("month", "own", "weather"),
    "W": ("month", "own", "last", "weather"),
}


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------ weather, outcome-blind
def _read_vars(blob: bytes) -> dict:
    """{name: (times, lat, lon, array(time, lat, lon))} for t2m, u10, v10, ssrd in one NetCDF4 file or a zip of them."""
    import h5py
    out = {}
    bufs = []
    if blob[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            bufs = [z.read(n) for n in z.namelist() if n.endswith(".nc")]
    else:
        bufs = [blob]
    for b in bufs:
        with h5py.File(io.BytesIO(b), "r") as f:
            tname = "valid_time" if "valid_time" in f else "time"
            times = core.decode_times(f[tname][...], core._attr(f[tname].attrs, "units") or "")
            lat = np.asarray(f["latitude"][...], dtype=float)
            lon = np.asarray(f["longitude"][...], dtype=float)
            for v in ("t2m", "u10", "v10", "ssrd"):
                if v not in f:
                    continue
                ds = f[v]
                dims = [core._dim_role(ds.dims[k][0].name) if len(ds.dims[k]) else f"axis{k}"
                        for k in range(ds.ndim)]
                x = core._unpack(ds[...], {k: ds.attrs[k] for k in core._PACKING if k in ds.attrs})
                out[v] = (times, lat, lon, core._arrange(x, dims))
    return out


def weather(era5: Path, out: Path) -> None:
    sites = pr.lake_sites(SITES_JSON)
    files = sorted((era5 / "raw").glob("era5land_wx_*.nc"))
    if len(files) != 42:
        raise SystemExit(f"{len(files)} monthly files, expected 42")
    hourly: dict[str, list[pd.DataFrame]] = {}
    cells = None
    for fpath in files:
        v = _read_vars(fpath.read_bytes())
        if set(v) != {"t2m", "u10", "v10", "ssrd"}:
            raise SystemExit(f"{fpath.name}: variables {sorted(v)}")
        times, lat, lon, t2m = v["t2m"]
        if cells is None:
            valid = np.isfinite(t2m).all(axis=0) & np.isfinite(v["ssrd"][3]).all(axis=0)
            want = [(float(core.snap(r.lat)), float(core.snap(r.lon))) for r in sites.itertuples()]
            cells = core.map_cells(want, lat, lon, valid)
            cells.insert(0, "wqa_point", sites["wqa_point"].to_numpy())
            if (cells["how"] == "none").any() or (cells["how"] == "outside area").any():
                raise SystemExit(f"site with no ERA5-Land point:\n{cells}")
        for c in cells.itertuples():
            i, j = int(c.i), int(c.j)
            ws = np.hypot(v["u10"][3][:, i, j], v["v10"][3][:, i, j])
            hourly.setdefault(c.wqa_point, []).append(pd.DataFrame({
                "time": times, "t2m_c": t2m[:, i, j] - 273.15, "wind_ms": ws,
                "ssrd_jm2": v["ssrd"][3][:, i, j]}))
    rows = []
    for wp, parts in hourly.items():
        h = pd.concat(parts).drop_duplicates("time").sort_values("time").set_index("time")
        day = h.index.floor("D")
        g = h.groupby(day)
        d = pd.DataFrame({"tmax": g["t2m_c"].max(), "wind": g["wind_ms"].mean(),
                          "hours": g["t2m_c"].count()})
        # ssrd runs from 00 UTC; the value at 00 UTC is the total of the 24 hours ending then (ERA5-Land docs).
        midnight = h.loc[h.index.hour == 0, "ssrd_jm2"]
        d["sun"] = pd.Series(midnight.to_numpy() / 1e6, index=midnight.index - pd.Timedelta(days=1))
        d.loc[d["hours"] < MIN_HOURS, ["tmax", "wind"]] = np.nan
        d = d.reset_index(names="day_utc").assign(wqa_point=wp)
        rows.append(d)
    w = pd.concat(rows, ignore_index=True)
    w["day_utc"] = w["day_utc"].dt.tz_convert(None).dt.date.astype(str)
    out.mkdir(parents=True, exist_ok=True)
    w.to_parquet(out / "weather.parquet", index=False)
    cells.to_csv(out / "cells.csv", index=False)
    (out / "weather.sha256").write_text(sha(out / "weather.parquet") + "\n")
    print(cells.to_string(index=False))
    print(f"weather.parquet {len(w)} site-days, sha256 {sha(out / 'weather.parquet')}")


# ------------------------------------------------------------------ rows
LEVELS = {"No material present": 0, "Trace present - 1 or 2 items": 1, "Some at intervals - 3 to 6 items": 2,
          "Sufficient to be objectionable >6 items": 3}


def rows(checks_path: Path, out: Path) -> pd.DataFrame:
    if sha(checks_path) != CHECKS_SHA:
        raise SystemExit("checks.parquet is not #377's file")
    sites = pr.lake_sites(SITES_JSON)
    c = pd.read_parquet(checks_path)
    c = c[c["result"].isin(LEVELS)].copy()
    c["level"] = c["result"].map(LEVELS)
    c["date"] = c["sample_time"].dt.date
    c["season"] = c["sample_time"].dt.year
    c["month"] = c["sample_time"].dt.month
    c = c[c["month"].isin(MONTHS) & c["season"].between(2020, 2026)]
    c = c.merge(sites[["wqa_point", "water_body"]], on="wqa_point", how="inner")
    c = c.sort_values(["wqa_point", "sample_time"]).reset_index(drop=True)
    prev = c.groupby(["wqa_point", "season"])["level"].shift(1)
    c["last"] = prev.map(lambda x: "none" if pd.isna(x) else str(int(x)))
    c["y"] = (c["level"] >= 1).astype(int)
    w = pd.read_parquet(out / "weather.parquet").set_index(["wqa_point", "day_utc"])
    feats = {k: [] for k in WEATHER}
    for r in c.itertuples():
        days = [str(r.date - pd.Timedelta(days=k).to_pytimedelta()) for k in range(1, WINDOW_DAYS + 1)]
        sub = w.reindex([(r.wqa_point, d) for d in days])
        for k in WEATHER:
            x = sub[k].to_numpy(dtype=float)
            feats[k].append(float(x.mean()) if np.isfinite(x).all() else np.nan)
    for k in WEATHER:
        c[k] = feats[k]
    return c


def own_rates(fit: pd.DataFrame) -> dict:
    g = fit.groupby("wqa_point")["y"].agg(["sum", "count"])
    return {wp: float((s + 1) / (n + 2)) for wp, (s, n) in g.iterrows()}


def design(df: pd.DataFrame, parts: tuple, rates: dict, pooled: float) -> tuple[np.ndarray, list[str]]:
    cols, names = [], []
    if "month" in parts:
        for m in MONTHS:
            cols.append((df["month"] == m).astype(float).to_numpy())
            names.append(f"month_{m}")
    if "own" in parts:
        p = df["wqa_point"].map(rates).fillna(pooled).to_numpy(dtype=float)
        cols.append(np.log(p / (1 - p)))
        names.append("own_rate_logit")
    if "last" in parts:
        for k in LAST:
            cols.append((df["last"] == k).astype(float).to_numpy())
            names.append(f"last_{k}")
    if "weather" in parts:
        for k in WEATHER:
            cols.append(df[k].to_numpy(dtype=float))
            names.append(k)
    return np.column_stack(cols), names


def fit_one(df: pd.DataFrame, parts: tuple, rates: dict, pooled: float) -> dict:
    from sklearn.linear_model import LogisticRegression
    X, names = design(df, parts, rates, pooled)
    mu, sd = X.mean(axis=0), X.std(axis=0)
    sd[sd == 0] = 1.0
    m = LogisticRegression(C=1.0, solver="lbfgs", max_iter=2000).fit((X - mu) / sd, df["y"].to_numpy())
    return {"parts": list(parts), "names": names, "mean": mu.tolist(), "scale": sd.tolist(),
            "coef": m.coef_[0].tolist(), "intercept": float(m.intercept_[0])}


def predict(spec: dict, df: pd.DataFrame, rates: dict, pooled: float) -> np.ndarray:
    X, names = design(df, tuple(spec["parts"]), rates, pooled)
    if names != spec["names"]:
        raise SystemExit("design columns differ from the frozen spec")
    z = ((X - np.array(spec["mean"])) / np.array(spec["scale"])) @ np.array(spec["coef"]) + spec["intercept"]
    return 1 / (1 + np.exp(-z))


def brier(p, y) -> float:
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def auc(p, y) -> float | None:
    from sklearn.metrics import roc_auc_score
    y = np.asarray(y)
    return float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else None


def usable(df: pd.DataFrame) -> pd.DataFrame:
    return df[np.isfinite(df[list(WEATHER)]).all(axis=1)].reset_index(drop=True)


# ------------------------------------------------------------------ development: fit seasons only
def dev(out: Path, checks: Path) -> None:
    allr = rows(checks, out)
    fit = usable(allr[allr["season"].isin(FIT_SEASONS)])
    preds = {k: np.full(len(fit), np.nan) for k in MODELS}
    for s in FIT_SEASONS:
        tr, te = fit[fit["season"] != s], fit["season"] == s
        if te.sum() == 0:
            continue
        rates, pooled = own_rates(tr), float(tr["y"].mean())
        for k, parts in MODELS.items():
            preds[k][te.to_numpy()] = predict(fit_one(tr, parts, rates, pooled), fit[te], rates, pooled)
    y = fit["y"].to_numpy()
    res = {"rows": len(fit), "events": int(y.sum()), "by_season": fit.groupby("season")["y"].agg(["sum", "count"])
           .reset_index().to_dict("records"),
           "loso_brier": {k: brier(v, y) for k, v in preds.items()},
           "loso_auc": {k: auc(v, y) for k, v in preds.items()},
           "loso_gain_W_vs_R2": brier(preds["R2"], y) - brier(preds["W"], y),
           "loso_gain_W1_vs_R1": brier(preds["R1"], y) - brier(preds["W1"], y),
           "note": "Development, fit seasons only, leave one season out. Changes nothing (statement)."}
    DEV.write_text(json.dumps(res, indent=1, default=int) + "\n")
    print(json.dumps(res, indent=1, default=int))


# ------------------------------------------------------------------ freeze
def freeze(out: Path, checks: Path) -> None:
    if FROZEN.exists():
        raise SystemExit("frozen.json exists")
    allr = rows(checks, out)
    fit = usable(allr[allr["season"].isin(FIT_SEASONS)])
    rates, pooled = own_rates(fit), float(fit["y"].mean())
    fit_bytes = fit[["wqa_point", "sample_time", "y", "last", *WEATHER]].to_csv(index=False).encode()
    spec = {"project": "ALGAE-WEATHER", "fit_seasons": list(FIT_SEASONS), "read_seasons": list(READ_SEASONS),
            "window_days": WINDOW_DAYS, "rows": len(fit), "events": int(fit["y"].sum()),
            "dropped_no_weather": int(allr["season"].isin(FIT_SEASONS).sum() - len(fit)),
            "pooled_rate": pooled, "B": 0.02 * pooled * (1 - pooled), "own_rates": rates,
            "checks_sha256": CHECKS_SHA, "weather_sha256": sha(out / "weather.parquet"),
            "fit_rows_sha256": hashlib.sha256(fit_bytes).hexdigest(),
            "models": {k: fit_one(fit, parts, rates, pooled) for k, parts in MODELS.items()}}
    FROZEN.write_text(json.dumps(spec, indent=1) + "\n")
    print(f"frozen.json sha256 {sha(FROZEN)}")
    print(json.dumps({k: dict(zip(v["names"], np.round(v["coef"], 3).tolist())) for k, v in spec["models"].items()},
                     indent=1))


# ------------------------------------------------------------------ the read, once
def boot(df: pd.DataFrame, pa: np.ndarray, pb: np.ndarray, rng) -> np.ndarray:
    """Brier(a) - Brier(b) over draws that resample whole water bodies."""
    y = df["y"].to_numpy()
    wbs = sorted(df["water_body"].unique())
    idx = {w: np.flatnonzero(df["water_body"].to_numpy() == w) for w in wbs}
    out = np.empty(DRAWS)
    for d in range(DRAWS):
        pick = np.concatenate([idx[w] for w in rng.choice(wbs, size=len(wbs), replace=True)])
        out[d] = np.mean((pa[pick] - y[pick]) ** 2) - np.mean((pb[pick] - y[pick]) ** 2)
    return out


def read(out: Path, checks: Path) -> None:
    if READ.exists():
        raise SystemExit("read.json exists: the read is done once")
    spec = json.loads(FROZEN.read_text())
    if spec["weather_sha256"] != sha(out / "weather.parquet"):
        raise SystemExit("weather.parquet differs from the frozen hash")
    allr = rows(checks, out)
    fit = usable(allr[allr["season"].isin(FIT_SEASONS)])
    fit_bytes = fit[["wqa_point", "sample_time", "y", "last", *WEATHER]].to_csv(index=False).encode()
    if hashlib.sha256(fit_bytes).hexdigest() != spec["fit_rows_sha256"]:
        raise SystemExit("fit rows differ from the frozen hash")
    te_all = allr[allr["season"].isin(READ_SEASONS)]
    te = usable(te_all)
    y = te["y"].to_numpy()
    rates, pooled = spec["own_rates"], spec["pooled_rate"]
    p = {k: predict(v, te, rates, pooled) for k, v in spec["models"].items()}
    ev_wb = te.groupby("water_body")["y"].sum()
    enough = bool(y.sum() >= 120 and (ev_wb > 0).sum() >= 5)
    rng = np.random.default_rng(SEED)
    res = {"rows": len(te), "dropped_no_weather": int(len(te_all) - len(te)), "events": int(y.sum()),
           "water_bodies_with_event": int((ev_wb > 0).sum()), "enough": enough,
           "rate": float(y.mean()), "B": spec["B"],
           "brier": {k: brier(v, y) for k, v in p.items()}, "auc": {k: auc(v, y) for k, v in p.items()},
           "mean_pred": {k: float(v.mean()) for k, v in p.items()}}
    for a, b in (("R2", "W"), ("R1", "W1")):
        g = brier(p[a], y) - brier(p[b], y)
        bs = boot(te, p[a], p[b], rng)
        by_s = {int(s): brier(p[a][te["season"] == s], y[te["season"] == s])
                - brier(p[b][te["season"] == s], y[te["season"] == s]) for s in READ_SEASONS}
        by_wb = {w: brier(p[a][te["water_body"] == w], y[te["water_body"] == w])
                 - brier(p[b][te["water_body"] == w], y[te["water_body"] == w])
                 for w in sorted(te["water_body"].unique())}
        res[f"{b}_vs_{a}"] = {"gain": g, "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                              "by_season": by_s, "by_water_body": by_wb,
                              "calibration_ratio": float(p[b].mean() / y.mean())}
    m = res["W_vs_R2"]
    res["conditions"] = {
        "C1_gain_at_least_B_and_lower_end_above_0": bool(m["gain"] >= spec["B"] and m["ci95"][0] > 0),
        "C2_gain_above_0_in_each_read_season": bool(all(v > 0 for v in m["by_season"].values())),
        "C3_calibration_ratio_0.75_to_1.33": bool(0.75 <= m["calibration_ratio"] <= 1.33),
    }
    res["verdict"] = ("too few to judge" if not enough
                      else "passes" if all(res["conditions"].values()) else "fails as stated")
    res["frozen_sha256"] = sha(FROZEN)
    READ.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["weather", "dev", "freeze", "read"])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--era5", type=Path)
    ap.add_argument("--checks", type=Path)
    a = ap.parse_args(argv)
    DOCS.mkdir(parents=True, exist_ok=True)
    if a.cmd == "weather":
        weather(a.era5, a.out)
    else:
        {"dev": dev, "freeze": freeze, "read": read}[a.cmd](a.out, a.checks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
