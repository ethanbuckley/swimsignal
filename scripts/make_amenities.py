"""Public toilets and car parks within 1 km of each forecast place and each bathing water: data/raw/amenities.json.

From OpenStreetMap, © OpenStreetMap contributors, through the Overpass API. The file is a database derived from
OpenStreetMap, so it is under the Open Database Licence 1.0 (LICENSE-DATA.md), and says so in its own header. The
build reads the file; it never asks Overpass (the public servers' policy discourages serving a site from them).

Run it once, and again when places are added or once a year:

    python scripts/make_amenities.py --site path/to/built/site

--site is a built copy of the site: the places from data/spots-lite.json and the waters from water/index.json, each
with its position. Without it the two files are read from swimsignal.co.uk.

Size (11 Dec 2026): 141 places and 906 waters, 1,047 points, asked BATCH at a time: 27 queries. PACE seconds between
queries (at least 10), and a query takes 5 to 30 s, so about 10 to 20 minutes. A busy server's 429 or 50x is retried
after 60, 120 and 240 s; then the run stops and writes nothing.

What counts:
- amenity=toilets and amenity=parking, as a node, a way or a relation (a way's or relation's middle is its position).
- access unset, yes, public or permissive only. private, no, customers, permit, residents and the rest are left out:
  a pub's toilet or a hotel's car park is not one a swimmer can use.
- Car parks: not parking=street_side, lane, on_kerb, half_on_kerb, shoulder, garage_boxes or carports. A lay-by or a
  row of garages is not a car park.
- Within REACH_M of the point, in a straight line to the mapped position; the nearest KEEP of each kind. Two of a kind
  within MERGE_M of each other count once (a car park drawn in parts, or the two sides of a toilet block).
"""

from __future__ import annotations

import argparse
import json
import math
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "raw" / "amenities.json"
OVERPASS = "https://overpass-api.de/api/interpreter"
LIVE = "https://swimsignal.co.uk/"
REACH_M, KEEP, MERGE_M = 1000, 3, 60
BATCH, PACE = 40, 12
OPEN = {"", "yes", "public", "permissive"}
NOT_A_CAR_PARK = {"street_side", "lane", "on_kerb", "half_on_kerb", "shoulder", "garage_boxes", "carports"}
TAGS = ("name", "fee", "wheelchair", "seasonal")
HEAD = {"User-Agent": "osm-amenities-extract/1.0"}


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12_742_000 * math.asin(math.sqrt(h))


def points(site: str | None) -> tuple[dict, dict]:
    """({spot id: (lat, lon)}, {water id: (lat, lon)}) from a built site, or the live one."""
    def read(rel: str):
        if site:
            return json.loads((Path(site) / rel).read_text())
        with urllib.request.urlopen(urllib.request.Request(LIVE + rel, headers=HEAD), timeout=60) as r:
            return json.load(r)
    spots = {s["id"]: (float(s["lat"]), float(s["lon"])) for s in read("data/spots-lite.json")["spots"]
             if s.get("lat") is not None and not s.get("unlisted")}
    waters = {w[1]: (float(w[3]), float(w[4])) for w in read("water/index.json")["waters"] if len(w) >= 5}
    return spots, waters


def query(batch: list[tuple[float, float]]) -> str:
    each = "".join(f'nwr[amenity~"^(toilets|parking)$"](around:{REACH_M},{la:.5f},{lo:.5f});' for la, lo in batch)
    return f"[out:json][timeout:180];({each});out center tags qt;"


def ask(q: str) -> list[dict]:
    data = urllib.parse.urlencode({"data": q}).encode()
    for wait in (60, 120, 240, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(OVERPASS, data=data, headers=HEAD), timeout=240) as r:
                return json.load(r)["elements"]
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or wait is None:
                raise
            print(f"  Overpass {e.code}: waiting {wait} s")
            time.sleep(wait)
    raise SystemExit("Overpass did not answer")


def usable(el: dict) -> dict | None:
    """The element as {kind, lat, lon, ...TAGS}, or None if it is not a public toilet or car park."""
    t = el.get("tags") or {}
    kind = t.get("amenity")
    if kind not in ("toilets", "parking") or (t.get("access") or "").strip().lower() not in OPEN:
        return None
    if kind == "parking" and (t.get("parking") or "").strip().lower() in NOT_A_CAR_PARK:
        return None
    at = (el.get("lat"), el.get("lon")) if el["type"] == "node" else ((el.get("center") or {}).get("lat"),
                                                                     (el.get("center") or {}).get("lon"))
    if at[0] is None:
        return None
    return {"kind": kind, "lat": round(at[0], 5), "lon": round(at[1], 5),
            **{k: " ".join(str(t[k]).split()) for k in TAGS if t.get(k)}}


def nearest(at: tuple[float, float], items: dict, kind: str) -> list[list]:
    """[[osm id, metres], ...]: the nearest KEEP of a kind within REACH_M, one per MERGE_M."""
    found = sorted((metres(at, (x["lat"], x["lon"])), k) for k, x in items.items() if x["kind"] == kind)
    out: list[list] = []
    for m, k in found:
        if m > REACH_M or len(out) == KEEP:
            break
        if any(metres((items[k]["lat"], items[k]["lon"]), (items[o]["lat"], items[o]["lon"])) < MERGE_M for o, _ in out):
            continue
        out.append([k, int(round(m))])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", help="a built copy of the site, for the places' and waters' positions")
    args = ap.parse_args()
    spots, waters = points(args.site)
    every = list(spots.values()) + list(waters.values())
    batches = [every[i:i + BATCH] for i in range(0, len(every), BATCH)]
    print(f"{len(spots)} places, {len(waters)} waters: {len(batches)} queries, {PACE} s apart")
    items: dict[str, dict] = {}
    for i, b in enumerate(batches):
        if i:
            time.sleep(PACE)
        for el in ask(query(b)):
            x = usable(el)
            if x:
                items[f'{el["type"][0]}{el["id"]}'] = x
        print(f"  {i + 1}/{len(batches)}: {len(items)} toilets and car parks so far")
    near = {group: {k: {"toilets": nearest(at, items, "toilets"), "parking": nearest(at, items, "parking")}
                    for k, at in sorted(where.items())} for group, where in (("spots", spots), ("waters", waters))}
    used = {k for g in near.values() for v in g.values() for kind in v.values() for k, _ in kind}
    OUT.write_text(json.dumps({
        "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": "OpenStreetMap, through the Overpass API (" + OVERPASS + ")",
        "licence": "Open Database Licence 1.0 (https://opendatacommons.org/licenses/odbl/1-0/)",
        "credit": "© OpenStreetMap contributors",
        "note": "A database derived from OpenStreetMap, © OpenStreetMap contributors, made available under the Open "
                "Database Licence 1.0. If you use, share or adapt it, credit OpenStreetMap's contributors, keep this "
                "licence with it, and offer any database you make from it under the ODbL too. See LICENSE-DATA.md.",
        "reach_m": REACH_M,
        "items": {k: items[k] for k in sorted(used)},
        **near,
    }, ensure_ascii=False, separators=(",", ":")) + "\n")
    for group, got in near.items():
        print(f"{group}: {sum(1 for v in got.values() if v['toilets'] or v['parking'])} of {len(got)} with a toilet or "
              f"car park within {REACH_M} m ({sum(1 for v in got.values() if v['toilets'])} toilets, "
              f"{sum(1 for v in got.values() if v['parking'])} car parks)")
    print(f"-> {OUT.relative_to(REPO)} ({OUT.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
