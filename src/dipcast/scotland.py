"""Scottish bathing waters from SEPA, kept separate from our inland forecast: no Scottish
forecast is made here, and nothing here is a current water-quality statement.

SEPA's environmental-data page lists "Bathing Water Points" for map view, download, WMS and REST
under the Open Government Licence (its link is to version 2.0); its REST layer is the one read
here, with each water's name, latest rating and year, and a link to SEPA's own page for it. The
"Locations" results site, where SEPA shows samples, and the signs' daily predictions carry "SEPA
website conditions of use" or no stated licence (checked 3 Oct 2026), so neither is read: each
entry links to SEPA's page for its signs, samples and current advice. The layer answers GitHub's
runners (checked from a runner on 3 Oct 2026).
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from html import escape
from pathlib import Path

import httpx

from dipcast import config
from dipcast.coastal import TZ, instant, when

LAYER = "https://map.sepa.org.uk/server/rest/services/Open/Environmental_Monitoring/MapServer/1/query"
# SEPA took the environmental-data page down by 20 December 2026 ("Page Not Found"): its copy of 22 October 2026,
# which names the layer and its licence, until SEPA says where the list went.
SOURCE = "https://web.archive.org/web/20261022094115/https://www.sepa.org.uk/environment/environmental-data/"
LICENCE = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/2/"
CREDIT = ("Contains public sector information licensed under the Open Government Licence v2.0: "
          "SEPA bathing water points.")
RATINGS = {"Excellent", "Good", "Sufficient", "Poor"}
PAGE = re.compile(r"https://bathingwaters\.sepa\.org\.uk/locations-and-results/results/?\?location=(\d{3,7})\Z")
MAX_FEATURES = 1000   # the layer's own transfer limit; 90 waters on 3 Oct 2026
# SEPA's map server sometimes does not answer a runner in time, and a build then published the site with no Scottish
# waters at all (seen December 2026). So a timeout, a dropped connection or a server error is tried once more after a
# pause, and if SEPA still does not answer, the list from the last build it did is used, with its date, for up to
# three days (as northern_ireland.py does for DAERA). The list is of ratings, which change once a year.
CACHE = config.CACHE / "scotland.json"
KEEP_S = 3 * 86400
TRIES, RETRY_WAIT_S = 2, 5
# SEPA's layer does not type its waters. SEPA's profile of Loch Morlich calls it "one of only three inland bathing
# waters in Scotland", and the Scottish Government's list of designated bathing waters bounds the three by a loch
# edge: Loch Morlich, Dores (Loch Ness) and Luss Bay (Loch Lomond). They are lakes, by SEPA's location code; every
# other water is on the coast (`kind_from` "sepa_list"). Checked 31 Oct 2026:
#   https://bathingwaters.sepa.org.uk/profiles/profile?location=366986
#   https://www.gov.scot/publications/designated-bathing-waters/
INLAND = {"sepa-366986": "lake",    # Loch Morlich
          "sepa-200305": "lake",    # Dores, Loch Ness
          "sepa-125079": "lake"}    # Luss Bay, Loch Lomond


def parse(features: list) -> list[dict]:
    """Each water: SEPA's location code as `id`, `name`, latest `rating` and year (None for a water
    not yet rated, "Unclassified" in SEPA's words), its SEPA page and its point. Raises on a missing
    name or page link, or a repeated code, so that a changed layer cannot publish a partial list."""
    out, seen = [], set()
    for f in features:
        a, g = (f or {}).get("attributes") or {}, (f or {}).get("geometry") or {}
        name, link = a.get("description"), PAGE.fullmatch(str(a.get("bw_url") or "").strip())
        if not isinstance(name, str) or not name.strip() or not link or link[1] in seen:
            raise ValueError("invalid or repeated SEPA bathing water")
        seen.add(link[1])
        year, rating = a.get("year"), a.get("class_description")
        try:
            lat, lon = round(float(g["y"]), 5), round(float(g["x"]), 5)
        except (KeyError, TypeError, ValueError):
            lat = lon = None
        out.append({"id": f"sepa-{link[1]}", "name": name.strip(), "page": link[0],
                     "rating": {"value": rating, "year": int(year)} if rating in RATINGS and isinstance(year, int) else None,
                     "unrated_year": int(year) if rating == "Unclassified" and isinstance(year, int) else None,
                     "lat": lat, "lon": lon, "kind": INLAND.get(f"sepa-{link[1]}", "coast"), "kind_from": "sepa_list"})
    return sorted(out, key=lambda s: s["name"].casefold())


def _read(client: httpx.Client) -> list[dict]:
    """SEPA's waters, or raises. A timeout, a lost connection or a 5xx is asked again once; a wrong answer is not."""
    for attempt in range(TRIES):
        try:
            r = client.get(LAYER, params={"where": "1=1", "outFields": "description,year,class_description,bw_url",
                                          "outSR": 4326, "f": "json"}, timeout=15)
            r.raise_for_status()
            break
        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            server = isinstance(e, httpx.TransportError) or e.response.status_code >= 500
            if not server or attempt == TRIES - 1:
                raise
            time.sleep(RETRY_WAIT_S)
    body = r.json()
    features = body.get("features")
    if not isinstance(features, list) or body.get("exceededTransferLimit") or len(features) >= MAX_FEATURES:
        raise ValueError("unexpected SEPA layer answer")
    sites = parse(features)
    if not sites:
        raise ValueError("no SEPA bathing waters")
    return sites


def fetch(now: datetime | None = None, client: httpx.Client | None = None, cache: Path | None = None) -> dict:
    """`state` "live", "kept" (SEPA did not answer twice; the list from an earlier build, with its time, up to
    KEEP_S old) or "unavailable" (with the error). Never raises."""
    now = now or datetime.now(TZ)
    cache = Path(cache or CACHE)
    snap = {"fetched_at": now.isoformat(), "checked_at": now.isoformat(), "source": SOURCE, "layer": LAYER,
            "licence": LICENCE, "credit": CREDIT, "sites": []}
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": config.USER_AGENT}, follow_redirects=False)
    try:
        sites = _read(client)
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"fetched_at": now.isoformat(), "sites": sites}))
        except OSError:
            pass
        return {**snap, "sites": sites, "state": "live"}
    except Exception as e:  # noqa: BLE001 - the list sits beside the inland forecast
        error = f"HTTP {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else type(e).__name__
    finally:
        if own:
            client.close()
    try:
        kept = json.loads(cache.read_text())
        age = (now - instant(kept["fetched_at"])).total_seconds()
        if not (0 <= age < KEEP_S and isinstance(kept["sites"], list) and kept["sites"]):
            raise ValueError("kept copy too old")
        return {**snap, "fetched_at": kept["fetched_at"], "sites": kept["sites"], "state": "kept", "error": error}
    except (OSError, ValueError, KeyError, TypeError):
        return {**snap, "state": "unavailable", "error": error}


def _water(site: dict) -> list[str]:
    """The site's provisional water temperature line (coastal.water_line) as a line of its own, or none. It shared the
    pointer to SEPA's page's line until 11 December 2026, so a water's own page printed them in one row."""
    from dipcast.coastal import water_line
    line = water_line(site)
    return [escape(line)] if line else []


def _rain(site: dict) -> list[str]:
    """Today's rain at the water (rain_history.attach_cached, no samples to compare it with) as a line, or none."""
    from dipcast.rain_history import now_line
    line = now_line(site, groups=False)
    return [escape(line)] if line else []


def card_lines(s: dict) -> list[str]:
    """One water's lines, as HTML, in the card's order: the rating, where the rest is, then the water temperature
    and today's rain. The coverage page's row and the water's own page (water_pages.py) both print these."""
    rating = (f'{s["rating"]["year"]} rating: {s["rating"]["value"]}' if s["rating"]
              else f'Not yet rated (SEPA: unclassified, {s["unrated_year"]})' if s.get("unrated_year") else "No rating listed")
    from dipcast import scotland_spills
    spills = scotland_spills.line(s)   # Scottish Water's monitors near the water: an observation, never a level
    return [escape(rating), 'Signs, samples and current advice: on SEPA\'s page', *_water(s), *_rain(s),
            *([spills] if spills else [])]   # HTML: its time is a <time>


CREDIT_HTML = (f'<p class="small">{escape(CREDIT)} <a href="{SOURCE}">Source</a> · <a href="{LICENCE}">Licence</a>. '
               'SEPA does not endorse SwimSignal.</p>')


def render(snapshot: dict) -> str:
    """The Scottish list, server-rendered and searchable on the page. Ratings only: signs, samples
    and current advice are on each water's SEPA page."""
    if not snapshot or not snapshot.get("sites"):
        return "<p>The Scottish list could not be loaded for this build. Use SEPA's link above.</p>"
    from dipcast.coastal import own_page
    kept_words = ", kept from an earlier build because SEPA did not answer" if snapshot.get("state") == "kept" else ""
    cards = []
    for s in snapshot["sites"]:
        cards.append(f'<li class="scotland-site"><a href="{escape(s["page"], quote=True)}">{escape(s["name"])}</a>'
                     f'<p class="small">{"<br>".join(card_lines(s) + own_page(s))}</p></li>')
    return (f'<p class="small">{len(cards)} designated Scottish bathing waters, as SEPA listed them '
            f'{when(snapshot["fetched_at"])}{kept_words}. A rating covers up to four seasons of samples; it is not '
            'today\'s water quality.</p>'
            '<label for="scotland-search">Find a Scottish bathing water</label> '
            '<input type="search" id="scotland-search" placeholder="Bathing-water name">'
            f'<p id="scotland-count" class="small" aria-live="polite">{len(cards)} sites</p>'
            '<ul id="scotland-sites">' + ''.join(cards) + '</ul>'
            + _spills_notes(snapshot) + CREDIT_HTML)


def _spills_notes(snapshot: dict) -> str:
    """The overflow lines' note and Scottish Water's credit, once under the list, when any row has the line."""
    from dipcast import scotland_spills
    if not any(s.get("spills_nearby") for s in snapshot["sites"]):
        return ''
    return scotland_spills.NOTE + scotland_spills.CREDIT_HTML
