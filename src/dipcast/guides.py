"""Practical guides: where to park, the path to the water, where to get in and out, toilets,
changing, fees and opening times. The questions a pollution forecast cannot answer.

One file per spot, guides/<spot id>.toml, written by hand (guides/README.md has the format and
how to check a fact). Every fact says where it came from, and the page shows it:

- **confirmed**: the landowner's, operator's or council's own published page says so (``source``,
  an https address), or someone from SwimSignal saw it on site (``seen``, the day). A desk check of
  a page is not an inspection: the page says which it was.
  A confirmed fact from a dated record rather than a page kept current (a designation consultation,
  say) also has ``source_date``, the record's month (2026-02): the page then says "Source", with
  the month, not "Verified".
- **suggested**: a swimmer told us (``from``, who, in words they agreed to; ``on``, the day). It
  has not been checked, and the page says so beside it.

Photos sit in guides/photos/, with a caption, who took them, the day, the topic they show (``topic``,
one of the topics or ``overview``), and up to nine numbered labels placed on the picture as
percentages across and down. A photo is confirmed or suggested as a fact is, or:

- **historical**: someone else's published photograph under an open licence (Geograph's, under CC
  BY-SA 2.0), with its ``title``, its page (``source``, ``source_name``), the day it was taken as the
  publisher gives it (``taken``), the exact ``licence`` link and the ``changes`` made to it. It shows
  that day only. It never says anything about access, permission, the water's level or its
  condition now, and it has no labels: a label would be SwimSignal's claim about a place with no
  on-site check recorded.

The build copies the photos a guide uses into site/guides/photos/ and attaches each guide to its spot
in spots.json.

A file that breaks these rules is left out of the build with a warning, rather than stopping the
forecasts publishing; tests/test_guides.py checks every file in guides/ before a build runs.
"""

from __future__ import annotations

import logging
import re
import shutil
import tomllib
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dipcast import config

log = logging.getLogger(__name__)

GUIDES = config.ROOT / "guides"
# The topics, in the order a swimmer meets them, and their headings on the page (guide.js keeps
# the same list). Anything else in a file is an error, so a typo cannot hide a fact.
TOPICS = {
    "parking": "Parking",
    # Bus and train (30 October 2026, docs/ARRIVAL-GUIDE-2026-10.md): an operator's or a council's own page about
    # getting there without a car. Shown where a guide has it, and, like the paddling topics, never listed as missing
    # on the tile (guide.js, GUIDE_OPTIONAL): every guide written before it would otherwise grow the same new gap.
    "transport": "Bus and train",
    "path": "Path to the water",
    "entry": "Getting in",
    "exit": "Getting out",
    "toilets": "Toilets",
    "changing": "Changing",
    "fees": "Fees and booking",
    "hours": "Opening times",
    "rules": "Who can swim",
    # For boats and boards (Swim Together stage 3, docs/SWIM-TOGETHER-2026-10.md): after the swimmer's topics, and never
    # listed as missing where a guide has none of them (guide.js, GUIDE_PADDLE), as most spots are swim spots.
    "launch": "Launching a boat or board",
    "carry": "Carrying to the water",
    "paddle": "Paddling here",
}
STATUSES = ("confirmed", "suggested")
# A photo's topic: one of TOPICS, where the arrival guide (arrive.js) shows it in its step, or "overview", a view of
# the whole place. A step's photo is then only ever that step's: an overview never stands in for the way in.
PHOTO_TOPICS = (*TOPICS, "overview")
# The licences a historical photo may come under, by the deed's exact link, with the name the page gives. CC BY-SA 2.0
# is Geograph's. The others came with Wikimedia Commons (31 December 2026). Each allows commercial use with the
# photographer's credit; the BY-SA ones also ask that an adaptation stays under the same licence (guides/README.md).
LICENCES = {"https://creativecommons.org/licenses/by-sa/2.0/": "CC BY-SA 2.0", "https://creativecommons.org/licenses/by/2.0/": "CC BY 2.0",
            "https://creativecommons.org/licenses/by-sa/3.0/": "CC BY-SA 3.0", "https://creativecommons.org/licenses/by-sa/4.0/": "CC BY-SA 4.0"}
HOW = ("desk", "visit")
MAX_TEXT, MAX_CAPTION, MAX_LABEL, MAX_LABELS, MAX_PHOTOS = 400, 160, 60, 9, 6
MAX_DANGER = 170   # a danger in the water, in the line above the forecast
SPOT_ID = re.compile(r"[A-Za-z0-9_-]{1,80}")   # the site's rule for a spot's id
PHOTO = re.compile(r"[a-z0-9][a-z0-9-]{0,78}\.jpe?g")
HTTPS = re.compile(r"https://[^\s<>\"']+")
MONTH = re.compile(r"(\d{4})-(0[1-9]|1[0-2])")   # source_date: a dated record's month, 2026-02


class GuideError(ValueError):
    pass


def _day(v, what: str, today: date) -> str:
    """A TOML date (written bare, 2026-10-03), not later than today, as an ISO string."""
    if not isinstance(v, date):
        raise GuideError(f"{what} must be a date written as 2026-10-03, not {v!r}")
    if v > today:
        raise GuideError(f"{what} is in the future ({v})")
    return v.isoformat()


def _text(v, what: str, limit: int) -> str:
    if not isinstance(v, str) or not v.strip():
        raise GuideError(f"{what} is missing")
    v = " ".join(v.split())
    if len(v) > limit:
        raise GuideError(f"{what} is {len(v)} characters; keep it under {limit}")
    return v


def _only(d: dict, keys: set[str], what: str) -> None:
    extra = set(d) - keys
    if extra:
        raise GuideError(f"{what} has unknown field(s): {', '.join(sorted(extra))}")


def _provenance(raw: dict, what: str, today: date) -> dict:
    """Who says so: a published page or a visit (confirmed), or a swimmer (suggested)."""
    status = raw.get("status")
    if status not in STATUSES:
        raise GuideError(f"{what}: status must be confirmed or suggested, not {status!r}")
    out = {"status": status}
    if status == "confirmed":
        if "from" in raw or "on" in raw:
            raise GuideError(f"{what}: from and on are for a swimmer's suggestion, not a confirmed fact")
        if "source" in raw:
            if not isinstance(raw["source"], str) or not HTTPS.fullmatch(raw["source"]):
                raise GuideError(f"{what}: source must be an https address")
            out["source"] = raw["source"]
            out["source_name"] = _text(raw.get("source_name"), f"{what}: source_name (who publishes the page)", 80)
        if "seen" in raw:
            out["seen"] = _day(raw["seen"], f"{what}: seen", today)
        if "source" not in out and "seen" not in out:
            raise GuideError(f"{what}: a confirmed fact needs a source page or the day it was seen on site")
    else:
        if {"source", "source_name", "seen"} & set(raw):
            raise GuideError(f"{what}: a swimmer's suggestion has from and on, not a source; once checked it becomes confirmed")
        out["from"] = _text(raw.get("from"), f"{what}: from (who suggested it)", 80)
        out["on"] = _day(raw.get("on"), f"{what}: on", today)
    return out


def _source_date(v, fact: dict, what: str, today: date) -> str:
    """A dated record's month ("2026-02"): the fact is as that record listed it, not a current
    check, so the page says "Source", not "Verified". Only beside a source page."""
    if fact["status"] != "confirmed" or "source" not in fact:
        raise GuideError(f"{what}: source_date is the month of the source page's record; it needs a confirmed fact with a source")
    m = MONTH.fullmatch(v) if isinstance(v, str) else None
    if not m:
        raise GuideError(f"{what}: source_date must be a month written as \"2026-02\", not {v!r}")
    if (int(m[1]), int(m[2])) > (today.year, today.month):
        raise GuideError(f"{what}: source_date is in the future ({v})")
    return v


def _closed(v, what: str) -> list[str]:
    """Days a place is closed every year, both ends included ("10-01 to 04-30"), as ["10-01", "04-30"]; or from a date until
    the guide changes, where the next opening day is not known ("from 2026-09-28"), as ["2026-09-28"]."""
    if isinstance(v, str) and v.startswith("from "):
        try:
            return [date.fromisoformat(v[5:]).isoformat()]
        except ValueError:
            raise GuideError(f"{what}: closed needs a real date after from, not {v!r}") from None
    ends = v.split(" to ") if isinstance(v, str) else []
    try:
        if len(ends) != 2 or any(date.fromisoformat(f"2027-{e}").strftime("%m-%d") != e for e in ends):
            raise ValueError
    except ValueError:
        raise GuideError(f'{what}: closed must be two days of the year written as "10-01 to 04-30", or "from" a date, not {v!r}') from None
    return ends


def _photo_provenance(raw: dict, what: str, today: date) -> dict:
    """A photo's who says so: as a fact's (confirmed or suggested), or historical: someone else's published photograph
    under an open licence, with its title, its page, the licence's exact deed link and what was changed in it."""
    if raw.get("status") != "historical":
        if {"title", "licence", "changes"} & set(raw):
            raise GuideError(f"{what}: title, licence and changes are for a historical photo, from another publisher")
        return _provenance(raw, what, today)
    if {"seen", "from", "on"} & set(raw):
        raise GuideError(f"{what}: a historical photo was neither seen on site by SwimSignal nor sent by a swimmer: no seen, from or on")
    if not isinstance(raw.get("source"), str) or not HTTPS.fullmatch(raw["source"]):
        raise GuideError(f"{what}: a historical photo needs source, the https page it was published on")
    if raw.get("licence") not in LICENCES:
        raise GuideError(f"{what}: licence must be the exact deed link of one of {', '.join(LICENCES)}, not {raw.get('licence')!r}")
    return {"status": "historical", "source": raw["source"],
            "source_name": _text(raw.get("source_name"), f"{what}: source_name (who publishes the page)", 80),
            "title": _text(raw.get("title"), f"{what}: title (the photo's own title where it was published)", MAX_CAPTION),
            "licence": raw["licence"],
            "changes": _text(raw.get("changes"), f"{what}: changes (what was done to the photo, as the licence asks)", MAX_CAPTION)}


def parse_guide(raw: dict, spot_id: str, photos_dir: Path, today: date | None = None) -> dict:
    """One guide file, read and checked, in the shape the page draws. Raises GuideError."""
    today = today or datetime.now(ZoneInfo("Europe/London")).date()
    _only(raw, {"checked", "how", "fact", "photo"}, "the guide")
    guide = {"checked": _day(raw.get("checked"), "checked", today)}
    if raw.get("how") not in HOW:
        raise GuideError(f"how must be desk (from published pages) or visit (someone went), not {raw.get('how')!r}")
    guide["how"] = raw["how"]
    facts = raw.get("fact") or []
    # A guide may start with a photo alone (10 November 2026): a historical photo of the place before anyone has
    # checked where to park or get in. The tile then says nothing is checked yet and names every topic as missing.
    if not isinstance(facts, list) or (not facts and not raw.get("photo")):
        raise GuideError("a guide needs at least one [[fact]] or [[photo]]")
    guide["facts"] = []
    for i, f in enumerate(facts, 1):
        what = f"fact {i}"
        if not isinstance(f, dict):
            raise GuideError(f"{what} is not a table")
        _only(f, {"topic", "text", "status", "source", "source_name", "source_date", "seen", "from", "on", "lat", "lon", "no_paddling", "closed", "terms", "danger"}, what)
        if f.get("topic") not in TOPICS:
            raise GuideError(f"{what}: topic must be one of {', '.join(TOPICS)}, not {f.get('topic')!r}")
        fact = {"topic": f["topic"], "text": _text(f.get("text"), f"{what}: text", MAX_TEXT), **_provenance(f, what, today)}
        if "source_date" in f:
            fact["source_date"] = _source_date(f["source_date"], fact, what, today)
        if "no_paddling" in f:   # canoes, kayaks and paddleboards not allowed, suspended or not encouraged: never suggested for one
            if f["no_paddling"] is not True or f["topic"] != "paddle" or fact["status"] != "confirmed":
                raise GuideError(f"{what}: no_paddling is only ever true, on a confirmed fact whose topic is paddle")
            fact["no_paddling"] = True
        if "closed" in f:   # the days of each year the place is closed to swimmers: never suggested on one (plan.js, planClosed)
            if f["topic"] != "hours" or fact["status"] != "confirmed":
                raise GuideError(f"{what}: closed goes on a confirmed fact whose topic is hours")
            fact["closed"] = _closed(f["closed"], what)
        if "terms" in f:   # who may swim, or only when: said wherever Plan a swim suggests the place
            if f["terms"] is not True or f["topic"] not in ("hours", "rules") or fact["status"] != "confirmed":
                raise GuideError(f"{what}: terms is true, on a confirmed fact whose topic is hours or rules, or left out")
            fact["terms"] = True
        if "danger" in f:   # a danger in the water, in one short line, shown above the forecast (danger_note)
            if f["topic"] != "entry" or fact["status"] != "confirmed" or "source" not in fact:
                raise GuideError(f"{what}: danger goes on a confirmed fact whose topic is entry, with a source")
            fact["danger"] = _text(f["danger"], f"{what}: danger", MAX_DANGER)
        if ("lat" in f) != ("lon" in f):
            raise GuideError(f"{what}: give both lat and lon, or neither")
        if "lat" in f:
            lat, lon = f["lat"], f["lon"]
            if not all(isinstance(x, (int, float)) for x in (lat, lon)) or not (49.8 < lat < 55.9 and -6.5 < lon < 2.0):
                raise GuideError(f"{what}: lat and lon must be decimal degrees in England")
            fact["lat"], fact["lon"] = round(float(lat), 5), round(float(lon), 5)
        guide["facts"].append(fact)
    # Facts in the order of the topics; within a topic, confirmed before suggested, as written.
    order = list(TOPICS)
    guide["facts"].sort(key=lambda f: (order.index(f["topic"]), f["status"] != "confirmed"))
    photos = raw.get("photo") or []
    if not isinstance(photos, list) or len(photos) > MAX_PHOTOS:
        raise GuideError(f"up to {MAX_PHOTOS} [[photo]] tables")
    guide["photos"] = []
    for i, p in enumerate(photos, 1):
        what = f"photo {i}"
        if not isinstance(p, dict):
            raise GuideError(f"{what} is not a table")
        _only(p, {"file", "caption", "credit", "taken", "width", "height", "status", "from", "on", "seen",
                  "source", "source_name", "label", "topic", "title", "licence", "changes"}, what)
        if p.get("topic") not in PHOTO_TOPICS:
            raise GuideError(f"{what}: topic (what the photo shows) must be one of {', '.join(PHOTO_TOPICS)}, not {p.get('topic')!r}")
        name = p.get("file")
        if not isinstance(name, str) or not PHOTO.fullmatch(name):
            raise GuideError(f"{what}: file must be a lower-case name ending .jpg in guides/photos/")
        if not (photos_dir / name).is_file():
            raise GuideError(f"{what}: guides/photos/{name} does not exist")
        w, h = p.get("width"), p.get("height")
        if not all(isinstance(x, int) and 0 < x <= 4000 for x in (w, h)):
            raise GuideError(f"{what}: width and height in pixels are needed, so the page keeps its place while it loads")
        photo = {"file": name, "w": w, "h": h, "topic": p["topic"], "caption": _text(p.get("caption"), f"{what}: caption", MAX_CAPTION),
                 "credit": _text(p.get("credit"), f"{what}: credit (who took it)", 80),
                 "taken": _day(p.get("taken"), f"{what}: taken", today), **_photo_provenance(p, what, today), "labels": []}
        labels = p.get("label") or []
        if labels and photo["status"] == "historical":
            raise GuideError(f"{what}: a historical photo has no labels; a label would say where to go at a place with no on-site check recorded")
        if not isinstance(labels, list) or len(labels) > MAX_LABELS:
            raise GuideError(f"{what}: up to {MAX_LABELS} labels")
        for n, lab in enumerate(labels, 1):
            lw = f"{what}, label {n}"
            if not isinstance(lab, dict):
                raise GuideError(f"{lw} is not a table")
            _only(lab, {"x", "y", "text"}, lw)
            x, y = lab.get("x"), lab.get("y")
            if not all(isinstance(v, (int, float)) and 0 <= v <= 100 for v in (x, y)):
                raise GuideError(f"{lw}: x and y are percentages across and down the photo, 0 to 100")
            photo["labels"].append({"x": round(float(x), 1), "y": round(float(y), 1), "text": _text(lab.get("text"), f"{lw}: text", MAX_LABEL)})
        guide["photos"].append(photo)
    return guide


def load_guides(spot_ids: set[str] | None = None, root: Path = GUIDES, today: date | None = None) -> tuple[dict[str, dict], list[str]]:
    """Every guide in guides/, by spot id, and a warning for each file left out."""
    guides, warnings = {}, []
    for path in sorted(root.glob("*.toml")) if root.is_dir() else []:
        sid = path.stem
        try:
            if not SPOT_ID.fullmatch(sid):
                raise GuideError("the file name must be the spot's id")
            if spot_ids is not None and sid not in spot_ids:
                raise GuideError("no spot has this id")
            with path.open("rb") as fh:
                guides[sid] = parse_guide(tomllib.load(fh), sid, root / "photos", today)
        except (GuideError, tomllib.TOMLDecodeError) as e:
            warnings.append(f"guide {path.name} left out: {e}")
    return guides, warnings


# The topics for boats and boards, in the order Plan a swim shows the first of them on a spot's row (index.html, planActLine):
# whether you can launch at all comes before the rules on the water and carrying to it.
BOAT_TOPICS = ("launch", "paddle", "carry")


def boat_note(guide: dict | None) -> dict | None:
    """The first confirmed fact for boats and boards, for the plan's list in data/spots-lite.json, which has no guides:
    {"topic", "text", "source" (its source's name, or None), "more" (the other facts on those topics)}. None if there is none.
    A fact marked no_paddling comes before the rest and adds "no": True, which Plan a swim reads (plan.js, planNoBoats)."""
    facts = [f for f in (guide or {}).get("facts", []) if f.get("topic") in BOAT_TOPICS]
    sure = sorted((f for f in facts if f.get("status") == "confirmed"), key=lambda f: (not f.get("no_paddling"), BOAT_TOPICS.index(f["topic"])))
    if not sure:
        return None
    f = sure[0]
    return {"topic": f["topic"], "text": f["text"], "source": f.get("source_name"), "more": len(facts) - 1,
            **({"no": True} if f.get("no_paddling") else {})}


def season_note(guide: dict | None) -> dict | None:
    """When a place is closed to swimmers and who may swim there, in its guide's words, for Plan a swim in
    data/spots-lite.json, which has no guides: {"closed": see _closed, "says": [{"text", "source"}]}. None where the guide
    marks neither."""
    facts = [f for f in (guide or {}).get("facts", []) if f.get("closed") or f.get("terms")]
    if not facts:
        return None
    closed = next((f["closed"] for f in facts if f.get("closed")), None)
    return {**({"closed": closed} if closed else {}), "says": [{"text": f["text"], "source": f.get("source_name")} for f in facts]}


def danger_note(guide: dict | None) -> list[dict] | None:
    """The dangers in the water a guide gives, in its short lines, for the place's own page above the forecast:
    [{"text", "source", "link"}], in the guide's order. None where it gives none, which does not show the water is safe."""
    return [{"text": f["danger"], "source": f["source_name"], "link": f["source"]}
            for f in (guide or {}).get("facts", []) if f.get("danger")] or None


def attach_guides(results: list[dict], root: Path = GUIDES, today: date | None = None) -> dict:
    """Each spot's guide onto its forecast, for spots.json. Returns the count and any warnings."""
    guides, warnings = load_guides({r["id"] for r in results}, root, today)
    for r in results:
        if r["id"] in guides:
            r["guide"] = guides[r["id"]]
    for w in warnings:
        log.warning("%s", w)
    return {"guides": len(guides), "warnings": warnings}


def copy_photos(site: Path, results: list[dict], root: Path = GUIDES) -> int:
    """The photos the published guides use, into site/guides/photos/; no others."""
    out = site / "guides" / "photos"
    if out.exists():
        shutil.rmtree(out)
    names = {p["file"] for r in results for p in (r.get("guide") or {}).get("photos", [])}
    if names:
        out.mkdir(parents=True)
    for name in names:
        shutil.copy(root / "photos" / name, out / name)
    small = [f for name in names for f in (root / "photos" / "sizes").glob(f"{Path(name).stem}-??.webp")]
    if small:
        (out / "sizes").mkdir()
    for f in small:   # the opening photo's other sizes (scripts/photo_sizes.py)
        shutil.copy(f, out / "sizes" / f.name)
    return len(names)
