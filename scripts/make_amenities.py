"""Public toilets and car parks within 1 km of each forecast place and each bathing water: data/raw/amenities.json.

From OpenStreetMap, © OpenStreetMap contributors, read from Geofabrik's extracts (--pbf) or asked of an Overpass
server. The file is a database derived from OpenStreetMap, so it is under the Open Database Licence 1.0
(LICENSE-DATA.md), and says so in its own header. The build reads the file; it never asks for anything.

Run it once, and again when places are added or once a year, from the two extracts that cover every place and water
(this machine is banned from overpass-api.de, so never run it without --pbf here):

    curl -O https://download.geofabrik.de/europe/great-britain/great-britain-latest.osm.pbf
    curl -O https://download.geofabrik.de/europe/ireland-and-northern-ireland/ireland-and-northern-ireland-latest.osm.pbf
    # check each against the .md5 beside it, then, with pyosmium and numpy installed in a scratch venv:
    python -I scripts/make_amenities.py --site path/to/built/site --pbf great-britain-latest.osm.pbf \
        ireland-and-northern-ireland-latest.osm.pbf

pyosmium is not a project dependency: only this path imports it. Both files are read in one run, so a point near the
Irish border takes the nearer feature from either. Each file is read in three passes (read_extract), so no index of
every node's position is built. On 12 Dec 2026 the two files (2.2 GB and 0.4 GB) took 62 s on this Mac with a peak
of 648 MB: 1.6 million node positions read, 212,687 public toilets, car parks, bays and edges found, 9,057 of them
within 1 km of a point.

--site is a built copy of the site: the places from data/spots-lite.json and the waters from water/index.json, each
with its position. Without it the two files are read from swimsignal.co.uk. --out writes elsewhere (a scratch file
to compare before replacing the committed one).

Without --pbf it asks Overpass (OVERPASS_URL), BATCH points a query, PACE seconds apart; --raw keeps each answer so a
rerun goes on from where it stopped, and --access-only adds only the getting-in keys to the file as it stands. That
was the first cut (11 December 2026, 53 queries); overpass-api.de then banned this machine after 120 of 141 places
(DESIGN.md, "Coverage: places only, so far"). The extracts gave the whole file on 12 December.

What counts:
- amenity=toilets and amenity=parking, as a node, a way or a relation (a way's or relation's position is the
  middle of its bounding box, as Overpass's `out center` gives).
- access unset, yes, public or permissive only. private, no, customers, permit, residents and the rest are left out:
  a pub's toilet or a hotel's car park is not one a swimmer can use.
- Car parks: not parking=street_side, layby, lane, on_kerb, half_on_kerb, shoulder, garage_boxes or carports. A
  lay-by or a row of garages is not a car park (layby added 12 Dec 2026: 24 had been kept).
- Within REACH_M of the point, in a straight line to the mapped position; the nearest KEEP of each kind. Two of a kind
  within MERGE_M of each other count once (a car park drawn in parts, or the two sides of a toilet block).
- Places to go after a swim (DESIGN.md, "Pubs, ice cream, baths, parks and nature near a place", 17 Dec 2026): pubs
  (amenity=pub), ice cream (amenity=ice_cream or shop=ice_cream) and baths and saunas (amenity=public_bath or
  leisure=sauna), the nearest KEEP of each within REACH_M. Only access=private or no leaves one out: a pub is for its
  customers, and says so with access=customers more often than not.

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
import sys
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
NOT_A_CAR_PARK = {"street_side", "layby", "lane", "on_kerb", "half_on_kerb", "shoulder", "garage_boxes", "carports"}
TAGS = ("name", "fee", "wheelchair", "seasonal", "capacity:disabled", "opening_hours")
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
                   + ("" if access_only else
                      f'nwr[amenity~"^(pub|ice_cream|public_bath)$"](around:{REACH_M},{la:.5f},{lo:.5f});'
                      f'nwr[shop=ice_cream](around:{REACH_M},{la:.5f},{lo:.5f});'
                      f'nwr[leisure=sauna](around:{REACH_M},{la:.5f},{lo:.5f});')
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


VENUES = {("amenity", "pub"): "pub", ("amenity", "ice_cream"): "icecream", ("shop", "ice_cream"): "icecream",
          ("amenity", "public_bath"): "bath", ("leisure", "sauna"): "bath"}
CLOSED = {"private", "no"}


def tagged(t: dict) -> dict | None:
    """What a toilet, car park, disabled bay, tagged water's edge, pub, ice cream seller or bath carries, as {kind,
    what?, ...TAGS}, or None if it is not one this file keeps (the rules in the docstring). Overpass and the extracts
    both use it."""
    venue = next((v for (k, val), v in VENUES.items() if t.get(k) == val), None)
    if venue:
        if (t.get("access") or "").strip().lower() in CLOSED or not (t.get("name") or "").strip():
            return None   # a pub with no name on the map cannot be found from a list
        return {"kind": venue, **{k: " ".join(str(t[k]).split()) for k in TAGS if t.get(k)}}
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
    return {"kind": kind, **({"what": what} if what else {}), **{k: " ".join(str(t[k]).split()) for k in TAGS if t.get(k)}}


def placed(x: dict, lat: float, lon: float) -> dict:
    """A tagged item with its position, rounded to 5 places (about 1 m)."""
    return {"kind": x["kind"], "lat": round(lat, 5), "lon": round(lon, 5), **{k: v for k, v in x.items() if k != "kind"}}


def usable(el: dict) -> dict | None:
    """An Overpass element as {kind, lat, lon, ...TAGS}, or None if it is not a public toilet or car park."""
    x = tagged(el.get("tags") or {})
    if x is None:
        return None
    at = (el.get("lat"), el.get("lon")) if el["type"] == "node" else ((el.get("center") or {}).get("lat"),
                                                                     (el.get("center") or {}).get("lon"))
    return None if at[0] is None else placed(x, *at)


def grid(items: dict) -> dict:
    """Items by cell, a cell 0.02 degrees of latitude (2.2 km) by 0.04 of longitude (over 2 km south of 62 N), so
    the nine cells round a point hold everything within REACH_M of it."""
    cells: dict = {}
    for k, x in items.items():
        cells.setdefault((math.floor(x["lat"] * 50), math.floor(x["lon"] * 25)), {})[k] = x
    return cells


def around(at: tuple[float, float], cells: dict) -> dict:
    """The items in the nine cells round a point: a short list for nearest() to sort, with every one in reach."""
    la, lo = math.floor(at[0] * 50), math.floor(at[1] * 25)
    out: dict = {}
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            out.update(cells.get((la + i, lo + j), {}))
    return out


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
    return {"toilets": nearest(at, items, "toilets"), "parking": nearest(at, items, "parking"), **access(at, items),
            **{k: nearest(at, items, k) for k in ("pub", "icecream", "bath")}}


# What the first pass over an extract lets through (tagged() then decides). Edges need a wheelchair tag, checked there.
WANTED = (("amenity", "toilets"), ("amenity", "parking"), ("parking_space", "disabled"), ("natural", "beach"),
          ("leisure", "slipway"), ("leisure", "bathing_place"), ("leisure", "swimming_area"), *VENUES)


SPAN = 1 << 31   # node ids a pass of (c) asks for at once


def peak_mb() -> float:
    """This process's peak memory so far, in MB (Unix only; the extract path alone uses it)."""
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e6 if sys.platform == "darwin" else 1e3)


def in_reach(pts: list[tuple[float, float]], items: dict, reach: int = REACH_M) -> dict:
    """The items within reach of any of the points."""
    cells = grid({i: {"lat": la, "lon": lo} for i, (la, lo) in enumerate(pts)})
    return {k: x for k, x in items.items() if any(metres((x["lat"], x["lon"]), (p["lat"], p["lon"])) <= reach
                                                  for p in around((x["lat"], x["lon"]), cells).values())}


def read_extract(path: Path, pts: list[tuple[float, float]], log=print) -> tuple[dict, dict]:
    """(items within REACH_M of a point, facts about the file) from one OpenStreetMap extract (.osm.pbf).

    Three passes, so no index of every node's position is built: (a) the tagged nodes, ways and relations, keeping each
    way's node ids and each relation's member ids; (b) the member ways of those relations; (c) the positions of only
    the nodes those ways and relations use. A way's or relation's position is the middle of its bounding box (member
    nodes and member ways; member relations add nothing), as Overpass's `out center` gives. pyosmium and numpy are
    imported here only, so the build and CI never need them."""
    from array import array

    import numpy as np
    import osmium
    from osmium.osm import NODE, WAY

    started, items, ways, rels, refs = time.time(), {}, {}, {}, {}
    head = osmium.FileProcessor(str(path)).header
    data_to = head.get("osmosis_replication_timestamp") or head.get("timestamp") or ""
    for o in osmium.FileProcessor(str(path)).with_filter(osmium.filter.TagFilter(*WANTED)):
        x = tagged({t.k: t.v for t in o.tags})
        if x is None:
            continue
        kind = o.type_str()
        if kind == "n":
            if o.location.valid():
                items[f"n{o.id}"] = placed(x, o.location.lat, o.location.lon)
        elif kind == "w":
            ways[o.id] = x
            refs[o.id] = array("q", (n.ref for n in o.nodes))
        else:
            rels[o.id] = (x, array("q", (m.ref for m in o.members if m.type == "n")),
                          array("q", (m.ref for m in o.members if m.type == "w")))
    log(f"  (a) {len(items):,} nodes, {len(ways):,} ways, {len(rels):,} relations kept ({time.time() - started:.0f} s, "
        f"peak memory so far {peak_mb():,.0f} MB)")
    member = {w for _, _, ws in rels.values() for w in ws if w not in refs}
    if member:
        for w in osmium.FileProcessor(str(path), WAY).with_filter(osmium.filter.IdFilter(member)):
            refs[w.id] = array("q", (n.ref for n in w.nodes))
    log(f"  (b) {len(member):,} member ways read ({time.time() - started:.0f} s)")
    none = np.zeros(0, dtype=np.int64)
    need = np.unique(np.concatenate([np.frombuffer(a, dtype=np.int64) for a in refs.values()] +
                                    [np.frombuffer(n, dtype=np.int64) for _, n, _ in rels.values()] + [none]))
    ids, lat, lon = array("q"), array("d"), array("d")
    # pyosmium's IdFilter keeps a bitmap for each block of ids it is given: Britain's 1.3 million wanted nodes in one
    # filter took about 1.1 GB. A pass per SPAN of ids keeps it near a tenth of that, for a few seconds a pass.
    for lo in range(0, int(need.max()) + 1 if len(need) else 0, SPAN):
        part = need[(need >= lo) & (need < lo + SPAN)]
        if not len(part):
            continue
        for n in osmium.FileProcessor(str(path), NODE).with_filter(osmium.filter.IdFilter(part)):
            if n.location.valid():
                ids.append(n.id)
                lat.append(n.location.lat)
                lon.append(n.location.lon)
        del part
    order = np.argsort(np.frombuffer(ids, dtype=np.int64), kind="stable")
    at_id = np.frombuffer(ids, dtype=np.int64)[order]
    at_lat, at_lon = np.frombuffer(lat, dtype=np.float64)[order], np.frombuffer(lon, dtype=np.float64)[order]
    log(f"  (c) {len(at_id):,} node positions read of {len(need):,} wanted ({time.time() - started:.0f} s, "
        f"peak memory so far {peak_mb():,.0f} MB)")
    del need

    def box(nodes: list) -> tuple[float, float] | None:
        """The middle of the bounding box of the nodes found, or None if none of them is in the file."""
        want = np.concatenate([np.frombuffer(a, dtype=np.int64) for a in nodes] + [none])
        if not len(at_id) or not len(want):
            return None
        i = np.clip(np.searchsorted(at_id, want), 0, len(at_id) - 1)
        hit = i[at_id[i] == want]
        if not len(hit):
            return None
        la, lo = at_lat[hit], at_lon[hit]
        return (float(la.min()) + float(la.max())) / 2, (float(lo.min()) + float(lo.max())) / 2

    for k, x in ways.items():
        at = box([refs[k]])
        if at:
            items[f"w{k}"] = placed(x, *at)
    for k, (x, ns, ws) in rels.items():
        at = box([ns, *(refs[w] for w in ws if w in refs)])
        if at:
            items[f"r{k}"] = placed(x, *at)
    near = in_reach(pts, items)
    log(f"  {len(items):,} public toilets, car parks, bays and edges; {len(near):,} within {REACH_M} m of a point "
        f"({time.time() - started:.0f} s, peak memory so far {peak_mb():,.0f} MB)")
    return near, {"file": path.name, "data_to": data_to}


def from_extracts(paths: list[Path], pts: list[tuple[float, float]]) -> tuple[dict, str]:
    """Items within reach from each extract, and the source line. A point near a border takes the nearer item from
    either file; one in both (a car park on the line) counts once, as the first file has it."""
    items: dict = {}
    files = []
    for p in paths:
        print(f"{p.name}:", flush=True)
        got, facts = read_extract(p, pts, log=lambda s: print(s, flush=True))
        items = {**got, **items}
        files.append(facts)
    said = " and ".join(f"{f['file']} (data to {f['data_to']})" if f["data_to"] else f["file"] for f in files)
    return items, f"OpenStreetMap, from Geofabrik's extracts {said}"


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
    cells = grid(items)
    for group, pts in where.items():
        held = doc.setdefault(group, {})
        for k, at in sorted(pts.items()):
            held[k] = {**(held.get(k) or {"toilets": [], "parking": []}), **access(at, around(at, cells))}
    used = {i for g in where for v in doc[g].values() for kind in ("wc", "badge", "edge") for i, _ in v.get(kind) or []}
    # A getting-in item takes its fresh tags (an older cut kept no capacity:disabled); its kind and place are the same.
    doc["items"] = dict(sorted({**doc["items"], **{k: items[k] for k in used if k in items}}.items()))
    return doc


def add_access(spots: dict, waters: dict, items: dict, out: Path = OUT, source: str = "") -> None:
    doc = merge_access(json.loads(out.read_text()), {"spots": spots, "waters": waters}, items)
    doc["access_made_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    if source:
        doc["access_source"] = source
    out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
    for group in ("spots", "waters"):
        got = doc[group]
        print(f"{group}: getting in: {sum(1 for v in got.values() if v.get('wc'))} of {len(got)} with an accessible "
              f"toilet and {sum(1 for v in got.values() if v.get('badge'))} with disabled parking within {REACH_M} m, "
              f"{sum(1 for v in got.values() if v.get('edge'))} with a beach or slipway's wheelchair tag within {EDGE_M} m, "
              f"{sum(1 for v in got.values() if v.get('wc') or v.get('badge'))} with either")
    print(f"-> {out} ({out.stat().st_size / 1e3:.0f} kB)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", help="a built copy of the site, for the places' and waters' positions")
    ap.add_argument("--pbf", type=Path, nargs="+", metavar="FILE",
                    help="read OpenStreetMap extracts (Geofabrik's .osm.pbf) instead of asking Overpass; needs pyosmium")
    ap.add_argument("--raw", type=Path, help="a folder to keep Overpass's answers in, and to read them from on a rerun")
    ap.add_argument("--access-only", action="store_true",
                    help="add the getting-in keys to the file as it is, leaving its toilets and car parks alone")
    ap.add_argument("--out", type=Path, default=OUT, help="the file to write (and, with --access-only, to read)")
    args = ap.parse_args()
    spots, waters = points(args.site)
    if args.pbf:
        print(f"{len(spots)} places, {len(waters)} waters, from {len(args.pbf)} extract(s)", flush=True)
        items, source = from_extracts(args.pbf, [*spots.values(), *waters.values()])
    else:
        if args.raw:
            args.raw.mkdir(parents=True, exist_ok=True)
        every = list(spots.values()) + list(waters.values())
        batches = [every[i:i + BATCH] for i in range(0, len(every), BATCH)]
        print(f"{len(spots)} places, {len(waters)} waters: {len(batches)} queries, {PACE} s apart", flush=True)
        items, source = {}, "OpenStreetMap, through the Overpass API (" + OVERPASS + ")"
        for el in elements(batches, args.raw, args.access_only):
            x = usable(el)
            if x:
                items[f'{el["type"][0]}{el["id"]}'] = x
    if args.access_only:
        add_access(spots, waters, items, args.out, source)
        return
    cells = grid(items)
    near = {group: {k: found(at, around(at, cells)) for k, at in sorted(where.items())}
            for group, where in (("spots", spots), ("waters", waters))}
    used = {k for g in near.values() for v in g.values() for kind in v.values() for k, _ in kind}
    args.out.write_text(json.dumps({
        "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": source,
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
        print("  after a swim: " + ", ".join(f"{sum(1 for v in got.values() if v[k])} with {w} within {REACH_M} m"
                                              for k, w in (("pub", "a pub"), ("icecream", "ice cream"), ("bath", "a bath or sauna"))))
        print(f"  getting in: {sum(1 for v in got.values() if v['wc'])} with an accessible toilet and "
              f"{sum(1 for v in got.values() if v['badge'])} with disabled parking within {REACH_M} m, "
              f"{sum(1 for v in got.values() if v['edge'])} with a beach or slipway's wheelchair tag within {EDGE_M} m, "
              f"{sum(1 for v in got.values() if v['wc'] or v['badge'])} with either")
    print(f"-> {args.out} ({args.out.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
