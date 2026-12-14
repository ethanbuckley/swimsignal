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
from datetime import date, datetime, timedelta
from pathlib import Path

from dipcast import cards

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
MAX_WORDS = 125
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
                             river, hero_photos.hero((got.get(r["id"]) or {}).get("photos")))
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


def held(rec: dict) -> bool:
    """A level held by a rating or official advice, not by spills: not news when it is high."""
    return bool(rec.get("official")) or any(x.get("by") == "rated poor" for x in forecast_days(rec))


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
            if held(r):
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
            if held(r) or r.get("nowLevel") not in HIGH or not at:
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
                if held(recs[s]):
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
            five = {s: [x["level"] for x in forecast_days(recs[s])] for s in live if not held(recs[s])}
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


def compose(c: Candidate, issue: Issue, places: dict[str, Place], posts: list[dict]) -> Post:
    """The caption and the picture's words for a candidate. Raises Held when a needed sentence has no wording that a
    post within LINE_MEMORY_DAYS has not used."""
    today = issue.day
    used = set(used_lines(posts, today))
    seed = today.toordinal() + len(posts)
    p = places[c.spot]
    rec = issue.records[c.spot]
    names = lambda sids: and_list([places[s].short for s in sids])  # noqa: E731
    reg = REGION_WORDS.get(c.region, c.region)
    link = url(c.spot)
    big = ""
    extra = ""

    if c.kind == "rise":
        x = c.facts["days"][c.spot]
        now = rec.get("nowLevel") or forecast_days(rec)[0]["level"]
        d = when(x["date"], today)
        dfrom = when(x["date"], today, "from")
        lv = x["level"]
        exp = max(1, round(x.get("expect") or 0))
        up = rec.get("upstream") or 0
        opener = _pick([
            f"{p.short} is {risk(now)} {'today' if now == 'low' else 'at the moment'}, but the forecast has it at {risk(lv)} {d}.",
            f"Heads up if you swim at {p.short}: the sewage spill risk goes up to {lv} {d}.",
            f"{p.short} is {risk(now)} {'today' if now == 'low' else 'for now'}. By {date.fromisoformat(x['date']):%A} the forecast has it at {risk(lv)}.",
        ], used, seed)
        rain = x.get("rain")
        detail = _pick([
            (f"About {rain:.0f} mm of rain is forecast there in the two days to {date.fromisoformat(x['date']):%A} midday, "
             f"and the model expects {number_word(exp)} of the {up} monitored overflows upstream to spill.") if rain and up else "",
            (f"It's the rain: {rain:.0f} mm forecast by {date.fromisoformat(x['date']):%A} midday, with "
             f"{plural(up, 'monitored sewage overflow')} upstream.") if rain and up else "",
            f"Rain is forecast and {plural(up, 'sewage overflow')} upstream {'is' if up == 1 else 'are'} monitored." if up else "",
        ], used, seed, required=False)
        others = [s for s in c.spots[1:4]]
        useful = _pick([
            f"{names(others)} {'goes' if len(others) == 1 else 'go'} up too." if others else "",
            f"It's not only {p.short}: {names(others)} {'rises' if len(others) == 1 else 'rise'} as well." if others else "",
        ], used, seed, required=False)
        lead, lead_level = f"{cards.cap(risk(lv))} {dfrom}", lv
        body = (f"About {rain:.0f} mm of rain is forecast, with {plural(up, 'monitored overflow')} upstream."
                if rain and up else "Rain is forecast upstream.")
        big = cards.cap(risk(lv))
        question = [f"Anyone planning to get in at {p.short} this week?", "What's your rule after a wet spell?",
                    "How long do you usually leave it after heavy rain?", f"Who's still swimming in {reg}?",
                    "Does this match what you see at the water after rain?"]
        caveats = ["Rain forecasts shift, so it's worth checking again on the day.",
                   "It's a forecast from the rain and the overflows' own data, so nobody has tested the water.",
                   f"That's a model, not a sample of the {('river' if p.river else 'water')}.",
                   "It works from the rain forecast, so a day or two out it can still move."]

    elif c.kind == "storm":
        k, up = c.facts["k"][c.spot], c.facts["upstream"][c.spot] or c.facts["k"][c.spot]
        n, of = len(c.spots), c.facts["of"]
        t = issue.uk
        opener = _pick([
            f"Sewage overflows were discharging upstream of {n} of the {of} places I forecast in {reg} at {clock(issue.issued_at.isoformat())} {t:%A}.",
            f"It's a wet one in {reg}: at {n} of {of} swim spots there, an overflow upstream was discharging this {'evening' if t.hour >= 17 else 'afternoon'}.",
            f"{cards.cap(number_word(n))} of the {of} swim spots I cover in {reg} had a sewage overflow running upstream at {clock(issue.issued_at.isoformat())}.",
        ], used, seed)
        cl = c.facts["clears"][c.spot]
        clear = ""
        # Said only where the days from then on are low too: the clear time is right now's spills alone, and a
        # day's level after it can still be up from rain to come; the strip would then say otherwise.
        if cl and datetime.fromisoformat(cl) > issue.issued_at and all(
                x["level"] == "low" for x in forecast_days(rec)
                if x["date"] >= datetime.fromisoformat(cl).astimezone(LONDON).date().isoformat()):
            clear = f" If {'it stops' if k == 1 else 'they stop'} now, the model expects {p.short} back to low risk {cards.part_of_day(cl)}."
        detail = _pick([
            f"At {p.short}, {k} of the {up} monitored overflows upstream {'was' if k == 1 else 'were'} running.{clear}",
            f"{p.short} has the most: {k} of {up} upstream.{clear}",
        ], used, seed, required=False)
        others = c.spots[1:4]
        useful = _pick([f"The others: {names(others)}." if others else "",
                        f"Also {names(others)}." if others else ""], used, seed, required=False)
        lead, lead_level = f"{k} of {up} overflows upstream running", "very high"
        body = (f"Water from them should have passed {cards.part_of_day(cl)}, if they stop now." if clear else
                f"At {clock(issue.issued_at.isoformat())} on {t:%A}.")
        big = f"{n} of {of}"
        extra = cards.OVERFLOW_CREDIT.split(". ")[0] + "."
        question = ["How long do you usually leave it after heavy rain?", f"Anyone been in at {p.short} lately?",
                    "Do you check before you go in, or go by how the water looks?", f"Who's still dipping in {reg}?"]
        caveats = ["Not every overflow has a live monitor, so a quiet one isn't always a dry one.",
                   "It counts monitored overflows only, so farm runoff and the like aren't in it.",
                   "The overflow data comes from the water companies, a few minutes behind at best."]

    elif c.kind == "clearing":
        at = c.facts["clears"][c.spot]
        after = c.facts["after"][c.spot]
        now = c.facts["now"][c.spot]
        last = date.fromisoformat(after[-1]["date"])
        opener = _pick([
            f"Good news for {p.short}: the spills upstream should have washed through {cards.part_of_day(at)}, and the forecast stays low risk after that.",
            f"{p.short} is at {risk(now)} right now after spills upstream. If nothing new spills, it should be back to low risk {cards.part_of_day(at)}.",
            f"If you've been waiting for {p.short}, the model has it back to low risk {cards.part_of_day(at)}.",
        ], used, seed)
        detail = _pick([
            f"Then it's low risk every day through {last:%A}.",
            f"The rest of the forecast, to {last:%A}, is low risk.",
        ], used, seed, required=False)
        others = c.spots[1:4]
        useful = _pick([f"{names(others)} {'is' if len(others) == 1 else 'are'} on the way down too." if others else "",
                        f"Same story at {names(others)}." if others else ""], used, seed, required=False)
        lead, lead_level = f"Back to low risk {cards.part_of_day(at)}", "low"
        body = f"If nothing new spills upstream, then low risk through {last:%A}."
        big = "Low risk"
        question = [f"Anyone heading to {p.short} this week?", "Who's been waiting for the water to settle?",
                    "How long do you usually give it after a wet spell?", "What's your rule after rain?"]
        caveats = ["That time assumes nothing new spills, which in December is a big if.",
                   "The clear-by time is a model's, and it assumes no new spill.",
                   "A new spill would reset it, so check again on the day."]

    elif c.kind == "weekend":
        f = c.facts
        lows, highs, plain = f["lows"], f["highs"], [s for s in f["plain"] if s in places]
        show_lows = _pictured_first(lows, places, lambda s: 0)[:4]
        more = len(lows) - len(show_lows)
        lw = (", ".join(places[s].short for s in show_lows[:3]) + f" and {number_word(len(lows) - 3)} more") if more else names(show_lows)
        one = len(lows) == 1
        opener = _pick([
            f"{cards.cap(reg)} this weekend: {lw} {'looks' if one else 'look'} low risk on both Saturday and Sunday.",
            f"Planning a weekend dip in {reg}? {lw} {'is' if one else 'are'} forecast low risk both days.",
            f"Low risk on Saturday and Sunday at {lw}, if you're swimming in {reg} this weekend.",
        ], used, seed)
        hi = highs[:3]
        hl = lambda s: next(x for x in f["worst"][s] if x in HIGH)  # noqa: E731
        detail = _pick([
            f"{names(hi)} {'is' if len(hi) == 1 else 'are'} the {'one' if len(hi) == 1 else 'ones'} to watch, at {risk(hl(hi[0]))} on at least one day." if hi else "",
            f"Not {names(hi)} though: {'it goes' if len(hi) == 1 else 'they go'} up to {risk(hl(hi[0]))}." if hi else "",
            f"That's every one of the {len(lows)} places I forecast there." if not hi else "",
        ], used, seed, required=False)
        useful = _pick([
            f"{names(plain[:3])} {'has' if len(plain[:3]) == 1 else 'have'} no monitored sewage overflow upstream at all." if plain else "",
        ], used, seed, required=False)
        lead, lead_level = "Low risk on Saturday and Sunday", "low"
        body = (f"{len(lows)} of the {len(f['worst'])} places with a daily forecast in {reg}."
                if len(lows) > 1 else f"The only one of {len(f['worst'])} in {reg}.")
        big = f"{len(lows)} of {len(f['worst'])}"
        link = url(c.spot)
        question = ["Where are you swimming this weekend?", f"Anyone getting in at {p.short} on Saturday?",
                    "Getting in this weekend, or waiting for warmer days?", f"Which spot in {reg} should I add next?"]
        caveats = ["It's a forecast two days out, so check again on the morning.",
                   "It's a model from rain and overflow data, not a water test.",
                   "No monitored overflow doesn't mean spotless; farm runoff isn't in it."]

    elif c.kind == "week":
        f = c.facts
        lows = _pictured_first(f["lows"], places, lambda s: 0)
        last = date.fromisoformat(forecast_days(rec)[-1]["date"])
        opener = _pick([
            f"The week ahead in {reg}: {names(lows[:4])} {'stays' if len(lows[:4]) == 1 else 'stay'} low risk every day through {last:%A}.",
            f"A quiet week in the forecast for {names(lows[:4])}: low risk every day to {last:%A}.",
        ], used, seed)
        ups = f["ups"][:3]
        detail = _pick([
            f"{names(ups)} {'has' if len(ups) == 1 else 'have'} at least one day at high risk or above." if ups else "",
            f"{len(lows)} of the {f['of']} places I forecast in {reg} are low risk all week." if len(lows) > 1 else "",
        ], used, seed, required=False)
        useful = ""
        lead, lead_level = f"Low risk every day to {last:%A}", "low"
        body = f"{len(lows)} of {f['of']} places in {reg}."
        big = f"{len(lows)} of {f['of']}"
        question = [f"Who's swimming in {reg} this week?", "Do you swim through winter, or wait for spring?",
                    f"Is there a spot in {reg} I'm missing?"]
        caveats = ["Five days out, the rain forecast can still change it.",
                   "It's a model from rain and overflow data, not a water test."]
    else:
        raise ValueError(c.kind)

    site = _pick([
        f"Five days for {p.short} on the free site I've been building: {link}",
        f"{p.short}'s page has the full five days, free: {link}" if not p.short.endswith(")") else "",
        f"If you want to check your bit of {p.river} first: {link}" if p.river else "",
        f"Free to look at, no sign-up: {link}",
        f"The day-by-day is here: {link}",
        f"I keep a free forecast for it, updated a few times a day: {link}",
        f"More on {p.short} here: {link}",
    ], used, seed)
    caveat = _pick(caveats, used, seed)
    ask = _pick(question, used, seed)
    paras = [" ".join(x for x in (opener, detail) if x), useful, f"{site} {caveat}", ask]
    caption = "\n\n".join(x for x in paras if x)
    if len(caption.split()) > MAX_WORDS and useful:
        caption = "\n\n".join(x for x in paras if x and x != useful)
    check_words(caption)
    return Post(c.kind, c.region, c.spot, today.isoformat(), issue.issue_id, caption, sentences(caption),
                *picture_name(p), lead, lead_level, body, strip_of(rec),
                f"Sewage spill risk at {p.short}", p.photo, big, extra)


BANNED = re.compile(r"\b(safe|clean|all clear|raw sewage|water quality|everything you need)\b", re.I)


def check_words(text: str) -> None:
    """The rules every post keeps (docs/DESIGN.md, "Words"; feedback on posts): no "safe" or "clean", no dashes
    for punctuation, and every level word with "risk" after it."""
    if BANNED.search(text):
        raise ValueError(f"a post may not say {BANNED.search(text)[0]!r}")
    if "—" in text or "–" in text:
        raise ValueError("no dashes in a post")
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
    return None, seen


def log_entry(post: Post, status: str, image: str = "", post_id: str = "") -> dict:
    return {"day": post.day, "issue_id": post.issue_id, "kind": post.kind, "region": post.region, "spot": post.spot,
            "lines": post.lines, "caption": post.caption, "image": image, "status": status, "post_id": post_id}


# ------------------------------------------------------------------------------ the picture
W, H = 1080, 1350
FIGTREE = cards.FONTS / "Figtree-latin.woff2"
# The redesign's level colours (src/dipcast/site/preview/app.css, --low ... and --k-low ...): mark, then word.
COLOURS = {"low": ("#2f9e5f", "#1d7341"), "moderate": ("#d8980a", "#855a00"), "high": ("#e2622b", "#ad4311"),
           "very high": ("#c2302f", "#a12322"), None: ("#98a2aa", "#4f5a62")}
INK, MUTED, RULE, PALE, TEAL = "#0f1c23", "#56666f", "#dde4e7", "#f2f5f6", "#0b6e78"
PHOTO_HEIGHTS = (640, 600, 560, 520)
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
        size -= 4
    return figtree(size, weight)


def _foot(img, draw, y_bottom: int, credit: str) -> int:
    """The address with the mark, then the credit under it, drawn up from y_bottom. Returns the top."""
    from PIL import Image

    fc = figtree(28, 500)
    lines = cards.wrap(draw, credit, fc, W - 2 * PAD) if credit else []
    y = y_bottom - len(lines) * 36
    for i, ln in enumerate(lines):
        draw.text((PAD, y + i * 36), ln, font=fc, fill=MUTED)
    top = y - 14 - 56
    cards.paste_round(img, Image.open(cards.ICON_PNG), PAD, top, 52, 12)
    draw.text((PAD + 68, top + 26), SITE, font=figtree(36, 700), fill=TEAL, anchor="lm")
    return top


def _strip(draw, img, y: int, head: str, strip: list[tuple[str, str | None]]) -> int:
    draw.text((PAD, y), head, font=_fit(draw, head, 32, 700, W - 2 * PAD, 28), fill=INK)
    y += 50
    n = max(len(strip), 1)
    gap = 14
    cw = (W - 2 * PAD - gap * (n - 1)) // n
    for i, (d, lv) in enumerate(strip):
        x = PAD + i * (cw + gap)
        draw.text((x, y), d, font=figtree(28, 600), fill=MUTED)
        draw.rounded_rectangle((x, y + 42, x + cw, y + 54), radius=6, fill=COLOURS[lv][0])
        word = cards.cap(lv) if lv else "None"
        draw.text((x, y + 64), word, font=_fit(draw, word, 30, 600, cw, 28), fill=COLOURS[lv][1])
    return y + 104


def draw(post: Post, photos_dir: Path | None = None):
    """The picture: the place's photo over a white panel, or the big-figure card where it has no photo. The photo
    gives up height (PHOTO_HEIGHTS) before the panel's words are cut."""
    photos_dir = photos_dir or ROOT / "guides" / "photos"
    photo = post.photo if post.photo and (photos_dir / post.photo["file"]).exists() else None
    if not photo:
        return _figure_card(post)
    for h in PHOTO_HEIGHTS:
        try:
            return _photo_card(post, photos_dir / photo["file"], photo, h)
        except cards.Overflow:
            continue
    raise cards.Overflow(f"{post.spot}: the panel does not fit under the smallest photo")


def _photo_card(post: Post, path: Path, photo: dict, photo_h: int):
    from PIL import Image, ImageDraw, ImageOps

    img = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(img)
    src = Image.open(path).convert("RGB")
    img.paste(ImageOps.fit(src, (W, photo_h), Image.LANCZOS, centering=(0.5, 0.55)), (0, 0))
    credit = f"Photo: {photo['credit']}, Geograph, {photo.get('licence_name') or 'CC BY-SA 2.0'}."
    if post.credit_extra:
        credit += " " + post.credit_extra
    y = photo_h + 44
    d.text((PAD, y), post.title, font=_fit(d, post.title, 80, 800, W - 2 * PAD), fill=INK)
    y += 92
    if post.sub:
        d.text((PAD, y), post.sub, font=_fit(d, post.sub, 30, 500, W - 2 * PAD, 28), fill=MUTED)
        y += 46
    lf = _fit(d, post.lead, 46, 700, W - 2 * PAD, 34)
    d.text((PAD, y + 6), post.lead, font=lf, fill=COLOURS.get(post.lead_level, COLOURS[None])[1])
    y += 66
    y = cards.text_block(d, PAD, y, post.body, figtree(30, 500), INK, W - 2 * PAD, gap=4)
    y += 18
    d.rectangle((PAD, y, W - PAD, y + 1), fill=RULE)
    y = _strip(d, img, y + 26, post.strip_head, post.strip)
    top = _foot(img, d, H - 44, credit)
    if y > top - 20:
        raise cards.Overflow(f"{post.spot}: the panel runs into the foot ({y} > {top - 20})")
    return img


def _figure_card(post: Post):
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (W, H), PALE)
    d = ImageDraw.Draw(img)
    cards.paste_round(img, Image.open(cards.ICON_PNG), PAD, 64, 52, 12)
    d.text((PAD + 68, 90), "SwimSignal", font=figtree(36, 700), fill=INK, anchor="lm")
    where = cards.cap(REGION_WORDS.get(post.region, post.region).removeprefix("the "))
    d.text((W - PAD, 90), where, font=_fit(d, where, 30, 600, 480, 28), fill=MUTED, anchor="rm")
    y = 190
    d.text((PAD, y), post.big, font=_fit(d, post.big, 200, 800, W - 2 * PAD, 96),
           fill=COLOURS.get(post.lead_level, COLOURS[None])[1])
    y += 230
    y = cards.text_block(d, PAD, y, f"{post.title}: {post.lead[:1].lower() + post.lead[1:]}.", figtree(44, 600), INK,
                         W - 2 * PAD, gap=6)
    y = cards.text_block(d, PAD, y + 8, post.body, figtree(32, 500), MUTED, W - 2 * PAD, gap=4)
    tile_top = y + 30
    d.rounded_rectangle((PAD - 24, tile_top, W - PAD + 24, tile_top + 240), radius=24, fill="#ffffff")
    _strip(d, img, tile_top + 32, post.strip_head, post.strip)
    y = tile_top + 240
    top = _foot(img, d, H - 52, post.credit_extra)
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
