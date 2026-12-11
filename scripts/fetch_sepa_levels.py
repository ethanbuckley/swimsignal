"""SEPA river and loch levels at the Scottish trial spots. A scout for docs/DATA-SOURCES-2026-12.md's follow-up
(docs/DATA-SCOUT-2026-12.md): not wired into the build, and nothing here writes under data/.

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
range, so it is the 5th to 95th percentile of the station's daily mean levels over the last five years. Whether that
matches the EA's typicalRangeLow/High closely enough to share the same words is not yet checked.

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


def fetch(u: str, pause: float = PAUSE_S):
    req = urllib.request.Request(u, headers={"User-Agent": "swimsignal-build"})
    with urllib.request.urlopen(req, timeout=60) as r:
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
