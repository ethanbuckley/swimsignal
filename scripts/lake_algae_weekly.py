"""docs/LAKE-ALGAE-WEEKLY-2026-12.md (ALGAE-WEEK): the weekly "algae likely" line, backtested on May-September 2018-19.

    lake_algae_weekly.py lakes                      offline: the size cut -> docs/LAKE-ALGAE-WEEKLY-2026-12-lakes.json
    lake_algae_weekly.py dates OUT                  EA sample dates only (results dropped as read)
    lake_algae_weekly.py items OUT                  STAC items, 24 Apr-30 Sep 2018 and 2019; the selection
    lake_algae_weekly.py scl OUT                    SCL windows of the selected items
    lake_algae_weekly.py bands OUT                  B4 and B5 of the usable selected scenes
    lake_algae_weekly.py readings OUT               offline: readings.parquet and its SHA-256
    lake_algae_weekly.py labels OUT READINGS_SHA    the EA results, once, after the readings hash is committed
    lake_algae_weekly.py score OUT READINGS_SHA LABELS_SHA   offline: the one score -> docs/...-score.json

Pixel rules are #377's (scripts/lake_algae_sat_eval/protocol.py) on the cores cached by #386 and #377, read only.
OUT is a private cache outside git. Each network step resumes from its cache; caps are the statement's.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for d in (HERE, HERE / "lake_algae_sat_eval", HERE / "lake_chlorophyll_eval"):
    sys.path.insert(0, str(d))
import chl_protocol as cp  # noqa: E402
import lake_algae_weekly_candidate as cand  # noqa: E402
import protocol as pr  # noqa: E402

PRIVATE = Path(os.environ.get("DIPCAST_PRIVATE", Path.home() / "Documents" / "GitHub" / "swimsignal-private"))
CHL = PRIVATE / "lake-chlorophyll" / "out"           # #386: cores, sizes, items (read only)
SAT = PRIVATE / "lake-algae-sat" / "out"             # #377: cores, sizes, items (read only)
POINTS = ROOT / "docs" / "LAKE-CHLOROPHYLL-NDCI-TEST-2026-10-lakes.json"
BW = ROOT / "data" / "raw" / "bathing_waters_inland.json"
WFD = Path(os.environ.get("DIPCAST_WFD_LAKES", ROOT.parents[2] / "data" / "raw" / "wfd_lakes_cycle3.geojson"))
LAKES_OUT = ROOT / "docs" / "LAKE-ALGAE-WEEKLY-2026-12-lakes.json"
SCORE_OUT = ROOT / "docs" / "LAKE-ALGAE-WEEKLY-2026-12-score.json"
DEV = ROOT / "data" / "research" / "satellite_chl_candidates_2026_11.json"

CANDIDATE_CODE_SHA = "4cc55da4fd843d45265fa0aa950fc51fe9dcbaec001c289df3951363a7654587"
CANDIDATE_PARAMS_SHA = "71eb8a014555ff0c06055782f0e8b57fad070bde979f67e8f2d5770b21bf95b7"

YEARS = (2018, 2019)
START, END = "04-24", "09-30"
SEASON = (5, 6, 7, 8, 9)
SHORE_M, CORE_HA, NEAR_M = 45.0, 0.36, 1000.0
LABEL = 20.0
CAPS = {"dates": (150, 30 * 1024**2), "items": (400, 400 * 1024**2), "scl": (10_000, 600 * 1024**2),
        "bands": (5_000, 2560 * 1024**2), "labels": (150, 30 * 1024**2)}
N_BOOT, SEED = 2000, 20261214
GATE = {"pairs": 60, "water_bodies": 10, "flagged": 15, "positive": 15}
BARS = {"lift": 0.15, "precision": 0.60, "sensitivity": 0.40, "transfer_lift": 0.10}


# ------------------------------------------------------------------ sites
def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sites() -> list[dict]:
    """The chlorophyll points (kind chl, #386's cores) and the lake bathing waters (kind bw, #377's cores) with a
    passing tile."""
    out = []
    chl_sizes = json.loads((CHL / "sizes.json").read_text())
    for p in json.loads(POINTS.read_text())["points"]:
        tiles = [t for t, g in chl_sizes.get(p["wqa_point"], {}).get("tiles", {}).items() if g["passes"]]
        if tiles:
            out.append({"site": p["wqa_point"], "kind": "chl", "wqa_point": p["wqa_point"], "wb": p["wb_id"],
                        "lake": p["lake_name"], "lake_type": p.get("lake_type"), "lon": p["lon"], "lat": p["lat"],
                        "tiles": tiles, "cache": str(CHL)})
    sat_sizes = json.loads((SAT / "sizes.json").read_text())
    for s in pr.lake_sites(BW).itertuples(index=False):
        tiles = [t for t, g in sat_sizes.get(s.bw_id, {}).get("tiles", {}).items() if g["passes"]]
        if tiles:
            out.append({"site": s.bw_id, "kind": "bw", "wqa_point": s.wqa_point, "wb": s.water_body,
                        "lake": s.name, "lake_type": None, "lon": float(s.lon), "lat": float(s.lat),
                        "tiles": tiles, "cache": str(SAT)})
    return out


def fingerprint() -> str:
    """SHA-256 over the read-only inputs: both caches' sizes, cores and item lists, the points and the candidate."""
    h = hashlib.sha256()
    files = [CHL / "sizes.json", SAT / "sizes.json", POINTS, BW, DEV, cand.PARAMS, HERE / "lake_algae_weekly_candidate.py"]
    for base in (CHL, SAT):
        files += sorted((base / "cores").glob("*.npz")) + sorted((base / "items").glob("*.json"))
    for f in files:
        h.update(str(f.name).encode())
        h.update(sha256(f).encode())
    return h.hexdigest()


def core(site: dict, tile: str) -> np.ndarray:
    with np.load(Path(site["cache"]) / "cores" / f"{site['site']}.npz") as z:
        return z[tile.replace("-", "_")]


# ------------------------------------------------------------------ 1. lakes (offline)
def lakes() -> None:
    import csv as _csv

    import geopandas as gpd
    g = gpd.read_file(WFD).to_crs(27700)
    g["core"] = g.geometry.buffer(-SHORE_M)
    g["ha"] = g.geometry.area / 1e4
    g["core_ha"] = g["core"].area / 1e4
    ok = g[g["core_ha"] >= CORE_HA].copy()
    rp = gpd.GeoSeries(ok["core"].representative_point(), crs=27700).to_crs(4326)
    wfd = [{"wb_id": r.WB_ID, "name": r.WB_NAME, "hydromorph": r.hydromorph, "area_ha": round(r.ha, 1),
            "core_ha": round(r.core_ha, 1), "lat": round(p.y, 5), "lon": round(p.x, 5)}
           for r, p in zip(ok.itertuples(), rp)]
    sat_sizes = json.loads((SAT / "sizes.json").read_text())
    places = []
    for f in ("spots.csv", "spots-osm.csv"):
        for r in _csv.DictReader(open(ROOT / f)):
            if r["kind"] != "lake":
                continue
            pt = gpd.GeoSeries(gpd.points_from_xy([float(r["lon"])], [float(r["lat"])]), crs=4326).to_crs(27700)[0]
            inter = g["core"].intersection(pt.buffer(NEAR_M)).area / 1e4
            i = inter.idxmax()
            bw = sat_sizes.get(r["id"].removeprefix("bw-"))
            by_wfd = bool(inter[i] >= CORE_HA)
            by_img = bool(bw and bw["in_test"])
            places.append({"id": r["id"], "name": r["name"], "lat": float(r["lat"]), "lon": float(r["lon"]),
                           "wfd_lake": g.at[i, "WB_ID"] if by_wfd else None,
                           "wfd_name": g.at[i, "WB_NAME"] if by_wfd else None,
                           "core_ha_within_1km": round(float(inter[i]), 2),
                           "image_size_rule": None if bw is None else bool(bw["in_test"]),
                           "qualifies": by_wfd or by_img})
    named = [w for w in wfd if not w["name"].lower().startswith("unnamed")]
    doc = {"description": "ALGAE-WEEK lakes: EA WFD lake water bodies (Cycle 3, England) and the site's listed lake "
                          "places with at least 0.36 ha of water more than 45 m from the shore within 1 km "
                          "(9 core pixels of 20 m). docs/LAKE-ALGAE-WEEKLY-2026-12.md, section 1.",
           "credit": "Contains Environment Agency information © Environment Agency and/or database right 2026 (OGL v3.0)",
           "inputs": {"wfd_lakes_cycle3.geojson": sha256(WFD), "spots.csv": sha256(ROOT / "spots.csv"),
                      "spots-osm.csv": sha256(ROOT / "spots-osm.csv")},
           "rule": {"shore_m": SHORE_M, "core_ha": CORE_HA, "within_m": NEAR_M},
           "counts": {"wfd_lakes": int(len(g)), "wfd_pass": len(wfd), "wfd_pass_named": len(named),
                      "places": len(places), "places_pass": sum(p["qualifies"] for p in places),
                      "places_wfd_lakes": len({p["wfd_lake"] for p in places if p["wfd_lake"]})},
           "wfd": wfd, "places": places}
    LAKES_OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(doc["counts"]))


# ------------------------------------------------------------------ network helpers
def capped(out: Path, step: str):
    from net import Capped
    n, b = CAPS[step]
    return Capped(ledger=out / f"ledger-{step}.jsonl", max_requests=n, max_bytes=b, max_requests_total=n,
                  max_bytes_total=b)


def once_more(fn):
    """A dropped connection with no HTTP status is retried once (statement, section 6); anything else raises."""
    import httpx

    def wrapped(*a, **k):
        try:
            return fn(*a, **k)
        except httpx.TransportError:
            return fn(*a, **k)
    return wrapped


def guarded(out: Path, step: str, body) -> None:
    before = fingerprint()
    try:
        body()
    finally:
        after = fingerprint()
        with (out / "fingerprints.jsonl").open("a") as f:
            f.write(json.dumps({"step": step, "before": before, "after": after}) + "\n")
        if after != before:
            raise SystemExit(f"read-only inputs changed during {step}")


# ------------------------------------------------------------------ 2. dates (outcome-blind)
def csv_page(c, u: str) -> bytes:
    """One CSV page. The service answers HTTP 204 (no content) for a point with no sample in the range: an empty page,
    counted in the ledger like any request. Any other status outside 200 and 206 still stops the step."""
    import net
    try:
        return c.request("POST", u, headers={"Accept": "text/csv"})[1]
    except net.Stop as e:
        if str(e).startswith("HTTP 204 "):
            return b""
        raise


def dates(out: Path) -> None:
    import wqa_meta as w
    target = out / "dates.json"
    if target.exists():
        raise SystemExit("dates.json exists")
    c = w.client(out / "ledger-dates.jsonl")
    c.max_requests = c.max_requests_total = CAPS["dates"][0]
    c.max_bytes = c.max_bytes_total = CAPS["dates"][1]
    asks = sorted({(s["wqa_point"], "7887" if s["kind"] == "chl" else "4824") for s in sites()})
    res: dict[str, dict[str, list[str]]] = {}
    for point, det in asks:
        skip = 0
        while True:
            u = w.url("/data/observation", pointNotation=point, determinand=det,
                      dateFrom=f"{YEARS[0]}-{START}", dateTo=f"{YEARS[-1]}-{END}", limit=w.CSV_LIMIT, skip=skip)
            body = csv_page(c, u)
            page = w.keep_only(body.decode("utf-8", errors="replace"))
            w.assert_no_values(page)
            ds = page["sample_time"].astype(str).str[:10]
            res.setdefault(point, {}).setdefault(det, [])
            res[point][det] += sorted({d for d in ds if d[5:7] in ("05", "06", "07", "08", "09")})
            if len(page) < w.CSV_LIMIT:
                break
            skip += w.CSV_LIMIT
    target.write_text(json.dumps(res, indent=1) + "\n")
    n = {det: sum(len(v.get(det, [])) for v in res.values()) for det in ("7887", "4824")}
    print("sample dates (no results):", n, "points with any:",
          {det: sum(bool(v.get(det)) for v in res.values()) for det in n}, c.summary())


def sample_days(out: Path) -> dict[str, list[date]]:
    d = json.loads((out / "dates.json").read_text())
    res = {}
    for s in sites():
        det = "7887" if s["kind"] == "chl" else "4824"
        res[s["site"]] = sorted({date.fromisoformat(x) for x in d.get(s["wqa_point"], {}).get(det, [])})
    return res


# ------------------------------------------------------------------ 3. items and the selection
def items(out: Path) -> None:
    import stac
    from stage1 import ITEM_FIELDS, check_items
    net = capped(out, "items")
    days = sample_days(out)
    sel = []
    (out / "items").mkdir(parents=True, exist_ok=True)
    for s in sites():
        if not days[s["site"]]:
            continue
        p = out / "items" / f"{s['site']}.json"
        if p.exists():
            its = json.loads(p.read_text())
        else:
            its = []
            for y in YEARS:
                its += once_more(stac.search)(net, s["lon"], s["lat"], f"{y}-{START}", f"{y}-{END}", fields=ITEM_FIELDS)
            its = sorted({i["id"]: i for i in its}.values(), key=lambda i: (i["properties"]["datetime"], i["id"]))
            check_items(its)
            p.write_text(json.dumps(its))
        ref = {i["properties"]["grid:code"]: i for i in json.loads((Path(s["cache"]) / "items" / f"{s['site']}.json").read_text())}
        for it in its:
            t = it["properties"]["grid:code"]
            if t not in s["tiles"]:
                continue
            d = date.fromisoformat(it["properties"]["datetime"][:10])
            if not any(0 <= (x - d).days <= 6 for x in days[s["site"]]):
                continue
            a = stac.window_for(it, "scl", s["lon"], s["lat"])[:4]
            b = stac.window_for(ref[t], "scl", s["lon"], s["lat"])[:4]
            if a != b or (a[1] - a[0], a[3] - a[2]) != core(s, t).shape:
                raise SystemExit(f"{s['site']} {it['id']}: window differs from the cached mask's")
            sel.append({"site": s["site"], "item_id": it["id"], "tile": t, "scene_date": d.isoformat()})
    (out / "selection.json").write_text(json.dumps(sel, indent=1) + "\n")
    print("selected scenes:", len(sel), "at", len({x["site"] for x in sel}), "sites", net.summary())


_ITEMS: dict[str, dict] = {}


def _items(out: Path, site: str) -> dict[str, dict]:
    """A site's items by id, read once per run."""
    if site not in _ITEMS:
        _ITEMS[site] = {i["id"]: i for i in json.loads((out / "items" / f"{site}.json").read_text())}
    return _ITEMS[site]


def scl(out: Path) -> None:
    import stac
    from stage1 import pmap
    net = capped(out, "scl")
    by = {s["site"]: s for s in sites()}
    sel = json.loads((out / "selection.json").read_text())
    todo = [x for x in sel if not (out / "scl" / x["site"] / f"{x['item_id']}.npz").exists()]
    for x in todo:
        _items(out, x["site"])

    def one(x):
        s = by[x["site"]]
        it = _items(out, x["site"])[x["item_id"]]
        w, centre = once_more(stac.site_scl)(net, it, s["lon"], s["lat"])
        (out / "scl" / x["site"]).mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out / "scl" / x["site"] / f"{x['item_id']}.npz", scl=w, centre=np.array(centre))
        return 1
    done = sum(pmap(one, todo))
    print("SCL windows read:", done, "of", len(todo), net.summary())


def usable(out: Path) -> list[dict]:
    by = {s["site"]: s for s in sites()}
    res = []
    for x in json.loads((out / "selection.json").read_text()):
        with np.load(out / "scl" / x["site"] / f"{x['item_id']}.npz") as z:
            w = z["scl"]
        clear, ok = pr.scene_clear(w, core(by[x["site"]], x["tile"]))
        res.append({**x, "clear_core": clear, "usable": bool(ok)})
    return res


def bands(out: Path) -> None:
    import stac
    from stage1 import pmap
    net = capped(out, "bands")
    by = {s["site"]: s for s in sites()}
    todo = [x for x in usable(out) if x["usable"]
            and not (out / "bands" / x["site"] / f"{x['item_id']}.npz").exists()]
    cache = {site: _items(out, site) for site in {x["site"] for x in todo}}

    def one(x):
        s = by[x["site"]]
        b4, b5 = once_more(stac.site_bands)(net, cache[x["site"]][x["item_id"]], s["lon"], s["lat"])
        (out / "bands" / x["site"]).mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out / "bands" / x["site"] / f"{x['item_id']}.npz", b4=b4, b5=b5)
        return 1
    done = sum(pmap(one, todo))
    print("band windows read:", done, "of", len(todo), net.summary())


# ------------------------------------------------------------------ 4. readings (offline)
def scene_values(w, c, b4, b5) -> dict:
    from refresh_lake_observations import signal_quality
    _, ok, value = pr.scene_reading(w, c, pr.ndci(b4, b5))
    q = signal_quality(w, c, b4, b5)
    return {"reading": float(value) if ok and np.isfinite(value) else None,
            "core_brightness": q["core_brightness"], "index_iqr": q["index_iqr"]}


def readings(out: Path) -> None:
    by = {s["site"]: s for s in sites()}
    rows = []
    for x in usable(out):
        s = by[x["site"]]
        r = {**x, "kind": s["kind"], "wb": s["wb"], "reading": None, "core_brightness": None, "index_iqr": None}
        f = out / "bands" / x["site"] / f"{x['item_id']}.npz"
        if x["usable"]:
            if not f.exists():
                raise SystemExit(f"bands missing: {f}")
            it = _items(out, x["site"])[x["item_id"]]
            with np.load(f) as z:
                b4 = pr.b4_to_20m(pr.reflectance(z["b4"], it["assets"]["red"]["raster:bands"][0]))
                b5 = pr.reflectance(z["b5"], it["assets"]["rededge1"]["raster:bands"][0])
            with np.load(out / "scl" / x["site"] / f"{x['item_id']}.npz") as z:
                w = z["scl"]
            r.update(scene_values(w, core(s, x["tile"]), b4, b5))
        rows.append(r)
    df = pd.DataFrame(rows).sort_values(["site", "scene_date", "item_id"]).reset_index(drop=True)
    df.to_parquet(out / "readings.parquet", index=False)
    h = sha256(out / "readings.parquet")
    (out / "readings.sha256").write_text(h + "\n")
    print("readings:", len(df), "scenes,", int(df["usable"].sum()), "usable,", int(df["reading"].notna().sum()),
          "with a reading; SHA-256", h)


# ------------------------------------------------------------------ 5. labels (after the readings hash)
def check_frozen(out: Path, readings_sha: str) -> None:
    if sha256(HERE / "lake_algae_weekly_candidate.py") != CANDIDATE_CODE_SHA:
        raise SystemExit("candidate code differs from the committed hash")
    if sha256(cand.PARAMS) != CANDIDATE_PARAMS_SHA:
        raise SystemExit("candidate parameters differ from the committed hash")
    if sha256(out / "readings.parquet") != readings_sha:
        raise SystemExit("readings.parquet differs from the committed hash")


def labels(out: Path, readings_sha: str) -> None:
    import chl_stage2
    import wqa_meta as w
    check_frozen(out, readings_sha)
    target = out / "labels.parquet"
    if target.exists():
        raise SystemExit("labels.parquet exists: the labels are fetched once")
    c = w.client(out / "ledger-labels.jsonl")
    c.max_requests = c.max_requests_total = CAPS["labels"][0]
    c.max_bytes = c.max_bytes_total = CAPS["labels"][1]
    frames = []
    for point, det in sorted({(s["wqa_point"], "7887" if s["kind"] == "chl" else "4824") for s in sites()}):
        skip = 0
        while True:
            u = w.url("/data/observation", pointNotation=point, determinand=det,
                      dateFrom=f"{YEARS[0]}-05-01", dateTo=f"{YEARS[-1]}-{END}", limit=w.CSV_LIMIT, skip=skip)
            body = csv_page(c, u)
            page = chl_stage2.parse_values(body.decode("utf-8", errors="replace"))
            frames.append(page)
            if len(page) < w.CSV_LIMIT:
                break
            skip += w.CSV_LIMIT
    df = pd.concat(frames, ignore_index=True).sort_values(["wqa_point", "determinand", "sample_time"])
    df.reset_index(drop=True).to_parquet(target, index=False)
    h = sha256(target)
    (out / "labels.sha256").write_text(h + "\n")
    print("labels fetched:", len(df), "rows; SHA-256", h, c.summary())


# ------------------------------------------------------------------ 6. score (offline, once)
def chl_label(result) -> float | None:
    """1.0 at 20 ug/l or more, 0.0 under, None when it cannot be told ('<x' with x over 20, or unreadable)."""
    v, how = cp.chl_value(result)
    if how == "dropped":
        return None
    if how == "censored":
        return 0.0 if 2 * v <= LABEL else None
    if how == "above":
        return 1.0 if v >= LABEL else None
    return float(v >= LABEL)


def chl_samples(lab: pd.DataFrame) -> pd.DataFrame:
    v = lab[lab["determinand"].astype(str).str.zfill(4) == "7887"].copy()
    if len(v) and set(v["unit"].dropna()) - {"MICROGRAM PER LITRE"}:
        raise SystemExit(f"unexpected unit: {sorted(set(v['unit'].dropna()))}")
    v["day"] = v["sample_time"].astype(str).str[:10]
    v = v[v["day"].str[5:7].isin([f"{m:02d}" for m in SEASON])]
    v = v.sort_values(["wqa_point", "sample_time"]).drop_duplicates(["wqa_point", "day"], keep="first")
    v["chl"] = v["result"].map(lambda r: cp.chl_value(r)[0])
    v["y"] = v["result"].map(chl_label)
    return v


def visual_samples(lab: pd.DataFrame) -> pd.DataFrame:
    v = lab[lab["determinand"].astype(str).str.zfill(4) == "4824"].copy()
    v["day"] = v["sample_time"].astype(str).str[:10]
    v = v[v["day"].str[5:7].isin([f"{m:02d}" for m in SEASON])]
    v = v.sort_values(["wqa_point", "sample_time"]).drop_duplicates(["wqa_point", "day"], keep="first")
    v["level"] = v["result"].map(lambda r: (pr.LEVELS.get(str(r).strip()) or (None,))[0])
    v["y"] = v["level"].map(lambda lv: None if lv is None else float(lv >= 2))
    return v


def pairs(samples: pd.DataFrame, scenes: pd.DataFrame, site_list: list[dict], params: dict) -> pd.DataFrame:
    by_point = {s["wqa_point"]: s for s in site_list}
    sc = {k: g.to_dict("records") for k, g in scenes.groupby("site")}
    rows = []
    for r in samples.itertuples(index=False):
        s = by_point.get(r.wqa_point)
        if s is None:
            continue
        day = date.fromisoformat(r.day)
        img = cand.week_image(sc.get(s["site"], []), day, params)
        rows.append({"site": s["site"], "wqa_point": r.wqa_point, "wb": s["wb"], "lake": s["lake"],
                     "lake_type": s["lake_type"], "day": r.day, "year": int(r.day[:4]), "y": r.y,
                     "chl": getattr(r, "chl", None), "image_date": img["scene_date"] if img else None,
                     "age_days": (day - date.fromisoformat(img["scene_date"])).days if img else None,
                     "reading": img["reading"] if img else None, "flag": cand.flag(img, params)})
    return pd.DataFrame(rows)


def measures(p: pd.DataFrame) -> dict:
    p = p[p["flag"].notna() & p["y"].notna()]
    f, y = p["flag"].astype(bool).to_numpy(), p["y"].astype(float).to_numpy()
    base = float(y.mean()) if len(y) else float("nan")
    prec = float(y[f].mean()) if f.any() else float("nan")
    sens = float(f[y == 1].mean()) if (y == 1).any() else float("nan")
    return {"pairs": int(len(p)), "water_bodies": int(p["wb"].nunique()), "flagged": int(f.sum()),
            "positive": int((y == 1).sum()), "base_rate": base, "precision": prec, "lift": prec - base,
            "sensitivity": sens}


def boot(p: pd.DataFrame, key: str = "lift") -> dict:
    p = p[p["flag"].notna() & p["y"].notna()]
    wbs = np.array(sorted(p["wb"].unique()))
    groups = {w: p[p["wb"] == w] for w in wbs}
    rng = np.random.default_rng(SEED)
    vals, skipped = [], 0
    for _ in range(N_BOOT):
        d = pd.concat([groups[w] for w in rng.choice(wbs, size=len(wbs), replace=True)])
        m = measures(d)
        if not m["flagged"]:
            skipped += 1
            continue
        vals.append(m[key])
    lo, hi = np.percentile(vals, [2.5, 97.5]) if vals else (float("nan"), float("nan"))
    return {"low": float(lo), "high": float(hi), "draws": len(vals), "skipped_no_flag": skipped}


def dev_rows() -> pd.DataFrame:
    d = json.loads(DEV.read_text())
    r = pd.DataFrame(d["sample_rows"])
    return r[r["paired_scene_read"] & r["x0"].notna() & ~r["flag0"].astype(bool)]


def transfer(p: pd.DataFrame, params: dict) -> dict:
    """Model A refitted without each water body (on the published #626 rows), its own 20 ug/l threshold applied to
    that water body's 2018-19 pairs."""
    dev = dev_rows()
    q = p[p["reading"].notna() & p["y"].notna()].copy()
    th = {}
    for wb in q["wb"].unique():
        tr = dev[dev["wb_id"] != wb]
        b, a = np.polyfit(tr["x0"].astype(float), tr["log_chl"].astype(float), 1)
        th[wb] = (np.log10(LABEL) - a) / b
    q["flag"] = [r >= th[w] for r, w in zip(q["reading"], q["wb"])]
    return {**measures(q), "interval": boot(q), "thresholds": {k: round(float(v), 4) for k, v in sorted(th.items())}}


def lake_history(p: pd.DataFrame) -> dict:
    dev = pd.DataFrame(json.loads(DEV.read_text())["sample_rows"])
    share = dev.dropna(subset=["chl"]).groupby("wqa_point")["chl"].apply(lambda c: float((c >= LABEL).mean()))
    q = p[p["reading"].notna() & p["y"].notna()].copy()
    q["flag"] = q["wqa_point"].map(lambda w: bool(share.get(w, 0) >= 0.5))
    return {**measures(q), "rule": "likely when at least half the point's 2021-26 samples reached 20 ug/l"}


def score(out: Path, readings_sha: str, labels_sha: str) -> None:
    check_frozen(out, readings_sha)
    if sha256(out / "labels.parquet") != labels_sha:
        raise SystemExit("labels.parquet differs from the committed hash")
    params = cand.load()
    scenes = pd.read_parquet(out / "readings.parquet")
    scenes = scenes.where(scenes.notna(), None)
    lab = pd.read_parquet(out / "labels.parquet")
    site_list = sites()
    chl_sites = [s for s in site_list if s["kind"] == "chl"]
    bw_sites = [s for s in site_list if s["kind"] == "bw"]
    cs = chl_samples(lab)
    prim = pairs(cs[cs["y"].notna()], scenes[scenes["kind"] == "chl"], chl_sites, params)
    scored = prim[prim["flag"].notna()]
    m = measures(prim)
    gate = {k: m[k] >= v for k, v in GATE.items()}
    res = {"protocol": "docs/LAKE-ALGAE-WEEKLY-2026-12.md", "readings_sha256": readings_sha, "labels_sha256": labels_sha,
           "candidate": {"code": CANDIDATE_CODE_SHA, "params": CANDIDATE_PARAMS_SHA,
                         "threshold_ndci": params["threshold_ndci"]},
           "samples": {"chl_rows": int(len(cs)), "chl_label_unknown": int(cs["y"].isna().sum()),
                       "chl_samples": int(len(prim)), "with_image": int(len(scored)),
                       "coverage": float(len(scored) / len(prim)) if len(prim) else None,
                       "by_year": {int(k): int(v) for k, v in prim.groupby("year").size().items()}},
           "primary": {**m, "lift_interval": boot(prim), "precision_interval": boot(prim, "precision"),
                       "sensitivity_interval": boot(prim, "sensitivity")},
           "gate": gate}
    lowo = {}
    for wb in sorted(scored["wb"].unique()):
        lowo[wb] = measures(prim[prim["wb"] != wb])["lift"]
    res["leave_one_water_body_out"] = lowo
    p = res["primary"]
    conds = {"lift": p["lift"] >= BARS["lift"] and p["lift_interval"]["low"] > 0,
             "precision": p["precision"] >= BARS["precision"],
             "sensitivity": p["sensitivity"] >= BARS["sensitivity"],
             "no_single_lake": all(v > 0 for v in lowo.values())}
    res["conditions"] = conds
    res["verdict"] = ("too few to judge" if not all(gate.values()) else "pass" if all(conds.values()) else "fail")
    res["transfer"] = transfer(prim, params)
    res["transfer_ok"] = res["transfer"]["lift"] >= BARS["transfer_lift"]
    # Description only.
    desc = {"lake_history": lake_history(prim)}
    sc = scored.dropna(subset=["chl"])
    if len(sc) > 2:
        from scipy.stats import spearmanr
        desc["spearman_reading_chl"] = float(spearmanr(sc["reading"], sc["chl"]).statistic)
    desc["by_year"] = {int(y): measures(g) for y, g in prim.groupby("year")}
    desc["by_lake_type"] = {str(t): measures(g) for t, g in prim.groupby(prim["lake_type"].fillna("unknown"))}
    a = prim["age_days"]
    desc["by_image_age"] = {"0-2": measures(prim[a <= 2]), "3-6": measures(prim[a >= 3])}
    desc["by_water_body"] = {wb: measures(g) for wb, g in prim.groupby("wb")}
    vs = visual_samples(lab)
    vis = pairs(vs[vs["y"].notna()], scenes[scenes["kind"] == "bw"], bw_sites, params)
    desc["visual_check"] = {**measures(vis), "samples": int(len(vis)),
                            "with_image": int(vis["flag"].notna().sum()) if len(vis) else 0,
                            "unknown_wording": int(vs["level"].isna().sum())}
    inc = PRIVATE / "lake-algae-incident" / "out" / "incidents.json"
    if inc.exists():
        recs = json.loads(inc.read_text())
        recs = recs if isinstance(recs, list) else recs.get("incidents", recs.get("records", []))
        n = [r for r in recs if isinstance(r, dict) and str(r.get("startOfIncident", r.get("start", "")))[:4] in ("2018", "2019")]
        desc["incidents_2018_19"] = len(n)
    res["description"] = desc
    res["pairs"] = prim.to_dict("records")
    SCORE_OUT.write_text(json.dumps(res, indent=1, default=lambda o: None if o is None else str(o)) + "\n")
    print(json.dumps({k: res[k] for k in ("verdict", "gate", "conditions", "transfer_ok")}),
          json.dumps({k: round(v, 3) if isinstance(v, float) else v for k, v in m.items()}))


# ------------------------------------------------------------------ 7. the Lab line: one season at the listed places
# docs/LAKE-ALGAE-WEEKLY-2026-12.md, "The Lab line". Not part of the test. The listed lake places on a WFD lake that
# passes the size cut; masks from #377's cache at a lake bathing water, otherwise #377's rule on this season's SCL.
LAB_SEASON = 2026
LAB_OUT = ROOT / "prototypes" / "research-lab" / "algae-weather" / "space.json"
SEASON_CAPS = {"season-items": (200, 300 * 1024**2), "season-scl": (8_000, 200 * 1024**2),
               "season-bands": (5_000, 2560 * 1024**2)}


def lab_places() -> list[dict]:
    doc = json.loads(LAKES_OUT.read_text())
    sat_sizes = json.loads((SAT / "sizes.json").read_text())
    out = []
    for p in doc["places"]:
        if not p["wfd_lake"]:
            continue
        bw = p["id"].removeprefix("bw-")
        cached = bw in sat_sizes and sat_sizes[bw]["in_test"]
        out.append({**p, "site": bw if cached else p["id"], "cached": cached})
    return out


def sundays(year: int = LAB_SEASON) -> list[date]:
    d = date(year, 5, 1)
    d += timedelta(days=(6 - d.weekday()) % 7)
    res = []
    while d <= date(year, 9, 30):
        res.append(d)
        d += timedelta(days=7)
    return res


def season_capped(out: Path, step: str):
    from net import Capped
    n, b = SEASON_CAPS[step]
    return Capped(ledger=out / f"ledger-{step}.jsonl", max_requests=n, max_bytes=b, max_requests_total=n,
                  max_bytes_total=b)


def season_items(out: Path) -> None:
    import stac
    from stage1 import ITEM_FIELDS, check_items
    net = season_capped(out, "season-items")
    lo = (sundays()[0] - timedelta(days=6)).isoformat()
    (out / "items").mkdir(parents=True, exist_ok=True)
    for p in lab_places():
        f = out / "items" / f"{p['site']}.json"
        if f.exists():
            continue
        if p["cached"]:
            its = [i for i in json.loads((SAT / "items" / f"{p['site']}.json").read_text())
                   if i["properties"]["datetime"][:4] == str(LAB_SEASON)]
        else:
            its = once_more(stac.search)(net, p["lon"], p["lat"], lo, f"{LAB_SEASON}-09-30", fields=ITEM_FIELDS)
            its = sorted({i["id"]: i for i in its}.values(), key=lambda i: (i["properties"]["datetime"], i["id"]))
        check_items(its)
        f.write_text(json.dumps(its))
    print("season items:", net.summary())


def _scl_path(out: Path, p: dict, item_id: str) -> Path:
    return (SAT if p["cached"] else out) / "scl" / p["site"] / f"{item_id}.npz"


def season_scl(out: Path) -> None:
    import stac
    from stage1 import pmap
    net = season_capped(out, "season-scl")
    todo = []
    for p in lab_places():
        for it in _items(out, p["site"]).values():
            if not _scl_path(out, p, it["id"]).exists():
                if p["cached"]:
                    raise SystemExit(f"{p['site']} {it['id']}: no cached SCL window")
                todo.append((p, it))

    def one(x):
        p, it = x
        w, centre = once_more(stac.site_scl)(net, it, p["lon"], p["lat"])
        f = _scl_path(out, p, it["id"])
        f.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(f, scl=w, centre=np.array(centre))
        return 1
    print("season SCL windows read:", sum(pmap(one, todo)), "of", len(todo), net.summary())


def season_geometry(out: Path, p: dict) -> dict[str, dict]:
    """Per tile: {"core", "passes"}. #377's cached cores at a lake bathing water; otherwise #377's rule
    (stage1.site_geometry) on this season's SCL stack."""
    if p["cached"]:
        sizes = json.loads((SAT / "sizes.json").read_text())[p["site"]]["tiles"]
        return {t: {"core": core({"cache": str(SAT), "site": p["site"]}, t), "passes": g["passes"]}
                for t, g in sizes.items()}
    from stage1 import site_geometry
    its = list(_items(out, p["site"]).values())
    scl_w = {}
    for it in its:
        with np.load(_scl_path(out, p, it["id"])) as z:
            scl_w[it["id"]] = (z["scl"], tuple(z["centre"]))
    return site_geometry(its, scl_w)


def season_scenes(out: Path, p: dict, geom: dict) -> list[dict]:
    rows = []
    for it in _items(out, p["site"]).values():
        t = it["properties"]["grid:code"]
        if t not in geom or not geom[t]["passes"]:
            continue
        with np.load(_scl_path(out, p, it["id"])) as z:
            w = z["scl"]
        clear, ok = pr.scene_clear(w, geom[t]["core"])
        rows.append({"item_id": it["id"], "tile": t, "scene_date": it["properties"]["datetime"][:10],
                     "clear_core": clear, "usable": bool(ok)})
    return rows


def _season_values(out: Path, p: dict, geom: dict, r: dict) -> dict:
    f = out / "bands" / p["site"] / f"{r['item_id']}.npz"
    if not f.exists():
        return {**r, "reading": None, "core_brightness": None, "index_iqr": None, "read": False}
    it = _items(out, p["site"])[r["item_id"]]
    with np.load(f) as z:
        b4 = pr.b4_to_20m(pr.reflectance(z["b4"], it["assets"]["red"]["raster:bands"][0]))
        b5 = pr.reflectance(z["b5"], it["assets"]["rededge1"]["raster:bands"][0])
    with np.load(_scl_path(out, p, r["item_id"])) as z:
        w = z["scl"]
    return {**r, **scene_values(w, geom[r["tile"]]["core"], b4, b5), "read": True}


def season_bands(out: Path) -> None:
    """Rounds: for each place and week, the newest usable scene not yet read, until the week has an unmarked reading
    or no usable scene is left. Only what the line can show is read."""
    import stac
    from stage1 import pmap
    net = season_capped(out, "season-bands")
    params = cand.load()
    places = lab_places()
    geoms = {p["site"]: season_geometry(out, p) for p in places}
    rounds = 0
    while True:
        todo = []
        for p in places:
            sc = [_season_values(out, p, geoms[p["site"]], r) for r in season_scenes(out, p, geoms[p["site"]])]
            for d in sundays():
                lo = d - timedelta(days=6)
                week = sorted((r for r in sc if r["usable"] and lo <= date.fromisoformat(r["scene_date"]) <= d),
                              key=lambda r: (r["scene_date"], r["clear_core"]), reverse=True)
                if cand.week_image([r for r in week if r["read"]], d, params) is not None:
                    continue
                nxt = next((r for r in week if not r["read"]), None)
                if nxt and (p, nxt["item_id"]) not in [(q, i) for q, i in todo]:
                    todo.append((p, nxt["item_id"]))
        todo = list({(p["site"], i): (p, i) for p, i in todo}.values())
        if not todo:
            break
        rounds += 1

        def one(x):
            p, item_id = x
            b4, b5 = once_more(stac.site_bands)(net, _items(out, p["site"])[item_id], p["lon"], p["lat"])
            (out / "bands" / p["site"]).mkdir(parents=True, exist_ok=True)
            np.savez_compressed(out / "bands" / p["site"] / f"{item_id}.npz", b4=b4, b5=b5)
            return 1
        print(f"round {rounds}: {sum(pmap(one, todo))} scenes", net.summary(), flush=True)
    print("season bands complete after", rounds, "rounds", net.summary())


def lab(out: Path) -> None:
    """prototypes/research-lab/algae-weather/space.json: each place's weekly line for the season, offline."""
    params = cand.load()
    score = json.loads(SCORE_OUT.read_text())
    places = []
    for p in lab_places():
        geom = season_geometry(out, p)
        if not any(g["passes"] for g in geom.values()):
            places.append({"id": p["id"], "name": p["name"], "lake": p["wfd_name"], "weeks": [],
                           "why": ("no reading here: the image rule reads open water within 300 m of the place's map point, "
                                  "and here too little of it lies a pixel clear of the shore")})
            continue
        sc = [_season_values(out, p, geom, r) for r in season_scenes(out, p, geom)]
        weeks = []
        for d in sundays():
            img = cand.week_image([r for r in sc if r["read"]], d, params)
            weeks.append({"week_to": d.isoformat(), "image": img["scene_date"] if img else None,
                          "likely": cand.flag(img, params),
                          "ndci": round(img["reading"], 3) if img else None})
        places.append({"id": p["id"], "name": p["name"], "lake": p["wfd_name"], "weeks": weeks})
    pm = score["primary"]
    deep = score["description"]["by_lake_type"]["deeper"]
    doc = {"schema": "swimsignal.lab-algae-space", "version": "1.0.0",
           "made": date.today().isoformat(), "season": LAB_SEASON,
           "protocol": "docs/LAKE-ALGAE-WEEKLY-2026-12.md",
           "candidate": {"code": CANDIDATE_CODE_SHA, "params": CANDIDATE_PARAMS_SHA,
                         "threshold_ndci": round(params["threshold_ndci"], 4), "label_ugl": params["label_ugl"]},
           "test": {"years": list(YEARS), "pairs": pm["pairs"], "water_bodies": pm["water_bodies"],
                    "flagged": pm["flagged"], "right": round(pm["precision"] * pm["flagged"]),
                    "positive": pm["positive"], "caught": round(pm["sensitivity"] * pm["positive"]),
                    "samples": score["samples"]["chl_samples"], "verdict": score["verdict"],
                    "flagged_broads": sum(1 for q in score["pairs"] if q["flag"] is True and "Broad" in q["lake"]),
                    "deep": {"positive": deep["positive"], "caught": round(deep["sensitivity"] * deep["positive"])}},
           "credit": "Contains modified Copernicus Sentinel data 2026, processed by SwimSignal",
           "places": places}
    LAB_OUT.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    n = sum(len(p["weeks"]) for p in places)
    print("lab line:", len(places), "places,", n, "weeks,", sum(w["likely"] is True for p in places for w in p["weeks"]),
          "likely,", sum(w["image"] is None for p in places for w in p["weeks"]), "with no clear image")


def main() -> None:
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "lakes":
        return lakes()
    if a[0] in ("season-items", "season-scl", "season-bands", "lab"):
        out = Path(a[1])
        out.mkdir(parents=True, exist_ok=True)
        fn = {"season-items": season_items, "season-scl": season_scl, "season-bands": season_bands, "lab": lab}[a[0]]
        return guarded(out, a[0], lambda: fn(out))
    out = Path(a[1])
    out.mkdir(parents=True, exist_ok=True)
    step = a[0]
    if step in ("dates", "items", "scl", "bands"):
        fn = {"dates": dates, "items": items, "scl": scl, "bands": bands}[step]
        return guarded(out, step, lambda: fn(out))
    if step == "readings":
        return guarded(out, step, lambda: readings(out))
    if step == "labels":
        return guarded(out, step, lambda: labels(out, a[2]))
    if step == "score":
        return guarded(out, step, lambda: score(out, a[2], a[3]))
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
