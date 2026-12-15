"""WAVES: is the Copernicus wave model's daytime wave height close enough to show on a beach's page, today and on
the next five days? (docs/WAVES-AHEAD-2026-12.md). The route and the bar are that statement's; nothing is fitted.

    python scripts/waves_check/waves.py pick --index <index_history.txt> --out data/research/waves/buoys.v1.json
    uvx copernicusmarine ... (fetch-buoys, fetch-model: one request at a time, see the statement's sizes)
    python scripts/waves_check/waves.py score1 --buoys <dir> --model <dir>      # Part 1, once
    python scripts/waves_check/waves.py score2 --issues <dir> --buoys <dir>     # Part 2, once, on or after 16 Feb 2027

`fetch-*` need the Copernicus Marine login on this machine; nothing here reads or prints it.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
BUOYS = REPO / "data" / "research" / "waves" / "buoys.v1.json"
PART1 = REPO / "docs" / "waves" / "part1.json"
PART2 = REPO / "docs" / "waves" / "part2.json"
PASSED = REPO / "data" / "research" / "waves" / "passed.json"
CATALOGUE = REPO / "data" / "raw" / "coastal_catalogue.json"
POINTS = REPO / "data" / "raw" / "bathing_water_points.json"
INSITU = "cmems_obs-ins_nws_phybgcwav_mynrt_na_irr"
MODEL = "cmems_mod_nws_wav_anfc_1.5km_PT1H-i"
UK = "Europe/London"
START, END = "2024-08-06T00:00:00", "2026-11-30T23:00:00"
BOX_LAT, BOX_LON = 0.05, 0.08
BEACH_KM, SQUARE_KM = 10.0, 3.0
DAY_HOURS = range(7, 20)              # 07:00 to 19:00 UK time, both included
MIN_HALF_HOURLY, MIN_HOURLY = 20, 10
ABS_TOL, REL_TOL = 0.3, 0.25
SHARE_MIN, SHARE_LOW_MIN, RATIO = 0.70, 0.65, (0.80, 1.25)
GATE1 = (15, 3000)
WINTER_MONTHS, WINTER_MIN_ROWS = (10, 11, 12, 1, 2, 3), 1000
GATE2 = (30, 15)
DROP_MAX = 0.10
N_BOOT, SEED1, SEED2 = 2000, 20261215, 20270216
LEADS = (1, 2, 3, 4, 5)


def km(lat1, lon1, lat2, lon2):
    return np.hypot((np.asarray(lat2) - lat1) * 111.2, (np.asarray(lon2) - lon1) * 111.2 * math.cos(math.radians(lat1)))


# ------------------------------------------------------------------ which buoys (frozen rule)
def beach_points() -> list[tuple[float, float]]:
    pts = json.loads(POINTS.read_text())["england"]
    ids = {x["eubwidNotation"] for x in json.loads(CATALOGUE.read_text())["items"]}
    return [(float(v[0]), float(v[1])) for k, v in pts.items() if k in ids]


def do_pick(a) -> int:
    hdr = ("product_id,file_name,geospatial_lat_min,geospatial_lat_max,geospatial_lon_min,geospatial_lon_max,"
           "time_coverage_start,time_coverage_end,institution,date_update,data_mode,parameters").split(",")
    bp = np.array(beach_points())
    out = {}
    for x in csv.reader(line for line in a.index.open() if not line.startswith("#")):
        d = dict(zip(hdr, x, strict=False))
        f, inst = d["file_name"], d["institution"]
        if "/history/MO/NO_TS_MO_" not in f or "VHM0" not in d["parameters"].split():
            continue
        lat = (float(d["geospatial_lat_min"]) + float(d["geospatial_lat_max"])) / 2
        lon = (float(d["geospatial_lon_min"]) + float(d["geospatial_lon_max"])) / 2
        if not (49.5 < lat < 56.1 and -6.6 < lon < 2.0) or d["time_coverage_end"] < "2025-03":
            continue
        if "National Network" not in inst and "Fisheries" not in inst:
            continue
        near = float(km(lat, lon, bp[:, 0], bp[:, 1]).min())
        name = f.rsplit("/", 1)[-1]
        out[name] = {"lat": round(lat, 5), "lon": round(lon, 5), "institution": inst, "beach_km": round(near, 2),
                     "used": near <= BEACH_KM, "start": d["time_coverage_start"][:10], "end": d["time_coverage_end"][:10]}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps({"rule": "docs/WAVES-AHEAD-2026-12.md, 'Which buoys'", "index_dated": a.index_date,
                                 "buoys": out}, indent=1) + "\n")
    print(f"{len(out)} files, {sum(b['used'] for b in out.values())} within {BEACH_KM} km of a beach")
    return 0


def used() -> dict:
    return {k: v for k, v in json.loads(BUOYS.read_text())["buoys"].items() if v["used"]}


# ------------------------------------------------------------------ fetches (one request at a time)
def do_fetch_buoys(a) -> int:
    a.out.mkdir(parents=True, exist_ok=True)
    for name in used():
        if (a.out / name).exists():
            continue
        subprocess.run(["uvx", "copernicusmarine", "get", "-i", INSITU, "--dataset-part", "history", "--filter",
                        f"*history/MO/{name}", "--no-directories", "-o", str(a.out)], capture_output=True, text=True)
        print(name, (a.out / name).exists(), flush=True)
    return 0


def do_fetch_model(a) -> int:
    a.out.mkdir(parents=True, exist_ok=True)
    for name, b in used().items():
        f = a.out / name.replace("NO_TS_MO_", "vhm0_")
        if f.exists():
            continue
        subprocess.run(["uvx", "copernicusmarine", "subset", "--dataset-id", MODEL, "--variable", "VHM0",
                        "--minimum-latitude", f"{b['lat'] - BOX_LAT:.4f}", "--maximum-latitude", f"{b['lat'] + BOX_LAT:.4f}",
                        "--minimum-longitude", f"{b['lon'] - BOX_LON:.4f}", "--maximum-longitude", f"{b['lon'] + BOX_LON:.4f}",
                        "--start-datetime", START, "--end-datetime", END,
                        "--output-directory", str(a.out), "--output-filename", f.name], capture_output=True, text=True)
        print(f.name, f.exists(), flush=True)
    return 0


# ------------------------------------------------------------------ the route
def model_day_max(times_utc, values) -> pd.Series:
    """The day's figure: the highest hourly value from 07:00 to 19:00 UK time, rounded to 0.1 m. A day missing any of
    those 13 hours has none."""
    t = pd.DatetimeIndex(times_utc)
    t = (t.tz_localize("UTC") if t.tz is None else t).tz_convert(UK)
    s = pd.Series(np.asarray(values, float), index=t)
    s = s[s.index.hour.isin(DAY_HOURS) & (s.index.minute == 0)].dropna()
    day = s.index.tz_localize(None).normalize()
    g = s.groupby(day)
    out = g.max()[g.size() == len(DAY_HOURS)]
    return np.floor(out * 10 + 0.5) / 10


def measured_day_max(times_utc, values, qc) -> pd.Series:
    """The measured day: the highest good reading timed from 07:00 to 19:00 UK time, with enough readings."""
    t = pd.DatetimeIndex(times_utc)
    t = (t.tz_localize("UTC") if t.tz is None else t).tz_convert(UK)
    v = np.asarray(values, float)
    ok = (np.asarray(qc) == 1) & np.isfinite(v) & (v >= 0) & (v <= 20)
    s = pd.Series(v[ok], index=t[ok]).sort_index()
    mins = s.index.hour * 60 + s.index.minute
    s = s[(mins >= 7 * 60) & (mins <= 19 * 60)]
    day = s.index.tz_localize(None).normalize()
    out = {}
    for d, g in s.groupby(day):
        gap = np.median(np.diff(g.index.asi8)) / 6e10 if len(g) > 1 else 60
        need = MIN_HOURLY if gap >= 50 else MIN_HALF_HOURLY
        if len(g) >= need:
            out[d] = float(g.max())
    return pd.Series(out, dtype=float)


def close(model, measured) -> np.ndarray:
    model, measured = np.asarray(model, float), np.asarray(measured, float)
    return np.abs(model - measured) <= np.maximum(ABS_TOL, REL_TOL * measured) + 1e-9   # 0.3 m is within 0.3 m


def nearest_square(lat, lon, glat, glon, wet):
    yy, xx = np.meshgrid(glat, glon, indexing="ij")
    d = np.where(wet, km(lat, lon, yy, xx), np.inf)
    i, j = np.unravel_index(np.argmin(d), d.shape)
    return None if d[i, j] > SQUARE_KM else (int(i), int(j), float(d[i, j]))


def read_buoy(f: Path):
    import xarray as xr
    with xr.open_dataset(f) as ds:
        v, q = ds["VHM0"], ds["VHM0_QC"]
        if "DEPTH" in v.dims:   # waves are a surface value; take the first depth with any value
            k = int(np.argmax(np.isfinite(v.values).any(axis=0)))
            v, q = v.isel(DEPTH=k), q.isel(DEPTH=k)
        return measured_day_max(ds["TIME"].values, v.values, q.values)


def boot_share(groups, hit, n=N_BOOT, seed=SEED1):
    rng = np.random.default_rng(seed)
    keys, inv = np.unique(groups, return_inverse=True)
    h, c = np.bincount(inv, weights=hit.astype(float)), np.bincount(inv)
    d = rng.integers(0, len(keys), size=(n, len(keys)))
    s = h[d].sum(1) / c[d].sum(1)
    return float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))


def summary(m, x) -> dict:
    m, x = np.asarray(m, float), np.asarray(x, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(x > 0, m / x, np.nan)
    return {"rows": int(len(m)), "close": float(np.mean(close(m, x))) if len(m) else None,
            "median_ratio": float(np.nanmedian(ratio)) if len(m) else None,
            "rmse_m": float(np.sqrt(np.mean((m - x) ** 2))) if len(m) else None,
            "bias_m": float(np.mean(m - x)) if len(m) else None}


# ------------------------------------------------------------------ Part 1
def do_score1(a) -> int:
    if PART1.exists():
        raise SystemExit(f"{PART1} exists: Part 1 has been read once already")
    import xarray as xr
    rows, squares = [], {}
    for name, b in used().items():
        mf, bf = a.model / name.replace("NO_TS_MO_", "vhm0_"), a.buoys / name
        if not (mf.exists() and bf.exists()):
            continue
        with xr.open_dataset(mf) as ds:
            arr = ds["VHM0"].values
            if arr.ndim == 4:
                arr = arr[:, 0]
            wet = np.isfinite(arr).all(axis=0)
            sq = nearest_square(b["lat"], b["lon"], ds["latitude"].values, ds["longitude"].values, wet)
            if sq is None:
                continue
            i, j, dk = sq
            series = model_day_max(ds["time"].values, arr[:, i, j])
        squares[name] = {"km": round(dk, 2)}
        meas = read_buoy(bf)
        for d, x in meas.items():
            r = {"buoy": name, "date": d, "measured": x}
            for k in (0, *LEADS):
                r[f"m{k}"] = series.get(d - pd.Timedelta(days=k), np.nan)
            rows.append(r)
    df = pd.DataFrame(rows)
    df = df[df["m0"].notna()].copy()
    res = {"made_at": datetime.now(UTC).isoformat(timespec="seconds"), "statement": "docs/WAVES-AHEAD-2026-12.md",
           "buoys_used": int(df["buoy"].nunique()), "rows": int(len(df)),
           "first_day": str(df["date"].min().date()), "last_day": str(df["date"].max().date()), "squares": squares}
    gb, gr = GATE1
    if res["buoys_used"] < gb or res["rows"] < gr:
        res["verdict"] = "too few to judge"
    else:
        hit = close(df["m0"], df["measured"])
        lo, hi = boot_share(df["buoy"].to_numpy(), hit)
        s = summary(df["m0"], df["measured"])
        win = df[df["date"].dt.month.isin(WINTER_MONTHS)]
        ws = summary(win["m0"], win["measured"])
        c = {"1_close": s["close"] >= SHARE_MIN and lo >= SHARE_LOW_MIN,
             "2_ratio": RATIO[0] <= s["median_ratio"] <= RATIO[1],
             "3_winter": ws["rows"] >= WINTER_MIN_ROWS and ws["close"] >= SHARE_MIN}
        res.update(today={**s, "close_interval": [lo, hi]}, winter=ws, conditions=c,
                   verdict="pass" if all(c.values()) else "fail")
    # reported, deciding nothing
    res["by_buoy"] = {b: {**summary(g["m0"], g["measured"]), "beach_km": used()[b]["beach_km"]} for b, g in df.groupby("buoy")}
    res["by_month"] = {int(m): summary(g["m0"], g["measured"]) for m, g in df.groupby(df["date"].dt.month)}
    bands = pd.cut(df["measured"], [-0.01, 0.5, 1, 2, 99], labels=["under 0.5", "0.5-1", "1-2", "over 2"])
    res["by_band"] = {str(k): summary(g["m0"], g["measured"]) for k, g in df.groupby(bands, observed=True)}
    res["k_day_old"] = {}
    for k in LEADS:
        g = df[df[f"m{k}"].notna()]
        res["k_day_old"][str(k)] = {**summary(g[f"m{k}"], g["measured"]),
                                    "today_same_rows": summary(g["m0"], g["measured"])["close"]}
    PART1.parent.mkdir(parents=True, exist_ok=True)
    PART1.write_text(json.dumps(res, indent=1, default=str) + "\n")
    PASSED.write_text(json.dumps({"today": res.get("verdict") == "pass", "days_ahead": 0,
                                  "from": "docs/waves/part1.json"}, indent=1) + "\n")
    print(json.dumps({"verdict": res.get("verdict"), "conditions": res.get("conditions")}))
    return 0


# ------------------------------------------------------------------ Part 2 (on or after 16 Feb 2027)
def do_score2(a) -> int:
    if PART2.exists():
        raise SystemExit(f"{PART2} exists: Part 2 has been read once already")
    if datetime.now(UTC).date().isoformat() < "2027-02-16":
        raise SystemExit("Part 2 is read on or after 16 February 2027")
    meas = {name: read_buoy(a.buoys / name) for name in used() if (a.buoys / name).exists()}
    rows = []
    files = sorted(f for f in a.issues.glob("waves_*.json") if "2026-12-16" <= f.stem[6:] <= "2027-01-31")
    for f in files:
        doc = json.loads(f.read_text())
        issued = pd.Timestamp(f.stem[6:])
        for name, days in (doc.get("buoys") or {}).items():
            if name not in meas:
                continue
            day0 = days.get(issued.date().isoformat())
            for k in (0, *LEADS):
                d = issued + pd.Timedelta(days=k)
                x, m = meas[name].get(d, np.nan), days.get(d.date().isoformat())
                if np.isfinite(x) and m is not None and day0 is not None:
                    rows.append({"file": f.stem, "buoy": name, "k": k, "model": m, "carried": day0, "measured": x})
    df = pd.DataFrame(rows)
    res = {"made_at": datetime.now(UTC).isoformat(timespec="seconds"), "files": len(files),
           "buoys": int(df["buoy"].nunique()) if len(df) else 0, "days": {}}
    if res["files"] < GATE2[0] or res["buoys"] < GATE2[1]:
        res["verdict"] = "too few to judge"
    else:
        d0 = df[df["k"] == 0]
        res["today"] = summary(d0["model"], d0["measured"])
        today_ok = res["today"]["close"] >= SHARE_MIN and RATIO[0] <= res["today"]["median_ratio"] <= RATIO[1]
        shown = 0
        for k in LEADS:
            dk = df[df["k"] == k].merge(d0[["file", "buoy", "measured", "model"]].rename(
                columns={"measured": "x0", "model": "m0"}), on=["file", "buoy"])
            s = summary(dk["model"], dk["measured"])
            hit_k = close(dk["model"], dk["measured"]).astype(float)
            hit_0 = close(dk["m0"], dk["x0"]).astype(float)
            rng = np.random.default_rng(SEED2)
            keys, inv = np.unique(dk["file"], return_inverse=True)
            hk, h0, c = np.bincount(inv, hit_k), np.bincount(inv, hit_0), np.bincount(inv)
            draw = rng.integers(0, len(keys), size=(N_BOOT, len(keys)))
            drop = h0[draw].sum(1) / c[draw].sum(1) - hk[draw].sum(1) / c[draw].sum(1)
            carried = float(np.mean(close(dk["carried"], dk["measured"])))
            cond = {"1_close": s["close"] >= SHARE_MIN, "2_ratio": RATIO[0] <= s["median_ratio"] <= RATIO[1],
                    "3_drop": float(np.percentile(drop, 97.5)) <= DROP_MAX, "4_beats_carried": s["close"] > carried}
            res["days"][str(k)] = {**s, "carried_close": carried, "drop_interval": [float(np.percentile(drop, 2.5)),
                                   float(np.percentile(drop, 97.5))], "conditions": cond,
                                   "verdict": "pass" if all(cond.values()) else "fail"}
            if all(cond.values()) and shown == k - 1:
                shown = k
        part1 = json.loads(PART1.read_text()).get("verdict") == "pass" if PART1.exists() else False
        res["days_ahead_shown"] = shown if (part1 and today_ok) else 0
        PASSED.write_text(json.dumps({"today": part1 and today_ok, "days_ahead": res["days_ahead_shown"],
                                      "from": "docs/waves/part2.json"}, indent=1) + "\n")
    PART2.parent.mkdir(parents=True, exist_ok=True)
    PART2.write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps({k: v.get("verdict") for k, v in res["days"].items()}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick")
    p.add_argument("--index", type=Path, required=True)
    p.add_argument("--index-date", required=True)
    p.add_argument("--out", type=Path, default=BUOYS)
    for c in ("fetch-buoys", "fetch-model"):
        sub.add_parser(c).add_argument("--out", type=Path, required=True)
    p = sub.add_parser("score1")
    p.add_argument("--buoys", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p = sub.add_parser("score2")
    p.add_argument("--issues", type=Path, required=True)
    p.add_argument("--buoys", type=Path, required=True)
    a = ap.parse_args()
    return {"pick": do_pick, "fetch-buoys": do_fetch_buoys, "fetch-model": do_fetch_model, "score1": do_score1,
            "score2": do_score2}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
