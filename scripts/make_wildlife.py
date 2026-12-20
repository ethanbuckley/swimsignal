"""Wildlife recorded near each place and bathing water: data/raw/wildlife.json.

Two sources, each read with small requests and kept as a summary, never as records or points:

1. NBN Atlas occurrence records (records-ws.nbnatlas.org), only those under CC0, CC BY or the Open Government Licence.
   Records under CC BY-NC are never requested: the NBN Atlas's guidance on non-commercial use counts showing them on a
   third-party aggregation site as commercial use, even when the site is free (docs/WILDLIFE-SOURCES-2026-12.md).
   A record is kept only when all of these hold:
   - its location is within RADIUS_KM of the point (the Atlas's own radius search) and known to MAX_UNCERTAINTY_M or
     better, so it lies in a square no more than 2 km across;
   - it was made in FIRST_YEAR or later and says the species was present (occurrenceStatus PRESENT);
   - it is named to species;
   - the Atlas has not marked it sensitive (generalised or withheld). Sensitive records are left out, never shown at
     their blurred place and never moved back;
   - the species is not on WITHHELD: birds on Schedule 1 of the Wildlife and Countryside Act 1981 (protected from
     disturbance at the nest) and a few species whose places are kept quiet to prevent harm. They are counted, not
     named.
   What is kept for each species: its names, group, habitat, the number of records, the years it was recorded in,
   the latest month, and in how many different years it was recorded in each calendar month. The records' squares
   are kept only as about 2 km cells with counts by group and year, for the sheet's small map; never a point.

2. Environment Agency fish surveys (the Ecology and Fish Data API, environment.data.gov.uk/ecology, Open Government
   Licence v3.0), England only: the fish counted at up to FISH_SITES survey sites within FISH_KM, with each survey's date.
   A survey counts the fish caught on one day by one method; a species not caught is not proof it is absent.

    python -I scripts/make_wildlife.py                    # every place in spots*.csv and every English or Welsh bathing water
    python -I scripts/make_wildlife.py --only sepa-125079,bw-uke4100-08901 --out /tmp/w.json
    python -I scripts/make_wildlife.py --resume           # keep places already in the output file

Requests: about 1 to 30 NBN pages a place (1,000 records a page, as the Atlas asks, with only the fields used; the
search serves no record past the 5,000th, so a busy place is read in year slices) and 1 to 4 EA requests a place, one at a time with PACE seconds between them. A failed place is left out of the file, never
written as having nothing. No key, account or payment.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "raw" / "wildlife.json"
POINTS = REPO / "data" / "raw" / "bathing_water_points.json"
SPOT_FILES = ("spots.csv", "spots-osm.csv", "spots-scotland.csv")

NBN = "https://records-ws.nbnatlas.org/occurrences/search"
EA = "https://environment.data.gov.uk/ecology/api/v1"
HEAD = {"User-Agent": "swimsignal-wildlife-extract/1.0 (+https://swimsignal.co.uk/)"}
PACE = 0.4                      # seconds between requests from one run
RADIUS_KM = 2.0
MAX_UNCERTAINTY_M = 1415        # a 2 km square's centre is 1,414.2 m from its corner
FIRST_YEAR = 2000
PAGE = 1000                     # the NBN Atlas asks for no more than 1,000 a page
MAX_PAGES = 5                   # pages in one year slice: the search serves 5,000 records at most
LICENCES = ("CC0", "CC-BY", "OGL")
FIELDS = ("species,vernacularName,speciesGroup,year,month,license,dataResourceUid,dataResourceName,"
          "dataProviderName,decimalLatitude,decimalLongitude,identificationVerificationStatus,order,classs,phylum,family")
FISH_KM = 1.0
FISH_SITES = 3
FISH_SURVEYS = 3
CELL_KM = 2.0

# Display groups from the NBN Atlas's species groups, most specific first. A record has several (["Animals", "Birds"]).
GROUPS = [
    ("birds", "Birds", ("Birds",)),
    ("mammals", "Mammals", ("Mammals",)),
    ("fish", "Fish", ("Fishes", "Bony Fish (Actinopterygii)", "Cartilagenous fish (Chondrichthyes)")),
    ("herps", "Amphibians and reptiles", ("Amphibians", "Reptiles")),
    ("insects", "Insects", ("Insects",)),
    ("inverts", "Other invertebrates", ("Molluscs", "Crustaceans", "SpidersAndAllies", "Worms", "Myriapods", "Arthropods",
                                        "Cnidaria", "Echinoderms", "Sponges", "Bryozoans", "Annelids")),
    ("flowers", "Flowering plants", ("FloweringPlants",)),
    ("plants", "Ferns, mosses and other plants", ("FernsAndAllies", "Bryophytes", "ClubmossesAndFirmosses",
                                                  "GymnospermsAndGinkgo", "Plants")),
    ("fungi", "Fungi and lichens", ("Fungi", "Lichens")),
    ("algae", "Algae and seaweeds", ("Algae",)),
]
GROUP_KEYS = [g[0] for g in GROUPS]
KEEP_PER_GROUP = 10             # species named per group; every group's full count is kept
KEEP_WATER = 25                 # and up to this many more that live in the water
# Life in the water, for "Beneath the surface": every fish, amphibians, and insects whose young live in water (mayflies,
# stoneflies, caddisflies, dragonflies and damselflies, alderflies); and molluscs and crustaceans the NBN Atlas's taxon
# habitats call freshwater or marine. Plants are left out: the habitat tag does not tell a water plant from a bog plant.
WATER_ORDERS = {"Ephemeroptera", "Plecoptera", "Trichoptera", "Odonata", "Megaloptera"}
WATER_CLASSES = {"Amphibia", "Actinopterygii", "Petromyzonti", "Elasmobranchii", "Cephalaspidomorphi"}
WATER_PHYLA_BY_HABITAT = {"Mollusca", "Arthropoda", "Cnidaria", "Echinodermata", "Annelida", "Porifera"}

# Named nowhere on the site (counted only). Birds on Schedule 1 of the Wildlife and Countryside Act 1981 (Parts I and
# II, as amended, Great Britain), protected from disturbance at the nest, as SwimSignal read the schedule (a bird missing
# here is a bird missed, so the list errs towards leaving out); a few other rare breeding birds; and species whose places
# are kept quiet because naming them invites harm (freshwater pearl mussel: illegal pearl fishing). Scientific names as the NBN Atlas
# gives them; a species is matched on its first two words.
WITHHELD = {
    # Schedule 1, Part I
    "Recurvirostra avosetta", "Merops apiaster", "Botaurus stellaris", "Ixobrychus minutus", "Luscinia svecica",
    "Fringilla montifringilla", "Emberiza cirlus", "Calcarius lapponicus", "Plectrophenax nivalis", "Pernis apivorus",
    "Tetrao urogallus", "Pyrrhocorax pyrrhocorax", "Crex crex", "Porzana porzana", "Loxia curvirostra",
    "Loxia scotica", "Loxia pytyopsittacus", "Loxia leucoptera", "Burhinus oedicnemus", "Gavia immer", "Gavia arctica",
    "Gavia stellata", "Gavia adamsii", "Charadrius morinellus", "Clangula hyemalis", "Aquila chrysaetos",
    "Haliaeetus albicilla", "Falco rusticolus", "Turdus pilaris", "Regulus ignicapilla", "Spatula querquedula",
    "Anas querquedula", "Limosa limosa", "Accipiter gentilis", "Astur gentilis", "Podiceps nigricollis",
    "Podiceps auritus", "Tringa nebularia", "Hydrocoloeus minutus", "Larus minutus", "Ichthyaetus melanocephalus",
    "Larus melanocephalus", "Circus aeruginosus", "Circus cyaneus", "Circus pygargus", "Ardea purpurea",
    "Falco subbuteo", "Upupa epops", "Alcedo atthis", "Milvus milvus", "Falco columbarius", "Oriolus oriolus",
    "Pandion haliaetus", "Tyto alba", "Bubo scandiacus", "Falco peregrinus", "Hydrobates leucorhous",
    "Oceanodroma leucorhoa", "Phalaropus lobatus", "Charadrius alexandrinus", "Charadrius dubius",
    "Coturnix coturnix", "Phoenicurus ochruros", "Turdus iliacus", "Carpodacus erythrinus", "Calidris pugnax",
    "Philomachus pugnax", "Tringa ochropus", "Calidris maritima", "Tringa glareola", "Aythya marila",
    "Melanitta nigra", "Melanitta fusca", "Serinus serinus", "Eremophila alpestris", "Lanius collurio",
    "Platalea leucorodia", "Chlidonias niger", "Sternula albifrons", "Sterna albifrons", "Sterna dougallii",
    "Cygnus columbianus", "Cygnus cygnus", "Panurus biarmicus", "Lophophanes cristatus", "Parus cristatus",
    "Certhia brachydactyla", "Cettia cetti", "Curruca undata", "Sylvia undata", "Acrocephalus palustris",
    "Locustella luscinioides", "Numenius phaeopus", "Lullula arborea", "Jynx torquilla", "Aquila clanga",
    "Calidris temminckii",
    # Schedule 1, Part II (goldeneye, pintail; greylag goose only in parts of Scotland, so not here)
    "Bucephala clangula", "Anas acuta",
    # Other rare breeding birds kept quiet as a precaution
    "Otis tarda", "Grus grus", "Nycticorax nycticorax",
    # Others kept quiet
    "Margaritifera margaritifera",
    # White-clawed crayfish: endangered, and crayfish plague reaches its waters on wet kit and boats
    "Austropotamobius pallipes",
}
# Kinds of wildlife a swimmer might look for, counted over every kept species (not only those named), for finding a
# place by what has been recorded there (Release 3): [species, records, latest "YYYY-MM"]. Matched on the record's
# class, order, family or species. Kingfisher is on Schedule 1, so it is not here.
CETACEANS = {"Phocoenidae", "Delphinidae", "Balaenopteridae", "Ziphiidae", "Physeteridae", "Monodontidae", "Kogiidae",
             "Balaenidae"}
EXPERIENCE = {
    "dragonflies": lambda x: x["order"] == "Odonata",
    "amphibians": lambda x: x["cls"] == "Amphibia",
    "fish": lambda x: x["g"] == "fish",
    "wildflowers": lambda x: x["g"] == "flowers",
    "otter": lambda x: x["sci"] == "Lutra lutra",
    "water_vole": lambda x: x["sci"] == "Arvicola amphibius",
    "beaver": lambda x: x["sci"] == "Castor fiber",
    "seals": lambda x: x["family"] == "Phocidae",
    "cetaceans": lambda x: x["family"] in CETACEANS,
}
BAND = 5                        # the map's years, in bands of this many (2000 to 2004, ...)


def get_json(url: str, params: dict | None = None, tries: int = 4) -> object:
    q = "" if not params else "?" + urllib.parse.urlencode(params, doseq=True)
    wait = 5.0
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url + q, headers=HEAD), timeout=120) as r:
                return json.load(r)
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            if i == tries - 1:
                raise
            print(f"  retry in {wait:.0f} s after {e}", file=sys.stderr)
            time.sleep(wait)
            wait *= 2
    raise RuntimeError("unreachable")


def group_of(groups: list[str] | None) -> str | None:
    have = set(groups or [])
    for key, _, names in GROUPS:
        if have.intersection(names):
            return key
    return None


def withheld(species: str) -> bool:
    return " ".join(species.split()[:2]) in WITHHELD


def cell_of(lat: float, lon: float, lat0: float, lon0: float) -> tuple[int, int]:
    """An about-2 km cell on a grid anchored at the place, so the place sits at the middle of cell (0, 0)."""
    dy = (lat - lat0) * 111.32
    dx = (lon - lon0) * 111.32 * math.cos(math.radians(lat0))
    return (math.floor(dx / CELL_KM + 0.5), math.floor(dy / CELL_KM + 0.5))


def _filters() -> list[str]:
    return [" OR ".join(f"license:{x}" for x in LICENCES), "occurrenceStatus:PRESENT",
          f"year:[{FIRST_YEAR} TO {datetime.now(UTC).year}]", f"coordinateUncertaintyInMeters:[0 TO {MAX_UNCERTAINTY_M}]",
          "-sensitive:[* TO *]", "species:[* TO *]"]


def habitats(lat: float, lon: float) -> dict[str, str]:
    """{species: "f", "m" or "fm"}: the species the NBN Atlas's taxon habitats call freshwater or marine, among the
    place's kept records. One facet request a habitat."""
    out: dict[str, str] = defaultdict(str)
    for hab in ("freshwater", "marine"):
        d = get_json(NBN, {"q": "*:*", "fq": _filters() + [f"habitatsTaxon:{hab}"], "lat": lat, "lon": lon,
                           "radius": RADIUS_KM, "pageSize": 0, "facets": "species", "flimit": -1})
        time.sleep(PACE)
        for fr in d.get("facetResults") or []:
            for x in fr.get("fieldResult") or []:
                if x.get("label"):
                    out[x["label"]] += hab[0]
    return dict(out)


# The search serves no records past startIndex 5,000 (checked 20 Dec 2026: a London point with 22,295 matching records
# returned 1,000 a page up to startIndex 4,000 and none at 5,000). So a place with more is read in year slices.
SERVED = 5000


def _slice(lat: float, lon: float, y0: int, y1: int, fq: list[str]) -> tuple[list[dict], bool]:
    """Records made in years y0..y1. Splits the years while a slice holds more than the search will serve; a single
    year that still holds more is read as far as served and reported as capped."""
    q = {"q": "*:*", "fq": fq[:2] + [f"year:[{y0} TO {y1}]"] + fq[3:], "lat": lat, "lon": lon, "radius": RADIUS_KM,
         "sort": "id", "dir": "asc", "fl": FIELDS, "facet": "off"}
    d = get_json(NBN, {**q, "pageSize": 0})
    time.sleep(PACE)
    total = int(d.get("totalRecords") or 0)
    if total > SERVED and y1 > y0:
        mid = (y0 + y1) // 2
        a, ca = _slice(lat, lon, y0, mid, fq)
        b, cb = _slice(lat, lon, mid + 1, y1, fq)
        return a + b, ca or cb
    out: list[dict] = []
    for page in range(min(MAX_PAGES, math.ceil(min(total, SERVED) / PAGE))):
        got = get_json(NBN, {**q, "pageSize": PAGE, "startIndex": page * PAGE}).get("occurrences") or []
        out += got
        time.sleep(PACE)
        if len(got) < PAGE:
            break
    return out, len(out) < total


def nbn_records(lat: float, lon: float) -> tuple[list[dict], bool]:
    """Every kept record within RADIUS_KM, and whether any were left unread."""
    return _slice(lat, lon, FIRST_YEAR, datetime.now(UTC).year, _filters())


def summarise(records: list[dict], lat0: float, lon0: float, capped: bool,
              hab: dict[str, str] | None = None) -> tuple[dict, dict]:
    """The place's summary and the datasets it used ({uid: [name, provider, licence]})."""
    by: dict[str, dict] = {}
    cells: dict[tuple[int, int], Counter] = defaultdict(Counter)
    datasets: dict[str, list] = {}
    used: Counter = Counter()
    hidden: set[str] = set()
    licences: Counter = Counter()
    for r in records:
        sp = (r.get("species") or "").strip()
        g = group_of(r.get("speciesGroups") or r.get("speciesGroup"))
        y = r.get("year")
        if not sp or g is None or not isinstance(y, int):
            continue
        if withheld(sp):
            hidden.add(sp)
            continue
        lic = r.get("license")
        if lic not in LICENCES:          # never trust the filter alone
            continue
        m = int(r["month"]) if str(r.get("month") or "").isdigit() and 1 <= int(r["month"]) <= 12 else None
        x = by.setdefault(sp, {"sci": sp, "name": (r.get("vernacularName") or "").strip(), "g": g, "n": 0, "years": set(),
                               "my": defaultdict(set), "last": "", "ok": 0, "order": r.get("order") or "",
                                               "cls": r.get("classs") or "", "phylum": r.get("phylum") or "",
                                               "family": r.get("family") or ""})
        x["n"] += 1
        x["years"].add(y)
        if m:
            x["my"][m].add(y)
        stamp = f"{y:04d}-{m:02d}" if m else f"{y:04d}"
        x["last"] = max(x["last"], stamp)
        if str(r.get("identificationVerificationStatus") or "").startswith("Accepted"):
            x["ok"] += 1
        if not x["name"] and r.get("vernacularName"):
            x["name"] = r["vernacularName"].strip()
        uid = r.get("dataResourceUid")
        if uid:
            datasets.setdefault(uid, [r.get("dataResourceName") or uid, r.get("dataProviderName") or "", lic])
            used[uid] += 1
        licences[lic] += 1
        la, lo = r.get("decimalLatitude"), r.get("decimalLongitude")
        if isinstance(la, (int, float)) and isinstance(lo, (int, float)):
            cells[cell_of(la, lo, lat0, lon0)][(GROUP_KEYS.index(g), y - (y - FIRST_YEAR) % BAND)] += 1
    rows = []
    for x in by.values():
        months = "".join(str(min(9, len(x["my"].get(m, ())))) for m in range(1, 13))
        h = (hab or {}).get(x["sci"], "")
        water = x["g"] == "fish" or x["cls"] in WATER_CLASSES or x["order"] in WATER_ORDERS or (
            x["g"] == "inverts" and x["phylum"] in WATER_PHYLA_BY_HABITAT and bool(h))
        rows.append([x["sci"], x["name"], x["g"], x["n"], len(x["years"]), min(x["years"]), x["last"], months,
                     1 if x["ok"] else 0, h, 1 if water else 0])
    rows.sort(key=lambda s: (-s[4], -s[3], s[0]))
    counts = Counter(s[2] for s in rows)
    kept, seen, wet = [], Counter(), 0
    for s in rows:          # the most-recorded in each group, and life in the water
        if seen[s[2]] < KEEP_PER_GROUP:
            kept.append(s)
        elif s[10] and wet < KEEP_WATER:
            kept.append(s)
            wet += 1
        seen[s[2]] += 1
    years = sorted({s[5] for s in rows} | {int(s[6][:4]) for s in rows})
    # How many species were recorded in each calendar month in at least one year: over every species, not only those
    # named, so "N species recorded here in December" is true of the whole list.
    by_month = [sum(1 for x in by.values() if x["my"].get(m)) for m in range(1, 13)]
    seen_for: dict[str, list] = {}
    for k, test in EXPERIENCE.items():
        xs = [x for x in by.values() if test(x)]
        if xs:
            seen_for[k] = [len(xs), sum(x["n"] for x in xs), max(x["last"] for x in xs)]
    summary = {
        "n": sum(s[3] for s in rows),
        "n_species": len(rows),
        "groups": {g: counts[g] for g in GROUP_KEYS if counts[g]},
        "first": years[0] if years else None,
        "last": max((s[6] for s in rows), default=None),
        "species": kept,
        "withheld": len(hidden),
        "by_month": by_month,
        "experience": seen_for,
        "capped": capped,
        "licences": dict(licences),
        "datasets": [[u, n] for u, n in used.most_common()],
        "cells": [[cx, cy, [[g, y, n] for (g, y), n in sorted(c.items())]] for (cx, cy), c in sorted(cells.items())],
    }
    return summary, {u: datasets[u] for u in used}


def fish_near(lat: float, lon: float) -> list[dict]:
    sites = get_json(f"{EA}/sites", {"lat": lat, "long": lon, "distance_km": FISH_KM, "take": 200})
    time.sleep(PACE)
    fish = [s for s in sites or [] if str(s.get("type", "")).endswith("FishFreshwaterSite")]
    for s in fish:
        s["m"] = round(_metres(lat, lon, float(s["lat"]), float(s["long"])))
    out = []
    for s in sorted(fish, key=lambda s: s["m"]):
        obs = get_json(f"{EA}/observations", {"site_id": s["site_id"], "type_id":
                       "http://environment.data.gov.uk/ecology/def/fish/FreshwaterFishSpeciesObservation", "take": 5000})
        time.sleep(PACE)
        surveys: dict[str, dict[str, int]] = defaultdict(dict)
        for o in obs or []:
            if o.get("property_label") != "Total Count":
                continue
            n = o.get("simple_result")
            name = (o.get("ultimate_feature_of_interest_label") or "").strip()
            if not name or not isinstance(n, (int, float)) or n < 0:
                continue
            day = str(o.get("date") or "")[:10]
            surveys[o.get("survey_id") or day + name][name] = int(n)
            surveys[o.get("survey_id") or day + name]["\0day"] = day
        rows = []
        for sid, got in surveys.items():
            day = got.pop("\0day")
            if got:
                rows.append({"date": day, "survey": str(sid).rsplit("/", 1)[-1],
                             "fish": sorted(([k, v] for k, v in got.items()), key=lambda kv: (-kv[1], kv[0]))})
        rows.sort(key=lambda r: r["date"], reverse=True)
        if rows:
            out.append({"site": s.get("label") or "", "id": s.get("local_id"), "m": s["m"], "surveys": len(rows),
                        "first": rows[-1]["date"], "recent": rows[:FISH_SURVEYS]})
        if len(out) >= FISH_SITES:
            break
    return out


def _metres(a: float, b: float, c: float, d: float) -> float:
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def places() -> list[tuple[str, str, float, float, bool]]:
    """(group, id, lat, lon, england) for every place and every English or Welsh bathing water."""
    out = []
    for f in SPOT_FILES:
        with (REPO / f).open(newline="") as fh:
            for r in csv.DictReader(fh):
                scot = f == "spots-scotland.csv" or (r.get("area") or "") == "Scotland"
                out.append(("spots", r["id"], float(r["lat"]), float(r["lon"]), not scot))
    pts = json.loads(POINTS.read_text())
    for nation in ("england", "wales"):
        for k, (la, lo) in (pts.get(nation) or {}).items():
            out.append(("waters", k, float(la), float(lo), nation == "england"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--only", default="", help="comma-separated ids")
    ap.add_argument("--resume", action="store_true", help="keep places already in --out")
    ap.add_argument("--no-fish", action="store_true")
    ap.add_argument("--group", choices=("spots", "waters"), help="only places or only bathing waters")
    ap.add_argument("--reverse", action="store_true", help="read the places last to first (a second run, merged after)")
    ap.add_argument("--start", type=float, default=0.0, help="start this far through the list (0 to 1), for more runs")
    ap.add_argument("--merge", nargs="+", type=Path, help="write --out from these files (runs read in parts), no requests")
    a = ap.parse_args()
    if a.merge:
        return merge(a.merge, a.out)
    only = {x for x in a.only.split(",") if x}
    doc = {"spots": {}, "waters": {}, "datasets": {}}
    if a.resume and a.out.exists():
        doc = expand(json.loads(a.out.read_text()))
    todo = [p for p in places() if (not only or p[1] in only) and (not a.group or p[0] == a.group)
            and not (a.resume and p[1] in doc.get(p[0], {}))]
    if a.start:
        cut = int(len(todo) * a.start)
        todo = todo[:cut][::-1] if a.reverse else todo[cut:]
    elif a.reverse:
        todo.reverse()
    print(f"{len(todo)} places to read", file=sys.stderr)
    failed = []
    for i, (group, pid, lat, lon, england) in enumerate(todo, 1):
        try:
            recs, capped = nbn_records(lat, lon)
            summary, ds = summarise(recs, lat, lon, capped, habitats(lat, lon) if recs else {})
            if england and not a.no_fish:
                summary["fish"] = fish_near(lat, lon)
            summary["fetched"] = datetime.now(UTC).strftime("%Y-%m-%d")
        except Exception as e:   # one place failing leaves it out; it is never written as having nothing
            print(f"{pid}: failed, left out ({e})", file=sys.stderr)
            failed.append(pid)
            continue
        doc.setdefault(group, {})[pid] = summary
        doc.setdefault("datasets", {}).update(ds)
        print(f"[{i}/{len(todo)}] {pid}: {summary['n']} records, {len(summary['species'])} species"
              f"{', capped' if capped else ''}, {len(summary.get('fish', []))} fish sites", file=sys.stderr)
        if i % 10 == 0:
            _write(a.out, doc)
    _write(a.out, doc)
    print(f"done; {len(failed)} failed: {','.join(failed)}", file=sys.stderr)
    return 0 if not failed else 1


def merge(paths: list[Path], out: Path) -> int:
    """One file from several runs' files. A place in more than one keeps the one read last."""
    doc: dict = {"spots": {}, "waters": {}, "datasets": {}}
    for p in paths:
        part = expand(json.loads(p.read_text()))
        for group in ("spots", "waters"):
            for pid, got in (part.get(group) or {}).items():
                old = doc[group].get(pid)
                if old is None or (got.get("fetched") or "") >= (old.get("fetched") or ""):
                    doc[group][pid] = got
        doc["datasets"].update(part.get("datasets") or {})
    used = {u for g in ("spots", "waters") for p in doc[g].values() for u, _ in p.get("datasets") or []}
    doc["datasets"] = {u: v for u, v in doc["datasets"].items() if u in used}
    _write(out, doc)
    print(f"{len(doc['spots'])} places and {len(doc['waters'])} waters", file=sys.stderr)
    return 0


TAXON = ("sci", "name", "group", "habitat", "water")         # a row of the file's `taxa`
ROW = ("taxon", "records", "years", "first_year", "last", "months", "verified")   # a place's `species` row


def compact(doc: dict) -> dict:
    """The file's form: each species' names, group and habitat once, in `taxa`; a place's rows point to it."""
    taxa: dict[str, list] = {}
    for group in ("spots", "waters"):
        for p in doc.get(group, {}).values():
            for s in p["species"]:
                if isinstance(s[0], str):
                    taxa.setdefault(s[0], [s[0], s[1], s[2], s[9], s[10]])
    order = sorted(taxa)
    at = {k: i for i, k in enumerate(order)}
    out = {k: v for k, v in doc.items() if k not in ("spots", "waters")}
    out["taxa"] = [taxa[k] for k in order]
    for group in ("spots", "waters"):
        out[group] = {pid: {**p, "species": [[at[s[0]], s[3], s[4], s[5], s[6], s[7], s[8]] for s in p["species"]]}
                      for pid, p in doc.get(group, {}).items()}
    return out


def expand(doc: dict) -> dict:
    """The working form of a file written by compact(): each row with its taxon's fields, as summarise() makes it."""
    taxa = doc.get("taxa") or []
    out = {k: v for k, v in doc.items() if k != "taxa"}
    for group in ("spots", "waters"):
        out[group] = {}
        for pid, p in (doc.get(group) or {}).items():
            rows = []
            for r in p["species"]:
                t = taxa[r[0]]
                rows.append([t[0], t[1], t[2], r[1], r[2], r[3], r[4], r[5], r[6], t[3], t[4]])
            out[group][pid] = {**p, "species": rows}
    return out


def _write(path: Path, doc: dict) -> None:
    doc.update({
        "made_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "rule": "wildlife-v1",
        "nbn": {"source": NBN, "licences": list(LICENCES), "radius_km": RADIUS_KM, "max_uncertainty_m": MAX_UNCERTAINTY_M,
                "first_year": FIRST_YEAR, "excluded": ["CC-BY-NC", "sensitive", "absent", "not to species", "withheld"],
                "kept_per_group": KEEP_PER_GROUP, "kept_water": KEEP_WATER,
                "cell_km": CELL_KM},
        "ea_fish": {"source": EA, "licence": "OGL v3.0", "within_km": FISH_KM, "sites": FISH_SITES, "surveys": FISH_SURVEYS},
        "groups": [[k, label] for k, label, _ in GROUPS],
        "taxon_fields": list(TAXON), "row_fields": list(ROW), "cell": "[x, y, [[group index, first year of band, records]]]",
        "band_years": BAND,
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(compact(doc), ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n")


if __name__ == "__main__":
    sys.exit(main())
