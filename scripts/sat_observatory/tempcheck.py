"""SAT-OBSERVATORY track C: the MODIS mixed-pixel diagnostic at Windermere north (docs/SAT-OBSERVATORY-2026-12.md, section 3
and amendment A1). Diagnostic only: no 1 km source passes the geometry gate at any listed English lake.

    python scripts/sat_observatory/tempcheck.py read --out "$OUT"     # network: per-day MODIS searches and reads
    python scripts/sat_observatory/tempcheck.py score --out "$OUT"    # offline

Reads the cached EA lake-days through lake_satellite_temp (seen data; development evidence).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
for p in (HERE, REPO / "scripts", REPO / "scripts" / "lake_algae_sat_eval", REPO / "scripts" / "lake_temp_local_model",
          REPO / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

WB = "GB31247007"            # Windermere north basin
FIRST = "2018-01-01"
SINU = "+proj=sinu +lon_0=0 +x_0=0 +y_0=0 +R=6371007.181 +units=m +no_defs"
PC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token/modiseuwest/modis-061-cogs"
PERSIST_MAX_DAYS = 30
# The MODIS sinusoidal tile h17v03's grid (proj:transform of its items), fixed for every day.
H17V03 = [926.6254331391667, 0.0, -1111950.519767, 0.0, -926.6254331383334, 6671703.118599]
SEED, DRAWS = 20261220, 2000


# --- pure pieces (tested) --------------------------------------------------------------------------------------------

def best_cell(outline_sinu, t: list[float]) -> tuple[int, int, float]:
    """(row, col, water share) of the grid cell holding the largest share of its own area inside the outline."""
    from shapely.geometry import box
    res = abs(t[0])
    minx, miny, maxx, maxy = outline_sinu.bounds
    best = (0, 0, -1.0)
    for r in range(int((t[5] - maxy) // res), int((t[5] - miny) // res) + 1):
        for c in range(int((minx - t[2]) // res), int((maxx - t[2]) // res) + 1):
            x0, y1 = t[2] + c * res, t[5] - r * res
            share = outline_sinu.intersection(box(x0, y1 - res, x0 + res, y1)).area / res**2
            if share > best[2]:
                best = (r, c, share)
    return best


def lst_c(raw: int, qc: int, good_only: bool = False) -> float | None:
    if raw == 0:
        return None
    q = qc & 0b11
    if q > (0 if good_only else 1):
        return None
    return raw * 0.02 - 273.15


def persistence(days: pd.DataFrame, max_days: int = PERSIST_MAX_DAYS) -> np.ndarray:
    """For each lake-day, the lake's previous EA reading if at most max_days old, else NaN. `days` has date and ea."""
    d = days.sort_values("date").reset_index()
    t = pd.to_datetime(d["date"])
    prev = d["ea"].shift(1)
    gap = (t - t.shift(1)).dt.days
    val = np.where(gap <= max_days, prev, np.nan)
    out = np.full(len(days), np.nan)
    out[d["index"].to_numpy()] = val
    return out


def stats(err: np.ndarray) -> dict:
    e = np.asarray(err, float)
    e = e[np.isfinite(e)]
    if not len(e):
        return {"n": 0}
    return {"n": int(len(e)), "bias": round(float(e.mean()), 2), "rmse": round(float(np.sqrt((e**2).mean())), 2),
            "mae": round(float(np.abs(e).mean()), 2), "within_1": round(float((np.abs(e) <= 1).mean()), 3),
            "within_2": round(float((np.abs(e) <= 2).mean()), 3), "abs_p90": round(float(np.percentile(np.abs(e), 90)), 2)}


def rmse_diff_ci(a: np.ndarray, b: np.ndarray, groups: np.ndarray, draws: int = DRAWS, seed: int = SEED):
    """RMSE(a) - RMSE(b) on rows where both are finite, with a bootstrap over groups (calendar years)."""
    ok = np.isfinite(a) & np.isfinite(b)
    a, b, g = a[ok], b[ok], groups[ok]
    if not len(a):
        return None
    f = lambda i: float(np.sqrt((a[i]**2).mean()) - np.sqrt((b[i]**2).mean()))  # noqa: E731
    point = f(np.arange(len(a)))
    ug = np.unique(g)
    idx = {k: np.flatnonzero(g == k) for k in ug}
    rng = np.random.default_rng(seed)
    vals = [f(np.concatenate([idx[k] for k in rng.choice(ug, len(ug))])) for _ in range(draws)]
    return {"n": int(len(a)), "years": int(len(ug)), "diff": round(point, 2),
            "lo": round(float(np.percentile(vals, 2.5)), 2), "hi": round(float(np.percentile(vals, 97.5)), 2)}


# --- stages ----------------------------------------------------------------------------------------------------------

def lake_days() -> pd.DataFrame:
    import lake_satellite_temp as s
    polys = s.outlines()
    d = s.lakedays(polys)
    d = d[d.wb_id == WB].copy()
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d = d.sort_values("date").reset_index(drop=True)
    d["persist"] = persistence(d[["date", "ea"]])
    d = d[d["date"] >= FIRST].reset_index(drop=True)
    d["live"] = np.asarray(s.live_context(d[["wb_id", "date"]]), float)
    return d


def cell_for(t: list[float]):
    import geopandas as gpd
    import shapely
    g = gpd.read_parquet(REPO / "data" / "processed" / "lakes.parquet")
    g = g[g.wb_id == WB].copy()
    g["geometry"] = shapely.make_valid(g.geometry.values)
    o = g.to_crs(SINU).geometry.iloc[0]
    return best_cell(o, t)


def cmd_read(out: Path) -> None:
    import cog
    from satnet import Capped
    days = lake_days()
    net = Capped(out / "ledger.jsonl", max_requests=2500, max_bytes=60 * 1024**2)
    tok = net.get_json(TOKEN)["token"]
    f_out = out / "modis_reads.jsonl"
    done = {json.loads(x)["date"] for x in f_out.read_text().splitlines()} if f_out.exists() else set()
    cell = None
    for d in days["date"]:
        if d in done:
            continue
        res = net.post_json(PC, {"collections": ["modis-11A1-061"], "bbox": [-2.96, 54.37, -2.94, 54.39],
                                 "datetime": f"{d}T00:00:00Z/{d}T23:59:59Z", "limit": 10})
        rows = []
        for it in res.get("features", []):
            if ".h17v03." not in it["id"]:
                continue
            sat = "terra" if it["id"].startswith("MOD") else "aqua"
            a = it["assets"]
            t = H17V03
            if cell is None:
                cell = cell_for(t)
            r, c, share = cell
            vals = {}
            for k in ("LST_Day_1km", "QC_Day", "Day_view_time"):
                u = a[k]["href"]
                fetch = lambda s, e, u=u: net.get_range(f"{u}?{tok}", s, e)  # noqa: E731
                vals[k] = int(cog.read_window(cog.open_cog(fetch), fetch, r, r + 1, c, c + 1)[0, 0])
            rows.append({"date": d, "sat": sat, "id": it["id"], "row": r, "col": c, "water_share": round(share, 3),
                         "raw": vals["LST_Day_1km"], "qc": vals["QC_Day"], "view_time_h": vals["Day_view_time"] * 0.1})
        if not rows:
            rows = [{"date": d, "sat": None}]
        with f_out.open("a") as fh:
            for x in rows:
                fh.write(json.dumps(x) + "\n")
    print(json.dumps({"days": len(days), "requests": net.requests, "MB": round(net.bytes / 1e6, 1), "cell": cell}))


def cmd_score(out: Path) -> None:
    days = lake_days()
    reads = [json.loads(x) for x in (out / "modis_reads.jsonl").read_text().splitlines()]
    res = {"lake": "Windermere (north basin)", "wb_id": WB, "lake_days": int(len(days)),
           "cell_water_share": next((x["water_share"] for x in reads if x.get("sat")), None)}
    years = days["date"].str[:4].to_numpy()
    for sat in ("terra", "aqua"):
        for good in (False, True):
            m = {x["date"]: lst_c(x["raw"], x["qc"], good) for x in reads if x.get("sat") == sat}
            v = np.array([m.get(d) if m.get(d) is not None else np.nan for d in days["date"]], float)
            e_sat = v - days["ea"].to_numpy()
            e_live = days["live"].to_numpy() - days["ea"].to_numpy()
            e_per = days["persist"].to_numpy() - days["ea"].to_numpy()
            has = np.isfinite(v)
            key = f"{sat}_{'good' if good else 'good_or_other'}"
            res[key] = {
                "days_with_value": int(has.sum()),
                "modis": stats(e_sat), "live_same_days": stats(e_live[has]),
                "persistence_same_days": stats(e_per[has & np.isfinite(e_per)]),
                "rmse_modis_minus_live": rmse_diff_ci(e_sat, e_live, years),
                "rmse_modis_minus_persistence": rmse_diff_ci(e_sat, e_per, years),
                # exploratory, chosen after A1: MODIS with its own leave-one-year-out mean gap removed
                "rmse_modis_debiased_minus_live": rmse_diff_ci(debias(e_sat, years), e_live, years),
                "by_season": {s: stats(e_sat[(days["season"] == s).to_numpy()]) for s in ("summer", "winter")},
            }
    res["live_all_days"] = stats(days["live"].to_numpy() - days["ea"].to_numpy())
    res["persistence_all_days"] = stats(days["persist"].to_numpy() - days["ea"].to_numpy())
    (out / "tempcheck.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


def debias(err: np.ndarray, years: np.ndarray) -> np.ndarray:
    out = np.full_like(err, np.nan)
    for y in np.unique(years):
        rest = err[(years != y) & np.isfinite(err)]
        if len(rest):
            out[years == y] = err[years == y] - rest.mean()
    return out


def main(argv: list[str]) -> None:
    a = argparse.ArgumentParser()
    a.add_argument("stage", choices=["read", "score"])
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args(argv)
    {"read": cmd_read, "score": cmd_score}[ns.stage](ns.out)


if __name__ == "__main__":
    main(sys.argv[1:])
