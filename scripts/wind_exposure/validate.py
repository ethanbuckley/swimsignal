"""A check of the shapes against lake buoys. Its results are not kept in this repository.

    validate.py fetch  <cache>                 ERA5 at the lakes' points (range requests to a public bucket)
    validate.py score  <cache> <ceh> <terrain.zip> <out.json>

<ceh> holds one folder a dataset, each with the data.zip UKCEH's data centre gives for that id.
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wind_exposure import geometry as G
from wind_exposure import sources as S

BUCKET = "openmeteo/data/copernicus_era5"   # public, read without an account
WINDERMERE = ("GB31247007", "GB31247008")
LAKES = {
    "Windermere (south basin)": {"water": WINDERMERE, "basin": "GB31247008", "years": range(2008, 2019), "ceh": (
        "bd37710e-6a53-49f0-9a07-6973408a3342", "e68063b9-2e52-44df-8b6f-a3deb37b76cb", "e1b6e387-1bd6-444a-8de9-035df0b8baec")},
    "Bassenthwaite Lake": {"water": ("GB31228847",), "years": range(2008, 2016), "ceh": (
        "ce702019-77fe-4ca7-b1d4-a7e4eb6e40c0", "b21e5542-95d3-454e-a2dd-9e6c1966f982")},
    "Esthwaite Water": {"water": ("GB31229328",), "years": range(2008, 2016), "ceh": (
        "94abcb39-84a6-428e-a90f-156452197d79", "82c3c730-8a58-4a59-9aaa-00ab53315507")},
    "Blelham Tarn": {"water": ("GB31229270",), "years": range(2008, 2020), "ceh": (
        "38f382d6-e39e-4e6d-9951-1f5aa04a1a8c", "8eab30af-25b4-4ac2-a470-411df9749464",
        "603629d9-618c-4a26-8a1d-235a4c8f4791", "467942bd-2cd5-4038-bc4f-5d77535d99f1")},
}
SHORE = {"Esthwaite shore station": {"water": ("GB31229328",), "years": range(2008, 2016), "ceh": (
    "9411b86e-7f43-4249-b3c2-f5adb04447cb", "40f5f2b4-4ebd-4dcd-8b45-3b6a46251161")}}
MIN_REGIONAL_MS, MIN_HOURS, SECTORS = 4.0, 100, 16
STILL_MS, STILL_HOURS = 0.1, 24
SEED = 20261221


def era5_point(lat: float, lon: float) -> tuple[int, int]:
    """Row and column of the nearest 0.25 degree point: Open-Meteo keeps ERA5 from -90 north and from -180 east."""
    return round((lat + 90) / 0.25), round((lon + 180) / 0.25)


def lake_latlon(spec) -> tuple[float, float]:
    from pyproj import Transformer
    x, y = G.middle(S.outline(spec.get("basin") or spec["water"][0]))
    lon, lat = Transformer.from_crs(27700, 4326, always_xy=True).transform(x, y)
    return lat, lon


def fetch(cache: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    import fsspec
    from omfiles import OmFileReader
    cells = sorted({era5_point(*lake_latlon(s)) for s in LAKES.values()})
    cache.mkdir(parents=True, exist_ok=True)

    def one(job):
        part, year = job
        todo = [c for c in cells if not (cache / f"{part}_{c[0]}_{c[1]}_{year}.npy").exists()]
        if todo:
            fs = fsspec.filesystem("s3", anon=True)
            f = OmFileReader.from_fsspec(fs, f"{BUCKET}/wind_{part}_component_10m/year_{year}.om")
            for r, c in todo:
                np.save(cache / f"{part}_{r}_{c}_{year}.npy", np.asarray(f[r, c, :], dtype=np.float32))

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, [(p, y) for p in "uv" for y in range(2008, 2020)]))


def regional(cache: Path, cell, years) -> pd.DataFrame:
    out = []
    for y in years:
        u, v = (np.load(cache / f"{p}_{cell[0]}_{cell[1]}_{y}.npy") for p in "uv")
        out.append(pd.DataFrame({"u": u, "v": v}, index=pd.date_range(f"{y}-01-01", periods=len(u), freq="h")))
    d = pd.concat(out)
    d = (d + d.shift(1)) / 2
    d["speed"] = np.hypot(d.u, d.v)
    d["dir"] = np.degrees(np.arctan2(-d.u, -d.v)) % 360
    return d


def buoy(ceh: Path, ids) -> pd.Series:
    out = []
    for i in ids:
        with zipfile.ZipFile(ceh / i / "data.zip") as z:
            name = next(n for n in z.namelist() if n.endswith(".csv"))
            with z.open(name) as f:
                raw = pd.read_csv(f, header=0, dtype=str, encoding="latin1")
        t = pd.to_datetime(raw.iloc[:, 0], format="mixed", dayfirst=True, errors="coerce")
        s = pd.Series(pd.to_numeric(raw.iloc[:, -1], errors="coerce").values, index=t)
        out.append(s[s.index.notna()].dropna())
    s = pd.concat(out)
    s = s[~s.index.duplicated()].sort_index()
    still = s <= STILL_MS
    run = (still != still.shift()).cumsum()
    return s[~(still & (still.groupby(run).transform("size") >= STILL_HOURS))]


def sector(deg) -> np.ndarray:
    return (np.round(np.asarray(deg) / (360 / SECTORS)).astype(int)) % SECTORS


def observed(h: pd.DataFrame) -> np.ndarray:
    """Each sector's median log ratio, NaN where it has under MIN_HOURS."""
    out = np.full(SECTORS, np.nan)
    for k, g in h.groupby("sector").ratio:
        if len(g) >= MIN_HOURS:
            out[k] = np.log(g.median())
    return out


def at_sectors(x: np.ndarray, turn: float = 0.0) -> np.ndarray:
    """A figure known every STEP_DEG, averaged over each sector, with the lake turned by `turn` degrees."""
    centres = np.arange(SECTORS) * 360 / SECTORS + turn
    off = np.arange(-10, 11, 5)
    a = np.concatenate([x, x[:1]])
    d = np.concatenate([G.DIRS, [360]])
    return np.array([np.interp((c + off) % 360, d, a).mean() for c in centres])


def _centred(ys, xs):
    Y, X = [], []
    for y, x in zip(ys, xs, strict=True):
        ok = np.isfinite(y)
        Y.append(y[ok] - y[ok].mean())
        X.append(x[ok] - x[ok].mean(axis=0))
    return Y, X


def held_out(ys, xs) -> tuple[float, list[float]]:
    """The share of variance between sectors that the other lakes' fit explains: all lakes together, and each."""
    Y, X = _centred(ys, xs)
    sse, sst, each = 0.0, 0.0, []
    for i in range(len(Y)):
        beta = np.linalg.lstsq(np.vstack([x for j, x in enumerate(X) if j != i]),
                               np.concatenate([y for j, y in enumerate(Y) if j != i]), rcond=None)[0]
        e, t = float(((Y[i] - X[i] @ beta) ** 2).sum()), float((Y[i] ** 2).sum())
        sse, sst = sse + e, sst + t
        each.append(1 - e / t)
    return 1 - sse / sst, each


def fit_all(ys, xs) -> np.ndarray:
    Y, X = _centred(ys, xs)
    return np.linalg.lstsq(np.vstack(X), np.concatenate(Y), rcond=None)[0]


def score(cache: Path, ceh: Path, terrain_zip: Path, out: Path) -> dict:
    hours, fetch_x, hill_x, fetch_all, hill_all, info = {}, {}, {}, {}, {}, {}
    for name, spec in {**LAKES, **SHORE}.items():
        water = S.outline(*spec["water"])
        base = S.outline(spec["basin"]) if spec.get("basin") else water
        land = S.terrain(terrain_zip, water.bounds)
        z0, grid = S.surface(land, water), G.water_grid(water, 5.0 if water.area < 2e6 else 10.0)
        p = np.array([G.middle(base)])
        fetch_x[name] = G.effective_fetch(G.ray_fetch(grid, p[:, 0], p[:, 1]))[0]
        hill_x[name] = G.hill_angle(land, p[:, 0], p[:, 1], z0)[0]
        q = G.points(base, 100 if base.area > 5e5 else 40, 30)
        fetch_all[name] = np.exp(np.log(np.maximum(G.effective_fetch(G.ray_fetch(grid, q[:, 0], q[:, 1])), 10)).mean(axis=0))
        hill_all[name] = G.hill_angle(land, q[:, 0], q[:, 1], z0).mean(axis=0)
        cell = era5_point(*lake_latlon(spec))
        h = regional(cache, cell, spec["years"]).join(buoy(ceh, spec["ceh"]).rename("buoy"), how="inner").dropna()
        h = h[h.speed >= MIN_REGIONAL_MS].copy()
        h["ratio"] = np.maximum(h.buoy, 0.01) / h.speed
        h["sector"], h["month"] = sector(h["dir"]), h.index.to_period("M").astype(str)
        hours[name] = h
        info[name] = {"hours": len(h), "months": int(h.month.nunique()), "point": [round(v) for v in p[0]],
                      "surface_m": round(z0, 1), "era5_cell": cell, "median_ratio": round(float(h.ratio.median()), 3)}

    def design(f, a, names, which="both", turns=None):
        xs = []
        for i, n in enumerate(names):
            t = 0.0 if turns is None else turns[i]
            lf, hl = np.log(np.maximum(at_sectors(f[n], t), 10) / 1000), at_sectors(a[n], t)
            xs.append(np.column_stack({"both": [lf, hl], "fetch": [lf], "hills": [hl]}[which]))
        return xs

    names = list(LAKES)
    ys = [observed(hours[n]) for n in names]
    real, each = held_out(ys, design(fetch_x, hill_x, names))
    beta = fit_all(ys, design(fetch_x, hill_x, names))
    rng = np.random.default_rng(SEED)
    placebo = np.array([held_out(ys, design(fetch_x, hill_x, names, turns=rng.uniform(22.5, 337.5, len(names))))[0]
                        for _ in range(1000)])
    months = {n: {m: g for m, g in hours[n].groupby("month")} for n in names}
    every = sorted({m for d in months.values() for m in d})
    xs, boots = design(fetch_x, hill_x, names), []
    for _ in range(500):
        pick = rng.choice(every, len(every))
        yb = [observed(pd.concat([months[n][m] for m in pick if m in months[n]])) for n in names]
        boots.append(held_out(yb, xs)[0])
    lo, hi = np.percentile(boots, [2.5, 97.5])

    hourly, held = {}, {}
    for i, n in enumerate(names):
        h, x = hours[n], xs[i]
        others = [j for j in range(len(names)) if j != i]
        b = fit_all([ys[j] for j in others], [xs[j] for j in others])
        shape = (x - x[np.isfinite(ys[i])].mean(axis=0)) @ b
        held[n] = np.exp(shape + np.nanmean(ys[i]))        # drawn at the lake's own mean, which the test removes
        rel = np.exp(shape)[h.sector]
        early = h.index < h.index[len(h) // 2]          # the lake's own level from its first half, scored on the second
        flat, turned = h.ratio[early].median(), (h.ratio / rel)[early].median()
        late = h[~early]
        hourly[n] = {"mean_abs_error_flat_ms": round(float((late.buoy - flat * late.speed).abs().mean()), 3),
                     "mean_abs_error_with_direction_ms": round(float((late.buoy - turned * rel[~early] * late.speed).abs().mean()), 3)}
    shore = "Esthwaite shore station"
    ysh, xsh = _centred([observed(hours[shore])], design(fetch_x, hill_x, [shore]))
    result = {
        "conditions": {"1_explains": bool(real > 0 and lo > 0), "2_placebo": bool((placebo >= real).mean() <= 0.05),
                       "3_signs": bool(beta[0] > 0 and beta[1] < 0), "4_three_lakes": bool(sum(e > 0 for e in each) >= 3)},
        "variance_explained": round(real, 3), "interval": [round(float(lo), 3), round(float(hi), 3)],
        "each_lake": {n: round(e, 3) for n, e in zip(names, each, strict=True)},
        "coefficients": {"b_ln_fetch_km": round(float(beta[0]), 4), "c_hill_deg": round(float(beta[1]), 4)},
        "placebo": {"share_as_good": float((placebo >= real).mean()), "median": round(float(np.median(placebo)), 3),
                    "p95": round(float(np.percentile(placebo, 95)), 3)},
        "reported": {
            "fetch_alone": round(held_out(ys, design(fetch_x, hill_x, names, "fetch"))[0], 3),
            "hills_alone": round(held_out(ys, design(fetch_x, hill_x, names, "hills"))[0], 3),
            "averaged_over_open_water": round(held_out(ys, design(fetch_all, hill_all, names))[0], 3),
            "esthwaite_shore_station": round(1 - float(((ysh[0] - xsh[0] @ beta) ** 2).sum() / (ysh[0] ** 2).sum()), 3),
            "hourly": hourly},
        "lakes": info,
        "sectors": {n: {"observed_ratio": [None if not np.isfinite(v) else round(float(np.exp(v)), 3) for v in observed(hours[n])],
                        "hours": [int((hours[n].sector == k).sum()) for k in range(SECTORS)],
                        **({"held_out_ratio": [round(float(v), 3) for v in held[n]]} if n in held else {}),
                        "fetch_m": [round(float(v)) for v in at_sectors(fetch_x[n])],
                        "hill_deg": [round(float(v), 1) for v in at_sectors(hill_x[n])]} for n in hours},
    }
    result["passes"] = all(result["conditions"].values())
    out.write_text(json.dumps(result, indent=1) + "\n")
    return result


if __name__ == "__main__":
    if sys.argv[1] == "fetch":
        fetch(Path(sys.argv[2]))
    else:
        r = score(*(Path(a) for a in sys.argv[2:6]))
        print(json.dumps({k: v for k, v in r.items() if k != "sectors"}, indent=1))
