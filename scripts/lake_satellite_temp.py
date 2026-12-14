"""docs/LAKE-SATELLITE-TEMP-2026-12.md: Landsat 8 and 9 surface temperature of lakes, compared with Environment
Agency lake readings on the same day, and the latest clear reading for each listed lake place.

    python -I scripts/lake_satellite_temp.py search --out DIR     # the scene catalogue (Planetary Computer STAC)
    python -I scripts/lake_satellite_temp.py read --out DIR       # quality, then temperature, for each lake-day
    python -I scripts/lake_satellite_temp.py score --out DIR      # offline: the gaps, the conditions, the verdict
    python -I scripts/lake_satellite_temp.py latest --out DIR     # the newest clear reading at each listed lake place

Every request goes through Net: the two hosts below only, the caps the statement gives, one line per request in a
ledger (the URL without its query string, so the anonymous token is never written down), a stop on 429, any 5xx or
any other status that is not 200 or 206, nothing retried, and no credential header. Inputs are read only and hashed
before and after. Run with scratch DIPCAST_ROOT, DIPCAST_STATE and --out.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (HERE, HERE / "lake_algae_sat_eval", HERE / "lake_temp_local_model", REPO / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import cog  # noqa: E402  scripts/lake_algae_sat_eval/cog.py

PRIVATE = Path.home() / "Documents" / "GitHub" / "swimsignal-private" / "water-temperature"
SUMMER_FILE = PRIVATE / "lake-test" / "work" / "features.parquet"
WINTER_FILE = PRIVATE / "winter-2026-11" / "score-lakes" / "rows.parquet"
LAKES_FILE = REPO / "data" / "processed" / "lakes.parquet"
OBS_FILE = REPO / "data" / "research" / "lake_temperature_obs.v1.json"
SPOT_FILES = (REPO / "spots.csv", REPO / "spots-osm.csv")

# --- the statement's rules (section 2 and 3), fixed before any image was read --------------------------------------
FIRST_DAY = "2013-04-11"            # Landsat 8's first science scenes
SHRINK_M = 100.0                    # one thermal pixel in from the outline
SHRINK_EXPLORE_M = 200.0            # exploratory only
MIN_PIXELS = 10
MIN_SHARE = 0.5
ST_SCALE, ST_OFFSET = 0.00341802, 149.0
BAD_BITS = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5)   # fill, dilated cloud, cirrus, cloud, shadow, snow
NEED_BITS = (1 << 6) | (1 << 7)                                               # clear, water
FULL_CLOUD = 100.0                  # a scene whose cloud cover is 100.00% is not read
GATE_DAYS, GATE_LAKES = 100, 15
BAR_G90 = 3.0                       # condition 1: upper end of the 9-in-10 shown gap
BAR_BIAS = 1.0                      # condition 2: mean gap's interval inside -1.0 to +1.0
LAKE_BIAS_OUT, LAKE_BIAS_MIN_DAYS = 2.0, 5
DRAWS, SEED = 2000, 20261214
MAX_AGE_DAYS = 14                   # the line: no reading older than this at build time

# --- the network (section 5) ---------------------------------------------------------------------------------------
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
TOKEN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/landsateuwest/landsat-c2"
HOSTS = ("planetarycomputer.microsoft.com", "landsateuwest.blob.core.windows.net")
PARALLEL_HOSTS = frozenset(HOSTS[1:])
WORKERS = 8
PAUSE_S = 1.0
TIMEOUT_S = 60.0
CHUNK = 64 * 1024
MAX_REQUESTS_PER_RUN = 3000
MAX_BYTES_PER_RUN = 200 * 1024**2
MAX_REQUESTS_TOTAL = 6000
MAX_BYTES_TOTAL = 400 * 1024**2
MAX_BYTES_PER_RESPONSE = 32 * 1024**2
USER_AGENT = "swimsignal-lake-satellite-temp/1"
FIELDS = {"include": ["id", "geometry", "properties.datetime", "properties.eo:cloud_cover", "properties.landsat:wrs_path",
                      "properties.landsat:wrs_row", "properties.proj:epsg", "properties.proj:code", "properties.proj:transform",
                      "assets.lwir11.href", "assets.qa_pixel.href"],
          "exclude": ["links", "bbox"]}


class CapReached(RuntimeError):
    pass


class Stop(RuntimeError):
    pass


class Net:
    """net.Capped's rules for this harness's two hosts, with the ledger URL cut at the query string."""

    def __init__(self, ledger: Path | None = None, client=None, sleep=time.sleep, *, max_requests=MAX_REQUESTS_PER_RUN,
                 max_bytes=MAX_BYTES_PER_RUN, max_requests_total=MAX_REQUESTS_TOTAL, max_bytes_total=MAX_BYTES_TOTAL):
        if client is None:
            import httpx
            client = httpx.Client(timeout=TIMEOUT_S, follow_redirects=False, headers={"User-Agent": USER_AGENT})
        self.client, self.sleep, self.ledger = client, sleep, ledger
        self.max_requests, self.max_bytes = max_requests, max_bytes
        self.max_requests_total, self.max_bytes_total = max_requests_total, max_bytes_total
        self.requests = self.bytes = 0
        self._last = None
        self._lock = threading.Lock()
        self.prior_requests, self.prior_bytes = 0, 0
        if ledger is not None and ledger.exists():
            rows = [json.loads(x) for x in ledger.read_text().splitlines() if x.strip()]
            self.prior_requests, self.prior_bytes = len(rows), sum(int(r.get("bytes", 0)) for r in rows)

    @staticmethod
    def check_url(url: str, headers: dict | None) -> str:
        u = urlsplit(url)
        if u.scheme != "https" or u.hostname not in HOSTS:
            raise CapReached(f"host not allowed: {u.scheme}://{u.hostname}")
        bad = {k.lower() for k in (headers or {})} & {"authorization", "cookie", "x-api-key"}
        if bad:
            raise CapReached(f"credentials refused: {sorted(bad)}")
        return u.hostname

    def request(self, method: str, url: str, *, headers: dict | None = None, json_body=None) -> tuple[int, bytes]:
        host = self.check_url(url, headers)
        paced = host not in PARALLEL_HOSTS
        with self._lock:
            if self.requests + 1 > self.max_requests:
                raise CapReached(f"request cap per run ({self.max_requests})")
            if self.prior_requests + self.requests + 1 > self.max_requests_total:
                raise CapReached(f"request cap over all runs ({self.max_requests_total})")
            if self.bytes >= self.max_bytes:
                raise CapReached(f"byte cap per run ({self.max_bytes})")
            if self.prior_bytes + self.bytes >= self.max_bytes_total:
                raise CapReached(f"byte cap over all runs ({self.max_bytes_total})")
            if paced and self._last is not None:
                wait = PAUSE_S - (time.monotonic() - self._last)
                if wait > 0:
                    self.sleep(wait)
            self.requests += 1
        body, status = bytearray(), None
        try:
            with self.client.stream(method, url, headers=headers, json=json_body) as r:
                status = r.status_code
                if status == 429 or status >= 500:
                    raise Stop(f"HTTP {status} from {url.split('?')[0]}: stopped, not retried")
                if status not in (200, 206):
                    raise Stop(f"HTTP {status} from {url.split('?')[0]}: stopped")
                for chunk in r.iter_bytes(CHUNK):
                    body += chunk
                    if len(body) > MAX_BYTES_PER_RESPONSE:
                        raise CapReached("response over the per-response cap")
                    if self.bytes + len(body) > self.max_bytes:
                        raise CapReached(f"byte cap per run ({self.max_bytes})")
                    if self.prior_bytes + self.bytes + len(body) > self.max_bytes_total:
                        raise CapReached(f"byte cap over all runs ({self.max_bytes_total})")
        finally:
            with self._lock:
                if paced:
                    self._last = time.monotonic()
                self.bytes += len(body)
                if self.ledger is not None:
                    self.ledger.parent.mkdir(parents=True, exist_ok=True)
                    with self.ledger.open("a") as f:
                        f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "method": method,
                                            "url": url.split("?")[0], "status": status, "bytes": len(body)}) + "\n")
        return status, bytes(body)

    def get_json(self, url: str):
        return json.loads(self.request("GET", url)[1])

    def post_json(self, url: str, body: dict):
        return json.loads(self.request("POST", url, json_body=body)[1])

    def get_range(self, url: str, start: int, end: int) -> bytes:
        status, b = self.request("GET", url, headers={"Range": f"bytes={start}-{end}"})
        if status == 200 and len(b) > end - start + 1:
            b = b[start:end + 1]
        return b

    def summary(self) -> dict:
        return {"requests": self.requests, "bytes": self.bytes, "requests_all_runs": self.prior_requests + self.requests,
                "bytes_all_runs": self.prior_bytes + self.bytes}


class Token:
    """The anonymous read token for the Landsat store: fetched when missing or within 5 minutes of its expiry."""

    def __init__(self, net: Net, now=lambda: datetime.now(timezone.utc)):
        self.net, self.now, self._tok, self._exp = net, now, None, None
        self._lock = threading.Lock()

    def get(self) -> str:
        with self._lock:
            if self._tok is None or self.now() > self._exp - timedelta(minutes=5):
                d = self.net.get_json(TOKEN_URL)
                self._tok = d["token"]
                self._exp = datetime.fromisoformat(d["msft:expiry"].replace("Z", "+00:00"))
            return self._tok


# --- pure pieces (tested) --------------------------------------------------------------------------------------------

def shown(x):
    """Whole degrees as the page shows them (half up, as Math.round)."""
    return np.floor(np.asarray(x, dtype=float) + 0.5)


def clear_water(qa: np.ndarray) -> np.ndarray:
    qa = qa.astype(np.uint32)
    return ((qa & BAD_BITS) == 0) & ((qa & NEED_BITS) == NEED_BITS)


def pixel_window(outline, transform, shrink_m: float):
    """The pixels whose centre is inside `outline` shrunk by `shrink_m`, on the scene grid `transform` (a, b, x0, d, e,
    y0 with b = d = 0). Returns (row0, row1, col0, col1, inside) or None when nothing is left."""
    import shapely
    poly = outline.buffer(-shrink_m)
    if poly.is_empty:
        return None
    a, _, x0, _, e, y0 = transform[:6]
    minx, miny, maxx, maxy = poly.bounds
    col0, col1 = math.floor((minx - x0) / a), math.ceil((maxx - x0) / a)
    row0, row1 = math.floor((maxy - y0) / e), math.ceil((miny - y0) / e)
    xs = x0 + (np.arange(col0, col1) + 0.5) * a
    ys = y0 + (np.arange(row0, row1) + 0.5) * e
    gx, gy = np.meshgrid(xs, ys)
    inside = shapely.contains_xy(poly, gx, gy)
    if not inside.any():
        return None
    return row0, row1, col0, col1, inside


def judge(ok: np.ndarray, inside: np.ndarray) -> tuple[bool, int, int]:
    """Step 4: at least MIN_PIXELS counted and at least MIN_SHARE of the shrunk outline's pixels."""
    n_in, n = int(inside.sum()), int((ok & inside).sum())
    return n >= MIN_PIXELS and n >= MIN_SHARE * n_in, n, n_in


def reading_c(st: np.ndarray, ok: np.ndarray, inside: np.ndarray) -> tuple[float | None, int, int]:
    good = ok & (st > 0)
    passed, n, n_in = judge(good, inside)
    if not passed:
        return None, n, n_in
    return float(np.median(st[good & inside].astype(float)) * ST_SCALE + ST_OFFSET - 273.15), n, n_in


def epsg_of(p: dict) -> int | None:
    """proj:epsg, or for newer items (2026 on) proj:code, "EPSG:32630"."""
    if p.get("proj:epsg") is not None:
        return int(p["proj:epsg"])
    code = str(p.get("proj:code") or "")
    return int(code.split(":")[1]) if code.upper().startswith("EPSG:") else None


def compact(item: dict) -> dict:
    p = item["properties"]
    return {"id": item["id"], "datetime": p["datetime"], "date": p["datetime"][:10], "cc": p.get("eo:cloud_cover"),
            "path": p.get("landsat:wrs_path"), "row": p.get("landsat:wrs_row"), "epsg": epsg_of(p),
            "transform": p.get("proj:transform"), "st": item["assets"]["lwir11"]["href"],
            "qa": item["assets"]["qa_pixel"]["href"], "platform": "landsat-9" if item["id"].startswith("LC09") else "landsat-8",
            "footprint": item["geometry"]}


def search(net: Net, start: str, end: str, box: list[float]) -> list[dict]:
    body = {"collections": ["landsat-c2-l2"], "bbox": box, "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
            "limit": 1000, "query": {"platform": {"in": ["landsat-8", "landsat-9"]}}, "fields": FIELDS}
    out, url = [], STAC
    while True:
        d = net.post_json(url, body)
        out += [compact(x) for x in d.get("features", [])]
        nxt = next((x for x in d.get("links", []) if x.get("rel") == "next"), None)
        if nxt is None or not d.get("features"):
            return out
        url = nxt["href"]
        if nxt.get("method", "GET").upper() != "POST":
            return out + _get_pages(net, url)
        body = {**body, **nxt.get("body", {})} if nxt.get("merge") else nxt.get("body", body)


def _get_pages(net: Net, url: str) -> list[dict]:
    out = []
    while url:
        d = net.get_json(url)
        out += [compact(x) for x in d.get("features", [])]
        url = next((x["href"] for x in d.get("links", []) if x.get("rel") == "next"), None) if d.get("features") else None
    return out


def candidates(items: list[dict], lakedays: pd.DataFrame, outlines_ll: dict) -> list[tuple[str, str]]:
    """(scene id, wb_id) for each scene taken on a day a lake has an EA reading, whose footprint holds the whole outline,
    and whose cloud cover is under 100%."""
    from shapely.geometry import shape
    want = lakedays.groupby("date")["wb_id"].apply(set).to_dict()
    out = []
    for it in items:
        if it["cc"] is not None and float(it["cc"]) >= FULL_CLOUD or it.get("epsg") is None or not it.get("transform"):
            continue
        lakes = want.get(it["date"])
        if not lakes:
            continue
        fp = shape(it["footprint"])
        out += [(it["id"], wb) for wb in sorted(lakes) if wb in outlines_ll and fp.contains(outlines_ll[wb])]
    return out


def best_per_day(readings: pd.DataFrame) -> pd.DataFrame:
    """Step 6: one reading per lake-day, the scene with the most counted pixels."""
    r = readings[readings["reading"].notna()].sort_values(["wb_id", "date", "n", "scene"], ascending=[True, True, False, True])
    return r.drop_duplicates(["wb_id", "date"]).reset_index(drop=True)


def g90(err: np.ndarray) -> float:
    return float(np.quantile(np.abs(err), 0.9)) if len(err) else float("nan")


def boot(df: pd.DataFrame, draws: int = DRAWS, seed: int = SEED) -> dict:
    """90% intervals over lakes (whole lakes resampled) for the 9-in-10 shown gap and the mean gap."""
    rng = np.random.default_rng(seed)
    groups = [g for _, g in df.groupby("wb_id")]
    sg = [g["shown_gap"].to_numpy(float) for g in groups]
    gp = [g["gap"].to_numpy(float) for g in groups]
    k = len(groups)
    g9, mb = np.empty(draws), np.empty(draws)
    for i in range(draws):
        pick = rng.integers(0, k, k)
        g9[i] = g90(np.concatenate([sg[j] for j in pick]))
        mb[i] = float(np.concatenate([gp[j] for j in pick]).mean())
    return {"g90": [float(np.quantile(g9, 0.05)), float(np.quantile(g9, 0.95))],
            "mean_gap": [float(np.quantile(mb, 0.05)), float(np.quantile(mb, 0.95))]}


def stats(gap: np.ndarray, shown_gap: np.ndarray) -> dict:
    gap, shown_gap = np.asarray(gap, float), np.asarray(shown_gap, float)
    if not len(gap):
        return {"n": 0}
    return {"n": int(len(gap)), "mean_gap": round(float(gap.mean()), 3), "sd_gap": round(float(gap.std(ddof=1)), 3) if len(gap) > 1 else None,
            "median_gap": round(float(np.median(gap)), 3), "rmse": round(float(np.sqrt((gap**2).mean())), 3),
            "mae": round(float(np.abs(gap).mean()), 3), "g90_shown": round(g90(shown_gap), 3),
            "within_1": round(float((np.abs(gap) <= 1).mean()), 3), "within_2": round(float((np.abs(gap) <= 2).mean()), 3)}


def verdict(n_days: int, n_lakes: int, ci: dict) -> dict:
    if n_days < GATE_DAYS or n_lakes < GATE_LAKES:
        return {"verdict": "too few to judge", "gate": False, "c1": None, "c2": None}
    c1 = ci["g90"][1] <= BAR_G90
    c2 = -BAR_BIAS <= ci["mean_gap"][0] and ci["mean_gap"][1] <= BAR_BIAS
    return {"verdict": "pass" if c1 and c2 else "fail", "gate": True, "c1": bool(c1), "c2": bool(c2)}


def lakes_without_line(per_lake: dict) -> list[str]:
    return sorted(wb for wb, s in per_lake.items()
                  if s["n"] >= LAKE_BIAS_MIN_DAYS and abs(s["mean_gap"]) > LAKE_BIAS_OUT)


def latest_line(rec: dict | None, today: date) -> dict | None:
    """The page's line from a lake's newest reading, or None: no reading, or one older than MAX_AGE_DAYS."""
    if not rec or rec.get("reading") is None:
        return None
    d = date.fromisoformat(rec["date"])
    if (today - d).days > MAX_AGE_DAYS or d > today:
        return None
    return {"date": rec["date"], "temp_c": int(shown(rec["reading"])), "platform": rec.get("platform")}


# --- inputs ----------------------------------------------------------------------------------------------------------

def sha(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def input_hashes() -> dict:
    return {str(p.relative_to(Path.home()) if str(p).startswith(str(Path.home())) else p): sha(p)
            for p in (SUMMER_FILE, WINTER_FILE, LAKES_FILE, OBS_FILE) if p.exists()}


def outlines():
    """The WFD outlines by wb_id; the 14 of 564 the file holds as invalid are made valid (shapely's make_valid) first, so
    the shrink is well defined."""
    import geopandas as gpd
    import shapely
    g = gpd.read_parquet(LAKES_FILE)
    g["geometry"] = shapely.make_valid(g.geometry.values)
    return g.set_index("wb_id")


def linked_lakes() -> list[str]:
    d = json.loads(OBS_FILE.read_text())
    return sorted(x["wb_id"] for x in d["lakes"] if x.get("spots"))


def lakedays(polys) -> pd.DataFrame:
    """Section 2: EA lake-days (the mean of the day's readings at the lake), summer from FIRST_DAY and winter, only lakes
    with a WFD outline."""
    s = pd.read_parquet(SUMMER_FILE, columns=["point", "wb_id", "date", "temp", "lake_area_km2"])
    s["date"] = pd.to_datetime(s["date"])
    s = s[s["date"] >= FIRST_DAY]
    s["season"] = "summer"
    w = pd.read_parquet(WINTER_FILE, columns=["point", "group", "date", "temp", "lake_area_km2", "est_raw"])
    w["date"] = pd.to_datetime(w["date"])
    w["wb_id"] = w["group"].str.replace("lake:", "", regex=False)
    w["season"] = "winter"
    rows = pd.concat([s, w.drop(columns="group")], ignore_index=True)
    rows = rows[rows["wb_id"].isin(polys.index)]
    rows["date"] = rows["date"].dt.strftime("%Y-%m-%d")
    out = rows.groupby(["wb_id", "date"], as_index=False).agg(ea=("temp", "mean"), ea_n=("temp", "size"),
                                                              season=("season", "first"))
    return out


def live_context(days: pd.DataFrame) -> pd.Series:
    """Context, not a condition: the live lake estimate (unrounded) on each lake-day, the mean over its points. Summer from
    the cached air (as #959's load_rows), winter from the winter test's est_raw."""
    import llm_run
    from dipcast.model import water_temp as wt
    import water_temp_days as wd
    wd.check_frozen()
    m = wt.load(wd.MODEL_FILE, wd.WINTER_FILE)
    f = pd.read_parquet(SUMMER_FILE)
    f["date"] = pd.to_datetime(f["date"])
    f = f[f["date"] >= FIRST_DAY]
    keep = (f["hk_ok"] & f["year"].le(2025)) | (f["om_ok"] & f["year"].eq(2026))
    f = f[keep].reset_index(drop=True)
    om = f["year"].eq(2026).to_numpy()
    for c in ("a1", "a7", "a30"):
        f[c] = np.where(om, f[f"{c}_om"], f[f"{c}_hk"])
    f["live"] = llm_run.live_deployed(m, f)
    w = pd.read_parquet(WINTER_FILE, columns=["group", "date", "est_raw"])
    w["wb_id"] = w["group"].str.replace("lake:", "", regex=False)
    w = w.rename(columns={"est_raw": "live"})
    w["date"] = pd.to_datetime(w["date"])
    both = pd.concat([f[["wb_id", "date", "live"]], w[["wb_id", "date", "live"]]], ignore_index=True)
    both["date"] = both["date"].dt.strftime("%Y-%m-%d")
    per = both.groupby(["wb_id", "date"])["live"].mean()
    return days.set_index(["wb_id", "date"]).index.map(lambda k: per.get(k, np.nan))


# --- stages ----------------------------------------------------------------------------------------------------------

def lake_box(polys) -> list[float]:
    ll = polys.to_crs(4326).total_bounds
    return [round(float(ll[0]) - 0.1, 2), round(float(ll[1]) - 0.1, 2), round(float(ll[2]) + 0.1, 2), round(float(ll[3]) + 0.1, 2)]


def cmd_search(out: Path) -> None:
    polys = outlines()
    box = lake_box(polys)
    net = Net(out / "ledger.jsonl")
    before = input_hashes()
    items = []
    for y in range(2013, 2027):
        items += search(net, f"{y}-04-11" if y == 2013 else f"{y}-05-01", f"{y}-09-30", box)
    items += search(net, "2020-10-01", "2023-04-30", box)
    items = list({x["id"]: x for x in items}.values())
    (out / "items.json").write_text(json.dumps(items))
    assert input_hashes() == before, "an input changed during the run"
    print(json.dumps({"scenes": len(items), "box": box, **net.summary()}))


def read_scene(net: Net, token: Token, it: dict, wbs: list[str], utm: dict, headers: dict) -> list[dict]:
    """Section 2, steps 2 to 5, for one scene and the lakes to read in it: quality first, temperature where step 4 can
    pass. The 200 m shrink is read from the same windows (exploratory)."""
    def fetcher(url):
        return lambda a, b: net.get_range(f"{url}?{token.get()}", a, b)

    def header(url):
        if url not in headers:
            headers[url] = cog.open_cog(fetcher(url))
        return headers[url]

    rows = []
    for wb in wbs:
        rec = {"scene": it["id"], "wb_id": wb, "date": it["date"], "platform": it["platform"], "cc": it["cc"],
               "reading": None, "n": 0, "n_in": 0, "reading_200": None, "n_200": 0, "qa_pass": False}
        win = pixel_window(utm[(wb, it["epsg"])], it["transform"], SHRINK_M)
        if win is None:
            rows.append(rec | {"why": "nothing left after the shrink"})
            continue
        r0, r1, c0, c1, inside = win
        qa = cog.read_window(header(it["qa"]), fetcher(it["qa"]), r0, r1, c0, c1)
        ok = clear_water(qa)
        passed, n, n_in = judge(ok, inside)
        rec.update(n=n, n_in=n_in, qa_pass=passed)
        if passed:
            st = cog.read_window(header(it["st"]), fetcher(it["st"]), r0, r1, c0, c1)
            rec["reading"], rec["n"], rec["n_in"] = reading_c(st, ok, inside)
            w2 = pixel_window(utm[(wb, it["epsg"])], it["transform"], SHRINK_EXPLORE_M)
            if w2 is not None:
                a0, a1_, b0, b1, ins2 = w2
                sub = (slice(a0 - r0, a1_ - r0), slice(b0 - c0, b1 - c0))
                if a0 >= r0 and a1_ <= r1 and b0 >= c0 and b1 <= c1:
                    rec["reading_200"], rec["n_200"], _ = reading_c(st[sub], ok[sub], ins2)
        rows.append(rec)
    return rows


def run_reads(net: Net, items: dict, cands: list[tuple[str, str]], polys, order: list[str]) -> tuple[list[dict], str | None]:
    """Reads the candidates scene by scene, WORKERS scenes at a time, linked lakes' scenes first. Returns the rows and
    the reason a cap or a stop ended the run, if one did."""
    epsgs = {items[s]["epsg"] for s, _ in cands}
    utm = {}
    for e in epsgs:
        g = polys.to_crs(e)
        utm |= {(wb, e): g.geometry[wb] for wb in {w for s, w in cands if items[s]["epsg"] == e}}
    by_scene: dict[str, list[str]] = {}
    for s, wb in cands:
        by_scene.setdefault(s, []).append(wb)
    rank = {wb: i for i, wb in enumerate(order)}
    scenes = sorted(by_scene, key=lambda s: (min(rank.get(w, len(rank)) for w in by_scene[s]), s))
    token, headers, rows, stopped = Token(net), {}, [], None
    lock = threading.Lock()

    def one(s):
        nonlocal stopped
        if stopped:
            return
        try:
            got = read_scene(net, token, items[s], sorted(by_scene[s], key=lambda w: rank.get(w, len(rank))), utm, headers)
        except (CapReached, Stop) as e:
            with lock:
                stopped = stopped or str(e)
            return
        except cog.Unsupported as e:
            got = [{"scene": s, "wb_id": wb, "date": items[s]["date"], "reading": None, "why": f"unsupported: {e}"}
                   for wb in by_scene[s]]
        with lock:
            rows.extend(got)

    token.get()
    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(one, scenes))
    return rows, stopped


def cmd_read(out: Path) -> None:
    polys = outlines()
    items = {x["id"]: x for x in json.loads((out / "items.json").read_text())}
    days = lakedays(polys)
    ll = polys.to_crs(4326)
    outl = {wb: ll.geometry[wb] for wb in days["wb_id"].unique()}
    cands = candidates(list(items.values()), days, outl)
    linked = linked_lakes()
    order = linked + sorted(set(days["wb_id"]) - set(linked))
    plan = {"lake_days": int(len(days)), "lakes": int(days["wb_id"].nunique()), "candidates": len(cands),
            "scenes": len({s for s, _ in cands}), "candidate_lake_days": len({(w, items[s]["date"]) for s, w in cands})}
    print(json.dumps(plan))
    net = Net(out / "ledger.jsonl")
    before = input_hashes()
    t0 = time.monotonic()
    rows, stopped = run_reads(net, items, cands, polys, order)
    pd.DataFrame(rows).to_parquet(out / "readings.parquet")
    assert input_hashes() == before, "an input changed during the run"
    summ = {**plan, "rows": len(rows), "readings": int(sum(r.get("reading") is not None for r in rows)),
            "stopped": stopped, "wall_s": round(time.monotonic() - t0, 1), **net.summary()}
    (out / "read_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ))


def cmd_score(out: Path) -> None:
    polys = outlines()
    before = input_hashes()
    days = lakedays(polys)
    rd = pd.read_parquet(out / "readings.parquet")
    best = best_per_day(rd)
    df = best.merge(days, on=["wb_id", "date"], how="inner")
    df["gap"] = df["reading"] - df["ea"]
    df["shown_gap"] = shown(df["reading"]) - df["ea"]
    df["area"] = df["wb_id"].map(polys["area_km2"])
    names = polys["lake_name"]
    linked = set(linked_lakes())
    n_days, n_lakes = int(len(df)), int(df["wb_id"].nunique())
    ci = boot(df) if n_days else {"g90": [None, None], "mean_gap": [None, None]}
    res = {"inputs_before": before, "readings_rows": int(len(rd)), "readings": int(rd["reading"].notna().sum()),
           "lake_days_compared": n_days, "lakes": n_lakes, "pooled": stats(df["gap"], df["shown_gap"]), "ci90": ci,
           **verdict(n_days, n_lakes, ci)}
    res["by_season"] = {s: stats(g["gap"], g["shown_gap"]) for s, g in df.groupby("season")}
    per = {wb: stats(g["gap"], g["shown_gap"]) | {"name": str(names.get(wb, wb)), "linked": wb in linked}
           for wb, g in df.groupby("wb_id") if len(g) >= 3}
    res["per_lake"] = dict(sorted(per.items(), key=lambda kv: -kv[1]["n"]))
    res["lakes_without_line"] = lakes_without_line({k: v for k, v in per.items()})
    res["linked"] = stats(df.loc[df["wb_id"].isin(linked), "gap"], df.loc[df["wb_id"].isin(linked), "shown_gap"])
    live = np.asarray(live_context(df[["wb_id", "date"]]), float)
    has = np.isfinite(live)
    res["context_live"] = {"lake_days": int(has.sum()),
                           "live": stats(live[has] - df["ea"].to_numpy()[has], shown(live[has]) - df["ea"].to_numpy()[has]),
                           "satellite_same_days": stats(df["gap"].to_numpy()[has], df["shown_gap"].to_numpy()[has])}
    # exploratory, chosen after looking: labelled so in the doc
    df["month"] = pd.to_datetime(df["date"]).dt.month
    df["band"] = pd.cut(df["area"], [0, 0.5, 1, 5, 1e9], labels=["under 0.5 km2", "0.5 to 1", "1 to 5", "5 and over"],
                        right=False)
    res["explore"] = {
        "by_month": {int(m): stats(g["gap"], g["shown_gap"]) for m, g in df.groupby("month")},
        "by_area": {str(b): stats(g["gap"], g["shown_gap"]) for b, g in df.groupby("band", observed=True)},
        "by_platform": {p: stats(g["gap"], g["shown_gap"]) for p, g in df.groupby("platform")},
        "shrink_200": (lambda d: stats(d["reading_200"] - d["ea"], shown(d["reading_200"]) - d["ea"]))(
            df[df["reading_200"].notna()]),
    }
    res["qa_pass_without_reading"] = int((rd["qa_pass"].fillna(False).astype(bool) & rd["reading"].isna()).sum())
    res["inputs_after"] = input_hashes()
    assert res["inputs_after"] == before
    df.to_parquet(out / "pairs.parquet")
    (out / "score.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: res[k] for k in ("lake_days_compared", "lakes", "pooled", "ci90", "verdict", "c1", "c2")}, default=str))


def spot_lakes(polys, reach_m: float = 300.0) -> dict[str, str]:
    """Each listed lake place (spots.csv and spots-osm.csv, kind lake) to the WFD outline its pin is in, else the nearest
    within reach_m (as build_site.lake_outline_near), else none."""
    from pyproj import Transformer
    from shapely.geometry import Point
    tf = Transformer.from_crs(4326, 27700, always_xy=True)
    out = {}
    for f in SPOT_FILES:
        s = pd.read_csv(f)
        for r in s[s["kind"] == "lake"].itertuples():
            pt = Point(*tf.transform(r.lon, r.lat))
            hit = polys[polys.geometry.contains(pt)]
            if hit.empty:
                near = polys[polys.geometry.distance(pt) <= reach_m]
                hit = near.iloc[[int(np.argmin(near.geometry.distance(pt)))]] if len(near) else near
            if len(hit):
                out[r.id] = str(hit.index[0])
    return out


def cmd_latest(out: Path, days: int, today: date) -> None:
    polys = outlines()
    spots = spot_lakes(polys)
    wbs = sorted(set(spots.values()))
    sub = polys.loc[wbs]
    ll = sub.to_crs(4326)
    net = Net(out / "ledger.jsonl", max_requests=1000, max_bytes=60 * 1024**2)
    items = search(net, (today - timedelta(days=days)).isoformat(), today.isoformat(), lake_box(sub))
    cache_file = out / "latest_cache.json"
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}
    cands = []
    from shapely.geometry import shape
    for it in items:
        if it["cc"] is not None and float(it["cc"]) >= FULL_CLOUD or it.get("epsg") is None or not it.get("transform"):
            continue
        fp = shape(it["footprint"])
        cands += [(it["id"], wb) for wb in wbs if fp.contains(ll.geometry[wb]) and f"{it['id']}|{wb}" not in cache]
    rows, stopped = run_reads(net, {x["id"]: x for x in items}, cands, polys, wbs)
    for r in rows:
        cache[f"{r['scene']}|{r['wb_id']}"] = {k: r.get(k) for k in ("date", "reading", "n", "n_in", "platform")}
    cache_file.write_text(json.dumps(cache, indent=0))
    newest: dict[str, dict] = {}
    for key, rec in cache.items():
        wb = key.split("|")[1]
        if rec.get("reading") is not None and (wb not in newest or rec["date"] > newest[wb]["date"]):
            newest[wb] = rec
    doc = {"schema": "lake-satellite-temp", "version": 1, "built": today.isoformat(), "max_age_days": MAX_AGE_DAYS,
           "source": "Landsat 8 and 9 Collection 2 Level-2 surface temperature (USGS), via Microsoft Planetary Computer",
           "credit": "Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey",
           "rule": f"median of clear water pixels at least {int(SHRINK_M)} m from the WFD outline; at least {MIN_PIXELS} "
                   f"pixels and half of the lake's",
           "spots": {sid: line for sid, wb in sorted(spots.items()) if (line := latest_line(newest.get(wb), today))},
           "lakes": {wb: newest[wb] for wb in sorted(newest)}, "stopped": stopped, **net.summary()}
    (out / "lake_satellite_temp.json").write_text(json.dumps(doc, indent=1))
    print(json.dumps({"spots_with_line": len(doc["spots"]), "lakes_with_reading": len(newest), "scenes": len(items),
                      "candidates": len(cands), "stopped": stopped, **net.summary()}))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["search", "read", "score", "latest"])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--today", default=None)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if Path(os.environ.get("DIPCAST_ROOT", REPO)).resolve() == REPO.resolve() and a.stage != "score":
        print("note: DIPCAST_ROOT is the worktree; this harness writes only under --out", file=sys.stderr)
    if a.stage == "search":
        cmd_search(a.out)
    elif a.stage == "read":
        cmd_read(a.out)
    elif a.stage == "score":
        cmd_score(a.out)
    else:
        cmd_latest(a.out, a.days, date.fromisoformat(a.today) if a.today else datetime.now(timezone.utc).date())


if __name__ == "__main__":
    main()
