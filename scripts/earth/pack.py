"""One region of SwimSignal Earth as one file: everything the map draws, with the time and kind of every figure.

    python scripts/earth/pack.py --live <folder of the site's own data files> --state <poll history> --ea <readings.py's folder>
        --field <field.py's folder> --now 2026-12-22T11:00Z --out <data folder>

Nothing is asked of any service here: every input is a file already read. A figure that is missing is null and drawn as
missing. Nothing is carried forward, joined across a gap, or worked out for a place that has none."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import geopandas as gpd
import pandas as pd
from regions import REGIONS, inside

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from dipcast import daylight, replay  # noqa: E402
from dipcast.overflow_names import plain_name  # noqa: E402
from lake_satview import crop_box  # noqa: E402
from upstream_history import rules  # noqa: E402

PAST, AHEAD = 48, 120
TOWNS = json.loads((ROOT / "data" / "raw" / "places.json").read_text())["places"]


def load(p: Path):
    return json.loads(p.read_text())


def iso(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ")


def readings(folder: Path, name: str) -> dict[datetime, float] | None:
    """{time: value}, or None where the gauge was asked for and never answered."""
    p = folder / (name.replace(":", "_").replace("/", "_") + ".csv.json")
    if not p.exists():
        return None
    out = {}
    for r in load(p):
        if isinstance(r[1], int | float) and math.isfinite(r[1]):
            out[rules.utc(r[0] if r[0][-1] == "Z" or "+" in r[0] else r[0] + "Z")] = float(r[1])
    return out


def kept(old: dict | None, part: str) -> dict:
    """{id: record} of the file being replaced. A replay is a stored record: a refresh takes it over, and never asks for it again."""
    return {x["id"]: x for x in (old or {}).get(part, [])}


def first(folder: Path, names: list[str]) -> dict[datetime, float] | None:
    """The readings of the first of a gauge's measures that has any; None where none was answered."""
    got = [r for n in names if (r := readings(folder, n)) is not None]
    return next((r for r in got if r), got[0] if got else None)


def hourly(got: dict, start: datetime, hours: int) -> list:
    """The reading on each hour itself, or within five minutes of it (the temperature sensors report at 1 minute past)."""
    out = []
    for i in range(hours + 1):
        t = start + timedelta(hours=i)
        near = min((u for u in got if abs(u - t) <= timedelta(minutes=5)), key=lambda u: abs(u - t), default=None)
        out.append(None if near is None else round(got[near], 3))
    return out


def gauges(ea: Path, key: str, now, r0, box, old: dict | None = None) -> tuple[list, list, list]:
    levels, rain, temps = [], [], []
    was, wet = kept(old, "gauges"), kept(old, "rain")
    for s in load(ea / f"{key}-level.json"):
        got = first(ea, s["measures"])
        doc = {k: s[k] for k in ("id", "name", "river", "lat", "lon", "low", "high")}
        if got is None:
            levels.append(doc | {"read": False})
            continue
        got = {t: v for t, v in got.items() if t <= now}
        last = max(got, default=None)
        levels.append(doc | {"read": True, "m": hourly(got, now - timedelta(hours=PAST), PAST), "r": was.get(s["id"], {}).get("r", [None] * 49) if old else hourly(got, r0, 48),
                             "last": last and [iso(last), round(got[last], 3)]})
    for s in load(ea / f"{key}-rainfall.json"):
        got = first(ea, s["measures"])
        doc = {k: s[k] for k in ("id", "name", "lat", "lon")}
        if doc["name"] in (None, "Rainfall station"):   # most have no name of their own
            doc["name"] = "the gauge near " + min(TOWNS, key=lambda p: math.hypot(p[1] - s["lat"], (p[2] - s["lon"]) * math.cos(math.radians(s["lat"]))))[0].split(",")[0]
        if got is None:
            rain.append(doc | {"read": False})
            continue
        got = {t: v for t, v in got.items() if t <= now}
        rain.append(doc | {"read": True, "mm": rules.rain_hours(got, now - timedelta(hours=PAST)), "r": wet.get(s["id"], {}).get("r", [None] * 48) if old else rules.rain_hours(got, r0),
                           "last": iso(max(got)) if got else None})
    # A gauge that caught under a tenth of the middle one is most likely blocked: marked, and never the wettest or driest.
    for part in ("mm", "r"):
        ok = {g["id"]: {i: v for i, v in enumerate(g[part]) if v is not None} for g in rain if g["read"]}
        for g in rain:
            if g["read"] and g["id"] in rules.reads_low(ok):
                g["low_" + part] = True
    for s in load(ea / f"{key}-temperature.json"):
        m = next((m for m in s["measures"] if m.get("parameter", "").lower() == "temperature" and m.get("period") == 900), None)
        got = m and readings(ea, "T:" + m["@id"].rsplit("/", 1)[1])
        got = {t: v for t, v in (got or {}).items() if t <= now}
        if got and max(got) > now - timedelta(hours=PAST):
            said = {"E": "", "PS": "", "DS": "downstream", "US": "upstream", "R-B": "right bank", "L-B": "left bank", "GAUGING": "", "STATION": "", "NEAR": "near"}
            name = " ".join(filter(None, (said.get(w, w.title()) for w in s["label"].replace("_", " ").split() if not w[:4].isdigit())))
            temps.append({"id": s.get("notation") or s["@id"].rsplit("/", 1)[1], "name": name, "lat": s["lat"], "lon": s["long"],
                          "c": hourly(got, now - timedelta(hours=PAST), PAST), "last": [iso(max(got)), round(got[max(got)], 1)]})
    return levels, rain, temps


def spills(live: Path, state: dict, box, now, r0, old: dict | None = None) -> tuple[list, dict]:
    """Every monitored overflow in the box, with each spill its company's feed reported in the two windows."""
    s, w, n, e = box
    z = 10
    tile = lambda la, lo: (int((lo + 180) / 360 * 2**z), int((1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * 2**z))
    (x0, y0), (x1, y1) = tile(n, w), tile(s, e)
    feats = {}
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            p = live / "overflows" / f"{x}-{y}.json"
            for f in load(p)["features"] if p.exists() else []:
                lon, lat = f["geometry"]["coordinates"]
                if inside(box, lat, lon):
                    feats[f["properties"]["site_id"]] = (lat, lon, f["properties"])
    hist = replay.group_history(state["history"], set(feats))
    polled = state["polled"]
    windows = {"ev": (now - timedelta(hours=PAST), polled), "rev": (r0, r0 + timedelta(hours=48))}
    out, polls, was = [], {}, kept(old, "overflows")
    for sid, (lat, lon, p) in sorted(feats.items()):
        co, rows = p["company"], hist.get(sid, [])
        cur = state["latest"].get(sid)
        doc = {"id": sid, "name": plain_name(p["site_name"]) if p.get("site_name") else "Storm overflow", "company": co, "water": p.get("receiving_watercourse"),
               "lat": round(lat, 5), "lon": round(lon, 5), "feed": bool(p["has_live"] and cur is not None and len(rows)), "state": p["data_state"], "status": p["status"]}
        if doc["feed"]:
            gaps = rules.poll_gaps(state["polls"].get(co, []), polled - timedelta(days=17), polled)
            spans = replay.spill_intervals(rows, cur, pd.Timestamp(polled), gaps)
            off = replay.offline_spans(rows, cur, pd.Timestamp(polled))
            for k, (a, b) in windows.items():
                if old and k == "rev":
                    doc |= {q: was[sid][q] for q in ("rev", "roff") if q in was.get(sid, {})}
                    continue
                got = [x for q in spans if (x := rules.spill_span(q, a, b, polled))]
                if got:
                    doc[k] = got
                o = [[rules.minutes(max(q["from"], pd.Timestamp(a)), a), rules.minutes(min(q["to"] if q["to"] is not None else pd.Timestamp(polled), pd.Timestamp(b)), a)] for q in off]
                if any(q[0] < q[1] for q in o):
                    doc["off" if k == "ev" else "roff"] = [q for q in o if q[0] < q[1]]
        out.append(doc)
    for co in sorted({d["company"] for d in out if d["feed"]}):
        got = {}
        for k, (a, b) in windows.items():
            if old and k == "rev":
                got[k] = old["polls"].get(co, {}).get(k, {"n": 0, "longest_gap_h": 48})
                continue
            at = [t for t in state["polls"].get(co, []) if a <= t <= b]
            g = rules.poll_gaps(at, a, b)
            got[k] = {"n": len(at), "longest_gap_h": round(max(((q - p).total_seconds() / 3600 for p, q in g), default=0), 1)}
        polls[co] = got
    return out, polls


def places(live: Path, box, levels: dict, heroes: dict) -> list:
    out = []
    for s in load(live / "lite.json")["spots"]:
        if not inside(box, s["lat"], s["lon"]):
            continue
        est, ahead, up, rv = s.get("water_temp_est"), s.get("water_temp_days"), s.get("upstream_summary") or {}, s.get("river_state") or {}
        d = {"id": s["id"], "name": s["name"], "kind": s["kind"], "water": s["river"], "lat": s["lat"], "lon": s["lon"], "osm": s["source"] == "openstreetmap",
             "days": levels[s["id"]], "issued": s["query"]["issued_at"][:16] + "Z",
             "temp": est and {"date": est["date"], "c": est["temp_c"], "typical": est.get("typical_c"), "within": est.get("within_c"), "tested": est["tested"],
                              "ahead": [[x["date"], x["temp_c"]] for x in ahead["days"]] if ahead else [], "ahead_within": ahead and ahead["give_or_take_c"]},
             "up": {"n": up.get("overflows", 0), "live": up.get("with_live_feed", 0)}, "official": s.get("official") or [], "alerts": s.get("flood_alerts"),
             "poor": (s.get("classification") or {}).get("class") == "poor", "rating": s.get("classification") and [s["classification"]["class"], s["classification"]["year"]]}
        if rv.get("station"):
            d["gauge"] = {"station": rv["station"], "id": (rv.get("measure") or "").split("-level-")[0], "km": rv.get("distance_km"), "same": rv.get("same_river"),
                          "ahead": [[a["day"], a["band"], a["level_m"], a["change"]] for a in rv.get("ahead") or []], "issued": next((a["issued_at"] for a in rv.get("ahead") or []), None)}
        if s.get("no_river_why") or s.get("error"):
            d["none"] = True
        h = heroes.get(s["id"])
        if h:
            d["photo"] = {k: h[k] for k in ("file", "credit", "taken", "source", "licence", "licence_name")}
        t = live / "spot" / f"{s['id']}-trace.json"
        if t.exists():
            doc = load(t)
            d["trace"] = {"lines": doc["lines"], "overflows": [o[0] for o in doc["overflows"]], "cut": len(doc["cut_ends"])}
        hr = live / "hourly" / f"{s['id']}.json"
        if hr.exists():
            doc = load(hr)
            d["hourly"] = {"start": doc["start"], "coarse_from": doc["coarse_from"], "made": doc["made_at"], **{k: doc["hourly"][k] for k in ("wind", "from", "gust", "air", "rain")}}
        out.append(d)
    return out


def official_waters(live: Path, box) -> tuple[list, dict]:
    """The Environment Agency's bathing waters with no SwimSignal forecast. Only what the Agency has published."""
    at = load(ROOT / "data" / "raw" / "bathing_water_points.json")["england"]
    doc = load(live / "coastal.json")
    out = []
    for s in doc["sites"]:
        p = at.get(s["id"])
        if p and inside(box, *p):
            smp = s.get("sample") or {}
            out.append({"id": s["id"], "name": s["name"], "lat": p[0], "lon": p[1], "rating": s.get("rating") and [s["rating"]["value"], s["rating"]["year"]], "profile": s["profile"],
                        "advice": (s.get("advice") or {}).get("state"), "sample": smp.get("taken_at"), "sea": (s.get("sea_temp") or {}).get("temp_c") if isinstance(s.get("sea_temp"), dict) else None})
    return out, {"england": doc["status"], "error": doc.get("catalogue_error"), "last": (doc.get("catalogue_fetched_at") or "")[:10]}


def pictures(live: Path, box) -> list:
    """The site's own dated Sentinel-2 crops, and where each lies: the outline's box and margin, as lake_satview.py cut it."""
    lakes = gpd.read_parquet(ROOT / "data" / "processed" / "lakes.parquet").set_index("wb_id")
    out, seen = [], {}
    for s in load(live / "lite.json")["spots"]:
        v = s.get("lake_satview")
        if v and inside(box, s["lat"], s["lon"]):
            seen.setdefault(v["img"], {"v": v, "places": []})["places"].append(s["id"])
    for img, d in seen.items():
        wb = img.split("/")[1].split("-")[0]
        g = lakes.loc[[wb]].to_crs(32630)
        x0, y0, x1, y1 = crop_box(g.geometry.iloc[0].bounds)
        sw, ne = gpd.GeoSeries(gpd.points_from_xy([x0, x1], [y0, y1]), crs=32630).to_crs(4326)
        out.append({"lake": lakes.loc[wb].lake_name, "date": d["v"]["date"], "img": Path(img).name, "box": [round(sw.y, 5), round(sw.x, 5), round(ne.y, 5), round(ne.x, 5)], "places": d["places"]})
    return out


def trial(r0) -> dict:
    """The river level model's 15 December forecast on the Wharfe, as Research Lab exhibit 11 publishes it. A research model."""
    d = load(ROOT / "data" / "research" / "storm_wharfe_2026_12.v1.json")
    issue = rules.utc(d["window"]["issue"])
    first = issue + timedelta(hours=1)
    return {"what": "River level model, a trial", "issue": iso(issue), "first": round((first - r0).total_seconds() / 3600), "credit": d["sources"]["forecast"],
            "gauges": {g["id"]: {k: g["fc"][k] for k in ("p10", "p50", "p90")} for g in d["gauges"]}}


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("live", "state", "ea", "field", "out"):
        ap.add_argument("--" + k, type=Path, required=True)
    ap.add_argument("--now", required=True)
    ap.add_argument("--old", type=Path, help="the data folder being refreshed: its storm replays are taken over as they are")
    a = ap.parse_args()
    now = rules.utc(a.now)
    log = pd.read_parquet(a.state / "poll_log.parquet")
    log = log[log.n_known > 0]
    polls = {c: [t.to_pydatetime() for t in g["fetched_at"]] for c, g in log.groupby("company")}
    latest = pd.read_parquet(a.state / "live_latest.parquet")
    state = {"history": pd.read_parquet(a.state / "live_history.parquet"), "latest": {str(r["site_id"]): r for r in latest.to_dict("records")}, "polls": polls,
             "polled": max(t for v in polls.values() for t in v)}
    levels = json.loads(subprocess.run(["node", str(Path(__file__).with_name("levels.cjs")), str(a.live / "lite.json")], check=True, capture_output=True, text=True).stdout)
    lite, heroes = load(a.live / "lite.json"), load(a.live / "hero.json")
    a.out.mkdir(parents=True, exist_ok=True)
    for key, reg in REGIONS.items():
        box, r0 = reg["box"], rules.utc(reg["replay"][0])
        old = load(a.old / f"{key}.json") if a.old else None
        if old and old["replay"]["from"] != iso(r0):
            raise SystemExit(f"{key}: the replay in regions.py is not the one in {a.old}. Run without --old, on readings that reach back to it.")
        lv, rn, tm = gauges(a.ea, key, now, r0, box, old)
        ov, pl = spills(a.live, state, box, now, r0, old)
        off, read = official_waters(a.live, box)
        mid = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        doc = {"schema": "swimsignal.earth-region", "version": 1, "id": key, "name": reg["name"], "box": box, "home": reg["home"], "opens_on": reg["place"],
               "now": iso(now), "past": PAST, "ahead": AHEAD, "issued": lite["generated_at"][:16] + "Z", "polled": iso(state["polled"]),
               "replay": {"from": iso(r0), "to": reg["replay"][1], "trial": trial(r0) if key == "wharfe" else None},
               "light": {"now": daylight.days(*mid, now - timedelta(days=2), 9), "replay": daylight.days(*mid, r0, 3)},
               "places": places(a.live, box, levels, heroes), "waters": off, "official": {**read, "spots": lite["build"].get("official_advice"), "alerts_unchecked": lite["build"].get("flood_alerts_unchecked")},
               "gauges": lv, "rain": rn, "temps": tm, "overflows": ov, "polls": pl, "satellite": pictures(a.live, box), "field": load(a.field / f"{key}-field.json")}
        p = a.out / f"{key}.json"
        p.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")
        print(f"{key}: {p.stat().st_size / 1e3:.0f} kB; places {len(doc['places'])}, official waters {len(off)}, gauges {len(lv)} ({sum(not g['read'] for g in lv)} not read), "
              f"rain {len(rn)} ({sum(not g['read'] for g in rn)} not read), sensors {len(tm)}, overflows {len(ov)} ({sum(not o['feed'] for o in ov)} no feed, "
              f"{sum('ev' in o for o in ov)} spilled in 48 h, {sum('rev' in o for o in ov)} in the replay), pictures {len(doc['satellite'])}")


if __name__ == "__main__":
    main()
