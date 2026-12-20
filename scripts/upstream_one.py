"""UPSTREAM-1: does an upstream gauge give a swimmer notice that the spot's own gauge does not?
(docs/UPSTREAM-GAUGES-SCOPE-2026-12.md, PR #1049; results in docs/UPSTREAM-1-DEVELOPMENT-2026-12.md)

Research only. Nothing here feeds the site, a switch, a forecast or a frozen window. Four steps:

    python scripts/upstream_one.py delay   --runs runs.tsv --poll-log poll_log.parquet --spots spots-lite.json \
                                           [--state-db dipcast.duckdb] [--snapshots DIR] --out OUT
    python scripts/upstream_one.py pairs   --spots spots-lite.json --cache CACHE --out OUT [--network PKL] [--fetch]
    python scripts/upstream_one.py fetch   --pairs OUT/pairs.csv --cache CACHE [--fetch]
    python scripts/upstream_one.py develop --pairs OUT/pairs.csv --delay OUT/delay.json --cache CACHE --out OUT

- delay: the 90th percentile age of an EA level reading when the build fetched it, and the median gap between builds,
  from what the build already records (the state release's poll log and shadow table, site.yml's run list, the live
  spots file). Read-only.
- pairs: each EA river place's gauge, paired by #627's frozen rule (nearest upstream gauge on the same river name, at
  least PAIR_MIN_KM up, at least PAIR_MIN_AREA of the catchment, both with 15-minute Hydrology levels). The October
  list (RIVER-RISES-SCOPE-2026-10-upstream.csv) is used as frozen; gauges that joined the site later get the same
  rule on the same network, marked `added`.
- fetch: EA Hydrology 15-minute levels for DEVELOPMENT ONLY, 1 October 2015 to 30 September 2020. A request that
  could reach the held-out test years (from 1 October 2020) is refused in code. Size first: `fetch` without
  --fetch prints the request count and the expected wall time and asks for nothing.
- develop: per pair, N (median flag-to-onset lag), eligibility, and the four UPSTREAM-1 measures against the spot
  gauge's own trend at the measured delay. Labelled development: seen data, not the test. Writes the frozen candidate
  with its SHA-256 so the single test read can follow.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
OCT_UPSTREAM = DOCS / "RIVER-RISES-SCOPE-2026-10-upstream.csv"
OCT_GAUGES = DOCS / "RIVER-RISES-SCOPE-2026-10-gauges.csv"

# ------------------------------------------------------------------ fixed before any history is read (19 Dec 2026)
DEV_START = pd.Timestamp("2015-10-01", tz="UTC")
DEV_END = pd.Timestamp("2020-10-01", tz="UTC")       # exclusive; the held-out test starts here
TEST_START = DEV_END
WATER_YEARS = [(f"{y}-10-01", f"{y + 1}-10-01") for y in range(2015, 2020)]
SLOT = pd.Timedelta(minutes=15)

RISE_SHARE = 0.2          # protocol: a rise of more than 0.2 of the EA usual range ...
RISE_WINDOW_H = 3.0       # ... within 3 h (the protocol's figure; the site's own "rising fast" uses 6 h, a sensitivity)
EVENT_SEP_H = 48.0        # at most one rise per 48 h
PERSIST_SHARE = 0.1       # comparator: the spot gauge has risen 0.1 of its range ...
PERSIST_WINDOW_H = 1.0    # ... in the last hour
MATCH_BEFORE_H = 36.0     # an upstream flag belongs to a spot rise if it fell up to this long before the onset
PERSIST_FROM_H = 3.0      # the comparator's flag for a rise is looked for from this long before the onset ...
PERSIST_TO_H = 24.0       # ... to this long after it
MIN_DEV_RISES = 8         # eligibility: at least 8 development rises ...
MIN_MARGIN_H = 1.0        # ... and N minus d of at least 1 h
HIT_LEAD_H = 1.0          # a hit: the flag is available at least 1 h before the onset
FALSE_PAD_H = 3.0         # a false alarm: no spot rise within N + 3 h of the flag
HONEST = (0.5, 1.5)       # lag honesty band, as a share of N
BAR = {"median_extra_h": 1.0, "hit_rate": 0.5, "false_alarm_rate": 1 / 3, "lag_honesty": 0.6}
BOOT = 2000
SEED = 20261219
SENSITIVITY_D_H = 3.0
PAIR_MIN_KM = 3.0
PAIR_MIN_AREA = 0.25
UP_MAX_KM = 50.0
SAME_SITE_KM = 0.5
GAUGE_SNAP_M = 250.0
# Managed reaches the label rule misses, named after the development read from what is known of the rivers (reporting
# apart only; no pair's eligibility or bar changes): the Thames lock reaches and the Derwent below Ladybower.
MANAGED_KNOWN = {"2200TH": "Thames lock reach", "3404TH": "Thames lock reach", "1100TH": "Thames lock reach",
                 "1800TH": "Thames lock reach", "0569TH": "Thames lock reach",
                 "4037": "Derwent below Ladybower and Howden reservoirs (Yorkshire Bridge)"}
MANAGED_WORDS = ("lock", "weir", "sluice", "reservoir", "dam", "barrage", "gate", "cut")

# ------------------------------------------------------------------ network caps, stated before any request
ALLOWED_HOSTS = {"environment.data.gov.uk"}
MAX_REQUESTS = 600
IN_FLIGHT = 2
PAUSE_S = 1.0
FM_PAUSE_S = 4.0      # flood-monitoring answered 429 after 13 requests 1 s apart (19 Dec 2026)
RETRY_429_S = 90.0
TIMEOUT_S = 300.0
SECONDS_PER_YEAR_REQUEST = 45.0   # measured 19 Dec 2026: one water year of one measure, 6 MB, 44 s


def hours(td) -> float:
    return pd.Timedelta(td) / pd.Timedelta(hours=1)


def q(x, ps=(10, 25, 50, 75, 90)) -> dict:
    x = pd.Series(x, dtype=float).dropna()
    return {f"p{p}": round(float(np.percentile(x, p)), 2) for p in ps} | {"n": int(len(x))} if len(x) else {"n": 0}


# ================================================================== 1. delay
def build_gaps(starts) -> pd.Series:
    """Hours between consecutive build times."""
    t = pd.Series(pd.to_datetime(list(starts), utc=True)).drop_duplicates().sort_values().reset_index(drop=True)
    return (t.diff().dt.total_seconds() / 3600).dropna()


def since_last_build(starts, a, b, step_min: int = 5) -> pd.Series:
    """Hours since the last build, sampled every `step_min` minutes from a to b: what a swimmer arriving at a random
    moment sees. Unlike the median gap, this weights a long gap by its length."""
    t = np.sort(pd.to_datetime(list(starts), utc=True).as_unit("ns").asi8)
    grid = pd.date_range(a, b, freq=f"{step_min}min", inclusive="left").as_unit("ns").asi8
    i = np.searchsorted(t, grid, side="right") - 1
    ok = i >= 0
    return pd.Series((grid[ok] - t[i[ok]]) / 3.6e12)


def delay_h(p90_age_h: float, median_gap_h: float) -> float:
    """The protocol's d: the 90th percentile feed age plus the median build gap, up to the next 15 minutes."""
    return float(np.ceil((p90_age_h + median_gap_h) * 4 - 1e-9) / 4)


def cmd_delay(args) -> dict:
    out = {"window": [args.start, args.end]}
    a, b = pd.Timestamp(args.start, tz="UTC"), pd.Timestamp(args.end, tz="UTC")
    runs = pd.read_csv(args.runs, sep="\t", names=["id", "event", "status", "conclusion", "started", "updated"])
    runs["started"] = pd.to_datetime(runs["started"], utc=True)
    runs["updated"] = pd.to_datetime(runs["updated"], utc=True)
    ok = runs[(runs["conclusion"] == "success") & (runs["started"] >= a) & (runs["started"] < b)]
    g = build_gaps(ok["started"])
    out["runs"] = {"successful": int(len(ok)), "by_event": ok["event"].value_counts().to_dict(),
                   "all_conclusions": runs[(runs["started"] >= a) & (runs["started"] < b)]["conclusion"].value_counts().to_dict(),
                   "gap_h": q(g, (25, 50, 75, 90, 95)), "gap_max_h": round(float(g.max()), 2),
                   "since_last_h": q(since_last_build(ok["started"], a, b), (50, 90)),
                   "duration_min": q((ok["updated"] - ok["started"]).dt.total_seconds() / 60, (50, 90)),
                   "builds_per_day": round(len(ok) / ((b - a) / pd.Timedelta(days=1)), 1)}
    pl = pd.read_parquet(args.poll_log)
    polls = pd.to_datetime(pl["fetched_at"], utc=True)
    polls = polls[(polls >= a) & (polls < b)].drop_duplicates()
    pg = build_gaps(polls)
    out["polls"] = {"n": int(len(polls)), "gap_h": q(pg, (25, 50, 75, 90, 95)), "gap_max_h": round(float(pg.max()), 2),
                    "since_last_h": q(since_last_build(polls, a, b), (50, 90))}

    ages = {}
    spots = json.loads(Path(args.spots).read_text())
    at = pd.Timestamp(spots["generated_at"])
    ea = [s["river_state"] for s in spots["spots"] if s.get("river_state") and s["river_state"].get("measure")]
    ages["live_spots_file"] = {"generated_at": str(at), **q([r.get("age_hours") for r in ea], (50, 90))}
    if args.state_db and Path(args.state_db).exists():
        import duckdb
        con = duckdb.connect(str(args.state_db), read_only=True)
        try:
            tabs = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
            def frame(sql):   # times as epoch ms: the venv's duckdb cannot hand back tz-aware times without pytz
                return con.execute(sql).df()

            ms = lambda c: pd.to_datetime(c, unit="ms", utc=True)  # noqa: E731
            if "shadow_river_level_ahead_v1" in tabs:
                df = frame("SELECT DISTINCT epoch_ms(issued_at) AS i, gauge, epoch_ms(now_at) AS n "
                           "FROM shadow_river_level_ahead_v1 WHERE now_at IS NOT NULL")
                age = (ms(df["i"]) - ms(df["n"])).dt.total_seconds() / 3600
                ages["shadow_river_level_ahead_v1"] = {"first": str(ms(df["i"]).min()), "last": str(ms(df["i"]).max()),
                                                       "builds": int(df["i"].nunique()), "gauges": int(df["gauge"].nunique()),
                                                       **q(age, (50, 90, 95))}
            if "river_twin_log_v1" in tabs:
                df = frame("SELECT DISTINCT epoch_ms(generated_at) AS i, gauge, epoch_ms(obs_latest_at) AS n "
                           "FROM river_twin_log_v1 WHERE obs_latest_at IS NOT NULL")
                age = (ms(df["i"]) - ms(df["n"])).dt.total_seconds() / 3600
                ages["river_twin_log_v1"] = {"first": str(ms(df["i"]).min()), "last": str(ms(df["i"]).max()),
                                             "builds": int(df["i"].nunique()), "gauges": int(df["gauge"].nunique()),
                                             **q(age, (50, 90, 95))}
            if "log_gauge_feed_delay_v1" in tabs:
                df = frame("SELECT epoch_ms(issued_at) AS i, lag_min FROM log_gauge_feed_delay_v1 WHERE lag_min IS NOT NULL")
                ages["rain_feed_log_v1"] = {"first": str(ms(df["i"]).min()), "last": str(ms(df["i"]).max()),
                                            "builds": int(df["i"].nunique()), **q(df["lag_min"] / 60, (50, 90, 95))}
        finally:
            con.close()
    if args.snapshots and Path(args.snapshots).exists():
        rows = []
        for f in sorted(Path(args.snapshots).glob("latest-*.json")):
            snap = json.loads(f.read_text())
            fetched = pd.Timestamp(snap["fetched_at"])
            for ref, t in snap["readings"].items():
                if ref in snap.get("gauges", snap["readings"]):
                    rows.append({"file": f.name, "ref": ref, "age_h": hours(fetched - pd.Timestamp(t))})
        if rows:
            r = pd.DataFrame(rows)
            ages["snapshots_pair_gauges"] = {"snapshots": int(r["file"].nunique()), **q(r["age_h"], (50, 90, 95))}
    out["feed_age_h"] = ages
    # The protocol's d. Feed age: the shadow table (level gauges, each build's own fetch) where it exists, else the live
    # spots file; build gap: the run list (the poll log is the cross-check).
    src = ages.get("shadow_river_level_ahead_v1") or ages["live_spots_file"]
    p90 = src["p90"]
    med = out["runs"]["gap_h"]["p50"]
    out["d"] = {"p90_feed_age_h": p90, "feed_age_source": "shadow_river_level_ahead_v1" if "shadow_river_level_ahead_v1" in ages else "live_spots_file",
                "median_gap_h": med, "d_h": delay_h(p90, med),
                "d_random_moment_h": delay_h(p90, out["runs"]["since_last_h"]["p50"]),
                "d_random_moment_p90_h": delay_h(p90, out["runs"]["since_last_h"]["p90"]),
                "sensitivity_h": SENSITIVITY_D_H}
    Path(args.out).mkdir(parents=True, exist_ok=True)
    (Path(args.out) / "delay.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str))
    return out


def cmd_snapshot(args) -> None:
    """One request for the latest reading of every EA level measure (the call the build makes), saved with the time it
    was asked: the age of each place gauge's and upstream gauge's reading at that moment."""
    import httpx
    spots = json.loads(Path(args.spots).read_text())
    gauges = set(place_gauges(spots)["gauge"])
    if args.pairs and Path(args.pairs).exists():
        gauges |= set(pd.read_csv(args.pairs)["up"].dropna())
    fetched = datetime.now(UTC)
    r = httpx.get(f"{FM}/data/readings", params={"latest": "", "parameter": "level"}, timeout=120,
                  headers={"User-Agent": "swimsignal-research (UPSTREAM-1)"})
    r.raise_for_status()
    latest: dict[str, str] = {}
    for x in r.json().get("items", []):
        ref = str(x.get("measure", "")).rsplit("/", 1)[-1].split("-level-")[0]
        if ref in gauges and x.get("dateTime") and (ref not in latest or x["dateTime"] > latest[ref]):
            latest[ref] = x["dateTime"]
    Path(args.out).mkdir(parents=True, exist_ok=True)
    f = Path(args.out) / f"latest-{fetched:%Y%m%dT%H%M%S}.json"
    f.write_text(json.dumps({"fetched_at": fetched.isoformat(), "gauges": sorted(gauges), "readings": latest}))
    print(f, len(latest), "of", len(gauges))


# ================================================================== HTTP with caps
class Client:
    """GET to the EA only, cached as files under `cache`, at most IN_FLIGHT at once, a request log beside it. Without
    `fetch` a missing answer raises: a rerun never reaches the network by accident."""

    def __init__(self, cache: Path, fetch: bool, cap: int = MAX_REQUESTS):
        import httpx
        self.cache, self.fetch, self.cap = Path(cache), fetch, cap
        self.cache.mkdir(parents=True, exist_ok=True)
        self.http = httpx.Client(timeout=TIMEOUT_S, follow_redirects=False,
                                 headers={"User-Agent": "swimsignal-research (UPSTREAM-1)"})
        self.n, self.lock = 0, threading.Lock()

    @staticmethod
    def key(url: str, params: dict | None) -> str:
        p = "&".join(f"{k}={v}" for k, v in sorted((params or {}).items()))
        return hashlib.sha256(f"{url}?{p}".encode()).hexdigest()[:24]

    def _get(self, url, params, tries: int = 3):
        """A dropped connection is asked again, at most `tries` times in all (counted as one request)."""
        import httpx
        for i in range(tries):
            try:
                return self.http.get(url, params=params)
            except httpx.TransportError:
                if i == tries - 1:
                    raise
                time.sleep(30 * (i + 1))

    def get(self, url: str, params: dict | None = None) -> str | None:
        guard_dev_only(url, params)
        k = self.cache / self.key(url, params)
        if k.with_suffix(".body").exists():
            return k.with_suffix(".body").read_text()
        if k.with_suffix(".miss").exists():
            return None
        if not self.fetch:
            raise SystemExit(f"not cached: {url} {params}; rerun with --fetch")
        if urlsplit(url).hostname not in ALLOWED_HOSTS or urlsplit(url).scheme != "https":
            raise SystemExit(f"host not allowed: {url}")
        with self.lock:
            if self.n >= self.cap:
                raise SystemExit(f"request cap {self.cap} reached")
            self.n += 1
        time.sleep(FM_PAUSE_S if "/flood-monitoring/" in url else PAUSE_S)
        t0 = time.time()
        r = self._get(url, params)
        if r.status_code == 429:   # one wait, then one more try; a second 429 stops the run
            time.sleep(RETRY_429_S)
            r = self._get(url, params)
        with self.lock, open(self.cache / "requests.log", "a") as f:
            f.write(f"{datetime.now(UTC).isoformat(timespec='seconds')}\t{r.status_code}\t{len(r.content)}\t"
                    f"{time.time() - t0:.1f}\t{url}\t{json.dumps(params or {}, sort_keys=True)}\n")
        if r.status_code == 404 or (r.status_code == 500 and "/id/stations/" in url):   # one station's metadata
            k.with_suffix(".miss").write_text("404")
            return None
        if r.status_code != 200:
            raise SystemExit(f"HTTP {r.status_code} for {url}: stopping")
        k.with_suffix(".body").write_text(r.text)
        return r.text


def guard_dev_only(url: str, params: dict | None) -> None:
    """Refuse any readings request that is not bounded inside the development years."""
    if "/readings" not in url:
        return
    p = params or {}
    if "max-date" not in p or "mineq-date" not in p:
        raise SystemExit(f"refused: a readings request needs mineq-date and max-date inside development ({url} {p})")
    if pd.Timestamp(p["max-date"], tz="UTC") > TEST_START or pd.Timestamp(p["mineq-date"], tz="UTC") < DEV_START:
        raise SystemExit(f"refused: {p} reaches outside development (the held-out test starts {TEST_START.date()})")


# ================================================================== 2. pairs
FM = "https://environment.data.gov.uk/flood-monitoring"
HY = "https://environment.data.gov.uk/hydrology"


def place_gauges(spots: dict) -> pd.DataFrame:
    """The EA river places with a gauge reading in the live spots file: place, gauge reference, station, usual range."""
    rows = []
    for s in spots["spots"]:
        r = s.get("river_state")
        if not r or s.get("kind") != "river" or not r.get("measure"):
            continue
        rows.append({"place": s["id"], "name": s["name"], "gauge": r["measure"].split("-level")[0],
                     "station": r.get("station"), "river": r.get("river"), "lat": r.get("station_lat"),
                     "lon": r.get("station_lon"), "typical_low": r.get("typical_low_m"),
                     "typical_high": r.get("typical_high_m")})
    return pd.DataFrame(rows)


def choose_pair(cands: pd.DataFrame, has_15min) -> pd.Series | None:
    """#627's frozen rule: the nearest upstream gauge along the network on the same river name, at least PAIR_MIN_KM up,
    with at least PAIR_MIN_AREA of the catchment, whose 15-minute level history exists (as does the spot gauge's)."""
    c = cands[(cands["same_name"].astype(str) == "True") & (cands["along_km"] >= PAIR_MIN_KM)
              & (cands["area_ratio"] >= PAIR_MIN_AREA)].sort_values("along_km")
    for _, u in c.iterrows():
        if has_15min(u["up"]):
            return u
    return None


def managed(label: str | None) -> bool:
    """A lock, weir, sluice or reservoir reach, by the station's EA label (the EA metadata has no managed flag)."""
    w = str(label or "").lower().replace("-", " ").split()
    return any(x in w for x in MANAGED_WORDS)


def cmd_pairs(args) -> pd.DataFrame:
    sys.path.insert(0, str(ROOT / "scripts"))
    client = Client(args.cache, args.fetch)
    spots = json.loads(Path(args.spots).read_text())
    places = place_gauges(spots)
    oct_g = pd.read_csv(OCT_GAUGES)
    oct_u = pd.read_csv(OCT_UPSTREAM)
    hy = json.loads(client.get(f"{HY}/id/stations.json", {"observedProperty": "waterLevel", "_limit": 10000}))
    from river_rises_coverage import hydrology_for, hydrology_index, name_of, upstream_of
    hindex = hydrology_index(hy.get("items", []))
    fm = json.loads(client.get(f"{FM}/id/stations", {"parameter": "level", "type": "SingleLevel", "_limit": 10000}))
    fm_items = [s for s in fm.get("items", []) if isinstance(s.get("lat"), (int, float)) and isinstance(s.get("long"), (int, float))]
    fm_by_ref = {s.get("stationReference"): s for s in fm_items}

    def hyd(ref):
        return hydrology_for(fm_by_ref.get(ref, {"stationReference": ref}), hindex)

    cands = oct_u.copy()
    cands["source"] = "october"
    gauges = places.drop_duplicates("gauge")
    new = gauges[~gauges["gauge"].isin(oct_g["gauge"])]
    if len(new):   # the same rule, on the same network, for gauges that joined the site after October
        from glofas_check import catchment_at, km
        from dipcast.network.names import same_river
        from dipcast.network.rivers import RiverNetwork, lonlat_to_bng
        net = RiverNetwork.load(Path(args.network))
        snaps = {}
        pts = [(s.get("stationReference"), s["lat"], s["long"]) for s in fm_items
               if any(km(s["lat"], s["long"], g.lat, g.lon) <= UP_MAX_KM for g in new.itertuples())]
        pts += [(g.gauge, g.lat, g.lon) for g in new.itertuples()]
        for ref, la, lo in pts:
            x, y = lonlat_to_bng(float(lo), float(la))
            sn = net.snap_xy(x, y, max_m=GAUGE_SNAP_M, forms=("inlandRiver", "tidalRiver", "canal"))
            if sn is not None:
                snaps[ref] = (sn.link_id, sn.frac)
        rows = []
        for g in new.itertuples():
            if g.gauge not in snaps:
                continue
            area_g = catchment_at(net, *snaps[g.gauge])
            near = {s.get("stationReference"): snaps[s.get("stationReference")] for s in fm_items
                    if s.get("stationReference") in snaps and s.get("stationReference") != g.gauge
                    and km(s["lat"], s["long"], g.lat, g.lon) <= UP_MAX_KM}
            for ref, d in upstream_of(net, snaps[g.gauge], near, UP_MAX_KM * 1000).items():
                if d < SAME_SITE_KM * 1000:
                    continue
                s = fm_by_ref[ref]
                rows.append({"gauge": g.gauge, "up": ref, "up_label": s.get("label"), "up_river": name_of(s.get("riverName")),
                             "lat": s["lat"], "lon": s["long"], "along_km": round(d / 1000, 2),
                             "area_ratio": round(catchment_at(net, *snaps[ref]) / area_g, 3) if area_g else None,
                             "same_name": same_river(name_of(s.get("riverName")), g.river), "source": "added"})
        cands = pd.concat([cands, pd.DataFrame(rows)], ignore_index=True)
    cands.to_csv(Path(args.out) / "upstream_candidates.csv", index=False)

    out = []
    for g in gauges.itertuples():
        src = "october" if g.gauge in set(oct_g["gauge"]) else "added"
        rec = {"gauge": g.gauge, "station": g.station, "river": g.river, "source": src,
               "places": ";".join(places.loc[places["gauge"] == g.gauge, "place"]),
               "n_places": int((places["gauge"] == g.gauge).sum()),
               "typical_low": g.typical_low, "typical_high": g.typical_high}
        c = cands[cands["gauge"] == g.gauge]
        rec["upstream_any"] = int(len(c[c["along_km"] >= SAME_SITE_KM])) if len(c) else 0
        rec["upstream_same_river"] = int((c["same_name"].astype(str) == "True").sum()) if len(c) else 0
        hd = hyd(g.gauge)
        if not hd:
            out.append({**rec, "why": "spot gauge has no 15-minute Hydrology level"})
            continue
        u = choose_pair(c, lambda ref: bool(hyd(ref))) if len(c) else None
        if u is None:
            out.append({**rec, "down_measure": hd["measure"], "down_opened": hd.get("opened"),
                        "why": "no upstream gauge meets the rule" if len(c) else "no upstream gauge within 50 km"})
            continue
        hu = hyd(u["up"])
        out.append({**rec, "up": u["up"], "up_label": u["up_label"], "up_river": u["up_river"], "along_km": u["along_km"],
                    "area_ratio": u["area_ratio"], "down_measure": hd["measure"], "up_measure": hu["measure"],
                    "down_opened": hd.get("opened"), "up_opened": hu.get("opened"),
                    "managed": managed(g.station) or managed(u["up_label"]), "why": ""})
    pairs = pd.DataFrame(out)
    # the upstream gauge's EA usual range, asked for this time (one station request each)
    lo, hi = [], []
    for r in pairs.itertuples():
        if not isinstance(getattr(r, "up", None), str):
            lo.append(None), hi.append(None)
            continue
        st = client.get(f"{FM}/id/stations/{r.up}")
        sc = ((json.loads(st) if st else {}).get("items") or {})
        sc = sc[0] if isinstance(sc, list) else sc
        scale = sc.get("stageScale") or {}
        if isinstance(scale, str):
            scale = {}
        lo.append(scale.get("typicalRangeLow")), hi.append(scale.get("typicalRangeHigh"))
    pairs["up_typical_low"], pairs["up_typical_high"] = lo, hi
    Path(args.out).mkdir(parents=True, exist_ok=True)
    pairs.to_csv(Path(args.out) / "pairs.csv", index=False)
    print(pairs["why"].replace("", "paired").value_counts().to_string())
    print("requests this run:", client.n)
    return pairs


# ================================================================== 3. fetch (development years only)
def series_path(cache: Path, measure: str) -> Path:
    return Path(cache) / "series" / f"{measure}.parquet"


def fetch_requests(pairs: pd.DataFrame) -> list[tuple[str, str, str]]:
    ok = pairs[pairs["why"].fillna("") == ""]
    ms = sorted(set(ok["down_measure"]) | set(ok["up_measure"]))
    return [(m, a, b) for m in ms for a, b in WATER_YEARS]


def cmd_fetch(args) -> None:
    pairs = pd.read_csv(args.pairs)
    reqs = fetch_requests(pairs)
    cache = Path(args.cache)
    todo = [r for r in reqs if not series_path(cache, r[0]).exists()]
    n = len({m for m, _, _ in todo}) * len(WATER_YEARS)
    wall = n * (SECONDS_PER_YEAR_REQUEST + PAUSE_S) / IN_FLIGHT / 3600
    print(f"{len(reqs)} requests in all ({len(reqs) // len(WATER_YEARS)} measures x {len(WATER_YEARS)} water years); "
          f"{n} not cached; at about {SECONDS_PER_YEAR_REQUEST:.0f} s each, {IN_FLIGHT} in flight: about {wall:.1f} h; "
          f"about {n * 6} MB. Cap {MAX_REQUESTS}.")
    if not args.fetch:
        return
    client = Client(cache, True)
    (cache / "series").mkdir(parents=True, exist_ok=True)
    measures = sorted({m for m, _, _ in todo})

    def one(m):
        parts = []
        for a, b in WATER_YEARS:
            text = client.get(f"{HY}/id/measures/{m}/readings.csv", {"mineq-date": a, "max-date": b, "_limit": 200000})
            if text:
                df = pd.read_csv(io.StringIO(text), usecols=["dateTime", "value", "quality"], dtype=str)
                parts.append(df)
            k = client.cache / client.key(f"{HY}/id/measures/{m}/readings.csv", {"mineq-date": a, "max-date": b, "_limit": 200000})
            if k.with_suffix(".body").exists():
                k.with_suffix(".body").unlink()
                k.with_suffix(".done").write_text("parsed into series/")
        df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["dateTime", "value", "quality"])
        t = pd.to_datetime(df["dateTime"], utc=True, errors="coerce")
        if len(t) and t.max() >= TEST_START:
            raise SystemExit(f"{m}: a reading at or after {TEST_START.date()} came back; stopping")
        df.to_parquet(series_path(cache, m), index=False)
        print(f"{m}: {len(df)} rows", flush=True)

    with ThreadPoolExecutor(IN_FLIGHT) as ex:
        list(ex.map(one, measures))
    print("requests this run:", client.n)


# ================================================================== 4. develop
def to_grid(df: pd.DataFrame) -> pd.Series:
    """Readings as a 15-minute series over the development years; Suspect, Rejected and Missing dropped."""
    grid = pd.date_range(DEV_START, DEV_END, freq=SLOT, inclusive="left")
    if df.empty:
        return pd.Series(np.nan, index=grid)
    t = pd.to_datetime(df["dateTime"], utc=True, errors="coerce").dt.floor(SLOT)
    v = pd.to_numeric(df["value"], errors="coerce")
    keep = t.notna() & v.notna() & ~df["quality"].fillna("").isin({"Suspect", "Rejected", "Missing"})
    s = pd.Series(v[keep].to_numpy(), index=t[keep]).groupby(level=0).first()
    s = s[(s.index >= DEV_START) & (s.index < DEV_END)]
    return s.reindex(grid)


def onsets(s: pd.Series, rng: float, share: float = RISE_SHARE, window_h: float = RISE_WINDOW_H,
           sep_h: float = EVENT_SEP_H) -> list[pd.Timestamp]:
    """First times the level had risen more than share x rng over the last window_h hours, at most one per sep_h."""
    if not rng or not np.isfinite(rng) or rng <= 0:
        return []
    k = int(round(pd.Timedelta(hours=window_h) / SLOT))
    rise = s - s.shift(k)
    hits = rise.index[(rise > share * rng).to_numpy()]
    out: list[pd.Timestamp] = []
    for t in hits:
        if not out or t - out[-1] >= pd.Timedelta(hours=sep_h):
            out.append(t)
    return out


def persistence_times(s: pd.Series, rng: float) -> pd.DatetimeIndex:
    """Every time the spot gauge had risen PERSIST_SHARE of its range over the last hour (the comparator's flag)."""
    k = int(round(pd.Timedelta(hours=PERSIST_WINDOW_H) / SLOT))
    rise = s - s.shift(k)
    return rise.index[(rise > PERSIST_SHARE * rng).to_numpy()]


def utc_index(times) -> pd.DatetimeIndex:
    """Sorted UTC times; an empty list stays comparable with UTC timestamps."""
    return pd.DatetimeIndex(sorted(times), dtype="datetime64[ns, UTC]")


def match_flags(spot_onsets, up_flags, before_h: float = MATCH_BEFORE_H) -> list[pd.Timestamp | None]:
    """For each spot onset, the upstream flag nearest before it within before_h (None if none)."""
    up = utc_index(up_flags)
    out = []
    for t in spot_onsets:
        w = up[(up <= t) & (up >= t - pd.Timedelta(hours=before_h))]
        out.append(w[-1] if len(w) else None)
    return out


def pair_lags(spot_onsets, up_flags) -> list[float]:
    return [hours(t - f) for t, f in zip(spot_onsets, match_flags(spot_onsets, up_flags)) if f is not None]


def score_pair(spot_onsets, up_flags, persist, n_h: float, d_h: float, covered=None) -> dict:
    """The four UPSTREAM-1 measures for one pair, at delay d_h with the pair's lag N = n_h.

    Per spot rise: the upstream flag matched to it (match_flags) is available at flag + d; the comparator's first flag
    from PERSIST_FROM_H before the onset to PERSIST_TO_H after, available at that time + d (at onset + d if it never
    flags). Extra notice = comparator available minus upstream available; 0 when upstream never flagged. A hit: the
    upstream flag available at least HIT_LEAD_H before the onset. A false alarm: an upstream flag with no spot onset
    in (flag, flag + N + FALSE_PAD_H]; flags whose window lacks spot readings (`covered` False) are left out."""
    d = pd.Timedelta(hours=d_h)
    persist = utc_index(persist)
    rows = []
    for t, f in zip(spot_onsets, match_flags(spot_onsets, up_flags)):
        p = persist[(persist >= t - pd.Timedelta(hours=PERSIST_FROM_H)) & (persist <= t + pd.Timedelta(hours=PERSIST_TO_H))]
        p_av = (p[0] if len(p) else t) + d
        if f is None:
            rows.append({"onset": t, "flag": None, "extra_h": 0.0, "hit": False, "lag_h": None})
            continue
        u_av = f + d
        lag = hours(t - f)
        rows.append({"onset": t, "flag": f, "extra_h": hours(p_av - u_av), "hit": hours(t - u_av) >= HIT_LEAD_H, "lag_h": lag})
    ons = utc_index(spot_onsets)
    fa, nflags = 0, 0
    for f in up_flags:
        if covered is not None and not covered(f):
            continue
        nflags += 1
        if not ((ons > f) & (ons <= f + pd.Timedelta(hours=n_h + FALSE_PAD_H))).any():
            fa += 1
    ev = pd.DataFrame(rows)
    hits = ev[ev["hit"]] if len(ev) else ev
    honest = hits["lag_h"].between(HONEST[0] * n_h, HONEST[1] * n_h) if len(hits) else pd.Series(dtype=bool)
    return {"rises": int(len(ev)), "flags": nflags,
            "median_extra_h": round(float(ev["extra_h"].median()), 2) if len(ev) else None,
            "hit_rate": round(float(ev["hit"].mean()), 3) if len(ev) else None,
            "false_alarm_rate": round(fa / nflags, 3) if nflags else None,
            "lag_honesty": round(float(honest.mean()), 3) if len(honest) else None,
            "events": ev}


def boot_median_ci(values, blocks, n: int = BOOT, seed: int = SEED) -> tuple[float, float] | None:
    """95% interval for the median, resampling whole blocks (storms) with replacement."""
    v = pd.Series(values, dtype=float).reset_index(drop=True)
    b = pd.Series(blocks).reset_index(drop=True)
    if len(v) < 2:
        return None
    groups = [v[b == k].to_numpy() for k in b.unique()]
    rng = np.random.default_rng(seed)
    meds = [np.median(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])) for _ in range(n)]
    return round(float(np.percentile(meds, 2.5)), 2), round(float(np.percentile(meds, 97.5)), 2)


def storm_ids(times) -> list[int]:
    """Storm blocks: onsets (across pairs) within EVENT_SEP_H of the previous one share a block."""
    order = sorted(range(len(times)), key=lambda i: times[i])
    ids, cur, last = [0] * len(times), -1, None
    for i in order:
        if last is None or times[i] - last > pd.Timedelta(hours=EVENT_SEP_H):
            cur += 1
        ids[i], last = cur, times[i]
    return ids


def passes(m: dict, ci) -> bool:
    return bool(m["median_extra_h"] is not None and m["median_extra_h"] >= BAR["median_extra_h"] and ci and ci[0] > 0
                and (m["hit_rate"] or 0) >= BAR["hit_rate"]
                and m["false_alarm_rate"] is not None and m["false_alarm_rate"] <= BAR["false_alarm_rate"]
                and (m["lag_honesty"] or 0) >= BAR["lag_honesty"])


def num(x) -> float | None:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if np.isfinite(x) else None


def develop(pairs: pd.DataFrame, load, d_h: float, window_h: float = RISE_WINDOW_H) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per pair: N, eligibility, and the measures at d_h. `load(measure)` returns the 15-minute series."""
    rows, evs = [], []
    for p in pairs[pairs["why"].fillna("") == ""].itertuples():
        s, u = load(p.down_measure), load(p.up_measure)
        lo, hi = num(p.typical_low), num(p.typical_high)
        ulo, uhi = num(p.up_typical_low), num(p.up_typical_high)
        rng = hi - lo if lo is not None and hi is not None else None
        urng = uhi - ulo if ulo is not None and uhi is not None else None
        rec = {"gauge": p.gauge, "up": p.up, "source": p.source, "managed": bool(p.managed), "along_km": p.along_km,
               "spot_range": rng, "up_range": urng, "spot_cover": round(float(s.notna().mean()), 3),
               "up_cover": round(float(u.notna().mean()), 3)}
        if not rng or rng <= 0 or not urng or urng <= 0:
            rows.append({**rec, "why": "no EA usual range" + (" (spot)" if not rng or rng <= 0 else " (upstream)")})
            continue
        so, uf = onsets(s, rng, window_h=window_h), onsets(u, urng, window_h=window_h)
        lags = pair_lags(so, uf)
        n_h = float(np.median(lags)) if lags else None
        neg = float(np.mean(np.array(lags) < 0)) if lags else None
        rec.update(rises=len(so), up_flags=len(uf), matched=len(lags), n_h=round(n_h, 2) if n_h is not None else None,
                   lag_iqr_h=[round(float(x), 2) for x in np.percentile(lags, [25, 75])] if lags else None)
        eligible = len(so) >= MIN_DEV_RISES and n_h is not None and n_h - d_h >= MIN_MARGIN_H
        why = ("" if eligible else "fewer than 8 rises" if len(so) < MIN_DEV_RISES
               else "no matched upstream flag" if n_h is None else f"N - d below {MIN_MARGIN_H:g} h")
        if n_h is None:
            rows.append({**rec, "eligible": False, "why": why})
            continue
        persist = persistence_times(s, rng)
        covered = lambda f, s=s, n=n_h: s.loc[f:f + pd.Timedelta(hours=n + FALSE_PAD_H)].notna().mean() >= 0.8  # noqa: E731
        m = score_pair(so, uf, persist, n_h, d_h, covered)
        ev = m.pop("events")
        ev["gauge"], ev["up"] = p.gauge, p.up
        evs.append(ev)
        ci = boot_median_ci(ev["extra_h"], storm_ids(list(ev["onset"]))) if len(ev) else None
        rows.append({**rec, **m, "extra_ci": ci, "eligible": eligible, "why": why, "neg_lag_share": round(neg, 3),
                     "dev_meets_bar": passes(m, ci)})
    return pd.DataFrame(rows), (pd.concat(evs, ignore_index=True) if evs else pd.DataFrame())


def pooled(ev: pd.DataFrame, per: pd.DataFrame, which) -> dict:
    """Pooled measures over the pairs in `which`, the interval by storm blocks across pairs."""
    keys = set(per.loc[which, "gauge"])
    e = ev[ev["gauge"].isin(keys)] if len(ev) else ev
    if not len(e):
        return {"pairs": len(keys), "rises": 0}
    ci = boot_median_ci(e["extra_h"], storm_ids(list(e["onset"])))
    p = per[which]
    return {"pairs": len(keys), "rises": int(len(e)), "median_extra_h": round(float(e["extra_h"].median()), 2),
            "extra_ci": ci, "share_extra_ge_1h": round(float((e["extra_h"] >= 1).mean()), 3),
            "hit_rate": round(float(e["hit"].mean()), 3),
            "false_alarm_rate": round(float((p["false_alarm_rate"] * p["flags"]).sum() / p["flags"].sum()), 3) if p["flags"].sum() else None}


def cmd_develop(args) -> dict:
    pairs = pd.read_csv(args.pairs)
    delay = json.loads(Path(args.delay).read_text())
    d_h = float(delay["d"]["d_h"])
    cache = Path(args.cache)
    memo: dict[str, pd.Series] = {}

    def load(m):
        if m not in memo:
            memo[m] = to_grid(pd.read_parquet(series_path(cache, m)))
        return memo[m]

    out = {"label": "DEVELOPMENT (seen data, Oct 2015 to Sep 2020). Not the test.", "d_h": d_h,
           "rule": {"rise_share": RISE_SHARE, "rise_window_h": RISE_WINDOW_H, "event_sep_h": EVENT_SEP_H}}
    results = {}
    for name, dd, win in (("primary", d_h, RISE_WINDOW_H), ("d_3h", SENSITIVITY_D_H, RISE_WINDOW_H),
                          ("site_rule_6h", d_h, 6.0)):
        per, ev = develop(pairs, load, dd, win)
        o = Path(args.out)
        per.to_csv(o / f"dev_pairs_{name}.csv", index=False)
        if len(ev):
            ev.to_csv(o / f"dev_events_{name}.csv", index=False)
        scored = per["n_h"].notna() if "n_h" in per else pd.Series(False, index=per.index)
        elig = per["eligible"].fillna(False).astype(bool) if "eligible" in per else scored & False
        results[name] = {"d_h": dd, "rise_window_h": win, "pairs": int(len(per)), "scored": int(scored.sum()),
                         "eligible": int(elig.sum()),
                         "eligible_meeting_bar_in_development": int((per.get("dev_meets_bar", pd.Series(False)).fillna(False).astype(bool) & elig).sum()),
                         "n_h": q(per.loc[scored, "n_h"]) if scored.any() else {},
                         "pooled_all": pooled(ev, per, scored),
                         "pooled_eligible": pooled(ev, per, elig),
                         "pooled_eligible_unmanaged": pooled(ev, per, elig & ~per["managed"].astype(bool)),
                         "why": per["why"].replace("", "eligible").value_counts().to_dict()}
        if name == "primary":
            primary = per
    out["results"] = results
    (Path(args.out) / "dev.json").write_text(json.dumps(out, indent=1, default=str))
    frozen = freeze(pairs, primary, delay)
    print(json.dumps(out, indent=1, default=str))
    print("frozen candidate sha256:", frozen)
    return out


def freeze(pairs: pd.DataFrame, per: pd.DataFrame, delay: dict) -> str:
    """The frozen candidate for the single test read: pairs, d, N per pair, eligibility, the rules and the bar."""
    keep = per[["gauge", "up", "source", "managed", "along_km", "spot_range", "up_range", "rises", "n_h", "eligible",
                "neg_lag_share", "why"]].copy() if "n_h" in per else per
    keep["drop_mostly_negative_lags"] = keep["neg_lag_share"].fillna(0) > 0.5
    keep["managed_known"] = keep["gauge"].map(MANAGED_KNOWN)
    m = pairs.set_index("gauge")
    keep["down_measure"] = keep["gauge"].map(m["down_measure"])
    keep["up_measure"] = keep["gauge"].map(m["up_measure"])
    keep["places"] = keep["gauge"].map(m["places"])
    doc = {"protocol": "UPSTREAM-1 (docs/UPSTREAM-GAUGES-SCOPE-2026-12.md, PR #1049)",
           "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "development": [str(DEV_START.date()), str((DEV_END - pd.Timedelta(days=1)).date())],
           "test": ["2020-10-01", "2024-09-30"], "test_read": "once; a failed pair stays failed",
           "d_h": delay["d"]["d_h"], "d_sensitivity_h": SENSITIVITY_D_H, "delay_inputs": delay["d"],
           "rules": {"rise_share": RISE_SHARE, "rise_window_h": RISE_WINDOW_H, "event_sep_h": EVENT_SEP_H,
                     "persist_share": PERSIST_SHARE, "persist_window_h": PERSIST_WINDOW_H,
                     "match_before_h": MATCH_BEFORE_H, "persist_from_h": PERSIST_FROM_H, "persist_to_h": PERSIST_TO_H,
                     "hit_lead_h": HIT_LEAD_H, "false_pad_h": FALSE_PAD_H, "honesty_band": HONEST,
                     "min_dev_rises": MIN_DEV_RISES, "min_margin_h": MIN_MARGIN_H, "quality_dropped": ["Suspect", "Rejected", "Missing"],
                     "bootstrap": {"n": BOOT, "seed": SEED, "blocks": "storms: onsets within 48 h across pairs"}},
           "bar": BAR, "pairs": json.loads(keep.to_json(orient="records")),
           "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    text = json.dumps(doc, indent=1, sort_keys=True, default=str)
    path = DOCS / "UPSTREAM-1-FROZEN-2026-12.json"
    path.write_text(text + "\n")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    (DOCS / "UPSTREAM-1-FROZEN-2026-12.json.sha256").write_text(f"{sha}  UPSTREAM-1-FROZEN-2026-12.json\n")
    return sha


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("delay")
    a.add_argument("--runs", required=True)
    a.add_argument("--poll-log", required=True)
    a.add_argument("--spots", required=True)
    a.add_argument("--state-db")
    a.add_argument("--snapshots")
    a.add_argument("--start", default="2026-10-20")
    a.add_argument("--end", default="2026-12-19")
    a.add_argument("--out", required=True)
    b = sub.add_parser("pairs")
    b.add_argument("--spots", required=True)
    b.add_argument("--cache", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--network", default=str(Path.cwd() / "data/processed/river_network.pkl"))
    b.add_argument("--fetch", action="store_true")
    c = sub.add_parser("fetch")
    c.add_argument("--pairs", required=True)
    c.add_argument("--cache", required=True)
    c.add_argument("--fetch", action="store_true")
    d = sub.add_parser("develop")
    d.add_argument("--pairs", required=True)
    d.add_argument("--delay", required=True)
    d.add_argument("--cache", required=True)
    d.add_argument("--out", required=True)
    e = sub.add_parser("snapshot")
    e.add_argument("--spots", required=True)
    e.add_argument("--pairs")
    e.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    {"snapshot": cmd_snapshot, "delay": cmd_delay, "pairs": cmd_pairs, "fetch": cmd_fetch, "develop": cmd_develop}[args.cmd](args)


if __name__ == "__main__":
    main()
