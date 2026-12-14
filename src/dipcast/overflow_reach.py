"""Which spots with a page count each overflow that has a record page, overflow/<id>/.

The record pages (overflow_record.py) and the map's overflow tiles (scripts/build_site.py, write_overflow_tiles) both
read this, so the map names the same places as the record. It reads no page source, so the forecast half of the build
may use it: a page-only build reruns only the page half (tests/test_page_only.py).
"""
from __future__ import annotations

import re

OVERFLOW_PAGE = re.compile(r"[A-Z]{3}\d{5}")   # the annual returns' current ids: an id with a page, overflow/<id>/


def gather(upstream: dict[str, list[dict]], spots: dict[str, str]) -> dict[str, dict]:
    """{overflow id: {"row": its row from the first spot's upstream file, "spots": [{id, name, km, weight, travel_h,
    in_lake}, ...] nearest first}} for every overflow whose id can be a folder name. upstream: {spot id: rows};
    spots: {spot id: name}, the spots with a page."""
    out: dict[str, dict] = {}
    for sid, rows in upstream.items():
        if sid not in spots:
            continue
        for r in rows or []:
            oid = str(r.get("site_id") or "")
            if not OVERFLOW_PAGE.fullmatch(oid):
                continue
            river, lake = float(r.get("distance_km") or 0), float(r.get("lake_distance_km") or 0)
            o = out.setdefault(oid, {"row": r, "spots": []})
            o["spots"].append({"id": sid, "name": spots[sid], "km": river + lake, "in_lake": lake > 0 and river < 0.05,
                               "weight": r.get("weight"), "travel_h": r.get("travel_h")})
    for o in out.values():
        o["spots"].sort(key=lambda s: (s["km"], s["name"]))
    return out
