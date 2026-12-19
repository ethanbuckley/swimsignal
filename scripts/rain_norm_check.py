"""The 7-day rain norm check (docs/RAIN-NORM-CHECK-2026-12.md): does the cached archive rain at a place, classed
drier / usual / wetter against its own seasonal norm, agree with the nearest EA gauge classed against the gauge's own?

Reads the cached archive rain (read-only), the place-to-gauge table from PR #1045 and the Hydrology API's station
list; fetches each needed gauge's daily totals once into --out (one request a gauge, OGL). Writes the readout JSON.

    python scripts/rain_norm_check.py --gauges place_rain_gauges.v1.json --hydrology stations.json --out DIR
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIRS = ("rain", "rain_multi", "rain_nine")
YEARS = (2023, 2024, 2025)
HALF_WINDOW = 15
LOW, HIGH = 25, 75
HYD = "https://environment.data.gov.uk/hydrology/id/measures/{m}/readings"
BOOT = 2000


def cell(x: float) -> str:
    return f"{round(round(x / 0.1) * 0.1, 3) + 0.0:.3f}"


def archive_files(cache: Path) -> dict[tuple[str, str], dict[int, Path]]:
    out: dict[tuple[str, str], dict[int, Path]] = defaultdict(dict)
    for d in CACHE_DIRS:
        for f in (cache / d).glob("archive_*.parquet"):
            m = re.match(r"archive_(-?[\d.]+)_(-?[\d.]+)_(\d{4})\.parquet$", f.name)
            if m:
                out[(m.group(1), m.group(2))].setdefault(int(m.group(3)), f)
    return out


def model_days(files: dict[int, Path]) -> pd.Series:
    """Daily totals, 09:00 to 09:00 UTC, labelled by the day the period ends (the EA's convention)."""
    s = pd.concat([pd.read_parquet(f, columns=["time", "precip_mm"]).set_index("time")["precip_mm"] for f in files.values()]).sort_index()
    s = s[~s.index.duplicated()]
    # An hour stamped t is the rain in the hour before t; the day ending 09:00 on D holds stamps 10:00 D-1 .. 09:00 D.
    day = (s.index - pd.Timedelta(hours=9, minutes=1)).normalize() + pd.Timedelta(days=1)
    g = s.groupby(day)
    tot, n = g.sum(min_count=1), g.count()
    tot[n < 24] = np.nan
    tot.index = tot.index.tz_localize(None) if tot.index.tz is not None else tot.index
    return tot


def week_totals(daily: pd.Series) -> pd.Series:
    daily = daily.asfreq("D")
    return daily.rolling(7, min_periods=7).sum()


def classes(weeks: pd.Series, ends: list[pd.Timestamp]) -> dict[pd.Timestamp, str]:
    """Each end date's class against the other years' 7-day totals within HALF_WINDOW days of its date."""
    w = weeks.dropna()
    doy = w.index.dayofyear.to_numpy()
    yr = w.index.year.to_numpy()
    out = {}
    for e in ends:
        if e not in w.index:
            continue
        d = np.abs(doy - e.dayofyear)
        d = np.minimum(d, 366 - d)
        ref = w.to_numpy()[(d <= HALF_WINDOW) & (yr != e.year)]
        if len(ref) < 20:
            continue
        lo, hi = np.percentile(ref, [LOW, HIGH])
        v = w[e]
        out[e] = "drier" if v < lo else "wetter" if v > hi else "usual"
    return out


def fetch_gauge(measure: str, out: Path) -> pd.Series:
    f = out / f"{measure}.json"
    if not f.exists():
        import httpx
        r = httpx.get(HYD.format(m=measure), params={"mineq-date": "2019-12-01", "maxeq-date": "2025-12-31", "_limit": 5000},
                      headers={"User-Agent": "swimsignal-build"}, timeout=120)
        r.raise_for_status()
        f.write_text(r.text)
        time.sleep(1.0)
    items = json.loads(f.read_text()).get("items") or []
    rows = {pd.Timestamp(x["date"]): float(x["value"]) for x in items
            if x.get("value") is not None and str(x.get("quality", "")).lower() not in ("missing", "rejected")}
    return pd.Series(rows, dtype=float).sort_index()


def hydrology_measures(stations: list[dict]) -> dict[str, str]:
    out = {}
    for s in stations:
        ref = str(s.get("stationReference") or s.get("wiskiID") or "")
        for m in s.get("measures") or []:
            mid = str(m.get("@id", "")).rsplit("/", 1)[-1]
            if mid.endswith("-rainfall-t-86400-mm-qualified") and ref:
                out.setdefault(ref, mid)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gauges", type=Path, required=True)
    ap.add_argument("--hydrology", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cache", type=Path, default=ROOT / "data" / "cache")
    ap.add_argument("--readout", type=Path, default=ROOT / "docs" / "RAIN-NORM-CHECK-2026-12-readout.json")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    table = json.loads(a.gauges.read_text())
    hm = hydrology_measures(json.loads(a.hydrology.read_text())["items"])
    files = archive_files(a.cache)
    places = [r for f in ("spots.csv", "spots-osm.csv") for r in csv.DictReader((ROOT / f).open())]
    rows, skipped, requests = [], defaultdict(list), 0
    for p in places:
        near = table["places"].get(p["id"])
        k = (cell(float(p["lat"])), cell(float(p["lon"])))
        yrs = {y: f for y, f in files.get(k, {}).items() if y <= 2025}
        if not near:
            skipped["no gauge"].append(p["id"])
            continue
        if len(yrs) < 3:
            skipped["under 3 years"].append(p["id"])
            continue
        m = hm.get(near[0])
        if not m:
            skipped["no hydrology daily"].append(p["id"])
            continue
        if not (a.out / f"{m}.json").exists():
            requests += 1
        try:
            g = fetch_gauge(m, a.out)
        except Exception as e:  # noqa: BLE001
            skipped["fetch failed"].append(f"{p['id']}: {e}")
            continue
        md = model_days(yrs)
        lo_year = max(min(yrs), int(g.index.min().year) if len(g) else 9999)
        md = md[md.index.year >= lo_year]
        g = g[(g.index.year >= lo_year) & (g.index.year <= max(yrs))]
        mw, gw = week_totals(md), week_totals(g)
        ends = [e for e in pd.date_range("2023-01-08", "2025-12-31", freq="7D") if e.year in yrs]
        mc, gc = classes(mw, ends), classes(gw, ends)
        both = sorted(set(mc) & set(gc))
        if not both:
            skipped["no common weeks"].append(p["id"])
            continue
        for e in both:
            rows.append({"place": p["id"], "gauge": near[0], "km": near[1], "end": e.date().isoformat(), "year": e.year,
                         "model": mc[e], "gauge_class": gc[e], "model_mm": round(float(mw[e]), 1), "gauge_mm": round(float(gw[e]), 1)})
    df = pd.DataFrame(rows)
    agree = (df.model == df.gauge_class)
    rng = np.random.default_rng(20261219)
    ids = df.place.unique()
    by = {i: agree[df.place == i].to_numpy() for i in ids}
    boot = [np.concatenate([by[i] for i in rng.choice(ids, len(ids))]).mean() for _ in range(BOOT)]
    wet = df[df.model == "wetter"]
    dry = df[df.model == "drier"]
    tab = pd.crosstab(df.model, df.gauge_class).to_dict()
    readout = {
        "record": "docs/RAIN-NORM-CHECK-2026-12.md", "places": int(len(ids)), "weeks": int(len(df)),
        "gauge_requests": requests, "skipped": {k: len(v) for k, v in skipped.items()},
        "agreement": round(float(agree.mean()), 3),
        "agreement_ci95": [round(float(np.percentile(boot, 2.5)), 3), round(float(np.percentile(boot, 97.5)), 3)],
        "chance_if_unrelated": 0.375,
        "wetter_said": int(len(wet)),
        "wetter_precision": round(float((wet.gauge_class == "wetter").mean()), 3) if len(wet) else None,
        "wetter_but_gauge_drier": round(float((wet.gauge_class == "drier").mean()), 3) if len(wet) else None,
        "drier_said": int(len(dry)),
        "drier_precision": round(float((dry.gauge_class == "drier").mean()), 3) if len(dry) else None,
        "drier_but_gauge_wetter": round(float((dry.gauge_class == "wetter").mean()), 3) if len(dry) else None,
        "by_year": {int(y): round(float(agree[df.year == y].mean()), 3) for y in sorted(df.year.unique())},
        "confusion_gauge_class_then_model_class": {c: {r: int(v) for r, v in col.items()} for c, col in tab.items()},
        "median_abs_diff_mm": round(float((df.model_mm - df.gauge_mm).abs().median()), 1),
        "median_ratio_model_to_gauge": round(float((df.model_mm / df.gauge_mm.replace(0, np.nan)).median()), 2),
    }
    bars = {"agreement_ge_0.70": readout["agreement"] >= 0.70, "ci_low_ge_0.65": readout["agreement_ci95"][0] >= 0.65,
            "wetter_precision_ge_0.70": (readout["wetter_precision"] or 0) >= 0.70,
            "wetter_but_drier_le_0.03": (readout["wetter_but_gauge_drier"] if readout["wetter_but_gauge_drier"] is not None else 1) <= 0.03,
            "each_year_ge_0.60": all(v >= 0.60 for v in readout["by_year"].values())}
    readout["bars"] = bars
    readout["passes"] = all(bars.values())
    a.readout.write_text(json.dumps(readout, indent=1) + "\n")
    df.to_csv(a.out / "weeks.csv", index=False)
    print(json.dumps(readout, indent=1), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
