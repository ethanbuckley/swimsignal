"""SEA-TEMP: the Copernicus sea model's surface temperature at English beaches, checked once against the EA's measured
sea temperatures (docs/SEA-TEMPERATURE-CHECK-2026-12.md). The route and the bar are that statement's; nothing here is
fitted.

    uv run python scripts/sea_temp_check/check.py fetch-model --out ~/dipcast-scratch/sea-temp/model
    uvx --with xarray --with netCDF4 python scripts/sea_temp_check/unpack.py ~/dipcast-scratch/sea-temp/model
    uv run python scripts/sea_temp_check/check.py fetch-ea --cache ~/dipcast-scratch/sea-temp/ea
    uv run python scripts/sea_temp_check/check.py score --model <same> --ea <same>

`fetch-model` needs the Copernicus Marine login on this machine (~/.copernicusmarine). `score` writes
docs/sea-temp/result.json and refuses to run a second time.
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
sys.path.insert(0, str(REPO / "scripts" / "water_temperature_model_eval"))

CATALOGUE = REPO / "data" / "raw" / "coastal_catalogue.json"
POINTS = REPO / "data" / "raw" / "bathing_water_points.json"
RESULT = REPO / "docs" / "sea-temp" / "result.json"

DATASET = "cmems_mod_nws_phy-sst_anfc_1.5km-2D_PT1H-i"
START, END = "2024-08-04T00:00:00", "2026-12-01T00:00:00"     # UTC; the archive's first hour is 4 Aug 2024 01:00
EA_FROM, EA_TO = (2024, 8), (2026, 11)                          # calendar months, inclusive
BOX, MARGIN = 0.5, 0.06
MAX_KM = 3.0          # a beach with no sea square this close gets no value (the tide's stream rule)
MATCH_M = 500.0       # a measured point this close to a bathing water's sampling point belongs to it
UK = "Europe/London"
EA_MAX_REQUESTS, EA_MAX_PAGES = 150, 12
N_BOOT, SEED = 2000, 20261207

# The bar (the statement, "The check and the bar")
RMSE_MAX, RMSE_UPPER_MAX, BIAS_MAX, WITHIN_2_MIN = 1.5, 2.0, 1.0, 0.75
GATE = {"coast": (30, 300), "estuary": (10, 100)}
SEASON_MIN_ROWS, SEASON_RMSE_MAX = 100, 2.0
SUMMER = (5, 6, 7, 8, 9)


# ------------------------------------------------------------------ the route (no outcome needed)
def beaches() -> pd.DataFrame:
    """The 426 English coastal and estuary bathing waters: id, lat, lon, kind ("coast" or "estuary")."""
    pts = json.loads(POINTS.read_text())["england"]
    rows = []
    for x in json.loads(CATALOGUE.read_text())["items"]:
        sid = x["eubwidNotation"]
        if sid not in pts:
            continue
        kind = "estuary" if any("Transitional" in str(t) for t in (x.get("type") or [])) else "coast"
        rows.append({"id": sid, "lat": float(pts[sid][0]), "lon": float(pts[sid][1]), "kind": kind})
    return pd.DataFrame(rows)


def box_of(lat: float, lon: float) -> tuple[float, float]:
    return math.floor(lat / BOX) * BOX, math.floor(lon / BOX) * BOX


def box_file(folder: Path, a: float, b: float, suffix: str = ".nc") -> Path:
    return folder / f"sst_{a:.1f}_{b:.1f}{suffix}"


def nearest_square(lat: float, lon: float, glat: np.ndarray, glon: np.ndarray, wet: np.ndarray,
                   max_km: float = MAX_KM) -> tuple[int, int, float] | None:
    """(row, column, km) of the wet square whose centre is nearest the point, or None past max_km."""
    yy, xx = np.meshgrid(glat, glon, indexing="ij")
    km = np.hypot((yy - lat) * 111.2, (xx - lon) * 111.2 * math.cos(math.radians(lat)))
    km = np.where(wet, km, np.inf)
    i, j = np.unravel_index(np.argmin(km), km.shape)
    return None if not np.isfinite(km[i, j]) or km[i, j] > max_km else (int(i), int(j), float(km[i, j]))


def hours_in_day(day: pd.Timestamp) -> int:
    """23, 24 or 25: the hours of a UK calendar day."""
    a = pd.Timestamp(day.date()).tz_localize(UK)
    b = (pd.Timestamp(day.date()) + pd.Timedelta(days=1)).tz_localize(UK)
    return int((b - a) / pd.Timedelta(hours=1))


def round_half_up(x):
    return np.floor(np.asarray(x, dtype=float) + 0.5)


def daily_values(times_utc: np.ndarray, values: np.ndarray) -> pd.DataFrame:
    """Each whole UK day's mean of the hourly values (day, mean, shown): a day missing any hour is left out."""
    t = pd.DatetimeIndex(times_utc).tz_localize("UTC").tz_convert(UK)
    s = pd.Series(np.asarray(values, dtype=float), index=t).dropna()
    day = s.index.tz_localize(None).normalize()
    g = s.groupby(day)
    out = pd.DataFrame({"mean": g.mean(), "n": g.size()})
    out = out[[n == hours_in_day(d) for d, n in zip(out.index, out["n"], strict=True)]]
    out["shown"] = round_half_up(out["mean"])
    out.index.name = "day"
    return out.drop(columns="n")


# ------------------------------------------------------------------ fetches
def do_fetch_model(a) -> int:
    b = beaches()
    a.out.mkdir(parents=True, exist_ok=True)
    boxes = sorted({box_of(r.lat, r.lon) for r in b.itertuples()})
    k, n = (int(x) for x in a.part.split("/"))
    boxes = boxes[k - 1::n]
    done = 0
    for la, lo in boxes:
        f = box_file(a.out, la, lo)
        if f.exists():
            continue
        cmd = ["uvx", "copernicusmarine", "subset", "--dataset-id", DATASET, "--variable", "thetao",
               "--minimum-latitude", f"{la - MARGIN:.3f}", "--maximum-latitude", f"{la + BOX + MARGIN:.3f}",
               "--minimum-longitude", f"{lo - MARGIN:.3f}", "--maximum-longitude", f"{lo + BOX + MARGIN:.3f}",
               "--start-datetime", START, "--end-datetime", END,
               "--output-directory", str(a.out), "--output-filename", f.name]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if not f.exists():
            print(f"{f.name}: failed\n{(r.stdout + r.stderr)[-600:]}", file=sys.stderr)
            return 1
        done += 1
        print(f"{f.name} ({done})", flush=True)
    print(json.dumps({"boxes": len(boxes), "fetched": done, "beaches": int(len(b))}))
    return 0


def months(first=EA_FROM, last=EA_TO) -> list[tuple[str, str]]:
    out, (y, m) = [], first
    while (y, m) <= last:
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        out.append((f"{y}-{m:02d}-01", f"{ny}-{nm:02d}-01"))
        y, m = ny, nm
    return out


def do_fetch_ea(a) -> int:
    import wt_fetch
    client = wt_fetch.EAClient(a.cache, fetch=True, max_requests=EA_MAX_REQUESTS)
    pages = rows = 0
    for date_from, date_to in months():
        for k in range(EA_MAX_PAGES + 1):
            if k == EA_MAX_PAGES:
                raise SystemExit(f"{date_from}: more than {EA_MAX_PAGES} pages")
            n = wt_fetch.data_rows(client.page("sea", date_from, date_to, k * wt_fetch.PAGE))
            pages += 1
            rows += n
            if n < wt_fetch.PAGE:
                break
    print(json.dumps({"pages": pages, "rows_raw": rows, "requests_logged": client.n}))
    return 0


# ------------------------------------------------------------------ measured rows
def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """wt_protocol.clean_rows' rules with every month kept: point, date, temp, easting, northing."""
    import wt_protocol as wp
    counts = {"raw": int(len(raw))}
    d = raw.drop_duplicates("id")
    counts["duplicate_id"] = int(len(raw) - len(d))
    d = d[d["sampleMaterialType"].map(wp.water_type).eq("sea")]
    counts["sea_rows"] = int(len(d))
    d = d[d["unit"].astype(str).str.strip().str.upper().eq("CELSIUS")]
    v = d["result"].map(wp.parse_result)
    d = d.assign(temp=v)[v.notna()]
    d = d[d["temp"].between(wp.VALUE_MIN, wp.VALUE_MAX)]
    t = pd.to_datetime(d["phenomenonTime"].astype(str).str.slice(0, 19), errors="coerce")
    d = d.assign(date=t.dt.normalize(), hour=t.dt.hour)[t.notna()]
    counts["valid_readings"] = int(len(d))
    out = (d.groupby(["samplingPoint.notation", "date"])
           .agg(temp=("temp", "mean"), hour=("hour", "first"), easting=("samplingPoint.easting", "first"),
                northing=("samplingPoint.northing", "first")).reset_index()
           .rename(columns={"samplingPoint.notation": "point"}))
    counts["point_days"] = int(len(out))
    return out, counts


def match(points: pd.DataFrame, b: pd.DataFrame, max_m: float = MATCH_M) -> pd.Series:
    """Each measured point's bathing water (nearest sampling point within max_m), else None. `points` has lat, lon."""
    out = {}
    for p in points.itertuples():
        km = np.hypot((b["lat"].to_numpy() - p.lat) * 111.2,
                      (b["lon"].to_numpy() - p.lon) * 111.2 * math.cos(math.radians(p.lat)))
        k = int(np.argmin(km))
        out[p.Index] = b["id"].iat[k] if km[k] * 1000 <= max_m else None
    return pd.Series(out, dtype=object)


# ------------------------------------------------------------------ scoring
def metrics(err: np.ndarray) -> dict:
    err = np.asarray(err, dtype=float)
    return {"rows": int(len(err)), "rmse": float(np.sqrt(np.mean(err ** 2))), "bias": float(np.mean(err)),
            "mae": float(np.mean(np.abs(err))), "within_2": float(np.mean(np.abs(err) <= 2.0)),
            "within_1": float(np.mean(np.abs(err) <= 1.0))}


def boot_rmse(groups: np.ndarray, err: np.ndarray, n: int = N_BOOT, seed: int = SEED) -> tuple[float, float]:
    """95% interval of the typical error, resampling whole waters."""
    rng = np.random.default_rng(seed)
    keys, inv = np.unique(groups, return_inverse=True)
    sse = np.bincount(inv, weights=np.asarray(err, float) ** 2)
    cnt = np.bincount(inv)
    draws = rng.integers(0, len(keys), size=(n, len(keys)))
    r = np.sqrt(sse[draws].sum(1) / cnt[draws].sum(1))
    return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


def judge(rows: pd.DataFrame, kind: str) -> dict:
    """The statement's three conditions and gate for one kind. `rows` has water, err."""
    waters, n = int(rows["water"].nunique()), int(len(rows))
    gw, gr = GATE[kind]
    out = {"waters": waters, **(metrics(rows["err"]) if n else {"rows": 0})}
    if waters < gw or n < gr:
        return {**out, "verdict": "too few to judge"}
    lo, hi = boot_rmse(rows["water"].to_numpy(), rows["err"].to_numpy())
    c = {"1_rmse": out["rmse"] <= RMSE_MAX and hi <= RMSE_UPPER_MAX, "2_bias": abs(out["bias"]) <= BIAS_MAX,
         "3_within_2": out["within_2"] >= WITHIN_2_MIN}
    return {**out, "rmse_interval": [lo, hi], "conditions": c, "verdict": "pass" if all(c.values()) else "fail"}


def seasons(rows: pd.DataFrame) -> dict:
    out = {}
    for name, keep in (("may_sep", rows["date"].dt.month.isin(SUMMER)), ("oct_apr", ~rows["date"].dt.month.isin(SUMMER))):
        r = rows[keep]
        m = metrics(r["err"]) if len(r) else {"rows": 0}
        m["waters"] = int(r["water"].nunique())
        m["line"] = ("not checked in these months" if len(r) < SEASON_MIN_ROWS
                     else "shown" if m["rmse"] <= SEASON_RMSE_MAX else "not shown")
        out[name] = m
    return out


def do_score(a) -> int:
    if RESULT.exists():
        raise SystemExit(f"{RESULT} exists: the read has been run once already")
    from pyproj import Transformer
    b = beaches()
    # the route at every beach
    squares, hourly_at, daily = {}, {}, {}
    for (la, lo), g in b.groupby(b.apply(lambda r: box_of(r.lat, r.lon), axis=1)):
        z = np.load(box_file(a.model, la, lo, ".npz"))
        sst, t = z["thetao"], z["time"]
        wet = np.isfinite(sst).all(axis=0)
        for r in g.itertuples():
            sq = nearest_square(r.lat, r.lon, z["latitude"], z["longitude"], wet)
            if sq is None:
                continue
            i, j, km = sq
            squares[r.id] = {"km": round(km, 2), "lat": float(z["latitude"][i]), "lon": float(z["longitude"][j])}
            daily[r.id] = daily_values(t, sst[:, i, j])
            hourly_at[r.id] = pd.Series(sst[:, i, j].astype(float),
                                        index=pd.DatetimeIndex(t).tz_localize("UTC").tz_convert(UK).tz_localize(None))
    # measured rows
    raw = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(a.ea.glob("sea_*.csv")) if f.stat().st_size],
                    ignore_index=True)
    m, counts = clean(raw)
    pts = m.drop_duplicates("point")[["point", "easting", "northing"]].copy()
    tr = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
    pts["lon"], pts["lat"] = tr.transform(pts["easting"].astype(float).to_numpy(), pts["northing"].astype(float).to_numpy())
    pts = pts.set_index("point")
    pts["water"] = match(pts, b)
    m["water"] = m["point"].map(pts["water"])
    counts["points"] = int(len(pts))
    counts["points_matched"] = int(pts["water"].notna().sum())
    m = m[m["water"].notna()]
    rows = (m.groupby(["water", "date"]).agg(temp=("temp", "mean"), hour=("hour", "first"), points=("point", "nunique"))
            .reset_index())
    counts["water_days_measured"] = int(len(rows))
    rows = rows[rows["water"].isin(daily)]
    counts["water_days_with_square"] = int(len(rows))
    model_mean, shown, at_hour = [], [], []
    for r in rows.itertuples():
        d = daily[r.water]
        model_mean.append(d["mean"].get(r.date, np.nan))
        shown.append(d["shown"].get(r.date, np.nan))
        at_hour.append(hourly_at[r.water].get(r.date + pd.Timedelta(hours=int(r.hour)), np.nan))
    rows = rows.assign(model_mean=model_mean, shown=shown, at_hour=at_hour)
    counts["water_days_out_of_model_range"] = int(rows["shown"].isna().sum())
    rows = rows[rows["shown"].notna()].copy()
    rows["err"] = rows["shown"] - rows["temp"]
    rows["kind"] = rows["water"].map(b.set_index("id")["kind"])
    rows["km"] = rows["water"].map(lambda w: squares[w]["km"])
    result = {"made_at": datetime.now(UTC).isoformat(timespec="seconds"),
              "statement": "docs/SEA-TEMPERATURE-CHECK-2026-12.md", "dataset": DATASET,
              "beaches": int(len(b)), "beaches_with_square": len(squares),
              "beaches_by_kind_with_square": {k: int(sum(1 for w in squares if (b.set_index("id")["kind"][w] == k)))
                                              for k in ("coast", "estuary")},
              "counts": counts, "first_day": str(rows["date"].min().date()) if len(rows) else None,
              "last_day": str(rows["date"].max().date()) if len(rows) else None}
    for kind in ("coast", "estuary"):
        r = rows[rows["kind"] == kind]
        res = judge(r, kind)
        res["seasons"] = seasons(r) if len(r) else {}
        if len(r):
            res["reported"] = {
                "unrounded": metrics(r["model_mean"] - r["temp"]),
                "at_sample_hour": metrics((r["at_hour"] - r["temp"]).dropna()),
                "by_month": {int(k): {**metrics(g["err"]), "waters": int(g["water"].nunique())}
                             for k, g in r.groupby(r["date"].dt.month)},
                "by_km": {k: metrics(g["err"]) for k, g in r.groupby(pd.cut(r["km"], [0, 1, 2, 3]), observed=True)
                          for k in [str(k)]},
                "by_hour_band": {k: metrics(g["err"]) for k, g in
                                 r.groupby(pd.cut(r["hour"], [-1, 9, 12, 15, 23], labels=["0-9", "10-12", "13-15", "16-23"]),
                                           observed=True) for k in [str(k)]},
            }
        result[kind] = res
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(result, indent=1, default=str) + "\n")
    rows.to_csv(a.ea.parent / "scored_rows.csv", index=False)
    (a.model / "squares.json").write_text(json.dumps(squares, indent=0) + "\n")   # the route's square per beach
    print(json.dumps({k: result[k].get("verdict") for k in ("coast", "estuary")}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch-model")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--part", default="1/1", help="k/n: every nth box from the kth, to run n fetches at once")
    p = sub.add_parser("fetch-ea")
    p.add_argument("--cache", type=Path, required=True)
    p = sub.add_parser("score")
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--ea", type=Path, required=True)
    a = ap.parse_args()
    return {"fetch-model": do_fetch_model, "fetch-ea": do_fetch_ea, "score": do_score}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
