"""What SwimSignal holds about each place: a coverage matrix and one record per place with each value's source.

    uv run python scripts/location_coverage.py                 # from the committed files; no request, many waters unnamed
                                                               # (the committed coverage.csv was made with --site)
    uv run python scripts/location_coverage.py --site SITE     # also name and place every water, from SITE/water/index.json

Writes docs/location-coverage/ (coverage.csv, SUMMARY.md) and, in prototypes/location-intelligence-2026-12/, records.json
and preview.html (preview.template.html with the records inside, so it opens from disk).
The contract is in prototypes/location-intelligence-2026-12/README.md. Nothing here feeds the build.

The rule: an attribute is "yes" only where a source says so, and otherwise "unknown". No file here can say "no":
a toilet missing from a map may still be there.
"""

from __future__ import annotations

import argparse
import csv
import json
import tomllib
from collections import Counter
from pathlib import Path

from dipcast.access import access_note

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DOCS = ROOT / "docs" / "location-coverage"
PROTO = ROOT / "prototypes" / "location-intelligence-2026-12"
FIRST = ("Cumbria and the Lake District", "Yorkshire", "Thames Valley")
TOPICS = ("parking", "transport", "path", "entry", "exit", "toilets", "changing", "fees", "hours", "rules")
# attribute -> the key in data/raw/amenities.json, and how far it counts
MAPPED = {"toilets": "toilets", "parking": "parking", "accessible_toilet": "wc", "disabled_parking": "badge",
          "pub": "pub", "ice_cream": "icecream", "sauna_or_baths": "bath"}
FACILITY = ("cafe", "changing_room", "shower", "drinking_water", "swimming_club")   # data/raw/facilities.json
ATTRS = (*MAPPED, *FACILITY, "bus", "rail", "national_park_or_landscape", "nature_site", "wildlife", "photo",
         "published_access_fact")
ODBL = "ODbL 1.0, © OpenStreetMap contributors"
OGL = "OGL v3"


def load(name: str) -> dict:
    try:
        return json.loads((RAW / name).read_text())
    except (OSError, ValueError):
        return {}


def places(site: str | None) -> list[dict]:
    """Every forecast place (the three spot files) and every bathing water data/raw/amenities.json covers."""
    out = []
    for f in ("spots.csv", "spots-osm.csv", "spots-scotland.csv"):
        for s in csv.DictReader((ROOT / f).open()):
            out.append({"group": "spots", "id": s["id"], "name": s["name"], "area": s["area"], "kind": s["kind"],
                        "lat": float(s["lat"]), "lon": float(s["lon"]), "source": s["source"], "trial": s.get("trial")})
    named: dict = {}
    if site:
        for w in json.loads((Path(site) / "water" / "index.json").read_text())["waters"]:
            named[w[1]] = {"name": w[0], "area": w[2], **({"lat": w[3], "lon": w[4], "kind": w[5]} if len(w) > 5 else {})}
    else:
        points = load("bathing_water_points.json")
        for nation, area in (("england", "England"), ("wales", "Wales")):
            for k, (la, lo) in (points.get(nation) or {}).items():
                named[k] = {"area": area, "lat": la, "lon": lo}
        for file in ("coastal_catalogue.json", "wales_bathing_waters.json"):
            doc = load(file)
            for x in doc.get("items") or doc.get("site_items") or []:
                if (x.get("name") or {}).get("_value"):
                    named.setdefault(x.get("eubwidNotation"), {})["name"] = x["name"]["_value"]
    for k in load("amenities.json").get("waters") or {}:
        out.append({"group": "waters", "id": k, "name": "", "area": "", "kind": "", **named.get(k, {})})
    return out


def guide(spot_id: str) -> dict:
    p = ROOT / "guides" / f"{spot_id}.toml"
    return tomllib.loads(p.read_text()) if p.exists() else {}


def record(p: dict, data: dict) -> dict:
    """One place: {id, group, name, area, kind, lat, lon, access, attributes: {name: {value, items}}, guide}."""
    group, key = p["group"], p["id"]
    got: dict = {}

    def add(attr, **item):
        got.setdefault(attr, []).append({k: v for k, v in item.items() if v not in (None, "")})

    for doc, attrs in ((data["amenities"], MAPPED), (data["facilities"], {a: a for a in FACILITY})):
        near = (doc.get(group) or {}).get(key) or {}
        for attr, k in attrs.items():
            for osm_id, metres in near.get(k) or []:
                x = (doc.get("items") or {}).get(osm_id)
                if x:
                    add(attr, name=x.get("name"), metres=metres, lat=x["lat"], lon=x["lon"], evidence="mapped",
                        source=f"https://www.openstreetmap.org/{ {'n': 'node', 'w': 'way', 'r': 'relation'}[osm_id[0]]}/{osm_id[1:]}",
                        licence=ODBL, read=doc.get("made_at", "")[:10])
    travel = data["getting_there"]
    for mode in ("bus", "rail"):
        for s in ((travel.get("spots") or {}).get(key) or {}).get(mode) or []:
            add(mode, name=s.get("name"), metres=s.get("m"), lat=s.get("lat"), lon=s.get("lon"), evidence="register",
                source=travel.get("page"), licence=OGL, read=travel.get("made_at", "")[:10])
    land = data["designations"]
    here = (land.get(group) or {}).get(key) or {}
    stamp = {"evidence": "boundary", "source": "https://environment.data.gov.uk/spatialdata/", "licence": OGL,
             "read": land.get("made_at", "")[:10]}
    for key_ in ("park", "landscape"):
        if here.get(key_):
            add("national_park_or_landscape", name=here[key_], **stamp)
    for name, _type, metres, *_ in here.get("nature") or []:
        add("nature_site", name=name, metres=metres, **stamp)
    wild = (data["wildlife"].get(group) or {}).get(key)
    if wild:
        add("wildlife", evidence="records", source="data/raw/wildlife.json (each record carries its dataset's licence)",
            read=data["wildlife"].get("made_at", "")[:10])
    g = guide(key) if group == "spots" else {}
    for ph in g.get("photo") or []:
        add("photo", name=ph.get("caption"), evidence=ph["status"], source=ph.get("source"), licence=ph.get("licence"),
            read=str(ph.get("taken", "")))
    facts = [f for f in g.get("fact") or [] if f["status"] == "confirmed"]
    for f in facts:
        add("published_access_fact", name=f["topic"], evidence="published", source=f.get("source"),
            read=str(g.get("checked", "")), text=f["text"])
    access = None
    if group == "spots":
        note = access_note({"id": key, "source": p.get("source"), "trial": p.get("trial")})
        if note:
            access = {"status": note["status"], "text": note["text"], "source": note.get("url"), "checked": note["checked_at"]}
        elif p.get("source") == "designated":
            access = {"status": "designated_bathing_water", "text": "A designated bathing water. Designation is about "
                      "water quality monitoring: check the signs and the landowner's rules for how to get in."}
    elif group == "waters":
        access = {"status": "designated_bathing_water", "text": "An official bathing water. Check local signs and rules."}
    return {**{k: p.get(k) for k in ("id", "group", "name", "area", "kind", "lat", "lon")},
            "access": access or {"status": "not_assessed", "text": "Permission to swim here has not been checked."},
            "attributes": {a: {"value": "yes" if got.get(a) else "unknown", "items": got.get(a, [])} for a in ATTRS},
            "guide_topics": sorted({f["name"] for f in got.get("published_access_fact", [])})}


def records(site: str | None = None) -> list[dict]:
    data = {n: load(f"{n}.json") for n in ("amenities", "facilities", "getting_there", "designations", "wildlife")}
    return [record(p, data) for p in places(site)]


def summary(rows: list[dict]) -> str:
    sets = [("All forecast places", [r for r in rows if r["group"] == "spots"])]
    sets += [(a, [r for r in rows if r["group"] == "spots" and r["area"] == a]) for a in FIRST]
    sets.append(("Official bathing waters", [r for r in rows if r["group"] == "waters"]))
    out = ["# What SwimSignal holds about each place", "",
           "Made by `scripts/location_coverage.py`; rerun it after the data changes. Each cell is the number of places "
           "with at least one sourced item. The rest are unknown, not \"none\".", "",
           "This table and `coverage.csv` draw on OpenStreetMap, © OpenStreetMap contributors, so they are under the "
           "Open Database Licence 1.0. Other sources and their licences are in `LICENSE-DATA.md`.", "",
           "| Attribute | " + " | ".join(f"{n} ({len(s)})" for n, s in sets) + " |",
           "|---|" + "---:|" * len(sets)]
    spot_only = {"bus", "rail", "photo", "published_access_fact"}
    for a in ATTRS:
        cells = []
        for name, s in sets:
            n = sum(r["attributes"][a]["value"] == "yes" for r in s)
            cells.append("not collected" if name.startswith("Official") and a in spot_only
                         else f"{n} ({round(100 * n / len(s))}%)" if s else "0")
        out.append(f"| {a.replace('_', ' ')} | " + " | ".join(cells) + " |")
    out += ["", "## Guide facts by topic, forecast places", "", "| Topic | Places with a published fact |", "|---|---:|"]
    spots = sets[0][1]
    out += [f"| {t} | {sum(t in r['guide_topics'] for r in spots)} of {len(spots)} |" for t in TOPICS]
    out += ["", "## Swimming permission", "", "| Status | Forecast places |", "|---|---:|"]
    out += [f"| {k.replace('_', ' ')} | {v} |" for k, v in Counter(r["access"]["status"] for r in spots).most_common()]
    bare = [r for r in spots if not r["guide_topics"]]
    out += ["", f"## Forecast places with no published access fact ({len(bare)})", ""]
    out += [f"- {r['name']} (`{r['id']}`, {r['area']})" for r in sorted(bare, key=lambda r: (r["area"] not in FIRST, r["area"], r["name"]))]
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", help="a built copy of the site, for the waters' names and positions")
    rows = records(ap.parse_args().site)
    DOCS.mkdir(parents=True, exist_ok=True)
    PROTO.mkdir(parents=True, exist_ok=True)
    with (DOCS / "coverage.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["group", "id", "name", "area", "access_status", *ATTRS, *(f"fact_{t}" for t in TOPICS)])
        for r in rows:
            w.writerow([r["group"], r["id"], r["name"], r["area"], r["access"]["status"],
                        *(len(r["attributes"][a]["items"]) or "unknown" for a in ATTRS),
                        *("yes" if t in r["guide_topics"] else "unknown" for t in TOPICS)])
    (DOCS / "SUMMARY.md").write_text(summary(rows))
    (PROTO / "records.json").write_text(json.dumps(
        {"licence": ODBL + " for the OpenStreetMap items; each item carries its own.",
         "places": [r for r in rows if r["group"] == "spots"]}, ensure_ascii=False, separators=(",", ":")) + "\n")
    data = (PROTO / "records.json").read_text().strip().replace("<", "\\u003c")   # no "</script>" from a name
    (PROTO / "preview.html").write_text((PROTO / "preview.template.html").read_text().replace("__DATA__", data))
    print(f"{len(rows)} places -> {DOCS}, {PROTO / 'records.json'}")


if __name__ == "__main__":
    main()
