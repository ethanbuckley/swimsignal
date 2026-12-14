"""SEA-LEADS: is the sea temperature for each of the next five days close enough to show
(docs/SEA-TEMP-LEADS-2026-12.md)? Nothing here is fitted; the route and the bar are that statement's.

    uvx --with xarray --with netCDF4 python scripts/sea_temp_check/leads.py fetch-link --out <scratch>/link.nc
    uv run python scripts/sea_temp_check/leads.py score --model ~/dipcast-scratch/sea-temp/model \
        --rows ~/dipcast-scratch/sea-temp/scored_rows.csv --issue ~/dipcast-scratch/sea-temp/daily-probe/probe.nc \
        --link <scratch>/link.nc

`fetch-link` needs the Copernicus Marine login on this machine. `score` writes docs/sea-temp/leads.json and refuses
to run a second time. The shared folders are read, never written.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import check  # noqa: E402  (SEA-TEMP's route: day means, rounding, boxes)

RESULT = REPO / "docs" / "sea-temp" / "leads.json"
WATERS = REPO / "data" / "raw" / "sea_temp_waters.json"
LEADS = (1, 2, 3, 4, 5)
N_BOOT, SEED = 2000, 20261214
WITHIN_2_MIN, BIAS_MAX, DRMSE_UPPER_MAX, LINK_MAX = 0.75, 1.0, 0.25, 0.10
SEASON_MIN_ROWS, SEASON_RMSE_MAX = 100, 2.0
LINK_START, LINK_END = "2026-12-08T00:00:00", "2026-12-13T23:00:00"     # UTC, the held issue's hours
BBOX = {"lat": (49.8, 55.9), "lon": (-6.5, 1.9)}                       # as scripts/make_sea_temp.py


def do_fetch_link(a) -> int:
    if a.out.exists():
        print(f"{a.out} exists")
        return 0
    cmd = ["uvx", "copernicusmarine", "subset", "--dataset-id", check.DATASET, "--variable", "thetao",
           "--minimum-latitude", str(BBOX["lat"][0]), "--maximum-latitude", str(BBOX["lat"][1]),
           "--minimum-longitude", str(BBOX["lon"][0]), "--maximum-longitude", str(BBOX["lon"][1]),
           "--start-datetime", LINK_START, "--end-datetime", LINK_END,
           "--output-directory", str(a.out.parent), "--output-filename", a.out.name]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not a.out.exists():
        print(f"subset failed\n{(r.stdout + r.stderr)[-600:]}", file=sys.stderr)
        return 1
    print(f"{a.out.name}: {a.out.stat().st_size / 1e6:.0f} MB")
    return 0


# ------------------------------------------------------------------ Part A
def water_days(model: Path) -> dict[str, pd.Series]:
    """Each checked coastal water's UK day means (unrounded) at its frozen square, over the whole archive."""
    ws = json.loads(WATERS.read_text())["waters"]
    out, cache = {}, {}
    for k, w in ws.items():
        la, lo = check.box_of(w["lat"], w["lon"])
        # the square was picked in the box of the beach's sampling point, which may be a neighbour (boxes overlap)
        for cand in [(la + a * check.BOX, lo + b * check.BOX) for a in (0, -1, 1) for b in (0, -1, 1)]:
            f = check.box_file(model, *cand, ".npz")
            if not f.exists():
                continue
            if f not in cache:
                cache.clear()
                cache[f] = np.load(f)
            z = cache[f]
            i = int(np.abs(z["latitude"] - w["lat"]).argmin())
            j = int(np.abs(z["longitude"] - w["lon"]).argmin())
            if abs(z["latitude"][i] - w["lat"]) < 0.001 and abs(z["longitude"][j] - w["lon"]) < 0.001:
                out[k] = check.daily_values(z["time"], z["thetao"][:, i, j])["mean"]
                break
    return out


def boot_diff(groups: np.ndarray, e0: np.ndarray, ek: np.ndarray, n: int = N_BOOT, seed: int = SEED):
    """95% interval of RMSE(ek) - RMSE(e0), paired rows, resampling whole waters."""
    rng = np.random.default_rng(seed)
    keys, inv = np.unique(groups, return_inverse=True)
    s0, sk = np.bincount(inv, weights=e0 ** 2), np.bincount(inv, weights=ek ** 2)
    c = np.bincount(inv)
    d = rng.integers(0, len(keys), size=(n, len(keys)))
    cc = c[d].sum(1)
    diff = np.sqrt(sk[d].sum(1) / cc) - np.sqrt(s0[d].sum(1) / cc)
    return float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))


def part_a(rows: pd.DataFrame, days: dict[str, pd.Series]) -> tuple[pd.DataFrame, dict]:
    counts = {"rows_in": int(len(rows))}
    rows = rows[rows["water"].isin(days)].copy()
    counts["rows_with_square"] = int(len(rows))
    for k in (0, *LEADS):
        rows[f"m{k}"] = [days[w].get(t - pd.Timedelta(days=k), np.nan) for w, t in zip(rows["water"], rows["date"],
                                                                                        strict=True)]
    keep = rows[[f"m{k}" for k in (0, *LEADS)]].notna().all(axis=1)
    counts["rows_lost_no_earlier_day"] = int((~keep).sum())
    rows = rows[keep].copy()
    counts["rows_scored"] = int(len(rows))
    counts["waters"] = int(rows["water"].nunique())
    for k in (0, *LEADS):
        rows[f"p{k}"] = check.round_half_up(rows[f"m{k}"])
        rows[f"e{k}"] = rows[f"p{k}"] - rows["temp"]
    # today's figure on these rows must be the 7 Dec check's own
    counts["p0_matches_7_dec"] = float(np.mean(rows["p0"].to_numpy() == rows["shown"].to_numpy()))
    return rows, counts


def lead_metrics(rows: pd.DataFrame, k: int) -> dict:
    e0, ek = rows["e0"].to_numpy(), rows[f"e{k}"].to_numpy()
    m = check.metrics(ek)
    m["rmse_today_same_rows"] = float(np.sqrt(np.mean(e0 ** 2)))
    m["d_rmse"] = m["rmse"] - m["rmse_today_same_rows"]
    if k:
        m["d_rmse_interval"] = list(boot_diff(rows["water"].to_numpy(), e0, ek))
        m["same_as_today"] = float(np.mean(rows[f"p{k}"] == rows["p0"]))
    m["unrounded"] = check.metrics(rows[f"m{k}"] - rows["temp"])
    return m


def seasons(rows: pd.DataFrame, k: int) -> dict:
    out = {}
    summer = rows["date"].dt.month.isin(check.SUMMER)
    for name, keep in (("may_sep", summer), ("oct_apr", ~summer)):
        r = rows[keep]
        m = check.metrics(r[f"e{k}"]) if len(r) else {"rows": 0}
        m["waters"] = int(r["water"].nunique())
        m["line"] = ("not checked in these months" if len(r) < SEASON_MIN_ROWS
                     else "shown" if m["rmse"] <= SEASON_RMSE_MAX else "not shown")
        out[name] = m
    return out


# ------------------------------------------------------------------ Part B
def part_b(issue: Path, link: Path) -> dict:
    import xarray as xr
    ws = json.loads(WATERS.read_text())["waters"]

    def per_water(f: Path) -> dict[str, pd.Series]:
        with xr.open_dataset(f) as ds:
            da = ds["thetao"]
            if "depth" in da.dims:
                da = da.isel(depth=0)
            lat, lon, arr, t = ds["latitude"].to_numpy(), ds["longitude"].to_numpy(), da.to_numpy(), ds["time"].to_numpy()
        out = {}
        for k, w in ws.items():
            i, j = int(np.abs(lat - w["lat"]).argmin()), int(np.abs(lon - w["lon"]).argmin())
            if abs(lat[i] - w["lat"]) < 0.005 and abs(lon[j] - w["lon"]) < 0.01:
                out[k] = check.daily_values(t, arr[:, i, j])["mean"]
        return out

    fc, an = per_water(issue), per_water(link)
    day0 = min(min(s.index) for s in fc.values() if len(s))
    res = {"issue": "7 Dec 2026 bulletin, fetched 8 Dec 00:00 UTC", "page_today": str(day0.date())}
    for k in LEADS:
        d = day0 + pd.Timedelta(days=k)
        f_k, f_0, a = [], [], []
        for w in fc:
            if w in an and d in fc[w].index and day0 in fc[w].index and d in an[w].index:
                f_k.append(fc[w][d])
                f_0.append(fc[w][day0])
                a.append(an[w][d])
        f_k, f_0, a = map(np.asarray, (f_k, f_0, a))
        if not len(a):
            res[str(k)] = {"squares": 0, "holds": None}
            continue
        r_fc, r_p = float(np.sqrt(np.mean((f_k - a) ** 2))), float(np.sqrt(np.mean((f_0 - a) ** 2)))
        res[str(k)] = {"day": str(d.date()), "squares": int(len(a)), "rms_forecast": r_fc, "rms_today_carried": r_p,
                       "diff": r_fc - r_p, "bias_forecast": float(np.mean(f_k - a)),
                       "shown_equal": float(np.mean(check.round_half_up(f_k) == check.round_half_up(a))),
                       "holds": r_fc <= r_p + LINK_MAX}
    return res


def do_score(a) -> int:
    if RESULT.exists():
        raise SystemExit(f"{RESULT} exists: the read has been run once already")
    rows = pd.read_csv(a.rows, parse_dates=["date"])
    est = rows[rows["kind"] == "estuary"]
    rows = rows[rows["kind"] == "coast"]
    days = water_days(a.model)
    scored, counts = part_a(rows, days)
    link = part_b(a.issue, a.link)
    result = {"made_at": datetime.now(UTC).isoformat(timespec="seconds"), "statement": "docs/SEA-TEMP-LEADS-2026-12.md",
              "counts": counts, "today": lead_metrics(scored, 0), "link": link, "leads": {}}
    shown_to = 0
    for k in LEADS:
        m = lead_metrics(scored, k)
        c = {"1_within_2": m["within_2"] >= WITHIN_2_MIN, "2_bias": abs(m["bias"]) <= BIAS_MAX,
             "3_not_worse": m["d_rmse_interval"][1] <= DRMSE_UPPER_MAX, "4_link": bool(link[str(k)]["holds"])}
        m["conditions"], m["verdict"] = c, "pass" if all(c.values()) else "fail"
        m["seasons"] = seasons(scored, k)
        m["by_month"] = {int(mo): check.metrics(g[f"e{k}"]) for mo, g in scored.groupby(scored["date"].dt.month)}
        result["leads"][str(k)] = m
        if m["verdict"] == "pass" and shown_to == k - 1:
            shown_to = k
    result["days_ahead_shown"] = shown_to
    # estuaries, reported only (their waters are not in sea_temp_waters.json, so none score here)
    result["estuary_rows_with_square"] = int(est["water"].isin(days).sum())
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(result, indent=1, default=str) + "\n")
    print(json.dumps({"days_ahead_shown": shown_to, **{k: v["verdict"] for k, v in result["leads"].items()}}))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fetch-link")
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("score")
    for x in ("model", "rows", "issue", "link"):
        p.add_argument(f"--{x}", type=Path, required=True)
    a = ap.parse_args()
    return {"fetch-link": do_fetch_link, "score": do_score}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
