"""Posts for the SwimSignal Facebook Page, chosen and written from one issue of the forecast (docs/AUTOPOST.md).

Three parts:

- Triggers (`candidates`). From one issue's records (the issued-forecast history, src/dipcast/issue_history.py:
  each spot's page levels as issued) and the issue a day before, the things in a region worth a post: a place
  rising to high risk in the next two days that was not forecast to the day before ("rise"), overflows discharging
  upstream of several places in a region now ("storm"), a place at high risk now that should be back to low risk
  within a day and a half and stay low ("clearing"), the weekend in a region on a Thursday or a Friday
  ("weekend"), and the week ahead on a Sunday ("week").
- A choice (`choose`) of at most one post a UK day, by score, after cooldowns read from the post log: no region
  twice within REGION_GAP_DAYS, no place pictured twice within SPOT_GAP_DAYS, no kind in the same region twice
  within KIND_GAP_DAYS. A caption may not use a sentence any post in the log used within LINE_MEMORY_DAYS
  (`compose`); where a required sentence has no unused wording left, the post is held, never repeated.
- A post (`compose`, `draw`): a caption in the Page's voice (docs/DESIGN.md, "Posts on the Page on their own") and a
  1080 x 1350 picture, a photo of the place over a white panel where its guide has one (hero_photos.hero), else a
  big-figure card on the pale ground.

Posting (`post_photo`) is off. It runs only when DIPCAST_AUTOPOST is "page" and a Page id and token are given;
nothing in the repository sets DIPCAST_AUTOPOST. The levels are the issued records' own (since.js seenRecord,
made by levels.js), so a post says what the place's page said at that issue; nothing here works out a level.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import re
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dipcast import cards
from dipcast.local_advice import LOCAL_ADVICE

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
SPOT_FILES = ("spots.csv", "spots-osm.csv", "spots-scotland.csv")
LONDON = cards.LONDON
SITE = "swimsignal.co.uk"

LEVELS = cards.LEVELS                     # low, moderate, high, very high
HIGH = ("high", "very high")
SKIP_AREAS = {"Scotland"}                  # the Scottish forecast is a trial; its pages say so, a post would not
POST_FROM_HOUR = 17                        # UK hour: the first issue from here posts (Ethan posted 7 to 8.30pm)
POST_TO_HOUR = 22
REGION_GAP_DAYS = 2
SPOT_GAP_DAYS = 7
KIND_GAP_DAYS = 5
LINE_MEMORY_DAYS = 90
MADE = {"posted", "dry-run"}          # log statuses that count: not "held", not an unpublished test
MIN_WORDS, MAX_WORDS = 80, 120      # the hand-made posts ran 80 to 120 words (memory: post voice, 13 Dec)
GRAPH_VERSION = "v27.0"                    # Graph API, introduced 4 Nov 2026 (developers.facebook.com changelog)

# A region's name inside a sentence ("in the Lake District").
REGION_WORDS = {
    "Cumbria and the Lake District": "the Lake District", "Peak District and Sheffield": "the Peak District",
    "Severn and the Welsh borders": "the Severn and the Welsh borders", "South and South East": "the South East",
    "East of England": "the East of England", "Thames Valley": "the Thames Valley", "South West": "the South West",
    "North East": "the North East", "Midlands": "the Midlands",
}
# A place's short name where the rule in `short_name` reads badly.
SHORT = {
    "bw-uke4100-08901": "Ilkley (Cromwheel)", "bw-uke4200-08904": "Wetherby (Wilderness)",
    "osm-rivelin-plunge-pool": "Rivelin Valley", "little-ouse-santon-downham": "Santon Downham",
    "osm-dane-three-shires-head": "Three Shires Head", "bw-ukd6300-40752": "Sandy Lane, Chester",
    "gordale-janets-foss": "Janet's Foss", "bw-uki1106-11940": "The Serpentine",
    "bw-uki2203-11942": "Ham and Kingston", "osm-bradford-youlgrave": "Bradford Dale",
    "avon-barton-farm": "Bradford on Avon", "grasmere": "Grasmere", "dove-dovedale": "Dovedale",
    "derwent-slippery-stones": "Slippery Stones", "osm-wye-chee-dale": "Chee Dale",
}


# ------------------------------------------------------------------------------ places
@dataclass(frozen=True)
class Place:
    id: str
    name: str          # the spot's own name, as its page gives it
    short: str         # in a sentence and as the picture's title
    sub: str           # under the title: the river, or the rest of the name
    area: str
    kind: str
    river: str
    photo: dict | None = None   # hero_photos.hero: file, credit, licence_name, taken
    lat: float | None = None
    lon: float | None = None


def short_name(sid: str, name: str, river: str, dup: set[str]) -> tuple[str, str]:
    """(short, sub). "River Wharfe, Burnsall" is Burnsall on the River Wharfe; "Windermere, Fellfoot" is
    Windermere (Fellfoot) where more than one place is on Windermere, else Windermere."""
    parts = [p.strip() for p in name.split(",")]
    if sid in SHORT:
        return SHORT[sid], river or (parts[0] if len(parts) > 1 and SHORT[sid] != parts[0] else "")
    if len(parts) > 1 and (parts[0].startswith("River ") or parts[0] == river or parts[0].endswith((" Brook", " Beck", " River"))):
        return parts[1], parts[0]
    if len(parts) > 1:
        return (f"{parts[0]} ({parts[1]})" if parts[0] in dup else parts[0]), ", ".join(parts[1:])
    return name, river


def _num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def load_places(root: Path = ROOT, guides_root: Path | None = None) -> dict[str, Place]:
    """Every spot in the spot lists, with its short name, area and opening photo."""
    from dipcast import guides, hero_photos

    rows = []
    for f in SPOT_FILES:
        p = root / f
        if p.exists():
            with p.open(newline="") as fh:
                rows += list(csv.DictReader(fh))
    firsts = [r["name"].split(",")[0].strip() for r in rows if "," in r["name"]]
    dup = {x for x in firsts if firsts.count(x) > 1}
    got, _ = guides.load_guides(root=guides_root or root / "guides")
    out = {}
    for r in rows:
        river = (r.get("river") or "").strip()
        short, sub = short_name(r["id"], r["name"], river, dup)
        out[r["id"]] = Place(r["id"], r["name"], short, sub or r.get("area", ""), r.get("area", ""), r.get("kind", ""),
                             river, hero_photos.hero((got.get(r["id"]) or {}).get("photos")),
                             _num(r.get("lat")), _num(r.get("lon")))
    return out


# ------------------------------------------------------------------------------ issues
@dataclass
class Issue:
    issue_id: str
    issued_at: datetime                  # UTC
    records: dict[str, dict]             # spot id -> since.js seenRecord, as issue_history keeps it

    @property
    def uk(self) -> datetime:
        return self.issued_at.astimezone(LONDON)

    @property
    def day(self) -> date:
        return self.uk.date()


def load_issues(folder: Path, since: date | None = None) -> list[Issue]:
    """The issues in the issued-YYYY-MM.parquet files in a folder (the state release's), oldest first."""
    import pandas as pd

    files = sorted(folder.glob("issued-*.parquet"))
    if not files:
        return []
    d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    out = []
    for iid, g in d.groupby("issue_id", sort=False):
        at = g["issued_at"].iloc[0].to_pydatetime()
        if since and at.astimezone(LONDON).date() < since:
            continue
        out.append(Issue(iid, at, {s: json.loads(r) for s, r in zip(g["spot"], g["record"])}))
    return sorted(out, key=lambda i: i.issued_at)


def evening_issue(issues: list[Issue], day: date) -> Issue | None:
    """The issue a post on a UK day is made from: the first issued from POST_FROM_HOUR to POST_TO_HOUR UK time,
    as a build that posts would find it."""
    return next((i for i in issues if i.day == day and POST_FROM_HOUR <= i.uk.hour < POST_TO_HOUR), None)


def issue_before(issues: list[Issue], issue: Issue, hours: float = 18) -> Issue | None:
    """The latest issue at least `hours` before this one: what the forecast said the day before."""
    cut = issue.issued_at - timedelta(hours=hours)
    prev = [i for i in issues if i.issued_at <= cut]
    return prev[-1] if prev else None


# ------------------------------------------------------------------------------ reading a record
def day_level(rec: dict, iso: str) -> tuple[str | None, str | None]:
    for x in rec.get("days") or []:
        if x.get("date") == iso:
            return x.get("level"), x.get("by")
    return None, None


def forecast_days(rec: dict) -> list[dict]:
    return [x for x in rec.get("days") or [] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.get("date") or "")]


def held(rec: dict, sid: str) -> bool:
    """A level held by a rating or official advice, not by spills: not news when it is high. And a place where swimming is
    advised against or not permitted (local_advice.py), which a post must never offer."""
    return bool(rec.get("official")) or sid in LOCAL_ADVICE or any(x.get("by") == "rated poor" for x in forecast_days(rec))


def daily(rec: dict) -> bool:
    return any(x.get("level") in LEVELS for x in forecast_days(rec))


def when(iso: str, today: date, prefix: str = "on") -> str:
    """'today', 'tomorrow', 'on Wednesday'."""
    d = date.fromisoformat(iso)
    if d == today:
        return "today"
    if d == today + timedelta(days=1):
        return "tomorrow"
    return f"{prefix} {d:%A}".strip()


def risk(level: str | None) -> str:
    return f"{level} risk" if level else "no forecast"


def and_list(words: list[str]) -> str:
    return cards.and_list(list(words))


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def number_word(n: int) -> str:
    return ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")[n] if 0 <= n <= 10 else str(n)


# ------------------------------------------------------------------------------ triggers
BASE = {"rise": 30, "storm": 26, "clearing": 22, "weekend": 20, "week": 12}


@dataclass
class Candidate:
    kind: str
    region: str
    spots: list[str]                    # the places it is about; the first is pictured
    score: float
    facts: dict = field(default_factory=dict)

    @property
    def spot(self) -> str:
        return self.spots[0]


def _region_spots(issue: Issue, places: dict[str, Place]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for sid in issue.records:
        p = places.get(sid)
        if p and p.area and p.area not in SKIP_AREAS:
            out.setdefault(p.area, []).append(sid)
    return out


def _pictured_first(sids: list[str], places: dict[str, Place], key) -> list[str]:
    """The places in order of `key`, highest first, a place with a photo before one without."""
    return sorted(sids, key=lambda s: (places[s].photo is None, -key(s), places[s].short))


def candidates(issue: Issue, prev: Issue | None, places: dict[str, Place]) -> list[Candidate]:
    """Everything in this issue worth a post, any region, best first. Nothing here reads the log."""
    out: list[Candidate] = []
    today = issue.day
    recs = issue.records
    for region, sids in _region_spots(issue, places).items():
        live = [s for s in sids if daily(recs[s])]
        if not live:
            continue

        # rise: low or moderate now, high or worse by spills tomorrow or the day after, and the day before's issue
        # did not have it high on that date. A newly forecast rise, not one the region has been told about.
        rising = {}
        for s in live:
            r = recs[s]
            if held(r, s):
                continue
            days = forecast_days(r)
            now = r.get("nowLevel") or (days[0]["level"] if days else None)
            if now not in ("low", "moderate"):
                continue
            for x in days[1:3]:
                if x["level"] in HIGH and (x.get("by") or "").startswith("sewage spills"):
                    was = day_level(prev.records.get(s, {}), x["date"])[0] if prev else None
                    if was not in HIGH:
                        rising[s] = x
                    break
        if rising and (len(rising) >= 2 or len(live) <= 3):
            order = _pictured_first(list(rising), places, lambda s: rising[s].get("score") or 0)
            out.append(Candidate("rise", region, order, BASE["rise"] + 4 * len(rising) + 2 * len(rising) / len(live),
                                 {"days": {s: rising[s] for s in order}, "of": len(live)}))

        # storm: overflows discharging upstream now at three or more places, or at 40% of the region's places
        k = {s: recs[s].get("discharging") or 0 for s in live}
        spilling = [s for s in live if k[s] > 0]
        if (spilling and max(k.values()) >= 2 and len(spilling) / len(live) >= 0.3
                and (len(spilling) >= 3 or len(spilling) / len(live) >= 0.5)):
            order = _pictured_first(spilling, places, lambda s: k[s])
            out.append(Candidate("storm", region, order, BASE["storm"] + 3 * len(spilling) + 4 * len(spilling) / len(live),
                                 {"of": len(live), "k": {s: k[s] for s in order},
                                  "upstream": {s: recs[s].get("upstream") for s in order},
                                  "clears": {s: recs[s].get("clears") for s in order}}))

        # clearing: high or very high now, expected back to low within 36 hours, and every later day low
        clearing = {}
        for s in live:
            r = recs[s]
            at = r.get("clears")
            if held(r, s) or r.get("nowLevel") not in HIGH or not at:
                continue
            t = datetime.fromisoformat(at)
            if not (issue.issued_at < t <= issue.issued_at + timedelta(hours=36)):
                continue
            after = [x for x in forecast_days(r) if x["date"] > t.astimezone(LONDON).date().isoformat()]
            if len(after) >= 2 and all(x["level"] == "low" for x in after):
                clearing[s] = (at, after)
        if clearing:
            order = _pictured_first(list(clearing), places, lambda s: len(clearing[s][1]))
            out.append(Candidate("clearing", region, order, BASE["clearing"] + 3 * len(clearing),
                                 {"clears": {s: clearing[s][0] for s in order},
                                  "after": {s: clearing[s][1] for s in order},
                                  "now": {s: recs[s]["nowLevel"] for s in order}}))

        # weekend (Thursday, Friday) and the week ahead (Sunday): a region with three or more daily places
        wd = today.weekday()
        if wd in (3, 4) and len(live) >= 3:
            sat = (today + timedelta(days=5 - wd)).isoformat()
            sun = (today + timedelta(days=6 - wd)).isoformat()
            worst = {}
            for s in live:
                if held(recs[s], s):
                    continue
                a, b = day_level(recs[s], sat)[0], day_level(recs[s], sun)[0]
                if a in LEVELS and b in LEVELS:
                    worst[s] = (a, b)
            lows = [s for s, (a, b) in worst.items() if a == b == "low"]
            highs = [s for s, (a, b) in worst.items() if a in HIGH or b in HIGH]
            plain = [s for s in sids if recs[s].get("level") == "no overflows"]
            if len(worst) >= 3 and lows and (highs or len(lows) == len(worst)):
                order = _pictured_first(lows, places, lambda s: 0) + _pictured_first(highs, places, lambda s: 0)
                out.append(Candidate("weekend", region, order,
                                     BASE["weekend"] + (6 if wd == 4 else 0) + len(lows) + 2 * len(highs),
                                     {"sat": sat, "sun": sun, "lows": lows, "highs": highs, "plain": plain,
                                      "worst": worst}))
        if today.weekday() == 6 and len(live) >= 3:
            five = {s: [x["level"] for x in forecast_days(recs[s])] for s in live if not held(recs[s], s)}
            lows = [s for s, lv in five.items() if len(lv) == 5 and all(x == "low" for x in lv)]
            ups = [s for s, lv in five.items() if any(x in HIGH for x in lv)]
            if lows:
                order = _pictured_first(lows, places, lambda s: 0) + _pictured_first(ups, places, lambda s: 0)
                out.append(Candidate("week", region, order, BASE["week"] + len(lows),
                                     {"lows": lows, "ups": ups, "of": len(five)}))
    return sorted(out, key=lambda c: -c.score)


# ------------------------------------------------------------------------------ the log and the choice
def load_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text()).get("posts", [])


def save_log(path: Path, posts: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"posts": posts}, indent=1, ensure_ascii=False) + "\n")


def _days_since(entry: dict, today: date) -> int:
    return (today - date.fromisoformat(entry["day"])).days


def blocked(c: Candidate, posts: list[dict], today: date) -> str:
    """Why the log rules this candidate out today, or ''. Only posts made count (MADE): not a held one, not an unpublished test."""
    made = [p for p in posts if p.get("status") in MADE]
    if any(p["day"] == today.isoformat() for p in made):
        return "a post already made today"
    for p in made:
        n = _days_since(p, today)
        if p["region"] == c.region and n < REGION_GAP_DAYS:
            return f"{c.region} had a post {n} day(s) ago"
        if p["region"] == c.region and p["kind"] == c.kind and n < KIND_GAP_DAYS:
            return f"a {c.kind} post for {c.region} {n} day(s) ago"
        if p.get("spot") == c.spot and n < SPOT_GAP_DAYS:
            return f"{c.spot} was pictured {n} day(s) ago"
    return ""


def used_lines(posts: list[dict], today: date) -> set[str]:
    return {ln for p in posts if p.get("status") in MADE and _days_since(p, today) < LINE_MEMORY_DAYS
            for ln in p.get("lines", [])}


def sentences(text: str) -> list[str]:
    """A caption's sentences, compared without case or spacing. A link is a sentence's end, not a break in it."""
    out = []
    for para in text.split("\n"):
        for s in re.split(r"(?<=[.!?/])\s+(?=[A-Z0-9'])", para.strip()):
            s = re.sub(r"\s+", " ", s).strip().lower()
            if s:
                out.append(s)
    return out


# ------------------------------------------------------------------------------ the words
@dataclass
class Post:
    kind: str
    region: str
    spot: str
    day: str
    issue_id: str
    caption: str
    lines: list[str]
    # the picture
    title: str
    sub: str
    lead: str
    lead_level: str | None
    body: str
    strip: list[tuple[str, str | None]]     # (day, level)
    strip_head: str
    photo: dict | None
    big: str
    credit_extra: str = ""


class Held(Exception):
    """No unused wording is left for a sentence the post needs."""


def _pick(options: list[str], used: set[str], seed: int, required: bool = True) -> str:
    """The first option, from a place set by the day, none of whose sentences a recent post used."""
    options = [o for o in options if o]
    n = len(options)
    for i in range(n):
        o = options[(seed + i) % n]
        if not any(s in used for s in sentences(o)):
            used.update(sentences(o))
            return o
    if required:
        raise Held(options[0] if options else "")
    return ""


def url(sid: str) -> str:
    return f"{SITE}/spot/{sid}/"


def clock(iso: str) -> str:
    t = datetime.fromisoformat(iso).astimezone(LONDON)
    h = t.hour % 12 or 12
    return f"{h}{'am' if t.hour < 12 else 'pm'}" if t.minute < 8 else f"{h}:{t.minute:02d}{'am' if t.hour < 12 else 'pm'}"


def strip_of(rec: dict) -> list[tuple[str, str | None]]:
    return [(f"{date.fromisoformat(x['date']):%a}", x.get("level") if x.get("level") in LEVELS else None)
            for x in forecast_days(rec)[:5]]


def picture_name(p: Place) -> tuple[str, str]:
    """The picture's title and the line under it: "Coniston Water (Brown Howe)" is Coniston Water over Brown Howe."""
    if p.short.endswith(")") and " (" in p.short:
        a, b = p.short[:-1].split(" (", 1)
        return a, (f"{b}, {p.river}" if p.river else b)
    return p.short, p.sub


def sunset(lat: float, lon: float, day: date) -> datetime | None:
    """Sunset at a place on a day, in UTC, to a minute or two (NOAA's simple solar position)."""
    import math

    g = 2 * math.pi / 365 * (day.timetuple().tm_yday - 1)
    eq = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                   - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    la = math.radians(lat)
    c = math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(decl)) - math.tan(la) * math.tan(decl)
    if not -1 <= c <= 1:
        return None
    minutes = 720 - 4 * (lon - math.degrees(math.acos(c))) - eq
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(minutes=round(minutes))


def hm(t: datetime) -> str:
    t = t.astimezone(LONDON)
    return f"{t.hour % 12 or 12}:{t.minute:02d}{'am' if t.hour < 12 else 'pm'}"


def water_word(p: Place) -> str:
    return "the river" if p.river else ("the lake" if p.kind == "lake" else "the water")


def possessive(name: str) -> str:
    return "" if name.endswith(")") else (f"{name}'" if name.endswith("s") else f"{name}'s")


def human_lines(p: Place, rec: dict, today: date) -> list[str]:
    """The small human line, in the hand-made posts' manner (14 December): daylight, the drier day, or a word to the
    people still getting in. Most carry the place, a time or a day, so they rarely come round again."""
    out = []
    if p.lat is not None and p.lon is not None:
        s = sunset(p.lat, p.lon, today)
        if s:
            t = hm(s)
            out += [f"Sunset's about {t} at {p.short} today, so an after-work dip means a head torch.",
                    f"It's dark by {t} at {p.short} at the moment, if anyone's still getting in.",
                    f"You've got until about {t} before the light goes at {p.short}.",
                    f"Light's gone by {t} there this week, so it's a lunchtime dip or a torch."]
    days = forecast_days(rec)[1:]
    dry = [x for x in days if x.get("rain") is not None and x["rain"] < 1.5]
    if dry:
        d = date.fromisoformat(dry[0]["date"])
        out += [f"{d:%A} looks like the driest day there, if you can pick your day.",
                f"If you can wait, {d:%A} is the driest day in the forecast at {p.short}."]
    out += ["Fair play to anyone still swimming in this.", "Hats and gloves weather, if you're still going in.",
            "Not one for a long swim at this time of year anyway.", "Hope a few of you are still getting in.",
            "Respect to the winter dippers.", "Bring the flask.",
            f"Not long to the shortest day, if you're counting the light at {p.short}."]
    return out


def site_lines(p: Place, reg: str, n_reg: int, n_all: int) -> list[str]:
    """The site, once, as the hand-made posts say it: "the site I've been building" or "a free site I've been
    building". The address itself goes last, on its own."""
    own = possessive(p.short)
    return [
        f"{own} five days are on the site I've been building, free." if own else "",
        f"The site I've been building has the full five days for {p.short}.",
        f"There's a free site I've been building that does this for {n_all} swim spots.",
        f"If it's any use, the site I've been building has every {reg} spot I cover on it, {n_reg} so far.",
        f"All of {reg} is on the free site I've been building.",
        f"The day-by-day for {p.short} is on the site I've been building.",
        "It comes from a free site I've been building for river and lake swimmers.",
        f"{p.short} has its own page on the site I've been building, with the overflows upstream on a map.",
        "This is from the free site I've been building, which updates a few times a day.",
        f"I've put {reg} on a free site I've been building, {n_reg} spots so far.",
        f"I've been putting {p.short} and spots like it on a free site I've been building.",
        f"The free site I've been building shows where the water from each overflow above {p.short} could be.",
        "It's on a free site I've been building, if you want the other days.",
        f"I keep {p.short} on a free site I've been building, with the forecast for the next five days.",
    ]


def caveat_lines(p: Place, rec: dict, extra: list[str]) -> list[str]:
    rep, up = rec.get("reporting"), rec.get("upstream")
    w = water_word(p)
    return [*extra,
            f"Only {rep} of the {up} overflows upstream report live, so it can miss a spill." if rep and up and rep < up else "",
            f"It's worked out from the rain forecast and the overflows' own data, so nobody's actually tested {w} this week.",
            "Farm runoff isn't in it, so no overflow doesn't mean spotless.",
            "It's a forecast, so check the signs at the water too.",
            "Rain forecasts move about, so it's worth a look again on the day.",
            "It's an estimate from a model, not a water test.",
            "It only counts sewage overflows that are monitored.",
            "Treat it as a rough guide rather than gospel.",
            "It doesn't know about farm runoff or what washes off the roads.",
            "Nobody's sampled the water, it's all worked out from rain and overflow data.",
            "A model can be wrong, so use your own eyes at the water too.",
            f"Nobody's tested {p.short} this week, it's a model working from rain and overflow data.",
            f"It can't see what's coming off the fields around {p.short}, only the sewage overflows."]


def question_lines(p: Place, reg: str, extra: list[str]) -> list[str]:
    return [*extra,
            f"Anyone still getting in at {p.short}?", "How long do you usually give it after heavy rain?",
            "What's your rule after a wet spell?", "Are you still swimming, or waiting for spring?",
            f"Where do you swim in {reg}?", f"Is there a spot in {reg} you'd want on there?",
            "Do you go by the weather, or just whenever you can get in?", "How often are you getting in at the moment?",
            "Do you check anything before you get in, or go by look and smell?",
            f"When did you last swim at {p.short}?", "Does that match what you've seen at the water?",
            "What's the coldest you've swum in so far this winter?",
            "Do you swim the same spot every time, or move about?",
            f"Which spot near {p.short} should I add next?", "How long are you staying in at the moment?",
            "Morning swims or after work?", "Anyone braving it this week?",
            f"Who else swims at {p.short}?", "Do you swim through the winter, or call it a day in October?"]


EXPLAIN = ["An overflow is a pipe that lets untreated sewage into the river when the sewers fill up.",
           "Overflows are the pipes that let sewage out into rivers when the sewers can't cope with the rain.",
           "That's sewage overflows, the pipes that spill when heavy rain fills the sewers.",
           "When the sewers fill with rain, those overflows let untreated sewage out into the water.",
           "Overflows spill when rain fills the sewers, which is why the forecast follows the rain.",
           "The overflows are there to stop sewers backing up into houses, so they open into the river instead.",
           "Sewage overflows only run when the sewers are full, which mostly means heavy rain.",
           "It's the sewage overflows that do it: when the sewers fill, the extra goes straight into the water.",
           "Each overflow is a relief pipe on the sewer that spills into the water when it rains hard.",
           "Overflows are meant for heavy rain only, but a wet week keeps them busy."]


def picture_head(days: list[str]) -> str:
    """'Sewage spill risk this week' while the days are in one week (make.py's heading); else the days named."""
    if not days:
        return "Sewage spill risk this week"
    d = [date.fromisoformat(x) for x in days]
    if d[0].isocalendar()[:2] == d[-1].isocalendar()[:2]:
        return "Sewage spill risk this week"
    return f"Sewage spill risk, {d[0]:%A} to {d[-1]:%A}"


def compose(c: Candidate, issue: Issue, places: dict[str, Place], posts: list[dict]) -> Post:
    """The caption and the picture's words for a candidate, in the hand-made posts' voice (14 December): the useful
    fact first, a small human line, the site once, one caveat, a question about the reader's own swimming, and the
    link last. Raises Held when a needed sentence has no wording a post within LINE_MEMORY_DAYS has not used."""
    today = issue.day
    used = set(used_lines(posts, today))
    seed = today.toordinal() + len(posts)
    p = places[c.spot]
    rec = issue.records[c.spot]
    names = lambda sids: and_list([places[s].short for s in sids])  # noqa: E731
    reg = REGION_WORDS.get(c.region, c.region)
    region_ids = [s for s in issue.records if places.get(s) and places[s].area == c.region]
    n_all = len([s for s in issue.records if daily(issue.records[s])])   # with a daily forecast, the Scottish trial's too
    big, extra, explain = "", "", []
    caveat_extra: list[str] = []
    question_extra: list[str] = []

    if c.kind == "rise":
        x = c.facts["days"][c.spot]
        now = rec.get("nowLevel") or forecast_days(rec)[0]["level"]
        d, dfrom, day = when(x["date"], today), when(x["date"], today, "from"), date.fromisoformat(x["date"])
        lv, rain, up = x["level"], x.get("rain") or 0, rec.get("upstream") or 0
        exp = max(1, round(x.get("expect") or 0))
        opener = _pick([
            f"Heads up if you're swimming at {p.short} this week: it's {risk(now)} today, but the forecast has it at {risk(lv)} {d}.",
            f"{p.short} goes up to {risk(lv)} {d}, with {rain:.0f} mm of rain forecast up {('the ' + p.river) if p.river else 'there'}." if rain >= 2 else "",
            f"If you were planning a dip at {p.short} {d}, the forecast has it at {risk(lv)} by then.",
            f"{p.short} is {risk(now)} at the moment, but that changes {d}: the forecast has it at {risk(lv)}.",
            f"Looks like {p.short} is in for a rough patch, {risk(lv)} {d} after {risk(now)} today.",
        ], used, seed)
        detail = _pick([
            f"There are {up} monitored sewage overflows upstream, and the model expects {number_word(exp)} of them to spill with the rain." if up else "",
            f"About {rain:.0f} mm of rain is forecast there in the two days to {day:%A} midday, and {number_word(exp)} of the {up} overflows upstream are expected to spill." if up and rain >= 2 else "",
            f"It's the rain: {rain:.0f} mm by {day:%A} midday, with {up} sewage overflows upstream." if up and rain >= 2 else "",
        ], used, seed, required=False)
        others = c.spots[1:4]
        more = _pick([f"{names(others)} {'goes' if len(others) == 1 else 'go'} up around the same time." if others else "",
                      f"It's not only {p.short}: {names(others)} {'rises' if len(others) == 1 else 'rise'} too." if others else "",
                      f"Same for {names(others)}." if others else ""], used, seed, required=False)
        explain = EXPLAIN
        lead, lead_level = f"{cards.cap(risk(lv))} {dfrom}", lv
        body = (f"About {rain:.0f} mm of rain is forecast, with {plural(up, 'sewage overflow')} upstream."
                if rain >= 2 and up else f"{plural(up, 'sewage overflow')} upstream, and rain on the way.")
        big = cards.cap(risk(lv))
        question_extra = [f"Anyone planning to get in at {p.short} before {day:%A}?"]

    elif c.kind == "storm":
        k, up = c.facts["k"][c.spot], c.facts["upstream"][c.spot] or c.facts["k"][c.spot]
        n, of = len(c.spots), c.facts["of"]
        t, at = issue.uk, clock(issue.issued_at.isoformat())
        top = max(c.facts["k"].values()) == k
        cl = c.facts["clears"][c.spot]
        ok = bool(cl) and datetime.fromisoformat(cl) > issue.issued_at and all(
            x["level"] == "low" for x in forecast_days(rec)
            if x["date"] >= datetime.fromisoformat(cl).astimezone(LONDON).date().isoformat())
        opener = _pick([
            f"It's been a wet one in {reg}: sewage overflows were running upstream of {n} of the {of} spots I forecast there at {at}.",
            f"{k} of the {up} sewage overflows above {p.short} were spilling at {at} on {t:%A}.",
            f"If you're swimming in {reg} this week, the overflows are busy: {n} of {of} spots had one running upstream at {at}.",
            f"{p.short} had {k} of the {up} overflows upstream spilling at {at}, the most of any spot in {reg}." if top else "",
            f"Sewage overflows were running above {n} of {of} swim spots in {reg} at {at} on {t:%A}, {p.short} among them.",
        ], used, seed)
        detail = _pick([
            f"If they stop now, the model expects {p.short} back to low risk {cards.part_of_day(cl)}." if ok and k > 1 else "",
            f"If it stops now, the model expects {p.short} back to low risk {cards.part_of_day(cl)}." if ok and k == 1 else "",
            f"At {p.short} it was {k} of the {up} upstream." if f"{k} of the {up}" not in opener else "",
        ], used, seed, required=False)
        others = c.spots[1:4]
        more = _pick([f"The others: {names(others)}." if others else "",
                      f"{names(others)} had overflows running upstream too." if others else ""], used, seed, required=False)
        explain = EXPLAIN
        lead, lead_level = f"{k} of {up} overflows upstream spilling", "very high"
        body = (f"If they stop now, low risk {cards.part_of_day(cl)}." if ok else f"At {at} on {t:%A}.")
        big = f"{n} of {of}"
        extra = "Overflows: water companies via the National Storm Overflow Hub, CC BY 4.0."
        caveat_extra = ["Not every overflow has a live monitor, so a quiet one isn't always a dry one."]

    elif c.kind == "clearing":
        at, after, now = c.facts["clears"][c.spot], c.facts["after"][c.spot], c.facts["now"][c.spot]
        part, last = cards.part_of_day(at), date.fromisoformat(after[-1]["date"])
        opener = _pick([
            f"Good news for {p.short}: the spills upstream should have washed through {part}, and it's low risk every day after that.",
            f"If you've been waiting for {p.short}, the model has it back to low risk {part}.",
            f"{p.short} is at {risk(now)} right now, but if nothing new spills it should be back to low risk {part}.",
            f"{p.short} should be back to low risk {part}, and the forecast keeps it there through {last:%A}.",
            f"The spills above {p.short} should have cleared {part}, if nothing new starts.",
        ], used, seed)
        said = "every day after that" in opener or "keeps it there" in opener
        detail = "" if said else _pick([f"After that it's low risk every day through {last:%A}.",
                        f"The rest of the forecast, to {last:%A}, is low risk.",
                        f"Then low risk right through to {last:%A}."], used, seed, required=False)
        others = c.spots[1:4]
        more = _pick([f"{names(others)} {'is' if len(others) == 1 else 'are'} on the way down too." if others else "",
                      f"Same story at {names(others)}." if others else ""], used, seed, required=False)
        explain = EXPLAIN
        lead, lead_level = f"Back to low risk {part}", "low"
        body = f"If nothing new spills upstream, then low risk through {last:%A}."
        big = "Low risk"
        caveat_extra = ["That clear-by time assumes nothing new spills, which this week is a big if.",
                        "The clear-by time assumes no new spill, so check again on the day.",
                        "A new spill would reset it, so have a look again on the morning you go."]

    elif c.kind == "weekend":
        f = c.facts
        lows, highs, plain = f["lows"], f["highs"], [s for s in f["plain"] if s in places]
        show = _pictured_first(lows, places, lambda s: 0)[:4]
        one = len(lows) == 1
        lw = (", ".join(places[s].short for s in show[:3]) + f" and {number_word(len(lows) - 3)} more") if len(lows) > 4 else names(show)
        opener = _pick([
            f"Planning a weekend dip in {reg}? {lw} {'is' if one else 'are'} forecast low risk on both Saturday and Sunday.",
            f"{lw} {'looks' if one else 'look'} low risk for the weekend, if you're swimming in {reg}.",
            f"Good weekend for it in {reg}: {lw} {'is' if one else 'are'} low risk on Saturday and Sunday.",
            f"Low risk on Saturday and Sunday at {lw}.",
            f"The weekend looks low risk at {lw}, of the {len(f['worst'])} spots I forecast in {reg}.",
        ], used, seed)
        hi = highs[:3]
        hl = (lambda s: next(x for x in f["worst"][s] if x in HIGH)) if hi else None
        detail = _pick([
            f"{names(hi)} {'is' if len(hi) == 1 else 'are'} the {'one' if len(hi) == 1 else 'ones'} to watch, at {risk(hl(hi[0]))} on at least one day." if hi else "",
            f"Not {names(hi)} though: {'it goes' if len(hi) == 1 else 'they go'} up to {risk(hl(hi[0]))}." if hi else "",
            f"I'd give {names(hi)} a miss, {'it has' if len(hi) == 1 else 'they have'} {risk(hl(hi[0]))} on at least one of the days." if hi else "",
            f"That's every one of the {len(lows)} places I forecast there." if not hi else "",
        ], used, seed, required=False)
        more = _pick([
            f"{names(plain[:3])} {'has' if len(plain[:3]) == 1 else 'have'} no monitored sewage overflow upstream at all." if plain else "",
            f"There's no monitored overflow at all above {names(plain[:3])}." if plain else "",
        ], used, seed, required=False)
        lead, lead_level = "Low risk on Saturday and Sunday", "low"
        body = (f"{len(lows)} of the {len(f['worst'])} spots with a daily forecast in {reg}." if len(lows) > 1
                else f"The only one of {len(f['worst'])} in {reg}.")
        big = f"{len(lows)} of {len(f['worst'])}"
        caveat_extra = ["It's a forecast two days out, so check again on the morning."]
        question_extra = ["Where are you swimming this weekend?", f"Anyone getting in at {p.short} on Saturday?"]

    elif c.kind == "week":
        f = c.facts
        lows = _pictured_first(f["lows"], places, lambda s: 0)
        last = date.fromisoformat(forecast_days(rec)[-1]["date"])
        lw, one = names(lows[:4]), len(lows[:4]) == 1
        opener = _pick([
            f"A quiet week ahead for {lw}: low risk every day through {last:%A}.",
            f"If you're after a low-risk week in {reg}, {lw} {'stays' if one else 'stay'} low risk every day to {last:%A}.",
            f"The week in {reg}: {lw} {'stays' if one else 'stay'} low risk all five days.",
            f"{lw} {'has' if one else 'have'} low risk on every day of the forecast, through {last:%A}.",
        ], used, seed)
        ups = f["ups"][:3]
        detail = _pick([
            f"{names(ups)} {'has' if len(ups) == 1 else 'have'} at least one day at high risk or above." if ups else "",
            f"{len(lows)} of the {f['of']} places I forecast in {reg} are low risk all week." if len(lows) > 1 else "",
        ], used, seed, required=False)
        more = ""
        lead, lead_level = f"Low risk every day to {last:%A}", "low"
        body = f"{len(lows)} of {f['of']} places in {reg}."
        big = f"{len(lows)} of {f['of']}"
        caveat_extra = ["Five days out, the rain forecast can still change it."]
    else:
        raise ValueError(c.kind)

    human = _pick(human_lines(p, rec, today), used, seed, required=False)
    site = _pick(site_lines(p, reg, len([s for s in region_ids if daily(issue.records[s])]), n_all), used, seed)
    caveat = _pick(caveat_lines(p, rec, caveat_extra), used, seed)
    ask = _pick(question_lines(p, reg, question_extra), used, seed)
    link = url(c.spot)
    paras = [" ".join(x for x in (opener, detail) if x), " ".join(x for x in (more, human) if x), f"{site} {caveat}", ask]
    caption = "\n\n".join(x for x in paras if x)
    if len(caption.split()) < MIN_WORDS and explain:   # short: say what an overflow is
        ex = _pick(explain, used, seed, required=False)
        paras[0] = " ".join(x for x in (paras[0], ex) if x)
        caption = "\n\n".join(x for x in paras if x)
    if len(caption.split()) < MIN_WORDS and human:     # still short: one more human line, of the other sort
        placed = lambda ln: p.short in ln or any(ch.isdigit() for ch in ln)  # noqa: E731
        other = [ln for ln in human_lines(p, rec, today) if placed(ln) != placed(human)]
        paras[1] = " ".join(x for x in (paras[1], _pick(other, used, seed + 3, required=False)) if x)
        caption = "\n\n".join(x for x in paras if x)
    if len(caption.split()) > MAX_WORDS and more:
        caption = "\n\n".join(x for x in [paras[0], human, paras[2], ask] if x)
    check_words(caption, tuple(pl.short for pl in places.values()))
    lines = sentences(caption)   # the prose only: the address goes after, and may come round again
    caption = f"{caption}\n\n{link}"
    title, sub = picture_name(p)
    strip = strip_of(rec)[:4]
    return Post(c.kind, c.region, c.spot, today.isoformat(), issue.issue_id, caption, lines,
                title, sub, lead, lead_level, body, strip,
                picture_head([x["date"] for x in forecast_days(rec)[:4]]), p.photo, big, extra)


BANNED = re.compile(r"\b(safe|clean|all clear|raw sewage|water quality|everything you need)\b", re.I)


def check_words(text: str, names: tuple[str, ...] = ()) -> None:
    """The rules every post keeps (docs/DESIGN.md, "Words"; feedback on posts): no "safe" or "clean", no dashes
    for punctuation, and every level word with "risk" after it."""
    if BANNED.search(text):
        raise ValueError(f"a post may not say {BANNED.search(text)[0]!r}")
    if "—" in text or "–" in text:
        raise ValueError("no dashes in a post")
    for n in sorted(names, key=len, reverse=True):   # a place's own name ("Low Force") is not a level word
        text = text.replace(n, "Place")
    for m in re.finditer(r"\b(very high|low|moderate|high)\b", text, re.I):
        if not re.match(r"\s+(risk|or above)\b", text[m.end():]):
            raise ValueError(f"level word without risk: {text[max(0, m.start() - 30):m.end() + 12]!r}")


def make_post(issue: Issue, prev: Issue | None, places: dict[str, Place], posts: list[dict]) -> tuple[Post | None, list[dict]]:
    """The day's post, if any: the best candidate the log allows and the words allow. Also returns what was looked at
    and why each was passed over, for the dry run's sheet."""
    seen = []
    for c in candidates(issue, prev, places):
        why = blocked(c, posts, issue.day)
        if why:
            seen.append({"kind": c.kind, "region": c.region, "spot": c.spot, "why": why})
            continue
        try:
            return compose(c, issue, places, posts), seen
        except Held as e:
            seen.append({"kind": c.kind, "region": c.region, "spot": c.spot, "why": f"held: no unused wording ({e})"})
        except ValueError as e:   # a caption the word rules refuse is never posted; the next candidate is tried
            log.warning("autopost: %s %s refused: %s", c.kind, c.spot, e)
            seen.append({"kind": c.kind, "region": c.region, "spot": c.spot, "why": f"refused by the word rules ({e})"})
    return None, seen


def log_entry(post: Post, status: str, image: str = "", post_id: str = "") -> dict:
    return {"day": post.day, "issue_id": post.issue_id, "kind": post.kind, "region": post.region, "spot": post.spot,
            "lines": post.lines, "caption": post.caption, "image": image, "status": status, "post_id": post_id}


# ------------------------------------------------------------------------------ the picture
# make.py's layout A and C (swimsignal-private/outreach/posts-2026-12-14/build/make.py, 13 December), drawn with
# Pillow, with the 28 px floor the cards keep (docs/DESIGN.md, "Cards to share").
W, H = 1080, 1350
FIGTREE = cards.FONTS / "Figtree-latin.woff2"
# The redesign's level colours (src/dipcast/site/preview/app.css, --low ... and --k-low ...): mark, then word.
COLOURS = {"low": ("#2f9e5f", "#1d7341"), "moderate": ("#d8980a", "#855a00"), "high": ("#e2622b", "#ad4311"),
           "very high": ("#c2302f", "#a12322"), None: ("#98a2aa", "#4f5a62")}
INK, MUTED, RULE, PALE, TEAL = "#0f1c23", "#56666f", "#dde4e7", "#f2f5f6", "#0b6e78"
PHOTO_HEIGHTS = (700, 660, 620, 580)
PAD = 72


def figtree(size: int, weight: int = 500):
    from PIL import ImageFont

    if size < cards.MIN_PX:
        raise ValueError(f"{size} px is under the {cards.MIN_PX} px floor")
    f = ImageFont.truetype(str(FIGTREE), size)
    f.set_variation_by_axes([weight])
    return f


def _fit(draw, text: str, size: int, weight: int, width: int, floor: int = 56):
    while size > floor and draw.textlength(text, font=figtree(size, weight)) > width:
        size -= 2
    return figtree(size, weight)


def _brand(img, d, x: int, cy: int, colour: str, text: str = SITE) -> int:
    """The mark and the address, centred on cy. Returns the right edge."""
    from PIL import Image

    cards.paste_round(img, Image.open(cards.ICON_PNG), x, cy - 22, 44, 10)
    f = figtree(34, 700)
    d.text((x + 58, cy), text, font=f, fill=colour, anchor="lm")
    return x + 58 + round(d.textlength(text, font=f))


def _foot(img, d, bottom: int, credit: str, colour: str = INK) -> int:
    """make.py's foot: the mark and the address on the left, the credit on the right of the same line (wrapped there,
    right-aligned). Returns the foot's top."""
    fc = figtree(28, 500)
    left = PAD + 58 + round(d.textlength(SITE, font=figtree(34, 700)))
    lines = cards.wrap(d, credit, fc, W - PAD - left - 28) if credit else []
    lh = 36
    top = bottom - max(44, len(lines) * lh)
    _brand(img, d, PAD, top + max(44, len(lines) * lh) // 2, colour)
    for i, ln in enumerate(lines):
        d.text((W - PAD, top + i * lh), ln, font=fc, fill=MUTED, anchor="ra")
    return top


def _strip(d, y: int, head: str, strip: list[tuple[str, str | None]], x0: int = PAD, x1: int = W - PAD) -> int:
    """make.py's strip: its heading, then a column a day with the day, a bar in the level's colour and the word."""
    d.text((x0, y), head, font=_fit(d, head, 30, 700, x1 - x0, 28), fill=INK)
    y += 50
    n, gap = max(len(strip), 1), 14
    cw = (x1 - x0 - gap * (n - 1)) // n
    for i, (day, lv) in enumerate(strip):
        x = x0 + i * (cw + gap)
        d.text((x, y), day, font=figtree(28, 600), fill=MUTED)
        d.rounded_rectangle((x, y + 42, x + cw, y + 54), radius=6, fill=COLOURS[lv][0])
        word = cards.cap(lv) if lv else "None"
        d.text((x, y + 64), word, font=_fit(d, word, 30, 600, cw, 28), fill=COLOURS[lv][1])
    return y + 104


def photo_file(photo: dict, photos_dir: Path, large_dir: Path | None) -> Path | None:
    """The larger copy (scripts/fetch_post_photos.py) where there is one, else the guide's own."""
    for folder in (large_dir, photos_dir):
        if folder and (folder / photo["file"]).exists():
            return folder / photo["file"]
    return None


def draw(post: Post, photos_dir: Path | None = None, large_dir: Path | None = None):
    """The picture: the place's photo over a white panel (make.py's A), or the big-figure card where it has no photo
    (make.py's C). The photo gives up height (PHOTO_HEIGHTS) before the panel's words are cut."""
    photos_dir = photos_dir or ROOT / "guides" / "photos"
    path = photo_file(post.photo, photos_dir, large_dir) if post.photo else None
    if not path:
        return _figure_card(post)
    for h in PHOTO_HEIGHTS:
        try:
            return _photo_card(post, path, post.photo, h)
        except cards.Overflow:
            continue
    raise cards.Overflow(f"{post.spot}: the panel does not fit under the smallest photo")


def _photo_card(post: Post, path: Path, photo: dict, photo_h: int):
    from PIL import Image, ImageDraw, ImageOps

    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)
    img.paste(ImageOps.fit(Image.open(path).convert("RGB"), (W, photo_h), Image.LANCZOS, centering=(0.5, 0.55)), (0, 0))
    credit = f"Photo: {photo['credit']}, {photo.get('licence_name') or 'CC BY-SA 2.0'}"
    if post.credit_extra:
        credit += ". " + post.credit_extra
    y = photo_h + 48
    # the name and, on the same line, the river or the rest of the name (make.py's .top)
    fs = figtree(29, 500)
    sub_w = round(d.textlength(post.sub, font=fs)) if post.sub else 0
    tf = _fit(d, post.title, 84, 700, W - 2 * PAD - (sub_w + 24 if sub_w else 0))
    d.text((PAD, y + 84), post.title, font=tf, fill=INK, anchor="ls")
    if post.sub:
        d.text((W - PAD, y + 84), post.sub, font=fs, fill=MUTED, anchor="rs")
    y += 84 + 24
    lf = _fit(d, post.lead, 46, 700, W - 2 * PAD, 34)
    d.text((PAD, y), post.lead, font=lf, fill=COLOURS.get(post.lead_level, COLOURS[None])[1])
    y += 58
    y = cards.text_block(d, PAD, y + 14, post.body, figtree(30, 500), INK, W - 2 * PAD, gap=3)
    y += 22
    d.rectangle((PAD, y, W - PAD, y), fill=RULE)
    y = _strip(d, y + 28, post.strip_head, post.strip)
    top = _foot(img, d, H - 46, credit)
    if y > top - 20:
        raise cards.Overflow(f"{post.spot}: the panel runs into the foot ({y} > {top - 20})")
    return img


def _figure_card(post: Post):
    """make.py's C: the mark and name over the region, one big figure, a sentence, the days in a white tile."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (W, H), PALE)
    d = ImageDraw.Draw(img)
    _brand(img, d, PAD, 86, INK, "SwimSignal")
    where = cards.cap(REGION_WORDS.get(post.region, post.region).removeprefix("the "))
    d.text((W - PAD, 86), where, font=_fit(d, where, 30, 600, 480, 28), fill=MUTED, anchor="rm")
    y = 200
    d.text((PAD, y), post.big, font=_fit(d, post.big, 240, 800, W - 2 * PAD, 96),
           fill=COLOURS.get(post.lead_level, COLOURS[None])[1])
    y += 270
    y = cards.text_block(d, PAD, y, f"{post.title}: {post.lead[:1].lower() + post.lead[1:]}.", figtree(46, 500), INK,
                         W - 2 * PAD, gap=8)
    tile = y + 40
    d.rounded_rectangle((PAD, tile, W - PAD, tile + 260), radius=24, fill="#ffffff")
    _strip(d, tile + 36, post.strip_head, post.strip, PAD + 40, W - PAD - 40)
    y = tile + 260
    top = _foot(img, d, H - 56, post.credit_extra, TEAL)
    if y > top - 20:
        raise cards.Overflow(f"{post.spot}: the card runs into the foot ({y} > {top - 20})")
    return img


# ------------------------------------------------------------------------------ posting (off)
def posting_on(env=None) -> bool:
    """Posting runs only when DIPCAST_AUTOPOST is "page" and a Page id and token are set. Nothing sets it."""
    env = os.environ if env is None else env
    return env.get("DIPCAST_AUTOPOST") == "page" and bool(env.get("FB_PAGE_ID")) and bool(env.get("FB_PAGE_TOKEN"))


def post_photo(png: bytes, caption: str, page_id: str, token: str, opener=urllib.request.urlopen,
               published: bool = True) -> str:
    """One photo post to the Page (Graph API POST /{page-id}/photos, a file sent as multipart form data, with
    `caption` and `published`). Returns the post's id. The token goes in the form body, never in the address.
    published=False makes a photo only the Page's admins see: a first test of a new token."""
    if not posting_on():
        raise RuntimeError("posting is off: DIPCAST_AUTOPOST is not 'page'")
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in (("caption", caption), ("published", "true" if published else "false"), ("access_token", token)):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="source"; filename="post.png"\r\n'
                  "Content-Type: image/png\r\n\r\n").encode() + png + b"\r\n")
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(f"https://graph.facebook.com/{GRAPH_VERSION}/{page_id}/photos", data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with opener(req, timeout=60) as r:
        got = json.loads(r.read())
    return got.get("post_id") or got["id"]


def digest(png: bytes) -> str:
    return hashlib.sha256(png).hexdigest()[:12]
