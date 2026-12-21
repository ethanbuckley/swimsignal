"""Build Water Today's data file and its self-contained page.

    uv run python -m scripts.water_today.build --fetch DIR     # get the inputs (14 requests, about 73 MB)
    uv run python -m scripts.water_today.build DIR             # data/water-today.json and index.html from them

Inputs, all already public: the live site's data files, the site's saved state (the `state` release: the overflow
status history this project has polled since September), and four Environment Agency flood-monitoring files. The page
uses no Open-Meteo data. Everything is read from DIR, so a rebuild from the same DIR gives the same bytes.
Nothing here writes outside prototypes/water-today-2026-12/, and no site build runs it.
"""

from __future__ import annotations

import argparse
import base64
import json
import re
from datetime import timedelta
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
import shapely

from dipcast import config
from dipcast.ingest.live import data_states
from dipcast.overflow_names import water_name
from scripts.water_today import briefing, rules

ROOT = Path(__file__).resolve().parents[2]
PROTO = ROOT / "prototypes" / "water-today-2026-12"
SITE = "https://swimsignal.co.uk/data/"
STATE = "https://github.com/ethanbuckley/swimsignal/releases/download/state/"
EA = "https://environment.data.gov.uk/flood-monitoring/"
SITE_FILES = ("coastal", "wales", "ireland", "northern_ireland", "scotland", "spots-lite")
STATE_FILES = ("live_latest", "live_history", "live_coverage", "poll_log")
FIRST_DAY = "2026-10-05"    # South West Water's feed gave no event times before 4 October 2026
REPLAY_H = 168
NEAR_M = 20_000             # a point outside every catchment (an outfall at sea) takes the nearest within this


# ---- inputs --------------------------------------------------------------------------------------------------------

def fetch(d: Path, only: tuple[str, ...] = ()) -> None:
    """Download the inputs into `d`: all of them, or the files named in `only`."""
    d.mkdir(parents=True, exist_ok=True)
    now = pd.Timestamp.now(tz="UTC")
    day = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    want = {f"{n}.json": f"{SITE}{n}.json" for n in SITE_FILES}
    want |= {f"{n}.parquet": f"{STATE}{n}.parquet" for n in STATE_FILES}
    want |= {"stations.json": f"{EA}id/stations?_view=full&_limit=10000", "latest.json": f"{EA}data/readings?latest&_limit=10000",
             "floods.json": f"{EA}id/floods", "archive.csv": f"{EA}archive/readings-{day}.csv"}
    want = {k: v for k, v in want.items() if not only or k in only}
    with httpx.Client(timeout=300, follow_redirects=True, headers={"User-Agent": config.USER_AGENT}) as c:
        for name, url in want.items():
            r = c.get(url)
            r.raise_for_status()
            (d / name).write_bytes(r.content)
            print(f"{name}  {len(r.content):,} bytes")
    (d / "fetched.json").write_text(json.dumps({"ea": now.isoformat(), "archive_day": day}) + "\n")


def readj(d: Path, name: str):
    return json.loads((d / name).read_text())


class Places:
    """Which management catchment and river basin district a point is in."""

    def __init__(self, doc: dict):
        self.cat = doc["catchments"]
        polys, self.of = [], []
        for i, c in enumerate(self.cat):
            for ring in c["rings"]:
                polys.append(shapely.make_valid(shapely.Polygon(self._xy(*np.array(ring).T))))
                self.of.append(i)
        self.tree = shapely.STRtree(polys)

    @staticmethod
    def _xy(lon, lat):
        """Metres on a flat map centred on England: under 1% out over these distances, and no projection library."""
        return np.column_stack([np.asarray(lon, float) * 111_320 * np.cos(np.radians(53)), np.asarray(lat, float) * 111_320])

    def find(self, lon, lat) -> np.ndarray:
        """The catchment's index for each point, or -1."""
        out = np.full(len(lon), -1)
        pts = shapely.points(self._xy(lon, lat))
        p, t = self.tree.query_nearest(pts, max_distance=NEAR_M, all_matches=False)
        out[p] = np.array(self.of)[t]
        return out


# ---- the document --------------------------------------------------------------------------------------------------

PLANT = re.compile(r"\b(?:CSO|SSO|WWTW|WTW|STW|SPS|WRC|TPS|TPO|EO|overflow|pumping station|treatment works)\b", re.I)


def water(raw) -> str:
    """The receiving water as the feed names it, with names given in capitals put in ordinary case. How the pipe gets
    there ("via public sewer") is dropped, and a name that mentions the works or the overflow itself is not used, so
    that a list by river does not point to one overflow (Ethan, 21 December 2026)."""
    s = re.sub(r"\s*\((?:S|E|W|F|T|C|Nt|Cwc|Est|Sws)\)\s*", " ", water_name(raw) or "", flags=re.I)      # the company's own type codes
    s = re.sub(r"\s*\(\s*via\b[^)]*\)?|[\s,]+via\b.*$", "", s, flags=re.I)
    s = " ".join(s.split()).rstrip(" ,.;")
    if PLANT.search(s):
        return ""
    if not s.isupper():
        return s
    return re.sub(r"(?<=\s)(Of|The|And|To|From|At|In)\b", lambda m: m[0].lower(), s.title().replace("'S", "'s"))


def build(d: Path) -> dict:
    lat = pd.read_parquet(d / "live_latest.parquet")
    hist = pd.read_parquet(d / "live_history.parquet")
    cov = pd.read_parquet(d / "live_coverage.parquet")
    polls = pd.read_parquet(d / "poll_log.parquet")
    got = readj(d, "fetched.json")
    places = Places(json.loads((PROTO / "data" / "catchments.json").read_text()))
    cat = places.cat
    dist_of = np.array([c["district"] for c in cat] + [None], dtype=object)
    t = pd.to_datetime(polls["fetched_at"], utc=True).max()
    ea_at = pd.Timestamp(got["ea"])
    h = pd.Timedelta(hours=1)

    # Storm overflows.
    lat = pd.concat([lat.reset_index(drop=True), data_states(lat.reset_index(drop=True))[["data_state", "feed_on_change"]]], axis=1)
    lat["cat"] = places.find(lat["lon"], lat["lat"])
    lat["now"] = rules.running(lat)
    lat["live"] = lat["data_state"].eq("live")
    known = set(lat["site_id"])
    sp = rules.spells(hist[hist["site_id"].isin(known)])
    new24, new48 = rules.started(sp, t - 24 * h, t), rules.started(sp, t - 48 * h, t - 24 * h)
    end24 = rules.ended(sp, t - 24 * h, t)
    wk, prev = rules.started(sp, t - 168 * h, t), rules.started(sp, t - 336 * h, t - 168 * h)
    today = t.tz_convert(rules.LONDON).normalize().tz_localize(None)
    days15 = [(today - pd.Timedelta(days=k)).strftime("%Y-%m-%d") for k in range(15)]
    steady = rules.steady_reporters(cov, days15) & known
    age_d = (t - pd.to_datetime(lat["latest_event_start"], utc=True)).dt.total_seconds() / 86400
    read24 = rules.read_on(cov, days15[:2]) & known      # a current reading today or yesterday: what the 24-hour counts are out of
    for name, ids in (("read24", read24), ("new24", new24 & read24), ("end24", end24 & read24), ("wk", wk), ("steady", steady), ("prev", prev)):
        lat[name] = lat["site_id"].isin(ids)

    # River levels and rain.
    ea = pd.DataFrame(readj(d, "latest.json")["items"])
    ea = pd.DataFrame({"measure": ea["measure"].str.rsplit("/", n=1).str[-1], "at": pd.to_datetime(ea["dateTime"], utc=True, format="ISO8601"),
                       "value": pd.to_numeric(ea["value"], errors="coerce")})
    arc = pd.read_csv(d / "archive.csv", dtype=str)
    arc["measure"] = arc["measure"].str.rsplit("/", n=1).str[-1]
    arc["value"] = pd.to_numeric(arc["value"], errors="coerce")
    dropped = int(arc["value"].isna().sum())
    arc = arc.dropna(subset=["value"])
    arc["at"] = pd.to_datetime(arc["dateTime"], utc=True, format="ISO8601")
    stations = readj(d, "stations.json")["items"]
    lev = rules.level_states(rules.level_gauges(stations), ea, arc[["measure", "at", "value"]], ea_at)
    lev["cat"] = places.find(lev["lon"], lev["lat"])
    where = {m["@id"].rsplit("/", 1)[-1]: (s["long"], s["lat"]) for s in stations for m in s.get("measures") or []
             if m.get("parameter") == "rainfall" and isinstance(s.get("lat"), (int, float)) and isinstance(s.get("long"), (int, float))}
    rain, rain_out = rules.rain_day(arc[arc["measure"].str.contains("-rainfall-tipping_bucket_raingauge-t-15_min-mm", regex=False)])
    rain_out["no_position"] = int((~rain["measure"].isin(where)).sum())
    rain = rain[rain["measure"].isin(where)].reset_index(drop=True)
    rain["lon"], rain["lat"] = zip(*rain["measure"].map(where))
    rain["cat"] = places.find(rain["lon"], rain["lat"])

    # Swimming places in England.
    lite = readj(d, "spots-lite.json")
    spots = pd.DataFrame([{"id": s["id"], "name": s["name"], "kind": s["kind"], "lon": s["lon"], "lat": s["lat"], "area": s.get("area")} for s in lite["spots"]])
    spots = spots[spots["area"] != "Scotland"].reset_index(drop=True)
    spots["cat"] = places.find(spots["lon"], spots["lat"])

    def part(o, g, r, s) -> dict:
        """The same figures for any set of overflows, gauges, rain gauges and places."""
        ok = g[~g["state"].isin(["none", "odd"])]
        m = ok[ok["move"] != "none"]
        both = o[o["steady"]]
        return {"overflows": len(o), "live": int(o["live"].sum()), "now": int(o["now"].sum()),
                "read24": int(o["read24"].sum()), "new24": int(o["new24"].sum()), "end24": int(o["end24"].sum()),
                "steady": len(both), "wk": int(both["wk"].sum()), "prev": int(both["prev"].sum()),
                "comparable": rules.comparable(int(o["live"].sum()), len(o)),
                "gauges": len(g), "read": len(ok), "above": int((ok["state"] == "above").sum()), "below": int((ok["state"] == "below").sum()),
                "moved_of": len(m), "rising": int((m["move"] == "rising").sum()), "falling": int((m["move"] == "falling").sum()),
                "rain_gauges": len(r), "rain_mid": round(float(r["mm"].median()), 1) if len(r) else None,
                "rain_max": float(r["mm"].max()) if len(r) else None, "places": len(s)}

    frames = (lat, lev, rain, spots)
    nation = part(*frames)
    districts = [{"name": n, **part(*(f[dist_of[f["cat"]] == n] for f in frames))} for n in sorted({c["district"] for c in cat})]
    catchments = [{"name": c["name"], "district": c["district"], **part(*(f[f["cat"] == i] for f in frames))} for i, c in enumerate(cat)]

    # The replay and the chart.
    ev, hourly = rules.hourly_running(sp, set(lat.loc[lat["now"], "site_id"]), t, REPLAY_H)
    idx = {s: i for i, s in enumerate(lat["site_id"])}
    first_poll = polls.groupby("fetched_at").size().index
    gap = rules.replay_gap(ev, hist, pd.Series(pd.to_datetime(first_poll, utc=True)), t, REPLAY_H)
    daily = rules.by_day(sp, cov, pd.Series(pd.to_datetime(first_poll, utc=True)), FIRST_DAY, today.strftime("%Y-%m-%d"))
    pt = pd.Series(pd.to_datetime(first_poll, utc=True)).sort_values()
    gap14 = pt[pt > t - 336 * h].diff().dt.total_seconds().max() / 3600

    code, waters = pd.factorize(lat["receiving_watercourse"].map(water), sort=True)

    # Samples and notices.
    docs = {n: readj(d, f"{n}.json") for n in SITE_FILES}
    now = pd.Timestamp(lite["generated_at"])
    get = lambda s: (s.get("sample") or {}).get("taken_at")
    inland = [s for s in lite["spots"] if s.get("source") == "designated" and s.get("area") != "Scotland"]
    samples = [
        rules.sample_row("England", len(docs["coastal"]["sites"]) + len(inland),
                         [get(s) for s in docs["coastal"]["sites"]] + [(s.get("lab_sample") or {}).get("taken_at") for s in inland], now),
        rules.sample_row("Wales", len(docs["wales"]["sites"]), [get(s) for s in docs["wales"]["sites"]], now),
        rules.sample_row("Scotland", len(docs["scotland"]["sites"]), [], now, "SEPA's data terms do not allow republishing results."),
        rules.sample_row("Northern Ireland", len(docs["northern_ireland"]["sites"]), [s.get("sampled_at") for s in docs["northern_ireland"]["sites"]], now),
        rules.sample_row("Republic of Ireland", len(docs["ireland"]["sites"]), [get(s) for s in docs["ireland"]["sites"]], now,
                         "The EPA's service refused the site's request."),
    ]

    # Data health. Companies are listed because a reader needs to know whose feed is late, in name order, with no
    # discharge figures beside them.
    feeds = []
    for c, g in lat.groupby("company"):
        p = polls[(polls["company"] == c) & (polls["fetched_at"] > t - 168 * h)]
        up = pd.to_datetime(g["last_updated"], utc=True).max()
        feeds.append({"company": c, "overflows": len(g), "live": int(g["live"].sum()), "offline": int((g["data_state"] == "offline").sum()),
                      "stale": int((g["data_state"] == "stale").sum()), "updated": None if pd.isna(up) else up.isoformat(),
                      "polls": len(p), "missed": int((p["n_rows"] == 0).sum())})
    raw = int(hist[hist["latest_event_start"].notna()].drop_duplicates(["site_id", "latest_event_start"]).shape[0])
    in_wk = sp[sp["start"] > t - 168 * h]
    then = polls.groupby("fetched_at")["n_rows"].sum()

    doc = {
        "schema": "swimsignal.water-today", "version": 1, "status": "prototype, not published",
        "asof": {"overflows": t.isoformat(), "levels": ea_at.isoformat(), "rain_day": got["archive_day"], "site": lite["generated_at"]},
        "nation": nation, "districts": districts, "catchments": catchments,
        "events": {"new24_before": len(new48 & read24), "long_running": int((lat["now"] & (age_d > rules.LONG_RUNNING_DAYS)).sum()),
                   "stale_running": int((lat["status"].eq(1) & ~lat["live"]).sum())},
        "health": {"feeds": feeds, "replay": gap, "raw_starts": raw, "spells": len(sp), "no_end_wk": sum(not e["ended"] and not e["open"] and e["a"] > 0 for e in ev),
                   "spells_wk": len(in_wk), "gap14_h": round(float(gap14), 1), "polls14": int((pt > t - 336 * h).sum()),
                   "network_first": int(then[pd.to_datetime(then.index, utc=True) >= pd.Timestamp(FIRST_DAY, tz="UTC")].iloc[0]), "network_now": int(then.iloc[-1]),
                   "unplaced": int((lat["cat"] < 0).sum()), "rain": rain_out, "archive_dropped": dropped,
                   "levels_no_read": int((lev["state"] == "none").sum()), "levels_odd": int((lev["state"] == "odd").sum())},
        "daily": daily, "hourly": hourly, "yearly": rules.yearly(pd.read_parquet(ROOT / "data" / "processed" / "annual_returns.parquet")),
        "samples": samples, "advice": rules.advice_rows(docs), "floods": rules.floods(readj(d, "floods.json")["items"]),
        "map": {
            "t0": (t - REPLAY_H * h).isoformat(), "hours": REPLAY_H,
            "ov": [[round(float(r.lon), 3), round(float(r.lat), 3), int(r.cat), 1 if r.now else 0 if r.live else -1] for r in lat.itertuples()],
            "waters": waters.tolist(), "water": code.tolist(),
            "ev": [[idx[e["site_id"]], e["a"], e["b"], int(e["open"])] for e in ev],
            "noend": [i for i, e in enumerate(ev) if not e["open"] and not e["ended"]],
            "lev": [[round(float(r.lon), 3), round(float(r.lat), 3), int(r.cat), r.name_, r.river, r.state, r.move,
                     None if r.state == "none" else round(float(r.value), 2), None if pd.isna(r.change_m) else float(r.change_m), r.low, r.high]
                    for r in lev.rename(columns={"name": "name_"}).itertuples()],
            "rain": [[round(float(r.lon), 3), round(float(r.lat), 3), int(r.cat), float(r.mm)] for r in rain.itertuples()],
            "places": [[r.id, r.name_, r.kind, round(float(r.lon), 4), round(float(r.lat), 4), int(r.cat)]
                       for r in spots.rename(columns={"name": "name_"}).sort_values("name_").itertuples()],
        },
    }
    doc["metrics"] = briefing.metrics(doc)
    doc["briefing"] = briefing.briefings(doc)
    doc["reports"] = {k: briefing.as_text(doc, k) for k in ("daily", "weekly")}
    return doc


def page(doc: dict) -> str:
    """The one-file page: template, styles, script, fonts and data, no request to anywhere."""
    src = PROTO / "src"
    font = base64.b64encode((ROOT / "src/dipcast/pages/fonts/Figtree-latin.woff2").read_bytes()).decode()
    outline = json.loads((ROOT / "prototypes/research-lab/assets/britain.json").read_text())
    shapes = json.loads((PROTO / "data" / "catchments.json").read_text())
    safe = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    html = (src / "template.html").read_text()
    for k, v in {"/*CSS*/": (src / "page.css").read_text().replace("FIGTREE", f"data:font/woff2;base64,{font}"),
                 "/*DATA*/": f"window.WT={safe(doc)};window.WT_SHAPES={safe(shapes)};window.WT_OUTLINE={safe(outline)};",
                 "/*JS*/": (src / "page.js").read_text()}.items():
        assert html.count(k) == 1, k
        html = html.replace(k, v)
    return html


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir", type=Path)
    ap.add_argument("--fetch", action="store_true", help="download the inputs into DIR and stop")
    a = ap.parse_args()
    if a.fetch:
        return fetch(a.dir)
    doc = build(a.dir)
    (PROTO / "data" / "water-today.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n")
    (PROTO / "index.html").write_text(page(doc))
    for k in ("daily", "weekly"):
        (PROTO / "reports" / f"{k}.txt").write_text(doc["reports"][k])


if __name__ == "__main__":
    main()
