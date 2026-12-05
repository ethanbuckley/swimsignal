"""C3: recorded spills at sea outfalls, split by whether the modelled current carried them to the beach
(docs/COASTAL-C3-CURRENTS-STATEMENT-2026-12.md). Fetch the currents, fit on 2024, freeze, score 2025 once.

    uv run python scripts/coastal_c1/currents.py fetch --out "$HOME/dipcast-scratch/coastal-c3-currents" --main <main checkout's data>
    uvx --with xarray --with netCDF4 python scripts/coastal_c1/currents_unpack.py "$HOME/dipcast-scratch/coastal-c3-currents"
    uv run python scripts/coastal_c1/currents.py features --out <same> --main <same>      # no outcome is read
    uv run python scripts/coastal_c1/currents.py fit --out <same> --rain "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain"
    uv run python scripts/coastal_c1/currents.py score --out <same> --rain <same> --sha <SHA-256>

`fetch` needs the Copernicus Marine login on this machine (~/.copernicusmarine). `features` writes arrive and miss
hours for every 2024 and 2025 sample from positions, events and currents alone. `score` checks the frozen file's hash,
refuses a second read, and writes docs/coastal-c3/result.json.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "coastal_baselines"))
import backtest as bt  # noqa: E402
import c1  # noqa: E402
import fit as c1fit  # noqa: E402
import spills  # noqa: E402

FROZEN = REPO / "data" / "research" / "coastal" / "c3_frozen.v1.json"
OUT = REPO / "docs" / "coastal-c3"
DATASET = "cmems_mod_nws_phy-cur_anfc_1.5km-2D_PT1H-i"
FIT_YEAR, TEST_YEAR = 2024, 2025
RANGE_KM, CELL_KM, ARRIVE_KM, WINDOW_H = 15.0, 3.0, 2.0, 72
BOX, MARGIN = 0.5, 0.06
SEED = 20261206


def km_xy(lat0: float, lon0: float, lat, lon):
    """East and north offsets in km from (lat0, lon0)."""
    return (np.asarray(lon) - lon0) * 111.2 * math.cos(math.radians(lat0)), (np.asarray(lat) - lat0) * 111.2


def outfalls(main: Path, sites: pd.DataFrame) -> pd.DataFrame:
    """Marine overflows within RANGE_KM of any sampling point."""
    ov = pd.read_parquet(main / "processed" / "overflows.parquet", columns=["site_id", "lat", "lon", "snap_confidence"])
    ov = ov[(ov["snap_confidence"] == "marine") & ov["lat"].notna() & ov["lon"].notna()].reset_index(drop=True)
    keep = np.zeros(len(ov), bool)
    for s in sites.itertuples():
        x, y = km_xy(s.lat, s.lon, ov["lat"], ov["lon"])
        keep |= np.hypot(x, y) <= RANGE_KM
    ov = ov[keep].rename(columns={"site_id": "overflow"}).reset_index(drop=True)
    ov["box_lat"], ov["box_lon"] = np.floor(ov["lat"] / BOX) * BOX, np.floor(ov["lon"] / BOX) * BOX
    return ov


def box_file(out: Path, a: float, b: float, year: int) -> Path:
    return out / f"cur_{a:.1f}_{b:.1f}_{year}.nc"


def do_fetch(a) -> int:
    sites = pd.read_csv(c1fit.SITES)
    ov = outfalls(a.main, sites)
    a.out.mkdir(parents=True, exist_ok=True)
    boxes = sorted(set(zip(ov["box_lat"], ov["box_lon"])))
    done = 0
    for la, lo in boxes:
        for year in (FIT_YEAR, TEST_YEAR):
            f = box_file(a.out, la, lo, year)
            if f.exists():
                continue
            cmd = ["uvx", "copernicusmarine", "subset", "--dataset-id", DATASET, "--variable", "uo", "--variable", "vo",
                   "--minimum-latitude", f"{la - MARGIN:.3f}", "--maximum-latitude", f"{la + BOX + MARGIN:.3f}",
                   "--minimum-longitude", f"{lo - MARGIN:.3f}", "--maximum-longitude", f"{lo + BOX + MARGIN:.3f}",
                   "--start-datetime", f"{year}-04-27T00:00:00", "--end-datetime", f"{year}-10-01T00:00:00",
                   "--output-directory", str(a.out), "--output-filename", f.name]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if not f.exists():
                print(f"{f.name}: failed\n{(r.stdout + r.stderr)[-400:]}", file=sys.stderr)
                return 1
            done += 1
    print(json.dumps({"boxes": len(boxes), "files_fetched": done, "outfalls": int(len(ov))}))
    return 0


# ------------------------------------------------------------------ arrive and miss hours (no outcome is read)
def cell_series(out: Path, ov: pd.DataFrame, year: int) -> tuple[dict, pd.DatetimeIndex, dict]:
    """Each outfall's hourly (east, north) current in km/h at its nearest wet cell within CELL_KM, for one season."""
    series, hours, dry = {}, None, 0
    for (la, lo), g in ov.groupby(["box_lat", "box_lon"]):
        ds = np.load(box_file(out, la, lo, year).with_suffix(".npz"))     # currents_unpack.py wrote it from the .nc
        u, v = ds["uo"], ds["vo"]                                            # time, lat, lon
        t = pd.DatetimeIndex(ds["time"]).tz_localize("UTC")
        hours = t if hours is None else hours
        if not t.equals(hours):
            raise SystemExit(f"{box_file(out, la, lo, year).name}: its hours differ from the first box's")
        wet = np.isfinite(u).mean(axis=0) > 0.99
        glat, glon = np.meshgrid(ds["latitude"], ds["longitude"], indexing="ij")
        for o in g.itertuples():
            x, y = km_xy(o.lat, o.lon, glat, glon)
            d = np.where(wet, np.hypot(x, y), np.inf)
            i, j = np.unravel_index(np.argmin(d), d.shape)
            if d[i, j] > CELL_KM:
                dry += 1
                continue
            series[o.overflow] = (np.nan_to_num(u[:, i, j]) * 3.6, np.nan_to_num(v[:, i, j]) * 3.6)
    return series, hours, {"outfalls": int(len(ov)), "no_wet_cell": dry}


def spilling(ev: pd.DataFrame, hours: pd.DatetimeIndex) -> dict[str, np.ndarray]:
    """Each overflow's share of every hour spent spilling."""
    h0 = hours.tz_localize(None).to_numpy("datetime64[s]").astype("int64")
    out = {}
    for o, g in ev.groupby("site_id"):
        a = g["event_start"].dt.tz_convert("UTC").dt.tz_localize(None).to_numpy("datetime64[s]").astype("int64")
        b = g["event_end"].dt.tz_convert("UTC").dt.tz_localize(None).to_numpy("datetime64[s]").astype("int64")
        frac = np.zeros(len(h0))
        for s, e in zip(a, b):
            i0, i1 = np.searchsorted(h0, s, "right") - 1, np.searchsorted(h0, e, "left")
            i0, i1 = max(i0, 0), min(i1, len(h0))
            if i1 > i0:
                frac[i0:i1] += np.clip(np.minimum(e, h0[i0:i1] + 3600) - np.maximum(s, h0[i0:i1]), 0, None) / 3600
        out[o] = np.clip(frac, 0, 1)
    return out


def arrive_miss(k: int, bx: float, by: float, uv: tuple, frac: np.ndarray) -> tuple[float, float]:
    """Spilling hours released in the WINDOW_H hours before hour index k whose parcel comes within ARRIVE_KM of the
    beach at (bx, by) km from the outfall, and those whose parcel does not."""
    lo = k - WINDOW_H
    if lo < 0 or k >= len(frac):
        return np.nan, np.nan
    f = frac[lo:k]
    if not f.any():
        return 0.0, 0.0
    cx = np.concatenate([[0.0], np.cumsum(uv[0][lo:k])])       # the parcel's offset at each hour from lo to k
    cy = np.concatenate([[0.0], np.cumsum(uv[1][lo:k])])
    arrive = 0.0
    for h in np.flatnonzero(f):
        d = np.hypot(cx[h:] - cx[h] - bx, cy[h:] - cy[h] - by)
        if d.min() <= ARRIVE_KM:
            arrive += f[h]
    return float(arrive), float(f.sum() - arrive)


def do_features(a) -> int:
    sites = pd.read_csv(c1fit.SITES)
    ov = outfalls(a.main, sites)
    sm = pd.read_parquet(c1fit.SAMPLES, columns=["site_id", "sample_id", "time", "year", "month"])
    sm = sm[sm["year"].isin((FIT_YEAR, TEST_YEAR)) & sm["month"].isin(c1.MONTHS)].reset_index(drop=True)
    files = sorted((a.main / "processed").glob("ea_events_*.parquet"))
    ev = pd.concat([pd.read_parquet(f, columns=["site_id", "event_start", "event_end"]) for f in files], ignore_index=True)
    ev = ev[ev["site_id"].isin(set(ov["overflow"])) & ev["event_start"].notna() & ev["event_end"].notna()]
    at = sites.set_index("site_id")[["lat", "lon"]]
    rows, info = [], {"event_files": [f.name for f in files], "events": int(len(ev))}
    for year in (FIT_YEAR, TEST_YEAR):
        series, hours, cinfo = cell_series(a.out, ov, year)
        frac = spilling(ev[(ev["event_end"] >= hours[0]) & (ev["event_start"] <= hours[-1])], hours)
        info[str(year)] = {**cinfo, "outfalls_with_events": len(set(frac) & set(series))}
        part = sm[sm["year"] == year]
        k_all = hours.get_indexer(pd.DatetimeIndex(part["time"]).tz_convert("UTC").floor("h"))
        near = {}
        for s in part["site_id"].unique():
            x, y = km_xy(at.at[s, "lat"], at.at[s, "lon"], ov["lat"], ov["lon"])
            m = np.hypot(x, y) <= RANGE_KM
            # the beach seen from each outfall: minus the outfall seen from the beach
            near[s] = [(o, -float(xx), -float(yy)) for o, xx, yy in zip(ov["overflow"][m], x[m], y[m]) if o in series]
        for sid, sample, k in zip(part["site_id"], part["sample_id"], k_all):
            arr = mis = 0.0
            for o, bx, by in near[sid]:
                if o in frac and k >= 0:
                    x1, x2 = arrive_miss(int(k), bx, by, series[o], frac[o])
                    arr, mis = arr + x1, mis + x2
            rows.append({"sample_id": sample, "site_id": sid, "year": year, "outfalls_in_range": len(near[sid]),
                         "arrive_h": arr if k >= 0 else np.nan, "miss_h": mis if k >= 0 else np.nan})
    df = pd.DataFrame(rows)
    df.to_parquet(a.out / "features.parquet", index=False)
    info.update(rows=int(len(df)), rows_with_arriving=int((df["arrive_h"] > 0).sum()),
                rows_with_missing=int((df["miss_h"] > 0).sum()), rows_without_hours=int(df["arrive_h"].isna().sum()),
                sites_with_an_outfall=int(df.loc[df["outfalls_in_range"] > 0, "site_id"].nunique()),
                arriving_share_of_spill_hours=float(df["arrive_h"].sum() / max(df["arrive_h"].sum() + df["miss_h"].sum(), 1e-9)))
    (a.out / "features.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))
    return 0


# ------------------------------------------------------------------ fit and the one read
def rows(a, which: str, year: int) -> pd.DataFrame:
    raw = pd.read_parquet(c1fit.SAMPLES)
    raw = raw[(raw["year"] == year) & raw["month"].isin(c1.MONTHS)]
    df = spills.with_features(spills.rows_for(raw, which), a.rain, (year,), which)
    f = pd.read_parquet(a.out / "features.parquet").set_index("sample_id")
    df["arrive_h"], df["miss_h"] = df["sample_id"].map(f["arrive_h"]), df["sample_id"].map(f["miss_h"])
    keep = spills.covered(df) & df["arrive_h"].notna().to_numpy()
    return df[keep].reset_index(drop=True)


def designs(p: np.ndarray, df: pd.DataFrame) -> dict[str, np.ndarray]:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    z = np.log(p / (1 - p))
    arr, mis = df["arrive_h"].to_numpy(), df["miss_h"].to_numpy()
    return {"C3": np.c_[z, np.log1p(arr), np.log1p(mis)], "S": np.c_[z, np.log1p(arr + mis)]}


def do_fit(a) -> int:
    if FROZEN.exists():
        print(f"{FROZEN} exists. The fit is frozen once.", file=sys.stderr)
        return 2
    models, info = {}, {}
    for which, b in spills.BASES.items():
        df = rows(a, which, FIT_YEAR)
        p = bt.predictions(df, spills.base(which), b["target"])["C1"]
        y = df[b["target"]].to_numpy()
        models[which] = {k: c1fit.fit(X, y) for k, X in designs(p, df).items()}
        info[which] = {"rows": int(len(df)), "sites": int(df["site_id"].nunique()), "exceedances": int(y.sum()),
                       "rows_with_arriving": int((df["arrive_h"] > 0).sum()), "rows_with_missing": int((df["miss_h"] > 0).sum())}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    frozen = {"schema": "coastal-c3-frozen", "version": 1, "statement": "docs/COASTAL-C3-CURRENTS-STATEMENT-2026-12.md",
              "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"), "code_commit": commit, "fit_year": FIT_YEAR,
              "currents": DATASET, "range_km": RANGE_KM, "cell_km": CELL_KM, "arrive_km": ARRIVE_KM, "window_h": WINDOW_H,
              "features": {"C3": ["logit(base chance)", "log1p(arrive_h)", "log1p(miss_h)"],
                           "S": ["logit(base chance)", "log1p(arrive_h + miss_h)"]},
              "models": models, "fit": info, "features_sha256": c1.sha256(a.out / "features.parquet")}
    FROZEN.write_bytes(c1.canonical(frozen))
    print(json.dumps({"sha256": c1.sha256(FROZEN), "fit": info,
                      "models": {w: {k: [round(x, 3) for x in v] for k, v in m.items()} for w, m in models.items()}}, indent=1))
    return 0


def do_score(a) -> int:
    reads = OUT / "reads.jsonl"
    if reads.exists() and reads.read_text().strip():
        print("A read is already logged. The 2025 season is scored once.", file=sys.stderr)
        return 2
    got = c1.sha256(FROZEN)
    if got != a.sha:
        print(f"Frozen file hash {got} is not {a.sha}. Stopped.", file=sys.stderr)
        return 3
    frozen = json.loads(FROZEN.read_text())
    if c1.sha256(a.out / "features.parquet") != frozen["features_sha256"]:
        print("features.parquet is not the file the fit used. Stopped.", file=sys.stderr)
        return 3
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    OUT.mkdir(parents=True, exist_ok=True)
    with reads.open("a") as f:
        f.write(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "frozen_sha256": got}) + "\n")
    res = {"read_at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "frozen_sha256": got,
           "models": frozen["models"], "features": json.loads((a.out / "features.json").read_text())}
    for k, which in enumerate((spills.PRIMARY, "ecoli")):
        b = spills.BASES[which]
        df = rows(a, which, TEST_YEAR)
        p0 = bt.predictions(df, spills.base(which), b["target"])["C1"]
        X = designs(p0, df)
        p3, ps = c1.predict(frozen["models"][which]["C3"], X["C3"]), c1.predict(frozen["models"][which]["S"], X["S"])
        y = df[b["target"]].to_numpy()
        res[which] = {"c3_against_base": spills.compare(df, y, p0, p3, SEED + 10 * k),
                      "c3_against_undirected": spills.compare(df, y, ps, p3, SEED + 10 * k + 1),
                      "undirected_against_base": spills.compare(df, y, p0, ps, SEED + 10 * k + 2),
                      "rows_with_arriving": int((df["arrive_h"] > 0).sum()), "rows_with_missing": int((df["miss_h"] > 0).sum())}
    main = res[spills.PRIMARY]["c3_against_base"]
    res["verdict"] = ("could not judge" if main["exceedances"] < spills.MIN_EVENTS
                      else "pass" if main["auc_interval"][0] > 0 else "not shown")
    (OUT / "result.json").write_bytes(c1.canonical(res))
    short = lambda c: {k: c[k] for k in ("rows", "exceedances", "auc_base", "auc_c2", "auc_difference", "auc_interval",  # noqa: E731
                                         "brier_difference", "brier_interval")}
    print(json.dumps({"verdict": res["verdict"],
                      **{w: {k: short(v) for k, v in res[w].items() if isinstance(v, dict)} for w in (spills.PRIMARY, "ecoli")}}, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("fetch", "features", "fit", "score"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--main", type=Path)
    ap.add_argument("--rain", type=Path)
    ap.add_argument("--sha")
    a = ap.parse_args(argv)
    return {"fetch": do_fetch, "features": do_features, "fit": do_fit, "score": do_score}[a.step](a)


if __name__ == "__main__":
    sys.exit(main())
