"""SEPA river and loch levels at the Scottish trial spots. First a scout for docs/DATA-SOURCES-2026-12.md's follow-up
(docs/DATA-SCOUT-2026-12.md); since 11 Dec 2026 the build reads it too (`build_levels`, below, called from
build_site.attach_sepa_levels). The command line still writes nothing under data/.

Why: an English river spot's Conditions box has a "River level" row from the Environment Agency's nearest gauge
(build_site.attach_river_levels, flows.station_pick). That lookup asks the EA's flood-monitoring API, which covers
England, so the 20 Scottish trial spots (9 rivers, 11 lochs) get no level row. SEPA publishes the same kind of
15-minute level for about 780 stations.

Source: SEPA's Time Series Data Service (KiWIS), https://timeseriesdoc.sepa.org.uk/. Read 11 Dec 2026: "provided as
open data under the Open Government Licence", "with no requirement for registration". Anonymous use is limited by
credits, 5,000 a day: a station list or a series list is 1 credit, values 1 credit per 1,000 values. One run here is
one station list plus three requests a station (about 45 requests, under 70 credits). The allowance is by IP address,
so a shared GitHub runner may find it spent [inferred from SEPA's "identified by IP" wording].

What it returns for each spot: a `river_state` in the shape the site already reads (flows.reading_fields, plus
`rise_6h_m`, `same_river`, `water` and the station's distance), and the Conditions row it would make, in the words
DESIGN.md decided on 4 Dec 2026 ("Conditions gives the river level"). The usual range is new: SEPA gives no typical
range, so it is the 5th to 95th percentile of the station's daily mean levels over the last five years. The EA's
typical range is the same pair of points on other data: its API reference (read 11 Dec 2026) defines typicalRangeHigh
as the level "exceeded ... for 5% of the relevant data on record" and typicalRangeLow as the one exceeded for 95%. Its
record and its time step are not stated. At Sprouston on the Tweed, where both publish a gauge (their readings agreed
within 6 mm on 11 Dec 2026), the EA's range was 0.38 to 1.63 m and this one 0.33 to 1.55 m: the same words, set a
few centimetres lower. One gauge, so how far apart the two ranges sit elsewhere is not known.

Gauge choice, as flows.station_pick does for England: within REACH_KM, the nearest station on the spot's own river,
else the nearest on any river (marked a different watercourse). A loch takes only a gauge on the loch itself, as an
English lake does (build_site.lake_gauge). SEPA's qualifier in brackets is dropped before names are compared:
"Leven (Loch Lomond)" is the River Leven, not the loch.

    PYTHONPATH=src:scripts python scripts/fetch_sepa_levels.py [--out /path/outside/the/repo.json]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from dipcast.ingest.flows import RiverState, flow_state, reading_fields, rise_over_window
from dipcast.network.names import river_words

REPO = Path(__file__).resolve().parents[1]
SPOTS = REPO / "spots-scotland.csv"
KIWIS = "https://timeseries.sepa.org.uk/KiWIS/KiWIS"
DOCS = "https://timeseriesdoc.sepa.org.uk/"
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
CREDIT = ("River and loch levels: SEPA, Time Series Data Service. Contains public sector information licensed under "
          "the Open Government Licence v3.0.")
REACH_KM = 15.0          # the EA lookup's `dist` (flows.station_pick)
USUAL_PERIOD = "P5Y"     # five years of daily means for the usual range
USUAL_LOW, USUAL_HIGH = 0.05, 0.95
MIN_DAYS = 365           # fewer daily means than a year: no usual range, so no word
STEADY_M = 0.05          # DESIGN.md, "Conditions gives the river level": 5 cm either way
PAUSE_S = 1.0
LOCH_WORDS = frozenset({"loch", "lochan"})
ROW_WORDS = {"low": "Low", "normal": "Usual level", "high": "High", "very high": "Very high"}


def url(request: str, **params: str) -> str:
    """A KiWIS query URL. Every request is JSON from datasource 0, as SEPA's examples are."""
    q = {"service": "kisters", "type": "queryServices", "datasource": "0", "request": request, "format": "json", **params}
    return f"{KIWIS}?{urllib.parse.urlencode(q)}"


STATIONS_URL = url("getStationList", returnfields="station_no,station_id,station_name,station_latitude,"
                   "station_longitude,river_name,catchment_name")


def series_url(station_no: str) -> str:
    return url("getTimeseriesList", station_no=station_no,
               returnfields="ts_id,ts_name,parametertype_name,stationparameter_name,ts_unitsymbol,coverage")


def values_url(ts_id: str, period: str) -> str:
    return url("getTimeseriesValues", ts_id=ts_id, period=period, returnfields="Timestamp,Value")


def table(rows: list) -> list[dict]:
    """KiWIS list answers are a header row and then rows: as dicts."""
    if not rows:
        return []
    head = rows[0]
    return [dict(zip(head, r, strict=False)) for r in rows[1:]]


def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def parse_stations(rows: list) -> list[dict]:
    """The station list, each with a position. A station with no river name is a rain or snow gauge: kept, but it is
    never picked, since only a named watercourse has a level."""
    out = []
    for r in table(rows):
        lat, lon = _num(r.get("station_latitude")), _num(r.get("station_longitude"))
        if lat is None or lon is None:
            continue
        out.append({"no": str(r.get("station_no") or ""), "name": (r.get("station_name") or "").strip(),
                    "lat": lat, "lon": lon, "river": (r.get("river_name") or "").strip() or None,
                    "catchment": (r.get("catchment_name") or "").strip() or None})
    return out


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.radians
    a = math.sin(p(lat2 - lat1) / 2) ** 2 + math.cos(p(lat1)) * math.cos(p(lat2)) * math.sin(p(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def _bare(name: str | None) -> str:
    """SEPA's name without its qualifier in brackets: "Garry (Tayside)" -> "Garry"."""
    return re.sub(r"\([^)]*\)", " ", name or "").strip()


def is_loch(name: str | None) -> bool:
    return bool(LOCH_WORDS & set(re.findall(r"[a-z]+", _bare(name).lower())))


def words(name: str | None) -> frozenset[str]:
    """The distinctive words of a water's name, with "Loch" dropped so that two lochs never match on it."""
    return river_words(_bare(name)) - LOCH_WORDS


def pick_station(lat: float, lon: float, kind: str, river: str | None, stations: list[dict],
                 reach_km: float = REACH_KM) -> dict | None:
    """The gauge for a spot: {"station", "distance_km", "same_river"}, or None. A loch takes only a gauge on the loch
    itself. A river takes the nearest on its own river within reach, else the nearest on any named river."""
    want = words(river)
    near = sorted(((km(lat, lon, s["lat"], s["lon"]), s) for s in stations if s["river"]), key=lambda t: t[0])
    near = [(d, s) for d, s in near if d <= reach_km]
    if kind == "lake":
        own = [(d, s) for d, s in near if is_loch(s["river"]) and want and want & words(s["river"])]
        return {"station": own[0][1], "distance_km": round(own[0][0], 1), "same_river": True} if own else None
    own = [(d, s) for d, s in near if not is_loch(s["river"]) and want and want & words(s["river"])]
    if own:
        return {"station": own[0][1], "distance_km": round(own[0][0], 1), "same_river": True}
    rivers = [(d, s) for d, s in near if not is_loch(s["river"])]
    if rivers:
        return {"station": rivers[0][1], "distance_km": round(rivers[0][0], 1), "same_river": False}
    return None


def level_series(rows: list) -> dict:
    """The station's 15-minute level and its daily mean level: {"recent": ts_id, "daily": ts_id}, None where the
    station has no such series (a flow-only or groundwater station)."""
    out = {"recent": None, "daily": None}
    for r in table(rows):
        if r.get("stationparameter_name") != "Level" or r.get("parametertype_name") != "S":
            continue
        if r.get("ts_name") == "15minute":
            out["recent"] = str(r["ts_id"])
        elif r.get("ts_name") == "Day.Mean":
            out["daily"] = str(r["ts_id"])
    return out


def values(doc) -> list[tuple[str, float]]:
    """(time, metres) from a getTimeseriesValues answer, oldest first, gaps (null values) dropped."""
    if not doc:
        return []
    out = []
    for t, v, *_ in doc[0].get("data") or []:
        x = _num(v)
        if t and x is not None:
            out.append((str(t), x))
    return sorted(out)


def _quantile(xs: list[float], q: float) -> float:
    i = (len(xs) - 1) * q
    lo, hi = math.floor(i), math.ceil(i)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def usual_range(daily: list[tuple[str, float]]) -> tuple[float, float] | None:
    """The 5th and 95th percentile of the daily mean levels, or None with under a year of them."""
    xs = sorted(v for _, v in daily)
    if len(xs) < MIN_DAYS:
        return None
    low, high = round(_quantile(xs, USUAL_LOW), 3), round(_quantile(xs, USUAL_HIGH), 3)
    return (low, high) if high > low else None


def river_state(pick: dict, recent: list[tuple[str, float]], usual: tuple[float, float] | None,
                kind: str, now: datetime) -> dict | None:
    """A SEPA reading as the site's `river_state` (flows.reading_fields' fields and the rest the page reads), with
    the word the hazard line would use (flows.flow_state: "high", "rising fast" or None). None with no reading."""
    if not recent:
        return None
    s = pick["station"]
    t, level = recent[-1]
    low, high = usual or (None, None)
    st = RiverState(station=s["name"], river=_bare(s["river"]) or None, lat=s["lat"], lon=s["lon"], level_m=level,
                    typical_low=low, typical_high=high, observed_at=t.replace(".000Z", "Z"))
    out = reading_fields(st, now)
    rise = rise_over_window(recent, now)
    rng = (high - low) if usual else None
    out.update(source="SEPA", station_no=s["no"], distance_km=pick["distance_km"], same_river=pick["same_river"],
               water="lake" if kind == "lake" else "river", station_lat=s["lat"], station_lon=s["lon"],
               rise_6h_m=rise["rise_m"] if rise and not out["stale"] else None,
               word=flow_state(out["index"], pick["same_river"], rise["rise_m"] / rng if rise and rng else None))
    return out


def conditions_row(rs: dict | None) -> str | None:
    """The Conditions row the place page would draw (preview/model.js, the "River level" row): the word, the six-hour
    movement and the gauge. None where the page draws nothing: no reading, a stale one, or no usual range."""
    if not rs or rs.get("stale") or rs.get("level_m") is None or rs.get("label") not in ROW_WORDS:
        return None
    r = rs.get("rise_6h_m")
    moving = "" if r is None else ", rising" if r >= STEADY_M else ", falling" if r <= -STEADY_M else ", steady"
    where = f"{rs['level_m']:.2f} m at {rs['station']}" + (", a different watercourse" if rs.get("same_river") is False else "")
    head = "Lake level" if rs.get("water") == "lake" else "River level"
    return f"{head}: {ROW_WORDS[rs['label']]}{moving}. {where} (SEPA)"


def fetch(u: str, pause: float = PAUSE_S, timeout: float = 60.0):
    req = urllib.request.Request(u, headers={"User-Agent": "swimsignal-build"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        doc = json.load(r)
    time.sleep(pause)
    return doc


def read_spots(path: Path = SPOTS) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return [{"id": r["id"], "name": r["name"], "lat": float(r["lat"]), "lon": float(r["lon"]),
                 "kind": r["kind"], "river": r["river"]} for r in csv.DictReader(f)]


def run(spots: list[dict], get=fetch, now: datetime | None = None) -> list[dict]:
    """Every spot's pick, reading and row. `get` takes a URL and returns parsed JSON (tests pass saved answers)."""
    now = now or datetime.now(UTC)
    stations = parse_stations(get(STATIONS_URL))
    by_station: dict[str, tuple] = {}
    out = []
    for sp in spots:
        pick = pick_station(sp["lat"], sp["lon"], sp["kind"], sp["river"], stations)
        rs = None
        if pick:
            no = pick["station"]["no"]
            if no not in by_station:
                ts = level_series(get(series_url(no)))
                recent = values(get(values_url(ts["recent"], "PT6H"))) if ts["recent"] else []
                daily = values(get(values_url(ts["daily"], USUAL_PERIOD))) if ts["daily"] else []
                by_station[no] = (recent, usual_range(daily))
            recent, usual = by_station[no]
            rs = river_state(pick, recent, usual, sp["kind"], now)
        out.append({"id": sp["id"], "name": sp["name"], "kind": sp["kind"], "river_state": rs, "row": conditions_row(rs)})
    return out


# ------------------------------------------------------------------------------------------------ in the build
# What the build asks, mirroring the EA's (flows.level_lookup): each spot's gauge and its usual range are kept for a
# week, and each build asks once for every gauge's last six hours. A week's refresh is three requests: the station
# list, one series list for every picked station and one five-year answer of daily means for all of them (about 20
# credits on 11 Dec 2026). A build in between is one request of about 240 values (1 credit). Builds run every 30
# minutes, as the EA's readings are asked, so under 100 credits a day of SEPA's 5,000.
BUILD_TIMEOUT_S = 30.0        # flows.LATEST_TIMEOUT_S, the EA's one request for every reading
BUILD_TTL_S = 7 * 86400       # flows.PICK_TTL_S
BUILD_KEEP_S = 30 * 86400     # flows.PICK_KEEP_S: a pick past its week is used while the refresh fails
HIGH_INDEX = 1.0              # flows.HIGH_INDEX: above the usual range, the EA path asks no rise


def bulk_series_url(station_nos: list[str]) -> str:
    """Every picked station's level series in one request (KiWIS takes a comma-separated list)."""
    return url("getTimeseriesList", station_no=",".join(station_nos), stationparameter_name="Level",
               ts_name="15minute,Day.Mean", returnfields="station_no,ts_id,ts_name,parametertype_name,stationparameter_name")


def bulk_values_url(ts_ids: list[str], period: str) -> str:
    """Several series' values in one request: the answer has one entry a series, each with its ts_id."""
    return url("getTimeseriesValues", ts_id=",".join(ts_ids), period=period, returnfields="Timestamp,Value")


def series_by_station(rows: list) -> dict[str, dict]:
    """{station_no: {"recent": ts_id, "daily": ts_id}} from one series list for many stations (level_series' rule)."""
    by: dict[str, list] = {}
    head = rows[0] if rows else []
    for r in table(rows):
        by.setdefault(str(r.get("station_no") or ""), []).append([r.get(h) for h in head])
    return {no: level_series([head, *rs]) for no, rs in by.items() if no}


def values_by_ts(doc) -> dict[str, list[tuple[str, float]]]:
    """{ts_id: [(time, metres)]} from one getTimeseriesValues answer for many series, each oldest first."""
    out = {}
    for entry in doc if isinstance(doc, list) else []:
        if isinstance(entry, dict) and entry.get("ts_id"):
            out[str(entry["ts_id"])] = values([entry])
    return out


def spot_key(sp: dict) -> str:
    """A spot's place in the kept picks: moved, renamed to another water or made a lake, it is picked again."""
    return f"{sp['id']}|{sp['lat']:.5f},{sp['lon']:.5f}|{sp['kind']}|{sp.get('river') or ''}"


def refresh_picks(spots: list[dict], get) -> dict:
    """The week's part: each spot's gauge and each gauge's series and usual range. Three requests at most (two when
    no spot has a gauge in reach). Raises on a failed request, so a failed refresh never replaces a good one."""
    stations = parse_stations(get(STATIONS_URL))
    picks = {spot_key(sp): pick_station(sp["lat"], sp["lon"], sp["kind"], sp.get("river"), stations) for sp in spots}
    nos = sorted({p["station"]["no"] for p in picks.values() if p})
    series = series_by_station(get(bulk_series_url(nos))) if nos else {}
    daily_ids = sorted({series[no]["daily"] for no in nos if (series.get(no) or {}).get("daily")})
    daily = values_by_ts(get(bulk_values_url(daily_ids, USUAL_PERIOD))) if daily_ids else {}
    kept_stations = {}
    for no in nos:
        st = next(p["station"] for p in picks.values() if p and p["station"]["no"] == no)
        ts = series.get(no) or {}
        usual = usual_range(daily.get(ts.get("daily") or "", []))
        kept_stations[no] = {**st, "recent": ts.get("recent"), "usual": list(usual) if usual else None}
    return {"spots": {k: (None if p is None else {"no": p["station"]["no"], "distance_km": p["distance_km"],
                                                  "same_river": p["same_river"]}) for k, p in picks.items()},
            "stations": kept_stations}


def build_state(pick: dict, station: dict, recent: list[tuple[str, float]], kind: str, now: datetime) -> dict | None:
    """A spot's `river_state` as the build publishes the EA's: river_state's fields, with the six-hour rise kept only
    where the EA path would ask for it (build_site.attach_flow_state: a gauge on the spot's own river, not a lake's,
    with a usual range, not above it). None with no reading."""
    usual = tuple(station["usual"]) if station.get("usual") else None
    rs = river_state({"station": station, "distance_km": pick["distance_km"], "same_river": pick["same_river"]},
                     recent, usual, kind, now)
    if rs is None:
        return None
    rs.pop("word", None)   # build_site.attach_flow_state sets the spot's flow_state, as for an EA gauge
    rs["station_lat"], rs["station_lon"] = round(station["lat"], 5), round(station["lon"], 5)
    rise = rise_over_window(recent, now)
    lo, hi = rs["typical_low_m"], rs["typical_high_m"]
    under = (rs["level_m"] is not None and lo is not None and hi is not None and hi > lo
             and (rs["level_m"] - lo) / (hi - lo) <= HIGH_INDEX)
    if rise and not rs["stale"] and pick["same_river"] is True and kind != "lake" and under:
        rs.update(rise_6h_m=rise["rise_m"], rise_from=rise["from"], rise_to=rise["to"])
    else:
        rs.pop("rise_6h_m", None)
    return rs


def build_levels(spots: list[dict], path: Path, get=None, now: datetime | None = None,
                 clock: float | None = None) -> dict:
    """The build's SEPA levels for `spots` (dicts with id, lat, lon, kind, river): {"states": {spot id: river_state},
    "state": "ok" or "error", "requests": n, "refreshed": bool, "error": text}. The picks are kept in the JSON file at
    `path` for BUILD_TTL_S, and an older file is used, up to BUILD_KEEP_S, while a refresh fails. Nothing here
    raises: a failed request leaves every spot without a SEPA reading, never with a guessed one."""
    asked = 0

    def counted(u: str):
        nonlocal asked
        asked += 1
        return (get or (lambda x: fetch(x, timeout=BUILD_TIMEOUT_S)))(u)

    now = now or datetime.now(UTC)
    clock = now.timestamp() if clock is None else clock
    try:
        kept = json.loads(path.read_text())
        kept = kept if isinstance(kept, dict) and isinstance(kept.get("at"), (int, float)) else None
    except (OSError, ValueError):
        kept = None
    keys = {spot_key(sp) for sp in spots}
    age = clock - kept["at"] if kept else None
    out = {"states": {}, "state": "ok", "requests": 0, "refreshed": False}
    if kept is None or age > BUILD_TTL_S or not keys <= set(kept.get("spots") or {}):
        try:
            kept = {"at": clock, **refresh_picks(spots, counted)}
            out["refreshed"] = True
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(kept, sort_keys=True))
                tmp.replace(path)
            except OSError as e:
                out["note"] = f"picks not kept for the next build: {e}"
        except Exception as e:  # noqa: BLE001 - observations beside the forecast must not sink the build
            if kept is None or age > BUILD_KEEP_S:
                return {**out, "state": "error", "requests": asked, "error": f"station refresh: {e}"}
            out["note"] = f"station refresh failed, using the picks of {age / 86400:.0f} days ago: {e}"
    picks, stations = kept.get("spots") or {}, kept.get("stations") or {}
    wanted = {sp["id"]: (picks.get(spot_key(sp)), sp["kind"]) for sp in spots}
    ts_ids = sorted({stations[p["no"]]["recent"] for p, _ in wanted.values()
                     if p and (stations.get(p["no"]) or {}).get("recent")})
    if ts_ids:
        try:
            recent = values_by_ts(counted(bulk_values_url(ts_ids, "PT6H")))
        except Exception as e:  # noqa: BLE001
            return {**out, "state": "error", "requests": asked, "error": f"latest levels: {e}"}
        for sid, (p, kind) in wanted.items():
            st = stations.get(p["no"]) if p else None
            if st and st.get("recent"):
                rs = build_state(p, st, recent.get(st["recent"], []), kind, now)
                if rs is not None:
                    out["states"][sid] = rs
    return {**out, "requests": asked}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spots", type=Path, default=SPOTS)
    ap.add_argument("--out", type=Path, help="write the results as JSON here (outside data/; this is a scout)")
    a = ap.parse_args(argv)
    if a.out and REPO / "data" in a.out.resolve().parents:
        raise SystemExit("not wired into the build: write the scout's output outside data/")
    got = run(read_spots(a.spots))
    for g in got:
        print(f"{g['name']} ({g['kind']}): {g['row'] or 'no row'}")
    print(f"{sum(bool(g['row']) for g in got)} of {len(got)} spots get a row. {CREDIT}")
    if a.out:
        a.out.write_text(json.dumps({"fetched_at": datetime.now(UTC).isoformat(timespec="seconds"), "source": DOCS,
                                     "licence": OGL, "credit": CREDIT, "spots": got}, indent=1) + "\n")


if __name__ == "__main__":
    main()
