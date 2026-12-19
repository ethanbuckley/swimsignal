"""RIVER-LEVEL-AHEAD, exploratory on seen data (19 Dec 2026): how often the page's 'readings have moved away' warning would fire at each gauge on the
shadow log since 15 Dec 2026, under the live rule (|reading - day-1 forecast| > 0.12 m) and a per-gauge rule (2x the
gauge's day-1 frozen-backtest error). Inputs, read only: argv[1] a copy of the state release's verification_archive.duckdb, argv[2] a gauge_levels.json
store (level_history) holding the EA 15-minute readings since 15 Dec; argv[3] the output JSON. Run from the repo root
with PYTHONPATH=src. Nothing here changes the page or a log."""
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime, timedelta
import duckdb
from dipcast import river_level_ahead as rla

VA, STORE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
res = json.load(open("docs/river-level-ahead/result.json"))["leads"]["1"]["by_gauge"]
gs = rla.gauges()
store = json.load(open(STORE))["gauges"]
read = {}
for k, rows in store.items():
    ref = rla.ref_of(k)
    if ref in gs:
        read[ref] = [(datetime.fromtimestamp(t, UTC), v) for t, v in rows]
con = duckdb.connect(VA, read_only=True)
rows = con.execute("""SELECT location_id, cast(issue_day AS varchar), cast(valid_day AS varchar), lead_days, prediction,
  category, strftime(timezone('UTC', issued_at), '%Y-%m-%dT%H:%M:%SZ'), baseline_prediction
  FROM archive_v1 WHERE source = 'shadow_river_level_ahead_v1' AND lead_days = 1 ORDER BY issued_at""").fetchall()
# One issue per gauge and day: the first (the build makes it once a UTC day).
first = {}
for g, iday, vday, lead, pred, cat, iss, pers in rows:
    first.setdefault((g, iday), (vday, pred, cat, datetime.fromisoformat(iss.replace("Z", "+00:00")), pers))
limit = max(t for r in read.values() for t, _ in r)
out = defaultdict(lambda: {"shown_readings": 0, "fire_012": 0, "fire_2mae": 0, "fire_band": 0, "fire_max": 0, "issues_fired_max": 0, "issues": 0,
                           "issues_fired_012": 0, "issues_fired_2mae": 0, "errs": []})
pairs = []
for (g, iday), (vday, pred, cat, iss, pers) in sorted(first.items()):
    if g not in read or g not in res:
        continue
    t2 = min(datetime.fromisoformat(iday).replace(tzinfo=UTC) + timedelta(days=1), limit)  # shown until the next UTC day
    shown = [(t, v) for t, v in read[g] if iss < t <= t2]
    if not shown:
        continue
    thr2 = 2 * res[g]["mae_cand"]
    lo, hi = gs[g]["low"], gs[g]["high"]
    o = out[g]; o["issues"] += 1
    f12 = f2 = fm = False
    thrm = max(0.12, thr2)
    for t, v in shown:
        d = abs(v - pred)
        o["shown_readings"] += 1
        o["fire_012"] += d > 0.12; o["fire_2mae"] += d > thr2
        o["fire_band"] += rla.band((v - lo) / (hi - lo)) != cat
        f12 |= d > 0.12; f2 |= d > thr2
        o["fire_max"] += d > thrm; fm |= d > thrm
    o["issues_fired_012"] += f12; o["issues_fired_2mae"] += f2; o["issues_fired_max"] += fm
    # The day-1 forecast's own error, where the whole target UTC day is in the readings.
    day = [v for t, v in read[g] if t.date().isoformat() == vday]
    if len(day) >= 90:
        mean = sum(day) / len(day)
        pairs.append({"g": g, "issue": iday, "err": abs(pred - mean), "pers_err": abs(pers - mean), "fired_012": f12, "fired_2mae": f2, "fired_max": fm})
table = []
for g in sorted(out, key=lambda g: res[g]["mae_cand"]):
    o = out[g]
    table.append({"gauge": g, "name": f"{gs[g].get('river', '').replace('River ', '')} at {gs[g].get('label', '')}", "mae1": round(res[g]["mae_cand"], 4),
                  "thr_2mae": round(2 * res[g]["mae_cand"], 3), "issues": o["issues"], "readings_shown": o["shown_readings"],
                  "pct_fire_012": round(100 * o["fire_012"] / o["shown_readings"], 1),
                  "pct_fire_2mae": round(100 * o["fire_2mae"] / o["shown_readings"], 1),
                  "pct_fire_band": round(100 * o["fire_band"] / o["shown_readings"], 1), "pct_fire_max": round(100 * o["fire_max"] / o["shown_readings"], 1), "issues_fired_max": o["issues_fired_max"],
                  "issues_fired_012": o["issues_fired_012"], "issues_fired_2mae": o["issues_fired_2mae"]})


def summ(sel):
    xs = [p for p in pairs if sel(p)]
    if not xs:
        return {"n": 0}
    return {"n": len(xs), "forecast_mae": round(sum(p["err"] for p in xs) / len(xs), 3),
            "persistence_mae": round(sum(p["pers_err"] for p in xs) / len(xs), 3)}
def tot(k):
    return sum(o[k] for o in out.values())

doc = {"made": datetime.now(UTC).isoformat(timespec="seconds"), "status": "exploratory, seen data; nothing switched",
       "readings_until": limit.isoformat(), "gauges": len(table), "issues": tot("issues"), "readings_shown": tot("shown_readings"),
       "pct_fire_012": round(100 * tot("fire_012") / tot("shown_readings"), 1), "pct_fire_2mae": round(100 * tot("fire_2mae") / tot("shown_readings"), 1),
       "pct_fire_band": round(100 * tot("fire_band") / tot("shown_readings"), 1), "pct_fire_max": round(100 * tot("fire_max") / tot("shown_readings"), 1), "issues_fired_max": tot("issues_fired_max"),
       "issues_fired_012": tot("issues_fired_012"), "issues_fired_2mae": tot("issues_fired_2mae"),
       "day1_error_when": {"all": summ(lambda p: True), "fired_012": summ(lambda p: p["fired_012"]), "quiet_012": summ(lambda p: not p["fired_012"]),
                           "fired_2mae": summ(lambda p: p["fired_2mae"]), "quiet_2mae": summ(lambda p: not p["fired_2mae"]), "fired_max": summ(lambda p: p["fired_max"]), "quiet_max": summ(lambda p: not p["fired_max"])},
       "by_gauge": table}
json.dump(doc, open(OUT, "w"), indent=1)
print(json.dumps({k: v for k, v in doc.items() if k != "by_gauge"}, indent=1))
for r in table:
    print(r)
