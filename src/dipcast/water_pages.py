"""A page for each bathing water outside the forecast, water/<id>/ (docs/OPPORTUNITIES-2026-12.md, item 3; Ethan's
yes, 4 Dec 2026). The coverage page holds about 900 waters as rows folded inside five lists, in one page of over a
megabyte: a row has no address, so it cannot be linked, shared or found by a search for the beach's name.

A page prints the row's own lines (each directory's `card_lines`, which its row on the coverage page prints too, so
the two cannot differ), the notes that say what those lines are, the official link and the source's credit. It adds
no figure of its own. No level, no forecast, no chance, and no colour. SwimSignal forecasts none of these waters, except
where a forecast place is the same water under the same id (forecast_place): the Scotland trial lists three of SEPA's
bathing waters. Their pages link that place's page instead of saying there is no forecast (11 December 2026).

Kill rule, stated before the pages went live: fewer than 50 visits to water/ in July 2027 and the pages fold back
into the coverage page.
"""

from __future__ import annotations

import json
import math
import re
from datetime import UTC, date, datetime
from html import escape, unescape
from pathlib import Path
from zoneinfo import ZoneInfo

from dipcast import (coastal, coastal_spills, ireland, lifeguards, northern_ireland, rain_history, scotland, scotland_spills, sea_temp, spill_forecast, tide_gauge,
                     tide_stream, typical, wales, wavenet)
from dipcast.coastal import when
from dipcast.profile import share_tags

TEMPLATE = Path(__file__).parent / "site" / "water.html"
SLOT = re.compile(r"\{\{(\w+)\}\}")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")   # a source's id that can be a folder name; any other gets no page
FOLDER = "water"
TAG = re.compile(r"<[^>]+>")

# Official advice past its expiry says so, as on the coverage page (its script, the same two lines): a page can be
# read long after the build that wrote it.
MARKS = '<link rel="stylesheet" href="preview/marks.css"><script src="preview/marks.js"></script>'
EXPIRY_SCRIPT = ("<script>for (const a of document.querySelectorAll('[data-advice-expires]')) "
                 "if (Date.now() >= Date.parse(a.dataset.adviceExpires)) "
                 "a.textContent = 'This EA advice has expired; check the official profile';</script>")

# The tide rows (tide_gauge.section) and the sea temperature (sea_temp.day_data) are written from the build's day. From
# midnight until the next build that day has passed: the rows before the reader's own day go, the hidden next row shows,
# and the sea line is said again from the reader's day, as the swimmer pages move a spot's days (levels.js, readerDay).
# Where every row has passed (a page many days old), the dated rows stay as written (11 December 2026).
DAY_SCRIPT = """<script>(() => {
  const n = new Date(), today = `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, '0')}-${String(n.getDate()).padStart(2, '0')}`;
  for (const ul of document.querySelectorAll('ul[data-days]')) {
    const rows = [...ul.querySelectorAll('li[data-day]')], kept = rows.filter(li => li.dataset.day >= today);
    if (!kept.length || kept.length === rows.length) continue;
    rows.forEach(li => { if (li.dataset.day < today) li.remove(); });
    kept.forEach((li, i) => { li.hidden = i >= +ul.dataset.days; });
  }
  const day = (iso, o) => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', o);
  for (const el of document.querySelectorAll('[data-sea]')) {
    const s = JSON.parse(el.dataset.sea), days = s.days.filter(x => x[0] >= today);
    if (!days.length || days.length === s.days.length) continue;
    el.textContent = `Sea about ${days[0][1]} °C on ${day(days[0][0], { weekday: 'short', day: 'numeric', month: 'short' })} ${s.what}`
      + (days.length > 1 ? ` Next days: ${days.slice(1).map(x => `${day(x[0], { weekday: 'short' })} ${x[1]} °C`).join(', ')}.` : '') + ` ${s.note}`;
  }
})();</script>"""

# Wildlife recorded nearby's map menus (preview/wildlife.js), inline as the page's other scripts are: the same file a
# place's page loads, read once.
WILDLIFE_JS = Path(__file__).parent / "site" / "preview" / "wildlife.js"


def wildlife_script() -> str:
    try:
        return "<script>" + WILDLIFE_JS.read_text().replace("</script", "<\\/script") + "</script>"
    except OSError:
        return ""


# Each directory: its name on the page, the agency in short and in full, what its official page is called, the key
# of that page's address in a site, and the coverage page's fold that lists it.
NATIONS = {
    "england": {"place": "England", "agency": "the Environment Agency", "short": "EA",
                "official": "the Environment Agency's bathing water profile", "href": "profile",
                "fold": "coastal-directory", "all": "Every coastal and estuary bathing water in England"},
    "wales": {"place": "Wales", "agency": "Natural Resources Wales", "short": "NRW",
              "official": "Natural Resources Wales's bathing water profile", "href": "profile",
              "fold": "wales-directory", "all": "Every bathing water in Wales"},
    "scotland": {"place": "Scotland", "agency": "the Scottish Environment Protection Agency", "short": "SEPA",
                 "official": "the Scottish Environment Protection Agency's page", "href": "page",
                 "fold": "scotland-directory", "all": "Every bathing water in Scotland"},
    "ireland": {"place": "the Republic of Ireland", "agency": "the Environmental Protection Agency", "short": "EPA",
                "official": "beaches.ie, the Environmental Protection Agency's site", "href": "page",
                "fold": "ireland-directory", "all": "Every bathing water in the Republic of Ireland"},
    "northern_ireland": {"place": "Northern Ireland", "agency": "DAERA", "short": "DAERA",
                         "official": "DAERA's bathing water profile", "href": "profile",
                         "fold": "ni-directory", "all": "Every bathing water in Northern Ireland"},
}


def forecast_place(site: dict, spots: list[dict] | None) -> dict | None:
    """The forecast place that is this water, or None: a place with the water's own id (or 'bw-' and it, an English
    bathing water's place id). The Scotland trial lists Dores, Loch Morlich and Luss Bay under SEPA's ids
    (spots-scotland.csv, source "sepa"). England's directory holds only its coast and estuaries, and no place there is
    one of them (11 December 2026). By id, not by distance: the nearest other place is 1.8 km from a water (the River
    Dart at Dartington, above the Dart Estuary's Steamer Quay), a different water."""
    own = {site.get("id"), f'bw-{site.get("id")}'}
    return next((p for p in spots or [] if p.get("id") in own and p.get("name")), None)


# The trial's own sentence, as the coverage page says it (docs/DESIGN.md, "The coverage and method pages agree with the
# site", 1 December 2026).
TRIAL_WORDS = ("SwimSignal's Scottish places are a trial: checked on Scottish Water's past records, not yet confirmed "
               "on live data.")
# The dateline's end: the share card reads it from the page (water_cards.foot).
NOT_FORECAST, FORECAST, TRIAL_FORECAST = "not forecast by SwimSignal", "forecast by SwimSignal", "trial forecast by SwimSignal"


# What stands against swimming at an official water, by its id: printed straight after the opening words, so a
# designation is not read as permission. Read 2 January 2027.
ACCESS = {
    "ukl2400-38620": (   # The Warren, Hay-on-Wye
        "<strong>Access: being an official bathing water does not give permission to swim.</strong> When the Welsh "
        "Government designated The Warren in June 2024, it said the owner needs consent from Natural Resources Wales to "
        "allow bathing, because the site is protected for wildlife, and that there was none. The owner, the Hay Warren "
        "Trust, did not support the designation. We have found nothing newer. "
        '<a href="https://www.gov.wales/written-statement-designation-warren-bathing-water">Welsh Government statement</a> '
        'and <a href="https://www.gov.wales/bathing-water-review-wales-2024-summary-response-html">consultation summary</a>.'),
}


def opening(nation: str, site: dict, place: dict | None = None, sea: bool = False) -> list[str]:
    """opening_words, then the water's access line if it has one."""
    access = ACCESS.get(site.get("id"))
    return opening_words(nation, site, place, sea) + ([f'<p class="official">{access}</p>'] if access else [])


def opening_words(nation: str, site: dict, place: dict | None = None, sea: bool = False) -> list[str]:
    """The dateline and the opening words, on the prose page and the tiled one alike. With a forecast place that is
    this water (forecast_place), they say SwimSignal forecasts it, link the place's page, and keep the trial's words;
    no level is given, since a level changes by the day and this page is written once a build. sea: the page shows waves
    and wind ahead (coast_hours.py), so the words say which forecast is missing, and its fold says whose each part is."""
    n = NATIONS[nation]
    kind = "Bathing water" if designated(nation, site) else "Monitored water"
    below = (f'Below is what {escape(n["agency"])} publishes for it, with dates, and any line SwimSignal has worked out '
             'itself, which says so. None of it is a forecast or a test of today\'s water: check the official page and '
             'the signs at the water before you swim.')
    if sea and not place:   # short, with the official page's link in it (water_tiles.main leaves out the line for one)
        return [f'<p class="dateline">{kind} in {escape(n["place"])}</p>',
                f'<p class="official">No pollution forecast here. Check <a href="{escape(official_href(nation, site), quote=True)}">'
                f'{escape(n["official"])}</a> and the signs.</p>']
    if not place:
        return [f'<p class="dateline">{kind} in {escape(n["place"])} · {NOT_FORECAST}</p>',
                f'<p>SwimSignal makes no forecast for this water. {below}</p>']
    if spill_forecast.none_here(place):   # listed, with a page of its own, and nothing to forecast there (Loch Morlich)
        return [f'<p class="dateline">{kind} in {escape(n["place"])} · {NOT_FORECAST}</p>',
                '<p>SwimSignal has a page for this water, '
                f'<a href="spot/{escape(place["id"], quote=True)}/">{escape(place["name"])}</a>, but no pollution forecast: '
                'it found no monitored storm overflow upstream. Other risks apply: algae, wildlife, runoff and bathers.</p>',
                f'<p>{below}</p>']
    trial = place.get("trial") == "scotland"
    return [f'<p class="dateline">{kind} in {escape(n["place"])} · {TRIAL_FORECAST if trial else FORECAST}</p>',
            '<p>SwimSignal forecasts this water. The pollution risk for the next five days is on its page, '
            f'<a href="spot/{escape(place["id"], quote=True)}/">{escape(place["name"])}</a>. '
            + (f'{TRIAL_WORDS} ' if trial else '') + 'A forecast, not a water test.</p>',
            f'<p>{below}</p>']


def has_page(site: dict) -> bool:
    return bool(ID.fullmatch(str(site.get("id") or "")))


def path(site: dict) -> str:
    """The page's address from the site's root: 'water/ukk3105-34500/'."""
    return f'{FOLDER}/{site["id"]}/'


def row_link(site: dict) -> list[str]:
    """The last lines of a directory row on the coverage page: the tide's stream where the water's page draws it
    (tide_stream.row_line), then the link to the water's own page. None where the id cannot be a folder name. The
    row's name stays the link to the official page."""
    if not has_page(site):
        return []
    return [*tide_stream.row_line(site["id"], path(site)),
            f'<a class="own-page" href="{escape(path(site), quote=True)}">This water\'s own page</a>']


def lines(nation: str, site: dict, snapshot: dict) -> list[str]:
    """The water's lines as its row on the coverage page prints them, HTML."""
    if nation == "england":
        return coastal.card_lines(site, snapshot, coastal.advice_unavailable(snapshot))
    if nation == "wales":
        return wales.card_lines(site, snapshot)
    if nation == "scotland":
        return scotland.card_lines(site)
    if nation == "ireland":
        return ireland.card_lines(site, snapshot)
    if nation == "northern_ireland":
        return northern_ireland.card_lines(site, snapshot)
    raise ValueError(f"no directory called {nation!r}")


def notes(nation: str, site: dict, snapshot: dict) -> list[str]:
    """What the lines are and when they were read, as paragraphs of HTML: the notes the coverage page gives once above
    each list, kept to the ones this water's lines need."""
    p = lambda text: f'<p class="small">{text}</p>'   # noqa: E731
    rain = rain_history.note(snapshot) if rain_history.card_lines(site, snapshot) else ""
    past = bool(site.get("typical"))
    if nation == "england":
        out = [p(f'Snapshot {when(snapshot["fetched_at"])}. Advice can change after this snapshot: open the official '
                 'profile and check the signs before swimming. Missing advice does not mean clean water.')]
        if coastal.advice_unavailable(snapshot):
            out.append(p("The Environment Agency's current advice could not be fetched for this snapshot, so it is not "
                         "shown. Open the official profile for it."))
        if snapshot.get("catalogue_state") == "cached":
            out.append(p('The live catalogue could not be retrieved; the name and historical rating use the official '
                         f'catalogue retrieved {when(snapshot["catalogue_fetched_at"])}. A changed rating may not be included.'))
        if "sample" in site:
            out.append(coastal.samples_note(snapshot))
        out += [typical.note(snapshot) if past else "", rain,
                coastal_spills.NOTE if coastal.spills_line(site) else "",
                sea_temp.NOTE_HTML if site.get("sea_temp") else ""]
    elif nation == "wales":
        dated = (f'Snapshot of the site and its sample {when(snapshot["fetched_at"])}.' if snapshot.get("state") != "live"
                 else f'The site and its sample as published {when(snapshot["fetched_at"])}.')
        out = [p(f'{dated} NRW forecasts pollution risk at some sites in the season; a forecast of no increased risk '
                 'is not a water test, and no forecast does not mean clean water. A sample describes the water when it '
                 'was taken, not today.'),
               typical.note(snapshot, inland=True) if past else "", rain]
    elif nation == "scotland":
        out = [p(f'As SEPA listed it {when(snapshot["fetched_at"])}. A rating covers up to four seasons of samples; it '
                 'is not today\'s water quality. Signs, samples and current advice are on SEPA\'s page, not here.')]
    elif nation == "ireland":
        out = [p(ireland.restrictions_note(snapshot)), p(ireland.samples_note(snapshot)),
               typical.note(snapshot, inland=True) if past else "", rain]
    elif nation == "northern_ireland":
        out = [p(f'As DAERA listed it {when(snapshot["fetched_at"])}'
                 + (', kept from an earlier build because DAERA did not answer' if snapshot.get("state") == "kept" else '')
                 + '. The line gives DAERA\'s water quality indicator and the sampling time DAERA gives with it. An '
                 'indicator describes the water when it was sampled, not today.'),
               typical.note(snapshot, inland=True) if past else "", rain]
    else:
        raise ValueError(f"no directory called {nation!r}")
    return [x for x in out if x]


def notes_html(nation: str, site: dict, snapshot: dict) -> list[str]:
    """The notes as the page prints them: the dated ones in view (when the lines were read, what was missing), and the
    long ones on how a kind of line is worked out under one fold named for the lines it covers. Every sentence is
    kept."""
    names = [(typical.note(snapshot, inland=nation != "england") if site.get("typical") else "", "past-sample"),
             (rain_history.note(snapshot) if rain_history.card_lines(site, snapshot) else "", "rain"),
             (coastal_spills.NOTE if nation == "england" and coastal.spills_line(site) else "", "overflow")]
    long = {text: name for text, name in names if text}
    out = notes(nation, site, snapshot)
    folded = [x for x in out if x in long]
    if not folded:
        return out
    kinds = [long[x] for x in folded]
    said = kinds[0] if len(kinds) == 1 else ", ".join(kinds[:-1]) + " and " + kinds[-1]
    return [x for x in out if x not in long] + [
        f'<details class="fold"><summary>How the {said} {"line is" if len(kinds) == 1 else "lines are"} worked out</summary>'
        + "".join(folded) + '</details>']


def credit(nation: str, snapshot: dict) -> str:
    module = {"england": coastal, "wales": wales, "scotland": scotland, "ireland": ireland,
              "northern_ireland": northern_ireland}[nation]
    return module.CREDIT_HTML + (rain_history.credit(snapshot) if nation in ("england", "ireland") else "")


def official_href(nation: str, site: dict) -> str:
    return str(site[NATIONS[nation]["href"]])


def designated(nation: str, site: dict) -> bool:
    """False for the Republic's "other monitored waters", which councils sample but which are not designated bathing
    waters and so have no rating (ireland.py)."""
    return nation != "ireland" or bool(site.get("designated"))


# The head, for a search (docs/DESIGN.md, "A water's page in a search result", 11 December 2026). A search result
# shows about 60 characters of a title and about 155 of a description: both lead with the water's name, then the
# figures a searcher asks for, each with its date and whose it is. Never a SwimSignal level and never "safe".
TITLE_MAX, DESCRIPTION_MAX = 60, 155
UK_TIME = ZoneInfo("Europe/London")
WHERE = {"england": "England", "wales": "Wales", "scotland": "Scotland", "northern_ireland": "Northern Ireland",
         "ireland": "Ireland"}


def _day(d: date, year: bool = True) -> str:
    return f"{d.day} {d:%b %Y}" if year else f"{d.day} {d:%b}"


def title(nation: str, site: dict) -> str:
    """"Exmouth: bathing water quality and sea temperature", the words a search for the water uses. The temperature
    is named only where the page has one (the sea model's, or the estimate from the air) and the title stays within
    TITLE_MAX; a long name keeps "bathing water quality" alone."""
    what = "bathing water quality" if designated(nation, site) else "water quality samples"
    temp = (" and sea temperature" if (site.get("sea_temp") or {}).get("days")
            else " and water temperature" if site.get("water_temp_est") else "")
    head = f'{site["name"]}: {what}'
    return head + temp if len(head + temp) <= TITLE_MAX else head


def _sample_day(nation: str, site: dict) -> date | None:
    s = site.get("sample") or {}
    if s.get("state") != "ok":
        return None
    try:
        return (date.fromisoformat(s["date"]) if nation == "ireland"
                else coastal.instant(s["taken_at"]).astimezone(UK_TIME).date())
    except (KeyError, TypeError, ValueError):
        return None


def facts(nation: str, site: dict, now: datetime) -> list[str]:
    """The description's sentences after the first, most wanted first: official advice in force for the season, the
    rating with its year and agency (DAERA's indicator with its sampling day), the last sample's day, the temperature
    for the build's day. Each says whose and when, so a result read weeks later still says what it was."""
    n, out = NATIONS[nation], []
    if nation == "ireland" and site.get("season_restriction"):
        out.append("Bathing restricted for the whole season (EPA).")
    for a in (site.get("alerts") if nation == "ireland" else None) or []:
        try:
            out.append(f'{a["type"]} since {_day(date.fromisoformat(str(a["since"])[:10]))} (EPA).')
        except (KeyError, TypeError, ValueError):
            continue
    r = site.get("rating")
    if nation == "northern_ireland":
        ind, taken = site.get("indicator") or {}, site.get("sampled_at")
        try:
            day = f", sampled {_day(coastal.instant(taken).astimezone(UK_TIME).date())}" if taken else ""
        except ValueError:
            day = ""
        if ind.get("code") in ("Excellent", "Good", "Satisfactory", "Poor"):
            out.append(f'DAERA water quality: {ind["code"]}{day}.')
        elif ind.get("words"):
            out.append(f'DAERA: {ind["words"]}{day}.')
    elif designated(nation, site) and r and r.get("value") and r.get("year"):
        out.append(f'{r["year"]} rating: {r["value"]} ({n["short"]}).')
    elif designated(nation, site) and site.get("unrated_year"):
        out.append(f'Not rated by {n["short"]} in {site["unrated_year"]}.')
    sampled = _sample_day(nation, site)
    if sampled:
        out.append(f"Last sample {_day(sampled)}.")
    today = now.astimezone(UK_TIME).date().isoformat()
    sea = next((x for x in (site.get("sea_temp") or {}).get("days") or [] if x[0] == today), None)
    est = site.get("water_temp_est") or {}
    if sea:
        out.append(f"Sea about {sea[1]} °C on {_day(date.fromisoformat(sea[0]), False)} (model).")
    elif est.get("date") == today and est.get("temp_c") is not None:
        out.append(f'Water about {est["temp_c"]} °C on {_day(date.fromisoformat(today), False)} (estimated).')
    return out


def description(nation: str, site: dict, snapshot: dict, now: datetime | None = None) -> str:
    """The search result's words: "Exmouth: bathing water in England. 2026 rating: Excellent (EA). Last sample 22 Sep
    2026. Sea about 12 °C on 11 Dec (model). Not a forecast." Where there is no sea model, the estimate from the air
    says "(estimated)", as its tile says it is not measured. "Not a forecast." ends every one (4 December 2026). Where
    the whole would pass DESCRIPTION_MAX, the least wanted goes first: the temperature, then the last sample's day,
    then the place's words (the county, then the nation); a restriction and the rating go last, and the name never."""
    kind = "bathing water" if designated(nation, site) else "water the council monitors"
    wheres = [f'{site["county"]}, Ireland'] if nation == "ireland" and site.get("county") else []
    wheres += [WHERE[nation], ""]
    every = facts(nation, site, now or datetime.now(UTC))
    temp = [x for x in every if x.startswith(("Sea about", "Water about"))]
    sample = [x for x in every if x.startswith("Last sample")]
    kept = [x for x in every if x not in temp and x not in sample]
    tries = [(wheres[0], every), (wheres[0], [x for x in every if x not in temp]), (wheres[0], kept)]
    tries += [(w, kept) for w in wheres[1:]]
    tries += [("", kept[:i]) for i in range(len(kept) - 1, -1, -1)]
    for where, said in tries:
        text = " ".join([f'{site["name"]}: {kind}{f" in {where}" if where else ""}.', *said, "Not a forecast."])
        if len(text) <= DESCRIPTION_MAX:
            return text
    return text


def place_type(site: dict) -> str:
    """The schema.org type of the water: a Beach on the coast or an estuary (where a bathing water is a beach), a
    LakeBodyOfWater or RiverBodyOfWater inland, a Place where the source gives no kind."""
    return {"coast": "Beach", "estuary": "Beach", "lake": "LakeBodyOfWater", "river": "RiverBodyOfWater"}.get(
        site.get("kind"), "Place")


def structured_data(nation: str, site: dict, url: str, at: tuple[float, float] | None = None, title_: str = "",
                    now: datetime | None = None, root: str = "") -> str:
    """The page's JSON-LD: the water (a Beach, a lake or a river: place_type) with its name, its official page, what
    it is and, where known, its position (at: position(), which reads England's and Wales's from the sampling points),
    and the WebPage about it, with the build's time as dateModified. No rating, no level, no temperature: no figure a
    reader could take for a measurement of today's water. Written so that no "<" can close the script element early."""
    n = NATIONS[nation]
    what = "A designated bathing water" if designated(nation, site) else "A water the council monitors"
    kind = {"coast": " on the coast", "estuary": " on an estuary", "lake": " on a lake", "river": " on a river"}.get(
        site.get("kind"), "")
    place = {"@type": place_type(site), "@id": f"{url}#place", "name": site["name"], "url": url,
             "description": f'{what}{kind} in {n["place"]}, listed by {n["agency"]}.',
             "sameAs": official_href(nation, site),
             "containedInPlace": {"@type": "AdministrativeArea", "name": WHERE[nation]}}
    at = at or position(nation, site)
    if at:
        place["geo"] = {"@type": "GeoCoordinates", "latitude": round(at[0], 5), "longitude": round(at[1], 5)}
    graph = [place]
    if now is not None:
        page_ = {"@type": "WebPage", "@id": url, "url": url, "name": f"{title_ or title(nation, site)} · SwimSignal",
                 "about": {"@id": f"{url}#place"}, "inLanguage": "en-GB",
                 "dateModified": now.astimezone(UTC).isoformat(timespec="minutes")}
        if root:
            page_["isPartOf"] = {"@type": "WebSite", "name": "SwimSignal", "url": root}
        graph.append(page_)
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))
    return '<script type="application/ld+json">' + data.replace("<", "\\u003c") + "</script>"


KM_PER_MILE = 1.609344
NEAR_SPOTS_MILES, NEAR_WATERS_MILES = 25, 10
COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def position(nation: str, site: dict, points: dict | None = None) -> tuple[float, float] | None:
    """Where the water is: the site's own latitude and longitude, or `points`' ({nation: {id: [lat, lon]}},
    data/raw/bathing_water_points.json, the sampling points in England and Wales). None when neither gives one."""
    at = [site.get("lat"), site.get("lon")]
    if not all(_number(x) for x in at):
        at = ((points or {}).get(nation) or {}).get(site.get("id")) or []
    return (float(at[0]), float(at[1])) if len(at) == 2 and all(_number(x) for x in at) else None


def km_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    r = math.pi / 180
    h = (math.sin((b[0] - a[0]) * r / 2) ** 2
         + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def miles_said(a: tuple[float, float], b: tuple[float, float]) -> str:
    """"under a mile north" or "4 miles south-west": from a to b, in a straight line, as the home page says it
    (preview/model.js, milesSaid and compass)."""
    m = km_between(a, b) / KM_PER_MILE
    r = math.pi / 180
    y = math.sin((b[1] - a[1]) * r) * math.cos(b[0] * r)
    x = math.cos(a[0] * r) * math.sin(b[0] * r) - math.sin(a[0] * r) * math.cos(b[0] * r) * math.cos((b[1] - a[1]) * r)
    way = COMPASS[round(math.degrees(math.atan2(y, x)) % 360 / 45) % 8]
    return f"{'under a mile' if m < 1 else f'{round(m)} mile' + ('' if round(m) == 1 else 's')} {way}"


def nearby(at: tuple[float, float] | None, own_id: str, spots: list[dict], placed: list[tuple]) -> dict:
    """What is near a water: up to 3 places SwimSignal forecasts within NEAR_SPOTS_MILES and up to 5 other bathing
    waters within NEAR_WATERS_MILES, nearest first. spots: the build's spots (id, name, lat, lon). placed: every water
    with a page and a position, as (id, name, (lat, lon)). Names, links and distances only: a level changes by the
    day and this page is written once a build, so none is given. A place that is this water (forecast_place) is left
    out: the opening links it."""
    if at is None:
        return {"at": None, "spots": [], "waters": []}
    own = {own_id, f"bw-{own_id}"}
    s = sorted((km_between(at, (p["lat"], p["lon"])), p) for p in spots
               if p.get("id") not in own and _number(p.get("lat")) and _number(p.get("lon")))
    w = sorted((km_between(at, pos), i, name, pos) for i, name, pos in placed if i != own_id)
    return {"at": at,
            "spots": [{"id": p["id"], "name": p["name"], "said": miles_said(at, (p["lat"], p["lon"])),
                       **({"none": True} if spill_forecast.none_here(p) else {})}
                      for km, p in s[:3] if km <= NEAR_SPOTS_MILES * KM_PER_MILE],
            "waters": [{"id": i, "name": name, "said": miles_said(at, pos)}
                       for km, i, name, pos in w[:5] if km <= NEAR_WATERS_MILES * KM_PER_MILE]}


def near_html(near: dict | None) -> list[str]:
    """The Nearby section's lines: a link that opens the map on this water, then what is near it. None when no
    position is known."""
    if not near or not (near.get("at") or near["spots"] or near["waters"]):
        return []
    out = ['<h2>Nearby</h2>']
    if near.get("at"):
        lat, lon = near["at"]
        out.append(f'<p><a href="?view=map#at={lat:.4f},{lon:.4f}">See this water on the map</a>, with the places '
                   'SwimSignal forecasts and the other bathing waters around it.</p>')
    if near["spots"]:
        # A place listed with no forecast (spill_forecast.none_here) is named as one, so the line promises it nothing.
        out += [f'<p>The nearest rivers and lakes {"on SwimSignal" if any(p.get("none") for p in near["spots"]) else "SwimSignal does forecast"}. '
                'Each forecast is the pollution risk for the next five days.</p>',
                '<ul class="lines">' + "".join(
                    f'<li><a href="spot/{escape(p["id"], quote=True)}/">{escape(p["name"])}</a>, {escape(p["said"])}{" (no forecast)" if p.get("none") else ""}</li>'
                    for p in near["spots"]) + '</ul>']
    if near["waters"]:
        out += ['<p>Other bathing waters SwimSignal does not forecast, each with its own page of official records.</p>',
                '<ul class="lines">' + "".join(
                    f'<li><a href="{FOLDER}/{escape(w["id"], quote=True)}/">{escape(w["name"])}</a>, {escape(w["said"])}</li>'
                    for w in near["waters"]) + '</ul>']
    if near["spots"] or near["waters"]:
        out.append('<p class="meta">Miles in a straight line from this water\'s sampling point.</p>')
    return out


# The samples figure: the last FIGURE_SEASONS seasons with a sample, one panel a season, on the sample page's own scale
# (samples.js, samplesChart): 10 to 10,000 E. coli per 100 ml, a decade a step, the "sufficient" line dashed, a hollow
# dot for a count given only as a limit. Brand ink only: nothing here is a SwimSignal level.
FIGURE_SEASONS = 5
HISTORY_KEYS = {"england": ("england_coast", "coast"), "wales": ("wales", "wales"), "ireland": ("ireland", "ireland"),
                "northern_ireland": ("northern_ireland", "ni")}


IE_LINES = {500: 185, 900: 330}   # the "sufficient" standard's intestinal enterococci line beside its E. coli one


def _dot_said(x: dict, key: str, qkey: str) -> str:
    """A sample's dot in words, for the label over it (preview/marks.js): "14 Jul 2025: under 10 per 100 ml"."""
    limit = {"<": "under ", ">": "over "}.get(x.get(qkey), "")
    return f'{date.fromisoformat(x["t"][:10]):%-d %b %Y}: {limit}{x[key]:,.0f} per 100 ml'


def _chart(pts: list[dict], years: list[int], line: int | None, key: str, qkey: str, name: str) -> tuple[str, int]:
    """One bacterium's panels as an svg, and how many of its dots are limits. pts: samples with a number under `key`."""
    w, left, right, top, scale, band, gap = 340, 30, 2, 6, 75, 12, 6
    pw = (w - left - right - gap * (len(years) - 1)) / len(years)
    h = top + scale + band + 18

    def yv(v: float) -> float:
        return top + scale * (1 - (math.log10(min(10_000, max(10, v))) - 1) / 3)

    def xy(x: dict) -> tuple[float, float]:
        t = x["t"]
        day = (int(t[5:7]) - 5) * 30.6 + int(t[8:10])   # days from 1 May, near enough for a dot 5 px wide
        px = left + years.index(int(t[:4])) * (pw + gap) + 3 + (pw - 6) * min(1.0, day / 153)
        py = top + scale + band / 2 + 1 if x.get(qkey) == "<" else top - 1 if x.get(qkey) == ">" else yv(x[key])
        return px, py

    g = []
    for i, yr in enumerate(years):
        x0 = left + i * (pw + gap)
        g.append(f'<rect x="{x0:.1f}" y="{top}" width="{pw:.1f}" height="{scale}" class="wf-band"/>'
                 f'<text x="{x0 + pw / 2:.1f}" y="{h - 3}" class="wf-yr">{yr}</text>')
    marks = [(100, "100", "wf-grid", "wf-ax")] + ([(line, f"{line:,}", "wf-line", "wf-ax wf-ax-line")] if isinstance(line, int) else [])
    if isinstance(line, int) and abs(yv(line) - yv(100)) < 11:   # 185 sits too near 100 for two labels: the line keeps its own
        marks = marks[1:]
    for v, label, cls, tcls in marks:
        g.append(f'<line x1="{left}" x2="{w - right}" y1="{yv(v):.1f}" y2="{yv(v):.1f}" class="{cls}"/>'
                 f'<text x="{left - 4}" y="{yv(v) + 4:.1f}" class="{tcls}">{label}</text>')
    for x in pts:
        px, py = xy(x)
        g.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="2.5" class="{"wf-lim" if x.get(qkey) else "wf-dot"}" data-say="{_dot_said(x, key, qkey)}"/>')
    over = sum(1 for x in pts if isinstance(line, int) and x.get(qkey) != "<" and (x[key] >= line if x.get(qkey) == ">" else x[key] > line))
    lim = sum(1 for x in pts if x.get(qkey))
    span = str(years[0]) if len(years) == 1 else f"{years[0]} to {years[-1]}"
    count = f"{len(pts):,} sample{'s' if len(pts) != 1 else ''}"
    label = (f"{name} samples, {span}: {count}" + (f", {over:,} over {line:,} per 100 ml" if isinstance(line, int) else "")
             + (f", {lim:,} given only as a limit" if lim else "") + ".")
    return f'<svg viewBox="0 0 {w} {h}" role="img" data-marks="xy" aria-label="{escape(label, quote=True)}">{"".join(g)}</svg>', lim


def samples_figure(samples: list[dict] | None, line: int | None, href: str = "", total: str = "") -> list[str]:
    """The figure's HTML lines, or none without a May-to-September sample. samples: each {"t", "ecoli", "q"} and, where
    the source gives them, {"ie", "ie_q"}, as the sample histories give them (sample_history.site_samples). A water
    with enterococci counts gets a second chart for them, on the same seasons and scale. href and total: the link to
    every sample and its text."""
    season = [x for x in samples or [] if str(x.get("t", ""))[5:7] in ("05", "06", "07", "08", "09")]
    pts = [x for x in season if isinstance(x.get("ecoli"), int | float)]
    years = sorted({int(x["t"][:4]) for x in pts})[-FIGURE_SEASONS:]
    pts = [x for x in pts if int(x["t"][:4]) in years]
    if not pts:
        return []
    ie = [x for x in season if isinstance(x.get("ie"), int | float) and int(x["t"][:4]) in years]
    ie_line = IE_LINES.get(line) if isinstance(line, int) else None
    svg, lim = _chart(pts, years, line, "ecoli", "q", "E. coli")
    span = str(years[0]) if len(years) == 1 else f"{years[0]} to {years[-1]}"
    kind = "coastal" if line == 500 else "inland"
    if ie:
        svg2, lim2 = _chart(ie, years, ie_line, "ie", "ie_q", "Intestinal enterococci")
        lim += lim2
        svg = f'<p class="wf-name">E.&nbsp;coli</p>{svg}<p class="wf-name">Intestinal enterococci</p>{svg2}'
        cap = ("Each dot is one official sample, May to September; each panel is one season. The upper chart is E.&nbsp;coli, "
               "the lower intestinal enterococci, the two bacteria a rating counts. Both scales run from 10 to 10,000 per "
               "100&nbsp;ml, each step up ten times the one below."
               + (f' The dashed lines are {line:,} and {ie_line:,}, the lines of the {kind} "sufficient" standard.'
                  if ie_line else ""))
    else:
        cap = ("Each dot is one official sample, May to September; each panel is one season. The scale runs from 10 to "
               "10,000 E.&nbsp;coli per 100&nbsp;ml, each step up ten times the one below."
               + (f' The dashed line is {line:,}, the line of the {kind} "sufficient" standard.' if isinstance(line, int) else ""))
    cap += ((" A hollow dot is a count the lab gave only as a limit: under the scale, below its lower limit; over it, above its upper one."
             if lim else "") + " Past samples, not today's water.")
    more = f' <a href="{escape(href, quote=True)}">{escape(total)}</a>, each with its date.' if href and total else ""
    return [f'<h2>Samples, {span}</h2>', f'<figure class="wf">{svg}<figcaption>{cap}{more}</figcaption></figure>']


def history_html(nation: str, site: dict, history: dict | None) -> list[str]:
    """The figure for a water with a sample history (history: {"samples", "line"}, build_site.write_water_pages), linked
    to every sample on the sample page."""
    if not history or nation not in HISTORY_KEYS:
        return []
    from dipcast import sample_history
    h = site.get("history")
    href = f'samples.html#{HISTORY_KEYS[nation][1]}={site["id"]}' if h else ""
    return samples_figure(history.get("samples"), history.get("line"), href, sample_history.history_line(h) if h else "")


def fetched_day(stamp: str | None) -> str | None:
    """"11 Dec 2026" from an ISO time, or None."""
    try:
        d = datetime.fromisoformat(stamp or "")
    except ValueError:
        return None
    return f"{d.day} {d:%b %Y}"


def body(nation: str, site: dict, snapshot: dict, near: dict | None = None, history: dict | None = None,
         now: datetime | None = None, at: tuple[float, float] | None = None, place: dict | None = None) -> str:
    """The page's main content: the name, the caveat, the official link, the lines, what they are, what is nearby,
    where the rest of the list is, the sources. now: the hour a beach's tide stream is drawn from (this
    moment when not given). at: where the water is (position()), for the nearest tide gauge. place: the forecast
    place that is this water (forecast_place), for the opening."""
    n = NATIONS[nation]
    href = escape(official_href(nation, site), quote=True)
    # English coast: the overflows near the sampling point get their own section, so their line leaves the list.
    # Scotland: Scottish Water's monitors near the water, as their own section too (scotland_spills.py).
    spills = (coastal_spills.section(site) if nation == "england"
              else scotland_spills.section(site) if nation == "scotland" else [])
    own = (coastal.spills_line(site) if nation == "england" else scotland_spills.line(site)) if spills else None
    tide = tide_stream.section(site["id"], now or datetime.now(UTC))
    # The nearest tide gauge's high and low water, at a beach with a sea square (a tide-stream fit): the gauge's
    # times, named and placed, not the beach's (tide_gauge.py).
    gauge = tide_gauge.pick(at) if at and site["id"] in tide_stream.read()["sites"] else None
    gauge_times = tide_gauge.section(gauge, miles_said(at, (gauge["gauge"]["lat"], gauge["gauge"]["lon"])) if gauge else "",
                                     nation, now or datetime.now(UTC))
    # The RNLI's lifeguard unit at this beach, or the nearest within 5 miles (lifeguards.py).
    guard = lifeguards.pick(at, nation)
    guards = lifeguards.section(guard, miles_said(at, lifeguards.unit_place(guard)) if guard else "",
                                fetched_day(lifeguards.read().get("fetched_at")))
    # The nearest Cefas wave buoy's latest reading, named as the buoy's sea (wavenet.py); none when the feed is down.
    buoy = wavenet.pick(at, nation, now)
    waves = wavenet.section(buoy, miles_said(at, (buoy["reading"]["lat"], buoy["reading"]["lon"])) if buoy else "")
    out = [f'<h1>{escape(site["name"])}</h1>',
           *opening(nation, site, place),
           f'<p class="official"><a href="{href}">{escape(site["name"])} on {escape(n["official"])}</a>: '
           'today\'s advice, the signs and the full record.</p>',
           '<h2>On record for this water</h2>',
           '<ul class="lines">' + "".join(f"<li>{x}</li>" for x in lines(nation, site, snapshot) if x != own) + '</ul>',
           *history_html(nation, site, history),
           *guards,
           *waves,
           *gauge_times,
           *tide,
           *spills,
           '<h2>What these lines are</h2>', *notes_html(nation, site, snapshot),
           *near_html(near),
           '<h2>More waters</h2>',
           # The list on one page went on 8 December 2026 (coverage.html keeps the official links): every water is a
           # ring on the map, and the search finds it by name.
           '<p><a href="index.html?map=1">Every bathing water on the map</a>, and the search finds one by name. '
           '<a href="spots.html">The river and lake spots SwimSignal does forecast</a>.'
           + (' <a href="ratings.html">This year\'s ratings in England and Wales, and what changed</a>.'
              if nation in ("england", "wales") else "") + '</p>',
           '<h2>Sources</h2>', credit(nation, snapshot)]
    return "\n".join(out)


H2 = re.compile(r"<h2(?: id=\"([^\"]+)\")?>(.*?)</h2>", re.DOTALL)


def framed(main: str, here: str, tiles: str = "") -> str:
    """The page on the prose pages' wide frame (docs/DESIGN.md, "The frame fills the screen", 7 December 2026): the
    name, its line and the opening words over the frame, then the sections as the text, with an "On this page" rail
    beside them from 1,100 px on a page of four sections or more, as on the other prose pages ("Six prose pages on the
    wide frame"). Every heading gets an id (one it has is kept: the coverage page links #tide), and the rail's links
    carry the page's own address, since the page's <base> is the site's root. Nothing is reordered. tiles: an English
    beach's tiles (water_tiles.py), across the frame between the opening and the sections."""
    at = main.find("<h2")
    if at < 0:
        return main
    head, rest, seen, links = main[:at], main[at:], set(), []

    def named(m: re.Match) -> str:
        words = unescape(TAG.sub("", m.group(2))).strip()
        hid = m.group(1) or re.sub(r"[^a-z0-9]+", "-", words.lower()).strip("-") or "section"
        base, n = hid, 2
        while hid in seen:
            hid, n = f"{base}-{n}", n + 1
        seen.add(hid)
        links.append(f'<li><a href="{escape(here, quote=True)}#{hid}">{escape(words)}</a></li>')
        return f'<h2 id="{hid}">{m.group(2)}</h2>'

    rest = H2.sub(named, rest)
    rail = f'<nav class="rail" aria-label="On this page"><p>On this page</p><ul>{"".join(links)}</ul></nav>\n' if len(links) >= 4 else ""
    return (f'<div class="opening"><div>{head}</div></div>\n{tiles + chr(10) if tiles else ""}'
            f'<div class="wide-body">\n{rail}<div class="wide-text">\n{rest}\n</div>\n</div>')


def page(nation: str, site: dict, snapshot: dict, mark: str, root: str = "", template: str | None = None,
         near: dict | None = None, history: dict | None = None, now: datetime | None = None,
         at: tuple[float, float] | None = None, place: dict | None = None) -> str:
    """water/<id>/index.html for one water. place: the forecast place that is this water (forecast_place), or None."""
    url, now = f"{root}{path(site)}", now or datetime.now(UTC)
    t, desc = title(nation, site), description(nation, site, snapshot, now)
    # A water's page is tiles (water_tiles.py: England 11 December 2026, the other four directories the same day).
    from dipcast import coast_hours, water_tiles
    tiled = nation in water_tiles.TILED
    main = (water_tiles.main(nation, site, snapshot, near, history, now, at, place) if tiled
            else framed(body(nation, site, snapshot, near, history, now, at, place), path(site)))
    slots = {"title": escape(t), "mark": mark, "description": escape(desc), "body": main,
             "head": (water_tiles.HEAD if tiled else "") + (coast_hours.STYLE if 'id="by-the-hour"' in main else "")
             + (coast_hours.WEATHER_HEAD if "data-weather=" in main else ""),
             "canonical": f'<link rel="canonical" href="{escape(url)}">' if root else "",
             "share": (share_tags(f"{t} · SwimSignal", desc, url, root) + structured_data(nation, site, url, at, t, now, root)) if root else "",
             # The figures on its drawings under a pointer (preview/marks.js): before the scripts that draw.
             "script": (MARKS if any(k in main for k in ("data-marks=", 'id="by-the-hour"', "data-weather=")) else "")
             + (EXPIRY_SCRIPT if "data-advice-expires" in main else "")
             + (tide_stream.SCRIPT if "data-ts=" in main else "")
             + (DAY_SCRIPT if "data-day=" in main or "data-sea=" in main else "") + (water_tiles.SCRIPT if tiled else "")
             + (SAVE_SCRIPT if "data-save-water=" in main else "")
             + (coast_hours.SCRIPT if 'id="by-the-hour"' in main else "")
             + (coast_hours.WEATHER_SCRIPT if "data-weather=" in main else "")
             + (wildlife_script() if 'class="wl-map"' in main else "")
             + (water_tiles.TODAY_SCRIPT if 'id="today-slot"' in main else "")}
    html = template if template is not None else TEMPLATE.read_text()
    missing = set(SLOT.findall(html)) - slots.keys()
    if missing:
        raise ValueError(f"water.html has slots this build does not fill: {sorted(missing)}")
    return SLOT.sub(lambda m: slots[m.group(1)], html)


# The kind of water a directory gives, as Plan a swim chooses it (preview/app.js, planSeaHtml): the sea is a coastal
# or an estuary (transitional) water; a lake or a river is itself; anything else is "" (not known).
INDEX_KINDS = {"coast": "sea", "estuary": "sea", "transitional": "sea", "lake": "lake", "river": "river", "inland": "inland"}


def index(directories: dict, written: set[str] | None = None, points: dict | None = None,
          guards: dict | None = None) -> dict:
    """water/index.json: every water with a page as [name, id, where], where "England" and the like, then, where
    its position is known, its latitude and longitude, its kind (INDEX_KINDS: "sea", "lake", "river", "inland" or "")
    and 1 where the RNLI lists a lifeguard unit at it (lifeguards.pick, within HERE_KM; else 0). For the home page's
    search (by name, and nearest to a town or postcode) and Plan a swim's beaches and sea. A position is the site's
    own, or `points`' ({nation: {id: [lat, lon]}}, data/raw/bathing_water_points.json, the sampling points in England
    and Wales). guards: the RNLI's list (lifeguards.read) in place of the file, for the tests. Names, kinds, positions
    and a lifeguard unit's place only: nothing in it goes stale between builds (a unit's season is on the RNLI's page).
    "poor": {id: year} for each water whose latest official rating is Poor, so every list that names it can say so."""
    from dipcast import coast_hours
    out, poor = [], {}
    for nation, site, _ in waters(directories):
        if written is not None and site["id"] not in written:
            continue
        at = position(nation, site, points)
        row = [site["name"], site["id"], NATIONS[nation]["place"].removeprefix("the ")]
        if at:
            guard = lifeguards.pick(at, nation, guards)
            row += [round(at[0], 4), round(at[1], 4), INDEX_KINDS.get(str(site.get("kind") or ""), ""),
                    1 if guard and guard["here"] else 0]
        out.append(row)
        r = site.get("rating") or {}
        if nation != "northern_ireland" and designated(nation, site) and r.get("value") == "Poor" and r.get("year"):
            poor[site["id"]] = r["year"]
    waves = coast_hours.daily(datetime.now(UTC))   # with its days' dates, so a kept copy never passes for today's
    return {"waters": out, **({"waves": waves} if waves else {}), **({"poor": poor} if poor else {})}


# Saving a water (22 December 2026): the page's own button, kept in this browser under SAVED_KEY as [[id, name], ...],
# the list the Saved page and Home read (preview/app.js, savedWaters). Apart from the saved spots, whose ids go to the
# alert service when alerts are on: these waters have no forecast, so no alert.
SAVED_KEY = "swimsignal.waters"
SAVE_BUTTON = ('<p class="wt-save" hidden><button type="button" data-save-water="{id}" data-name="{name}" aria-pressed="false">'
               '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4Z"/></svg><span>Save</span></button> '
               '<span class="small" role="status"></span></p>')
SAVE_SCRIPT = """<script src="preview/savedback.js"></script>
<script>(() => {
  const b = document.querySelector('[data-save-water]'); if (!b) return;
  const said = b.parentNode.querySelector('[role=status]'), id = b.dataset.saveWater, KEY = 'swimsignal.waters';
  const read = () => { try { const v = JSON.parse(localStorage.getItem(KEY) || '[]'); return Array.isArray(v) ? v.filter(x => Array.isArray(x) && typeof x[0] === 'string') : []; } catch (e) { return []; } };
  const show = () => { const on = read().some(x => x[0] === id); b.setAttribute('aria-pressed', on); b.lastChild.textContent = on ? 'Saved' : 'Save'; };
  try { localStorage.getItem(KEY); } catch (e) { return; }
  const count = () => window.PVBack, ids = () => read().map(x => x[0]);   // counting (preview/savedback.js), where it loaded
  if (count() && ids().includes(id)) count().looked([id], ids());
  b.addEventListener('click', () => { const on = read().some(x => x[0] === id), rest = read().filter(x => x[0] !== id);
    try { localStorage.setItem(KEY, JSON.stringify(on ? rest : [...rest, [id, b.dataset.name]])); const ua = navigator.userAgent, app = /FBAN|FBAV|FB_IAB|FBIOS/.test(ua) ? 'Facebook' : /Instagram/.test(ua) ? 'Instagram' : '';
      said.textContent = on ? 'Removed.' : !app ? 'Kept in this browser, on your Saved page.' : 'Saved inside the ' + app + ' app only. To keep it in ' + (/iP(hone|ad|od)/.test(ua) ? 'Safari' : 'your browser') + ', open this page there from the app’s menu and save it again.';
      if (!on && count()) { count().send('save', id); count().saved(id); } }
    catch (e) { said.textContent = 'This browser is not keeping site data.'; }
    show(); });
  addEventListener('storage', show); show(); b.parentNode.hidden = false;
})();</script>"""


HUB_TITLE = "Bathing waters in the UK and Ireland"
# The list is over 900 names long: a box that keeps the names holding what is typed, and the headings that still have one.
HUB_FIND = """<script>(() => {
  const box = document.querySelector('.find'), q = box.querySelector('input'), said = box.querySelector('[role=status]');
  const plain = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase().replace(/['\u2019]/g, '');
  const lists = [...document.querySelectorAll('ul.hub')].map(u => [u.previousElementSibling, u, [...u.children].map(li => [li, plain(li.textContent)])]);
  q.addEventListener('input', () => { const t = plain(q.value.trim()); let n = 0;
    lists.forEach(([h, u, rows]) => { let here = 0; rows.forEach(([li, s]) => { const on = s.includes(t); li.hidden = !on; if (on) here++; });
      u.hidden = !here; if (h && h.tagName === 'H2') h.hidden = !here; n += here; });
    said.textContent = !t ? '' : n ? `${n} found` : 'No water with that name is listed here.'; });
  box.hidden = false;
})();</script>"""


def hub_page(directories: dict, written: set[str], mark: str, root: str, extra: str = "") -> str:
    """water/index.html: every water with a page, by nation and A-Z, as plain links. Names only: no rating and no
    level, which would go stale in a search result. Where two waters share a name the county, if any, is added."""
    by: dict[str, list[dict]] = {}
    for nation, site, _ in waters(directories):
        if site["id"] in written:
            by.setdefault(nation, []).append(site)
    n = sum(map(len, by.values()))
    desc = f"{n} bathing and monitored waters in the UK and Ireland, each with its official records. Not a water test."
    url = f"{root}{FOLDER}/"
    toc, groups = [], []
    for nation in NATIONS:
        rows = sorted(by.get(nation, []), key=lambda s: str(s["name"]).casefold())
        if not rows:
            continue
        heading = NATIONS[nation]["place"].removeprefix("the ")
        hid = nation.replace("_", "-")
        toc.append(f'<li><a href="{FOLDER}/#{hid}">{escape(heading)}</a> <span class="n">{len(rows)}</span></li>')
        items = "".join(f'<li><a href="{path(s)}">{escape(str(s["name"]))}</a>'
                        + (f' <span class="n">{escape(str(s["county"]))}</span>' if s.get("county") else "") + "</li>"
                        for s in rows)
        groups.append(f'<h2 id="{hid}">{escape(heading)}</h2><ul class="hub">{items}</ul>')
    title = f"{HUB_TITLE} · SwimSignal"
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="../"><title>{escape(title)}</title><meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{escape(url)}">
{share_tags(title, desc, url, root)}<link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="page.css"><link rel="preload" href="fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>ul.hub {{ list-style:none; padding:0; columns:2; column-gap:24px; }} ul.hub li {{ break-inside:avoid; padding:4px 0; }}
.n {{ color:var(--muted); font-size:var(--fs-note); }} nav.toc ol {{ display:flex; flex-wrap:wrap; gap:6px 18px; list-style:none; padding:0; margin:0 0 20px; }}
.find input {{ display:block; width:min(100%, 320px); margin:6px 0 16px; padding:10px 12px; font:inherit; border:1px solid var(--line); border-radius:var(--radius); background:var(--card, #fff); color:inherit; }}
[hidden] {{ display:none !important; }} @media (max-width: 480px) {{ ul.hub {{ columns:1; }} }}</style></head>
<body><header class="top"><a class="brand" href="./">{mark}SwimSignal</a><nav aria-label="Site"><a href="plan/">Plan a swim</a><a href="saved/">Saved</a><a href="about.html">About</a></nav></header>
<main class="doc">
<h1>Bathing waters</h1>
<p class="lead">{n} bathing and monitored waters, each with what its official body publishes: ratings, samples and
notices, with dates. SwimSignal forecasts only some of them, and says so on each page. <a href="spots.html">The places it forecasts</a>.</p>
<nav class="toc" aria-label="Nations"><ol>{"".join(toc)}</ol></nav>
<div class="find" hidden><label for="find">Find a water by name</label><input id="find" type="search" autocomplete="off"><p class="small" role="status"></p></div>
{"".join(groups)}
{extra}
</main>
<footer class="site-foot"><div class="rule"><p>Not a water test: check the official page and the signs at the water before you swim.</p>
<p><a href="about.html">About SwimSignal</a> · <a href="terms.html#data">Data credits</a> · <a href="privacy.html">Privacy</a></p></div></footer>
{HUB_FIND}
</body></html>
"""


def waters(directories: dict) -> list[tuple[str, dict, dict]]:
    """(nation, site, snapshot) for every water with an id that can be a folder name, in the order given. An id two
    directories share keeps its first water: one address, one page. directories: {nation: snapshot or None}."""
    out, seen = [], set()
    for nation, snapshot in directories.items():
        for site in (snapshot or {}).get("sites") or []:
            if has_page(site) and site["id"] not in seen:
                seen.add(site["id"])
                out.append((nation, site, snapshot))
    return out
