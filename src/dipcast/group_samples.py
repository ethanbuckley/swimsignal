"""River-testing groups' published E. coli and enterococci results, in one common format, matched to listed places
(docs/GROUP-SAMPLES-CONTRACT-v1.md has the format and the rules; data/group-samples/README.md how to add a group).

What this is for. Community groups sample rivers where people swim and publish the counts. Shown on a place's page as
"samples here", with the group credited and linked, a swimmer sees measured results where they swim. Kept in one format,
the forecast can later learn each place's own level from them (the RIVER-LEVEL record in the research register): that
is a separate, frozen test, and nothing here changes a level.

How it differs from samples/ (samples.py, the partner contract). That folder holds results a group or organiser *sends*
SwimSignal, each with a spot already chosen and two written permissions kept privately. This module reads results a
group has *already published* under a licence: each row carries its sampling point's position and river, and the build
works out which listed place, if any, it belongs to. A row with no listed place within reach on the same river is kept,
unmatched, for the river pages. Nothing here is private: a file goes in data/group-samples/ only once its licence (or a
written permission, `licence = permission`) allows publishing the numbers.

One file per group, `data/group-samples/<group slug>.csv` (or `.json`), one row per result: a sampling occasion with
E. coli and enterococci is two rows. The loader refuses a bad row with its reason and keeps the rest; a file whose rows
name another group, or with none that read, is left out with a warning. The site still builds.
"""

from __future__ import annotations

import csv
import json
import logging
import math
import re
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dipcast import config
from dipcast.samples import LAT, LON, SampleError, _count, _num, _when, _when_day

log = logging.getLogger(__name__)

SCHEMA, VERSION = "swimsignal.group-samples", "1.0"
FOLDER = config.ROOT / "data" / "group-samples"
UK = ZoneInfo("Europe/London")

# The columns, in order. Group-level ones repeat on every row of a CSV (a JSON file may give them once, at the top).
COLUMNS = ("group", "group_url", "licence", "attribution", "site_name", "site_id", "river", "lat", "lon", "sampled_at",
           "determinand", "value", "unit", "method_kind", "method", "lab", "link")
REQUIRED = ("group", "group_url", "licence", "site_name", "lat", "lon", "sampled_at", "determinand", "value", "unit",
            "method_kind")
GROUP_LEVEL = ("group", "group_url", "licence", "attribution")
# Licences that let the numbers be republished with credit. `permission`: the group gave SwimSignal written permission
# (the email is kept with Ethan); the page then credits the group as the attribution says.
LICENCES = ("CC0-1.0", "public-domain", "CC-BY-4.0", "OGL-3.0", "ODbL-1.0", "permission")
CREDIT = ("CC-BY-4.0", "OGL-3.0", "ODbL-1.0", "permission")   # an attribution is needed with these
LICENCE_NAMES = {"CC0-1.0": "CC0", "public-domain": "public domain", "CC-BY-4.0": "CC BY 4.0",
                 "OGL-3.0": "Open Government Licence v3.0", "ODbL-1.0": "ODbL 1.0",
                 "permission": "published here with the group's permission"}
DETERMINANDS = ("ecoli", "enterococci")
UNITS = {"cfu/100ml": "cfu", "mpn/100ml": "mpn"}   # per 100 ml only: a count in another unit is converted before adding
METHOD_KINDS = ("lab", "kit")   # a laboratory's test, or a field kit the group runs itself (Colilert, Aquagenx and the like)
EARLIEST = date(2000, 1, 1)
MAX_TEXT, MAX_URL = 120, 300
URL = re.compile(r"https?://[^\s<>\"']{3,}")

# A listed place on the same river within MATCH_M of a sampling point, in a straight line, is a candidate. It is shown
# only once scripts/group_samples/place_points.py has linked it on the river network, by the checks the Wessex points
# passed (docs/WESSEX-RIVER-SAMPLES-CONTRACT-v1.md): the same monitored storm overflows upstream of both and none
# between. A straight kilometre alone put points below Ilkley's sewage works on the Cromwheel bathing water above it.
MATCH_M = 1000
RECENT = 10   # sampling occasions shown on a place's page, newest first; the count says how many there are in all
LINE = 900    # E. coli per 100 ml: the E. coli estimate's line (levels.js, SAMPLE_LINE), as measured.js uses it


class GroupSampleError(SampleError):
    pass


def slug(group: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(group).lower()).strip("-")[:60].strip("-")
    if not s:
        raise GroupSampleError(f"group {group!r} has no letters or digits to name its file by")
    return s


def river_key(name: str | None) -> str:
    """'River Wharfe', 'Wharfe', 'Afon Teifi', 'the river thames' -> 'wharfe', 'teifi', 'thames'. Blank stays blank."""
    s = re.sub(r"[^a-z0-9 ]+", " ", str(name or "").lower())
    s = re.sub(r"^(the )?(river|afon) ", "", " ".join(s.split()))
    return re.sub(r" river$", "", s).strip()


def metres(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = math.pi / 180
    h = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    return 12_742_000 * math.asin(math.sqrt(h))


def _text(v, what: str, required: bool = False, most: int = MAX_TEXT) -> str:
    v = " ".join(str(v if v is not None else "").split())
    if required and not v:
        raise GroupSampleError(f"{what} is missing")
    if len(v) > most:
        raise GroupSampleError(f"{what} is {len(v)} characters; keep it under {most}")
    return v


def _url(v, what: str, required: bool = False) -> str:
    v = _text(v, what, required, MAX_URL)
    if v and not URL.fullmatch(v):
        raise GroupSampleError(f"{what} must be a web address starting https://, not {v!r}")
    return v


def _coord(v, what: str, lo_hi: tuple[float, float]) -> float:
    try:
        x = float(str(v).strip())
    except ValueError:
        raise GroupSampleError(f"{what} must be a number in decimal degrees, not {v!r}") from None
    if not lo_hi[0] <= x <= lo_hi[1]:
        raise GroupSampleError(f"{what} {x} is outside Great Britain and Ireland: check for a swapped or unsigned value")
    return round(x, 6)


def _sampled(v, now: datetime) -> tuple[datetime, bool]:
    """The sampling time in UK clock time (or with its offset), and whether a time was given. A day alone is kept as
    the day, at noon for ordering only: it can be put on a calendar, never against an hour's forecast."""
    s = str(v or "").strip().replace("T", " ")
    try:
        t, known = (_when(s, "Europe/London"), True) if " " in s else (_when_day(s, "Europe/London"), False)
    except SampleError as e:
        raise GroupSampleError(str(e).replace("time_known no, ", "no time, ")) from None
    if t.date() < EARLIEST:
        raise GroupSampleError(f"sampled_at {s} is before {EARLIEST:%Y}: check the year")
    if t > now:
        raise GroupSampleError(f"sampled_at {s} has not happened yet")
    return t, known


def parse_row(raw: dict, now: datetime | None = None) -> dict:
    """One result, checked. Raises GroupSampleError with the reason."""
    now = now or datetime.now(UK)
    for c in REQUIRED:
        if not str(raw.get(c) if raw.get(c) is not None else "").strip():
            raise GroupSampleError(f"{c} is missing")
    licence = _text(raw.get("licence"), "licence")
    if licence not in LICENCES:
        raise GroupSampleError(f"licence must be one of {', '.join(LICENCES)}, not {licence!r}: a dataset with no open "
                               "licence needs the group's written permission first")
    attribution = _text(raw.get("attribution"), "attribution", most=200)
    if licence in CREDIT and not attribution:
        raise GroupSampleError(f"{licence} needs an attribution: the credit the group asks for")
    det = _text(raw.get("determinand"), "determinand").lower().replace(" ", "").replace(".", "")
    det = {"e coli": "ecoli", "ecoli": "ecoli", "escherichiacoli": "ecoli", "enterococci": "enterococci",
           "intestinalenterococci": "enterococci", "ie": "enterococci"}.get(det, det)
    if det not in DETERMINANDS:
        raise GroupSampleError(f"determinand must be ecoli or enterococci, not {raw.get('determinand')!r}")
    unit = _text(raw.get("unit"), "unit").lower().replace(" ", "")
    if unit not in UNITS:
        raise GroupSampleError(f"unit must be cfu/100ml or mpn/100ml, not {raw.get('unit')!r}: convert other units first")
    kind = _text(raw.get("method_kind"), "method_kind").lower()
    if kind not in METHOD_KINDS:
        raise GroupSampleError(f"method_kind must be lab or kit, not {raw.get('method_kind')!r}")
    try:
        count = _count(raw.get("value"), "value")
    except SampleError as e:
        raise GroupSampleError(str(e)) from None
    t, known = _sampled(raw.get("sampled_at"), now)
    return {"group": _text(raw.get("group"), "group", True), "group_url": _url(raw.get("group_url"), "group_url", True),
            "licence": licence, "attribution": attribution,
            "site_name": _text(raw.get("site_name"), "site_name", True), "site_id": _text(raw.get("site_id"), "site_id"),
            "river": _text(raw.get("river"), "river"),
            "lat": _coord(raw.get("lat"), "lat", LAT), "lon": _coord(raw.get("lon"), "lon", LON),
            "at": t, "time_known": known, "determinand": det, "value": count[0], "q": count[1], "basis": UNITS[unit],
            "method_kind": kind, "method": _text(raw.get("method"), "method"), "lab": _text(raw.get("lab"), "lab"),
            "link": _url(raw.get("link"), "link")}


def _raw_rows(path: Path) -> list[dict]:
    if path.suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as f:
            rd = csv.DictReader(f)
            missing = [c for c in REQUIRED if c not in (rd.fieldnames or [])]
            if missing:
                raise GroupSampleError(f"no column {', '.join(missing)}")
            return list(rd)
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema") != SCHEMA or str(doc.get("version", "")).split(".")[0] != VERSION.split(".")[0]:
        raise GroupSampleError(f"is {doc.get('schema')} {doc.get('version')}, not {SCHEMA} {VERSION.split('.')[0]}.x")
    top = {k: doc[k] for k in GROUP_LEVEL if k in doc}
    return [top | r for r in doc.get("rows", [])]


def key(row: dict) -> tuple:
    """One result: the same point, time and determinand twice is one result entered twice."""
    return (row["site_name"], round(row["lat"], 4), round(row["lon"], 4), row["at"].isoformat(), row["determinand"])


def load(folder: Path = FOLDER, now: datetime | None = None) -> tuple[list[dict], list[str]]:
    """Every result in the folder's group files, checked, and a warning for each row or file left out."""
    rows, warnings, seen = [], [], set()
    paths = sorted(p for p in folder.glob("*") if p.suffix in (".csv", ".json") and p.name != "placements.json") if folder.is_dir() else []
    for path in paths:
        try:
            raws = _raw_rows(path)
        except (GroupSampleError, csv.Error, UnicodeDecodeError, ValueError) as e:
            warnings.append(f"group samples {path.name} left out: {e}")
            continue
        kept = []
        for i, raw in enumerate(raws, 2 if path.suffix == ".csv" else 1):
            try:
                row = parse_row(raw, now)
                if slug(row["group"]) != path.stem:
                    raise GroupSampleError(f"the group {row['group']!r} is not this file's ({path.stem})")
                if key(row) in seen:
                    raise GroupSampleError("the same point, time and determinand as an earlier row")
            except GroupSampleError as e:
                warnings.append(f"group samples {path.name}, {'line' if path.suffix == '.csv' else 'row'} {i} left out: {e}")
                continue
            seen.add(key(row))
            kept.append(row)
        if len({(r["licence"], r["group_url"]) for r in kept}) > 1:
            warnings.append(f"group samples {path.name} left out: its rows give more than one licence or group_url")
            continue
        rows += kept
    return rows, warnings


def sites(rows: list[dict]) -> list[dict]:
    """The rows by sampling point (group, name and position): each point with its rows, oldest first."""
    by: dict[tuple, dict] = {}
    for r in rows:
        k = (r["group"], r["site_name"], r["lat"], r["lon"])
        by.setdefault(k, {"group": r["group"], "site_name": r["site_name"], "site_id": r["site_id"], "river": r["river"],
                          "lat": r["lat"], "lon": r["lon"], "rows": []})["rows"].append(r)
    for s in by.values():
        s["rows"].sort(key=lambda r: (r["at"], r["determinand"]))
    return list(by.values())


def candidates(site: dict, places: list[dict]) -> list[tuple[dict, float]]:
    """The listed places a sampling point might belong to, nearest first, with how far each is in metres: places on the
    same river within MATCH_M in a straight line. A point or a place with no river has none: position alone can put a
    side stream's sample on the river it joins. A candidate is shown only once the network check has linked it
    (load_placements)."""
    rk = river_key(site["river"])
    if not rk:
        return []
    near = [(p, metres(site["lat"], site["lon"], float(p["lat"]), float(p["lon"]))) for p in places
            if river_key(p.get("river")) == rk and p.get("lat") is not None and p.get("lon") is not None]
    return sorted([(p, m) for p, m in near if m <= MATCH_M], key=lambda pm: pm[1])


PLACEMENTS = FOLDER / "placements.json"
PLACEMENTS_SCHEMA = "swimsignal.group-placements"


def load_placements(path: Path = PLACEMENTS) -> dict[tuple, dict]:
    """The network check's verdict on each (group, site, lat, lon, spot id) candidate
    (scripts/group_samples/place_points.py): the same river at both pins, the distance along it known and at most
    1.5 km, and the same monitored storm overflows upstream of both, none between. {} with no file, so nothing is
    matched until the check has run."""
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if doc.get("schema") != PLACEMENTS_SCHEMA:
        return {}
    return {(x["group"], x["site"], round(x["lat"], 6), round(x["lon"], 6), x["spot_id"]): x for x in doc.get("points", [])}


def match(site: dict, places: list[dict], placements: dict[tuple, dict]) -> tuple[dict, dict] | None:
    """The listed place this sampling point belongs to, and its placement: of the candidates the network check linked,
    the nearest along the river."""
    linked = []
    for p, _ in candidates(site, places):
        x = placements.get((site["group"], site["site_name"], round(site["lat"], 6), round(site["lon"], 6), p["id"]))
        if x and x.get("linked"):
            linked.append((p, x))
    return min(linked, key=lambda px: abs(px[1].get("along_m") or 0)) if linked else None


def _iso(r: dict) -> str:
    return r["at"].isoformat(timespec="minutes") if r["time_known"] else r["at"].date().isoformat()


def occasions(rows: list[dict]) -> list[dict]:
    """Results taken together (same time, or same day when no time is given) as one occasion, newest first:
    {"t", "time": bool, "ecoli": [value, qualifier, basis] or absent, "enterococci": the same}."""
    by: dict[str, dict] = {}
    for r in rows:
        o = by.setdefault(_iso(r), {"t": _iso(r), "time": r["time_known"], "_at": r["at"]})
        o[r["determinand"]] = [_num(r["value"]), r["q"], r["basis"]]
    return [{k: v for k, v in o.items() if k != "_at"} for o in sorted(by.values(), key=lambda o: o["_at"], reverse=True)]


def over_line(c: list | None) -> bool | None:
    """An E. coli count against LINE, as measured.js says it: a limit only where it settles it."""
    if not c:
        return None
    v, q = c[0], c[1]
    if q == "<":
        return False if v <= LINE else None
    if q == ">":
        return True if v >= LINE else None
    return v > LINE


def entry(site: dict, placement: dict | None = None) -> dict:
    """What a place's page shows of one group's point: who, where, how, how many, when, and the latest occasions."""
    rows, first = site["rows"], site["rows"][0]
    occ = occasions(rows)
    e = [o.get("ecoli") for o in occ if o.get("ecoli")]
    out = {"group": first["group"], "url": first["group_url"], "licence": first["licence"],
           "licence_name": LICENCE_NAMES[first["licence"]], "credit": first["attribution"] or first["group"],
           "site": site["site_name"], "river": site["river"], "lat": site["lat"], "lon": site["lon"],
           "method_kind": sorted({r["method_kind"] for r in rows}), "method": sorted({r["method"] for r in rows if r["method"]}),
           "lab": sorted({r["lab"] for r in rows if r["lab"]}),
           "samples": len(occ), "first": occ[-1]["t"][:10], "last": occ[0]["t"][:10],
           "ecoli": {"n": len(e), "over": sum(over_line(c) is True for c in e), "unknown": sum(over_line(c) is None for c in e)},
           "recent": occ[:RECENT]}
    if placement:
        out["m"] = int(round(placement["straight_m"], -1))
        if placement.get("along_m") is not None:
            out["along_m"] = int(round(abs(placement["along_m"]), -1))
            out["direction"] = placement["direction"]
    links = sorted({r["link"] for r in rows if r["link"]})
    if len(links) == 1:
        out["link"] = links[0]
    return out


def attach_group_samples(results: list[dict], folder: Path = FOLDER, now: datetime | None = None,
                         places: list[dict] | None = None, placements: dict[tuple, dict] | None = None) -> dict:
    """Each listed place's group samples onto its forecast as `group_samples` (a list: one entry per group's point, the
    nearest first), and the build's summary: groups, matched points, and the unmatched points by river, which the river
    pages can take up later. places: the listed places to match against (this build's results unless given)."""
    rows, warnings = load(folder, now)
    placements = load_placements(folder / "placements.json") if placements is None else placements
    places = places if places is not None else [
        {**r, "river": r.get("river") or (r.get("location") or {}).get("watercourse")} for r in results
        if r.get("kind") in ("river", "lake") and r.get("lat") is not None]
    by_id = {r["id"]: r for r in results}
    matched, unmatched, groups = [], {}, {}
    for s in sites(rows):
        g = s["rows"][0]
        groups.setdefault(g["group"], {"group": g["group"], "url": g["group_url"], "licence": g["licence"],
                                       "credit": g["attribution"] or g["group"], "points": 0, "results": 0})
        groups[g["group"]]["points"] += 1
        groups[g["group"]]["results"] += len(s["rows"])
        hit = match(s, places, placements)
        if hit and hit[0]["id"] in by_id:
            place, x = hit
            by_id[place["id"]].setdefault("group_samples", []).append(entry(s, x))
            matched.append({"spot_id": place["id"], "group": g["group"], "site": s["site_name"],
                            "m": int(round(x["straight_m"], -1)), "along_m": x.get("along_m")})
        else:
            e = entry(s)
            near = candidates(s, places)
            why = ("no river given" if not river_key(s["river"]) else "no listed place on this river within 1 km"
                   if not near else "not checked on the network yet" if not any(
                       (s["group"], s["site_name"], round(s["lat"], 6), round(s["lon"], 6), p["id"]) in placements for p, _ in near)
                   else "the network check did not link it to " + ", ".join(p["id"] for p, _ in near))
            unmatched.setdefault(river_key(s["river"]) or "", []).append(
                {**{k: e[k] for k in ("group", "site", "river", "lat", "lon", "samples", "first", "last")}, "why": why})
    for r in results:
        if r.get("group_samples"):
            r["group_samples"].sort(key=lambda e: e.get("along_m", e.get("m", 0)))
    for w in warnings:
        log.warning("%s", w)
    return {"schema": SCHEMA, "version": VERSION, "groups": sorted(groups.values(), key=lambda g: g["group"]),
            "matched": sorted(matched, key=lambda x: (x["spot_id"], x["group"], x["site"])),
            "unmatched_by_river": {k: sorted(v, key=lambda x: (x["group"], x["site"])) for k, v in sorted(unmatched.items())},
            "results": len(rows), "warnings": warnings}
