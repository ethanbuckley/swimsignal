"""Public toilets and car parks within 1 km of each forecast place and each bathing water: data/raw/amenities.json.

From OpenStreetMap, © OpenStreetMap contributors, through the Overpass API. The file is a database derived from
OpenStreetMap, so it is under the Open Database Licence 1.0 (LICENSE-DATA.md), and says so in its own header. The
build reads the file; it never asks Overpass (the public servers' policy discourages serving a site from them).

Run it once, and again when places are added or once a year:

    python scripts/make_amenities.py --site path/to/built/site --raw path/to/scratch/overpass

--access-only adds the getting-in keys below to the file as it stands and leaves its toilets and car parks alone. Its
query asks for toilets with a wheelchair tag and car parks with capacity:disabled, not every one, so it is lighter.
On 11 December 2026 the getting-in keys were added for the first 120 places only: overpass-api.de then refused this
machine (DESIGN.md, "Coverage: places only, so far"). Finish with --access-only and OVERPASS_URL set to another
Overpass server.

--site is a built copy of the site: the places from data/spots-lite.json and the waters from water/index.json, each
with its position. Without it the two files are read from swimsignal.co.uk.

Size (11 Dec 2026): 141 places and 906 waters, 1,047 points, asked BATCH at a time: 53 queries (four kinds of thing
per point since the getting-in keys; 40 points a query timed out). PACE seconds between queries (at least 10), and a
query takes 20 to 60 s, so about 30 to 60 minutes. A busy server's 429 or 50x, or a timeout, is retried after 60, 120
and 240 s; then the run stops and writes nothing. --raw keeps each answer, so a rerun goes on from where it stopped.

What counts:
- amenity=toilets and amenity=parking, as a node, a way or a relation (a way's or relation's middle is its position).
- access unset, yes, public or permissive only. private, no, customers, permit, residents and the rest are left out:
  a pub's toilet or a hotel's car park is not one a swimmer can use.
- Car parks: not parking=street_side, lane, on_kerb, half_on_kerb, shoulder, garage_boxes or carports. A lay-by or a
  row of garages is not a car park.
- Within REACH_M of the point, in a straight line to the mapped position; the nearest KEEP of each kind. Two of a kind
  within MERGE_M of each other count once (a car park drawn in parts, or the two sides of a toilet block).

What counts for getting in (DESIGN.md, "Accessible toilets and disabled parking from OpenStreetMap"), each kept apart
from the nearest three, since the nearest accessible toilet is often not one of them:
- `wc`: the nearest public toilet mapped wheelchair=yes or designated, within REACH_M.
- `badge`: the nearest disabled parking within REACH_M: a public car park with capacity:disabled above 0 (or yes), or
  a disabled bay (parking_space=disabled) not mapped private.
- `edge`: up to KEEP beaches, slipways, bathing places and swimming areas within EDGE_M that carry a wheelchair tag
  (yes, limited or no), as mapped. One with no tag is left out: a missing tag says nothing either way.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "raw" / "amenities.json"
OVERPASS = os.environ.get("OVERPASS_URL", "https://overpass-api.de/api/interpreter")   # another server, or a local one
LIVE = "https://swimsignal.co.uk/"
REACH_M, KEEP, MERGE_M, EDGE_M = 1000, 3, 60, 500
BATCH, PACE = 20, 12
OPEN = {"", "yes", "public", "permissive"}
NOT_A_CAR_PARK = {"street_side", "lane", "on_kerb", "half_on_kerb", "shoulder", "garage_boxes", "carports"}
TAGS = ("name", "fee", "wheelchair", "seasonal", "capacity:disabled")
EDGE = {"beach": ("natural", "beach"), "slipway": ("leisure", "slipway"), "bathing place": ("leisure", "bathing_place"),
        "swimming area": ("leisure", "swimming_area")}
WC = {"yes", "designated"}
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


def query(batch: list[tuple[float, float]], access_only: bool = False) -> str:
    """The Overpass query for a batch of points. access_only asks only for what the getting-in keys use: toilets with
    a wheelchair tag and car parks with capacity:disabled, not every toilet and car park (most of the answer)."""
    first = ('nwr[amenity=toilets][wheelchair](around:{r},{la:.5f},{lo:.5f});'
             'nwr[amenity=parking]["capacity:disabled"](around:{r},{la:.5f},{lo:.5f});' if access_only else
             'nwr[amenity~"^(toilets|parking)$"](around:{r},{la:.5f},{lo:.5f});')
    each = "".join(first.format(r=REACH_M, la=la, lo=lo) +
                   f'nwr[parking_space=disabled](around:{REACH_M},{la:.5f},{lo:.5f});'
                   f'nwr[natural=beach][wheelchair](around:{EDGE_M},{la:.5f},{lo:.5f});'
                   f'nwr[leisure~"^(slipway|bathing_place|swimming_area)$"][wheelchair](around:{EDGE_M},{la:.5f},{lo:.5f});'
                   for la, lo in batch)
    return f"[out:json][timeout:240];({each});out center tags qt;"


def spaces(x: dict) -> int | bool:
    """Disabled spaces a car park's capacity:disabled says it has: a count, True for "yes", else 0."""
    v = str(x.get("capacity:disabled") or "").strip().lower()
    return True if v == "yes" else int(v) if v.isdigit() else 0


def ask(q: str) -> list[dict]:
    data = urllib.parse.urlencode({"data": q}).encode()
    for wait in (60, 120, 240, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(OVERPASS, data=data, headers=HEAD), timeout=300) as r:
                return json.load(r)["elements"]
        except urllib.error.HTTPError as e:
            if e.code not in (429, 502, 503, 504) or wait is None:
                raise
            print(f"  Overpass {e.code}: waiting {wait} s", flush=True)
            time.sleep(wait)
        except TimeoutError:
            if wait is None:
                raise
            print(f"  Overpass timed out: waiting {wait} s", flush=True)
            time.sleep(wait)
    raise SystemExit("Overpass did not answer")


def usable(el: dict) -> dict | None:
    """The element as {kind, lat, lon, ...TAGS}, or None if it is not a public toilet or car park."""
    t = el.get("tags") or {}
    kind, what = t.get("amenity"), None
    if kind not in ("toilets", "parking"):
        kind = "bay" if t.get("parking_space") == "disabled" else None
    if kind is None and t.get("wheelchair"):
        what = next((w for w, (k, v) in EDGE.items() if t.get(k) == v), None)
        kind = "edge" if what else None
    if kind is None or (t.get("access") or "").strip().lower() not in OPEN:
        return None
    if kind == "parking" and (t.get("parking") or "").strip().lower() in NOT_A_CAR_PARK:
        return None
    at = (el.get("lat"), el.get("lon")) if el["type"] == "node" else ((el.get("center") or {}).get("lat"),
                                                                     (el.get("center") or {}).get("lon"))
    if at[0] is None:
        return None
    return {"kind": kind, "lat": round(at[0], 5), "lon": round(at[1], 5), **({"what": what} if what else {}),
            **{k: " ".join(str(t[k]).split()) for k in TAGS if t.get(k)}}


def nearest(at: tuple[float, float], items: dict, kind: str | tuple, keep: int = KEEP, reach: int = REACH_M,
            which=None) -> list[list]:
    """[[osm id, metres], ...]: the nearest `keep` of a kind (or kinds), passing `which`, within `reach`, one per
    MERGE_M."""
    kinds = (kind,) if isinstance(kind, str) else kind
    found = sorted((metres(at, (x["lat"], x["lon"])), k) for k, x in items.items()
                   if x["kind"] in kinds and (which is None or which(x)))
    out: list[list] = []
    for m, k in found:
        if m > reach or len(out) == keep:
            break
        if any(metres((items[k]["lat"], items[k]["lon"]), (items[o]["lat"], items[o]["lon"])) < MERGE_M for o, _ in out):
            continue
        out.append([k, int(round(m))])
    return out


def access(at: tuple[float, float], items: dict) -> dict:
    """A point's getting-in keys: wc, badge and edge, each [[osm id, metres], ...]."""
    return {"wc": nearest(at, items, "toilets", 1, which=lambda x: x.get("wheelchair") in WC),
            "badge": nearest(at, items, ("parking", "bay"), 1, which=lambda x: x["kind"] == "bay" or bool(spaces(x))),
            "edge": nearest(at, items, "edge", reach=EDGE_M)}


def found(at: tuple[float, float], items: dict) -> dict:
    """A point's whole entry: the nearest toilets and car parks, then the getting-in keys."""
    return {"toilets": nearest(at, items, "toilets"), "parking": nearest(at, items, "parking"), **access(at, items)}


def elements(batches: list, raw: Path | None, access_only: bool = False) -> list[dict]:
    """Every element Overpass returns for the batches. With --raw, each batch's answer is kept there (b000.json and so
    on) and a folder that already holds answers is read instead of asking again, so a run that stopped can go on. A
    whole query's answer holds an access-only one's, so either may be read for --access-only."""
    out: list[dict] = []
    asked = 0
    for i, b in enumerate(batches):
        f = raw / f"b{i:03d}.json" if raw else None
        if f and f.exists():
            out += json.loads(f.read_text())
            continue
        if asked:
            time.sleep(PACE)
        got = ask(query(b, access_only))
        asked += 1
        if f:
            f.write_text(json.dumps(got))
        out += got
        print(f"  {i + 1}/{len(batches)}: {len(got)} elements", flush=True)
    return out


def merge_access(doc: dict, where: dict[str, dict], items: dict) -> dict:
    """The file with each point's getting-in keys set from items; its toilets and car parks as they were."""
    for group, pts in where.items():
        held = doc.setdefault(group, {})
        for k, at in sorted(pts.items()):
            held[k] = {**(held.get(k) or {"toilets": [], "parking": []}), **access(at, items)}
    used = {i for g in where for v in doc[g].values() for kind in ("wc", "badge", "edge") for i, _ in v.get(kind) or []}
    # A getting-in item takes its fresh tags (an older cut kept no capacity:disabled); its kind and place are the same.
    doc["items"] = dict(sorted({**doc["items"], **{k: items[k] for k in used if k in items}}.items()))
    return doc


def add_access(spots: dict, waters: dict, items: dict) -> None:
    doc = merge_access(json.loads(OUT.read_text()), {"spots": spots, "waters": waters}, items)
    doc["access_made_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
    for group in ("spots", "waters"):
        got = doc[group]
        print(f"{group}: getting in: {sum(1 for v in got.values() if v.get('wc'))} of {len(got)} with an accessible "
              f"toilet and {sum(1 for v in got.values() if v.get('badge'))} with disabled parking within {REACH_M} m, "
              f"{sum(1 for v in got.values() if v.get('edge'))} with a beach or slipway's wheelchair tag within {EDGE_M} m, "
              f"{sum(1 for v in got.values() if v.get('wc') or v.get('badge'))} with either")
    print(f"-> {OUT.relative_to(REPO)} ({OUT.stat().st_size / 1e3:.0f} kB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", help="a built copy of the site, for the places' and waters' positions")
    ap.add_argument("--raw", type=Path, help="a folder to keep Overpass's answers in, and to read them from on a rerun")
    ap.add_argument("--access-only", action="store_true",
                    help="add the getting-in keys to the file as it is, leaving its toilets and car parks alone")
    args = ap.parse_args()
    if args.raw:
        args.raw.mkdir(parents=True, exist_ok=True)
    spots, waters = points(args.site)
    every = list(spots.values()) + list(waters.values())
    batches = [every[i:i + BATCH] for i in range(0, len(every), BATCH)]
    print(f"{len(spots)} places, {len(waters)} waters: {len(batches)} queries, {PACE} s apart", flush=True)
    items: dict[str, dict] = {}
    for el in elements(batches, args.raw, args.access_only):
        x = usable(el)
        if x:
            items[f'{el["type"][0]}{el["id"]}'] = x
    if args.access_only:
        add_access(spots, waters, items)
        return
    near = {group: {k: found(at, items) for k, at in sorted(where.items())}
            for group, where in (("spots", spots), ("waters", waters))}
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
        print(f"  getting in: {sum(1 for v in got.values() if v['wc'])} with an accessible toilet and "
              f"{sum(1 for v in got.values() if v['badge'])} with disabled parking within {REACH_M} m, "
              f"{sum(1 for v in got.values() if v['edge'])} with a beach or slipway's wheelchair tag within {EDGE_M} m")
    print(f"-> {OUT.relative_to(REPO)} ({OUT.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
