"""Sea life recorded off each English and Welsh coastal bathing water: data/raw/sea_life.json.

Whales, dolphins and porpoises, seals, basking shark, ocean sunfish, turtles and jellyfish (with Portuguese man o' war
and by-the-wind sailor) recorded within RADIUS_KM since FIRST_YEAR, from NBN Atlas records under CC0, CC BY or the
Open Government Licence (docs/WILDLIFE-SOURCES-2026-12.md). Kept for each species: the number of records, the years
it was recorded in, the latest month, and in how many different years it was recorded in each calendar month. No
position is kept.

Unlike make_wildlife.py, records the NBN Atlas has generalised (its `sensitive` field) are counted here: the Atlas
blurs every seal, whale and dolphin record to a 10 km square, so leaving them out would leave nothing. They are used
only at that blurred precision or coarser: a record counts when the centre of its square is within RADIUS_KM, and the
page says "within about 25 km", never where. No generalised record is moved back.

    python -I scripts/make_sea_life.py [--out PATH] [--only id,id]

About 1 to 3 requests a water, PACE seconds apart. A failed water is left out, never written as having nothing.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import make_wildlife as mw  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "raw" / "sea_life.json"
COASTAL = REPO / "data" / "raw" / "coastal_catalogue.json"
RADIUS_KM = 25.0
MAX_UNCERTAINTY_M = 10000       # a 10 km square's records (7,071 m) fit; a 20 km one does not
YEARS = 10                      # the latest ten years, this one included
FIELDS = "species,vernacularName,year,month,license,dataResourceUid,dataResourceName,dataProviderName,family,classs"

# The kinds shown, in order, and what puts a record in each.
KINDS = [
    ("cetaceans", "Whales, dolphins and porpoises", lambda r: r.get("family") in mw.CETACEANS),
    ("seals", "Seals", lambda r: r.get("family") == "Phocidae"),
    ("big_fish", "Basking shark, sunfish and turtles",
     lambda r: r.get("species") in ("Cetorhinus maximus", "Mola mola") or r.get("family") in ("Cheloniidae", "Dermochelyidae")),
    ("jellyfish", "Jellyfish and their relatives",
     lambda r: r.get("classs") == "Scyphozoa" or r.get("species") in ("Physalia physalis", "Velella velella")),
]
TAXA = ("family:(" + " OR ".join(sorted(mw.CETACEANS | {"Phocidae", "Cheloniidae", "Dermochelyidae"})) + ")"
        ' OR class:Scyphozoa OR species:("Cetorhinus maximus" OR "Mola mola" OR "Physalia physalis" OR "Velella velella")')


def kind_of(r: dict) -> str | None:
    for k, _, test in KINDS:
        if test(r):
            return k
    return None


def filters(first: int, last: int) -> list[str]:
    return [" OR ".join(f"license:{x}" for x in mw.LICENCES), "occurrenceStatus:PRESENT", f"year:[{first} TO {last}]",
            f"coordinateUncertaintyInMeters:[0 TO {MAX_UNCERTAINTY_M}]", "species:[* TO *]", TAXA]


def records(lat: float, lon: float, first: int, last: int) -> tuple[list[dict], bool]:
    out: list[dict] = []
    base = {"q": "*:*", "fq": filters(first, last), "lat": lat, "lon": lon, "radius": RADIUS_KM, "sort": "id",
            "dir": "asc", "fl": FIELDS, "facet": "off"}
    total = None
    for page in range(mw.SERVED // mw.PAGE):
        d = mw.get_json(mw.NBN, {**base, "pageSize": mw.PAGE, "startIndex": page * mw.PAGE})
        total = int(d.get("totalRecords") or 0)
        got = d.get("occurrences") or []
        out += got
        mw.time.sleep(mw.PACE)
        if len(got) < mw.PAGE:
            break
    return out, len(out) < (total or 0)


def summarise(recs: list[dict]) -> tuple[dict, dict]:
    by: dict[str, dict] = {}
    datasets: dict[str, list] = {}
    used: dict[str, int] = defaultdict(int)
    for r in recs:
        sp, y, k = (r.get("species") or "").strip(), r.get("year"), kind_of(r)
        if not sp or k is None or not isinstance(y, int) or r.get("license") not in mw.LICENCES or mw.withheld(sp):
            continue
        m = int(r["month"]) if str(r.get("month") or "").isdigit() and 1 <= int(r["month"]) <= 12 else None
        x = by.setdefault(sp, {"name": (r.get("vernacularName") or "").strip(), "k": k, "n": 0, "years": set(),
                               "my": defaultdict(set), "last": ""})
        x["n"] += 1
        x["years"].add(y)
        if m:
            x["my"][m].add(y)
        x["last"] = max(x["last"], f"{y:04d}-{m:02d}" if m else f"{y:04d}")
        if not x["name"] and r.get("vernacularName"):
            x["name"] = r["vernacularName"].strip()
        uid = r.get("dataResourceUid")
        if uid:
            datasets.setdefault(uid, [r.get("dataResourceName") or uid, r.get("dataProviderName") or "", r["license"]])
            used[uid] += 1
    rows = [[sp, x["name"], x["k"], x["n"], len(x["years"]), x["last"],
             "".join(str(min(9, len(x["my"].get(m, ())))) for m in range(1, 13))] for sp, x in by.items()]
    rows.sort(key=lambda s: ([k for k, _, _ in KINDS].index(s[2]), -s[4], -s[3], s[0]))
    return ({"species": rows, "datasets": sorted(([u, n] for u, n in used.items()), key=lambda x: -x[1])},
            {u: datasets[u] for u in used})


def waters() -> list[tuple[str, float, float]]:
    """(id, lat, lon) for every English and Welsh bathing water the coastal catalogue calls coast or estuary."""
    pts = json.loads(mw.POINTS.read_text())
    kinds = coastal_kinds()
    out = []
    for nation in ("england", "wales"):
        for k, (la, lo) in (pts.get(nation) or {}).items():
            if kinds.get(k) in ("coast", "estuary"):
                out.append((k, float(la), float(lo)))
    return out


def coastal_kinds() -> dict[str, str]:
    """{water id: "coast" or "estuary"} from the EA's catalogue and NRW's list, as the build keeps them."""
    out = {}
    for f, key in ((COASTAL, "items"), (REPO / "data" / "raw" / "wales_bathing_waters.json", "site_items")):
        for item in json.loads(f.read_text()).get(key) or []:
            types = {t.rsplit("/", 1)[-1] for t in item.get("type") or []}
            kind = "coast" if "CoastalBathingWater" in types else "estuary" if "TransitionalBathingWater" in types else ""
            if kind and item.get("eubwidNotation"):
                out[item["eubwidNotation"]] = kind
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--only", default="")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    only = {x for x in a.only.split(",") if x}
    last = datetime.now(UTC).year
    first = last - YEARS + 1
    doc = {"waters": {}, "datasets": {}}
    if a.resume and a.out.exists():
        doc = json.loads(a.out.read_text())
    todo = [w for w in waters() if (not only or w[0] in only) and not (a.resume and w[0] in doc["waters"])]
    print(f"{len(todo)} waters to read", file=sys.stderr)
    failed = []
    for i, (wid, lat, lon) in enumerate(todo, 1):
        try:
            recs, capped = records(lat, lon, first, last)
            got, ds = summarise(recs)
        except Exception as e:  # noqa: BLE001  (one water failing leaves it out)
            print(f"{wid}: failed, left out ({e})", file=sys.stderr)
            failed.append(wid)
            continue
        got.update({"capped": capped, "fetched": datetime.now(UTC).strftime("%Y-%m-%d")})
        doc["waters"][wid] = got
        doc["datasets"].update(ds)
        print(f"[{i}/{len(todo)}] {wid}: {len(recs)} records, {len(got['species'])} species", file=sys.stderr)
        if i % 20 == 0:
            write(a.out, doc, first, last)
    write(a.out, doc, first, last)
    print(f"done; {len(failed)} failed: {','.join(failed)}", file=sys.stderr)
    return 0 if not failed else 1


def write(path: Path, doc: dict, first: int, last: int) -> None:
    doc.update({"made_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "rule": "sea-life-v1",
                "nbn": {"source": mw.NBN, "licences": list(mw.LICENCES), "radius_km": RADIUS_KM,
                        "max_uncertainty_m": MAX_UNCERTAINTY_M, "first_year": first, "last_year": last,
                        "generalised": "counted at the Atlas's own precision; no position kept"},
                "kinds": [[k, label] for k, label, _ in KINDS],
                "row_fields": ["sci", "name", "kind", "records", "years", "last", "months"]})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n")


if __name__ == "__main__":
    sys.exit(main())
