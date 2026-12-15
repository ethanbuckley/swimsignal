"""ml-combined-v3's new inputs: river level at the gauge the build would pick, and sunshine and air temperature
(docs/ML-COMBINED-V3-2026-12.md). Positions, gauges and weather only: nothing here opens an E. coli result.

    export V3_SCRATCH=<scratch folder outside the main checkout>
    python scripts/ml_combined/v3_inputs.py places     # every place v3 is fitted, tuned or read on, with its years
    python scripts/ml_combined/v3_inputs.py stations   # two station lists (EA flood-monitoring level, EA Hydrology level)
    python scripts/ml_combined/v3_inputs.py gauges     # each place's gauge, as the build picks it, and its usual range
    python scripts/ml_combined/v3_inputs.py size       # the level and weather requests, before any is made
    python scripts/ml_combined/v3_inputs.py level      # EA Hydrology 15-minute level, one gauge-season a request
    python scripts/ml_combined/v3_inputs.py weather    # Open-Meteo archive (best_match) shortwave and air temperature
    python scripts/ml_combined/v3_inputs.py datum      # the archive level against the live feed's, at a few gauges

Places: RIVER-UNSEEN's 59 kept points, the 226 points of the unseen set (both halves; the held-back half's results are
never opened here, only its positions and sample years), and England's 20 river bathing waters. The years come from
the sealed table's year column (SAFE_COLS, no result) and the bench rows' season column.

The gauge rule is the build's (flows.station_pick): the closest flood-monitoring level station with a stage scale
within 15 km, one on the place's own river first, the place's river being its snapped watercourse (spots.csv's
`river` at a bathing water, as build_site.attach_river_levels passes it). Distances and ranks as station_pick computes
them. The level is the build's index: (level - typical low) / (typical high - typical low), from the stage scale.

Requests: environment.data.gov.uk over https, one in flight, PACE_EA_S apart, stop at the first 403 or 429;
archive-api.open-meteo.com, ten cells a request, PACE_OM_S apart, stop at the first refusal. Every answer is kept in
the scratch cache and every request logged to docs/ml-combined/v3/fetch_log.jsonl. Data: Environment Agency (OGL
v3.0); Open-Meteo (CC BY 4.0).
"""
from __future__ import annotations

import io
import json
import math
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(HERE))

OUT = REPO / "docs" / "ml-combined" / "v3"
UNSEEN = REPO / "docs" / "ml-combined" / "v2-live-unseen"
POINTS = REPO / "docs" / "river-unseen" / "points.csv"
SAFE_COLS = ["id", "point", "time", "year", "month", "material", "purpose_code", "kept", "span"]
UA = {"User-Agent": "swimsignal-research (ml-combined-v3)"}
FM = "https://environment.data.gov.uk/flood-monitoring"
HY = "https://environment.data.gov.uk/hydrology"
OM_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
DIST_KM = 15                       # the build's attach_river_levels asks station_pick for 15 km
WINDOW = ("04-27", "09-30")        # May to September, and the 48 hours before 1 May with a day to spare
WEATHER_VARS = "shortwave_radiation,temperature_2m"
PACE_EA_S = 1.0
PACE_OM_S = 3.0
CAP_EA = 1500                      # requests per run, all EA kinds together
CAP_OM_WEIGHT = 2600.0             # weighted Open-Meteo calls per run (statement: spare calls only)
OM_BATCH = 10


def scratch() -> Path:
    v = os.environ.get("V3_SCRATCH")
    if not v:
        raise SystemExit("set V3_SCRATCH to a scratch folder outside the main checkout")
    import fingerprint as fp
    if str(Path(v).resolve()).startswith(str(fp.main_checkout().resolve())):
        raise SystemExit("V3_SCRATCH is inside the main checkout")
    p = Path(v)
    p.mkdir(parents=True, exist_ok=True)
    return p


def private() -> Path:
    import fingerprint as fp
    return fp.main_checkout().parent / "swimsignal-private" / "river-unseen"


def log_request(url: str, status, nbytes: int, note: str = "") -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "fetch_log.jsonl").open("a") as f:
        f.write(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "status": status,
                            "bytes": nbytes, "url": url, "note": note}) + "\n")


# ------------------------------------------------------------------ places
def bench_river_rows() -> pd.DataFrame:
    sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))
    import bench
    rows = pd.concat([bench.load("seen"), bench.load("heldout")], ignore_index=True)
    return rows[rows["lake"] == 0].reset_index(drop=True)


def places() -> None:
    """Positions, river names, roles and sample years. No result column is read."""
    s = pd.read_parquet(private() / "samples.parquet", columns=SAFE_COLS)
    assert "result" not in s.columns
    s = s[s["kept"]]
    years = s.groupby("point")["year"].apply(lambda v: sorted({int(x) for x in v}))
    rows = []
    p = pd.read_csv(POINTS)
    for r in p[p["kept_point"]].itertuples():
        rows.append({"place": r.point, "role": "fit point", "lat": r.lat, "lon": r.lon,
                     "river": r.watercourse if isinstance(r.watercourse, str) else "", "years": years.get(r.point, [])})
    c = pd.read_csv(UNSEEN / "candidates.csv")
    c = c[c["eligible"]]
    half = pd.read_csv(UNSEEN / "split.csv").set_index("outlet")["half"]
    for r in c.itertuples():
        role = {"v2-live": "v2-live half", "held back": "held back"}[half[r.outlet]]
        rows.append({"place": r.point, "role": role, "lat": r.lat, "lon": r.lon,
                     "river": r.watercourse if isinstance(r.watercourse, str) else "", "years": years.get(r.point, [])})
    bw = bench_river_rows()
    spots = pd.read_csv(REPO / "spots.csv").set_index("id")
    for k, g in bw.groupby("bw_id"):
        sp = spots.loc[f"bw-{k}"]
        rows.append({"place": k, "role": "bathing water", "lat": float(sp["lat"]), "lon": float(sp["lon"]),
                     "river": sp["river"] if isinstance(sp["river"], str) else "",
                     "years": sorted({int(x) for x in g["season"]} | {2027})})
    t = pd.DataFrame(rows)
    t["years"] = t["years"].map(lambda v: " ".join(str(y) for y in v))
    OUT.mkdir(parents=True, exist_ok=True)
    t.to_csv(OUT / "places.csv", index=False)
    print(t.groupby("role").agg(places=("place", "size")).to_dict(), flush=True)


# ------------------------------------------------------------------ requests
class Capped:
    """GET with a file cache, a cap, a pause and a stop rule, one request in flight."""

    def __init__(self, cache: Path, cap: int, pause: float):
        import httpx
        self.cache, self.cap, self.pause, self.n = cache, cap, pause, 0
        self.cache.mkdir(parents=True, exist_ok=True)
        self.http = httpx.Client(timeout=180, follow_redirects=False, headers=UA)

    def get(self, name: str, url: str, params: dict | None = None) -> bytes:
        f = self.cache / name
        if f.exists():
            return f.read_bytes()
        if self.n >= self.cap:
            raise SystemExit(f"cap of {self.cap} requests reached; rerun to go on from the cache")
        import httpx
        for attempt in range(3):
            try:
                r = self.http.get(url, params=params)
                break
            except httpx.TransportError as e:
                if attempt == 2:
                    log_request(url, f"error {type(e).__name__}", 0)
                    raise SystemExit(f"stopped: {e}")
                time.sleep(5 * (attempt + 1))
        self.n += 1
        log_request(str(r.url), r.status_code, len(r.content))
        if r.status_code in (403, 429) or r.status_code >= 500:
            raise SystemExit(f"stopped at HTTP {r.status_code}: {r.url}")
        if r.status_code != 200:
            raise SystemExit(f"HTTP {r.status_code}: {r.url}")
        tmp = f.with_suffix(".tmp")
        tmp.write_bytes(r.content)
        tmp.replace(f)
        time.sleep(self.pause)
        return r.content


def stations() -> None:
    c = Capped(scratch() / "ea", 2, PACE_EA_S)
    a = c.get("fm_level_stations.json", f"{FM}/id/stations",
              {"parameter": "level", "type": "SingleLevel", "_limit": 10000})
    b = c.get("hy_level_stations.json", f"{HY}/id/stations.json", {"observedProperty": "waterLevel", "_limit": 10000})
    print(json.dumps({"fm_level": len(json.loads(a)["items"]), "hy_level": len(json.loads(b)["items"])}))


# ------------------------------------------------------------------ gauges
def fm_stations() -> list[dict]:
    return json.loads((scratch() / "ea" / "fm_level_stations.json").read_text())["items"]


def hy_index() -> dict[str, dict]:
    """Hydrology level stations by every reference a flood-monitoring station may carry."""
    out: dict[str, dict] = {}
    for s in json.loads((scratch() / "ea" / "hy_level_stations.json").read_text())["items"]:
        for k in ("stationReference", "wiskiID", "RLOIid"):
            v = s.get(k)
            for x in (v if isinstance(v, list) else [v]):
                if x not in (None, ""):
                    out.setdefault(f"{k}:{x}", s)
    return out


def hy_level_measure(s: dict) -> str | None:
    """The station's 15-minute level measure (stage, not a downstream level)."""
    ms = s.get("measures") or []
    ms = ms if isinstance(ms, list) else [ms]
    ids = [m["@id"].rsplit("/", 1)[-1] for m in ms if isinstance(m, dict) and "@id" in m]
    ids = [m for m in ids if "-level-i-900-" in m and "downstage" not in m]
    return sorted(ids, key=lambda m: ("-level-stage-" not in m and "-level-i-900-m-" not in m, m))[0] if ids else None


def km(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def pick(lat: float, lon: float, river: str, items: list[dict]) -> dict | None:
    """flows.station_pick's choice from the station list: a stage scale, within DIST_KM, the place's own river
    first, then the smallest squared difference in degrees (as station_pick ranks)."""
    from dipcast.network.names import river_words
    want = river_words(river or None)
    best = None
    for s in items:
        if not s.get("stageScale"):
            continue
        try:
            sl, so = float(s["lat"]), float(s["long"])
        except (KeyError, TypeError, ValueError):
            continue
        if km(lat, lon, sl, so) > DIST_KM:
            continue
        same = bool(want) and bool(want & river_words(s.get("riverName")))
        rank = (0 if same else 1, (sl - lat) ** 2 + (so - lon) ** 2)
        if best is None or rank < best[0]:
            best = (rank, s, same)
    if best is None:
        return None
    s = best[1]
    return {"gauge": s.get("stationReference"), "gauge_label": s.get("label"), "gauge_river": s.get("riverName"),
            "gauge_lat": float(s["lat"]), "gauge_lon": float(s["long"]), "same_river": best[2],
            "gauge_km": round(km(lat, lon, float(s["lat"]), float(s["long"])), 2), "rloi": s.get("RLOIid"),
            "stage_scale": s["stageScale"] if isinstance(s["stageScale"], str) else ""}


def gauges() -> None:
    sc = scratch()
    items = fm_stations()
    hy = hy_index()
    pl = pd.read_csv(OUT / "places.csv")
    c = Capped(sc / "ea" / "scales", 400, PACE_EA_S)
    rows = []
    for r in pl.itertuples():
        g = pick(float(r.lat), float(r.lon), r.river if isinstance(r.river, str) else "", items) or {}
        rows.append({"place": r.place, **g})
    t = pl.merge(pd.DataFrame(rows), on="place", how="left")
    lows, highs, meas = {}, {}, {}
    for ref in sorted(t["gauge"].dropna().unique()):
        s = next(x for x in items if x.get("stationReference") == ref)
        scale = s.get("stageScale")
        if isinstance(scale, str):
            body = json.loads(c.get(f"scale_{ref}.json", scale.replace("http://", "https://"), {"_view": "full"}))
            scale = body.get("items", {})
            scale = scale[0] if isinstance(scale, list) and scale else scale
        scale = scale if isinstance(scale, dict) else {}
        lows[ref] = _num(scale.get("typicalRangeLow"))
        highs[ref] = _num(scale.get("typicalRangeHigh"))
        h = None
        for k in (f"stationReference:{ref}", f"wiskiID:{ref}", f"RLOIid:{s.get('RLOIid')}"):
            if k in hy:
                h = hy[k]
                break
        meas[ref] = hy_level_measure(h) if h else None
    t["typical_low"], t["typical_high"] = t["gauge"].map(lows), t["gauge"].map(highs)
    t["hy_measure"] = t["gauge"].map(meas)
    t.to_csv(OUT / "gauges.csv", index=False)
    ok = t["gauge"].notna() & t["hy_measure"].notna() & (t["typical_high"] > t["typical_low"])
    print(json.dumps({"places": int(len(t)), "with_gauge": int(t["gauge"].notna().sum()),
                      "same_river": int(t["same_river"].fillna(False).astype(bool).sum()),
                      "with_archive_level_and_range": int(ok.sum()),
                      "by_role": {k: int(v) for k, v in t[ok].groupby("role").size().items()},
                      "gauges": int(t.loc[ok, "gauge"].nunique()), "scale_requests": c.n}, indent=1))


def _num(x) -> float | None:
    if isinstance(x, dict):
        x = x.get("value")
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ what to fetch
ROLE_ORDER = {"fit point": 0, "v2-live half": 1, "bathing water": 2, "held back": 3}


def level_jobs() -> list[tuple[str, int]]:
    """(measure, year) for every place's gauge and sample year: development places' first, the held-back half's last."""
    t = pd.read_csv(OUT / "gauges.csv")
    t = t[t["hy_measure"].notna() & (t["typical_high"] > t["typical_low"])]
    first: dict[tuple[str, int], int] = {}
    for r in t.itertuples():
        for y in str(r.years).split():
            if int(y) <= 2026:
                k = (r.hy_measure, int(y))
                first[k] = min(first.get(k, 9), ROLE_ORDER[r.role])
    return sorted(first, key=lambda k: (first[k], k))


def weather_jobs() -> list[tuple[float, float, int]]:
    from dipcast.ingest.rainfall import grid_cell
    t = pd.read_csv(OUT / "places.csv")
    jobs = set()
    for r in t.itertuples():
        la, lo = (float(v) for v in grid_cell(float(r.lat), float(r.lon)))
        for y in str(r.years).split():
            if int(y) <= 2026:
                jobs.add((round(la, 3), round(lo, 3), int(y)))
    return sorted(jobs)


def om_weight(n_cells: int, days: int, variables: int) -> float:
    from dipcast.ingest.rainfall import call_weight
    return call_weight(n_cells, days, variables)


def window_days(y: int) -> int:
    a, b = (pd.Timestamp(f"{y}-{d}") for d in WINDOW)
    return int((b - a).days) + 1


def size() -> None:
    sc = scratch()
    lj = [j for j in level_jobs() if not (sc / "level" / level_name(*j)).exists()]
    wj = [j for j in weather_jobs() if not (sc / "weather" / weather_name(*j)).exists()]
    nvar = len(WEATHER_VARS.split(","))
    by_year: dict[int, int] = {}
    for _, _, y in wj:
        by_year[y] = by_year.get(y, 0) + 1
    om_requests = sum(-(-n // OM_BATCH) for n in by_year.values())
    weight = sum(om_weight(1, window_days(y), nvar) for _, _, y in wj)
    out = {"level": {"gauge_seasons": len(lj), "requests": len(lj), "pace_s": PACE_EA_S,
                     "minutes_at_pace_plus_3s_answer": round(len(lj) * (PACE_EA_S + 3) / 60, 1)},
           "weather": {"cell_years": len(wj), "requests": om_requests, "variables": WEATHER_VARS,
                       "window": list(WINDOW), "weighted_calls": round(weight, 1), "pace_s": PACE_OM_S,
                       "by_role_note": "cells of every place, each year it has rows"}}
    (OUT / "size.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


# ------------------------------------------------------------------ level
def level_name(measure: str, year: int) -> str:
    return f"{measure}_{year}.parquet"


def level() -> None:
    sc = scratch()
    dest = sc / "level"
    dest.mkdir(parents=True, exist_ok=True)
    jobs = [j for j in level_jobs() if not (dest / level_name(*j)).exists()]
    c = Capped(sc / "ea" / "level_raw", CAP_EA, PACE_EA_S)
    print(json.dumps({"to_fetch": len(jobs)}), flush=True)
    t0 = time.time()
    for i, (m, y) in enumerate(jobs):
        a, b = (f"{y}-{d}" for d in WINDOW)
        body = c.get(f"{m}_{y}.csv", f"{HY}/id/measures/{m}/readings.csv",
                     {"mineq-date": a, "maxeq-date": b, "_limit": 100000})
        d = pd.read_csv(io.BytesIO(body)) if body.strip() else pd.DataFrame()
        keep = pd.DataFrame({"time": pd.to_datetime(d.get("dateTime", pd.Series(dtype=str)), utc=True),
                             "level_m": pd.to_numeric(d.get("value", pd.Series(dtype=float)), errors="coerce"),
                             "quality": d.get("quality", pd.Series(dtype=str)).astype(str)})
        keep.to_parquet(dest / level_name(m, y), index=False)
        (sc / "ea" / "level_raw" / f"{m}_{y}.csv").unlink(missing_ok=True)   # the parquet keeps what is used
        if (i + 1) % 25 == 0:
            print(json.dumps({"done": i + 1, "of": len(jobs), "seconds": round(time.time() - t0)}), flush=True)
    print(json.dumps({"fetched": len(jobs), "requests": c.n, "seconds": round(time.time() - t0)}))


# ------------------------------------------------------------------ weather
def weather_name(la: float, lo: float, y: int) -> str:
    from dipcast.ingest.rainfall import cell_key
    return f"weather_{cell_key(la, lo)}_{y}.parquet"


def weather() -> None:
    import httpx
    sc = scratch()
    dest = sc / "weather"
    dest.mkdir(parents=True, exist_ok=True)
    todo: dict[int, list[tuple[float, float]]] = {}
    for la, lo, y in weather_jobs():
        if not (dest / weather_name(la, lo, y)).exists():
            todo.setdefault(y, []).append((la, lo))
    nvar = len(WEATHER_VARS.split(","))
    weight = sum(om_weight(len(v), window_days(y), nvar) for y, v in todo.items())
    print(json.dumps({"cell_years": sum(len(v) for v in todo.values()), "weighted_calls": round(weight, 1)}), flush=True)
    if weight > CAP_OM_WEIGHT:
        raise SystemExit("more than the cap: fetch part today and the rest after 00:00 UTC")
    http = httpx.Client(timeout=120, headers=UA)
    spent = 0.0
    for y in sorted(todo):
        a, b = (f"{y}-{d}" for d in WINDOW)
        cells = todo[y]
        for i in range(0, len(cells), OM_BATCH):
            chunk = cells[i:i + OM_BATCH]
            params = {"latitude": ",".join(f"{c[0]:.3f}" for c in chunk),
                      "longitude": ",".join(f"{c[1]:.3f}" for c in chunk),
                      "start_date": a, "end_date": b, "hourly": WEATHER_VARS, "timezone": "UTC"}
            r = http.get(OM_ARCHIVE, params=params)
            w = om_weight(len(chunk), window_days(y), nvar)
            log_request(f"{OM_ARCHIVE}?year={y}&cells={len(chunk)}", r.status_code, len(r.content),
                        f"weight {w:.1f}")
            if r.status_code != 200:
                raise SystemExit(f"stopped at HTTP {r.status_code}: {r.text[:200]}")
            spent += w
            res = r.json()
            res = res if isinstance(res, list) else [res]
            for (la, lo), x in zip(chunk, res, strict=True):
                h = x["hourly"]
                pd.DataFrame({"time": pd.to_datetime(h["time"], utc=True),
                              "sw_wm2": np.asarray(h["shortwave_radiation"], dtype=float),
                              "t2m_c": np.asarray(h["temperature_2m"], dtype=float)}).to_parquet(
                    dest / weather_name(la, lo, y), index=False)
            time.sleep(PACE_OM_S)
        print(json.dumps({"year": y, "weighted_calls_spent": round(spent, 1)}), flush=True)
    print(json.dumps({"weighted_calls_spent": round(spent, 1)}))


# ------------------------------------------------------------------ datum check
def datum(n: int = 8) -> None:
    """At up to `n` gauges of the bathing waters: the archive's 15-minute level against the live feed's readings for
    the same quarter-hours, over days both hold. A constant offset would mean the index is not the same live."""
    sc = scratch()
    t = pd.read_csv(OUT / "gauges.csv")
    t = t[(t["role"] == "bathing water") & t["hy_measure"].notna()].drop_duplicates("gauge").head(n)
    c = Capped(sc / "ea" / "datum", 3 * n, PACE_EA_S)
    since = (pd.Timestamp.now("UTC") - pd.Timedelta(days=27)).strftime("%Y-%m-%dT00:00:00Z")
    out = []
    for r in t.itertuples():
        fm = json.loads(c.get(f"fm_{r.gauge}.json", f"{FM}/id/stations/{r.gauge}/readings",
                              {"parameter": "level", "since": since, "_sorted": "", "_limit": 3000}))["items"]
        a = pd.DataFrame({"time": pd.to_datetime([x["dateTime"] for x in fm], utc=True),
                          "measure": [str(x["measure"]).rsplit("/", 1)[-1] for x in fm],
                          "fm": [x.get("value") for x in fm]})
        a = a[a["measure"].str.contains("-level-stage-")]
        a["fm"] = pd.to_numeric(a["fm"], errors="coerce")
        hy = pd.read_csv(io.BytesIO(c.get(f"hy_{r.gauge}.csv", f"{HY}/id/measures/{r.hy_measure}/readings.csv",
                                          {"min-date": since[:10], "_limit": 5000})))
        b = pd.DataFrame({"time": pd.to_datetime(hy["dateTime"], utc=True), "hy": pd.to_numeric(hy["value"], errors="coerce")})
        j = a.merge(b, on="time").dropna()
        out.append({"gauge": r.gauge, "label": r.gauge_label, "pairs": int(len(j)),
                    "median_diff_m": round(float((j["fm"] - j["hy"]).median()), 4) if len(j) else None,
                    "max_abs_diff_m": round(float((j["fm"] - j["hy"]).abs().max()), 4) if len(j) else None})
    (OUT / "datum_check.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    steps = {"places": places, "stations": stations, "gauges": gauges, "size": size, "level": level,
             "weather": weather, "datum": datum}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        raise SystemExit(__doc__)
    steps[sys.argv[1]]()
