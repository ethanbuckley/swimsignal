"""Research Lab exhibit 11, "A storm on the Wharfe": the replay file the page reads.

Writes data/research/storm_wharfe_2026_12.v1.json: one week on the River Wharfe above Tadcaster, 12 December 2026
19:00 to 19 December 2026 13:00 UTC (GMT; UK time in December), hour by hour. Every layer is a record or a dated
model output that already exists; nothing is simulated here.

  - River levels at the twin's 10 EA gauges: measured, 15-minute readings averaged by hour.
  - Rain at 5 EA rain gauges: measured, 15-minute totals summed by hour.
  - Rain over the catchment from a weather model (Open-Meteo best match, 3-hour totals): an estimate, and only up to
    the forecast's issue time, as the twin snapshot holds it. Nothing after that is drawn from it.
  - Storm overflow discharges: the monitors' own start and end times, as the SwimSignal build polled them from the
    National Storm Overflow Hub (Yorkshire Water), rebuilt with the twin's events_for (prototypes/river-twin).
  - The forecast: the river twin's level model (HY0), issued 15 December 2026 18:00 with its 10 to 90% range, exactly
    as frozen in the twin snapshot (prototypes/river-twin/data/wharfe-2026-12-15.json, PR 1018). It was a research
    model; swimmers were never shown it.

Inputs (read, never written):
  --snapshot  prototypes/river-twin/data/wharfe-2026-12-15.json (geometry, gauges, forecast, rain estimate)
  --ea-dir    EA flood-monitoring readings, one CSV per measure named <measure>.csv, fetched with
              https://environment.data.gov.uk/flood-monitoring/id/measures/<measure>/readings.csv?startdate=2026-12-12&enddate=2026-12-19&_sorted&_limit=10000
              for <gauge>-level-stage-i-15_min-m (10 gauges) and each rain gauge's rainfall measure (its station's
              /measures lists it; two of the five are -i-15_min-mm, three -t-15_min-mm).
  --history, --latest  the build's state release assets live_history.parquet and live_latest.parquet

Run from the repository root, with a scratch DIPCAST_ROOT/DIPCAST_STATE if anything else is built alongside:
  PYTHONPATH=src python scripts/make_storm_replay.py --snapshot prototypes/river-twin/data/wharfe-2026-12-15.json \
      --ea-dir EA_DIR --history live_history.parquet --latest live_latest.parquet

The build checks the readings against the snapshot's own 72 hours before the forecast (same hours, same values) and
refuses to write if they differ. The guided steps' numbers are computed from the file itself (story()), so a test can
recompute them; none is typed.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "research" / "storm_wharfe_2026_12.v1.json"
SCHEMA = "swimsignal.storm-replay"
START = datetime(2026, 12, 12, 19, tzinfo=timezone.utc)
HOURS = 163                       # to 19 December 13:00, the last whole hour read on 19 December
ISSUE_I = 71                      # 15 December 18:00, the twin snapshot's "now": the forecast was made here
FRAME_W = 1000                    # map frame width; heights follow the catchment's shape
# The same frozen model's backtest on 21 months it was not built from (docs/RIVER-TWIN-PHASE2-RESULTS-2026-12.md, "Short
# answer"): quoted beside this one storm so a good week is not read as a good model.
BACKTEST = {"doc": "docs/RIVER-TWIN-PHASE2-RESULTS-2026-12.md", "interval_hold": "27 to 36%"}
MADE = "2026-12-19"                # the day the readings and overflow polls were read
SPANS = {"first": (0, 48), "second": (66, 120), "third": (120, HOURS)}   # hour ranges of the three rises (story only)

SOURCES = {
    "levels": "River levels and rain gauges: Environment Agency flood-monitoring API, Open Government Licence v3.0. "
              "Contains Environment Agency information \u00a9 Environment Agency and/or database right.",
    "rain_model": "Rain estimate: Open-Meteo.com best-match model (CC BY 4.0), as read for the river twin on 15 December 2026.",
    "overflows": "Storm overflow events: Yorkshire Water via the National Storm Overflow Hub (CC BY 4.0), as polled by SwimSignal.",
    "rivers": "Rivers: OS Open Rivers, Open Government Licence v3.0. Contains OS data \u00a9 Crown copyright and database right 2026.",
    "forecast": "Forecast: SwimSignal's river twin level model (HY0), issued 15 December 2026 18:00 GMT. A research model, never shown to swimmers.",
}


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%MZ")


def parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


# ------------------------------------------------------------------ readings
def hourly(rows: list[tuple[datetime, float]], how: str, start: datetime = START, n: int = HOURS) -> list[float | None]:
    """15-minute readings into hours [start + k h, start + (k+1) h): the mean of a level, the sum of rain. An hour with
    no reading is None (a gap, never a zero). Rounded to the millimetre or tenth of a millimetre."""
    by: dict[int, list[float]] = defaultdict(list)
    for t, v in rows:
        k = int((t - start).total_seconds() // 3600)
        if 0 <= k < n and v is not None and math.isfinite(v):
            by[k].append(v)
    out: list[float | None] = []
    for k in range(n):
        vs = by.get(k)
        if not vs:
            out.append(None)
        elif how == "mean":
            out.append(round(sum(vs) / len(vs), 3))
        else:
            out.append(round(sum(vs), 1))
    return out


def read_csv(path: Path) -> list[tuple[datetime, float]]:
    with path.open() as f:
        return [(parse(r["dateTime"]), float(r["value"])) for r in csv.DictReader(f) if r.get("value") not in (None, "")]


def rain_file(ea_dir: Path, gid: str) -> Path | None:
    for p in sorted(ea_dir.glob(f"{gid}-rainfall-*.csv")):
        if p.stat().st_size > 30:
            return p
    return None


# ------------------------------------------------------------------ map frame
def frame(outline: list[list[float]]):
    """An equirectangular frame fitted to the catchment outline, 1000 units wide (x east, y south)."""
    lons, lats = [p[0] for p in outline], [p[1] for p in outline]
    lat0 = (min(lats) + max(lats)) / 2
    kx = math.cos(math.radians(lat0))
    pad = 0.02 * (max(lons) - min(lons)) * kx
    x0, x1 = min(lons) * kx - pad, max(lons) * kx + pad
    y0, y1 = min(lats) - pad, max(lats) + pad
    s = FRAME_W / (x1 - x0)
    h = round((y1 - y0) * s)

    def xy(lon: float, lat: float) -> list[float]:
        return [round((lon * kx - x0) * s, 1), round((y1 - lat) * s, 1)]
    return xy, h, s, kx


def flat(points: list[list[float]], xy) -> list[float]:
    out: list[float] = []
    for lon, lat in points:
        out += xy(lon, lat)
    return out


# ------------------------------------------------------------------ overflows
def clip_events(events: list[tuple[datetime, datetime | None, str]], start: datetime = START, n: int = HOURS):
    """Events inside the window as [start minute, end minute or None, end kind], minutes from the window's start. An
    event with no end seen ("running") keeps None: the page says the end was not seen, it never invents one."""
    end_w = start + timedelta(hours=n)
    out = []
    for a, b, kind in events:
        if a >= end_w or (b is not None and b < start):
            continue
        m = lambda t: round((t - start).total_seconds() / 60)   # noqa: E731
        out.append([max(0, m(a)), None if b is None else min(n * 60, m(b)), kind])
    return out


def load_events(snapshot_ids: set[str], history: Path, latest: Path):
    import pandas as pd
    spec = importlib.util.spec_from_file_location("twin_prepare", ROOT / "prototypes" / "river-twin" / "prepare_snapshot.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ev = mod.events_for(snapshot_ids, pd.read_parquet(history), pd.read_parquet(latest))
    by: dict[str, list] = defaultdict(list)
    for r in ev.itertuples(index=False):
        end = None if pd.isna(r.end) else r.end.to_pydatetime()
        by[r.site_id].append((r.start.to_pydatetime(), end, r.end_kind))
    return by


# ------------------------------------------------------------------ the guided steps
def _when(i: int, with_day: bool = True) -> str:
    t = START + timedelta(hours=i)
    h = t.hour
    clock = "midnight" if h == 0 else "noon" if h == 12 else f"{h % 12} {'am' if h < 12 else 'pm'}"
    return f"{clock} on {t.strftime('%A')} {t.day} December" if with_day else clock


def _peak(series: list[float | None], a: int, b: int) -> tuple[int, float]:
    k = max((k for k in range(a, b) if series[k] is not None), key=lambda k: series[k])
    return k, series[k]


def _low(series: list[float | None], a: int, b: int) -> tuple[int, float]:
    k = min((k for k in range(a, b) if series[k] is not None), key=lambda k: series[k])
    return k, series[k]


def _rain_total(doc: dict, a: int, b: int) -> list[tuple[str, float]]:
    out = []
    for g in doc["rain_gauges"]:
        vs = [v for v in g["mm"][a:b] if v is not None]
        out.append((g["name"], round(sum(vs), 1)))
    return sorted(out, key=lambda r: -r[1])


def _active(doc: dict, a: int, b: int) -> int:
    """Monitors with a discharge that overlaps hours [a, b)."""
    lo, hi = a * 60, b * 60
    return sum(any(e[0] < hi and (e[1] is None or e[1] >= lo) for e in o["events"]) for o in doc["overflows"])


def coverage(doc: dict, gid: str) -> tuple[int, int]:
    """Hours after the issue, to the window's end, where the measured level sat inside the forecast's 10 to 90% range."""
    g = next(g for g in doc["gauges"] if g["id"] == gid)
    inside = n = 0
    for j, (lo, hi) in enumerate(zip(g["fc"]["p10"], g["fc"]["p90"], strict=True)):
        v = g["level"][ISSUE_I + 1 + j]
        if v is None or lo is None:
            continue
        n += 1
        inside += lo <= v <= hi
    return inside, n


def story(doc: dict) -> list[dict]:
    """Seven steps, each a time, a gauge and two or three sentences whose numbers are read from doc."""
    G = {g["id"]: g for g in doc["gauges"]}
    lv = {k: g["level"] for k, g in G.items()}
    steps = []

    a, b = SPANS["first"]
    wet = _rain_total(doc, 0, 5)
    n_ev = _active(doc, 0, 5)
    lo, hi = 0, 5 * 60
    durs = [(e[1] - e[0]) for o in doc["overflows"] for e in o["events"] if e[0] < hi and (e[1] is None or e[1] >= lo)]
    short = sum(d is not None and d < 120 for d in durs)
    steps.append({"h": 2, "gauge": "F1906", "title": "Rain over the Dales",
                  "text": f"From {_when(0)}, rain fell on the upper Wharfe. In the five hours to midnight the wettest rain gauge "
                          f"({wet[0][0]}) measured {wet[0][1]} mm. {n_ev} of the {len(doc['overflows'])} storm overflows on the map "
                          f"reported a discharge in those hours; {short} of their {len(durs)} discharges lasted under two hours."})

    kl, vl = _low(lv["F1906"], a, 3)
    kp, vp = _peak(lv["F1906"], a, b)
    kt, vt = _peak(lv["F2002"], a, b)
    steps.append({"h": kt, "gauge": "F2002", "title": "The rise travels down the valley",
                  "text": f"At Netherside Hall the river went from {vl:.2f} m to {vp:.2f} m by {_when(kp, False)}. "
                          f"The rise reached Tadcaster, {round((G['F1906']['dist_km'] - G['F2002']['dist_km']))} km downstream, "
                          f"{kt - kp} hours later: {vt:.2f} m at {_when(kt)}."})

    wet = _rain_total(doc, 29, ISSUE_I + 1)
    steps.append({"h": 62, "gauge": "F1903", "title": "Two wetter days",
                  "text": f"From Monday 14 December to 6 pm on Tuesday the gauges measured between {wet[-1][1]} and {wet[0][1]} mm "
                          f"(the gauge {wet[0][0]} the most). Each stretch of river is shaded by its gauge: darker means higher, "
                          f"against that gauge's own lowest and highest in this week."})

    t = G["F2002"]["fc"]
    jp = max(range(len(t["p50"])), key=lambda j: t["p50"][j])
    steps.append({"h": ISSUE_I, "gauge": "F2002", "title": "6 pm Tuesday: a forecast is made",
                  "text": f"At {_when(ISSUE_I)}, our research river model forecast every gauge for the next five days. "
                          f"For Tadcaster its middle line peaked at {t['p50'][jp]:.2f} m at {_when(ISSUE_I + 1 + jp)}, "
                          f"and the top of its range reached {max(t['p90']):.2f} m. From here the chart shows that forecast: "
                          f"a dashed middle line, and a shaded range the model expected the level to fall inside 8 times in 10."})

    a, b = SPANS["second"]
    order = ["F1902", "L2009", "L2008", "L2007", "L2005", "F2004", "F2002"]
    pk = {g: _peak(lv[g], a, b) for g in order}
    n_ev = _active(doc, ISSUE_I, ISSUE_I + 24)
    steps.append({"h": pk["F2002"][0], "gauge": "L2007", "title": "The second rise, gauge by gauge",
                  "text": f"Overnight the peak moved down the river: Ilkley at {_when(pk['F1902'][0], False)}, "
                          f"Arthington {pk['L2007'][1]:.2f} m at {_when(pk['L2007'][0], False)}, "
                          f"Collingham at {_when(pk['L2005'][0], False)}, Tadcaster {pk['F2002'][1]:.2f} m at {_when(pk['F2002'][0], False)} on Wednesday. "
                          f"In the 24 hours after 6 pm Tuesday, {n_ev} overflow monitors reported a discharge."})

    inside = sum(coverage(doc, g["id"])[0] for g in doc["gauges"])
    hours = sum(coverage(doc, g["id"])[1] for g in doc["gauges"])
    ti, tn = coverage(doc, "F2002")
    steps.append({"h": pk["F2002"][0], "gauge": "F2002", "title": "What the forecast missed",
                  "text": f"At Tadcaster the river reached {pk['F2002'][1]:.2f} m; the forecast's middle line had said {t['p50'][jp]:.2f} m at most. "
                          f"There the measured level was inside the forecast's range in {ti} of {tn} hours, and across all "
                          f"{len(doc['gauges'])} gauges in {inside} of {hours}. One forecast in one storm: an illustration, not a test."})

    a, b = SPANS["third"]
    kp, vp = _peak(lv["F1906"], a, b)
    j = kp - ISSUE_I - 1
    f = G["F1906"]["fc"]
    wet = _rain_total(doc, a, b)
    steps.append({"h": kp, "gauge": "F1906", "title": "A third rise at the top of the river",
                  "text": f"More rain from Thursday ({wet[0][1]} mm at the gauge {wet[0][0]}) lifted Netherside Hall to {vp:.2f} m at "
                          f"{_when(kp)}, its highest of the week. Made {kp - ISSUE_I} hours earlier, the forecast's range for that hour was "
                          f"{f['p10'][j]:.2f} to {f['p90'][j]:.2f} m."})
    return steps


def answer(doc: dict) -> dict:
    """The exhibit's opening: a sentence or two, and the figures behind it. Numbers read from doc, as story()."""
    G = {g["id"]: g for g in doc["gauges"]}
    a, b = SPANS["second"]
    ki, _ = _peak(G["F1902"]["level"], a, b)
    kt, vt = _peak(G["F2002"]["level"], a, b)
    inside = sum(coverage(doc, g["id"])[0] for g in doc["gauges"])
    hours = sum(coverage(doc, g["id"])[1] for g in doc["gauges"])
    p50 = max(G["F2002"]["fc"]["p50"])
    say = (f"Rain sent three rises down the Wharfe in one week. The one that went highest at Tadcaster took {kt - ki} hours to get there from "
           f"Ilkley. A forecast made at 6 pm on 15 December had the measured level inside its range in {inside} of "
           f"{hours} gauge-hours, but at Tadcaster it expected {p50:.2f} m at most and the river reached {vt:.2f} m.")
    wet = _rain_total(doc, 0, doc["window"]["hours"])
    gap = {g["name"]: sum(v is None for v in g["mm"]) for g in doc["rain_gauges"]}
    n_mon = sum(bool(o["events"]) for o in doc["overflows"])
    n_ev = sum(len(o["events"]) for o in doc["overflows"])
    more = (f"Rain over the week at the five gauges: {', '.join(f'{v} mm {n}' + (f' ({gap[n]} hours not reported)' if gap[n] else '') for n, v in wet)}. "
            f"{n_mon} of the {len(doc['overflows'])} overflow monitors reported {n_ev} discharges in the week. "
            f"The range is the forecast's 10 to 90%: the model expected the level inside it 8 times in 10. "
            f"In this storm {round(100 * inside / hours)}% of gauge-hours were inside it. Over 21 months of past levels "
            f"the same model's range held only {BACKTEST['interval_hold']}, and it did worse than assuming the river "
            f"stays where it is, so one good week says little about the model. "
            f"The window runs from {_when(0)} to {_when(doc['window']['hours'] - 1)}, GMT.")
    return {"say": say, "more": more}


# ------------------------------------------------------------------ assembly
def nearest(p: dict, marks: list[tuple[str, float, float]]) -> str:
    """'near Ilkley', or '13 km north-west of Kettlewell' when the nearest mark is 3 km or more away."""
    k = math.cos(math.radians(p["lat"]))
    name, lat, lon = min(marks, key=lambda m: (m[1] - p["lat"]) ** 2 + ((m[2] - p["lon"]) * k) ** 2)
    dy, dx = (p["lat"] - lat) * 111.2, (p["lon"] - lon) * k * 111.2
    km = math.hypot(dx, dy)
    if km < 3:
        return f"near {name}"
    words = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"]
    return f"{round(km)} km {words[round(math.degrees(math.atan2(dx, dy)) / 45) % 8]} of {name}"


def build(snapshot: dict, levels: dict[str, list], rain: dict[str, list], events: dict[str, list]) -> dict:
    s = snapshot
    assert parse(s["time"]["start"]) == START and parse(s["time"]["now"]) == START + timedelta(hours=ISSUE_I)
    xy, h, scale, kx = frame(s["outline"])
    models = {m["id"]: m for m in s["model"]}
    gauges = []
    for g in s["gauges"]:
        m, obs = models[g["id"]], levels[g["id"]]
        # the readings must be the snapshot's own for the 72 hours it holds
        for k, v in enumerate(m["obs"]):
            if v is not None and (obs[k] is None or abs(obs[k] - v) > 0.0065):   # the snapshot holds centimetres
                raise ValueError(f"{g['id']} hour {k}: snapshot {v}, readings {obs[k]}")
        n_fc = HOURS - ISSUE_I - 1
        gauges.append({"id": g["id"], "name": g["label"], "xy": xy(g["lon"], g["lat"]),
                       "dist_km": round(g["dist_out_m"] / 1000, 1), "link": g["link"],
                       "level": obs,
                       "fc": {q: [round(v, 3) for v in m[q][:n_fc]] for q in ("p10", "p50", "p90")}})
    gi = {g["id"]: i for i, g in enumerate(gauges)}
    links = [{"p": flat(lk["c"], xy), "w": round(math.sqrt(lk["up"] / max(x["up"] for x in s["links"])), 3),
              "g": gi.get(lk["gauge"])} for lk in s["links"]]
    # EA rain gauges have no names ("Rainfall station"): each is called after the nearest town or river gauge
    marks = [(t["name"], t["lat"], t["lon"]) for t in s["towns"]] + [(g["label"], g["lat"], g["lon"]) for g in s["gauges"]]
    rgs = []
    for g in s["rain_gauges"]:
        mm = rain[g["id"]]
        # Rain gauges report late: an hour the snapshot lacked, or the hour just before such a gap (part-read), may
        # have arrived since. Those are counted as late; any other difference stops the build.
        late = 0
        for k, v in enumerate(g["hourly"]):
            edge = v is None or (k + 1 < len(g["hourly"]) and g["hourly"][k + 1] is None)
            if mm[k] is None and v is not None:
                raise ValueError(f"rain {g['id']} hour {k}: snapshot {v}, no reading now")
            if v is None or abs(mm[k] - v) > 0.11:
                if not edge:
                    raise ValueError(f"rain {g['id']} hour {k}: snapshot {v}, readings {mm[k]}")
                late += 1
        rgs.append({"id": g["id"], "name": nearest(g, marks), "xy": xy(g["lon"], g["lat"]), "mm": mm,
                    "late_hours": late})
    steps_before = (ISSUE_I + 1) // 3   # the estimate's 3-hour steps that end by the issue hour
    cells = [xy(lon, lat) for lat, lon in s["rain_grid"]]
    dlat = 0.05
    est = {"cell": [round(dlat * kx * scale, 1), round(dlat * scale, 1)], "xy": cells, "step_h": 3,
           "mm": [[round(v, 1) if v is not None else None for v in row] for row in s["rain_field_3h"][:steps_before]]}
    ovs = []
    for o in s["overflows"]:
        ovs.append({"id": o["id"], "water": o["watercourse"], "xy": xy(o["lon"], o["lat"]),
                    "events": clip_events(events.get(o["id"], []))})
    doc = {
        "schema": SCHEMA, "version": 1, "made": MADE, "outcomes_to": iso(START + timedelta(hours=HOURS - 1))[:10],
        "title": "Replay of 12 to 19 December 2026, River Wharfe above Tadcaster",
        "kind": "replay",
        "window": {"start": iso(START), "hours": HOURS, "end": iso(START + timedelta(hours=HOURS - 1)),
                   "issue": iso(START + timedelta(hours=ISSUE_I)), "issue_i": ISSUE_I,
                   "rain_estimate_to": iso(START + timedelta(hours=ISSUE_I)),   # Open-Meteo hour k is the rain of hour k-1 to k
                   "overflows_polled_to": None},
        "frame": {"w": FRAME_W, "h": h},
        "outline": flat(s["outline"], xy),
        "links": links,
        "towns": [{"name": t["name"], "xy": xy(t["lon"], t["lat"])} for t in s["towns"]],
        "gauges": gauges,
        "rain_gauges": rgs,
        "rain_estimate": est,
        "overflows": ovs,
        "sources": SOURCES,
        "made_from": {"snapshot": "prototypes/river-twin/data/wharfe-2026-12-15.json",
                      "readings": "EA flood-monitoring readings, read 19 December 2026",
                      "overflow_polls": "state release live_history.parquet, read 19 December 2026"},
    }
    doc["tour"] = story(doc)
    doc["answer"] = answer(doc)
    return doc


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--snapshot", type=Path, default=ROOT / "prototypes" / "river-twin" / "data" / "wharfe-2026-12-15.json")
    ap.add_argument("--ea-dir", type=Path, required=True)
    ap.add_argument("--history", type=Path, required=True)
    ap.add_argument("--latest", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    s = json.loads(a.snapshot.read_text())
    levels = {g["id"]: hourly(read_csv(a.ea_dir / f"{g['id']}-level-stage-i-15_min-m.csv"), "mean") for g in s["gauges"]}
    rain = {}
    for g in s["rain_gauges"]:
        p = rain_file(a.ea_dir, g["id"])
        if p is None:
            raise SystemExit(f"no rainfall readings for {g['id']} in {a.ea_dir}")
        rain[g["id"]] = hourly(read_csv(p), "sum")
    events = load_events({o["id"] for o in s["overflows"]}, a.history, a.latest)
    doc = build(s, levels, rain, events)
    import pandas as pd
    polled = pd.read_parquet(a.history, columns=["fetched_at"]).fetched_at.max()
    doc["window"]["overflows_polled_to"] = iso(polled.to_pydatetime().replace(second=0, microsecond=0))
    a.out.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    print(f"wrote {a.out} ({a.out.stat().st_size:,} bytes)")
    for st in doc["tour"]:
        print("-", st["title"], ":", st["text"])


if __name__ == "__main__":
    main()
