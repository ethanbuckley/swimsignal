"""The ERA5-Land 1991-2020 7-day rain norm and its checks N1 and N2 (docs/ERA5-LAND-POINT-NORM-2026-12.md).

Written 20 December 2026, after the point download began and before any norm, class or comparison was computed. The
bars are the plan's, fixed on 19 December. One choice is stated here before scoring: the norm is built from the
unrounded hourly values in the raw CSVs. Rounding each hour to 0.1 mm, as the cache-shaped files do, drops about 6%
of a drizzly month (January 2020 at 50.4, -3.7: 77.5 mm unrounded, 72.6 mm rounded; 569 of 744 hours under 0.05 mm).

    python scripts/era5land/validate_norm.py --points <points out> --gauges-out <scratch> --readout <json>
        [--fetch]   # without it, nothing is sent and missing inputs stop the run

Requests with --fetch: Open-Meteo forecast API, past 31 days, 50 squares a call (N1, 2 calls); EA Hydrology station
list (1) and one daily series a gauge (N2, about 82). Nothing on the site changes.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.modules.pop("fetch", None)
import points  # noqa: E402

NORM_YEARS = range(1991, 2021)
MIN_YEARS = 28
MIN_HOUR_SHARE = 0.95
HALF_WINDOW = 15
LOW, HIGH = 25, 75
GAUGE_MIN_YEARS = 10
N2_YEARS = range(2021, 2026)
BOOT, SEED = 2000, 20261220
OM = "https://api.open-meteo.com/v1/forecast"
HYD = "https://environment.data.gov.uk/hydrology"
UA = {"User-Agent": "swimsignal-research (ERA5-Land norm check)"}


# ------------------------------------------------------------------ the norm
def hourly(raw: Path) -> pd.Series:
    """Unrounded hourly mm, labelled by the hour's end (UTC); missing hours NaN."""
    frame, _ = points.read_point(raw.read_text())
    h, _ = points.to_hourly_mm(frame, step=0)
    return h.set_index("time")["precip_mm"]


def days(h: pd.Series, end_hour: int = 0) -> pd.Series:
    """Daily totals for days ending at end_hour UTC (0: calendar UTC days; 9: the EA's 09:00 to 09:00), labelled by the
    date the day ends on for 9 and by its own date for 0. NaN where any hour is missing."""
    shift = pd.Timedelta(hours=end_hour, minutes=1)
    lab = (h.index - shift).normalize() + (pd.Timedelta(days=1) if end_hour else pd.Timedelta(0))
    g = h.groupby(lab)
    tot, n = g.sum(min_count=1), g.count()
    tot[n < 24] = np.nan
    tot.index = tot.index.tz_localize(None)
    return tot.asfreq("D")


def weeks(d: pd.Series) -> pd.Series:
    return d.rolling(7, min_periods=7).sum()


def good_years(h: pd.Series) -> list[int]:
    have = h.notna().groupby(h.index.year).sum()
    want = pd.Series({y: 24 * (366 if pd.Timestamp(f"{y}-12-31").dayofyear == 366 else 365) for y in have.index})
    return [int(y) for y in have.index if y in NORM_YEARS and have[y] >= MIN_HOUR_SHARE * want[y]]


def cut_points(wk: pd.Series, years: list[int]) -> pd.DataFrame | None:
    """25th and 75th percentile for each day of year (1 to 366), from 7-day totals in `years` ending within
    HALF_WINDOW days of that date. None if fewer than MIN_YEARS years qualify."""
    if len(years) < MIN_YEARS:
        return None
    w = wk[wk.index.year.isin(years)].dropna()
    doy = w.index.dayofyear.to_numpy()
    v = w.to_numpy()
    rows = []
    for k in range(1, 367):
        dd = np.abs(doy - k)
        dd = np.minimum(dd, 366 - dd)
        ref = v[dd <= HALF_WINDOW]
        rows.append((k, *np.percentile(ref, [LOW, HIGH])))
    return pd.DataFrame(rows, columns=["doy", "p25", "p75"]).set_index("doy")


def klass(v: float, cut: pd.DataFrame, when: pd.Timestamp) -> str | None:
    if not np.isfinite(v):
        return None
    lo, hi = cut.loc[when.dayofyear]
    return "drier" if v < lo else "wetter" if v > hi else "same"


# ------------------------------------------------------------------ N1: the live estimate
def live_hourly(squares: pd.DataFrame, cache: Path, fetch: bool) -> dict[str, pd.Series]:
    f = cache / "live_past31.json"
    if not f.exists():
        if not fetch:
            raise SystemExit(f"{f} missing; rerun with --fetch (2 Open-Meteo calls)")
        import httpx
        out = []
        for i in range(0, len(squares), 50):
            part = squares.iloc[i:i + 50]
            r = httpx.get(OM, params={"latitude": ",".join(f"{x:.3f}" for x in part.cell_lat),
                                      "longitude": ",".join(f"{x:.3f}" for x in part.cell_lon),
                                      "hourly": "precipitation", "past_days": 31, "forecast_days": 1, "timezone": "UTC"},
                          headers=UA, timeout=120)
            r.raise_for_status()
            j = r.json()
            out.extend(j if isinstance(j, list) else [j])
            time.sleep(2)
        f.write_text(json.dumps({"fetched_at": pd.Timestamp.now("UTC").isoformat(), "keys": list(squares.key), "data": out}))
    doc = json.loads(f.read_text())
    res = {}
    for k, j in zip(doc["keys"], doc["data"]):
        # Open-Meteo's precipitation at t is the hour before t: the same hour-ending label as ERA5-Land's.
        s = pd.Series(j["hourly"]["precipitation"], index=pd.to_datetime(j["hourly"]["time"], utc=True), dtype=float)
        res[k] = s[s.index <= pd.Timestamp(doc["fetched_at"])]
    return res


def n1(era: dict[str, pd.Series], cuts: dict[str, pd.DataFrame], live: dict[str, pd.Series]) -> dict:
    rows = []
    for k, le in live.items():
        if k not in era or cuts.get(k) is None:
            continue
        a, b = weeks(days(era[k])), weeks(days(le))
        j = pd.concat([a.rename("era"), b.rename("live")], axis=1).dropna()
        for t, r in j.iterrows():
            rows.append({"square": k, "end": t, "era": r.era, "live": r.live,
                         "era_class": klass(r.era, cuts[k], t), "live_class": klass(r.live, cuts[k], t)})
    df = pd.DataFrame(rows)
    if df.empty:
        return {"square_weeks": 0}
    ratio = float(df.live.sum() / df.era.sum()) if df.era.sum() else None
    agree = float((df.era_class == df.live_class).mean())
    return {"square_weeks": int(len(df)), "squares": int(df.square.nunique()),
            "weeks_end": [str(df.end.min().date()), str(df.end.max().date())],
            "pooled_ratio_live_to_era5land": round(ratio, 3) if ratio else None,
            "class_agreement": round(agree, 3),
            "bars": {"ratio_0.90_to_1.10": bool(ratio and 0.90 <= ratio <= 1.10), "agreement_ge_0.80": agree >= 0.80}}


# ------------------------------------------------------------------ N2: EA gauges
def gauge_measures(cache: Path, fetch: bool) -> dict[str, str]:
    f = cache / "hydrology_rain_stations.json"
    if not f.exists():
        if not fetch:
            raise SystemExit(f"{f} missing; rerun with --fetch")
        import httpx
        r = httpx.get(f"{HYD}/id/stations", params={"observedProperty": "rainfall", "_limit": 5000}, headers=UA, timeout=180)
        r.raise_for_status()
        f.write_text(r.text)
    out = {}
    for s in json.loads(f.read_text())["items"]:
        ref = str(s.get("stationReference") or s.get("wiskiID") or "")
        for m in s.get("measures") or []:
            mid = str(m.get("@id", "")).rsplit("/", 1)[-1]
            if mid.endswith("-rainfall-t-86400-mm-qualified") and ref:
                out.setdefault(ref, mid)
    return out


def gauge_days(measure: str, cache: Path, fetch: bool) -> pd.Series:
    f = cache / "gauges" / f"{measure}.json"
    if not f.exists():
        if not fetch:
            raise SystemExit(f"{f} missing; rerun with --fetch")
        import httpx
        f.parent.mkdir(parents=True, exist_ok=True)
        r = httpx.get(f"{HYD}/id/measures/{measure}/readings",
                      params={"mineq-date": "1990-12-25", "maxeq-date": "2025-12-31", "_limit": 20000}, headers=UA, timeout=300)
        r.raise_for_status()
        f.write_text(r.text)
        time.sleep(1.0)
    items = json.loads(f.read_text()).get("items") or []
    rows = {pd.Timestamp(x["date"]): float(x["value"]) for x in items
            if x.get("value") is not None and str(x.get("quality", "")).lower() not in ("missing", "rejected", "suspect")}
    return pd.Series(rows, dtype=float).sort_index().asfreq("D")


def gauge_class(gw: pd.Series, when: pd.Timestamp) -> str | None:
    """Against the gauge's own other years (leave this year out), at least GAUGE_MIN_YEARS of them."""
    w = gw.dropna()
    other = w[w.index.year != when.year]
    if other.index.year.nunique() < GAUGE_MIN_YEARS or when not in w.index:
        return None
    doy = other.index.dayofyear.to_numpy()
    dd = np.abs(doy - when.dayofyear)
    dd = np.minimum(dd, 366 - dd)
    lo, hi = np.percentile(other.to_numpy()[dd <= HALF_WINDOW], [LOW, HIGH])
    v = w[when]
    return "drier" if v < lo else "wetter" if v > hi else "same"


def n2(era: dict[str, pd.Series], squares: pd.DataFrame, table: dict, cache: Path, fetch: bool) -> tuple[dict, pd.DataFrame]:
    gm = gauge_measures(cache, fetch)
    ends = pd.date_range("2021-01-07", "2025-12-31", freq="7D")
    rows, skipped = [], {}
    cut9: dict[str, pd.DataFrame | None] = {}
    place_sq = {p: r.key for r in squares.itertuples() for p in r.places}
    for place, near in sorted(table["places"].items()):
        k = place_sq.get(place)
        if k not in era:
            skipped[place] = "no ERA5-Land square"
            continue
        m = gm.get(near[0])
        if not m:
            skipped[place] = "no Hydrology daily series"
            continue
        if k not in cut9:
            ew9 = weeks(days(era[k], 9))
            cut9[k] = (cut_points(ew9, good_years(era[k])), ew9)
        cut, ew = cut9[k]
        if cut is None:
            skipped[place] = "under 28 norm years"
            continue
        gw = weeks(gauge_days(m, cache, fetch))
        if gw.dropna().index.year.nunique() < GAUGE_MIN_YEARS + 1:
            skipped[place] = "gauge under 10 other years"
            continue
        for e in ends:
            if e not in ew.index or not np.isfinite(ew.get(e, np.nan)):
                continue
            g = gauge_class(gw, e)
            c = klass(float(ew[e]), cut, e)
            if g and c:
                rows.append({"place": place, "gauge": near[0], "km": near[1], "end": e.date().isoformat(), "year": e.year,
                             "era_class": c, "gauge_class": g, "era_mm": round(float(ew[e]), 1), "gauge_mm": round(float(gw[e]), 1)})
    df = pd.DataFrame(rows)
    if df.empty:
        return {"weeks": 0, "skipped": skipped}, df
    agree = df.era_class == df.gauge_class
    rng = np.random.default_rng(SEED)
    ids = df.place.unique()
    by = {i: agree[df.place == i].to_numpy() for i in ids}
    boot = [np.concatenate([by[i] for i in rng.choice(ids, len(ids))]).mean() for _ in range(BOOT)]
    out = {"places": int(len(ids)), "gauges": int(df.gauge.nunique()), "weeks": int(len(df)),
           "skipped": {v: sum(1 for x in skipped.values() if x == v) for v in set(skipped.values())},
           "agreement": round(float(agree.mean()), 3),
           "agreement_ci95": [round(float(np.percentile(boot, 2.5)), 3), round(float(np.percentile(boot, 97.5)), 3)],
           "by_year": {int(y): round(float(agree[df.year == y].mean()), 3) for y in sorted(df.year.unique())},
           "crosstab_era_then_gauge": {a: {b: int(v) for b, v in r.items()} for a, r in pd.crosstab(df.era_class, df.gauge_class).iterrows()},
           "median_ratio_era_to_gauge": round(float((df.era_mm / df.gauge_mm.replace(0, np.nan)).median()), 2)}
    for word in ("wetter", "drier"):
        said = df[df.era_class == word]
        other = "drier" if word == "wetter" else "wetter"
        out[f"{word}_said"] = int(len(said))
        out[f"{word}_precision"] = round(float((said.gauge_class == word).mean()), 3) if len(said) else None
        out[f"{word}_but_gauge_{other}"] = round(float((said.gauge_class == other).mean()), 3) if len(said) else None
    out["bars"] = {"agreement_ge_0.70": out["agreement"] >= 0.70, "ci_low_ge_0.65": out["agreement_ci95"][0] >= 0.65,
                   "wetter_precision_ge_0.70": (out["wetter_precision"] or 0) >= 0.70,
                   "wetter_but_drier_le_0.03": (out["wetter_but_gauge_drier"] if out["wetter_but_gauge_drier"] is not None else 1) <= 0.03,
                   "drier_precision_ge_0.70": (out["drier_precision"] or 0) >= 0.70,
                   "drier_but_wetter_le_0.03": (out["drier_but_gauge_wetter"] if out["drier_but_gauge_wetter"] is not None else 1) <= 0.03,
                   "each_year_ge_0.60": all(v >= 0.60 for v in out["by_year"].values())}
    return out, df


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--points", type=Path, required=True, help="points.py's --out folder")
    ap.add_argument("--gauges-out", type=Path, required=True, help="scratch folder for N1 and N2 inputs")
    ap.add_argument("--readout", type=Path, required=True)
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args(argv)
    a.gauges_out.mkdir(parents=True, exist_ok=True)
    squares = points.place_squares()
    era, cuts, years = {}, {}, {}
    for r in squares.itertuples():
        f = points.raw_file(a.points, r.key)
        if f.exists():
            era[r.key] = hourly(f)
            years[r.key] = good_years(era[r.key])
            cuts[r.key] = cut_points(weeks(days(era[r.key])), years[r.key])
    table = json.loads((ROOT / "data" / "processed" / "place_rain_gauges.v1.json").read_text())
    live = live_hourly(squares[squares.key.isin(list(era))], a.gauges_out, a.fetch)
    r1 = n1(era, cuts, live)
    r2, df = n2(era, squares, table, a.gauges_out, a.fetch)
    out = {"record": "docs/ERA5-LAND-POINT-NORM-2026-12.md", "label": "Development check of a 1991-2020 norm; nothing on the site",
           "squares_listed": int(len(squares)), "squares_downloaded": len(era),
           "squares_with_norm": int(sum(c is not None for c in cuts.values())),
           "norm": {"years": [NORM_YEARS[0], NORM_YEARS[-1]], "min_years": MIN_YEARS, "half_window_days": HALF_WINDOW,
                    "percentiles": [LOW, HIGH], "values": "unrounded hourly"},
           "N1": r1, "N2": r2}
    out["passes"] = bool(r1.get("bars") and all(r1["bars"].values()) and r2.get("bars") and all(r2["bars"].values()))
    a.readout.write_text(json.dumps(out, indent=1, default=str) + "\n")
    if len(df):
        df.to_csv(a.gauges_out / "n2_weeks.csv", index=False)
    print(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
