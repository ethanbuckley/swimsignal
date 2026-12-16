"""Write shared/data.js for the three redesign prototypes from SwimSignal's own published state.

    python prototypes/redesign-2026-12/tools/make_data.py STATE_DIR

STATE_DIR holds files downloaded read-only from the repository's `state` release (gh api ... releases/assets/<id>):
issued-2026-11.parquet, issued-2026-12.parquet, water_temp_estimates.parquet, live_latest.parquet,
ecoli_samples.parquet and dipcast.duckdb. Nothing here writes to the archive, the state or any model: it reads the
latest issued forecast (15 Dec 2026, 21:59 UTC) and copies what the prototypes draw. Prototype only; not built
into the site.
"""
from __future__ import annotations

import csv
import json
import sys
import tomllib
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parents[1] / "shared" / "data.js"
sys.path.insert(0, str(ROOT / "src"))
from dipcast.hero_photos import hero  # noqa: E402

state = Path(sys.argv[1])
c = duckdb.connect()


def q(sql):
    return c.sql(sql).fetchall()


# Places, as the site lists them
places = {}
for name in ("spots.csv", "spots-scotland.csv", "spots-osm.csv"):
    with open(ROOT / name) as f:
        for r in csv.DictReader(f):
            places[r["id"]] = {"id": r["id"], "name": r["name"], "lat": float(r["lat"]), "lon": float(r["lon"]),
                               "kind": r["kind"], "river": r.get("river") or "", "source": r["source"],
                               "area": r["area"], "trial": bool(r.get("trial"))}

iss = state / "issued-2026-12.parquet"
latest = q(f"select max(issued_at) from '{iss}'")[0][0]
for spot, rec in q(f"select spot, record from '{iss}' where issued_at = '{latest}'"):
    if spot not in places:
        continue
    d = json.loads(rec)
    p = places[spot]
    p["level"] = d.get("level")
    p["now"] = {k: d.get(k) for k in ("nowLevel", "nowScore", "discharging", "recent", "reporting", "upstream",
                                      "gap", "clears")}
    p["days"] = [{"date": x["date"], "level": x.get("level"), "score": x.get("score"), "rain": x.get("rain"),
                  "expect": x.get("expect"), "by": x.get("by"), "missing": x.get("missing")} for x in d.get("days") or []]
    for k in ("rating", "algae", "sample", "official"):
        p[k] = d.get(k)

# Ensemble members of the spill score and the E. coli estimate, per lead, from the forecast log
db = duckdb.connect(str(state / "dipcast.duckdb"), read_only=True)
# Each place's rows carry their own issue time (a build stamps every place separately), so take each place's
# latest issue within the last build, not one shared time.
fp_at = db.sql("select max(issued_at) from forecast_points").fetchall()[0][0]
rows = db.sql(f"""select lat, lon, lead, risk, risk_members, p_ecoli, rain_48h from forecast_points
                  where issued_at > timestamptz '{fp_at}' - interval 3 hour
                  qualify issued_at = max(issued_at) over (partition by lat, lon) order by lead""").fetchall()
by_xy = {}
for lat, lon, lead, risk, mem, pe, rain in rows:
    by_xy.setdefault((round(lat, 4), round(lon, 4)), []).append(
        {"lead": lead, "risk": round(risk, 3) if risk is not None else None,
         "members": [round(float(m), 3) for m in (mem or [])], "pe": round(pe, 3) if pe is not None else None,
         "rain48": rain})
for p in places.values():
    p["points"] = by_xy.get((round(p["lat"], 4), round(p["lon"], 4)))

# Each place's upstream overflows at the latest issue (forecast_overflows is keyed by the place's own lat/lon)
fo_at = db.sql("select max(issued_at) from forecast_overflows").fetchall()[0][0]
live = {r[0]: r for r in q(f"""select site_id, company, status, latest_event_start, latest_event_end, lat, lon,
                                 receiving_watercourse, feed_down_since from '{state / 'live_latest.parquet'}'""")}
fo = db.sql(f"""select lat, lon, site_id, lead, p_cal, weight, travel_h, has_live from forecast_overflows
                where issued_at > timestamptz '{fo_at}' - interval 3 hour
                qualify issued_at = max(issued_at) over (partition by lat, lon) order by lead""").fetchall()
ups = {}
for lat, lon, sid, lead, p, w, h, has_live in fo:
    key = (round(lat, 4), round(lon, 4))
    o = ups.setdefault(key, {}).setdefault(sid, {"id": sid, "w": round(w, 3), "h": round(h, 1), "live": has_live,
                                                 "p": [None] * 5})
    if 0 <= lead < 5:
        o["p"][lead] = round(p, 3)
contributors = {}
for p in places.values():
    lst = sorted(ups.get((round(p["lat"], 4), round(p["lon"], 4)), {}).values(), key=lambda o: -o["w"])[:15]
    for o in lst:
        lv = live.get(o["id"])
        if lv:
            o.update({"co": lv[1], "st": lv[2], "ls": str(lv[3])[:16] if lv[3] else None,
                      "le": str(lv[4])[:16] if lv[4] else None, "lat": round(lv[5], 4), "lon": round(lv[6], 4),
                      "rw": lv[7], "down": bool(lv[8])})
    if lst:
        contributors[p["id"]] = lst

# Names, spills a year and distance along the river, and the traced river path for the showcase places, from
# the Research Lab's per-place files (prototypes/research-lab/assets/paths/, written by the build from the same
# trace). The path itself is copied only for the places the prototypes open in full, to keep the file small.
SHOWCASE = {"wharfe-burnsall", "lune-crook-o-lune", "bw-ukd1203-45625", "bw-ukh1201-09801", "gordale-janets-foss",
            "bw-ukj2310-11945", "osm-windermere-waterhead", "eden-lazonby", "bw-uke4100-08901"}
paths = {}
for pid in places:
    f = ROOT / "prototypes" / "research-lab" / "assets" / "paths" / f"{pid}.json"
    if f.exists():
        d = json.loads(f.read_text())
        named = {o["id"]: o for o in d.get("overflows") or []}
        for o in contributors.get(pid, []):
            n = named.get(o["id"])
            if n:
                o.update({"name": n.get("name"), "yr": n.get("spills_a_year"), "km": n.get("distance_km")})
        if pid in SHOWCASE:
            lines = []
            for ln in d.get("lines") or []:
                cs = ln.get("coords") if isinstance(ln, dict) else ln
                if cs and isinstance(cs[0], list) and isinstance(cs[0][0], list):
                    cs = [pt for part in cs for pt in part]
                lines.append([v for pt in cs for v in (round(pt[0], 4), round(pt[1], 4))])
            paths[pid] = lines

# Every monitored overflow on the map: 1 discharging, 2 stopped within 48 h, 3 no current reading, 0 not discharging
overflows = []
for sid, co, st, ls, le, lat, lon, rw, down in live.values():
    if lat is None:
        continue
    code = 1 if st == 1 else 3 if (st == -1 or down) else 0
    if code == 0 and le is not None and (latest - le).total_seconds() < 48 * 3600:
        code = 2
    overflows.append([round(lat, 3), round(lon, 3), code])

# Water temperature on today and the next days, at the latest issue (water_temp_days_v1; give or take 3 °C)
wt_at = db.sql("select max(issued_at) from water_temp_days_v1").fetchall()[0][0]
for spot, date, route, t, air in db.sql(f"""select spot, target_day, route, temp_c, air_7d_c from water_temp_days_v1
                                         where issued_at = '{wt_at}' order by lead""").fetchall():
    if spot in places:
        places[spot].setdefault("wt", []).append({"date": str(date), "c": t, "route": route, "air": air})

# Each place's level on each past day: the last issue of the day, today's level (Nov and Dec 2026)
history = {}
for f in ("issued-2026-11.parquet", "issued-2026-12.parquet"):
    for spot, at, rec in q(f"""select spot, issued_at, record from '{state / f}' qualify
                               row_number() over (partition by spot, cast(issued_at as date) order by issued_at desc) = 1
                               order by issued_at"""):
        d = json.loads(rec)
        day0 = (d.get("days") or [{}])[0]
        # [date, level right now, its score, rain, today's issued level as the headline reads it (or the plain level)]
        history.setdefault(spot, []).append([str(at)[:10], d.get("nowLevel"), d.get("nowScore"), day0.get("rain"),
                                             day0.get("level") or d.get("level")])

# Lab samples this season (Environment Agency, 2026)
samples = {}
for t, e, qual, bw, name in q(f"select sample_time, ecoli, ecoli_qual, bw_id, name from '{state / 'ecoli_samples.parquet'}' order by sample_time"):
    samples.setdefault(bw, []).append([str(t)[:10], e, qual])

# The opening photo of each place, by the build's own rule
for p in places.values():
    g = ROOT / "guides" / f"{p['id']}.toml"
    if g.exists():
        h = hero(tomllib.loads(g.read_text()).get("photo"))
        if h:
            p["photo"] = h

data = {"issued_at": str(latest), "forecast_points_at": str(fp_at), "overflows_at": str(fo_at),
        "places": list(places.values()), "contributors": contributors, "overflows": overflows,
        "history": history, "samples": samples, "paths": paths}
OUT.write_text("/* Generated by tools/make_data.py from the state release: the forecast issued " + str(latest)[:16]
               + " UTC. Prototype data, not for publication. */\nwindow.SS_DATA = "
               + json.dumps(data, separators=(",", ":"), default=str) + ";\n")
print(OUT, OUT.stat().st_size, len(places), len(contributors), len(overflows))
