"""SAT-OBSERVATORY stage 1: what each free catalogue holds over the pilot lakes, and how late (docs/SAT-OBSERVATORY-2026-12.md).

    python scripts/sat_observatory/catalogue.py search --out "$OUT"     # metadata only, network
    python scripts/sat_observatory/catalogue.py summary --out "$OUT"    # offline

Writes $OUT/items/<source>.json (compacted STAC items) and $OUT/catalogue.json (per source and outline: days seen,
delays). Every request goes through net.Capped with the ledger $OUT/ledger.jsonl.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

PILOT = {"GB31229321": "Coniston Water", "GB31228965": "Derwent Water",
         "GB31247007": "Windermere (north basin)", "GB31247008": "Windermere (south basin)"}
START, END = "2025-12-01", "2026-11-30"          # A1-A2: the 12 months
RECENT = ("2026-09-16", "2026-12-15")             # A3: delays measured here

EARTH_SEARCH = "https://earth-search.aws.element84.com/v1/search"
PC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
CDSE = "https://stac.dataspace.copernicus.eu/v1/search"
USGS = "https://landsatlook.usgs.gov/stac-server/search"

# source -> (endpoint, collection, extra query, keep assets)
SOURCES = {
    "s2": (EARTH_SEARCH, "sentinel-2-c1-l2a", None, True),
    "landsat": (PC, "landsat-c2-l2", {"platform": {"in": ["landsat-8", "landsat-9"]}}, True),
    "s1": (PC, "sentinel-1-rtc", None, False),
    "olci": (PC, "sentinel-3-olci-wfr-l2-netcdf", None, False),
    "slstr": (PC, "sentinel-3-slstr-lst-l2-netcdf", None, False),
    "modis": (PC, "modis-11A1-061", None, True),
}
# Recent-window only: the catalogue each product comes from, to compare "first anywhere" with "first free here".
SOURCE_RECENT = {
    "cdse_olci": (CDSE, "sentinel-3-olci-2-wfr-nrt", None, False),
    "usgs_landsat_st": (USGS, "landsat-c2l2-st", None, False),
}


def outlines_ll():
    import geopandas as gpd
    import shapely
    g = gpd.read_parquet(REPO / "data" / "processed" / "lakes.parquet")
    g = g[g.wb_id.isin(PILOT)].copy()
    g["geometry"] = shapely.make_valid(g.geometry.values)
    return g.set_index("wb_id").to_crs(4326).geometry


def search_box(polys) -> list[float]:
    b = polys.total_bounds
    return [round(float(b[0]) - 0.02, 3), round(float(b[1]) - 0.02, 3),
            round(float(b[2]) + 0.02, 3), round(float(b[3]) + 0.02, 3)]


def compact(item: dict, keep_assets: bool) -> dict:
    p = item.get("properties", {})
    out = {"id": item["id"], "datetime": p.get("datetime") or p.get("start_datetime"),
           "created": p.get("created"), "updated": p.get("updated"), "published": p.get("published"),
           "geometry": item.get("geometry"),
           "props": {k: v for k, v in p.items() if k in {
               "eo:cloud_cover", "platform", "constellation", "sat:orbit_state", "sat:relative_orbit",
               "proj:epsg", "proj:code", "proj:transform", "proj:shape", "s3:product_type", "s3:processing_timeliness",
               "product:timeliness", "product:timeliness_category", "landsat:collection_category",
               "landsat:wrs_path", "landsat:wrs_row", "s2:mgrs_tile", "grid:code", "modis:tile-id",
               "modis:horizontal-tile", "modis:vertical-tile", "processing:datetime", "end_datetime"}}}
    if keep_assets:
        out["assets"] = {k: {"href": v.get("href"), "proj:transform": v.get("proj:transform")}
                         for k, v in item.get("assets", {}).items()}
    return out


def search(net, endpoint: str, collection: str, box: list[float], start: str, end: str, query=None,
           keep_assets: bool = True, limit: int = 200) -> list[dict]:
    body = {"collections": [collection], "bbox": box, "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
            "limit": limit}
    if query:
        body["query"] = query
    if not keep_assets:
        body["fields"] = {"exclude": ["assets", "links"]}
    out, url, method = [], endpoint, "POST"
    for _ in range(200):
        d = net.post_json(url, body) if method == "POST" else net.get_json(url)
        feats = d.get("features", [])
        out += [compact(x, keep_assets) for x in feats]
        nxt = next((x for x in d.get("links", []) if x.get("rel") == "next"), None)
        if nxt is None or not feats:
            break
        url, method = nxt["href"], nxt.get("method", "GET").upper()
        if method == "POST":
            body = {**body, **nxt.get("body", {})} if nxt.get("merge") else nxt.get("body", body)
    return list({x["id"]: x for x in out}.values())


# --- pure pieces (tested) --------------------------------------------------------------------------------------------

def parse_t(s: str | None) -> datetime | None:
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    if "." in s:                                   # trim fractional seconds past microseconds
        head, frac = s.split(".", 1)
        tz = ""
        for sep in ("+", "-"):
            if sep in frac:
                frac, tz = frac.split(sep, 1)
                tz = sep + tz
                break
        s = f"{head}.{frac[:6]}{tz}"
    t = datetime.fromisoformat(s)
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def delay_hours(item: dict) -> float | None:
    """Catalogue time (created, else published) minus sensing time, hours."""
    t0 = parse_t(item.get("datetime"))
    t1 = parse_t(item.get("created") or item.get("published"))
    if t0 is None or t1 is None:
        return None
    return (t1 - t0).total_seconds() / 3600.0


def holds(item: dict, outline) -> bool:
    from shapely.geometry import shape
    g = item.get("geometry")
    return bool(g) and shape(g).buffer(0).contains(outline)


def pct(xs: list[float]) -> dict:
    a = np.asarray([x for x in xs if x is not None and np.isfinite(x)], float)
    if not len(a):
        return {"n": 0}
    return {"n": int(len(a)), "median_h": round(float(np.median(a)), 1), "p10_h": round(float(np.percentile(a, 10)), 1),
            "p90_h": round(float(np.percentile(a, 90)), 1), "min_h": round(float(a.min()), 1),
            "max_h": round(float(a.max()), 1)}


def days_seen(items: list[dict], outline, start: str = START, end: str = END) -> set[str]:
    """Acquisition dates (UTC) on which a catalogued footprint contains the whole outline."""
    return {x["datetime"][:10] for x in items if start <= x["datetime"][:10] <= end and holds(x, outline)}


def days_partial(items: list[dict], outline, start: str = START, end: str = END) -> set[str]:
    """Acquisition dates on which footprints only cross part of the outline: no footprint that day contains it.

    A footprint is the catalogue's polygon, not a pixel check. Touching the outline at one point is not crossing it."""
    from shapely.geometry import shape
    part = set()
    for x in items:
        d = (x.get("datetime") or "")[:10]
        g = x.get("geometry")
        if start <= d <= end and g:
            f = shape(g).buffer(0)
            if not f.contains(outline) and f.intersection(outline).area > 0:
                part.add(d)
    return part - days_seen(items, outline, start, end)


def summarise(items_by_source: dict[str, list[dict]], polys) -> dict:
    out = {}
    for src, items in items_by_source.items():
        rec = {"items": len(items)}
        recent = [x for x in items if RECENT[0] <= (x["datetime"] or "")[:10] <= RECENT[1]]
        rec["delay_recent"] = pct([delay_hours(x) for x in recent])
        if src not in SOURCE_RECENT:
            rec["days_seen"] = {PILOT[wb]: len(days_seen(items, polys[wb])) for wb in PILOT}
        out[src] = rec
    return out


# --- stages ----------------------------------------------------------------------------------------------------------

def cmd_search(out: Path) -> None:
    from satnet import Capped
    polys = outlines_ll()
    box = search_box(polys)
    net = Capped(out / "ledger.jsonl", max_requests=3000, max_bytes=200 * 1024**2)
    (out / "items").mkdir(parents=True, exist_ok=True)
    for name, (ep, coll, q, keep) in SOURCES.items():
        f = out / "items" / f"{name}.json"
        if f.exists():
            continue
        items = search(net, ep, coll, box, START, RECENT[1], q, keep)
        f.write_text(json.dumps(items))
        print(name, len(items), net.requests, round(net.bytes / 1e6, 1), "MB", flush=True)
    for name, (ep, coll, q, keep) in SOURCE_RECENT.items():
        f = out / "items" / f"{name}.json"
        if f.exists():
            continue
        try:
            items = search(net, ep, coll, box, *RECENT, q, keep)
        except Exception as e:  # a catalogue that refuses is a finding, recorded, not retried
            items = []
            (out / "items" / f"{name}.error.txt").write_text(f"{type(e).__name__}: {e}\n")
        f.write_text(json.dumps(items))
        print(name, len(items), net.requests, round(net.bytes / 1e6, 1), "MB", flush=True)
    print(json.dumps({"box": box, "requests": net.requests, "bytes": net.bytes}))


def cmd_summary(out: Path) -> None:
    polys = outlines_ll()
    data = {p.stem: json.loads(p.read_text()) for p in sorted((out / "items").glob("*.json"))}
    res = summarise(data, polys)
    (out / "catalogue.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


def main(argv: list[str]) -> None:
    a = argparse.ArgumentParser()
    a.add_argument("stage", choices=["search", "summary"])
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args(argv)
    ns.out.mkdir(parents=True, exist_ok=True)
    {"search": cmd_search, "summary": cmd_summary}[ns.stage](ns.out)


if __name__ == "__main__":
    main(sys.argv[1:])
