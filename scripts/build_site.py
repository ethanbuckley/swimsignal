"""Build the static site: a forecast for every spot in spots.csv and spots-osm.csv, the overflow
layer, the verification data and the pages, written to ./site for GitHub Pages.

Also refreshes live status, rebuilds the overflow table and scores logged
forecasts, so one scheduled run of this script is the whole back end.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
import datetime as dt
from datetime import date
from html import escape, unescape
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import SWITCHES_FROM_FILE, __version__, config
from dipcast.access import attach_access
from dipcast.local_advice import attach_local_advice
from dipcast.algae import by_site, refresh_algae
from dipcast.forecast_log import describe_fetch, latest_samples, load_poll_log, load_verification, samples_status
from dipcast.guides import GUIDES, attach_guides, boat_note, copy_photos, danger_note, season_note
from dipcast.openings import attach_openings
from dipcast import hero_photos, official_advice, shadow_radar, since_visit, spill_forecast
from dipcast.samples import attach_measured
from dipcast.ingest import rainfall
from dipcast.ingest.live import expected_rows, is_short, with_data_states
from dipcast.ingest import soil
from dipcast.ingest.rainfall import cells_for_sites, fallback_summary, fetch_forecast
from dipcast.jobs import refresh_all
from dipcast.model.forecast import (
    _net,
    _overflows,
    code_commit,
    forecast_point,
    overflows_geojson,
    reload_caches,
)
from dipcast.model import live_status
from dipcast.model.spill_model import MODEL_PATH
from dipcast.model.transport import COUNT_WEIGHT, locate_pin, river_velocity, spot_hints, upstream_overflows
from dipcast.overflows import duplicate_site_ids
from dipcast.spot_links import attach as attach_spot_links
from dipcast.stretches import attach as attach_stretches
from dipcast.trace import SIMPLIFY_M, spot_trace_parts
from dipcast.sample_history import attach as attach_history
from dipcast.typical import attach as attach_typical
from dipcast.typical import typical_readings

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("build_site")

ROOT = config.ROOT
SITE = ROOT / "site"
STATIC = ROOT / "src" / "dipcast" / "pages"
TEMPLATE = ROOT / "src" / "dipcast" / "site" / "index.html"
KEEP_CONTRIBUTORS = 10
# Open-Meteo requests a build may send, retries included, before the log warns. On 18 Oct 2026
# a build sent 19 and retried 5; the ensemble adds 7 when it refreshes.
MAX_OPEN_METEO_REQUESTS = 40
# Every overflow upstream, for data/upstream/<id>.json (write_upstream): the most within 60 km of a
# listed spot was 185 on 4 Oct 2026, at Warleigh Weir.
ALL_CONTRIBUTORS = 10_000
UPSTREAM_FIELDS = ("site_id", "site_name", "company", "receiving_watercourse", "distance_km", "lake_distance_km",
                   "travel_h", "weight", "lta_spills", "spill_hours", "has_live", "lat", "lon",
                   # Each overflow's own status as the last poll before the update gave it (ingest.live.data_states),
                   # so the evidence map (evmap.js) shows every one's, not only the ten spots.json keeps, and never
                   # works one out from the spot's counts. About 120 bytes an overflow: Warleigh Weir's 185 add about 22 kB.
                   "status", "data_state", "feed_updated_at", "latest_event_end")
MIN_OK_SHARE = 0.8        # fewer spots with a forecast than this and the build fails (no publish)
MAX_NO_DATA_SHARE = 0.5   # more of today's forecasts without rainfall data than this: fail
# The pages link to server-style routes (/about, /static/...); rewrite them for flat files. Their
# /static/icons/ are the site's own icons at icons/ (copy_app_files), their /static/fonts/ the fonts
# at fonts/.
REWRITES = [('href="/feedback"', 'href="feedback.html"'), ('href="/feedback?type=spot"', 'href="feedback.html?type=spot"'), ('href="/verification"', 'href="verification.html"'), ('href="/terms"', 'href="terms.html"'),
            ('href="/about"', 'href="about.html"'), ('href="/testing"', 'href="testing.html"'),
            ('href="/privacy"', 'href="privacy.html"'), ('href="/terms#data"', 'href="terms.html#data"'), ('href="/"', 'href="index.html"'),
            ('href="/static/page.css"', 'href="page.css"'), ('href="/static/fonts/LICENSE.txt"', 'href="fonts/LICENSE.txt"'),
            ('href="/static/icons/icon.svg"', 'href="icons/icon.svg"'), ('href="/static/icons/apple-touch-icon.png"', 'href="icons/apple-touch-icon.png"'),
            ('href="/static/fonts/Figtree-latin.woff2"', 'href="fonts/Figtree-latin.woff2"'),
            ("fetch('/api/verification')", "fetch('data/verification.json')"),
            ('href="/methods"', 'href="methods.html"'), ('href="/methods#', 'href="methods.html#'),
            ('href="/verification#', 'href="verification.html#'), ('href="/coverage"', 'href="coverage.html"'),
            ('href="/plan/"', 'href="plan/"'), ('href="/saved/"', 'href="saved/"'),   # the header's links, as the app's (29 Oct 2026)
            ('href="/research"', 'href="research.html"'), ('href="/spots"', 'href="spots.html"'), ('href="/lakes"', 'href="lakes.html"'),   # Research and its lake viewer (31 Oct 2026)
            ('href="/lab/', 'href="lab/')]   # the Research Lab and its exhibits (1 Nov 2026)
BRAND = "SwimSignal"
# The home page leads with the name, for search; every other page is "Page · SwimSignal" (docs/DESIGN.md, Words).
HOME_TITLE = f"{BRAND} · pollution risk forecasts for swim spots"
HOME_SHARE_TITLE = f"{BRAND} · your wild swimming companion"   # under the picture when the home page is shared
HOME_SHARE_WORDS = "Free sewage spill forecasts for swim spots, and records for beaches."
# The second sentence (11 December 2026): the bathing water pages (water/<id>/), found by the home page's search and
# map. Not "with no forecast": three of Scotland's are also places in the Scotland trial.
DESCRIPTION = ("Five-day pollution risk forecasts for river and lake swim spots in England, and some in Scotland as a "
               "trial, from live sewage-overflow data, rainfall forecasts and the river network. Each bathing water on "
               "England's coast and in Wales, Scotland, Northern Ireland and Ireland has its own page too, with its official records.")
SAVED_TITLE = f"Saved spots · {BRAND}"
SAVED_DESCRIPTION = "A list of river and lake swim spots, each with its five-day pollution risk forecast."
PLAN_TITLE = f"Plan a swim · {BRAND}"
PLAN_DESCRIPTION = ("Pick a day, where you are starting from and how far you will go: the river and lake swim spots "
                    "within reach, with their pollution risk forecast for that day.")
# Spot ids that get a page of their own at spot/<id>/; index.html uses the same rule. Any other
# id keeps its ?spot= address: one odd row in spots.csv must not stop the build.
SPOT_ID = re.compile(r"[A-Za-z0-9_-]+")
PAGE_META = re.compile(r"<!-- page-meta.*?<!-- /page-meta -->", re.DOTALL)
LOADING = '<div id="result"><p class="muted">Loading forecasts…</p></div>'
# index.html's, word for word: the wide sky, from 1,100 px, where the list, Saved and Plan a swim span
# the page; a spot's page spans it from 801 px. The narrower screens' sky is in the page (with_inline_sky).
SKY_PRELOAD = '<link rel="preload" href="icons/fells-wide.webp" as="image" fetchpriority="high" media="(min-width: 1100px)">'
SPOT_SKY_PRELOAD = SKY_PRELOAD.replace('1100px', '801px')
# The picture behind the opening of each view on a phone (index.html, .lead::before and .answer::before),
# written into the app page's style as a data address. It is that screen's largest paint (LCP). Fetched,
# it arrived 0.7 s after the page on a slow phone connection, sharing it with the fonts and the forecast;
# in the page it paints with the first paint: 1.46 s became 0.91 s with the stylesheet change in index.html
# (5 Nov 2026, a probe on slow-4G throttling; 8 Nov, 20 of 20 Lighthouse devtools-throttled runs on a GitHub runner at 0.93-0.96 s). It adds 10.7 kB to each app page compressed and saves the picture's 9.0 kB request: 1.7 kB more
# on a first visit, 10.7 kB more on a later page that would have had the picture cached.
SKY_URL = "url(icons/fells.webp)"


def with_inline_sky(html: str) -> str:
    if html.count(SKY_URL) != 1:
        raise ValueError(f"index.html should name {SKY_URL} once, in .answer::before and .lead::before")
    data = base64.b64encode((TEMPLATE.parent / "icons" / "fells.webp").read_bytes()).decode()
    return html.replace(SKY_URL, f"url(data:image/webp;base64,{data})", 1)


# A spot's page that opens with its photo (guide.js, guideHero) shows no sky at any width (index.html,
# .answer:has(.hero)::before), and the photo is its first screen's largest paint (LCP). So its head asks for
# the photo, as soon as the head is read and before the 27 deferred scripts, in place of the wide sky,
# which a desktop fetched (26 kB) and never showed. 12 Nov 2026, Lighthouse on a phone, 20 runs each on a
# GitHub runner: the photo's request 0.77 s became 0.61 s and the LCP 2.79 s became 2.63 s; on a desktop
# 0.170 s became 0.156 s. The phone's inline sky stays: taking it out of these pages gained no LCP.
HERO_SRC = re.compile(r'<figure class="hero"><img src="(guides/photos/[a-z0-9][a-z0-9-]{0,78}\.jpe?g)"')


def with_hero_first(page: str, top: str) -> str:
    """A built spot page's head for its photo opening, where top (prerender_spots) has one; else as it was."""
    hero = HERO_SRC.search(top)
    if not hero:
        return page
    return page.replace(SPOT_SKY_PRELOAD, f'<link rel="preload" href="{hero.group(1)}" as="image" fetchpriority="high">', 1)
# The brand mark, inline in every page's header (the static pages carry the same markup), so it needs no path.
MARK = ('<svg aria-hidden="true" viewBox="0 0 512 512"><rect width="512" height="512" fill="#0f5a61"/><g transform="translate(36 150.562) scale(0.6875)"><path fill="#ffffff" d="M84,150 C79,147 78,141 84,137 C150,92 240,12 310,12 C348,14 382,85 422,130 C462,174 522,192 590,195 C525,214 382,199 300,172 L330,150 C345,125 322,86 285,86 C232,86 158,118 84,150 Z"/><path fill="#ffffff" d="M8,283 C3,281 3,276 8,272 C82,212 182,180 290,195 C380,207 440,232 502,230 C562,228 602,214 632,200 C604,256 532,318 420,318 C330,318 262,276 182,266 C112,257 52,272 8,283 Z"/><circle fill="#fe782e" cx="494" cy="70" r="55"/></g></svg>')
SITE_URL_ENV = "DIPCAST_SITE_URL"
# Optional page-view counter (Cloudflare Web Analytics). Off unless the repository
# variable is set; the token is public (it sits in the page), so it is a variable,
# not a secret. Since 5 Feb 2026 PECR (Schedule A1) lets a counter run without consent only
# if visitors get clear information and a free, simple way to object: counter.js loads it
# only for a browser that has not objected, and the home page has the button. The first
# string is the privacy notice's own lead, so the terms page's date is not touched.
COUNTER_TOKEN_ENV = "DIPCAST_CF_BEACON_TOKEN"
COUNTER_JS = TEMPLATE.parent / "counter.js"
# A long prose page whose <main> says data-sections="fold" gets this script: its sections fold on a phone.
SECTIONS_JS = STATIC / "sections.js"
SECTIONS_MARK = 'data-sections="fold"'
NO_COUNTER = ("and what it does not. Last updated 1 January 2027.", "There is no analytics script and no third-party tracking.")
WITH_COUNTER = ("and what it does not. Last updated 1 January 2027 (page-view counter).",
                ("Page views are counted with Cloudflare Web Analytics. Cloudflare states that it sets no cookies, "
                 "uses no local storage and does not fingerprint visitors. It sees your IP address when the counter "
                 "loads, as any web server would, and its "
                 '<a href="https://www.cloudflare.com/privacypolicy/">privacy policy</a> applies to that. '
                 "Your visits are not counted if you choose \"Don't count my visits\" under \"Saved spots, "
                 "offline use and your data\" at the bottom of the home page; the choice is kept in your browser. "
                 "Nor are they if your browser sends Global Privacy Control or Do Not Track. "
                 "There is no other analytics or tracking."))
# Tips through Ko-fi. Off unless the repository variable is a Ko-fi page's address. When on, the
# build writes support.html, links it from every page's foot and from About, and adds to the
# privacy notice what Ko-fi passes on (its privacy policy, read 5 Oct 2026: a tip shares the
# supporter's name or username and email address with the creator, who is then a controller).
# A plain link, never Ko-fi's widget, so no page loads anything from Ko-fi. One-off tips only:
# Open-Meteo's free plan excludes sites "that have subscriptions", so no Ko-fi memberships.
SUPPORT_URL_ENV = "DIPCAST_KOFI_URL"
SUPPORT_URL = re.compile(r"https://ko-fi\.com/[A-Za-z0-9_]{1,50}/?")
SUPPORT_LINK = re.compile(r'(<footer\b(?:(?!</footer>).)*?<a href="([^"]*?)feedback\.html">Feedback</a>)', re.DOTALL)
SUPPORT_ABOUT = ('<section><h2>Support SwimSignal</h2>\n<p>SwimSignal is free, with no adverts. If it has helped you, you can '
                 'leave a one-off tip towards what it costs to run. A tip changes no forecast and buys nothing extra. '
                 '<a href="support.html">How to tip, and other ways to help</a>.</p></section>\n')
SUPPORT_ABOUT_AT = "<section><h2>Help test it this winter</h2>"   # About's first tile (5 Dec 2026: the tiles are sections)
SUPPORT_PRIVACY = (
    '<h2 id="tips">If you leave a tip</h2>\n<p>Tips are made on Ko-fi, a separate website run by Ko-fi Labs Limited, '
    "and paid through Stripe or PayPal. What you give them is covered by Ko-fi's "
    '<a href="https://more.ko-fi.com/privacy">privacy policy</a> and the payment service\'s own. SwimSignal\'s pages '
    "send Ko-fi nothing: the support page has a plain link to Ko-fi, and loads no Ko-fi script or button.</p>\n"
    "<p>Ko-fi passes the operator your name or username, your email address and any message you write, and Stripe "
    "or PayPal show the payment's details, as they do for any payment. The operator uses these only to thank you or "
    "answer you, and to keep the records of money received that tax law requires. The basis is legitimate interests "
    "and, for the records, a legal obligation. They are never shared or sold, and never added to a mailing list. They "
    "are kept as long as tax law requires, then deleted.</p>\n\n")
# Map tiles. The OpenStreetMap Foundation's servers unless DIPCAST_TILES names another provider
# below and DIPCAST_TILE_KEY holds its key. OSM's tile policy says services "that seek donations
# should be especially aware that access may be withdrawn at any point", so move before tips go
# on. The key sits in the page, so it is a variable; lock it to the site's domain at the provider.
# Each provider's address, credit and privacy policy were read from its own pages on 5 Oct 2026:
# CARTO (carto.com/basemaps, /legal/basemap-terms: free to 5M tile requests a month for
# non-commercial use, 1M for commercial; without a key every tile says "API key required") and
# Thunderforest (/docs/map-tiles-api, /terms: Hobby plan 150,000 tiles a month). CARTO documents
# rastertiles/voyager; light_all is from its list of raster variants.
TILES_ENV, TILE_KEY_ENV = "DIPCAST_TILES", "DIPCAST_TILE_KEY"


def tile_filter(r1: str, r2: str, land: str, tint: tuple[str, str, str]) -> str:
    """The map's SVG filter (#tiles in index.html) for tiles drawn in other colours than
    OpenStreetMap's: grey land (luminance plus `land`), and water, where both alpha rows r1 and r2
    are 1, as the grey plus `tint`. Each row is the 4th row of a colour matrix (R G B A offset)."""
    lum = ".21 .7066 .0713 0"
    land_row = f"{lum} {land}"
    return ('<filter id="tiles" color-interpolation-filters="sRGB" x="0" y="0" width="1" height="1">\n'
            f'    <feColorMatrix in="SourceGraphic" type="matrix" result="r1" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  {r1}"/>\n'
            f'    <feColorMatrix in="SourceGraphic" type="matrix" result="r2" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  {r2}"/>\n'
            '    <feComposite in="r1" in2="r2" operator="arithmetic" k1="1" result="water"/>\n'
            f'    <feColorMatrix in="SourceGraphic" type="matrix" result="land" values="{land_row}  {land_row}  {land_row}  0 0 0 1 0"/>\n'
            f'    <feColorMatrix in="SourceGraphic" type="matrix" result="tint" values="{lum} {tint[0]}  {lum} {tint[1]}  {lum} {tint[2]}  0 0 0 1 0"/>\n'
            '    <feComposite in="tint" in2="water" operator="in" result="blue"/>\n'
            '    <feMerge><feMergeNode in="land"/><feMergeNode in="blue"/></feMerge>\n'
            '  </filter>')


# CARTO's colours, measured on its own tiles on 5 Oct 2026 (most common pixels, zooms 6, 7 and 10):
# Voyager land (251,248,243), water (213,232,235), parks (226,237,215); Positron land (250,250,248),
# water (212,218,220). OpenStreetMap's filter tinted Voyager's sea a third of the way and Positron's
# not at all, and left both lands white. These take each land to grey 235 and each water to the
# muted blue OpenStreetMap's water becomes, #bccfd8 (188,207,216): the grey land and blue water of
# docs/DESIGN.md. Water is where blue and green are both above red by about 10/255 (Voyager) or
# 5/255 (Positron); land, parks, roads and labels are not.
CARTO_FILTERS = {
    "voyager": tile_filter("-25 0 25 0 -1", "-30 30 0 0 -1", "-.04", ("-.147", "-.072", "-.037")),
    "positron": tile_filter("-60 0 60 0 -.8", "-80 80 0 0 -.8", "-.045", ("-.103", "-.028", ".007")),
}
TILE_FILTER = re.compile(r'<filter id="tiles".*?</filter>', re.DOTALL)
OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
_CARTO = {"name": "CARTO", "privacy": "https://carto.com/privacy/",
          "credit": OSM_ATTRIBUTION + ' contributors, &copy; <a href="https://carto.com/attribution/">CARTO</a>'}
_THUNDERFOREST = {"name": "Thunderforest", "privacy": "https://www.thunderforest.com/privacy/",
                  "credit": ('Maps &copy; <a href="https://www.thunderforest.com">Thunderforest</a>, Data &copy; '
                             '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>')}
TILE_PROVIDERS = {
    "osm": {"url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png", "credit": OSM_ATTRIBUTION,
            "name": "The OpenStreetMap Foundation", "privacy": "https://osmfoundation.org/wiki/Privacy_Policy"},
    "carto-voyager": {**_CARTO, "url": "https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png?key=__KEY__",
                      "filter": CARTO_FILTERS["voyager"]},
    "carto-positron": {**_CARTO, "url": "https://basemaps.cartocdn.com/rastertiles/light_all/{z}/{x}/{y}{r}.png?key=__KEY__",
                       "filter": CARTO_FILTERS["positron"]},
    "thunderforest-atlas": {**_THUNDERFOREST, "url": "https://api.thunderforest.com/atlas/{z}/{x}/{y}{r}.png?apikey=__KEY__"},
    "thunderforest-outdoors": {**_THUNDERFOREST, "url": "https://api.thunderforest.com/outdoors/{z}/{x}/{y}{r}.png?apikey=__KEY__"},
}
TILE_LINE = "L.tileLayer('{url}', {{ maxZoom: 19,\n  attribution: '{credit}' }})"
# The preconnect in index.html's head, for the tile host; with_tiles swaps the host, so the
# page opens the right connection early. No crossorigin: the tiles are plain images.
TILE_PRECONNECT = '<link rel="preconnect" href="{origin}">'


def tile_origin(url: str) -> str:
    """The scheme and host of a tile URL template: https://basemaps.cartocdn.com."""
    m = re.match(r"(https://[^/]+)/", url)
    if not m:
        raise ValueError(f"tile url has no https host: {url!r}")
    return m.group(1)
OSM_PRIVACY_LI = ('<li><b>The OpenStreetMap Foundation</b>, for the map images. Its '
                  '<a href="https://osmfoundation.org/wiki/Privacy_Policy">privacy policy</a> applies.</li>')
OSM_TERMS = "map tiles from the OpenStreetMap Foundation."
SUPPORT_RIGHTS = ("SwimSignal holds none, as described above;",
                  "SwimSignal holds none, as described above, apart from the details Ko-fi passes on when you leave a tip;")


def lead_skill(processed: Path = config.PROCESSED) -> dict | None:
    """How good a forecast for each day ahead has been, as a share of the same-day forecast's skill
    (Brier skill against climatology), for a picked day on a spot's page. Spills: the 2025 held-out
    test with archived rain forecasts, lead-calibrated and cross-fitted as the site runs it. Water
    quality: the leave-one-year-out replay on rivers, where the figure is shown. Held from rising
    with the days: a forecast further ahead is not better, and water quality's 0.64 at four days
    against 0.55 at three (29 Sep 2026) is noise in 907 river samples. None if the tables are
    missing."""
    try:
        leads = pd.read_csv(processed / "verification_leads_2025.csv").set_index("source")["brier_skill_vs_clim"]
        spill = [float(leads[f"forecast lead {k}, isotonic cross-fitted (odd/even months)"]) for k in range(5)]
        ev = json.loads((processed / "ecoli_model_eval.json").read_text())
        clim = next(r["brier_river"] for r in ev["loyo"] if r["model"] == "climatology by type")
        by = {r["lead"]: r["brier_river"] for r in ev["by_lead"] if r["exposure"] == "replayed exposure"}
        water = [1 - by[k] / clim for k in range(5)]
    except (OSError, KeyError, StopIteration, ValueError) as e:
        log.warning("lead skill tables unreadable, a picked day will not say how sure it is: %s", e)
        return None
    held = lambda xs: [round(min(xs[: k + 1]) / xs[0], 2) for k in range(len(xs))]
    return {"spill": held(spill), "water": held(water)}


# The test of the E. coli estimate on Welsh river samples (docs/WALES-PLAN-2026-10.md, task W10, run 10 Oct
# 2026): 185 samples at 11 stations on the Wye and the Tywi, 11 of them over 900 per 100 ml; the estimate
# averaged 32.4%, and its Brier score was worse than England's flat rate. Its summary file is not in git
# (data/processed/wales_ecoli_check.json in the main checkout), so its result is here, with where it is from.
WALES_ECOLI_TEST = {"n_samples": 185, "mean": 0.324, "observed": 0.059, "run": "2026-10-10",
                    "source": "docs/WALES-PLAN-2026-10.md, W10"}
# Shown skill on live samples: a Brier score better than the samples' own rate, and an AUC of at least this.
LIVE_SKILL_AUC = 0.6


def ecoli_check(live: dict | None = None) -> dict:
    """What a spot's page says about the E. coli estimate beside it (levels.js, ecoliNotes: shown all
    year, labelled with what is true today), for spots.json's `ecoli_check`. `live` is
    verification_live.json, as the scoring in refresh_all wrote it this build; its ecoli_live is each EA
    sample since the forecast began against the latest forecast issued before it (forecast_log.verify_ecoli).
    On 11 Oct 2026: 37 samples at 26 spots, AUC 0.52, Brier 0.107 against 0.104 for the samples' own rate,
    so no skill shown yet. The words follow the numbers each build; nothing here says how they read."""
    if live is None:
        p = config.state_read("verification_live.json")
        try:
            live = json.loads(p.read_text()) if p.exists() else None
        except (OSError, ValueError) as e:
            log.warning("verification_live.json unreadable, the E. coli label leaves out its live record: %s", e)
            live = None
    e = (live or {}).get("ecoli_live") or {}
    o = e.get("overall") or {}
    out: dict = {"wales": WALES_ECOLI_TEST}
    if e.get("n_samples") and o.get("auc") is not None and o.get("brier") is not None:
        clim = o.get("climatology_brier")
        out["live"] = {"n_samples": int(e["n_samples"]), "n_sites": e.get("n_sites"), "auc": round(float(o["auc"]), 2),
                       "brier": round(float(o["brier"]), 3), "climatology_brier": None if clim is None else round(float(clim), 3),
                       "skill": bool(clim is not None and o["brier"] < clim and o["auc"] >= LIVE_SKILL_AUC)}
    return out


# Alerts (push/): on when both repository variables are set. The Worker's address and its public
# key sit in spots.json for the page; the private key never leaves the Worker.
PUSH_URL_ENV, PUSH_KEY_ENV = "DIPCAST_PUSH_URL", "DIPCAST_VAPID_PUBLIC_KEY"
# Alerts for a date (push/README.md, "Alerts for a date"): "1" once the Worker that takes dates is
# deployed. It adds "dates": true to the push settings in spots.json, which is what shows "Alert me
# about this date" on the organisers' page; an older Worker would refuse the request.
PUSH_DATES_ENV = "DIPCAST_PUSH_DATES"
# Saved-spot alerts for official advice (push/README.md, "Official advice at a saved spot"): "1" once the
# Worker that sends them is deployed. It adds "advice": true to the push settings in spots.json, which
# changes the Alerts tile's and the privacy notice's words, and makes scripts/alerts.js put
# "advice_alerts": true in alerts.json, which is what lets the Worker send them. So the words and the
# sending switch on in the same build; an older Worker ignores the flag.
PUSH_ADVICE_ENV = "DIPCAST_PUSH_ADVICE"
# Back to low risk (push/README.md, "Back to low risk"): "1" once the Worker that takes the requests is deployed.
# It adds "clears": true to the push settings in spots.json, which shows "Tell me when it is back to low risk" on
# a raised spot's page and changes the Alerts tile's and the privacy notice's words, and makes scripts/alerts.js
# put "clear_alerts": true in alerts.json, which is what lets the Worker send them. An older Worker would refuse
# the request, so the Worker goes first.
PUSH_CLEARS_ENV = "DIPCAST_PUSH_CLEARS"
# Days that suit you (push/README.md, "Days that suit you"): "1" once the Worker that takes the choices is deployed. It
# adds "suits": true to the push settings in spots.json, which shows the choices on a saved place's page and changes the
# Alerts tile's and the privacy notice's words, and makes scripts/alerts.js put "suit_alerts": true (with each day's
# daylight and water figures) in alerts.json, which is what lets the Worker send them. An older Worker would refuse the
# request, so the Worker goes first. The workflow must pass the variable to the build (.github/workflows/site.yml).
PUSH_SUITS_ENV = "DIPCAST_PUSH_SUITS"
# Watch my swims (push/README.md, "Watch my swims"): "1" once the Worker that takes the choices is deployed, or "river" to
# send the river's level words too. It adds "watch": true (and "watch_rivers": true) to the push settings in spots.json,
# which shows the choices under Alerts on the Saved page and changes the consent's and the privacy notice's words, writes
# data/watch.json, and makes scripts/alerts.js put "watch_alerts": true in alerts.json, which is what lets the Worker send
# them. An older Worker would refuse the request, so the Worker goes first. The switch is in switches.toml.
PUSH_WATCH_ENV = "DIPCAST_PUSH_WATCH"
# With alerts on, the privacy notice's sentences that say nothing leaves the device, and that
# SwimSignal holds no personal data, would be untrue: each is swapped for one that is not. A test
# checks that every one is still in the notice, so a rewrite cannot leave one behind unswapped.
PUSH_SWAPS = [
    ("<li>Your saved spots, your last plan, your swim journal and your location stay on your device.</li>",
     "<li>Your location, your last plan and your swim journal stay on your device. So do your saved spots, unless you turn on alerts.</li>"),
    ("It stays on your device: it is not sent to SwimSignal or to anyone else.",
     "It stays on your device: it is not sent to SwimSignal or to anyone else, unless you turn on alerts (below)."),
    ("SwimSignal holds none, as described above;",
     "SwimSignal holds none except, if you turn on alerts, the record described under Alerts, which turning them off deletes;"),
    ('at the bottom of the home page. Clearing this site\'s data removes it too.',
     'at the bottom of the home page. Alerts need it, so turning it off turns them off too. Clearing this site\'s data removes it too.'),
]


# Email alerts (push/src/email.js, in the same Worker): on when DIPCAST_EMAIL_URL is set to the
# Worker's address, which the Saved page then posts sign-ups to. The Worker refuses them until its own
# secrets are set too (push/README.md, "Email alerts"), so set this variable last.
EMAIL_URL_ENV = "DIPCAST_EMAIL_URL"


def push_config() -> dict | None:
    url, key = (os.environ.get(PUSH_URL_ENV, "").strip(), os.environ.get(PUSH_KEY_ENV, "").strip())
    if not (url or key):
        return None
    # An https address and a 65-byte P-256 public key in base64url (87 characters, no padding).
    if not (re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?/", url) and re.fullmatch(r"[A-Za-z0-9_-]{87}", key)):
        log.warning("%s must be https://host/ and %s a base64url P-256 public key: alerts left off", PUSH_URL_ENV, PUSH_KEY_ENV)
        return None
    dates = os.environ.get(PUSH_DATES_ENV, "").strip().lower()
    if dates not in ("", "0", "1", "true"):
        log.warning("%s must be 1 or unset: alerts for a date left off", PUSH_DATES_ENV)
    advice = os.environ.get(PUSH_ADVICE_ENV, "").strip().lower()
    if advice not in ("", "0", "1", "true"):
        log.warning("%s must be 1 or unset: alerts for official advice left off", PUSH_ADVICE_ENV)
    clears = os.environ.get(PUSH_CLEARS_ENV, "").strip().lower()
    if clears not in ("", "0", "1", "true"):
        log.warning("%s must be 1 or unset: back to low risk left off", PUSH_CLEARS_ENV)
    suits = os.environ.get(PUSH_SUITS_ENV, "").strip().lower()
    if suits not in ("", "0", "1", "true"):
        log.warning("%s must be 1 or unset: days that suit you left off", PUSH_SUITS_ENV)
    watch = os.environ.get(PUSH_WATCH_ENV, "").strip().lower()
    if watch not in ("", "0", "1", "true", "river"):
        log.warning("%s must be 1, river or unset: Watch my swims left off", PUSH_WATCH_ENV)
    return {"url": url, "key": key, **({"dates": True} if dates in ("1", "true") else {}),
            **({"advice": True} if advice in ("1", "true") else {}), **({"clears": True} if clears in ("1", "true") else {}),
            **({"suits": True} if suits in ("1", "true") else {}), **({"watch": True} if watch in ("1", "true", "river") else {}),
            **({"watch_rivers": True} if watch == "river" else {})}


def email_config() -> dict | None:
    url = os.environ.get(EMAIL_URL_ENV, "").strip()
    if not url:
        return None
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?/", url):
        log.warning("%s must be https://host/: email alerts left off", EMAIL_URL_ENV)
        return None
    return {"url": url}


# Ask SwimSignal (ask/, the Worker): on when DIPCAST_ASK_URL is set to the Worker's address. It puts
# "ask": {"url": ...} in spots.json, which shows the question tile on Plan a swim (ask.js), and adds the
# privacy notice's section. Set it only once the Worker is deployed and answering (ask/README.md).
ASK_URL_ENV = "DIPCAST_ASK_URL"


def ask_config() -> dict | None:
    url = os.environ.get(ASK_URL_ENV, "").strip()
    if not url:
        return None
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?/", url):
        log.warning("%s must be https://host/: Ask SwimSignal left off", ASK_URL_ENV)
        return None
    return {"url": url}


# Action counts (actions/, the Worker, and its README): on when DIPCAST_ACTIONS_URL is set to the Worker's address.
# It goes in the app's head as <meta name="swimsignal-actions">, which turns on countAction in index.html, and the
# privacy notice gains its section, two sentences change and "(action counts)" follows its date. What the section says
# is what actions/src/index.js does: a day's totals, and per-spot totals for three actions; no IP address, user agent,
# cookie or identifier. Set it only once the Worker is deployed and answering (actions/README.md, "Deploying").
ACTIONS_URL_ENV = "DIPCAST_ACTIONS_URL"
ACTIONS_META = '<meta name="swimsignal-actions" content="{url}">'
ACTIONS_PRIVACY = (
    '<h2 id="action-counts">Action counts</h2>\n<p>To learn whether the site is useful, SwimSignal counts how often twenty-one '
    "things are done on it: a spot's page opened, a day picked on a spot's page, a spot or a beach saved, a plan made on Plan a "
    "swim, alerts turned on, an alert asked for on a spot's page for a date, an alert asked for on a spot's page for "
    "when it is back to low risk, \"Log a swim here\" pressed, a row of the spill feed on the home page opened, search "
    "opened on a phone, a day picked on a phone's map, a place you saved shown to you again on a later day (at most once a "
    "day), \"Watch this swim\" pressed, what suits you kept (that you did, not what you chose), a share button "
    "pressed, a shared link opened, SwimSignal added to a Home Screen where the browser says so, a place or \"more changes\" pressed under what has changed since you looked, the first time and again on a later day, Choose where to swim used for "
    "the first time, and Choose where to swim used again on a later day (at most once a day). Your browser works out "
    "that you came back from the saved places it keeps, and does not send which place or when you last looked. For saved "
    "beaches it keeps the date each was last shown to you, and the date it last counted a return; for what has changed, it keeps "
    "the date you last pressed one; for Choose where to swim, the date you last used it. None of these dates is sent. When you do one, your browser sends SwimSignal's counting service, which runs on "
    "Cloudflare Workers, the name of the action and, for the first three, which spot or beach. The service adds one to that "
    "day's total and keeps nothing else: not your IP address, not your browser's details, no cookie and no identifier, "
    "so it cannot tell whether two actions came from the same person or the same device. Apart from those dates, nothing "
    "is stored on your device for it. The daily totals hold nothing about anyone, and are kept to compare one week with another. "
    "Cloudflare sees your IP address when the count is sent, as any web server would; "
    '<a href="https://www.cloudflare.com/privacypolicy/">Cloudflare\'s privacy policy</a> applies to that. Your actions '
    "are not counted if you choose \"Don't count my visits\" under \"Saved spots, offline use and your data\" at the "
    "bottom of the home page, or if your browser sends Global Privacy Control or Do Not Track.</p>\n")
# The short version's sentence about analytics, with the page-view counter off and on (NO_COUNTER, WITH_COUNTER).
ACTIONS_SWAPS = [
    (NO_COUNTER[1], "There is no third-party tracking. Twenty-one actions, such as saving a spot, are counted as daily totals "
                    "that hold nothing about who did them (see Action counts)."),
    ("There is no other analytics or tracking.", "Twenty-one actions, such as saving a spot, are also counted as daily totals "
     "that hold nothing about who did them (see Action counts). There is no other analytics or tracking."),
]


# Counting the forecast card on other sites (embed.html, embed.js countShown): one count, with the place's id, each time
# a card is shown on another website. Off unless DIPCAST_EMBED_COUNT is "1" and the action counter is on: it needs the
# Worker to accept "embed" (actions/src/index.js, deployed after this change) and Ethan's word on the privacy notice's
# added sentences (EMBED_PRIVACY). With it on, embed.html gets the counter's address. The card is not one of the things
# "done on" the site, so the notice's count of actions is left as it is (it moves with other switches, such as the kept
# swim's, actions/patches/count-kept-swims.patch): the card gets sentences of its own, anchored on words no switch changes.
EMBED_COUNT_ENV = "DIPCAST_EMBED_COUNT"
EMBED_PRIVACY = [
    (" When you do one, your browser sends", " SwimSignal also counts how often its forecast card is shown on another "
     "website (the card a club or a centre can put on its own pages), with which spot; the card sends that itself, never "
     "the rest of the page it is on, and holds nothing about that page. When you do one, your browser sends"),
    ("or if your browser sends Global Privacy Control or Do Not Track.</p>", "or if your browser sends Global Privacy Control or "
     "Do Not Track. Browsers keep a card on another website apart from this one, so there only Global Privacy Control and "
     "Do Not Track are sure to stop the card's count.</p>"),
]
EMBED_SHORT = ("(see Action counts).", "(see Action counts), and so are SwimSignal's forecast cards shown on other websites.")


def embed_count_on() -> bool:
    return os.environ.get(EMBED_COUNT_ENV, "").strip() == "1"


def actions_url() -> str | None:
    url = os.environ.get(ACTIONS_URL_ENV, "").strip()
    if not url:
        return None
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:\d+)?/", url):
        log.warning("%s must be https://host/: action counts left off", ACTIONS_URL_ENV)
        return None
    return url


def with_actions(html: str, name: str, url: str | None) -> str:
    """With action counts on: the app's head names the Worker, and the privacy notice says what is counted. Run after
    with_counter, whose sentence it may change. Unchanged with url None."""
    if not url:
        return html
    if name == "index.html":
        if "</head>" not in html:
            raise ValueError("index.html has no </head> for the action counter's address")
        return html.replace("</head>", ACTIONS_META.format(url=escape(url)) + "</head>", 1)
    if name == "privacy.html":
        if "<h2>The server version</h2>" not in html:
            raise ValueError("privacy.html has lost its heading The server version, before which the action counts go")
        swapped = [a for a, _ in ACTIONS_SWAPS if a in html]
        if len(swapped) != 1:
            raise ValueError("privacy.html: the short version's analytics sentence no longer matches ACTIONS_SWAPS")
        said = dict(ACTIONS_SWAPS)[swapped[0]]
        section = ACTIONS_PRIVACY
        if embed_count_on():   # the card on other sites is counted too (EMBED_PRIVACY)
            if EMBED_SHORT[0] not in said:
                raise ValueError("ACTIONS_SWAPS has lost '(see Action counts).', which EMBED_SHORT extends")
            said = said.replace(*EMBED_SHORT, 1)
            for a, b in EMBED_PRIVACY:
                if a not in section:
                    raise ValueError(f"ACTIONS_PRIVACY has lost {a!r}, which EMBED_PRIVACY changes")
                section = section.replace(a, b, 1)
        html = html.replace(swapped[0], said, 1)
        html = html.replace("<h2>The server version</h2>", section + "<h2>The server version</h2>", 1)
        return privacy_updated(html, "action counts")
    return html


# With Ask on, the privacy notice gains this section before "The server version", and "(Ask SwimSignal)"
# after its date. What it says is what ask/src/index.js does: the question goes to the Worker and to
# Anthropic; the Worker keeps a keyed hash of the connection and the day, deleted the day after, and the
# day's total spend, and logs no question. Anthropic's own retention is its, under its commercial terms.
ASK_PRIVACY = (
    '<h2 id="ask">Ask SwimSignal</h2>\n<p>On Plan a swim you can ask a question in your own words. When you press Ask, '
    "your question is sent to SwimSignal's Ask service, which runs on Cloudflare Workers, and from there to Anthropic, "
    "whose AI model, Claude, reads SwimSignal's published data to answer it. Nothing else is sent: not your location, "
    "your saved spots or your plan. Do not put your name or other personal details in a question. SwimSignal does not "
    "keep your question or its answer. To limit how many questions one connection can ask in a day, the service keeps "
    "a count under a keyed hash of your IP address and the day, never the address itself, and deletes it the day "
    "after. It also keeps each day's total number of questions and what they cost, with nothing that links them to "
    "anyone. Anthropic processes the question for SwimSignal and keeps it for a limited time under its own terms; "
    '<a href="https://www.anthropic.com/legal/privacy">Anthropic\'s privacy policy</a> applies to that. Cloudflare '
    "sees your IP address when you press Ask, as any web server would; "
    '<a href="https://www.cloudflare.com/privacypolicy/">Cloudflare\'s privacy policy</a> applies to that. Either '
    "may handle the question outside the UK under its own safeguards. The basis is SwimSignal's legitimate interest "
    "in answering the question you chose to ask. The answer is written by an AI model from SwimSignal's data and can "
    "be wrong: check a spot's page and the signs at the water.</p>\n")


def with_ask(html: str) -> str:
    """The privacy notice with Ask SwimSignal on: its section before "The server version", and its name after the date."""
    if "<h2>The server version</h2>" not in html:
        raise ValueError("privacy.html has lost its heading The server version, before which Ask's section goes")
    html = html.replace("<h2>The server version</h2>", ASK_PRIVACY + "<h2>The server version</h2>", 1)
    return privacy_updated(html, "Ask SwimSignal")


def with_push(html: str, on: bool, email: bool = False, dates: bool = False, advice: bool = False, clears: bool = False,
              suits: bool = False, watch: bool = False, watch_rivers: bool = False) -> str:
    """The privacy page: the alerts section when alerts are on (in the browser, by email or both),
    else the planned-feature note. dates: alerts for a date are on too (DIPCAST_PUSH_DATES). advice:
    saved-spot alerts for official advice are on too (DIPCAST_PUSH_ADVICE). clears: a spot's "back to low
    risk" message can be asked for too (DIPCAST_PUSH_CLEARS). suits: days that suit you can be set too
    (DIPCAST_PUSH_SUITS). watch, watch_rivers: Watch my swims can be turned on too (DIPCAST_PUSH_WATCH)."""
    if not (on or email):
        return html
    # An email sign-up sends the saved spots too, and its record is described under Alerts, so the
    # first three swaps hold for it. The offline copy's sentence is about browser alerts only.
    for a, b in PUSH_SWAPS if on else PUSH_SWAPS[:3]:
        html = html.replace(a, EMAIL_OFFLINE_SWAP if (email and a == PUSH_SWAPS[3][0]) else b)
    if email:
        html = html.replace(PUSH_SWAPS[0][1], PUSH_SWAPS[0][1] + "\n" + EMAIL_SHORT_LINE, 1)
    push_section = PUSH_PRIVACY
    for a, b in PUSH_ADVICE_SWAPS if on and advice else []:
        push_section = push_section.replace(a, b)
    for a, b in PUSH_DATES_SWAPS if on and dates else []:
        push_section = push_section.replace(a, b)
    for a, b in PUSH_DATES_PAGE_SWAPS if on and dates else []:
        html = html.replace(a, b)
    for a, b in PUSH_CLEARS_SWAPS if on and clears else []:   # after the dates': one of them ends where a dates swap ends
        push_section = push_section.replace(a, b)
    for a, b in PUSH_SUITS_SWAPS if on and suits else []:   # its "befores" are untouched by the swaps above
        push_section = push_section.replace(a, b)
    for a, b in PUSH_WATCH_SWAPS if on and watch else []:   # last, in the same way
        push_section = push_section.replace(a, b.replace(WATCH_FLOODS, WATCH_RIVERS) if watch_rivers else b)
    section = (push_section + "\n" if on else "<h2>Alerts</h2>\n") + (EMAIL_PRIVACY if email else "")
    html = re.sub(r"<h2>If alerts are added</h2>\s*<p>.*?</p>", lambda _: section.rstrip("\n"), html, count=1, flags=re.DOTALL)
    # A section a switch adds is named after the notice's date, as the counter, tips and map images are, so a reader
    # does not find new text under an old date (docs/OPPORTUNITIES-2026-12.md, item 1).
    for named, said in ((email, "email alerts"), (on and clears, "back to low risk alerts"), (on and suits, "alerts for days that suit you"),
                        (on and watch, "Watch my swims")):
        if named:
            html = privacy_updated(html, said)
    return html


PUSH_PRIVACY = (
    "<h2>Alerts</h2>\n<p>If you turn on alerts on the Saved page, your browser gives SwimSignal a push address: a "
    "long random web address, run by your browser's maker (Google, Apple, Mozilla or Microsoft), that delivers "
    "notifications to this browser. SwimSignal's alert service stores that address, with the identifiers of your "
    "saved spots and, if you tick the weekly note, that you asked for it, and nothing else: no name, email address "
    "or location. It uses them only to send a notification when one of those spots' forecast reaches high or very high "
    "risk and, if you asked, a weekly note on Thursday evenings with the days of lowest pollution risk ahead at those spots. "
    "The weekly note is "
    "off until you tick it, and unticking it stops it. Each notification passes through your browser maker's push "
    "service, encrypted so that the push service cannot read it; that company is responsible for its own service. "
    "Your browser also keeps a note of what it last sent, so that an unchanged list is sent again only about once a "
    "week. The basis is "
    "your consent: you turn alerts on, and you can turn them off on the Saved page at any time, which withdraws it. "
    "An alert can be late or not come at all, so no alert does not mean the water is clean. The record is kept "
    "until you turn alerts off, remove all your saved spots or turn off the offline copy (alerts need it), or until "
    "your browser's push service says the address no longer works; then it is deleted. The alert service runs on "
    "Cloudflare Workers, which may handle the record outside the UK under its own safeguards, and which sees your "
    "IP address when you turn alerts on or off or change your saved spots, and about once a week when you open the "
    "site, as any web server would; "
    '<a href="https://www.cloudflare.com/privacypolicy/">Cloudflare\'s privacy policy</a> applies to that. '
    "To limit how many of these requests one connection can send in a day, the service counts them under a keyed hash "
    "of your IP address and the day, never the address itself, and deletes the count within two days.</p>")

# Saved-spot alerts for official advice, once DIPCAST_PUSH_ADVICE is set: one more use of the same record,
# nothing more stored. Each "before" is in PUSH_PRIVACY (a test checks), and none is in a date swap's.
PUSH_ADVICE_SWAPS = [
    ("to send a notification when one of those spots' forecast reaches high or very high risk",
     "to send a notification when one of those spots' forecast reaches high or very high risk, or when official "
     "advice is newly shown at one of them"),
]

# Back to low risk (push/README.md, "Back to low risk"), once DIPCAST_PUSH_CLEARS is set: the record can also
# hold up to 10 spots to hear about, each with the day the request lapses, for one message each. Each "before"
# is in PUSH_PRIVACY and still there after the advice and date swaps (a test checks), which run first.
PUSH_CLEARS_SWAPS = [
    (", and nothing else: no name, email address or location.",
     ", and, if you ask on a spot's page to hear when it is back to low risk, that spot's identifier and the day "
     "the request lapses, and nothing else: no name, email address or location."),
    ("The weekly note is off until you tick it, and unticking it stops it. ",
     "The weekly note is off until you tick it, and unticking it stops it. If you ask to hear when a spot is back "
     "to low risk, the alert service sends one notification the first time that spot's forecast level is low risk "
     "again, unless official advice restricting swimming shows there. It gives the forecast's level, not a test of "
     "the water. The request is deleted once that notification is sent, when you stop it on the spot's page, or "
     "after 14 days if the spot has not returned to low risk. Your browser keeps a note of the spots you asked "
     "about, so that the page can show which are on. "),
]

# Days that suit you (push/README.md, "Days that suit you"), once DIPCAST_PUSH_SUITS is set: the record can also hold, for
# up to 10 places, the choices set on a saved place's page and the days it was told about. A draft for Ethan to read
# before he sets the variable. Each "before" is in PUSH_PRIVACY and untouched by every other swap (a test checks).
PUSH_SUITS_SWAPS = [
    ("SwimSignal's alert service stores that address, with the identifiers of your ",
     "SwimSignal's alert service stores that address, with the choices you set for days that suit you (described "
     "below), the identifiers of your "),
    ("Each notification passes through your browser maker's push ",
     "If you set, on a saved place's page, what suits you there (a level of risk, a water temperature, which days, and "
     "mornings or evenings), the record holds those choices for that place, with the day you were last sent a message "
     "about it and the days it named. The alert service sends a notification when a coming day in the forecast matches "
     "them, at most one a day for each place and only between 7 am and 9 pm. It gives the forecast, not a test of the "
     "water. The choices are deleted when you stop them on the place's page. "
     "Each notification passes through your browser maker's push "),
]

# Watch my swims (push/README.md, "Watch my swims"), once DIPCAST_PUSH_WATCH is set: the record can also hold the choices
# made on the Saved page and, only for waves, the saved beaches. A draft for Ethan to read before he sets the switch. Each
# "before" is in PUSH_PRIVACY and there once after every other swap (a test checks).
WATCH_FLOODS = "whether you want to hear of flood alerts"
WATCH_RIVERS = "whether you want to hear of flood alerts and a high or fast-rising river"
PUSH_WATCH_SWAPS = [
    ("alert service stores that address, with the ",
     "alert service stores that address, with your choices for Watch my swims if you turn it on (described below), the "),
    ("The basis is your consent: you turn alerts on",
     f"If you turn on Watch my swims on the Saved page, the record holds {WATCH_FLOODS}, whether you want to hear when "
     "things ease, the wave height you picked and, only if you picked one, the identifiers of your saved beaches. The "
     "alert service then sends its notifications about your saved places between 7 am and 9 pm only, and sends one too when a "
     "saved spot goes from high to very high risk or something you chose changes. Your browser keeps a note of these "
     "choices, so that the page can show them. They are deleted when you turn off Watch my swims or alerts. While "
     "beaches are watched, the record is kept even if you remove all your saved spots. "
     "The basis is your consent: you turn alerts on"),
]

# Alerts for a date (push/README.md, "Alerts for a date"), once DIPCAST_PUSH_DATES is set: the record
# can also hold up to 10 pairs of a spot and a date, for one more use, and is kept while it has any.
# A plan's outing (outing.js, "Alert me about this outing") asks for the same pairs the same way: its spot
# and its backup, each on the plan's day, counted in the same 10 and deleted after the same date.
# Each "before" is in PUSH_PRIVACY (a test checks), so a rewrite cannot leave one unswapped.
PUSH_DATES_SWAPS = [
    ("saved spots and, if you tick the weekly note, that you asked for it, and nothing else",
     "saved spots, if you tick the weekly note, that you asked for it, and, if you ask for alerts about a date on "
     "the organisers' page or about an outing on Plan a swim, up to 10 pairs of a spot and a date (for an outing, "
     "its spot and its backup, each with the outing's day, but not its time or where you start from), and nothing else"),
    ("with the days of lowest pollution risk ahead at those spots. ",
     "with the days of lowest pollution risk ahead at those spots, and, for each spot and date you asked about, a "
     "notification when that day's forecast first appears, and after that when its risk moves to or from high or "
     "very high or the official notice at that spot changes. Each spot and date "
     "is deleted once the date has passed. "),
    ("so that an unchanged list is sent again only about once a week. ",
     "so that an unchanged list is sent again only about once a week, and of the spots and dates it asked about, "
     "so that the page can show which are on. "),
    ("you can turn them off on the Saved page at any time, which withdraws it.",
     "you can turn them off on the Saved page at any time, which withdraws it; the alerts for a date can also be "
     "stopped on the organisers' page, and those for an outing on its plan."),
    ("until you turn alerts off, remove all your saved spots or turn off the offline copy",
     "until you turn alerts off, remove all your saved spots and dates, or turn off the offline copy"),
    ("turn alerts on or off or change your saved spots",
     "turn alerts on or off, change your saved spots or change the dates you asked about"),
]
# The kept plan's sentence in the notice's own text (pages/privacy.html, Plan a swim), which would say an
# outing is never sent: with date alerts on, it says when it is. The "before" is in privacy.html (a test checks).
PUSH_DATES_PAGE_SWAPS = [
    ("It stays on your device and is not sent anywhere; clearing this site's data removes it.",
     "It stays on your device and is not sent anywhere, unless you ask for alerts about the outing: then its spot, "
     "its backup and its day are sent, as described under Alerts. Clearing this site's data removes the plan."),
]


# With email alerts on, the privacy notice gains this section under Alerts, a line in its short
# version, and, with browser alerts on too, an offline-copy sentence that names browser alerts only.
# What the law asks, and where this section answers it (checked 4 Oct 2026, not by a lawyer):
# - UK GDPR Article 6(1)(a) and Article 7: consent as the basis, given by a clear act (the sign-up and
#   the confirmation), shown by a record (the time of confirming), and as easy to withdraw as to give
#   (one click in every email). ICO, "What is valid consent?":
#   https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/consent/what-is-valid-consent/
# - UK GDPR Articles 13 and 28: say who receives the data and why; the email service is a processor,
#   so a contract with the Article 28(3) terms is needed (Resend's DPA, part of its terms of service).
#   Articles 44-46: transfers outside the UK need safeguards (its DPA's section 6.4, the UK Addendum
#   to the EU standard contractual clauses).
# - PECR regulations 22 and 23 govern direct marketing by email. These alerts are service messages,
#   with no promotion, which the ICO says are not direct marketing ("Identify direct marketing", last
#   updated 20 August 2025:
#   https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/direct-marketing-guidance/identify-direct-marketing/).
#   They meet regulation 23 anyway: the sender is named and every email has a working way to stop them.
EMAIL_SHORT_LINE = ("<li>If you sign up for email alerts, SwimSignal keeps your email address and your list of spots "
                    "until you unsubscribe.</li>")
EMAIL_OFFLINE_SWAP = ("at the bottom of the home page. Browser alerts need it, so turning it off turns them off too; email "
                      "alerts do not. Clearing this site's data removes it too.")
EMAIL_PRIVACY = (
    '<h3 id="email-alerts">Email alerts</h3>\n'
    "<p>If you sign up for email alerts on the Saved page, your browser sends SwimSignal's alert service your email "
    "address and the identifiers of your saved spots. The service emails you a link to confirm, and sends nothing else "
    "to that address until you open the link and press Confirm. A request that is not confirmed is deleted after two "
    "days. When you confirm, the service keeps your address, the identifiers of those spots and the time you "
    "confirmed, and nothing else. It uses them only to email you when one of those spots' forecast reaches high or very "
    "high risk, at most once a day for each spot, and once more if it goes from high "
    "to very high risk. To change the spots, you sign up again; the new list replaces the old one when you confirm "
    "it.</p>\n"
    "<p>The emails contain the forecast and nothing to sell. They carry no tracking: no images, no pixels that report "
    "when you open them, and links that go straight to this site. The basis is your consent: you sign up and confirm, "
    "and you can withdraw it at any time with the unsubscribe link in every email, or the unsubscribe button your "
    "email program may show. Either deletes your address and your list of spots at once. You can also reply to an "
    "alert or email the operator to be removed. If an email to your address cannot be delivered for good, or you "
    "mark one as spam, the email service tells the alert service, which deletes your address and your list of spots "
    "at once. An alert can be late or not come at all, so no alert does not mean the water is clean.</p>\n"
    "<p>To limit sign-ups, the service counts them for an hour under a scrambled form of your IP address, made with a "
    "secret key, and counts confirmation emails to each address for a day under a scrambled form of the address; the "
    "counts delete themselves, and the IP address itself is not stored.</p>\n"
    "<p>The emails are sent by Resend (Plus Five Five, Inc.), an email service in the United States, which acts only on "
    "SwimSignal's instructions under a data processing agreement. That agreement covers transfers from the UK with "
    "the UK's addendum to the EU standard contractual clauses. Resend keeps its record of each email it sends, "
    "including your address, for 30 days. The alert service runs on Cloudflare Workers, which may handle your address "
    "outside the UK under its own safeguards, and which sees your IP address when you sign up, confirm or "
    "unsubscribe, as any web server would. "
    '<a href="https://resend.com/legal/privacy-policy">Resend\'s privacy policy</a> and '
    '<a href="https://www.cloudflare.com/privacypolicy/">Cloudflare\'s privacy policy</a> apply to what each of them '
    "does for its own purposes.</p>\n")


def write_alerts(site: Path, root: str, push_on: bool) -> bool:
    """alerts.json beside spots.json: each spot's level and headline by the page's own rules
    (scripts/alerts.js runs levels.js in Node). Without Node the file is not written; with alerts
    on that stops them, so it is announced."""
    try:
        subprocess.run(["node", str(ROOT / "scripts" / "alerts.js"), str(site / "data" / "spots.json"),
                        str(site / "data" / "alerts.json"), root], check=True, capture_output=True, text=True, timeout=120)
        return True
    except (OSError, subprocess.SubprocessError) as e:
        msg = f"alerts.json not written ({getattr(e, 'stderr', '') or e})"
        if push_on:
            announce(msg)
        else:
            log.warning("%s", msg)
        return False


def write_watch(site: Path, results: list[dict], snapshots: list[dict], generated_at: str, push: dict | None) -> int:
    """data/watch.json for Watch my swims (src/dipcast/watch.py), only while it is on. Returns how many beaches it has;
    a failure leaves no file, and the Worker then sends none of these messages. After the pages, which wait for the
    hourly waves (coast_hours.collect)."""
    out = site / "data" / "watch.json"
    out.unlink(missing_ok=True)
    if not (push and push.get("watch")):
        return 0
    from dipcast import watch
    try:
        names = {s["id"]: s["name"] for doc in snapshots for s in (doc or {}).get("sites") or [] if s.get("id") and s.get("name")}
        doc = watch.document(results, names, generated_at, levels=bool(push.get("watch_rivers")))
        out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
        return len(doc["beaches"])
    except Exception as e:  # noqa: BLE001 - a file for the alert service must not stop the site
        announce(f"watch.json not written ({type(e).__name__}: {e}): Watch my swims sends nothing on this forecast")
        return 0


def with_counter(html: str, token: str | None) -> str:
    """Add the counter's script to a page and, on the privacy page, say so. Without a
    plausible token (16-64 letters and digits, so nothing can break out of the
    attribute) the page is returned unchanged."""
    if not token:
        return html
    if not re.fullmatch(r"[A-Za-z0-9]{16,64}", token):
        log.warning("%s is not 16-64 letters and digits: page-view counter left off", COUNTER_TOKEN_ENV)
        return html
    beacon = '<script id="page-counter">' + COUNTER_JS.read_text().replace("__TOKEN__", token) + "</script>"
    html = html.replace("</head>", beacon + "</head>", 1)
    for a, b in zip(NO_COUNTER, WITH_COUNTER):
        html = html.replace(a, b)
    return html


def tile_config() -> dict | None:
    """The map tile provider, or None for OpenStreetMap's own servers. A provider not in
    TILE_PROVIDERS, or one with no plausible key, is refused with a warning and the map stays on
    OpenStreetMap: a wrong key would draw "API key required" on every tile."""
    name = os.environ.get(TILES_ENV, "").strip().lower()
    if not name or name == "osm":
        return None
    key = os.environ.get(TILE_KEY_ENV, "").strip()
    if name not in TILE_PROVIDERS:
        log.warning("%s=%r is not one of %s: map tiles left on OpenStreetMap", TILES_ENV, name, ", ".join(TILE_PROVIDERS))
        return None
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", key):
        log.warning("%s is unset or not 8-128 letters, digits, _ and -: map tiles left on OpenStreetMap", TILE_KEY_ENV)
        return None
    p = TILE_PROVIDERS[name]
    return {**p, "id": name, "url": p["url"].replace("__KEY__", key)}


def with_tiles(html: str, name: str, tiles: dict | None) -> str:
    """Another tile provider in the app (the map's tile layer, its credit and, where the provider
    has one, its colour filter), the privacy notice
    (who gets your IP address for the map images, with "(map images)" after its date) and the
    terms' map credit. Unchanged with tiles None."""
    if not tiles:
        return html
    osm = TILE_PROVIDERS["osm"]
    if name == "index.html":
        before = TILE_LINE.format(**osm)
        if before not in html:
            raise ValueError("index.html has lost its tile layer line: build_site.TILE_LINE no longer matches it")
        html = html.replace(before, TILE_LINE.format(**tiles))
        pre = TILE_PRECONNECT.format(origin=tile_origin(osm["url"]))
        if pre not in html:
            raise ValueError("index.html has lost its tile preconnect: build_site.TILE_PRECONNECT no longer matches it")
        html = html.replace(pre, TILE_PRECONNECT.format(origin=tile_origin(tiles["url"])))
        if tiles.get("filter"):   # tuned to the provider's own colours; Thunderforest keeps OpenStreetMap's
            if not TILE_FILTER.search(html):
                raise ValueError('index.html has lost its <filter id="tiles">: build_site.TILE_FILTER no longer finds it')
            html = TILE_FILTER.sub(lambda _: tiles["filter"], html, count=1)
    if name == "privacy.html":
        html = html.replace(OSM_PRIVACY_LI, f'<li><b>{tiles["name"]}</b>, for the map images. Its '
                                            f'<a href="{tiles["privacy"]}">privacy policy</a> applies.</li>')
        html = html.replace("map images fetched from OpenStreetMap", f'map images fetched from {tiles["name"]}')
        html = privacy_updated(html, "map images")
    if name == "terms.html":
        html = html.replace(OSM_TERMS, f'map tiles from {tiles["name"]}: {tiles["credit"]}.')
    return html


# With the swim map on, what it keeps and where. It goes after the swim passport's paragraph.
SWIM_MAP_PRIVACY_AT = "<p>The swim passport on the Saved page"
SWIM_MAP_PRIVACY = ("<p>The swim map, linked from the Saved page, reads the same swim journal and passport. A swim you mark "
                    "there with a day goes into the journal. A swim with only a month, only a year or no date is kept in a "
                    "separate list in your browser's local storage, sent nowhere. The map's pictures are drawn on your "
                    "device, and nothing is uploaded. \"Delete all\" on the Saved page does not remove the separate list. "
                    "You can remove those swims on the map, or clear this site's data.</p>\n")


def with_swim_map(html: str) -> str:
    if html.count(SWIM_MAP_PRIVACY_AT) != 1:
        raise ValueError("privacy.html has lost its swim passport paragraph, before which the swim map's goes")
    return privacy_updated(html.replace(SWIM_MAP_PRIVACY_AT, SWIM_MAP_PRIVACY + SWIM_MAP_PRIVACY_AT), "swim map")


def privacy_updated(html: str, what: str) -> str:
    """Say after the privacy notice's date what a setting added: "Last updated 31 December 2026
    (page-view counter, tips)"."""
    return re.sub(r"(Last updated [^.<(]*?)(?: \(([^)]*)\))?\.", lambda m: f"{m[1]} ({m[2] + ', ' if m[2] else ''}{what}).",
                  html, count=1)


def support_url() -> str | None:
    """The Ko-fi page tips go to, or None (tips off). Anything but a Ko-fi page's address is
    refused with a warning, so the variable cannot put an arbitrary link on every page."""
    url = os.environ.get(SUPPORT_URL_ENV, "").strip()
    if url and not SUPPORT_URL.fullmatch(url):
        log.warning("%s=%r is not a Ko-fi page (https://ko-fi.com/<name>): tips left off", SUPPORT_URL_ENV, url)
        return None
    return url or None


def with_support(html: str, name: str) -> str:
    """With tips on: About gains its short section and the privacy notice says what Ko-fi passes
    on, with "(tips)" after its date. Every page's foot is done separately (add_support_links)."""
    if name == "about.html":
        if SUPPORT_ABOUT_AT not in html:
            raise ValueError("about.html has lost its testing tile, which tips go before")
        html = html.replace(SUPPORT_ABOUT_AT, SUPPORT_ABOUT + SUPPORT_ABOUT_AT, 1)
    if name == "privacy.html":
        html = html.replace("<h2>The server version</h2>", SUPPORT_PRIVACY + "<h2>The server version</h2>", 1)
        html = html.replace(*SUPPORT_RIGHTS)
        html = privacy_updated(html, "tips")   # after the counter's own note, if any
    return html


def add_support_links(site: Path) -> int:
    """Put "Support SwimSignal" after Feedback in the foot of every page under site/ that has
    one, at that page's own path to the site's root. Returns the number of pages changed."""
    n = 0
    for p in site.rglob("*.html"):
        html = p.read_text()
        if "support.html\">Support SwimSignal" in html:
            continue
        new = SUPPORT_LINK.sub(lambda m: f'{m[1]} · <a href="{m[2]}support.html">Support SwimSignal</a>', html, count=1)
        if new != html:
            p.write_text(new)
            n += 1
    return n


# The spots: SwimSignal's own list, and the swim places chosen from OpenStreetMap, in a file of their
# own because the ODbL would cover any file that mixed the two (LICENSE-DATA.md). No column joins them.
SPOT_FILES = [ROOT / "spots.csv", ROOT / "spots-osm.csv"]


def load_spots(files: list[Path] | None = None) -> pd.DataFrame:
    """Every spot from spots.csv and spots-osm.csv; a file that is not there adds none. A row whose
    id an earlier row already has is left out with a warning, so two spots never share a page."""
    from dipcast import scotland_trial
    if files is None:   # the Scotland trial's spots only while it is on (scotland_trial.py)
        files = SPOT_FILES + ([ROOT / scotland_trial.SPOTS_FILE] if scotland_trial.enabled() else [])
    frames = [pd.read_csv(p) for p in files if p.exists()]
    spots = pd.concat(frames, ignore_index=True).fillna("")
    dup = spots["id"].duplicated()
    for i in spots.loc[dup, "id"]:
        log.warning("spot id %r is used twice; the later row is left out", i)
    return spots[~dup].reset_index(drop=True)


def _river_of(row) -> str | None:
    """spots.csv's `river` for a river spot (the river it is on), None for a lake or a blank."""
    return spot_hints(getattr(row, "kind", ""), getattr(row, "river", ""))[1]


def spot_rain_cells(spots: pd.DataFrame, net, ov: pd.DataFrame) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """The rain cells the spots' forecasts read (each spot's own and its upstream overflows'), and the
    soil cells (river spots' own; ingest/soil.py). prefetch_rain asks for these, and scripts/spot_cost.py
    prices a new spot against them. A spot that cannot be placed is logged and left out."""
    lat, lon = list(spots["lat"]), list(spots["lon"])
    river_cells = []   # the soil moisture the river E. coli model reads (ingest/soil.py): river spots' own cells
    for r in spots.itertuples(index=False):
        try:
            kind, river = spot_hints(r.kind, r.river)
            pin = locate_pin(net, float(r.lon), float(r.lat), kind_hint=kind, river_hint=river, name=r.name)
            if pin.mode == "river":
                river_cells.append(soil.cell_of(float(r.lat), float(r.lon)))
            up = upstream_overflows(net, pin, ov, velocity_ms=river_velocity(None))
            lat += list(up["lat"]); lon += list(up["lon"])
        except Exception as e:  # noqa: BLE001
            log.warning("prefetch: %s: %s", r.name, e)
    return cells_for_sites(pd.Series(lat, dtype=float), pd.Series(lon, dtype=float)), river_cells


def prefetch_rain(spots: pd.DataFrame, ensemble: bool = True) -> None:
    """One pass over every spot's upstream overflows to collect the rainfall cells,
    then a handful of 50-cell requests. Per-spot fetching would mean up to one request
    per spot, each risking a slow TLS handshake on shared CI runners. A request that
    fails its retries does not stop the build (a 503 at 00:29 UTC on 6 Oct 2026 would
    have): fetch_forecast serves those cells' cached forecast up to a day old, or leaves
    them without rain data, and build_health reports it (fallback_summary)."""
    cells, river_cells = spot_rain_cells(spots, _net(), _overflows())
    t0 = time.time()
    df = fetch_forecast(cells)
    fb = fallback_summary()
    log.info("rainfall prefetched: %d cells, %d rows, %.0fs%s", len(cells), len(df), time.time() - t0,
             f"; not fetched: {fb['stale']} from the cache, {fb['missing']} with no rain data" if fb else "")
    # Once per cell per UTC day (soil.fetch), in its own requests, so a build's spots read it from the cache.
    t0 = time.time()
    st = soil.fetch(river_cells)
    log.info("soil moisture: %d river cells, %d due, %d fetched (%.0f calls), %d held by the ration, failed %s, %.0fs",
             st["cells"], st["due"], st["fetched"], st["calls"], st["held"], st["failed"] or "none", time.time() - t0)
    # The radar shadow's radar (docs/RADAR-SHADOW-2026-11.md), once per build for the same cells, so each spot's
    # forecast logs from it. Off unless DIPCAST_RADAR_SHADOW=1; capped, and never fails the build.
    if shadow_radar.enabled():
        try:
            shadow_radar.prefetch(cells)
        except Exception as e:  # noqa: BLE001 - a shadow must never fail the build
            log.warning("radar shadow: prefetch failed: %s", e)
    # The ensemble's members for the same cells, after the spots' own rain and by the
    # ensemble's own floor, cap and spare-calls rule (rainfall, "ensemble"): each spot's forecast reads them
    # from the cache, and none asks again in this build.
    if ensemble:
        t0 = time.time()
        ens = fetch_forecast(cells, ensemble=True)
        log.info("rain ensemble: %d of %d cells with members, %.0fs; %s", ens[["cell_lat", "cell_lon"]].drop_duplicates().shape[0]
                 if len(ens) else 0, len(cells), time.time() - t0, rainfall.ensemble_summary() or "all from the cache")


class BuildUnhealthy(RuntimeError):
    """Raised instead of publishing when most forecasts failed or lack data. The
    workflow's deploy job depends on the build job, so this keeps the previous
    site up rather than replacing it with a page of blanks."""


def require_spill_model(path: Path | None = None) -> None:
    """Raises BuildUnhealthy when the trained spill model file is missing. Checked before anything is
    fetched, so a build that cannot forecast spends no API calls and keeps the previous site up."""
    path = MODEL_PATH if path is None else path
    if not path.exists():
        raise BuildUnhealthy(f"no trained spill model at {path}; not publishing climatology as a forecast")


def live_feed_health(poll_log: pd.DataFrame | None) -> dict | None:
    """Rows per company in the last poll and the one before, from poll_log.parquet, the
    companies whose feed returned none in the last poll, and those whose read was short
    against their usual size before it (ingest.live.is_short). None without a poll log."""
    if poll_log is None or poll_log.empty:
        return None
    times = sorted(poll_log["fetched_at"].unique())
    rows = lambda t: {str(k): int(v) for k, v in poll_log.loc[poll_log["fetched_at"] == t].groupby("company")["n_rows"].sum().items()}
    last = rows(times[-1])
    prev = rows(times[-2]) if len(times) > 1 else {}
    usual = expected_rows(poll_log[poll_log["fetched_at"] < times[-1]])
    return {"polled_at": str(pd.Timestamp(times[-1])), "rows": last, "previous_rows": prev,
            "down": sorted(c for c, n in last.items() if n == 0),
            "short": {c: {"rows": n, "usual": usual[c]} for c, n in sorted(last.items()) if is_short(n, c, usual)}}


def snapshot_duplicates() -> list[str]:
    """Overflow ids the live snapshot lists more than once; build_overflows keeps one row of each."""
    p = config.state_read("live_latest.parquet")
    return duplicate_site_ids(pd.read_parquet(p, columns=["site_id"])) if p.exists() else []


def lead0_rain(db: Path, since: str) -> pd.DataFrame | None:
    """Lead-0 forecast rain per overflow and target day from `since` (YYYY-MM-DD), the latest issue of each, from
    the forecast log (forecast_overflows): what company_freeze judges a wet day by. None without the log."""
    if not db.exists():
        return None
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    try:
        return con.execute("""
            SELECT site_id, CAST(target_day AS VARCHAR) AS day, rain_mm FROM forecast_overflows
            WHERE lead = 0 AND rain_mm IS NOT NULL AND target_day >= CAST(? AS DATE)
            QUALIFY row_number() OVER (PARTITION BY site_id, target_day ORDER BY issued_at DESC) = 1""", [since]).fetchdf()
    finally:
        con.close()


def monitor_feed_checks(poll_log: pd.DataFrame | None) -> tuple[list[str], dict]:
    """The whole-feed monitor checks decided on 26 Oct 2026 (docs/MONITOR-ANOMALIES-2026-10.md, sections 7 and 8):
    future_time, time_format, known_share_drop, company_freeze and id_turnover, as build warnings
    (monitor_anomalies.feed_warnings), each starting "monitor check (<rule>)". Never on the page; never a failed
    build. Reads the state's live snapshot, live history and coverage, and the forecast log's rain; a rule whose
    file is missing is skipped and named in the summary."""
    from dipcast import monitor_anomalies as ma
    from dipcast.ingest.live import COVERAGE_FILE

    def read(name: str, columns: list[str] | None = None) -> pd.DataFrame | None:
        p = config.state_read(name)
        try:
            return pd.read_parquet(p, columns=columns) if p.exists() else None
        except Exception as e:  # noqa: BLE001
            log.warning("monitor checks: %s unreadable: %s", name, e)
            return None
    try:
        since = (pd.Timestamp.now(tz="Europe/London").normalize() - pd.Timedelta(days=3)).strftime("%Y-%m-%d")
        try:
            rain = lead0_rain(config.DUCKDB_PATH, since)
        except Exception as e:  # noqa: BLE001
            log.warning("monitor checks: forecast log unreadable: %s", e)
            rain = None
        return ma.feed_warnings(read("live_latest.parquet"), poll_log, read("live_history.parquet"), rain,
                                read(COVERAGE_FILE, ["site_id", "day"]))
    except Exception as e:  # noqa: BLE001 - checks beside the forecast must never stop it
        return [f"monitor checks not run: {e}"], {"error": str(e)}


def build_health(results: list[dict], ecoli_samples: dict | None = None, poll_log: pd.DataFrame | None = None,
                 duplicate_overflow_ids: list[str] | None = None, rain_fallback: dict | None = None) -> dict:
    """Counts the workflow and the page use to judge a build; raises BuildUnhealthy
    when the site should not be published. `ecoli_samples` is the last EA sample fetch
    (forecast_log.samples_status); if no source answered it goes in `warnings`. That
    stalls the E. coli scores, not the forecasts, so it does not stop the publish.
    `poll_log` is the live poller's log (poll_log.parquet): a company whose feed returned
    no rows in the last poll goes in `warnings` (its overflows keep their last snapshot,
    marked feed down). If every company returned none the build still publishes, with every
    overflow marked feed down and one more warning: refusing would also freeze the rain
    forecasts and leave the previous statuses on the page with no note that they are old.
    `duplicate_overflow_ids` (snapshot_duplicates) is counted, and any goes in `warnings`.
    `rain_fallback` (rainfall.fallback_summary) is the rain cells Open-Meteo did not send after its
    retries: kept as `rain_fallback` and said in `warnings`. Spots whose rain it left out show
    "rain unavailable" and count in today_rain_unavailable, under MAX_NO_DATA_SHARE."""
    n = len(results)
    # A spot the model cannot say anything about (an isolated lake, no river within
    # reach) returns an explanation with an empty day list; that is an answer, not a
    # failure. A failure is an exception in forecast_point, which leaves no `days`.
    ok = [r for r in results if "days" in r]
    with_days = [r for r in ok if r["days"]]
    today_no_data = sum(1 for r in with_days if r["days"][0].get("data_status") == "rain unavailable")
    health = {"spots": n, "forecast_ok": len(ok), "forecast_failed": n - len(ok),
              "no_forecast_possible": len(ok) - len(with_days), "today_rain_unavailable": today_no_data,
              "failed_spots": [r["name"] for r in results if "days" not in r][:20], "warnings": []}
    if SWITCHES_FROM_FILE:   # the switches switches.toml turned on in this build (src/dipcast/__init__.py)
        health["switches_file"] = dict(SWITCHES_FROM_FILE)
    # One failed spot publishes without its forecast, so it goes in `warnings` as well as the log: Warleigh
    # Weir (21 Oct 2026) and Tellisford (22 Oct) failed at the clock change with green runs.
    failed = [r for r in results if "days" not in r]
    if failed:
        more = f"; and {len(failed) - 5} more" if len(failed) > 5 else ""
        health["warnings"].append(
            f"{len(failed)} spot{'' if len(failed) == 1 else 's'} published with no forecast: "
            + "; ".join(f"{r['name']} ({r.get('error', 'no days')})" for r in failed[:5]) + more)
    # River spots whose E. coli figure fell back to today's model for want of soil moisture (forecast.river_ecoli):
    # counted, and named in `warnings`; never a reason not to publish.
    soil_states = [((r.get("assumptions") or {}).get("ecoli_model") or {}).get("soil") for r in with_days
                   if (r.get("location") or {}).get("mode") == "river"]
    soil_states = [x for x in soil_states if x]
    fell_back = [x for x in soil_states if not x.get("used")]
    health["ecoli_soil"] = {"river_spots": len(soil_states), "with_soil": len(soil_states) - len(fell_back),
                            "fallback": len(fell_back),
                            "reasons": dict(Counter(x.get("reason", "unknown") for x in fell_back))}
    if fell_back:
        health["warnings"].append(
            f"{len(fell_back)} of {len(soil_states)} river spot{'' if len(soil_states) == 1 else 's'} used today's E. coli model "
            f"for want of soil moisture ({'; '.join(f'{k}: {v}' for k, v in health['ecoli_soil']['reasons'].items())})")
    # Spots on the wrong water, and gauges whose latest reading is old: reported, never a reason not to publish.
    health["river_levels_stale"] = sum(bool((r.get("river_state") or {}).get("stale")) for r in results)
    health["river_levels_kept"] = sum(bool((r.get("river_state") or {}).get("kept")) for r in results)   # from an earlier build
    misplaced = placement_check(results)
    if misplaced:
        health["placement_check"] = misplaced
        health["warnings"].append(
            f"{len(misplaced)} river spot{'' if len(misplaced) == 1 else 's'} may be on the wrong water (check spots.csv and spots-osm.csv): "
            + "; ".join(f"{m['id']}: {m['reason']}" for m in misplaced))
    if n and len(ok) < MIN_OK_SHARE * n:
        raise BuildUnhealthy(f"only {len(ok)}/{n} spots got a forecast; not publishing")
    if with_days and today_no_data > MAX_NO_DATA_SHARE * len(with_days):
        raise BuildUnhealthy(f"{today_no_data}/{len(ok)} forecasts have no rainfall data for today; not publishing")
    # An overflow listed twice failed four forecasts on 3 Oct 2026; build_overflows drops it, and it is
    # counted here.
    dups = list(duplicate_overflow_ids or [])
    health["duplicate_overflow_ids"] = len(dups)
    if dups:
        more = f" and {len(dups) - 10} more" if len(dups) > 10 else ""
        health["warnings"].append(f"the live snapshot lists {len(dups)} overflow id{'' if len(dups) == 1 else 's'} more than once "
                                  f"({', '.join(dups[:10])}{more}); build_overflows keeps the most recent row of each")
    if rain_fallback:
        fb = rain_fallback
        health["rain_fallback"] = fb
        why = f" ({'; '.join(fb['errors'])})" if fb.get("errors") else ""
        health["warnings"].append(
            f"Open-Meteo did not send the rain forecast for {fb['cells']} cell{'' if fb['cells'] == 1 else 's'} after retrying{why}: "
            f"{fb['stale']} used a cached forecast up to {fb['oldest_stale_h']:g} h old, and {fb['missing']} had none under a day old, "
            "so the overflows there show no data")
    feeds = live_feed_health(poll_log)
    if feeds:
        health["live_feeds"] = feeds
        if feeds["rows"] and len(feeds["down"]) == len(feeds["rows"]):
            health["warnings"].append(f"no live overflow feed returned any rows at {feeds['polled_at']}; "
                                      "published with every overflow's last snapshot marked feed down")
        for c in feeds["down"]:
            before = feeds["previous_rows"].get(c)
            health["warnings"].append(f"{c}'s live overflow feed returned no rows at {feeds['polled_at']} "
                                      f"(previous poll: {'no record' if before is None else before} rows); "
                                      "its overflows show their last snapshot, marked feed down")
        for c, n in feeds["short"].items():
            health["warnings"].append(f"{c}'s live overflow feed returned {n['rows']} rows at {feeds['polled_at']}, where it "
                                      f"usually has {n['usual']:.0f}, after reading again; the missing overflows show their "
                                      "last snapshot, marked feed down")
    if ecoli_samples:
        s = ecoli_samples
        health["ecoli_samples"] = {k: s.get(k) for k in ("checked_at", "n_sites", "n_failed", "last_ok_at", "sources")}
        if s.get("all_failed"):
            health["warnings"].append(f"E. coli scoring stalled: no EA source answered for any of the {s.get('n_sites')} "
                                      f"bathing waters at {s.get('checked_at')} ({describe_fetch(s)}); "
                                      f"last good fetch {s.get('last_ok_at') or 'never'}")
    return health


MAX_SNAP_M = 250.0   # a river spot further than this from its snapped link is probably misplaced
UNSURE_JOIN_M = 200.0     # an outfall this far from the line it was snapped to joins its river somewhere unknown
UNSURE_MARGIN_M = 300.0   # ...and could join below a spot this much nearer than that distance


NEAR_SPOT_M = 100.0   # an overflow this close to a spot's pin, or to the point its forecast is traced from, is at the spot


def near_uncounted(results: list[dict], upstream: dict[str, list[dict]], ov: pd.DataFrame) -> list[dict]:
    """Overflows within NEAR_SPOT_M of a spot's pin, or of the point its forecast is traced from
    (location.snapped), that the trace did not count; `metres` is the smaller distance. It only warns.
    Both points, because a pin can sit off the water: Burnsall's was 207 m from its car park CSO and the
    traced point 76 m (25 Dec 2026). Positions are good to tens of metres, and a swim spot is a stretch of water, so an outfall at the spot should count
    whichever side of the pin its snap fell. Wetherby High Street CSO was 5 m from the Wharfe at
    Wilderness Carpark bathing water, snapped onto a stub joining 43 m below it (11 Oct 2026).
    Settle each one in data/raw/overflow_joins.csv. A row there is settled either way, so it is not
    listed: Knaresborough's Abbey Mill CSO is placed 29 m below the Lido and kept uncounted, per the
    EA's profile."""
    from dipcast.network.rivers import lonlat_to_bng
    if ov is None or ov.empty:
        return []
    settled = ov["position_source"].eq("join") if "position_source" in ov else pd.Series(False, index=ov.index)
    snapped = ov[ov["link_id"].notna() & ov["lat"].notna() & ~settled]
    ox, oy = lonlat_to_bng(snapped["lon"].to_numpy(), snapped["lat"].to_numpy())
    out = []
    for r in results:
        if r.get("lat") is None or r.get("lon") is None:
            continue
        points = [(r["lon"], r["lat"])]
        traced = (r.get("location") or {}).get("snapped") or {}
        if traced.get("lat") is not None and traced.get("lon") is not None:
            points.append((traced["lon"], traced["lat"]))
        d = np.min([np.hypot(np.asarray(ox) - x, np.asarray(oy) - y) for x, y in (lonlat_to_bng(*p) for p in points)], axis=0)
        counted = {c.get("site_id") for c in upstream.get(r["id"], [])}
        for i in np.flatnonzero(d <= NEAR_SPOT_M):
            sid = snapped["site_id"].iloc[i]
            if sid not in counted:
                out.append({"spot": r["id"], "site_id": sid, "metres": round(float(d[i]))})
    return out


def unsure_joins(upstream: dict[str, list[dict]]) -> list[dict]:
    """Counted overflows whose join with the river could be on the other side of the spot: snapped from
    UNSURE_JOIN_M or more, onto a link that does not carry its receiving water's name, and nearer the spot
    along the river than that snap distance plus UNSURE_MARGIN_M. Such an outfall is on a stream OS Open
    Rivers does not draw, and where that stream meets the river is not known. Rochester Road CSO was
    709 m from the Rivelin and counted 0.7 km above its plunge pool; its stream, Black Brook, joins
    241 m below it (11 Oct 2026). Settle each one in data/raw/overflow_joins.csv."""
    out = []
    for sid, contrib in upstream.items():
        for c in contrib:
            snap = c.get("snap_m")
            if snap is None or snap < UNSURE_JOIN_M or c.get("position_source") == "join" or c.get("on_named"):
                continue
            if c.get("distance_km") is None or c["distance_km"] * 1000 > snap + UNSURE_MARGIN_M:
                continue
            out.append({"spot": sid, "site_id": c.get("site_id"), "snap_m": snap,
                        "km": c["distance_km"], "receiving": c.get("receiving_watercourse")})
    return out


def placement_check(results: list[dict], max_snap_m: float = MAX_SNAP_M) -> list[dict]:
    """River spots whose snapped watercourse does not share a word with spots.csv's `river` (after
    the Welsh aliases), or that sit more than `max_snap_m` from it. Such a spot is traced up the
    wrong water: on 2 Oct 2026 six were on a side beck and showed no overflows upstream. A spot
    moved to a mapped main channel from a side channel it sits on (adopted_main_channel) is
    judged by name only, since its distance is the side channel's offset by design."""
    from dipcast.network.names import same_river
    out = []
    for r in results:
        if r.get("kind") != "river" or str(r.get("error") or "").startswith("forecast failed"):
            continue
        loc = r.get("location") or {}
        river, wc, d = (r.get("river") or None), loc.get("watercourse"), loc.get("snap_distance_m")
        reasons = []
        if not river:
            reasons.append(f"no river named in {'spots-osm.csv' if r.get('source') == 'openstreetmap' else 'spots.csv'}")
        elif not same_river(wc, river):
            reasons.append(f"snapped to {wc or 'an unnamed watercourse'}, not the {river}")
        if d is not None and d > max_snap_m and not loc.get("adopted_main_channel"):
            reasons.append(f"{d:.0f} m from the river network")
        if loc.get("mode") not in (None, "river"):
            reasons.append(f"placed as a {loc.get('mode')}")
        elif loc.get("form") not in (None, "inlandRiver", "tidalRiver"):
            reasons.append(f"snapped to a {loc.get('form')} link")
        if reasons:
            out.append({"id": r.get("id"), "river": river, "watercourse": wc, "snap_distance_m": d,
                        "reason": ", ".join(reasons)})
    return out


def attach_algae(results: list[dict], fetch: bool = True) -> int:
    """The EA sampler's latest visual algae check, and this season's tally, on each
    bathing-water spot (spot id 'bw-' + the EA id). Returns how many spots got one; a
    failure leaves the spots without it rather than failing the build."""
    try:
        checks = by_site(refresh_algae(fetch=fetch))
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the site
        log.warning("algae checks: %s", e)
        return 0
    n = 0
    for r in results:
        c = checks.get(str(r["id"]).removeprefix("bw-")) if str(r["id"]).startswith("bw-") else None
        if c:
            r["algae"] = c
            n += 1
    return n


def attach_lab_samples(results: list[dict], samples: dict | None = None) -> int | None:
    """The latest E. coli lab sample on each bathing-water spot (spot id 'bw-' + the EA id), for the
    page's "What the level rests on": the samples the live scoring already holds
    (forecast_log.latest_samples), so no request is made. A bathing water with none in the file gets
    None ("no lab sample this season"); without a readable file no spot gets the field, and the page
    says the sample is not in this forecast's data. Returns how many spots got one, None without a file."""
    samples = latest_samples() if samples is None else samples
    if samples is None:
        return None
    n = 0
    for r in results:
        if str(r["id"]).startswith("bw-"):
            r["lab_sample"] = samples.get(str(r["id"]).removeprefix("bw-"))
            n += r["lab_sample"] is not None
    return n


# The credits every published data file carries. A credit has to travel with republished data:
# CC BY 4.0 s.3(a) and s.4 for the water companies' feeds, OGL v3 for the EA and OS. The full
# notices are on the terms page ("Data sources and credits"), which the "full" link points to.
LICENCES = {
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "OGL v3.0": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
    "ODbL 1.0": "https://opendatacommons.org/licenses/odbl/1-0/",
}
# For the spots in spots-osm.csv (source "openstreetmap"). ODbL 4.3 asks for a notice wherever the
# data, or a work made from it, is shown; the terms page carries the same line.
OSM_CREDIT = ("Swim spot locations from OpenStreetMap, © OpenStreetMap contributors, ODbL 1.0 "
              '(https://www.openstreetmap.org/copyright): the spots whose source is "openstreetmap".')


# Each company's name in the data (config.LIVE_FEEDS) and as its licence credits it, as the terms page names it.
# Dwr Cymru Welsh Water is not here: SwimSignal reuses none of its data yet, only the EA's annual returns.
CREDITED_COMPANIES = {
    "Anglian Water": "Anglian Water Services", "Northumbrian Water": "Northumbrian Water",
    "Severn Trent Water": "Severn Trent Water", "South West Water": "South West Water",
    "Southern Water": "Southern Water (© 2026 Southern Water)", "Thames Water": "Thames Water",
    "United Utilities": "United Utilities", "Wessex Water": "Wessex Water (© 2024 Wessex Water)",
    "Yorkshire Water": "Yorkshire Water",
}
# The credits one source at a time, for the pages that are printed (the decision record and the sites view,
# docs/ORGANISER-PIVOT-2026-10.md): each page shows the ones its spots use (`use`), each with its licence
# and what SwimSignal changed, since CC BY 4.0 s.3(a)(1)(B) and OGL v3 ask a reuser to say so. "{companies}"
# is the companies upstream of the page's spots, by their CREDITED_COMPANIES names. `use`: "overflows" where a
# credited company's overflows are upstream, "always", "rain" where the spot has a daily rain forecast, "gauge"
# where it shows a river level or flood alerts, "model" where any overflow is upstream (the models were trained
# on ERA5-Land), "lake" where water crosses a lake on its way to the spot, "osm" for a spot from OpenStreetMap.
CREDIT_SOURCES = [
    {"use": "overflows", "credit": "Storm overflow status from {companies}, via the National Storm Overflow Hub, and "
     "overflow identifiers from the Stream ID lookup, via Stream", "licence": "CC BY 4.0",
     "changed": "SwimSignal combined, matched and modelled them."},
    {"use": "always", "credit": "Environment Agency data © Environment Agency copyright and/or database right", "licence": "OGL v3.0",
     "changed": "SwimSignal used it in its forecast."},
    {"use": "gauge", "credit": "This uses Environment Agency flood and river level data from the real-time data API (Beta)",
     "licence": "OGL v3.0", "changed": "SwimSignal picks the nearest gauge."},
    {"use": "always", "credit": "Contains OS data © Crown copyright and database right 2026", "licence": "OGL v3.0",
     "changed": "SwimSignal traced the rivers on OS Open Rivers."},
    {"use": "rain", "credit": "Weather data by Open-Meteo.com", "licence": "CC BY 4.0",
     "changed": "SwimSignal adds up the rain and models it."},
    {"use": "rain", "credit": "Met Office data © Crown copyright, served by Open-Meteo", "licence": "CC BY-SA 4.0",
     "changed": "SwimSignal models it; its rainfall figures stay under CC BY-SA 4.0."},
    {"use": "soil", "credit": "Soil moisture from ECMWF's IFS forecasts (models=ecmwf_ifs), served by Open-Meteo", "licence": "CC BY 4.0",
     "changed": "SwimSignal uses it in the E. coli estimate on rivers."},
    {"use": "model", "credit": "Contains modified Copernicus Climate Change Service information 2026 (ERA5-Land). "
     "Neither the European Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains",
     "licence": "", "changed": "SwimSignal trained its models on it."},
    {"use": "lake", "credit": "Lake residence times from HydroLAKES v1.0 (Messager et al. 2016, Nature Communications 7: 13603)",
     "licence": "CC BY 4.0", "changed": "SwimSignal matched the lakes and shortened the times for spill-day flows."},
    {"use": "osm", "credit": "Swim spot location © OpenStreetMap contributors, openstreetmap.org/copyright", "licence": "ODbL 1.0",
     "changed": "SwimSignal picked the spot from it."},
]


# The Scotland trial's source (scotland_trial.py), credited only while the trial is on. The live feed names no
# licence; Scottish Water's page says "an open license for reuse".
SCOTLAND_CREDIT = {"use": "always", "credit": "Contains Scottish Water data: overflow event history (OGL v3.0) and live "
                   "overflow status from Scottish Water's near-real-time API", "licence": "OGL v3.0; live status under "
                   "Scottish Water's stated open licence", "changed": "SwimSignal matched and modelled them (Scotland trial)."}
# SEPA's river and loch levels at the trial's spots (attach_sepa_levels), credited while the trial is on. SEPA's Time
# Series Data Service page (read 11 Dec 2026): "provided as open data under the Open Government Licence" and "please
# acknowledge SEPA in the attribution statement"; the OGL v3.0's own attribution sentence follows.
SEPA_LEVELS_CREDIT = {"use": "gauge", "credit": "River and loch levels in Scotland from SEPA's Time Series Data Service. "
                      "Contains public sector information licensed under the Open Government Licence v3.0",
                      "licence": "OGL v3.0", "changed": "SwimSignal picks the nearest gauge and works out its usual range "
                      "from five years of its daily levels (Scotland trial)."}


FOOTER_COMPANIES = "via the National Storm Overflow Hub"


RIVER_WINTER_MARK = "<!-- RIVER_WINTER_LINE -->\n"
RIVER_WINTER_METHOD = (
    '<p id="winter-river-line">From October to April a river spot\'s page says whether today\'s E. coli estimate is higher or lower '
    "than usual there for those months. It gives no figure, and the word does not change the risk level. The word comes from the "
    "estimate without soil moisture. On 2,754 winter samples from 2012 to 2022 at river monitoring points, which it had never "
    "seen, that estimate put the days at a place in the right order (a correlation within each place of 0.49, where 0 is no "
    "order; 28 places, most of them in the South West, none a swim spot). Rain in the last two days did as well alone. The test "
    "used the rain measured on the day, so the word is given for today only, and its size was not tested. "
    '<a href="https://github.com/ethanbuckley/swimsignal/blob/main/docs/RIVER-WINTER-READ-2026-11.md">The test</a>.</p>\n')


# The same paragraph while the second switch is on too (river_usual.winter_days_on; DIPCAST_RIVER_WINTER_DAYS): the word
# is on the next four days as well (docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md).
RIVER_WINTER_METHOD_DAYS = RIVER_WINTER_METHOD.replace(
    "The test used the rain measured on the day, so the word is given for today only, and its size was not tested. ",
    "The test used the rain measured on the day. A second test gave the estimate the forecast rain and spills a build "
    "would have held one to four days before: on 364 winter samples from 2024 and 2025 at 9 river monitoring points, it "
    "still put the days in order at each of those days ahead (a correlation of 0.52 to 0.60; none of the 9 is a swim spot). "
    "So the word is given for today and the next "
    "four days. Its size was not tested. "
    '<a href="https://github.com/ethanbuckley/swimsignal/blob/main/docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md">The second '
    "test</a>. ")


def with_river_winter(html: str) -> str:
    """methods.html with the winter river line's paragraph while its switch is on (river_usual.winter_on), and without
    its marker either way. With the switch off the page is as it was before the marker was added. With the second
    switch on as well, the paragraph says the word is on the next four days too."""
    from dipcast import river_usual
    if html.count(RIVER_WINTER_MARK) != 1:
        raise ValueError("methods.html has lost its RIVER_WINTER_LINE marker")
    text = (RIVER_WINTER_METHOD_DAYS if river_usual.winter_days_on() else RIVER_WINTER_METHOD) if river_usual.winter_on() else ""
    return html.replace(RIVER_WINTER_MARK, text)


# The live-status switch's paragraph on the method page (docs/LIVE-FORECAST-2026-12.md, "What a swimmer would read"),
# after the list of the spill model's inputs. Off, the marker goes and the page is as it was.
LIVE_STATUS_MARK = "<!-- LIVE_STATUS_INPUTS -->\n"
_DOCS = "https://github.com/ethanbuckley/swimsignal/blob/main/docs/"


def live_status_method(companies: list[str]) -> str:
    """The paragraph for the companies the switch covers (live_status.switch_doc): who it applies to, the three
    readings, the 8-hour rule and the fallback, and what the two backtests showed, United Utilities' caveat included
    when it is covered."""
    if not companies:
        return ""
    names = [c for c in live_status.ENGLISH_NINE if c in companies]
    whose = ("the nine English water companies' overflows" if len(names) == len(live_status.ENGLISH_NINE)
             else (" and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else names[0]) + "'s overflows")
    uu = ", except at United Utilities after today, where it was no better" if "United Utilities" in names else ""
    return (f'<p id="live-status-inputs">For {whose}, the chance for today and the next four days also uses each '
            "overflow's own readings, as SwimSignal polls them: whether it was spilling at the last poll, how many hours "
            "it spilled the day before, and on how many of the last seven days it spilled. It uses them only where that "
            "overflow's readings have come no more than 8 hours apart over the last seven days. Anywhere else, and wherever "
            "a reading is missing, the chance is worked out as above. So a spill running now can raise the next days as "
            "well as today. In a test on January to August 2026, with the model fixed beforehand, this was closer to what "
            f"the overflows did than the forecast without the readings on every day ahead{uu}. On 2022, which played no part "
            "in making it, it was also closer at Northumbrian Water and Wessex Water one and two days ahead. Both tests "
            "used the Environment Agency's complete record of each spill, not polls, which can miss a short one. "
            f'<a href="{_DOCS}LIVE-STATUS-BACKTEST-2026-11.md">The 2026 test</a>, '
            f'<a href="{_DOCS}UNSEEN-2020-22-BACKTEST-PROTOCOL.md">the 2022 test</a>.</p>\n')


# Sentences of methods.html that are true only while one model is in use.
LIVE_STATUS_REWORDS = (
    ("The model learned from United Utilities' overflows, because only United Utilities publishes its past spills one "
     "by one, with their start and end. It was fitted",
     "The first version of the model learned from United Utilities' overflows. It was fitted"),
    ("and that refit is the model the site runs.",
     "and that refit is the model the site runs where live readings are not complete. The version that uses live "
     "readings learned from all nine English water companies' spills in 2024, from the Environment Agency's record of "
     "each one."),
    ("<li><b>Trained on one company.</b> The spill model learned from United Utilities only.",
     "<li><b>Partly trained on one company.</b> The first spill model learned from United Utilities only, and is used "
     "wherever live readings are not complete."),
    ("The rest get the same model, with only their yearly spill count and their latest live readings.",
     "The rest get the same model, with only their yearly spill count."),
    ("<p>The spill model was fitted on United Utilities' overflows",
     "<p>The first spill model was fitted on United Utilities' overflows"),
)

# The spill model's "not known" line in the research catalogue, while the switch covers any company (figures_doc: the
# method page's table and each place's page).
FIGURES_LIVE_STATUS_REWORD = (
    "it learned from United Utilities only, and theirs get the same model.",
    "the first model learned from United Utilities only. Since 15 December, where live readings are complete, "
    "forecasts for today and the next four days use a model that learned from all nine English water companies.")


def with_live_status(html: str) -> str:
    """methods.html with the live-status paragraph while the switch covers any company, and without its marker either
    way."""
    if html.count(LIVE_STATUS_MARK) != 1:
        raise ValueError("methods.html has lost its LIVE_STATUS_INPUTS marker")
    doc = live_status.switch_doc()
    html = html.replace(LIVE_STATUS_MARK, live_status_method(doc["companies"]) if doc else "")
    if doc:
        for old, new in LIVE_STATUS_REWORDS:
            if html.count(old) != 1:
                raise ValueError(f"methods.html has lost a sentence the live-status switch rewords: {old[:50]}")
            html = html.replace(old, new)
    return html


# The regional routing switch's paragraph (shadow_regional.switch_on; DIPCAST_REGIONAL_ROUTING), after the live-status
# one. Off, the marker goes and the page is as it was. The days it names are config.REGIONAL_ROUTING_LEADS (0 to 2).
REGIONAL_ROUTING_MARK = "<!-- REGIONAL_ROUTING -->\n"
REGIONAL_ROUTING_METHOD = (
    '<p id="regional-routing">For Northumbrian Water\'s and Wessex Water\'s overflows, the chance for today and the next '
    "two days comes from a second version of the model. It takes the same inputs, but it was fitted on the spills of all "
    "nine English water companies in 2024 and 2025, with an allowance for each overflow's own record. On 2022, which "
    "played no part in making it, it was closer to what those two companies' overflows did one and two days ahead. From "
    "the third day on, and at every other company, the chance is worked out as described here. SwimSignal keeps "
    "comparing the two versions on live spills. "
    f'<a href="{_DOCS}UNSEEN-2020-22-BACKTEST-PROTOCOL.md">The 2022 test</a>, '
    f'<a href="{_DOCS}REGIONAL-ROUTING-2026-11.md">the live comparison</a>.</p>\n')


def with_regional_routing(html: str) -> str:
    """methods.html with the regional routing paragraph while its switch is on, and without its marker either way."""
    from dipcast import shadow_regional
    if html.count(REGIONAL_ROUTING_MARK) != 1:
        raise ValueError("methods.html has lost its REGIONAL_ROUTING marker")
    return html.replace(REGIONAL_ROUTING_MARK, REGIONAL_ROUTING_METHOD if shadow_regional.switch_on() else "")

# The own-record switch's sentence on the method page (docs/OWN-RECORD-2026-12-switch.md), in place of the sentence that
# named United Utilities alone. Off, the marker becomes that sentence again and the page is as it was.
OWN_RECORD_MARK = "<!-- OWN_RECORD -->"
OWN_RECORD_UU = "For United Utilities' overflows the forecast is also moved towards each one's own record."


def _and(names: list[str]) -> str:
    return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else names[0]


def own_record_method(companies: tuple[str, ...]) -> str:
    """The sentence for the companies the switch covers (own_record.switch_companies): United Utilities' alone while it
    covers none; else who else, what their record is, and what the two tests showed."""
    if not companies:
        return OWN_RECORD_UU
    names = list(companies)
    return (f"For the overflows of {_and(['United Utilities', *names])} the forecast is also moved towards each one's own "
            f"record. For {_and(names)}, that record is each overflow's spills from January to August 2026, against its "
            "company's other overflows on the same rain, so it moves an overflow without moving its company as a whole. In "
            "two tests stated before any forecast was scored, on SwimSignal's polls of live spills from late September to "
            "mid-December 2026 and on the Environment Agency's record for September 2026, this was closer to what those "
            "overflows did than the forecast without it, at each of these companies. "
            f'<a href="{_DOCS}OWN-RECORD-2026-12.md">The tests</a>.')


def with_own_record(html: str) -> str:
    """methods.html with the own-record sentence for the companies DIPCAST_OWN_RECORD covers, United Utilities' alone
    while it covers none."""
    from dipcast.model import own_record
    if html.count(OWN_RECORD_MARK) != 1:
        raise ValueError("methods.html has lost its OWN_RECORD marker")
    return html.replace(OWN_RECORD_MARK, own_record_method(own_record.switch_companies()))

def with_scotland_credit(html: str) -> str:
    """The page's footer credit with Scottish Water's data added while the Scotland trial is on."""
    from dipcast import scotland_trial
    if not scotland_trial.enabled():
        return html
    if html.count(FOOTER_COMPANIES) != 1:
        raise ValueError(f"index.html's footer has lost {FOOTER_COMPANIES!r}, where the Scotland trial's credit goes")
    return html.replace(FOOTER_COMPANIES, FOOTER_COMPANIES + " and Scottish Water's overflow status and event history (Scotland trial)")


def data_credits(root: str) -> dict:
    from dipcast import scotland_trial
    trial = scotland_trial.enabled()
    return {
        "attribution": ((SCOTLAND_CREDIT["credit"] + ". " + SEPA_LEVELS_CREDIT["credit"] + ". " if trial else "") +
            "Storm overflow status from Anglian Water Services, Northumbrian Water, Severn Trent Water, South West Water, "
            "Southern Water (© 2026), Thames Water, United Utilities, Wessex Water (© 2024) and Yorkshire Water, via the "
            "National Storm Overflow Hub, CC BY 4.0; overflow identifiers matched with the Stream ID lookup, via Stream, "
            "CC BY 4.0. Environment Agency data © Environment Agency copyright and/or "
            "database right, OGL v3.0; river levels: this uses Environment Agency flood and river level data from the "
            "real-time data API (Beta). Contains OS data © Crown copyright and database right 2026. Weather data by "
            "Open-Meteo.com, CC BY 4.0, from Met Office forecasts © Crown copyright, CC BY-SA 4.0: rainfall figures "
            "stay under CC BY-SA 4.0. Soil moisture from ECMWF's IFS forecasts, served by Open-Meteo, CC BY 4.0. "
            "The river water-temperature estimate was trained on Met Office HadUK-Grid air temperature, OGL v3.0. "
            "Lake residence times from HydroLAKES v1.0 (Messager et al. 2016, Nature "
            "Communications 7: 13603), CC BY 4.0. The models were trained on ERA5-Land reanalysis (doi:10.24381/cds.e2161bac): "
            "contains modified Copernicus "
            "Climate Change Service information 2026; neither the European Commission nor ECMWF is responsible for any "
            "use that may be made of the Copernicus information or data it contains."),
        "modified": ("Combined, filtered and modelled by SwimSignal. The forecasts, levels and scores are SwimSignal's own "
                     "estimates, not the data providers'. None of the providers endorses SwimSignal."),
        "spot_locations": OSM_CREDIT,
        "sources": CREDIT_SOURCES + ([SCOTLAND_CREDIT, SEPA_LEVELS_CREDIT] if trial else []),   # one a line, each saying what SwimSignal changed, so the printed pages close with this alone:
        "endorsement": "None of the providers endorses SwimSignal.",
        "companies": CREDITED_COMPANIES,
        "licences": LICENCES,
        "full": f"{root}terms.html#data",
    }


def attach_companies(results: list[dict], upstream: dict[str, list[dict]]) -> None:
    """The water companies with overflows upstream of each spot, all of them (upstream holds every
    contributor, the spot only its first KEEP_CONTRIBUTORS), as upstream_summary.companies, and whether
    any of their sewage crosses a lake on the way (through_lake: HydroLAKES' residence times). The sites
    view reads spots-lite.json, which has no contributors, and credits each source by name (data_credits)."""
    for r in results:
        if not isinstance(r.get("upstream_summary"), dict):
            continue
        ups = upstream.get(r["id"], [])
        r["upstream_summary"]["companies"] = sorted({str(c["company"]) for c in ups if c.get("company")})
        r["upstream_summary"]["through_lake"] = any((c.get("lake_distance_km") or 0) > 0 for c in ups)


def scored_csv_header(credits: dict, root: str) -> str:
    """The comment lines above data/verification_live.csv: what a row is, the columns, where the
    rules are, and the credits, since the observed column is the water companies' data (CC BY 4.0)."""
    lic = "; ".join(f"{k} {v}" for k, v in credits["licences"].items())
    lines = [
        "SwimSignal live verification: one row per scored forecast (overflow, day and lead), the rows behind the live scores on the",
        f"Accuracy page ({root}verification.html#live-scoring). The row count is n_scored in data/verification.json.",
        "Columns: overflow_id, the water company's id for the overflow, as in its live feed; company; day, the target",
        "day (Europe/London); lead, days from the issue day to the target day (0 is the same day); issued_at, when",
        "the scored forecast was issued (the latest one by 08:00 local time on the issue day); forecast_raw, the",
        "spill probability before lead calibration; forecast_calibrated, after it (as the map uses it); climatology,",
        "the overflow's long-run daily spill rate from the Environment Agency annual returns (the baseline);",
        "observed, 1 if the live feed showed the overflow discharging that day, else 0.",
        f"Scoring rules and method: {root}methods.html",
        "Lines that start with # are notes: skip them when reading (pandas: comment='#'; R: comment.char='#').",
        f"Credits: {credits['attribution']}",
        credits["modified"],
        f"Licences: {lic}. Full credits: {credits['full']}",
    ]
    return "".join(f"# {x}\n" for x in lines)


def publish_scored_csv(site: Path, credits: dict, root: str) -> int | None:
    """data/verification_live.csv: the live scorer's rows (forecast_log.SCORED_CSV in the state
    directory) under a header comment with the credits. Published only when its row count equals
    n_scored in the verification.json this build has just written; otherwise any old copy is removed,
    live.scored_csv is dropped from that verification.json and the build warns, so the page never
    links to rows that disagree with its scores, or to no file. Returns the
    number of rows published, or None."""
    from dipcast.forecast_log import SCORED_CSV
    dst = site / "data" / "verification_live.csv"
    ver = site / "data" / "verification.json"
    live = json.loads(ver.read_text()).get("live") or {}
    src = config.state_read(SCORED_CSV)

    def withdraw():
        # The Accuracy page links the file whenever live.scored_csv is set, so drop it with the file.
        dst.unlink(missing_ok=True)
        if live.get("scored_csv"):
            d = json.loads(ver.read_text())
            d["live"].pop("scored_csv", None)
            ver.write_text(json.dumps(d, default=str))

    if not live.get("scored_csv") or not src.exists():
        withdraw()
        log.info("no scored rows to publish: the live scorer has not written %s yet", SCORED_CSV)
        return None
    body = src.read_text()
    n = max(body.count("\n") - 1, 0)   # rows after the column names; no field holds a line break
    if n != live.get("n_scored", 0):
        withdraw()
        announce(f"{SCORED_CSV} has {n} rows but the live scores count {live.get('n_scored', 0)}: not published")
        return None
    dst.write_text(scored_csv_header(credits, root) + body)
    return n


def spots_csv_header(credits: dict, root: str) -> str:
    """The comment lines above data/verification_spots_live.csv (docs/PREREGISTRATION-2027.md, amendment 1, file D):
    what a row is, the columns, and the credits, since the observed column is built from the water companies' data."""
    lic = "; ".join(f"{k} {v}" for k, v in credits["licences"].items())
    lines = [
        "SwimSignal live verification of the spot level: one row per spot with a monitored overflow upstream, target day and lead",
        f"0-4, the rows behind \"How the level itself has done\" on the Accuracy page ({root}verification.html#spot-level).",
        "Columns: spot_id, the spot's id on the site; day, the target day (Europe/London); lead, days from the issue day to the",
        "target day (0 is the same day); issued_at, when the forecast was issued (the latest by 08:00 local time on the issue",
        "day); forecast, the spot's sewage spill exposure index as logged; observed, the same index with the spills that",
        "happened in place of the forecast ones: 1 - prod(1 - w x e) over the overflows, w each overflow's weight in that",
        "forecast and e its observed spill days moved later by its logged travel time, empty when not observed; climatology,",
        "the same index from each overflow's long-run spill rate for the month (the reference); covered, the share of the spot's weight",
        "whose overflows were observed on every day that reaches the target day (observed needs 0.95); reason, why there is",
        "no observation, else empty; version, the forecast's model stamp. Empty issued_at, forecast and version: no forecast",
        "by 08:00 on the issue day. Values have 6 decimal places, and the Accuracy page's figures are computed from them as",
        "written. A level is the site's: the value rounded to 3 places, times 100, rounded half up; Low risk under 15,",
        "Moderate risk from 15, High risk from 40, Very high risk from 70.",
        f"Pre-registered rules: https://github.com/ethanbuckley/swimsignal/blob/main/docs/PREREGISTRATION-2027.md (amendment 1). Method: {root}methods.html",
        "Lines that start with # are notes: skip them when reading (pandas: comment='#'; R: comment.char='#').",
        f"Credits: {credits['attribution']}",
        credits["modified"],
        f"Licences: {lic}. Full credits: {credits['full']}",
    ]
    return "".join(f"# {x}\n" for x in lines)


def publish_spots_csv(site: Path, credits: dict, root: str) -> int | None:
    """data/verification_spots_live.csv: the spot-level rows (forecast_log.SPOTS_CSV in the state directory) under a
    header comment with the credits. Published only when its row count equals live.spots_live.csv.rows in the
    verification.json this build has just written; otherwise any old copy is removed and the page's link with it,
    as publish_scored_csv does. Returns the number of rows published, or None."""
    from dipcast.forecast_log import SPOTS_CSV
    dst = site / "data" / SPOTS_CSV
    ver = site / "data" / "verification.json"
    spots = (json.loads(ver.read_text()).get("live") or {}).get("spots_live") or {}
    src = config.state_read(SPOTS_CSV)

    def withdraw():
        dst.unlink(missing_ok=True)
        if spots.get("csv"):
            d = json.loads(ver.read_text())
            d["live"]["spots_live"].pop("csv", None)
            ver.write_text(json.dumps(d, default=str))

    if not spots.get("csv") or not src.exists():
        withdraw()
        log.info("no spot-level rows to publish: the live scorer has not written %s yet", SPOTS_CSV)
        return None
    body = src.read_text()
    n = max(body.count("\n") - 1, 0)   # rows after the column names; no field holds a line break
    if n != spots["csv"].get("rows"):
        withdraw()
        announce(f"{SPOTS_CSV} has {n} rows but the spot-level scores count {spots['csv'].get('rows')}: not published")
        return None
    dst.write_text(spots_csv_header(credits, root) + body)
    return n


CLASSIFICATIONS = config.RAW / "bathing_water_classifications.json"


def attach_sepa(results: list[dict], scotland: dict) -> int:
    """`sepa` on each SEPA-designated spot of the Scotland trial (spots-scotland.csv, source "sepa"): its rating
    and page from SEPA's points layer (scotland.py, OGL v2), as the directory shows them. SEPA's samples are not
    read (their terms forbid republishing), so the page links to them. Returns how many were matched."""
    by_id = {s["id"]: s for s in (scotland or {}).get("sites") or []}
    n = 0
    for r in results:
        site = by_id.get(r["id"]) if r.get("source") == "sepa" else None
        if site:
            r["sepa"] = {"rating": site.get("rating"), "page": site.get("page")}
            n += 1
    return n


def attach_classifications(results: list[dict], path: Path = CLASSIFICATIONS) -> int:
    """The EA's latest classification of each bathing-water spot (spot id 'bw-' + the EA id), from
    the file scripts/fetch_classifications.py writes, and the address of the EA's page for it.
    Returns how many spots got a classification. A missing or unreadable file leaves every spot
    without: the forecast stands without it, and the page then shows no rating."""
    try:
        sites = json.loads(path.read_text())["sites"]
    except Exception as e:  # noqa: BLE001 - a record beside the forecast must not sink the build
        log.warning("bathing-water classifications: %s", e)
        return 0
    n = 0
    for r in results:
        c = sites.get(str(r["id"]).removeprefix("bw-")) if str(r["id"]).startswith("bw-") else None
        if c:
            r["classification"] = {k: c[k] for k in ("class", "year", "history", "url") if k in c}
            n += "class" in c
    return n


def attach_official_advice(results: list[dict], approvals: Path | None = None, check: Path | None = None,
                           now=None) -> dict:
    """Reviewed official advice for each spot's page (`official`: [{line, publisher, link, since, checked,
    state}], newest first), from data/advisories/approved.json and the advisory finder's last check,
    data/advisories/last_check.json (dipcast.official_advice). Files only: the build asks no publisher
    for anything, and the advice never changes a level. An approvals file with any mistake (or none at
    all) raises BuildUnhealthy, naming the problem: a site that silently dropped a reviewed advisory
    would look clean where it is not. A valid file with no entries is fine. Returns {"shown": n,
    "states": {...}} for the build's health record."""
    now = now or pd.Timestamp.now(tz="UTC").to_pydatetime()
    try:
        approved = official_advice.load_approvals(approvals, now=now)
    except official_advice.ApprovalError as e:
        raise BuildUnhealthy(f"official advice: {e}; fix data/advisories/approved.json by PR; not publishing") from None
    by_spot = official_advice.shown(approved, official_advice.load_check(check), now)
    n, states = 0, Counter()
    for r in results:
        items = by_spot.get(r["id"])
        if items:
            r["official"] = items
            n += len(items)
            states.update(x["state"] for x in items)
    return {"shown": n, "states": dict(states)}


RNAGS = config.RAW / "rnags.json"
FARM_PRESSURE = ("Agriculture and rural land management", "Pollution from rural areas")


def attach_water_body(results: list[dict], path: Path = RNAGS) -> tuple[int, list[str]] | None:
    """Each spot's Environment Agency water body, and whether the Environment Agency lists agriculture and
    rural land management as a confirmed or probable reason it does not reach good status, under "Pollution
    from rural areas", for the page's "What the level rests on" (evidence.js, evidenceRunoff): `water_body`
    {id, name, agriculture?}. Both come from data/raw/rnags.json, which scripts/make_rnags.py writes off CI
    from the Catchment Data Explorer and which places every listed spot in its water body, so no request is
    made. A spot the file places nowhere (a tributary it does not name, a lake under 50 ha), or in a water
    body it lists no reasons for, gets no field. Returns (how many spots got one, the ids of the spots the
    file does not know: added since it was made), or None without a readable file, when no spot gets one.
    The Scotland trial's spots are skipped: SEPA, not the EA, classifies Scotland's waters."""
    try:
        doc = json.loads(path.read_text())
        spots, bodies = doc["spots"], doc["water_bodies"]
    except Exception as e:  # noqa: BLE001 - a record beside the forecast must not sink the build
        log.warning("reasons for not achieving good status: %s", e)
        return None
    n, unknown = 0, []
    for r in results:
        if r.get("trial") == "scotland":   # an English record: a Scottish loch is in no EA water body
            continue
        if r["id"] not in spots:
            unknown.append(r["id"])
            continue
        at = spots[r["id"]]
        b = bodies.get(at["id"]) if at else None
        if b is None or r.get("error"):
            continue
        farm = [p["certainty"] for p in b["pressures"] if (p["sector"], p["issue"]) == FARM_PRESSURE]
        r["water_body"] = {"id": at["id"], "name": b["name"],
                           **({"agriculture": min(farm, key=("confirmed", "probable").index)} if farm else {})}
        n += 1
    return n, unknown


UPGRADES = config.RAW / "overflow_upgrades.csv"
UPGRADE_STAGES = ("upgraded", "upgrading")
UPGRADE_MATCHES = ("name", "shared name")


def read_upgrades(path: Path = UPGRADES) -> dict[str, dict]:
    """data/raw/overflow_upgrades.csv by site id: the upgrades a company says it has made or is making,
    each with its source. Raises ValueError on a row the page could not word truthfully: an unknown stage
    or match, a source that is not https, no quote, a date not YYYY-MM-DD, or an overflow listed twice."""
    import csv
    rows = list(csv.DictReader(line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#")))
    out: dict[str, dict] = {}
    day = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    for r in rows:
        sid = (r.get("site_id") or "").strip()
        bad = ("no site_id" if not sid else "listed twice" if sid in out
               else f"stage {r.get('stage')!r}" if r.get("stage") not in UPGRADE_STAGES
               else f"match {r.get('match')!r}" if r.get("match") not in UPGRADE_MATCHES
               else "source_url not https" if not re.fullmatch(r"https://[^\s<>\"']+", r.get("source_url") or "")
               else "no quote" if not (r.get("quote") or "").strip()
               else "no company" if not (r.get("company") or "").strip()
               else "checked not YYYY-MM-DD" if not day.match(r.get("checked") or "")
               else "completed not YYYY-MM-DD" if r.get("completed") and not day.match(r["completed"])
               else "")
        if bad:
            raise ValueError(f"{path.name}: {sid or 'a row'}: {bad}")
        out[sid] = r
    return out


def latest_return_years(path: Path = config.PROCESSED / "annual_returns.parquet") -> dict[str, int]:
    """Each overflow's annual-return year whose counts the forecast reads, by the forecast's own rule
    (overflows.latest_annual_returns), for the note's "spill counts for 2020 to ..."."""
    from dipcast.overflows import latest_annual_returns
    a = latest_annual_returns(pd.read_parquet(path))
    return {str(s): int(y) for s, y in zip(a["site_id"], a["ar_year"]) if pd.notna(y)}


def attach_upgrades(results: list[dict], path: Path = UPGRADES, years: dict[str, int] | None = None) -> dict:
    """A note's facts on each listed overflow in a spot's list, as `upgrade` on its row in contributors:
    the company's words (has upgraded / is upgrading), the source and the day it was read, and the last
    return year the forecast still counts. Runs after the forecasts, and the spill model never reads the
    file: an announced upgrade is a target, not a measurement, and the model's response to its count
    covariate is not monotone, so the page says what the company says and leaves the forecast as it is.
    A row whose company is not the overflow's is passed over and named in the warnings, as a wrong
    site id would be. Never stops the build: a bad file leaves every page without the note."""
    try:
        listed = read_upgrades(path)
    except Exception as e:  # noqa: BLE001 - a note beside the forecast must not sink the build
        return {"overflows": 0, "spots": 0, "warnings": [f"overflow upgrades not shown: {e}"]}
    if years is None:
        try:
            years = latest_return_years()
        except Exception as e:  # noqa: BLE001 - without the year the note says "past spill counts"
            log.warning("annual-return years for the upgrade notes: %s", e)
            years = {}
    seen, spots, warnings = set(), 0, []
    for r in results:
        hit = False
        for c in r.get("contributors") or []:
            u = listed.get(c.get("site_id"))
            if u is None:
                continue
            if u["company"] != c.get("company"):
                msg = f"{u['site_id']} is {c.get('company')}'s, not {u['company']}'s: no upgrade note for it ({path.name})"
                if msg not in warnings:
                    warnings.append(msg)
                continue
            c["upgrade"] = {"company": u["company"], "stage": u["stage"], "match": u["match"], "source_name": u["source_name"],
                            "url": u["source_url"], "checked": u["checked"],
                            **({"completed": u["completed"]} if u.get("completed") else {}),
                            **({"returns_to": years[u["site_id"]]} if u["site_id"] in years else {})}
            seen.add(u["site_id"])
            hit = True
        spots += hit
    return {"overflows": len(seen), "spots": spots, "warnings": warnings}


DRY_WEATHER = config.RAW / "dry_weather_spills.csv"
SEASONAL = config.RAW / "seasonal_spills.json"   # scripts/make_seasonal_spills.py, off CI


def read_dry_weather(path: Path = DRY_WEATHER) -> dict[str, dict]:
    """data/raw/dry_weather_spills.csv (scripts/make_dry_weather_spills.py) by site id: each overflow's dry
    spill-days and dry days in one year. Raises ValueError on a file the note could not word truthfully: more
    than one year, a count that is not a whole number, more dry spill-days than dry days, or an overflow listed
    twice."""
    import csv
    rows = list(csv.DictReader(line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#")))
    out: dict[str, dict] = {}
    years = {r.get("year") for r in rows}
    if len(years) > 1:
        raise ValueError(f"{path.name}: more than one year ({', '.join(sorted(map(str, years)))})")
    for r in rows:
        sid = (r.get("site_id") or "").strip()
        try:
            year, k, n = int(r["year"]), int(r["dry_spill_days"]), int(r["dry_days"])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"{path.name}: {sid or 'a row'}: a count or the year is not a whole number") from None
        bad = ("no site_id" if not sid else "listed twice" if sid in out else "no company" if not (r.get("company") or "").strip()
               else "more dry spill-days than dry days" if not 0 <= k <= n else "")
        if bad:
            raise ValueError(f"{path.name}: {sid or 'a row'}: {bad}")
        out[sid] = {"company": r["company"], "year": year, "days": k, "dry_days": n}
    return out


def attach_dry_weather(results: list[dict], path: Path = DRY_WEATHER) -> dict:
    """`dry_weather` ({year, days, dry_days}) on each overflow in a spot's list that spilled on many of its dry days
    in the file's year, by the rule tested in docs/DRY-WEATHER-SPILLS-TEST-2026-10.md (dry_weather.noted). The page
    says it beside the overflow in the test's wording (index.html, dryWeatherNote). Runs after the forecasts, and the
    spill model never reads the file: the test found the history adds nothing to the forecast, so it is a record of
    the past, not a risk. A row whose company is not the overflow's is passed over and named in the warnings, as a
    wrong site id would be. Never stops the build: a bad file leaves every page without the note."""
    from dipcast.dry_weather import noted
    try:
        listed = read_dry_weather(path)
    except Exception as e:  # noqa: BLE001 - a note beside the forecast must not sink the build
        return {"overflows": 0, "spots": 0, "warnings": [f"dry-weather spills not shown: {e}"]}
    seen, spots, warnings = set(), 0, []
    for r in results:
        hit = False
        for c in r.get("contributors") or []:
            d = listed.get(c.get("site_id"))
            if d is None or not noted(d["days"], d["dry_days"]):
                continue
            if d["company"] != c.get("company"):
                msg = f"{c['site_id']} is {c.get('company')}'s, not {d['company']}'s: no dry-weather note for it ({path.name})"
                if msg not in warnings:
                    warnings.append(msg)
                continue
            c["dry_weather"] = {"year": d["year"], "days": d["days"], "dry_days": d["dry_days"]}
            seen.add(c["site_id"])
            hit = True
        spots += hit
    return {"overflows": len(seen), "spots": spots, "warnings": warnings}


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    import math
    r = math.pi / 180
    h = math.sin((lat2 - lat1) * r / 2) ** 2 + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


RIVER_WORD = re.compile(r"\b(river|afon|beck|brook|burn|stream|cut|gill|ghyll|canal|ditch|dyke)\b", re.IGNORECASE)


def lake_gauge(r: dict, state: dict | None) -> dict | None:
    """The gauge reading a spot keeps. A lake keeps only a gauge on the lake itself, marked `water`
    "lake", whose page words it as a lake level (index.html, riverTile); a gauge on another water is
    dropped. On 11 Oct 2026 Loughrigg Tarn showed the River Brathay's level, the Serpentine the Wandle's,
    eight km away, and Windermere's "0.73 m, High water" sat inside its usual 0.23 to 1.00 m with "A high
    river runs faster": a river's level says nothing about a lake's water, and the river words do not fit
    a lake's own. On the lake: its name shares a word with the lake's, as same_river reads them, and has
    no river word (the River Derwent at Portinscale shares "Derwent" with Derwent Water but is the river
    below it). A river spot keeps its gauge."""
    if state is None or not (r.get("kind") == "lake" or (r.get("location") or {}).get("mode") in ("lake", "isolated")):
        return state
    from dipcast.network.names import same_river
    lake = (r.get("location") or {}).get("watercourse") or r.get("name")
    gauge = state.get("river") or ""
    if RIVER_WORD.search(gauge) or not (same_river(lake, gauge) or same_river(r.get("name"), gauge)):
        return None
    return {**state, "same_river": True, "water": "lake"}


# A place whose level is read from a gauge other than the closest on its river: the point the gauge is looked for from.
# Blue Bridge's closest is the Foss Barrier's Ouse side, a metre-above-sea gauge whose usual range is wide enough to
# call 31 December 2026's water usual while the city's own gauge, the Viking Recorder 1 km up (the point here), had it
# near the top of its range. the Ouse's page reads the Viking Recorder, so the place does too.
GAUGE_FROM = {"ouse-york-blue-bridge": (53.95900, -1.08600), "ouse-york-clifton-ings": (53.95900, -1.08600)}


def attach_river_levels(results: list[dict], lookup=None, workers: int = 8, now=None) -> int:
    """The Environment Agency's nearest level gauge, on the spot's own river where it has one, as
    an observation beside the forecast: the latest level, the gauge's usual range and a word for
    where the level sits. The forecast itself is unchanged (forecast_point runs with gauge=False):
    gauge=True would scale travel speed by the level; the site only shows it. By default the readings
    come in one request for every gauge and each spot's gauge is kept for a week (flows.level_lookup),
    so the build asks the EA a few times rather than three times a spot. The spot's own river
    is spots.csv's `river`, else the snapped watercourse. A "latest" reading over
    flows.MAX_READING_AGE_H old is not the level now (Salisbury's was 708 h old on 2 Oct 2026): it
    is kept as `last_level_m` with `stale: true` and its age, and `level_m`, `index` and `label`
    become None and `label` "unknown" (flows.reading_fields), so it is never shown as the current level. Returns how many spots got a
    current reading; a failure leaves a spot without, and nothing here can stop a build."""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import UTC, datetime

    from dipcast.ingest.flows import MAX_READING_AGE_H, level_lookup, reading_fields
    from dipcast.network.names import same_river
    save = None
    if lookup is None:   # every reading in one request, each spot's gauge kept a week (flows.level_lookup)
        lookup, save = level_lookup(config.CACHE / "ea_level_stations.json")
    now = now or datetime.now(UTC)

    def one(r: dict) -> dict | None:
        if r.get("error") and str(r["error"]).startswith("forecast failed"):
            return None
        river = r.get("river") or (r.get("location") or {}).get("watercourse")
        try:
            st = lookup(*GAUGE_FROM.get(r.get("id"), (r["lat"], r["lon"])), 15, river)
        except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
            log.warning("river level for %s: %s", r["name"], e)
            return None
        if st is None or st.level_m is None:
            return None
        return {**reading_fields(st, now, MAX_READING_AGE_H), "rloi": st.rloi, "measure": st.measure,
                "record_low_m": st.record_low, "record_high_m": st.record_high,   # what a reading is checked against (level_history.trusted)
                "distance_km": round(_km(r["lat"], r["lon"], st.lat, st.lon), 1),
                # Where the gauge is, from the EA's own station record the lookup matched, for the evidence map.
                "station_lat": round(st.lat, 5) if st.lat is not None else None, "station_lon": round(st.lon, 5) if st.lon is not None else None,
                "same_river": same_river(river, st.river) if river else None,
                **({"kept": True} if getattr(st, "kept", False) else {})}   # an earlier build's reading: the EA did not answer this one

    with ThreadPoolExecutor(max_workers=workers) as pool:
        states = list(pool.map(one, results))
    if save:
        try:
            save()
        except OSError as e:
            log.warning("river level gauges not kept for the next build: %s", e)
    n = 0
    for r, s in zip(results, states, strict=True):
        r["river_state"] = lake_gauge(r, s)   # a lake keeps only a gauge on itself
        n += r["river_state"] is not None and not r["river_state"]["stale"]
    return n


def attach_sepa_levels(results: list[dict], get=None, path=None, now=None) -> dict:
    """SEPA's river and loch levels at the Scotland trial's spots (fetch_sepa_levels.build_levels), after the EA's
    (attach_river_levels), in the same `river_state` fields, so the pages draw them in the words decided for England
    (docs/DESIGN.md, "Conditions gives the river level"). The EA's flood-monitoring API covers England, so it gives
    none of these spots a gauge but The Cobby at Kelso, where its Sprouston gauge is kept: a SEPA reading replaces an
    EA one only where the EA's is missing, stale, or on another watercourse while SEPA's is on the spot's own water.
    One request a build, three more once a week; a failure leaves the spot without a SEPA reading. Returns the build
    health's counts: how many spots got a current SEPA reading, and the requests made."""
    here = str(Path(__file__).resolve().parent)   # the script beside this one, however this file was loaded
    if here not in sys.path:
        sys.path.append(here)
    import fetch_sepa_levels as sl
    spots = [{"id": r["id"], "lat": r["lat"], "lon": r["lon"], "kind": r.get("kind") or "river",
              "river": r.get("river") or (r.get("location") or {}).get("watercourse")}
             for r in results if r.get("trial") == "scotland" and not str(r.get("error") or "").startswith("forecast failed")]
    if not spots:
        return {"state": "none", "spots": 0, "requests": 0}
    got = sl.build_levels(spots, path or config.CACHE / "sepa_level_stations.json", get=get, now=now)
    n = 0
    for r in results:
        new, old = got["states"].get(r.get("id")), r.get("river_state")
        if new is None or r.get("trial") != "scotland":
            continue
        fresh = not new["stale"]
        if old is None or (old.get("stale") and fresh) or (old.get("same_river") is not True and new["same_river"] is True and fresh):
            r["river_state"] = new
            n += fresh
    out = {"state": got["state"], "spots": n, "requests": got["requests"], "refreshed": got["refreshed"]}
    for k in ("error", "note"):
        if got.get(k):
            out[k] = got[k]
    return out


def asked_now(ask):
    """Ask now and answer later: a function returning ask()'s answer, or raising its error. The build
    asks for the national flood list before the river levels, whose requests the EA's gateway has
    answered with HTTP 403 by the time the flood list came last (3 Oct 2026)."""
    try:
        answer = ask()
    except Exception as e:  # noqa: BLE001 - re-raised where the answer is used
        error = e

        def again():
            raise error
        return again
    return lambda: answer


# The EA's flood requests sometimes time out: on 16 Oct 2026 (21:03 build) the national list
# answered and then 48 of the 105 spots' own requests timed out at 4 s, so 48 pages said "not
# checked". A failed request is asked once more FLOOD_RETRY_S later, and every answer is in within
# FLOOD_BUDGET_S, so a slow EA adds at most half a minute to the national list and to the spots'.
FLOOD_RETRY_S = 20.0
FLOOD_BUDGET_S = 30.0


def ask_flood_list(ask=None, sleep=time.sleep, clock=time.monotonic) -> list[dict]:
    """The national flood list (flows.floods_in_force), with one retry: if the first ask
    fails, the second begins FLOOD_RETRY_S after the first began, and each is allowed what is left
    of FLOOD_BUDGET_S (10 s each, against flows.EA_TIMEOUT_S's 4 s). After HTTP 429
    ("too many requests") the second waits longer, as flows.wait_before_retry says, with the same 10 s
    to answer. Raises the second failure."""
    from dipcast.ingest.flows import wait_before_retry
    if ask is None:
        from dipcast.ingest.flows import floods_in_force as ask
    start, wait = clock(), FLOOD_RETRY_S
    try:
        return ask(timeout=FLOOD_BUDGET_S - FLOOD_RETRY_S)
    except Exception as e:  # noqa: BLE001 - asked again; the second failure is raised
        wait = wait_before_retry(e, FLOOD_RETRY_S)
        log.info("flood list: %s; asking again", e)
    sleep(max(0.0, start + wait - clock()))
    return ask(timeout=max(1.0, start + wait + FLOOD_BUDGET_S - FLOOD_RETRY_S - clock()))


RISE_KEPT_SPAN_H = 5.0   # kept readings over this much of the last six hours give the rise with no request


def attach_flow_state(results: list[dict], trend=None, alerts=None, any_alerts=None, workers: int = 8, now=None,
                      sleep=time.sleep, clock=time.monotonic, outline=None, lake_at=None, outline_store=None,
                      kept_levels: dict | None = None) -> dict:
    """"Too high to swim", beside the pollution level and never part of it: a high river and a flood
    are a different hazard. After attach_river_levels, each spot gets `flow_state`, a word from the
    gauge on its own river (flows.flow_state: "high" above the usual range, "rising fast" up more
    than a fifth of that range in the last six hours, else None), and `flood_alerts`, the
    Environment Agency's flood alerts and warnings in force whose area covers the spot's water, the
    most severe first ([] for none, None if the EA did not answer). The EA's 10 km is not measured to
    the area's outline, so each area's outline is read (flood_outlines: cached by area id, else one
    request) and an alert is the spot's only when it covers the spot's point on its water, or its
    lake (flows.split_flood_alerts, `lake_at` for the lake outlines); `flood_alerts_other` counts those
    for other water and `flood_alerts_unmatched` those that could not be matched to it (None when
    unchecked). The alerts are asked for spot by spot only when the
    national list has one in force (flows.floods_in_force): on most days one request, not
    one a spot. The rise is fetched only where it could set the word, a current reading on the
    spot's own river not already above its range, from the last 24 readings, and kept in
    `river_state` as `rise_6h_m` with the times it runs between. A stale reading has no index
    (reading_fields), so it is never "high". A spot whose own
    request failed is first answered from the national list and the areas' outlines (flows.floods_near), when every area
    in force has one. `kept_levels` is the gauges' kept readings, which level_history
    has just brought up to date: where they and the latest reading span RISE_KEPT_SPAN_H the rise comes from them with no
    request, and otherwise they stand in for a request that fails. The spots still without a flood answer are asked once
    more, FLOOD_RETRY_S after the first round, all within FLOOD_BUDGET_S of its end; those still
    unanswered keep None. Returns counts for the build log; nothing here can stop a build or
    change a level."""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import UTC, datetime

    from dipcast import level_history
    from dipcast.ingest import flows
    trend = trend or flows.recent_levels
    alerts = alerts or flows.flood_alerts
    any_alerts = any_alerts or (lambda: ask_flood_list(sleep=sleep, clock=clock))
    now = now or datetime.now(UTC)
    try:
        ask = any_alerts()
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("flood alerts: %s", e)
        ask = None   # unchecked: asking 89 times more would not help a service that refused once
    national = ask if isinstance(ask, list) else None
    ask = None if ask is None else bool(ask)
    if not ask:
        alerts = (lambda lat, lon: []) if ask is False else None

    def believed(readings: list, rs: dict) -> list:   # a faulty reading must not make a rise (level_history.trusted)
        rows = level_history.trusted(level_history.merge([], readings, now), rs)
        return [(datetime.fromtimestamp(t, UTC).isoformat(), v) for t, v in rows]

    def kept_rise(rs: dict) -> dict | None:   # from readings already held: the kept ones and the latest
        rows = [(datetime.fromtimestamp(t, UTC).isoformat(), v) for t, v in (kept_levels or {}).get(rs["measure"], [])]
        return flows.rise_over_window(believed([*rows, (rs["observed_at"], rs["level_m"])], rs), now) if rows else None

    def hours_between(a: str, b: str) -> float:
        return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600

    def one(r: dict) -> tuple[str | None, dict | None, list | None]:
        rs, rise = r.get("river_state"), None
        index, rng = None, None
        # A lake's gauge matches on the lake's name (Windermere at Far Sawrey) or on a beck or river
        # that shares a word with it (Derwent Water and the River Derwent): never a "River" word.
        own = bool(rs) and rs.get("same_river") is True and r.get("kind") != "lake"
        if rs and not rs.get("stale") and rs.get("level_m") is not None:
            lo, hi = rs.get("typical_low_m"), rs.get("typical_high_m")
            if lo is not None and hi is not None and hi > lo:
                rng = hi - lo
                index = (rs["level_m"] - lo) / rng   # unrounded: the published index is rounded to 0.01
            if own and rs.get("measure") and rng and index <= flows.HIGH_INDEX and not rs.get("kept"):   # kept: the EA is not answering
                rise = kept_rise(rs)
                if rise is None or hours_between(rise["from"], rise["to"]) < RISE_KEPT_SPAN_H:
                    try:
                        rise = flows.rise_over_window(believed(trend(rs["measure"]), rs), now) or rise
                    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
                        log.warning("river trend for %s: %s", r["name"], e)
            # A SEPA gauge's rise came with its reading, under the same rule (fetch_sepa_levels.build_state): no request.
            elif own and rs.get("source") == "SEPA" and rng and index <= flows.HIGH_INDEX and rs.get("rise_to"):
                rise = {"rise_m": rs["rise_6h_m"], "from": rs["rise_from"], "to": rs["rise_to"]}
        word = flows.flow_state(index, own, rise["rise_m"] / rng if rise and rng else None)
        found = None
        if alerts is not None:
            try:
                found = alerts(r["lat"], r["lon"])
            except Exception as e:  # noqa: BLE001
                log.info("flood alerts for %s: %s; asking again", r["name"], e)
        return word, rise, found

    with ThreadPoolExecutor(max_workers=workers) as pool:
        out = list(pool.map(one, results))
    failed = [i for i, (_, _, found) in enumerate(out) if found is None] if alerts is not None else []
    lake_at, placed, from_list = lake_at or lake_outline_at, None, set()
    if failed and national:
        areas = {a.get("area_id") for a in national} | {a.get("area_id") for _, _, found in out for a in found or [] if isinstance(a, dict)}
        placed = flood_outlines(areas, outline, workers, clock, store=outline_store)
        for i in failed:
            near = flows.floods_near(national, placed[0], own_water(results[i], None))
            if near is not None:
                out[i] = (*out[i][:2], near)
                from_list.add(i)
        log.info("flood alerts: %d of %d spots not answered, %d of them placed from the national list", len(failed), len(results), len(from_list))
        failed = [i for i in failed if i not in from_list]
    if failed:
        log.info("flood alerts: %d of %d spots not answered; asking again in %.0f s", len(failed), len(results), FLOOD_RETRY_S)
        sleep(FLOOD_RETRY_S)
        deadline = clock() + FLOOD_BUDGET_S - FLOOD_RETRY_S

        def again(i: int) -> list | None:
            r, left = results[i], deadline - clock()
            if left < 1:   # out of time: unchecked, as before the retry
                log.warning("flood alerts for %s: no time left to ask again", r["name"])
                return None
            try:
                return alerts(r["lat"], r["lon"], timeout=left)
            except Exception as e:  # noqa: BLE001
                log.warning("flood alerts for %s: %s", r["name"], e)
                return None

        with ThreadPoolExecutor(max_workers=workers) as pool:
            for i, found in zip(failed, pool.map(again, failed), strict=True):
                out[i] = (*out[i][:2], found)
    shapes, capped = placed or (flood_outlines({a.get("area_id") for _, _, found in out for a in found or [] if isinstance(a, dict)},
                                    outline, workers, clock, store=outline_store) if any(found for _, _, found in out) else ({}, []))
    counts = {"river_high": 0, "river_rising_fast": 0, "flood_alerts": 0, "flood_alerts_unchecked": 0,
              "flood_alerts_other_water": 0, "flood_alerts_unmatched": 0}
    for i, (r, (word, rise, found)) in enumerate(zip(results, out, strict=True)):
        spot = own_water(r, lake_at) if found else own_water(r, None)
        r["flood_alerts"], r["flood_alerts_other"], r["flood_alerts_unmatched"] = flows.split_flood_alerts(found, spot, shapes)
        # Which search an empty list comes from, for its words: none in force anywhere in England (the
        # national list), none in the EA's own search of this spot within FLOOD_DIST_KM, or no area in force within
        # FLOOD_NEAR_KM by the national list and the areas' outlines.
        r["flood_alerts_search"] = None if found is None else "england" if ask is False else "outlines_10km" if i in from_list else "within_10km"
        r["flow_state"], found = word, r["flood_alerts"]
        if rise and r.get("river_state"):
            r["river_state"].update(rise_6h_m=rise["rise_m"], rise_from=rise["from"], rise_to=rise["to"])
        counts["river_high"] += word == "high"
        counts["river_rising_fast"] += word == "rising fast"
        counts["flood_alerts"] += bool(found)
        counts["flood_alerts_unchecked"] += found is None
        counts["flood_alerts_other_water"] += bool(r["flood_alerts_other"])
        counts["flood_alerts_unmatched"] += bool(r["flood_alerts_unmatched"])
    counts["flood_outlines"] = sum(v is not None for v in shapes.values())
    counts["flood_outlines_missing"] = sum(v is None for v in shapes.values())
    counts["flood_outlines_capped"] = len(capped)
    return counts


FLOOD_OUTLINES_DIR = "flood_areas"   # under config.CACHE: the build's own outline cache, and the only place pruned


def flood_outlines(area_ids: set, outline=None, workers: int = 8, clock=time.monotonic, prune=None,
                   store=None) -> tuple[dict, list[str]]:
    """Each in-force area's outline, and the areas not asked for because of the per-build cap.

    In the build, through the outline cache (flows.OutlineStore, in config.CACHE/flood_areas): each
    area asked for at most once a week, success or failure, while the state cache carries over between
    runs (best effort: each attempt is on disk before its request, but cache eviction, a lost runner or
    a failed cache save resets it for the areas involved); whatever happens, at most
    FLOOD_OUTLINE_FETCHES_PER_BUILD (8) asked in one build, those with no usable outline first; all
    within FLOOD_BUDGET_S. An area with no
    outline by then (asked this week and failed, past the cap, out of time, or nothing kept under 30
    days) maps to None: its alerts are never named (rule 4). Then the cache is pruned
    (flows.prune_flood_outlines), keeping this build's areas. Tests give `store` (and `prune`), or
    `outline` (aid, timeout) for the outlines themselves: with an `outline` given and no `prune`,
    nothing on disk is touched."""
    from concurrent.futures import ThreadPoolExecutor

    from dipcast.ingest import flows
    ids = sorted(a for a in area_ids if a)
    deadline = clock() + FLOOD_BUDGET_S
    capped: list[str] = []
    if outline is None:
        cache = config.CACHE / FLOOD_OUTLINES_DIR
        store = store or flows.OutlineStore(cache)
        prune = prune or (lambda keep: flows.prune_flood_outlines(cache, keep))
        shapes, ask, capped = store.plan(ids)
        fallback = dict(store._usable)
        outline = store.fetch
    else:
        shapes, ask, fallback = {}, ids, {}

    def one(aid: str):
        left = deadline - clock()
        if left < 1:   # not started: not asked, so not recorded as asked
            log.warning("flood outline %s: no time left", aid)
            return fallback.get(aid)
        try:
            return outline(aid, min(left, FLOOD_BUDGET_S - FLOOD_RETRY_S))
        except Exception as e:  # noqa: BLE001 - a missing outline is rule 4, not a failed build
            log.warning("flood outline %s: %s", aid, e)
            return fallback.get(aid)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        shapes.update(zip(ask, pool.map(one, ask), strict=True))
    if store is not None:
        store.finish()
    if capped:
        log.warning("flood outlines: %d areas not asked this build (at most %d a build)", len(capped),
                    flows.FLOOD_OUTLINE_FETCHES_PER_BUILD)
    if prune:
        try:
            removed = prune(set(ids))
            if removed:
                log.info("flood outline cache: %d old entries removed", len(removed))
        except Exception as e:  # noqa: BLE001 - a cache left unpruned is not a failed build
            log.warning("flood outline cache not pruned: %s", e)
    return shapes, capped


def attach_thames_stream(results: list[dict], fetch=None, now=None, log_path=None) -> dict:
    """The Environment Agency's River Thames stream warnings at the listed Thames spots (thames_stream.py): one
    request, `thames_stream` on each spot placed in a reach, and this build's reading appended to the state database's
    obs_thames_stream_v1. Beside the river state, never part of the level: it adds that one field and changes no
    other. Returns the build's health entry, with which spot is in which reach; nothing here can stop a build."""
    from datetime import UTC, datetime

    from dipcast import thames_stream
    if not config.THAMES_STREAM:
        return {"state": "off"}
    now = now or datetime.now(UTC)
    try:
        feed = (fetch or thames_stream.fetch)(now=now)
        health = thames_stream.attach(results, feed, now)
        health["logged"] = thames_stream.log_reading(feed, health, now, __version__, path=log_path)
        health["requests"] = feed.get("requests", 1)
    except Exception as e:  # noqa: BLE001 - a reading beside the forecast must not sink the build
        log.warning("Thames stream warnings: %s", e)
        return {"state": "error", "error": str(e) or type(e).__name__}
    return health


def thames_warnings(health: dict | None) -> list[str]:
    """The build warning a Thames reading that is not current raises (announced with the others)."""
    if not health or health.get("state") in ("ok", "off"):
        return []
    n = health.get("spots", 0)
    said = (f"the {n} Thames spot{'' if n == 1 else 's'} say the reading is unavailable" if n
            else "no Thames spot shows the line")
    return [f"Thames stream warnings {health.get('state')} this update ({health.get('error') or health.get('updated_at')}): {said}"]


def flood_warnings(counts: dict, n_spots: int) -> list[str]:
    """The build warnings the flood checks raise (announced with the others)."""
    from dipcast.ingest import flows
    out = []
    if counts.get("flood_alerts_unchecked"):
        out.append(f"flood alerts not checked for {counts['flood_alerts_unchecked']} of {n_spots} spots: "
                   "the Environment Agency did not answer; their pages say so")
    n, capped = counts.get("flood_outlines_missing", 0), counts.get("flood_outlines_capped", 0)
    if n or capped:
        words = f"flood outlines: {n} area{'s' if n != 1 else ''} unavailable (fetch failed or not asked, no cached outline under 30 days)"
        if capped:
            words += (f"; {capped} area{'s' if capped != 1 else ''} not asked this build "
                      f"(at most {flows.FLOOD_OUTLINE_FETCHES_PER_BUILD} a build)")
        out.append(words + "; alerts without an outline are not named, only counted")
    return out


_LAKES = None


def lake_outline_at(x: float, y: float):
    """The WFD lake outline (data/processed/lakes.parquet, British National Grid) that the point lies
    in, else None. Read from the file only, never fetched: no file is no lake outline."""
    global _LAKES
    from shapely.geometry import Point

    from dipcast.ingest import lakes
    if _LAKES is None:
        try:
            import geopandas as gpd
            _LAKES = gpd.read_parquet(lakes.PATH) if lakes.PATH.exists() else False
        except Exception as e:  # noqa: BLE001 - no lake outlines is the rule's lake-without-outline case
            log.warning("lake outlines: %s", e)
            _LAKES = False
    if _LAKES is False or _LAKES is None or _LAKES.empty:
        return None
    pt = Point(x, y)
    hit = _LAKES.iloc[_LAKES.sindex.query(pt, predicate="intersects")]
    return hit.geometry.iloc[0] if len(hit) else None


def own_water(r: dict, lake_at=None):
    """The spot's own water for its flood alerts (flows.SpotWater). Its names, from its river and the
    watercourse it was placed on, and for a lake with no watercourse its name before the first comma
    ("Blea Tarn, Langdale"): whole names (flows.water_names) and, for a river, short ones
    (flows.short_water_names). Whether it is a lake, and on tidal water (placed on a tidal river, or of
    a kind that is neither a river nor a lake). Its point on its water (location.snapped, else the
    pin) and its pin, in British National Grid. For a lake, the lake outline that point lies in
    (`lake_at`, lake_outline_at in the build). snap_distance_m is not used."""
    from dipcast.ingest import flows
    loc = r.get("location") if isinstance(r.get("location"), dict) else {}
    lake = r.get("kind") == "lake"
    names = [r.get("river"), loc.get("watercourse")]
    if lake and not loc.get("watercourse"):
        names.append(str(r.get("name") or "").split(",")[0])
    tidal = loc.get("form") == "tidalRiver" or r.get("kind") not in (None, "", "river", "lake")
    pin = flows.bng(r.get("lat"), r.get("lon"))
    snapped = loc.get("snapped") if isinstance(loc.get("snapped"), dict) else {}
    point = flows.bng(snapped.get("lat"), snapped.get("lon")) or pin
    lake_outline = lake_at(*point) if lake and lake_at and point else None
    return flows.SpotWater(flows.water_names(*names), frozenset() if lake else flows.short_water_names(*names),
                           lake, tidal, point, pin, lake_outline)


WEATHER_CREDIT = "Weather data by Open-Meteo.com"
# The weather's refresh floor. Asked for in every build, it would be 105 calls a build, 5,040 a day at a
# build every 30 minutes. 6 hours since 23 Dec 2026 (3 before). Over 42 Met Office runs from Nov to Dec 2026, tomorrow's
# rounded high from a run 6 hours older differed by 2 degrees or more 1% of the time, and its strongest gust by
# 10 km/h or more 4%. The thunderstorm code was not tested.
WEATHER_REFRESH_H = 6.0
WEATHER_CACHE = "weather.json"
# Daily figures only: the day's high, its daylight, and its strongest wind and gust at 10 m (km/h), each a figure for
# the whole day, never an hour's. Adding the wind (2 Nov 2026) kept the weight at one call a location (attach_weather).
# The day's weather code (WMO 4677; 95, 96 and 99 are thunderstorms), its highest UV index and the wind's dominant
# direction (degrees it blows from) came on 7 Dec 2026: eight variables over five days are max(1, 0.8, 0.8 x 5/14) = 1
# a location, so the ration does not change (docs/RESEARCH-EXPANSION-2026-12.md, ranks 4 and 6).
WEATHER_DAILY = ("temperature_2m_max,sunrise,sunset,wind_speed_10m_max,wind_gusts_10m_max,"
                 "weather_code,uv_index_max,wind_direction_10m_dominant")
THUNDER_CODES = frozenset({95, 96, 99})   # WMO 4677 as Open-Meteo gives it: thunderstorm, with slight or heavy hail


def _weather_key(r: dict) -> str:
    return f"{r['lat']:.3f},{r['lon']:.3f}"


def attach_weather(results: list[dict], request=None, batch: int = 50, cache: Path | None = None,
                   refresh_h: float = WEATHER_REFRESH_H) -> int:
    """Each spot's daytime high, sunrise and sunset, and the day's strongest wind and gust, for the forecast's days,
    from Open-Meteo in a few calls for all spots. Five daily variables over five days weigh one call per location, as
    the three before wind did (rainfall.call_weight: max(1, 0.5, 0.5 x 5/14)); the wind adds about 150 bytes a
    location to each answer (measured 2 Nov 2026).
    Context beside the forecast, not an input to it. The answers are kept in `cache` (in the rain
    cache, so they persist with the state) and used again while under `refresh_h` old and from the
    same Europe/London day, so only spots not in it are asked for; the day's Open-Meteo ration
    (rainfall.may_spend) can hold the request back. A failed or held call leaves a spot with what
    the cache has from today, or without."""
    from dipcast.ingest import rainfall
    request = request or rainfall._request
    cache = cache or rainfall.CACHE / WEATHER_CACHE
    spots = [r for r in results if not (r.get("error") and str(r["error"]).startswith("forecast failed"))]
    today = pd.Timestamp.now(tz="Europe/London").strftime("%Y-%m-%d")
    try:
        stored = json.loads(cache.read_text())
        stored = stored if isinstance(stored, dict) and stored.get("day") == today else {}
    except (OSError, ValueError):
        stored = {}
    known = stored.get("points") or {}
    fresh = bool(known) and time.time() - float(stored.get("fetched_at", 0)) < refresh_h * 3600
    todo = [r for r in spots if not (fresh and _weather_key(r) in known)]
    got = {}
    for i in range(0, len(todo), batch):
        chunk = todo[i:i + batch]
        weight = rainfall.call_weight(len(chunk), config.FORECAST_DAYS, variables=len(WEATHER_DAILY.split(",")))
        if not rainfall.may_spend(weight, "weather"):
            break
        try:
            res = request(config.OPEN_METEO_FORECAST, {
                "latitude": ",".join(f"{r['lat']:.3f}" for r in chunk), "longitude": ",".join(f"{r['lon']:.3f}" for r in chunk),
                "daily": WEATHER_DAILY, "forecast_days": config.FORECAST_DAYS, "timezone": "Europe/London"}, timeout=30)
        except Exception as e:  # noqa: BLE001 - context beside the forecast must not sink the build
            if isinstance(e, rainfall.OpenMeteoBadBody):
                rainfall.spend(weight, "weather")
            log.warning("weather: %s", e)
            break
        rainfall.spend(weight, "weather")
        for r, w in zip(chunk, res if isinstance(res, list) else [res], strict=False):
            got[_weather_key(r)] = (w or {}).get("daily") or {}
    if got:
        # Spots added to a fresh set keep its time, so the whole set is asked for again together.
        keep = {**known, **got} if fresh else got
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"day": today, "fetched_at": stored.get("fetched_at") if fresh else time.time(),
                                         "points": keep}))
        except OSError as e:
            log.warning("weather cache not written: %s", e)
    n = 0
    for r in spots:
        d = got.get(_weather_key(r)) or known.get(_weather_key(r))
        if d is None:
            continue
        try:
            n_days = len(d["time"])
            # The wind is optional: an answer cached earlier the same day, before the wind was asked for, has none.
            wind = d.get("wind_speed_10m_max") or [None] * n_days
            gust = d.get("wind_gusts_10m_max") or [None] * n_days
            days = [{"date": t, "tmax": None if x is None else round(float(x)), "sunrise": str(sr)[11:16], "sunset": str(ss)[11:16],
                     **({"wind_kmh": round(float(w))} if w is not None else {}), **({"gust_kmh": round(float(g))} if g is not None else {})}
                    for t, x, sr, ss, w, g in zip(d["time"], d["temperature_2m_max"], d["sunrise"], d["sunset"], wind, gust, strict=True)]
            # Thunder, UV and the wind's direction are optional in the same way (an answer cached before 7 Dec 2026).
            for day, code, uv, wdir in zip(days, d.get("weather_code") or [None] * n_days, d.get("uv_index_max") or [None] * n_days,
                                            d.get("wind_direction_10m_dominant") or [None] * n_days, strict=True):
                if code is not None and int(code) in THUNDER_CODES:
                    day["thunder"] = True
                if uv is not None:
                    day["uv"] = round(float(uv))   # the UV index is said as a whole number (WHO, Global Solar UV Index, 2002)
                if wdir is not None:
                    day["wind_from"] = round(float(wdir)) % 360
        except (KeyError, TypeError, ValueError) as e:
            log.warning("weather for %s: %s", r["name"], e)
            continue
        r["weather"] = {"days": days, "credit": WEATHER_CREDIT}
        n += 1
    return n


# Which shore of a lake takes the wind (7 Dec 2026). Eight directions the wind can come from, in the order the page
# names them (levels.js, SHORE_FROM); for each, how far the water runs upwind of the spot.
SHORE_DIRECTIONS = ("north", "north east", "east", "south east", "south", "south west", "west", "north west")
# How far a lake spot's pin may sit from its lake's outline: about the width of a car park and a beach. Windermere's
# Fellfoot pin is 120 m from it; a pin further than this may belong to another water.
LAKE_SHORE_REACH_M = 300.0


def lake_outline_near(x: float, y: float, reach_m: float = LAKE_SHORE_REACH_M):
    """The lake outline the point is in (lake_outline_at), else the nearest within `reach_m`, else None. Files only."""
    hit = lake_outline_at(x, y)
    if hit is not None or _LAKES is None or _LAKES is False or _LAKES.empty:
        return hit
    from shapely.geometry import Point
    pt = Point(x, y)
    near = _LAKES.iloc[_LAKES.sindex.query(pt.buffer(reach_m), predicate="intersects")]
    if not len(near):
        return None
    return min(near.geometry, key=pt.distance)


def lake_fetch(outline, x: float, y: float, step_m: float = 10.0) -> dict | None:
    """For a lake spot's point (x, y, British National Grid) in or beside `outline` (its WFD lake polygon): for each of
    SHORE_DIRECTIONS, `fetch_m`, the open water from the point towards where a wind from that direction comes from,
    to the first shore or island, rounded to `step_m`. Geometry only: no waves are worked out from it. None if the point is over
    LAKE_SHORE_REACH_M from the outline."""
    import math

    from shapely.geometry import LineString, Point
    from shapely.ops import nearest_points
    if outline is None or outline.is_empty:
        return None
    pt = Point(x, y)
    # A pin on the beach, or on the outline's own line, is moved to the nearest water 5 m in from the shore, where a
    # swimmer gets in; a pin further out on the water stays where it is.
    inner = outline.buffer(-5)
    if not inner.contains(pt):
        if inner.is_empty or pt.distance(outline) > LAKE_SHORE_REACH_M:
            return None
        pt = nearest_points(inner, pt)[0]
        x, y = pt.x, pt.y
    minx, miny, maxx, maxy = outline.bounds
    reach = math.hypot(maxx - minx, maxy - miny) + 1.0
    fetch = []
    for i in range(len(SHORE_DIRECTIONS)):
        a = math.radians(i * 45)
        dx, dy = math.sin(a), math.cos(a)   # towards where the wind comes from: north is +y
        ray = LineString([(x, y), (x + dx * reach, y + dy * reach)])
        hit = ray.intersection(outline.boundary)
        d = pt.distance(hit) if not hit.is_empty else 0.0
        fetch.append(int(round(d / step_m) * step_m))
    return {"fetch_m": fetch}


def attach_lake_shore(results: list[dict], lake_at=None) -> int:
    """Each lake spot's `lake_shore` (lake_fetch), from the lake outline its point lies in (own_water, lake_outline_at:
    the outlines the map's clicks use), so the page can say which shore a day's wind falls on and whether the spot is
    on it. The point may be on the beach beside the water (lake_outline_near). Read from files only: no request. A spot
    with no outline within LAKE_SHORE_REACH_M gets none. Returns how many got one."""
    lake_at = lake_at or lake_outline_near
    n = 0
    for r in results:
        if r.get("kind") != "lake" or r.get("lat") is None or r.get("lon") is None:
            continue
        try:
            water = own_water(r, lake_at)
            shore = lake_fetch(water.lake_outline, *water.point) if water.lake_outline is not None and water.point else None
        except Exception as e:  # noqa: BLE001 - context beside the forecast must not sink the build
            log.warning("lake shore for %s: %s", r.get("name"), e)
            shore = None
        if shore:
            r["lake_shore"] = shore
            n += 1
    return n


def attach_water_temperature(results: list[dict], fetch=None, relate=None, now=None, max_km: float = 15.0) -> int:
    """Beside attach_river_levels: the latest reading of an Environment Agency water-temperature sensor
    within `max_km` (straight line) on a river spot's own river (`same_river` on spots.csv's `river`,
    else the snapped watercourse), with the distance, whether it is upstream or downstream and how far
    along the river, and when it was read. The nearest upstream sensor is taken before any downstream
    one: the water at the spot comes from upstream, while a downstream sensor reads water that has
    passed it, perhaps at a tidal barrage (Cattawade, below Dedham, read 2 °C warmer than Boxted Mill
    above it on 3 Oct 2026). With none upstream, the nearest downstream. Two Hydrology API requests for the whole build
    (water_temperature.fetch_sensors); only readings under flows.MAX_READING_AGE_H old count, so a spot
    whose nearest sensor has gone quiet gets the next one, or nothing. `relate(spot, sensor)` gives
    (direction, km along the river), or None where the network does not join the two or only one is
    tidal (water_temperature.river_relation); such a sensor is passed over for the next. Never an
    estimate: a spot with no sensor gets no `water_temp`, and lakes get none, since a river sensor is
    not the lake's water, except Windermere, where the sensor at the outflow was checked (lake_outflow.py). Returns how many spots got one; nothing here can stop a build."""
    from dipcast.ingest.water_temperature import fetch_sensors, river_relation, sensors_on_river
    try:
        sensors = (fetch or fetch_sensors)(now)
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("water temperature: %s", e)
        return 0
    relate = relate or (lambda r, s: river_relation(_net(), r["lat"], r["lon"], r.get("river"), s))
    rivers = [r for r in results if r.get("kind") == "river" and not str(r.get("error") or "").startswith("forecast failed")]
    n = 0
    for r in rivers:
        river = r.get("river") or (r.get("location") or {}).get("watercourse")
        chosen = None
        for s, km in sensors_on_river(sensors, r["lat"], r["lon"], river, max_km):
            try:
                rel = relate(r, s)
            except Exception as e:  # noqa: BLE001 - a sensor the network cannot place is not shown
                log.warning("water temperature for %s at %s: %s", r["name"], s.station_id, e)
                rel = None
            if rel is None:
                continue
            if chosen is None or rel[0] == "upstream":
                chosen = (s, km, rel)
            if rel[0] == "upstream":
                break
        if chosen is None:
            continue
        s, km, rel = chosen
        r["water_temp"] = {"temp_c": s.temp_c, "observed_at": s.observed_at, "age_hours": s.age_hours,
                           "quality": s.quality, "station": s.place, "where": s.where, "river": s.river,
                           "station_id": s.station_id, "url": s.url, "distance_km": round(km, 1),
                           "direction": rel[0], "river_km": rel[1]}
        n += 1
    from dipcast import lake_outflow   # Windermere's sensor is one of those just read: no request of its own
    log.info("water temperature: %d Windermere places show the sensor where the lake flows out", lake_outflow.attach(results, sensors))
    log.info("water temperature: %d of %d river spots have an EA sensor on their river within %.0f km "
             "(%d sensors read in the last day)", n, len(rivers), max_km, len(sensors))
    return n


SONDE_WORDS = ("Ammonium is a marker that can come from sewage. It is not a count of bacteria and not a sign that the "
               "water is fit to swim in. No reading does not mean clean water. Nothing on the page is worked out from it: "
               "no level, colour or advice.")


def attach_sondes(results: list[dict], fetch=None, relate=None, now=None, usual=None) -> dict:
    """Beside the water temperature: the latest readings of an Environment Agency water-quality sonde on a river
    spot's own river, upstream of it at most sondes.UP_KM along the river or at it (sondes.nearest_on_river), as
    `sonde` (sondes.spot_block): ammonium, and the same sonde's dissolved oxygen and turbidity, each with its time and
    the EA's quality word. Two Hydrology API requests for the whole build (sondes.fetch_sondes), at most four with
    retries, never one per spot. Lakes get none: a beck's sonde reads the beck, not the lake. Never an input to the
    forecast and never a level. Returns the data file (docs/SONDE-READINGS-CONTRACT-v1.md); nothing here can stop a
    build, and an EA that does not answer leaves every spot without the tile and the file's status "unavailable"."""
    from dipcast.ingest import sondes as sd
    from dipcast.ingest.water_temperature import river_relation
    now = now or pd.Timestamp.now(tz="UTC").to_pydatetime()
    doc = {"schema": "swimsignal.sonde-readings", "version": "1.1.0",
           "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": "ok",
           "source": {"readings": sd.READINGS, "stations": sd.STATIONS, "licence": "Open Government Licence v3.0",
                      "attribution": "Contains Environment Agency data licensed under the Open Government Licence v3.0."},
           "rules": {"properties": [{"key": p.key, "unit": p.unit, "measure": f"<station>-{p.suffix}",
                                     "plausible": [p.lo, p.hi]} for p in sd.PROPS],
                     "max_age_h": sd.MAX_READING_AGE_H, "up_km": sd.UP_KM, "at_km": sd.AT_KM,
                     "drop_quality": sorted(sd.DROP_QUALITY), "kinds": ["river"],
                     "words": "Same river by name, joined by the river network on the same side of the tidal limit, "
                              f"upstream at most {sd.UP_KM:g} km along the river or within {sd.AT_KM:g} km of the spot "
                              "either way; the nearest along the river."},
           "claim": {"public_wording": SONDE_WORDS,
                     "not_claimed": ["a bacteria count", "a swimming clearance", "a level, colour or advice",
                                     "that no reading means clean water", "a measurement at the spot itself"]},
           "fetch": {"requests": 0, "readings": 0, "since": None, "dropped": {}, "error": None, "usual_requests": 0,
                     "usual_error": None},
           "coverage": {"river_spots": 0, "with_sonde": 0, "with_ammonium_reading": 0, "sondes_listed": 0,
                        "sondes_with_ammonium_reading": 0},
           "spots": [], "clarity": []}
    try:
        got = (fetch or sd.fetch_sondes)(now)
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("sondes: %s", e)
        doc["status"], doc["fetch"]["error"] = "unavailable", str(e)[:300]
        return doc
    doc["fetch"].update(requests=got.requests, readings=got.readings, since=got.since, dropped=got.dropped)
    relate = relate or (lambda r, s: river_relation(_net(), r["lat"], r["lon"], r.get("river"), s))
    rivers = [r for r in results if r.get("kind") == "river" and not str(r.get("error") or "").startswith("forecast failed")]
    for r in rivers:
        river = r.get("river") or (r.get("location") or {}).get("watercourse")
        hit = sd.nearest_on_river(got.sondes, r["lat"], r["lon"], river, lambda s, r=r: relate(r, s))
        if hit is None:
            continue
        r["sonde"] = sd.spot_block(*hit)
        doc["spots"].append({"spot_id": r.get("id"), "name": r.get("name"), "sonde": r["sonde"]})
    doc["coverage"] = {"river_spots": len(rivers), "with_sonde": len(doc["spots"]),
                       "with_ammonium_reading": sum(1 for x in doc["spots"] if "ammonium" in x["sonde"]["readings"]),
                       "sondes_listed": sum(1 for s in got.sondes if "ammonium" in s.measures),
                       "sondes_with_ammonium_reading": sum(1 for s in got.sondes if "ammonium" in s.readings)}
    attach_clarity(doc, rivers, got, relate, usual)
    log.info("sondes: %d of %d river spots have an EA sonde on their river, upstream or at the spot (%d requests, "
             "%d readings, %d sondes with ammonium read in the last day)", len(doc["spots"]), len(rivers),
             got.requests, got.readings, doc["coverage"]["sondes_with_ammonium_reading"])
    return doc


CLARITY_WORDS = ("River cloudiness is turbidity, how much silt and other matter the water carries, measured by an "
                 "Environment Agency sensor upstream or at the spot and compared with the same sensor's usual. It is not "
                 "a bacteria test: clear water can carry sewage bacteria and cloudy water is not proof of sewage. It is "
                 "today's reading, not a forecast, and it is not part of the pollution level.")


def attach_clarity(doc: dict, rivers: list[dict], got, relate, fetch_usual=None) -> None:
    """The river's cloudiness today at a river spot (docs/SONDE-READINGS-CONTRACT-v1.md, version 1.1;
    docs/BROWN-WATER-2026-12.md's observation): the nearest sonde with a turbidity measure by attach_sondes' own rule
    (sondes.nearest_on_river, need "turbidity"; turbidity-only stations included), its turbidity now against its own
    usual (sondes.clarity_word), as `clarity`. One more Hydrology request for the whole build, for the usual of the
    sondes that serve a spot (sondes.fetch_usual), two with a retry, none when no sonde does. A sonde with no usual
    has sent too little in the last 30 days to be worth a line; the page shows none. A failure leaves every word out,
    never a wrong one. Never an input to the forecast and never a level."""
    from dipcast.ingest import sondes as sd
    doc["claim"]["clarity_wording"] = CLARITY_WORDS
    doc["claim"]["not_claimed"] = sorted(set(doc["claim"]["not_claimed"]) | {"a forecast of muddy water"})
    doc["rules"]["clarity"] = {"usual_days": sd.USUAL_DAYS, "min_usual_days": sd.MIN_USUAL_DAYS,
                               "now_window_h": sd.NOW_WINDOW_H, "cloudier": [sd.CLOUDIER_X, sd.CLOUDIER_NTU],
                               "clearer": [sd.CLEARER_X, sd.CLEARER_NTU],
                               "words": f"Now: the median of the sonde's turbidity in the {sd.NOW_WINDOW_H:g} h to its "
                                        f"latest reading. Usual: the median of its daily medians over the {sd.USUAL_DAYS} "
                                        f"days before the readings' first day, with at least {sd.MIN_USUAL_DAYS} days. "
                                        f"Cloudier: at least {sd.CLOUDIER_X:g} times usual and {sd.CLOUDIER_NTU:g} NTU "
                                        f"above it. Clearer: at most {sd.CLEARER_X:g} of usual and {sd.CLEARER_NTU:g} NTU "
                                        "below it. Otherwise usual."}
    hits = {}
    for r in rivers:
        river = r.get("river") or (r.get("location") or {}).get("watercourse")
        hit = sd.nearest_on_river(got.sondes, r["lat"], r["lon"], river, lambda s, r=r: relate(r, s), need="turbidity")
        if hit is not None:
            hits[id(r)] = (r, hit)
    serving = sorted({h[0].station_id for _, h in hits.values()})
    usual: dict = {}
    if serving:
        try:
            usual, n = (fetch_usual or sd.fetch_usual)(serving, got.since)
            doc["fetch"]["usual_requests"] = n
        except Exception as e:  # noqa: BLE001 - no usual means no word, and the build carries on
            log.warning("sondes: usual turbidity not read: %s", e)
            doc["fetch"]["usual_requests"] = 2
            doc["fetch"]["usual_error"] = str(e)[:300]
    doc["fetch"]["requests"] += doc["fetch"]["usual_requests"]
    doc["clarity"] = []
    for r, (s, way, km) in hits.values():
        r["clarity"] = sd.clarity_block(s, way, km, usual.get(s.station_id))
        doc["clarity"].append({"spot_id": r.get("id"), "name": r.get("name"), "clarity": r["clarity"]})
    doc["coverage"].update(with_turbidity_sonde=len(doc["clarity"]),
                           with_clarity_word=sum(1 for x in doc["clarity"] if x["clarity"]["word"]),
                           turbidity_sondes_listed=sum(1 for s in got.sondes if "turbidity" in s.measures),
                           turbidity_only_sondes=sum(1 for s in got.sondes
                                                     if "turbidity" in s.measures and "ammonium" not in s.measures))
    log.info("sondes: %d of %d river spots have a turbidity sonde on their river, %d with a word today (%d more "
             "requests)", len(doc["clarity"]), len(rivers), doc["coverage"]["with_clarity_word"],
             doc["fetch"]["usual_requests"])


# The air for a lake's water estimate comes from the 0.1 degree weather cell its place falls in, and that cell's
# temperature is for the height of the cell's centre. Two Coniston Water places, 44 to 46 m up, fall in a cell centred on
# the fells at about 730 m (Copernicus DEM, 22 December 2026): its 7-day air read 2.3 C against 6.5 C at the lake's south
# end, so the page said 4 C there and 7 C at Brown Howe, on one lake. Both take Brown Howe's cell, the same lake's.
WATER_TEMP_AIR_CELL = {"bw-ukd1230-45750": (54.3, -3.1), "bw-ukd1230-45775": (54.3, -3.1)}


class HillSquare(Exception):
    """The place's weather square is one of hill_squares.HILL_SQUARES, so it gets no estimate."""


def attach_water_temperature_estimate(results: list[dict], forecast=None, model=None, upstream=None, now=None) -> dict:
    """Beside the sensor (attach_water_temperature): a provisional estimate of the water near the surface at every river
    and lake spot today, all year (issue #492; Ethan, 30 October 2026), from the air temperature in the spot cell's
    forecast (the rain request's `air_c`: the prefetch asks for every spot's own cell with 31 past days, so no extra
    Open-Meteo call), the date, and the river's network length upstream and the cell's elevation, or the lake's area.
    The route, whether it was tested, and the typical error the test measured for it are in the estimate
    (water_temp.estimate_any; docs/WATER-TEMPERATURE-BASELINE-2026-10.md): rivers May to September are the tested
    model; lakes, and every water October to April, are provisional. A spot without all 30 days of air gets
    `water_temp_est_missing` with why, never an old estimate. Never part of the level. Returns the build's health entry
    (counts by route and by gap); nothing here can stop a build. `forecast(cells)`, `model` and `upstream(spot)` are
    for the tests.

    At a river spot, October to December, the same estimate for the next four days as well (`water_temp_days`;
    water_temp_ahead, which PR #902 tested and which holds the month gate): the forecast's air runs to the end of
    day +4, so this costs no request. Its counts are the health entry's `days_ahead`.

    With config.WATER_TEMP_C1 (water_temp_c1; on since 12 December 2026, DIPCAST_WATER_TEMP_C1=0 turns it off):
    today's summer river figure at the spots that are an EA sampling point less that point's frozen past error, counted
    in the health entry's `c1`. Off, nothing here calls it."""
    from dipcast import hill_squares, water_temp_ahead
    from dipcast.model import water_temp
    model = water_temp.load() if model is None else model
    out = {"estimated": 0, "routes": {}, "missing": {}}
    if model is None:
        out["missing"]["no model"] = sum(1 for r in results if r.get("kind") in ("river", "lake"))
        return out
    c1 = None
    if config.WATER_TEMP_C1:
        from dipcast import water_temp_c1
        c1 = water_temp_c1.load()
        out["c1"] = {"spots": len(c1), "applied": 0}
    today = (now or pd.Timestamp.now(tz="Europe/London")).tz_convert("Europe/London").normalize().tz_localize(None)
    frozen = water_temp_ahead.frozen_ok()
    ahead = out["days_ahead"] = {"spots": 0, "none": {}} if frozen else {"spots": 0, "off": "not the method PR #902 tested"}
    forecast = forecast or fetch_forecast
    upstream = upstream or (lambda r: water_temp.upstream_km(_net(), float(r["lon"]), float(r["lat"])))
    for r in results:
        kind = r.get("kind")
        if kind not in ("river", "lake"):
            continue
        why = None
        try:
            own = cells_for_sites(pd.Series([r["lat"]], dtype=float), pd.Series([r["lon"]], dtype=float))
            cell = [WATER_TEMP_AIR_CELL[r["id"]]] if r.get("id") in WATER_TEMP_AIR_CELL else own
            if any((round(float(a), 1), round(float(b), 1)) in hill_squares.HILL_SQUARES for a, b in cell):
                raise HillSquare
            hourly = forecast(cell)
            elev = hourly["elevation_m"].dropna() if "elevation_m" in hourly else pd.Series(dtype=float)
            area = (r.get("location") or {}).get("lake_area_km2")
            kw = dict(upstream=upstream(r) if kind == "river" else None, elevation=float(elev.iloc[0]) if len(elev) else None,
                      lake_area_km2=float(area) if isinstance(area, (int, float)) else None)
            est = water_temp.estimate_any(model, hourly, today, kind, **kw)
            if c1 and est:
                try:
                    got = water_temp_c1.apply(est, r["id"], c1, model, hourly, today, **kw)
                except Exception as e:  # noqa: BLE001 - C1 failing leaves the live estimate
                    log.warning("water temperature C1 at %s: %s", r.get("name"), e)
                    got = est
                out["c1"]["applied"] += int(got is not est)
                est = got
            if est is None:
                why = "air"   # not all 30 days of air temperature in this update's forecast
            elif frozen:   # a lake comes back with none, "kind"
                days, none = water_temp_ahead.ahead(water_temp.estimate_any, model, hourly, today, kind, **kw)
                if days:
                    r["water_temp_days"] = {"give_or_take_c": water_temp_ahead.GIVE_OR_TAKE_C,
                                            "forecast_at": pd.to_datetime(hourly["issued_at"], utc=True).max().isoformat(),
                                            "days": days}
                    ahead["spots"] += 1
                else:
                    ahead["none"][none] = ahead["none"].get(none, 0) + 1
        except HillSquare:
            est, why = None, "height"   # its air is for a hilltop far above this water
        except Exception as e:  # noqa: BLE001 - an estimate beside the forecast must not sink the build
            log.warning("water temperature estimate for %s: %s", r.get("name"), e)
            est, why = None, "error"
        if est:
            r["water_temp_est"] = est
            out["estimated"] += 1
            out["routes"][est["route"]] = out["routes"].get(est["route"], 0) + 1
        else:
            r["water_temp_est_missing"] = {"why": why, "date": today.date().isoformat()}
            out["missing"][why] = out["missing"].get(why, 0) + 1
    log.info("water temperature estimate: %d spots %s, missing %s; days ahead at %d spots %s", out["estimated"],
             out["routes"], out["missing"], ahead["spots"], ahead.get("none", ahead.get("off")))
    return out


BATHING_WATER_POINTS = ROOT / "data" / "raw" / "bathing_water_points.json"   # scripts/refresh_bathing_water_points.py


def attach_coastal_spills(sites: list[dict], now: pd.Timestamp, points_file: Path | None = None) -> dict:
    """The English coastal directory's sewage overflows near each sampling point and which reported a spill in the
    last 48 hours (coastal_spills.attach), from the overflow table this build already holds: no request. A failure
    leaves the directory as it was and never stops the build."""
    from dipcast import coastal_spills
    try:
        points = json.loads((points_file or BATHING_WATER_POINTS).read_text()).get("england") or {}
        return coastal_spills.attach(sites, points, _overflows(), _net(), pd.Timestamp(now).tz_convert("UTC"))
    except Exception as e:  # noqa: BLE001 - an observation beside the directory must not sink the build
        log.warning("coastal spills nearby: %s", e)
        for s in sites:
            s.pop("spills_nearby", None)
        return {"error": str(e)}


def attach_scottish_spills(sites: list[dict], now: pd.Timestamp) -> dict:
    """Scottish Water's overflow monitors near each Scottish bathing water and which indicated an overflow in the 48
    hours to the stored snapshot (scotland_spills.attach): no request, as ingest.scottish_water polled it. Only with
    DIPCAST_SCOTTISH_WATER=1, which keeps the snapshot current; off, nothing is attached. A failure says the monitors
    could not be read on every row, never nothing, and never stops the build."""
    from dipcast import scotland_spills
    from dipcast.ingest import scottish_water as sw
    if not config.SCOTTISH_WATER:
        return {"off": True}
    try:
        path = config.state_read(sw.LATEST_FILE)
        snap = pd.read_parquet(path) if path.exists() else None
        return scotland_spills.attach(sites, snap, _net(), pd.Timestamp(now).tz_convert("UTC"))
    except Exception as e:  # noqa: BLE001 - an observation beside the directory must not sink the build
        log.warning("Scottish spills nearby: %s", e)
        return {"error": str(e), **scotland_spills.attach(sites, None, None, pd.Timestamp(now).tz_convert("UTC"))}


def site_point(s: dict, points: dict) -> tuple[float, float] | None:
    """A directory site's (lat, lon): its own where its source gives one (Scotland, Ireland, Northern Ireland), else
    its sampling point on file (BATHING_WATER_POINTS: England, Wales), else None."""
    if isinstance(s.get("lat"), (int, float)) and isinstance(s.get("lon"), (int, float)):
        return float(s["lat"]), float(s["lon"])
    p = points.get(s.get("id"))
    return (float(p[0]), float(p[1])) if p else None


def site_water_kind(s: dict) -> str:
    """The kind the estimate takes: coast, estuary, lake or river. DAERA's one inland water, Rea's Wood on Lough
    Neagh, is a lake (its "inland")."""
    k = s.get("kind") or "coast"
    return "lake" if k == "inland" else k


def attach_directory_water_temp(sites: list[dict], water_air: dict | None, model=None, points_file: Path | None = None,
                                nation: str = "england") -> dict:
    """A directory's provisional water temperature (#492 stages 3 and 4, #479): at each bathing water, its type's curve
    (water_temp.directory_estimate: the sea curve at a coast or estuary, the lake or river curve inland) in the 7-day
    air of the nearest cached cell (`water_air`: {"date", "cells"}, from the click-anywhere file for England and from
    directory_air for the other nations), placed by site_point. A site gets `water_temp_est` or
    `water_temp_est_missing` with why: "point" (no position), "kind" (its type not known with confidence), "air" (no
    cached cell in its own or the eight around it) or "error". Returns the build's health entry."""
    from dipcast.model import water_temp
    out = {"estimated": 0, "routes": {}, "missing": {}}

    def miss(s, why, day=None):
        s["water_temp_est_missing"] = {"why": why, **({"date": day} if day else {})}
        out["missing"][why] = out["missing"].get(why, 0) + 1
    model = water_temp.load() if model is None else model
    try:
        points = json.loads((points_file or BATHING_WATER_POINTS).read_text()).get(nation) or {}
    except Exception as e:  # noqa: BLE001 - an estimate beside the directory must not sink the build
        log.warning("bathing water points: %s", e)
        points = {}
    cells, day = (water_air or {}).get("cells") or {}, (water_air or {}).get("date")
    for s in sites:
        p = site_point(s, points)
        if model is None or not day:
            miss(s, "air")
            continue
        if not p:
            miss(s, "point", day)
            continue
        kind = site_water_kind(s)
        if kind not in ("coast", "estuary", "lake", "river"):
            miss(s, "kind", day)   # not typed with confidence (ireland.water_kind): no curve is guessed
            continue
        try:
            est = water_temp.directory_estimate(model, cells, day, p[0], p[1], kind)
        except Exception as e:  # noqa: BLE001
            log.warning("directory water temperature for %s: %s", s.get("name"), e)
            miss(s, "error", day)
            continue
        if est is None:
            miss(s, "air", day)
        else:
            s["water_temp_est"] = est
            out["estimated"] += 1
            out["routes"][est["route"]] = out["routes"].get(est["route"], 0) + 1
    log.info("directory water temperature (%s): %d sites %s, missing %s", nation, out["estimated"], out["routes"],
             out["missing"])
    return out


# The other nations' directories (#492 stage 4): their air. Every cached forecast cell around a site is read first,
# whoever asked for it (spots, click-anywhere, the Scottish shadow), at no cost; that covers Scotland. The sites still
# without one get cells of their own: the fewest that reach them all (each cell reaches the sites in it and the eight
# around it: greedy_cells), each asked for at most every DIRECTORY_AIR_REFRESH_H, at most DIRECTORY_AIR_CELLS_PER_BUILD
# a build, and only when rainfall.spare_for says the calls are spare with the rest of the ensemble's day held back:
# so the users the ration was planned for, and the D4 ensemble window, are never short. 31 Oct 2026: Wales 25 cells, Ireland 56, Northern Ireland
# 10, so about 91 Open-Meteo calls a day (one a cell: forecast_weight); docs/WATER-TEMPERATURE-BASELINE-2026-10.md.
# One retry (11 Dec 2026, docs/DESIGN.md): the cells a build asked for that did not come back are asked for once more in
# the same build, in DIRECTORY_AIR_RETRY_PARTS smaller requests. Each part goes only if spare_for still says so and
# Open-Meteo is not taken as down (rainfall.OUTAGE_AFTER); a part that brings nothing back ends the retry. No other cell
# is asked for, and the fetch, its attempts and its timeouts are the first request's.
DIRECTORY_AIR_REFRESH_H = 22.0
DIRECTORY_AIR_MAX_AGE_H = 30.0
DIRECTORY_AIR_CELLS_PER_BUILD = int(os.environ.get("DIPCAST_DIRECTORY_AIR_CELLS", "40"))
DIRECTORY_AIR_RETRY_PARTS = 2


def ring_cells(lat: float, lon: float, ring: int = 1) -> list[tuple[float, float]]:
    """The 0.1 degree cells a site reaches: its own (rainfall.grid_cell) and those up to `ring` around it."""
    a, b = rainfall.grid_cell(lat, lon)
    return [(round(float(a) + i / 10, 3) + 0.0, round(float(b) + j / 10, 3) + 0.0)
            for i in range(-ring, ring + 1) for j in range(-ring, ring + 1)]


def greedy_cells(points: list[tuple[float, float]], prefer: set | None = None) -> list[tuple[float, float]]:
    """The fewest cells, picked greedily, that reach every point: each turn the cell reaching the most points still
    unreached; among equals a cell in `prefer` (already cached), then the one nearest the points it reaches, then the
    lowest (lat, lon), for a fixed answer."""
    prefer = prefer or set()
    reach = [set(ring_cells(*p)) for p in points]
    left, chosen = set(range(len(points))), []
    while left:
        count: dict = {}
        for i in left:
            for c in reach[i]:
                count[c] = count.get(c, 0) + 1
        def near(c):
            return sum(math.hypot(c[0] - points[i][0], (c[1] - points[i][1]) * math.cos(math.radians(c[0])))
                       for i in left if c in reach[i])
        best = min(count, key=lambda c: (-count[c], c not in prefer, round(near(c), 6), c))
        chosen.append(best)
        left = {i for i in left if best not in reach[i]}
    return chosen


def directory_air(points: list[tuple[float, float]], now: pd.Timestamp | None = None, fetch=None,
                  budget: int = DIRECTORY_AIR_CELLS_PER_BUILD, spare=None) -> tuple[dict, dict]:
    """({"date", "cells"}: each cached cell's 7-day air around `points`, as water_temp.cell_air_7d), and the build's
    health entry. Reads the rain cache for every cell a point reaches (up to DIRECTORY_AIR_MAX_AGE_H old); then for
    the points no cell fresher than DIRECTORY_AIR_REFRESH_H reaches, picks greedy_cells and asks Open-Meteo for those
    that are due, oldest first, up to `budget`, if `spare(weight)` (rainfall.spare_for). Those of them that did not
    come back are asked for once more, in DIRECTORY_AIR_RETRY_PARTS parts (the comment above the constants).
    `fetch(cells)` is rainfall.fetch_forecast unless given. Never raises.

    Health, in cells: `asked`, the first request's; `fetched`, those of them that came back, at either try;
    `retried`, those asked for again, and `retry_fetched`, those that came back then; `retry_held`, those the retry
    did not ask for because the calls were no longer spare or Open-Meteo was taken as down. `calls` is the weight of
    every request made, the retry's too."""
    from dipcast.model import water_temp
    now = now or pd.Timestamp.now(tz="Europe/London")
    today = now.tz_convert("Europe/London").normalize().tz_localize(None)
    fetch = fetch or (lambda cells: rainfall.fetch_forecast(cells, attempts=2, what="directories"))
    # Spare after the planned users AND whatever of the ensemble's day it has not yet used: the D4 window is never short.
    spare = spare or (lambda w: rainfall.spare_for(
        w + max(0.0, rainfall.ENSEMBLE_DAILY_CALLS - float(rainfall.calls_today()["by"].get("ensemble", 0.0)))))
    stats = {"points": len(points), "cells_needed": 0, "due": 0, "asked": 0, "fetched": 0, "retried": 0,
             "retry_fetched": 0, "calls": 0.0, "held": 0, "usable": 0}
    model = water_temp.load()
    if model is None or not points:
        return {"date": today.date().isoformat(), "cells": {}}, stats
    path = {c: rainfall.CACHE / f"forecast_{rainfall.cell_key(*c)}.parquet"
            for p in points for c in ring_cells(*p)}

    def age(c) -> float:
        return time.time() - path[c].stat().st_mtime if path[c].exists() else math.inf

    def came_back(cells) -> list:
        return [c for c in cells if age(c) < DIRECTORY_AIR_REFRESH_H * 3600]
    fresh = {c for c in path if age(c) < DIRECTORY_AIR_REFRESH_H * 3600}
    unreached = [p for p in points if not fresh.intersection(ring_cells(*p))]
    want = greedy_cells(unreached, prefer={c for c in path if age(c) <= DIRECTORY_AIR_MAX_AGE_H * 3600})
    due = sorted((c for c in want if age(c) >= DIRECTORY_AIR_REFRESH_H * 3600), key=lambda c: -age(c))
    take = due[:max(0, budget)]
    stats.update(cells_needed=len(want), due=len(due))
    if take:
        weight = rainfall.forecast_weight(len(take))
        if spare(weight):
            try:
                fetch(take)
                stats.update(asked=len(take), calls=round(weight, 1))
            except Exception as e:  # noqa: BLE001 - what was cached stays usable
                stats["error"] = str(e) or type(e).__name__
            # fetch_forecast does not raise when Open-Meteo fails (it logs and leaves the cells out), so count what came
            # back: on 10 Dec 2026 at 23:11 a handshake timeout left 40 cells unfetched while the health said asked 40.
            got = set(came_back(take))
            left = [c for c in take if c not in got]
            if left:
                # Once more, for the cells that did not come back only, in smaller requests. fetch_forecast serves a
                # cell that failed in this process from the cache without asking, so each part is let go first.
                size = math.ceil(len(left) / DIRECTORY_AIR_RETRY_PARTS)
                for part in (left[i:i + size] for i in range(0, len(left), size)):
                    w = rainfall.forecast_weight(len(part))
                    if rainfall.taken_as_down() or not spare(w):
                        stats["retry_held"] = len(left) - stats["retried"]
                        break
                    rainfall.forget_failed(part)
                    try:
                        fetch(part)
                    except Exception as e:  # noqa: BLE001 - what was cached stays usable
                        stats["retry_error"] = str(e) or type(e).__name__
                    n = len(came_back(part))
                    stats.update(retried=stats["retried"] + len(part), retry_fetched=stats["retry_fetched"] + n,
                                 calls=round(stats["calls"] + w, 1))
                    if not n:
                        break
            stats["fetched"] = len(got) + stats["retry_fetched"]
        else:
            stats["held"] = len(take)
    frames = []
    for c in path:
        if age(c) <= DIRECTORY_AIR_MAX_AGE_H * 3600:
            try:
                frames.append(pd.read_parquet(path[c], columns=["cell_lat", "cell_lon", "time", "air_c"]))
            except Exception as e:  # noqa: BLE001 - a torn or older cache file counts as none
                log.debug("directory air %s: %s", path[c].name, e)
    hourly = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    cells = water_temp.cell_air_7d(model, hourly, today) if len(hourly) else {}
    stats["usable"] = len(cells)
    log.info("directory air: %s", stats)
    return {"date": today.date().isoformat(), "cells": cells}, stats


def anypoint_water_air(site: Path) -> dict | None:
    """The `water_air` this build's click-anywhere file published, or None (no file, or none in it)."""
    try:
        return json.loads((site / "data" / "anypoint" / "overflow_days.json").read_text()).get("water_air")
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------ a dated satellite reading of a lake's surface
# docs/LAKE-SAT-READING-2026-12.md: an observation beside the estimate, never part of it, #964's reading rule
# (scripts/lake_satellite_temp.py) unchanged. Off unless DIPCAST_LAKE_SAT=1 (config.LAKE_SAT).
LAKE_SAT_DIR = "lake_sat"            # in the state folder: every scene and lake read, the day's file, a ledger a day
LAKE_SAT_MAX_AGE_DAYS = 14           # no line from a reading over 14 days old, image date to the page's day
LAKE_SAT_SEARCH_DAYS = 45            # scenes taken in the last 45 days are looked for
LAKE_SAT_KEEP_DAYS = 60              # each scene and lake read is kept this long, so none is read twice
LAKE_SAT_LEDGER_DAYS = 14            # the daily ledgers kept
LAKE_SAT_MAX_REQUESTS, LAKE_SAT_MAX_BYTES = 600, 60 * 1024**2   # a day's caps


def lake_sat_line(rec: dict | None, today: date) -> dict | None:
    """The line's figures from a lake's newest reading (#964: median of the clear water pixels, °C), or None: no
    reading, one dated after `today`, or one over LAKE_SAT_MAX_AGE_DAYS old. Whole degrees, half up, as the page shows
    every water figure."""
    if not rec or not isinstance(rec.get("reading"), (int, float)) or not rec.get("date"):
        return None
    age = (today - date.fromisoformat(rec["date"])).days
    if age < 0 or age > LAKE_SAT_MAX_AGE_DAYS:
        return None
    return {"date": rec["date"], "temp_c": int(math.floor(rec["reading"] + 0.5)), "platform": rec.get("platform")}


def lake_sat_pairs(items: list[dict], outlines_ll, wbs: list[str], cache: dict, full_cloud: float) -> list[tuple[str, str]]:
    """(scene id, wb_id) still to read: a scene whose footprint holds the whole outline (in lon and lat), with a grid
    and cloud cover under `full_cloud`, and a pair not in `cache` (#964's cmd_latest rule)."""
    from shapely.geometry import shape
    out = []
    for it in items:
        if (it.get("cc") is not None and float(it["cc"]) >= full_cloud) or it.get("epsg") is None or not it.get("transform"):
            continue
        fp = shape(it["footprint"])
        out += [(it["id"], wb) for wb in wbs if f"{it['id']}|{wb}" not in cache and fp.contains(outlines_ll[wb])]
    return out


def lake_sat_newest(cache: dict) -> dict:
    """Each lake's newest read with a reading, from the cache ({"scene|wb": record}); a later image wins, then more
    pixels."""
    newest: dict[str, dict] = {}
    for key, rec in cache.items():
        if not isinstance(rec.get("reading"), (int, float)):
            continue
        wb = key.split("|", 1)[1]
        old = newest.get(wb)
        if old is None or (rec["date"], rec.get("n") or 0) > (old["date"], old.get("n") or 0):
            newest[wb] = rec | {"scene": key.split("|", 1)[0]}
    return dict(sorted(newest.items()))


def lake_sat_read(today: date, folder: Path, sat=None, net=None, now_utc=None) -> dict:
    """The newest clear reading at each listed lake's outline, read at most once a UK day: the first build of the day
    searches the last LAKE_SAT_SEARCH_DAYS of scenes and reads each new scene and lake pair once; later builds reuse
    the day's file. Every pair read is kept (cache.json, LAKE_SAT_KEEP_DAYS) with when it was first seen, so nothing
    is read twice. Caps a day on a ledger a day; a cap, a 429 or a server error stops the read and keeps what was
    read. `sat` (#964's harness) and `net` are for the tests."""
    from datetime import datetime, timedelta, timezone
    day_file, cache_file = folder / "day.json", folder / "cache.json"
    if day_file.is_file():
        d = json.loads(day_file.read_text())
        if d.get("day") == today.isoformat():
            return d | {"read": False}
    if sat is None:
        import lake_satellite_temp as sat   # scripts/, beside this file
    folder.mkdir(parents=True, exist_ok=True)
    polys = sat.outlines()
    spots = sat.spot_lakes(polys)
    wbs = sorted(set(spots.values()))
    cache = json.loads(cache_file.read_text()) if cache_file.is_file() else {}
    keep = (today - timedelta(days=LAKE_SAT_KEEP_DAYS)).isoformat()
    cache = {k: v for k, v in cache.items() if str(v.get("date", "")) >= keep}
    old_ledger = (today - timedelta(days=LAKE_SAT_LEDGER_DAYS)).isoformat()
    for f in folder.glob("ledger-*.jsonl"):
        if f.stem.removeprefix("ledger-") < old_ledger:
            f.unlink()
    net = net or sat.Net(folder / f"ledger-{today.isoformat()}.jsonl", max_requests=LAKE_SAT_MAX_REQUESTS,
                         max_bytes=LAKE_SAT_MAX_BYTES, max_requests_total=LAKE_SAT_MAX_REQUESTS,
                         max_bytes_total=LAKE_SAT_MAX_BYTES)
    sub = polys.loc[wbs]
    items = sat.search(net, (today - timedelta(days=LAKE_SAT_SEARCH_DAYS)).isoformat(), today.isoformat(), sat.lake_box(sub))
    pairs = lake_sat_pairs(items, sub.to_crs(4326).geometry, wbs, cache, sat.FULL_CLOUD)
    rows, stopped = sat.run_reads(net, {x["id"]: x for x in items}, pairs, polys, wbs) if pairs else ([], None)
    seen = (now_utc or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    for r in rows:
        cache[f"{r['scene']}|{r['wb_id']}"] = {k: r.get(k) for k in ("date", "reading", "n", "n_in", "platform", "why")} | {"first_seen": seen}
    newest = lake_sat_newest(cache)
    doc = {"day": today.isoformat(), "spots": spots, "newest": newest, "lakes": len(wbs), "with_reading": len(newest),
           "scenes": len(items), "pairs": len(pairs), "read_pairs": len(rows), "stopped": stopped, **net.summary()}
    for f, body in ((cache_file, cache), (day_file, doc)):
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(body, indent=0, sort_keys=True))
        os.replace(tmp, f)
    return doc | {"read": True}


def attach_lake_sat(results: list[dict], now=None, read=None) -> dict:
    """With config.LAKE_SAT on: `lake_sat` ({date, temp_c, platform}) on each lake spot whose outline has a clear
    Landsat reading at most LAKE_SAT_MAX_AGE_DAYS old today (docs/LAKE-SAT-READING-2026-12.md). The page checks the
    age again with its own date. Off: nothing read, nothing written. Nothing here can stop a build. Returns the build's
    health entry. `read` is for the tests."""
    if not config.LAKE_SAT:
        return {"on": False}
    today = (now or pd.Timestamp.now(tz="Europe/London")).tz_convert("Europe/London").date()
    out = {"on": True, "places": 0}
    try:
        got = (read or lake_sat_read)(today, config.STATE / LAKE_SAT_DIR)
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("lake satellite reading: %s", e)
        return out | {"error": str(e)[:300]}
    spots, newest = got.get("spots") or {}, got.get("newest") or {}
    for r in results:
        if r.get("kind") != "lake" or r.get("id") not in spots:
            continue
        line = lake_sat_line(newest.get(spots[r["id"]]), today)
        if line:
            r["lake_sat"] = line
            out["places"] += 1
    return out | {k: got.get(k) for k in ("day", "read", "lakes", "with_reading", "scenes", "read_pairs", "stopped", "requests", "bytes")}


# ------------------------------------------------------------------ a lake from space: picture and "often appears green"
# docs/LAKE-SATVIEW-2026-12.md. Off unless DIPCAST_LAKE_SATVIEW=1 (config.LAKE_SATVIEW). The read is
# scripts/lake_satview.py (Earth Search, Sentinel-2 Collection 1), once a UK day, its cache in the state folder.
# Amendment 2 (Ethan, 15 Dec 2026): the page says only the lake-level fact "often appears green" (frozen from the
# 2026 season), with the date of the latest clear image. The weekly call ("this week", a change within one lake) is
# read and kept by the read but no longer carried to the page: within-lake skill has not been shown (Galileo Exp 6).
LAKE_SATVIEW_DIR = "lake_satview"     # in the state folder: the day's file, every scene read, the pictures, a ledger a day
LAKE_SATVIEW_SITE = "satview"         # in the site: the pictures the pages show, named by lake and scene
LAKE_SATVIEW_PICTURE_DAYS = 45        # no picture over 45 days old, image date to the page's day (the page checks again)


def lake_satview_block(pic: dict | None, often: dict | None, latest: str | None, today: date) -> dict | None:
    """What a lake spot carries: the picture ({date, img, w, h}) if it is at most LAKE_SATVIEW_PICTURE_DAYS old and
    not dated after `today`; and, at a place in the often-green file, `often_green` ({season, clear_weeks,
    green_weeks}) all year, with `latest_clear`, the newer of the picture's date and the core's latest usable scene,
    each only if at most LAKE_SATVIEW_PICTURE_DAYS old. None if neither. A missing date is left out, never guessed."""
    out = {}
    fresh = lambda d: bool(d) and 0 <= (today - date.fromisoformat(d)).days <= LAKE_SATVIEW_PICTURE_DAYS  # noqa: E731
    if pic and pic.get("img") and fresh(pic.get("date")):
        out.update({"date": pic["date"], "img": f"{LAKE_SATVIEW_SITE}/{pic['img']}", "w": int(pic["w"]), "h": int(pic["h"])})
    if often:
        out["often_green"] = {k: int(often[k]) for k in ("season", "clear_weeks", "green_weeks")}
        seen = [d for d in (out.get("date"), latest) if fresh(d)]
        if seen:
            out["latest_clear"] = max(seen)
    return out or None


def attach_lake_satview(results: list[dict], site: Path = SITE, now=None, read=None) -> dict:
    """With config.LAKE_SATVIEW on: `lake_satview` on each lake spot with a picture or a week's call, and the pictures
    copied into site/satview (only those shown; the folder is written whole). Off: nothing read, nothing written.
    Nothing here can stop a build. Returns the build's health entry. `read` is for the tests."""
    if not config.LAKE_SATVIEW:
        return {"on": False}
    today = (now or pd.Timestamp.now(tz="Europe/London")).tz_convert("Europe/London").date()
    folder = config.STATE / LAKE_SATVIEW_DIR
    out = {"on": True, "places": 0, "pictures": 0, "often_green": 0}
    try:
        import lake_satview   # scripts/, beside this file
        often = lake_satview.load_often()
        if read is None:
            read = lake_satview.read_day
        got = read(today, folder)
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("lake satellite view: %s", e)
        return out | {"error": str(e)[:300]}
    spots, pics, latest = got.get("spots") or {}, got.get("pictures") or {}, got.get("latest_usable") or {}
    dest = site / LAKE_SATVIEW_SITE
    shutil.rmtree(dest, ignore_errors=True)
    shown = set()
    for r in results:
        if r.get("kind") != "lake":
            continue
        block = lake_satview_block(pics.get(spots.get(r.get("id"))), often.get(r.get("id")), latest.get(r.get("id")), today)
        if not block:
            continue
        if block.get("img"):
            src = folder / "img" / Path(block["img"]).name
            if not src.is_file():
                block = {k: v for k, v in block.items() if k not in ("date", "img", "w", "h")}
            else:
                dest.mkdir(parents=True, exist_ok=True)
                if src.name not in shown:
                    shutil.copyfile(src, dest / src.name)
                    shown.add(src.name)
                out["pictures"] += 1
        if block.get("often_green"):
            out["often_green"] += 1
        if block:
            r["lake_satview"] = block
            out["places"] += 1
    return out | {"files": len(shown)} | {k: got.get(k) for k in ("day", "read", "season", "lakes", "scenes",
                                                                    "pictures_read", "algae_read", "stopped",
                                                                    "requests", "bytes")}


# A lake's year from space on lake places (docs/LAKE-SPACE-2026-12.md), behind DIPCAST_LAKE_SPACE: scripts/lake_year.py,
# once a UK day, one picture a month and the newest with the lake clear, its cache in the state folder.
LAKE_SPACE_DIR = "lake_year"      # in the state folder: every picture held, what was seen of each scene, a ledger a day
LAKE_SPACE_SITE = "satyear"       # in the site: a small file a lake, and its pictures


def attach_lake_space(results: list[dict], site: Path = SITE, now=None, read=None) -> dict:
    """With config.LAKE_SPACE on: `lake_space` (the lake's file) on each lake spot with a picture, and site/satyear
    written whole. Off: nothing read, nothing written. Nothing here can stop a build. Returns the health entry."""
    if not config.LAKE_SPACE:
        return {"on": False}
    today = (now or pd.Timestamp.now(tz="Europe/London")).tz_convert("Europe/London").date()
    folder = config.STATE / LAKE_SPACE_DIR
    dest = site / LAKE_SPACE_SITE
    out = {"on": True, "places": 0, "pictures": 0}
    try:
        import lake_year   # scripts/, beside this file
        got = (read or lake_year.read_day)(today, folder)
        shutil.rmtree(dest, ignore_errors=True)
        spots, lakes = got.get("spots") or {}, got.get("lakes") or {}
        places = {}
        for r in results:
            wb = spots.get(r.get("id"))
            if r.get("kind") != "lake" or wb not in lakes:
                continue
            places.setdefault(wb, []).append(r)
        for wb, here in places.items():
            lake = lakes[wb]
            frames = [f for f in lake["frames"] if all((folder / "img" / Path(f[k]).name).is_file() for k in ("img", "thumb"))]
            if not frames:
                continue
            dest.mkdir(parents=True, exist_ok=True)
            for f in frames:
                for k in ("img", "thumb"):
                    shutil.copyfile(folder / "img" / Path(f[k]).name, dest / Path(f[k]).name)
            marks = {r["id"]: lake_year.marker(r["lon"], r["lat"], lake["frame"]) for r in here}
            doc = {"frames": frames, "passes_since": lake.get("passes_since"), "spots": marks}
            (dest / f"{wb}.json").write_text(json.dumps(doc, separators=(",", ":")))
            for r in here:
                r["lake_space"] = f"{LAKE_SPACE_SITE}/{wb}.json"
            out["places"] += len(here)
            out["pictures"] += len(frames)
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("lake year from space: %s", e)
        return out | {"error": str(e)[:300]}
    return out | {k: got.get(k) for k in ("day", "read", "stopped", "requests", "bytes")}


# The latest clear picture of each beach in place of its summer one (docs/BEACH-RECENT-2026-12.md), behind
# DIPCAST_BEACH_RECENT: scripts/beach_recent.py, once a UK day, its pictures in the state folder.
BEACH_RECENT_DIR = "beach_recent"


def attach_beach_recent(site: Path = SITE, now=None, read=None) -> dict:
    """With config.BEACH_RECENT on: newer pictures over the placed beach ones. Off: nothing read or written. Nothing here
    can stop a build. Returns the health entry."""
    if not config.BEACH_RECENT:
        return {"on": False}
    from dipcast import beach_pictures
    today = (now or pd.Timestamp.now(tz="Europe/London")).tz_convert("Europe/London").date()
    folder = config.STATE / BEACH_RECENT_DIR
    try:
        import beach_recent   # scripts/, beside this file
        got = (read or beach_recent.read_day)(today, folder)
        used = beach_pictures.use_recent(site, folder / "img", got.get("waters") or {})
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("recent beach pictures: %s", e)
        return {"on": True, "used": 0, "error": str(e)[:300]}
    return {"on": True, "used": used} | {k: got.get(k) for k in ("day", "read", "stopped", "requests", "bytes")}


WATER_TEMP_LOG = "water_temp_estimates.parquet"   # in the state directory; the state release carries it (site.yml)


def log_water_temp_estimates(results: list[dict], issued_at: pd.Timestamp, path: Path | None = None) -> int:
    """Append this build's estimates, with any sensor reading beside them, to the state log, so each one can be scored
    later against what the EA's sensors and samples measured (issue #492: saved before the observations arrive). One
    row a spot a build; only ever added to. Returns the rows added; nothing here can stop a build."""
    path = path or config.STATE / WATER_TEMP_LOG
    rows = []
    for r in results:
        e, w = r.get("water_temp_est"), r.get("water_temp")
        if not e:
            continue
        if (w or {}).get("close"):   # Windermere's outflow (lake_outflow.py): not at the place, so not in this log
            w = None
        rows.append({"issued_at": issued_at, "spot": r["id"], "kind": r.get("kind"), "date": e["date"], "route": e["route"],
                     "temp_c": e["temp_c"], "air_7d_c": e.get("air_7d_c"),
                     # the weather method (lake_weather, only with its switch on): its range, and the figure it replaced
                     **({"low_c": e["low_c"], "high_c": e["high_c"], "formula_temp_c": e["formula_temp_c"]} if "formula_temp_c" in e else {}),
                     "sensor_c": (w or {}).get("temp_c"), "sensor_at": (w or {}).get("observed_at"),
                     "sensor_km": (w or {}).get("river_km"), "sensor_dir": (w or {}).get("direction"),
                     # C1 (water_temp_c1, only with its switch on): the live figure beside the one shown
                     **({"c1_live_temp_c": e["c1"]["live_temp_c"], "c1_offset_c": e["c1"]["offset_c"]} if e.get("c1") else {})})
    if not rows:
        return 0
    new = pd.DataFrame(rows)
    try:
        old = pd.read_parquet(path) if path.is_file() else None
        df = pd.concat([old, new], ignore_index=True) if old is not None else new
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".parquet.tmp")
        df.to_parquet(tmp, index=False, compression="zstd")
        os.replace(tmp, path)
    except Exception as e:  # noqa: BLE001 - the log beside the forecast must never stop it
        log.warning("water temperature log not written: %s", e)
        return 0
    return len(rows)


# What the offline copy (sw.js) stores, or decides what it stores: the files whose hash names its
# cache. A file here changes, and so does sw.js, so browsers install the new worker and fill a new
# cache from the server; nothing else (the forecast, a spot's page) changes the name. Directories
# count whole.
SHELL_SOURCES = [TEMPLATE, TEMPLATE.parent / "sw.js", TEMPLATE.parent / "levels.js", TEMPLATE.parent / "experience.js",
                 TEMPLATE.parent / "manifest.webmanifest", TEMPLATE.parent / "icons", TEMPLATE.parent / "vendor",
                 STATIC / "page.css", STATIC / "feedback.html", STATIC / "fonts",
                 TEMPLATE.parent / "anypoint.js"]
# The worker's build line, and the page's scripts, which get ?v=<stamp> so a page and its scripts
# always come from one build (sw.js explains). The page must keep these exact tags.
SW_BUILD = "const BUILD = 'dev';"
VERSIONED_SCRIPTS = ('<script src="experience.js"></script>', '<script src="levels.js"></script>',
                     '<script src="anypoint.js" defer></script>')


def shell_stamp() -> str:
    """Eight hex digits of a hash over the shell's source files, their paths and their bytes."""
    h = hashlib.sha256()
    for src in SHELL_SOURCES:
        for f in sorted(src.rglob("*")) if src.is_dir() else [src]:
            if f.is_file() and f.name != ".DS_Store":
                h.update(str(f.relative_to(ROOT)).encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()[:8]


def with_build(template: str, stamp: str) -> str:
    """The app page with its scripts asked for at ?v=<stamp>, as the worker stores them."""
    for tag in VERSIONED_SCRIPTS:
        if tag not in template:
            raise ValueError(f"index.html has lost {tag}, which the offline copy versions")
        template = template.replace(tag, tag.replace('.js"', f'.js?v={stamp}"'), 1)
    return template


# Swimmers' reviews (src/dipcast/reviews.py): the page's reviews.js is stored and versioned as the
# scripts above are.
SHELL_SOURCES.append(TEMPLATE.parent / "reviews.js")
VERSIONED_SCRIPTS += ('<script src="reviews.js"></script>',)
SHELL_SOURCES.append(TEMPLATE.parent / "visits.js")   # and the notes on a visit, which use it
VERSIONED_SCRIPTS += ('<script src="visits.js"></script>',)
SHELL_SOURCES.append(TEMPLATE.parent / "illness.js")   # and the reports of illness, which use it too
VERSIONED_SCRIPTS += ('<script src="illness.js"></script>',)
# Practical guides (src/dipcast/guides.py): guide.js draws a spot's guide, which the app reads from data/spot/<id>.json (write_app_data).
SHELL_SOURCES.append(TEMPLATE.parent / "guide.js")
VERSIONED_SCRIPTS += ('<script src="guide.js"></script>',)
# Plan a swim (plan/): its rules, plan.js, likewise. The places it starts from are data, fetched the
# first time one is typed (PLACES, below).
SHELL_SOURCES.append(TEMPLATE.parent / "plan.js")
VERSIONED_SCRIPTS += ('<script src="plan.js"></script>',)
# Ask SwimSignal on Plan a swim (ask.js): the question tile, shown only with DIPCAST_ASK_URL set (ask_config).
SHELL_SOURCES.append(TEMPLATE.parent / "ask.js")
VERSIONED_SCRIPTS += ('<script src="ask.js"></script>',)
# A plan's outing (plan/): outing.js, when, the spot and a backup side by side; it uses plan.js.
SHELL_SOURCES.append(TEMPLATE.parent / "outing.js")
VERSIONED_SCRIPTS += ('<script src="outing.js"></script>',)
# The day plan (dayplan.js): a few options with what is known at each, and the plan as a picture to send.
SHELL_SOURCES.append(TEMPLATE.parent / "dayplan.js")
VERSIONED_SCRIPTS += ('<script src="dayplan.js"></script>',)
# A spot on a date (spotdate.js): the calendar file and the alerts for a date, which the outing and the
# organisers' page share.
SHELL_SOURCES.append(TEMPLATE.parent / "spotdate.js")
VERSIONED_SCRIPTS += ('<script src="spotdate.js"></script>',)
# Since you last looked: since.js, what changed at a saved spot since this browser last showed it.
SHELL_SOURCES.append(TEMPLATE.parent / "since.js")
VERSIONED_SCRIPTS += ('<script src="since.js"></script>',)
# What would change a plan's outing (outingwatch.js), and what has since it was planned: uses since.js.
SHELL_SOURCES.append(TEMPLATE.parent / "outingwatch.js")
VERSIONED_SCRIPTS += ('<script src="outingwatch.js"></script>',)
# Find a window on Saved (findwindow.js): each saved spot's Low days in the next five, as ranges.
SHELL_SOURCES.append(TEMPLATE.parent / "findwindow.js")
VERSIONED_SCRIPTS += ('<script src="findwindow.js"></script>',)
# Named lists of saved spots, and the links that share a list or a plan (saved/): lists.js, likewise.
SHELL_SOURCES.append(TEMPLATE.parent / "lists.js")
VERSIONED_SCRIPTS += ('<script src="lists.js"></script>',)
# What the level rests on: evidence.js draws a spot's evidence, with its ages and sources, from spots.json.
SHELL_SOURCES.append(TEMPLATE.parent / "evidence.js")
VERSIONED_SCRIPTS += ('<script src="evidence.js"></script>',)
# How the forecast has done here: spotscores.js draws it from data/spot_scores.json (src/dipcast/spot_scores.py).
SHELL_SOURCES.append(TEMPLATE.parent / "spotscores.js")
VERSIONED_SCRIPTS += ('<script src="spotscores.js"></script>',)
# Past spills upstream by month: seasonal.js draws d.seasonal (src/dipcast/seasonal.py, from data/raw/seasonal_spills.json).
SHELL_SOURCES.append(TEMPLATE.parent / "seasonal.js")
VERSIONED_SCRIPTS += ('<script src="seasonal.js"></script>',)
# Today's EA advice: eatoday.js, the fold that loads the EA's own panel in the reader's browser (no build request).
SHELL_SOURCES.append(TEMPLATE.parent / "eatoday.js")
VERSIONED_SCRIPTS += ('<script src="eatoday.js"></script>',)
# The swim journal (journal.js): kept on the device, so its script is stored and versioned as the rest.
SHELL_SOURCES.append(TEMPLATE.parent / "journal.js")
VERSIONED_SCRIPTS += ('<script src="journal.js"></script>',)
# The swim passport (passport.js): from the journal, on the device only; stored and versioned as the rest.
SHELL_SOURCES.append(TEMPLATE.parent / "passport.js")
VERSIONED_SCRIPTS += ('<script src="passport.js"></script>',)
# Lab results an organisation sent (src/dipcast/samples.py, samples/README.md): measured.js draws a spot's,
# which the app reads from data/spot/<id>.json as it does the guide (DETAIL_FIELDS).
SHELL_SOURCES.append(TEMPLATE.parent / "measured.js")
VERSIONED_SCRIPTS += ('<script src="measured.js"></script>',)
# The evidence timeline (timeline.js): a spot's dated measurements, reports and forecast in one list, from files the
# site already has, fetched when its fold is opened.
SHELL_SOURCES.append(TEMPLATE.parent / "timeline.js")
VERSIONED_SCRIPTS += ('<script src="timeline.js"></script>',)
# A plan's outing kept for offline use (outingpack.js): the plan's page, its spots' pages and files, and the
# offline copy's own files, in a cache of their own that sw.js answers from and a new build leaves alone.
SHELL_SOURCES.append(TEMPLATE.parent / "outingpack.js")
VERSIONED_SCRIPTS += ('<script src="outingpack.js"></script>',)
# The arrival guide (prototype, ?arrive=1 only, docs/ARRIVAL-GUIDE-2026-10.md): added by index.html when asked, as
# replay.js is, at levels.js's ?v=<stamp> (mountArrival).
SHELL_SOURCES.append(TEMPLATE.parent / "arrive.js")
# The catchment replay (prototype, ?replay=1 only, src/dipcast/replay.py): index.html adds replay.js itself
# when asked, so it has no tag; it asks at levels.js's ?v=<stamp> (mountReplay), and the offline copy
# stores it with the other scripts.
SHELL_SOURCES.append(TEMPLATE.parent / "replay.js")
# The evidence map (prototype, ?evidence=1 only, docs/EVIDENCE-MAP-2026-10.md): index.html adds evmap.js itself
# when asked, as it does replay.js, at levels.js's ?v=<stamp> (mountEvMap); the offline copy stores it (sw.js SHELL).
SHELL_SOURCES.append(TEMPLATE.parent / "evmap.js")
# The spill map (docs/PLUME-MAP-2026-10.md): index.html adds plume.js itself when the map's place on a spot's page
# comes near the screen, at levels.js's ?v=<stamp> (mountPlume); the offline copy stores it (sw.js SHELL).
SHELL_SOURCES.append(TEMPLATE.parent / "plume.js")


def copy_app_files(site: Path, stamp: str | None = None) -> None:
    """The web-app manifest and icons beside index.html: Add to Home Screen then gives an
    icon, a name and a full-screen window. The offline copy, sw.js, gets the build's stamp."""
    stamp = stamp or shell_stamp()
    shutil.copy(TEMPLATE.parent / "manifest.webmanifest", site / "manifest.webmanifest")
    sw = (TEMPLATE.parent / "sw.js").read_text()
    if sw.count(SW_BUILD) != 1:
        raise ValueError(f"sw.js has lost its line {SW_BUILD!r}, which the build stamps")
    if sw.count(SW_PAGE_FILES) != 1:
        raise ValueError(f"sw.js has lost its line {SW_PAGE_FILES!r}, which the build fills")
    if redesign_on():
        sw = sw.replace(SW_PAGE_FILES, f"const PAGE_FILES = {json.dumps(page_files())};")
    (site / "sw.js").write_text(sw.replace(SW_BUILD, f"const BUILD = '{stamp}';"))   # the offline copy; see the file
    shutil.copy(TEMPLATE.parent / "experience.js", site / "experience.js")
    shutil.copy(TEMPLATE.parent / "reviews.js", site / "reviews.js")   # swimmers' reviews (src/dipcast/reviews.py)
    shutil.copy(TEMPLATE.parent / "visits.css", site / "visits.css")   # their look on a bathing water's page
    shutil.copy(TEMPLATE.parent / "visits.js", site / "visits.js")   # quick notes on a visit, beside them
    shutil.copy(TEMPLATE.parent / "illness.js", site / "illness.js")   # reports of illness after a swim, as counts
    shutil.copy(TEMPLATE.parent / "guide.js", site / "guide.js")   # practical guides (src/dipcast/guides.py)
    shutil.copy(TEMPLATE.parent / "levels.js", site / "levels.js")   # the level rules, which the page loads
    shutil.copy(TEMPLATE.parent / "anypoint.js", site / "anypoint.js")   # a forecast for any point clicked on the map
    shutil.copy(TEMPLATE.parent / "plan.js", site / "plan.js")   # Plan a swim
    shutil.copy(TEMPLATE.parent / "ask.js", site / "ask.js")   # Ask SwimSignal, on Plan a swim when on
    shutil.copy(TEMPLATE.parent / "outing.js", site / "outing.js")   # a plan's outing and its backup
    shutil.copy(TEMPLATE.parent / "dayplan.js", site / "dayplan.js")   # the day plan: options, and the plan as a picture
    shutil.copy(TEMPLATE.parent / "spotdate.js", site / "spotdate.js")   # the calendar file and alerts for a date
    shutil.copy(TEMPLATE.parent / "since.js", site / "since.js")   # what changed since you last looked
    shutil.copy(TEMPLATE.parent / "outingwatch.js", site / "outingwatch.js")   # what would change a plan's outing
    shutil.copy(TEMPLATE.parent / "findwindow.js", site / "findwindow.js")   # Find a window on Saved
    shutil.copy(TEMPLATE.parent / "lists.js", site / "lists.js")   # named lists of saved spots
    shutil.copy(TEMPLATE.parent / "evidence.js", site / "evidence.js")   # what the level rests on
    shutil.copy(TEMPLATE.parent / "spotscores.js", site / "spotscores.js")   # how the forecast has done here
    shutil.copy(TEMPLATE.parent / "reliability.js", site / "reliability.js")   # for the redesign's "How reliable is this forecast?"
    shutil.copy(TEMPLATE.parent / "seasonal.js", site / "seasonal.js")   # past spills upstream by month
    shutil.copy(TEMPLATE.parent / "eatoday.js", site / "eatoday.js")   # today's EA advice, the EA's own panel
    shutil.copy(TEMPLATE.parent / "journal.js", site / "journal.js")   # the swim journal, on the device only
    shutil.copy(TEMPLATE.parent / "passport.js", site / "passport.js")   # the swim passport, from the journal
    shutil.copy(TEMPLATE.parent / "measured.js", site / "measured.js")   # lab results an organisation sent (samples/)
    shutil.copy(TEMPLATE.parent / "timeline.js", site / "timeline.js")   # the evidence timeline, newest first
    shutil.copy(TEMPLATE.parent / "outingpack.js", site / "outingpack.js")   # a plan's outing kept for offline use
    shutil.copy(TEMPLATE.parent / "arrive.js", site / "arrive.js")   # the arrival guide, ?arrive=1 only
    shutil.copy(TEMPLATE.parent / "replay.js", site / "replay.js")   # catchment replay, ?replay=1 only (src/dipcast/replay.py)
    shutil.copy(TEMPLATE.parent / "evmap.js", site / "evmap.js")   # evidence map, ?evidence=1 only (prototype)
    shutil.copy(TEMPLATE.parent / "plume.js", site / "plume.js")   # the spill map on a spot's page (src/dipcast/plume.py)
    shutil.copy(TEMPLATE.parent / "placesearch.js", site / "placesearch.js")   # the wider search, when Home finds nothing
    shutil.copytree(TEMPLATE.parent / "icons", site / "icons", dirs_exist_ok=True)
    # The map library, Leaflet, served from this site (vendor/leaflet/VERSION.txt) rather than a CDN.
    shutil.copytree(TEMPLATE.parent / "vendor", site / "vendor", dirs_exist_ok=True)


# The redesign preview (docs/DESIGN.md, "A redesign kept as a preview"): a second set of swimmer pages, published
# beside the live ones at preview/ so they can be judged on a phone. Marked noindex, in no sitemap, linked from no live
# page, and left alone by the offline copy (sw.js). It reads the data files the live pages read, loads levels.js and
# eatoday.js from the site's root so a level and an official notice read the same in both, and gets one file of its own
# from the build: each spot's opening photo, by guide.js's rule (dipcast.hero_photos), so a list of places can show a
# photo beside each without reading every spot's file.
PREVIEW = TEMPLATE.parent / "preview"
PREVIEW_FILES = ("index.html", "preview.css", "next.css", "waterline.css", "howtoday.css", "marks.css", "marks.js", "host.js", "model.js", "alerts.js", "map.js", "towns.json", "river.js", "yesterday.js", "howtoday.js", "rain.js", "fivedays.js", "wildlife.js", "hours.js", "hours.css", "lakewind.js", "lakewind.css", "space.js", "space.css", "journey.css", "journey.js", "returning.css", "returning.js", "swimwindow.js", "savedback.js",
                 "share.js", "keep.js", "share.css", "app.js")
PREVIEW_NOINDEX = '<meta name="robots" content="noindex, nofollow">'
# Where the redesign is the site, the offline copy stores what its pages ask for on a first visit (sw.js PAGE_FILES):
# every script, stylesheet and typeface preview/index.html names, by the same address, and the two other pages.
SW_PAGE_FILES = "const PAGE_FILES = [];"


def page_files() -> list[str]:
    named = re.findall(r'<(?:script src|link rel="stylesheet" href|link rel="preload" href)="([^"]+)"',
                       (PREVIEW / "index.html").read_text())
    return [f for f in named if not f.startswith("data/")] + ["plan/", "saved/", "preview/map.json", "preview/hero-photos.json"]


# Their sources name the offline copy's cache too, so a change to any of them installs a new worker.
SHELL_SOURCES += [PREVIEW] + [p for f in page_files() if (p := TEMPLATE.parent / f).is_file() and p.parent != PREVIEW
                              and p not in SHELL_SOURCES]
# The redesign as the site (docs/DESIGN.md, "The switch"): with DIPCAST_REDESIGN=1 the build writes the redesign's
# pages at the site's own addresses (/, spot/<id>/, plan/, saved/) and the app they replace at classic/. Unset, or
# anything else, and every page is as before: the app at the site's addresses, the redesign at preview/.
REDESIGN_ENV = "DIPCAST_REDESIGN"
# What the preview's own file says of where it is, which the build rewrites for each page it writes from it.
PREVIEW_BASE = '<base href="../">'
PREVIEW_HOME = '<html lang="en-GB" data-home="preview/"'
PREVIEW_BRAND = '<a class="brand" href="preview/">'
# The head a page of the site's own carries and the preview's file does not: the Home Screen app's manifest and icon.
REDESIGN_HEAD = ('<link rel="manifest" href="manifest.webmanifest">\n<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">\n'
                 '<meta name="mobile-web-app-capable" content="yes">\n<meta name="apple-mobile-web-app-capable" content="yes">\n'
                 '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
                 f'<meta name="apple-mobile-web-app-title" content="{BRAND}">')
REDESIGN_NOSCRIPT = ('<noscript><p class="noscript">This page needs JavaScript to read the forecast. <a href="spots.html">Every spot</a> '
                     'has a page of its own with its forecast, which works without it.</p></noscript>')


def redesign_on() -> bool:
    """Whether this build publishes the redesign as the site (REDESIGN_ENV is exactly "1")."""
    return os.environ.get(REDESIGN_ENV, "").strip() == "1"
# The live site's own rules, which the preview loads rather than copies: the levels and the official advice's words,
# and the saved lists and the plan (lists.js reads a stored list with experience.js).
PREVIEW_RULES = ("levels.js", "eatoday.js", "experience.js", "lists.js", "plan.js")


# "Choose where to swim" (docs/DESIGN.md): choose/, a map of every place with a swimmer's own limits. Nothing of it is
# written, and no page links to it, until the switch is on.
CHOOSE_ENV = "DIPCAST_CHOOSE_MAP"
CHOOSE = TEMPLATE.parent / "choose"
CHOOSE_FILES = ("choose.css", "rules.js", "map.js", "app.js")
SWIM_WINDOW_ENV = "DIPCAST_SWIM_WINDOW"   # "1": choose_map.cjs writes choose/hours.json (docs/DESIGN.md, "Swim hours")
SWIM_WINDOW_RULE = PREVIEW / "swimwindow.js"   # which hours fit a swimmer's limits, used while DIPCAST_SWIM_WINDOW is on
CHOOSE_TITLE = f"Choose where to swim · {BRAND}"
CHOOSE_DESCRIPTION = ("Pick an area and a day, set your own limits for wind, waves and rain, and see the nearest rivers, lakes and "
                      "beaches in the UK and Ireland with their forecast.")
CHOOSE_HEAD = re.compile(r'<title>.*?</title>\n<meta name="description"[^>]*>', re.DOTALL)


def choose_map_on() -> bool:
    """Whether this build publishes "Choose where to swim" (CHOOSE_ENV is exactly "1")."""
    return os.environ.get(CHOOSE_ENV, "").strip() == "1"


def write_choose_map(site: Path, token: str | None = None, root: str | None = None, actions: str | None = None) -> bool:
    """choose/: the page, its scripts and places.json, which scripts/choose_map.cjs makes in Node from the files this
    build has written, by Plan a swim's rules for places it never suggests. True if written. Off, there is no choose/.
    If the places cannot be made, the address opens the Map page: a map without those rules is never published, and a
    link to it is never dead. It must not stop the site publishing."""
    out = site / "choose"
    shutil.rmtree(out, ignore_errors=True)
    if not choose_map_on():
        return False
    out.mkdir(parents=True)
    try:
        run = subprocess.run(["node", str(ROOT / "scripts" / "choose_map.cjs"), str(site)], check=True, env={**os.environ, SWIM_WINDOW_ENV: os.environ.get(SWIM_WINDOW_ENV, "").strip()}, capture_output=True, text=True, timeout=120)
        log.info("choose/: %s", run.stdout.strip())
    except (OSError, subprocess.SubprocessError) as e:
        announce(f"Choose where to swim not written, so its address opens the Map: {(getattr(e, 'stderr', '') or str(e)).strip()[-300:]}")
        shutil.rmtree(out)
        out.mkdir()
        (out / "index.html").write_text(moved_page("../?view=map"))
        return False
    page, h = (CHOOSE / "index.html").read_text(), hashlib.sha256()
    sources = {**{name: CHOOSE / name for name in CHOOSE_FILES}, SWIM_WINDOW_RULE.name: SWIM_WINDOW_RULE}
    for name, source in sources.items():
        shutil.copy(source, out / name)
        h.update(source.read_bytes())
    for name in sources:   # one build's page never runs with another's script
        if f'"choose/{name}"' not in page:
            raise ValueError(f"choose/index.html has lost choose/{name}")
        page = page.replace(f'"choose/{name}"', f'"choose/{name}?v={h.hexdigest()[:8]}"')
    if not discover_on():
        page = page.replace('<a class="wide" href="discover/">Discover</a>', "")
    root = root or site_url()
    if not CHOOSE_HEAD.search(page) or '<meta name="robots" content="noindex">\n' not in page:
        raise ValueError("choose/index.html has lost its title, description or noindex mark, which the build rewrites")
    page = page.replace('<meta name="robots" content="noindex">\n', "", 1)
    page = CHOOSE_HEAD.sub(lambda _: page_meta(CHOOSE_TITLE, CHOOSE_DESCRIPTION, f"{root}choose/", root), page, count=1)
    (out / "index.html").write_text(with_actions(with_counter(page, token), "index.html", actions))
    return True


# The Water Field Guide (field-guide/): a front page and three drawings the reader can change, from guides/field-guide/.
# Static: no data from the build and no request. docs/DESIGN.md.
FIELD_GUIDE_ENV = "DIPCAST_FIELD_GUIDE"
FIELD_GUIDE = ROOT / "guides" / "field-guide"
FIELD_GUIDE_PAGES = ("index", "rivers", "overflows", "lakes")   # the body files; each names its own folder and script
FIELD_GUIDE_FILES = ("guide.css", "models.js", "guide.js", "rivers.js", "overflows.js", "lakes.js")
FIELD_GUIDE_META = re.compile(r"^<!--\n(.*?)-->\n(.*)$", re.DOTALL)


def write_field_guide(site: Path, token: str | None = None, root: str | None = None) -> list[str]:
    """field-guide/ and its pages, with the site's header, foot and phone bar. Returns their addresses, relative to
    the site's root, for the sitemap. Off (FIELD_GUIDE_ENV is not exactly "1"), there is no field-guide/."""
    out = site / "field-guide"
    shutil.rmtree(out, ignore_errors=True)
    if os.environ.get(FIELD_GUIDE_ENV, "").strip() != "1":
        return []
    root = root or site_url()
    pages = []
    for name in FIELD_GUIDE_PAGES:
        meta, body = FIELD_GUIDE_META.match((FIELD_GUIDE / f"{name}.html").read_text()).groups()
        m = dict(line.split(": ", 1) for line in meta.strip().splitlines())
        pages.append((m, body.strip()))
    shutil.copytree(FIELD_GUIDE / "covers", out / "covers")
    stamp = hashlib.sha256()
    for f in FIELD_GUIDE_FILES:
        shutil.copy(FIELD_GUIDE / f, out / f)
        stamp.update((FIELD_GUIDE / f).read_bytes())
    v = f"?v={stamp.hexdigest()[:8]}"   # one build's page never runs with another's script
    others = [(m["slug"], m["heading"], m["teaser"]) for m, _ in pages if "slug" in m]
    urls = []
    for m, body in pages:
        slug = m.get("slug")
        folder = f"field-guide/{slug}/" if slug else "field-guide/"
        r, up = "../../" if slug else "../", "../" if slug else ""
        crumb = ('<a class="crumb" href="../"><svg viewBox="0 0 8 12" aria-hidden="true"><path d="M6.5 1 1.5 6l5 5"/></svg>'
                 'The Water Field Guide</a>\n') if slug else ""
        more = ('<section class="part"><h2>More in the Field Guide</h2><ul class="next">'
                + "".join(f'<li><a href="../{s}/">{h}</a><span>{t}</span></li>' for s, h, t in others if s != slug)
                + "</ul></section>\n") if slug else ""
        scripts = "".join(f'<script src="{up}{f}{v}"></script>\n' for f in ("models.js", "guide.js", m["script"])) if "script" in m else ""
        head = page_meta(f'{m["title"]} · {BRAND}', m["desc"], root + folder, root)
        page = (
            '<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'{head}\n<meta name="theme-color" content="#edf4f3">\n'
            f'<link rel="icon" href="{r}icons/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{r}icons/apple-touch-icon.png">\n'
            f'<link rel="stylesheet" href="{r}page.css">\n<link rel="stylesheet" href="{up}guide.css{v}">\n'
            f'<link rel="preload" href="{r}fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
            '</head><body class="wide"><a class="skip" href="#main">Skip to content</a>\n<header class="top"></header>\n'
            f'<main class="doc wide g" id="main">\n{crumb}{body.replace("{site}", r)}\n{more}</main>\n'
            f'<footer class="site-foot w"><div class="rule"><p>{BRAND} is a free, non-commercial pollution risk forecast for river and lake swim spots in England, and some in Scotland as a trial, run by Ethan Buckley. A forecast, not a water test: check the signs at the water before you swim.</p>\n'
            f'<p>{foot_links(r)}</p></div></footer>\n{scripts}</body></html>\n')
        (out / (slug or "")).mkdir(exist_ok=True)
        (out / (slug or "") / "index.html").write_text(with_counter(with_phone_nav(page, r), token))
        urls.append(folder)
    return urls


def preview_map(tiles: dict | None, template: str | None = None) -> dict:
    """preview/map.json: the live map's tiles for the preview's maps (preview/map.js). Their address and credit are
    the provider's the build chose (tile_config), or OpenStreetMap's; the colour filter is that provider's, or the
    one index.html carries, so the two maps are drawn in the same colours."""
    src = tiles or TILE_PROVIDERS["osm"]
    own = TILE_FILTER.search(template if template is not None else TEMPLATE.read_text())
    return {"url": src["url"], "credit": src["credit"], "filter": src.get("filter") or (own.group(0) if own else "")}


PREVIEW_TITLE = re.compile(r"<title>.*?</title>")
PREVIEW_APP = re.compile(r'<div id="app">.*?</div>\n(?=<p id="said")', re.DOTALL)
PREVIEW_NOSCRIPT = re.compile(r'<noscript><p class="noscript">.*?</p></noscript>\n?', re.DOTALL)
PREVIEW_MAIN = re.compile(r'<main id="main"[^>]*>')


def prerender_preview(site: Path, home: str = "preview/") -> dict:
    """The preview's opening and each place's page as its own script draws them, {"home": html, "spots": {id: html}},
    from the data this build has written (scripts/prerender_preview.js runs preview/app.js in Node, in UK time, as at
    the moment the forecast was issued). Without Node, or the data, {}: the pages keep their loading line, and the
    build says why."""
    if not (site / "data" / "spots-lite.json").exists():
        return {}
    try:
        run = subprocess.run(["node", str(ROOT / "scripts" / "prerender_preview.js"), str(site), "-", home], check=True,
                             capture_output=True, text=True, timeout=180, env={**os.environ, "TZ": "Europe/London"})
        return json.loads(run.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        log.warning("the preview's pages without their forecast in the HTML (%s)", getattr(e, "stderr", "") or e)
        return {}


# What the preview's built pages lack without scripts. Their overflows upstream and places nearby are in the HTML,
# so the live note's ending (NOSCRIPT) would be wrong here. The buttons that only a script answers are hidden.
PREVIEW_NOSCRIPT_END = "With JavaScript on, the page updates it and shows the other days, the map and your saved places."
PREVIEW_NOSCRIPT_STYLE = "<style>button,.picks{display:none!important}</style>"
# The opening without scripts: its search and its areas' lists are the script's, so both are hidden and the reader is
# sent to spots.html, whose links to every spot's page work without it (the Saved and Plan pages say the same).
PREVIEW_HOME_NOSCRIPT = ('<noscript><style>button,.ask,.daytabs,.home-body .block{display:none!important}</style>'
                         '<p class="notice">This page needs JavaScript to search for a place and to list an area\'s places. '
                         '<a href="spots.html">Every spot</a> has a page of its own with its forecast, which works without it.</p></noscript>')


def preview_built(shell: str, built: str | None, issued: pd.Timestamp | None, home: bool = False) -> str:
    """The preview's page with what its script would draw already in it (built), marked data-built so the script
    keeps it if the forecast cannot be read. A reader without scripts is told what they are seeing and when it was
    issued, as on the live pages (noscript_note) but for what this page lacks, in place of the line saying the page
    needs JavaScript. home: the opening, which without scripts can only point to the list of every spot.
    Unchanged without built."""
    if not built:
        return shell
    said = noscript_note(issued).replace(NOSCRIPT.split(". ", 1)[1], PREVIEW_NOSCRIPT_END)
    note = PREVIEW_HOME_NOSCRIPT if home else f'<noscript>{PREVIEW_NOSCRIPT_STYLE}<p class="notice">{escape(said)}</p></noscript>'
    built = PREVIEW_MAIN.sub(lambda m: m.group(0) + note, built, count=1)
    if not PREVIEW_APP.search(shell):
        raise ValueError('preview/index.html has lost <div id="app">, which the built page fills')
    return PREVIEW_NOSCRIPT.sub("", PREVIEW_APP.sub(lambda _: f'<div id="app" data-built>{built}</div>\n', shell, count=1), count=1)


PREVIEW_HEADING = "<h1>Where do you swim?</h1>"


def redesign_shell(shell: str, base: str, live: bool = False) -> str:
    """The preview's file for a page written somewhere else: its <base> back to the site's root from there, and,
    live, as one of the site's own pages: no word of a preview, nothing keeping search engines out, the Home
    Screen app's manifest and icon, and where its own pages are (data-home, which app.js reads) the root."""
    for mark in (PREVIEW_BASE, PREVIEW_HOME, PREVIEW_BRAND, PREVIEW_NOINDEX):
        if mark not in shell:
            raise ValueError(f"preview/index.html has lost {mark}, which the build rewrites for each page")
    shell = shell.replace(PREVIEW_BASE, f'<base href="{escape(base)}">', 1)
    if not live:
        return shell
    shell = shell.replace(PREVIEW_HOME, '<html lang="en-GB" data-home=""' + (' data-choose="1"' if choose_map_on() else "") + (' data-discover="1"' if discover_on() else "") + (' data-beach-compare="1"' if beach_compare_on() else ""), 1).replace(PREVIEW_BRAND, '<a class="brand" href="./">', 1)
    for note in (r"<!-- A redesign kept beside the live site.*?-->\n", r"<!-- Every address below is read against.*?-->\n"):
        shell = re.sub(note, "", shell, count=1, flags=re.DOTALL)   # what the preview's file says of being a preview
    shell = shell.replace(PREVIEW_NOINDEX + "\n", "", 1).replace("</title>", "</title>\n" + REDESIGN_HEAD, 1)
    shell = shell.replace(f"Where do you swim? · {BRAND} preview", HOME_TITLE, 1)
    return PREVIEW_NOSCRIPT.sub(REDESIGN_NOSCRIPT + "\n", shell, count=1)


def preview_place_page(shell: str, spot: dict, root: str, built: str | None = None, card: tuple[str, str] | None = None,
                       issued: pd.Timestamp | None = None, live: bool = False) -> str:
    """A place's own page in the redesign: the preview's page with the place's name, description, address and share
    card in its <head> (page_meta, as the app's spot page has them) and a <base> back to the site's root. built: the
    page as its script draws it. As a preview it is preview/spot/<id>/ and stays out of search engines. live: the
    site's own page for the place, spot/<id>/: search engines may index it, and it carries the app's page's
    structured data."""
    url = f"{root}spot/{spot['id']}/" if live else f"{root}preview/spot/{spot['id']}/"
    blurb = spot_description(spot)
    head = page_meta(spot_title(spot), blurb, url, root, image=card, **spot_share(spot))
    if live:
        head += "\n" + spot_structured_data(spot, root, blurb)
    shell = redesign_shell(shell, "../../" if live else "../../../", live)
    if not PREVIEW_TITLE.search(shell):
        raise ValueError("preview/index.html has lost its <title>, which a place's page replaces")
    return preview_built(PREVIEW_TITLE.sub(lambda _: head, shell, count=1), built, issued)


def write_preview(site: Path, results: list[dict], tiles: dict | None = None, root: str | None = None,
                  spot_cards: dict[str, str] | None = None, cards_v: str = "") -> int:
    """site/preview/: the redesign's files, copied as they are, with hero-photos.json and map.json. Then, unless the
    redesign is the site (redesign_on: write_redesign then writes its pages at the site's own addresses), its opening
    and a page for each place at preview/spot/<id>/, each with what its script would draw already in the HTML
    (prerender_preview) and, for a place, its own <head>. Returns how many spots have an opening photo. A page that
    has lost its noindex mark, or the live site's own rules, stops the build."""
    page = (PREVIEW / "index.html").read_text()
    if PREVIEW_NOINDEX not in page:
        raise ValueError("preview/index.html has lost its noindex mark: the preview must stay out of search engines")
    for name in PREVIEW_RULES:
        tag = f'<script src="{name}"></script>'
        if tag not in page:
            raise ValueError(f"preview/index.html has lost {tag}, the live site's own rules")
    redesign_shell(page, "../")   # every mark the build rewrites is there
    root = root or site_url()
    out = site / "preview"
    out.mkdir(parents=True, exist_ok=True)
    for name in PREVIEW_FILES:
        shutil.copy(PREVIEW / name, out / name)
    shutil.copytree(PREVIEW / "lakes", out / "lakes", dirs_exist_ok=True)   # the lake map's shapes, read when it is opened
    photos = hero_photos.index(results)
    (out / "hero-photos.json").write_text(json.dumps(photos, separators=(",", ":")))
    from dipcast import satellite_tiles
    satellite_tiles.place(site)      # the pictures behind the maps; without them the street map alone
    sat = satellite_tiles.for_map(site)
    if not sat:
        announce("Satellite map: no pictures, so the maps show streets alone")
    (out / "map.json").write_text(json.dumps(preview_map(tiles) | ({"sat": sat} if sat else {}), separators=(",", ":")))
    shutil.rmtree(out / "spot", ignore_errors=True)   # a spot dropped from spots.csv loses its page
    if redesign_on():
        # The redesign has the site's addresses: an address under preview/ opens the same page there.
        (out / "index.html").write_text(PREVIEW_MOVED)
        return len(photos)
    built, issued = prerender_preview(site), built_issue_time(site)   # after hero-photos.json, which the built pages show
    (out / "index.html").write_text(preview_built(page, built.get("home"), issued, home=True))
    for r in results:
        if not SPOT_ID.fullmatch(str(r["id"])):
            continue   # as the live pages: no page of its own, it keeps ?spot=
        card = (f"cards/spot/{r['id']}.jpg?v={cards_v}", spot_cards[r["id"]]) if r["id"] in (spot_cards or {}) else None
        (out / "spot" / r["id"]).mkdir(parents=True, exist_ok=True)
        (out / "spot" / r["id"] / "index.html").write_text(
            preview_place_page(page, r, root, (built.get("spots") or {}).get(r["id"]), card, issued))
    return len(photos)


# preview/index.html once the redesign is the site: the address someone kept from the preview opens the same page
# at the site's own address ("?spot=<id>" is a place, anything else the opening with the same question).
PREVIEW_MOVED = ('<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n<meta name="robots" content="noindex">\n'
                 f'<title>{BRAND}</title>\n<script>(function () {{ var q = new URLSearchParams(location.search), id = q.get("spot"); q.delete("spot");\n'
                 '  var rest = q.toString(); location.replace("../" + (/^[A-Za-z0-9_-]+$/.test(id || "") ? "spot/" + id + "/" : "") + (rest ? "?" + rest : "") + location.hash); })();</script>\n'
                 f'</head>\n<body><p><a href="../">{BRAND}</a> has moved to the site\'s own address.</p></body>\n</html>\n')
CLASSIC_NOTE = ('<p class="classic-note" style="margin:0;padding:10px 16px;background:#fff6e8;border-bottom:1px solid #e5a53a;font:400 15px/1.4 system-ui,sans-serif;color:#1b2328">'
                f'This is the earlier version of {BRAND}, kept for what the new one does not have yet. <a href="./" style="color:#0f5a61;font-weight:600">Open the new {BRAND}</a></p>')
CLASSIC_BASE = re.compile(r'<base href="([^"]*)">')
# The earlier version is no longer published (8 December 2026, Ethan: "all twelve"). Its two remaining features, an
# outing kept for offline use and a plan sent as a picture, went with it; the foot's sentence about them was on every
# page. An address under classic/ that someone kept opens the same page at the site's own address.
CLASSIC_MOVED = ('<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n<meta name="robots" content="noindex">\n'
                 f'<title>{BRAND}</title>\n<script>location.replace(location.pathname.replace(/\\/classic(\\/|$)/, "/") + location.search + location.hash);</script>\n'
                 f'</head>\n<body><p><a href="/">{BRAND}</a> has one version now.</p></body>\n</html>\n')


# Pages folded into others on 8 December 2026 (Ethan: "all twelve"): the organisers' worked example into For
# organisations, the data feed into Data files, the research catalogue into Research and data. A link kept to one
# opens the page that holds it now.
MOVED = {"demo.html": "clubs.html", "data-feed.html": "data.html", "research-catalogue.html": "research.html"}


def moved_page(to: str) -> str:
    """A page whose only job is to open `to`, a page beside it, at once, with a link for a reader without scripts."""
    return ('<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n<meta name="robots" content="noindex">\n'
            f'<link rel="canonical" href="{to}">\n<meta http-equiv="refresh" content="0; url={to}">\n<title>{BRAND}</title>\n'
            f'<script>location.replace("{to}" + location.hash);</script>\n'
            f'</head>\n<body><p>This page is now part of <a href="{to}">another page</a>.</p></body>\n</html>\n')


def write_moved(site: Path) -> None:
    for old, new in MOVED.items():
        (site / old).write_text(moved_page(new))


def write_classic_moved(site: Path, ids: list[str]) -> None:
    """classic/ as pages that send a reader to the same page at the site's own address: its opening, Plan a swim,
    Saved and each place's page, in place of the earlier version written there."""
    shutil.rmtree(site / "classic", ignore_errors=True)
    for rel in ["", "plan", "saved", *(f"spot/{i}" for i in ids)]:
        (site / "classic" / rel).mkdir(parents=True, exist_ok=True)
        (site / "classic" / rel / "index.html").write_text(CLASSIC_MOVED)


def classic_page(page: str) -> str:
    """One of the app's pages as it is published under classic/, while the redesign has the site's addresses: its
    <base> one folder further from the site's root; data-home, from which the app makes its own pages' addresses
    (index.html, ROOT); its links to its own home, Plan a swim and Saved under classic/; out of search engines, whose
    page for each address is now the redesign's (its canonical link already names it); and a line at the top saying
    what it is, with the way to the new site."""
    if not CLASSIC_BASE.search(page) or '<html lang="en">' not in page or "<body" not in page:
        raise ValueError("an app page has no <base>, <html lang> or <body>, which classic_page rewrites")
    page = CLASSIC_BASE.sub(lambda m: f'<base href="../{m.group(1)[2:] if m.group(1).startswith("./") else m.group(1)}">', page, count=1)
    page = page.replace('<html lang="en">', '<html lang="en" data-home="classic/">', 1)
    if '<meta name="robots" content="noindex">' not in page:
        page = page.replace("<link rel=\"canonical\"", '<meta name="robots" content="noindex">\n<link rel="canonical"', 1)
    for a in ("./", "plan/", "saved/"):
        page = page.replace(f'href="{a}"', f'href="classic/{"" if a == "./" else a}"')
    return re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + CLASSIC_NOTE, page, count=1)


# The redesign's first large paint is a picture its stylesheet names (the opening's sky) or its built page holds (a
# place's photo), so the browser asked for it only after the stylesheet, alongside 30 scripts. Measured 1 Dec 2026 on a
# throttled phone (4x CPU, 150 ms, 1.6 Mbit/s): home LCP 2.84 s on the sky, a place with a photo 3.19 s on the photo,
# whose text painted at 1.04 s. Each page's head now asks for its picture first, as the app's spot page does
# (with_hero_first). Since Waterline (21 December 2026) the opening's first picture is a place's photo, not the drawn
# sky, so both ask for the first photo in what was built, at the sizes its <img> names.
PREVIEW_CSS_LINK = re.compile(r'<link rel="stylesheet" href="preview/preview\.css[^"]*">')
FIRST_PHOTO = re.compile(r'(?:<figure class="(?:w-fig|hero)"><img|<img class="w-ph") src="(guides/photos/[a-z0-9][a-z0-9-]{0,78}\.jpe?g)"'
                         r'(?: srcset="([^"<>]+)" sizes="([^"<>]+)")?')


# The opening is also the page that ?view=plan, map and saved arrive at, hiding it (PVEarly, preview/index.html): there
# its photos are not asked for (31 December 2026). A static link cannot read the address, so a line of script adds it,
# and on those views hides the built opening before its body is read, so its lazy pictures are never laid out.
HOME_ONLY = ('<script>if (/[?&]view=(plan|map|saved)\\b/.test(location.search)) document.documentElement.classList.add(\'pv-opening\'); '
             "else document.head.insertAdjacentHTML('beforeend', '{}');</script>")


def with_first_picture(page: str, home: bool = False) -> str:
    """A redesign page whose head asks for its first large picture before anything else it loads: the first place's
    photo on the opening (home), or the photo a built place page opens with. Unchanged where there is neither."""
    first = FIRST_PHOTO.search(page)
    if not first:
        return page
    src, srcset, sizes = first.groups()
    ask = (f'<link rel="preload" href="{src}" as="image"' + (f' imagesrcset="{srcset}" imagesizes="{sizes}"' if srcset else "")
           + ' fetchpriority="high">')
    if home:
        ask = HOME_ONLY.format(ask)
    if len(PREVIEW_CSS_LINK.findall(page)) != 1:
        raise ValueError("preview/index.html should link preview/preview.css once, before which its picture is asked for")
    return PREVIEW_CSS_LINK.sub(lambda m: ask + "\n" + m.group(0), page, count=1)


def write_redesign(site: Path, results: list[dict], root: str, spot_cards: dict[str, str] | None = None, cards_v: str = "",
                   token: str | None = None, feeds: bool = False, actions: str | None = None) -> int:
    """The redesign as the site (redesign_on): its opening at index.html, a page for each place at spot/<id>/, and
    its Plan a swim and Saved at plan/ and saved/, the app's own addresses, each with the app's page's <head> and
    the page-view counter, and the opening and the places with what the script would draw already in the HTML.
    Called after the app's pages are written (under classic/) and after spot/ is cleared. Returns the place pages.
    actions: the action counter's address (actions_url), put in every page's head as the earlier app's was, for
    preview/app.js's countAction (from 8 December 2026: the redesign went live without it on 24 November)."""
    page = with_actions((PREVIEW / "index.html").read_text(), "index.html", actions)
    built, issued = prerender_preview(site, home=""), built_issue_time(site)
    head = page_meta(HOME_TITLE, DESCRIPTION, root, root, share_title=HOME_SHARE_TITLE, share_description=HOME_SHARE_WORDS, feed=("feed.xml", f"{BRAND} · every spot") if feeds else None)
    home = PREVIEW_TITLE.sub(lambda _: head, redesign_shell(page, "./", live=True), count=1)
    (site / "index.html").write_text(with_counter(with_first_picture(preview_built(home, built.get("home"), issued, home=True), home=True), token))
    for folder, title, heading, blurb, noindex in (("plan", PLAN_TITLE, "Plan a swim", PLAN_DESCRIPTION, False),
                                                   ("saved", SAVED_TITLE, "Saved places", SAVED_DESCRIPTION, True)):
        head = page_meta(title, blurb, f"{root}{folder}/", root, noindex=noindex)
        (site / folder).mkdir(exist_ok=True)
        shell = redesign_shell(page, "../", live=True)
        if PREVIEW_HEADING not in shell:
            raise ValueError(f"preview/index.html has lost {PREVIEW_HEADING}, which the build rewrites for Plan and Saved")
        shell = shell.replace(PREVIEW_HEADING, f"<h1>{heading}</h1>", 1)   # not Home's question while the scripts load
        (site / folder / "index.html").write_text(with_counter(PREVIEW_TITLE.sub(lambda _: head, shell, count=1), token))
    n = 0
    for r in results:
        if not SPOT_ID.fullmatch(str(r["id"])):
            continue
        card = (f"cards/spot/{r['id']}.jpg?v={cards_v}", spot_cards[r["id"]]) if r["id"] in (spot_cards or {}) else None
        (site / "spot" / r["id"]).mkdir(parents=True, exist_ok=True)
        (site / "spot" / r["id"] / "index.html").write_text(with_counter(with_first_picture(
            preview_place_page(page, r, root, (built.get("spots") or {}).get(r["id"]), card, issued, live=True)), token))
        n += 1
    return n


def site_url() -> str:
    """The published address, for canonical links, share previews and the sitemap. A custom
    domain sets DIPCAST_SITE_URL; otherwise it is this repository's GitHub Pages address, so a
    fork or a renamed repository gets its own."""
    url = os.environ.get(SITE_URL_ENV, "").strip()
    if url and not re.match(r"https?://[^/\s]+", url):   # "swimsignal.co.uk" would make every preview link relative
        log.warning("%s=%r is not an http(s) address; using the Pages address", SITE_URL_ENV, url)
        url = ""
    if not url:
        owner, _, repo = os.environ.get("GITHUB_REPOSITORY", "ethanbuckley/swimsignal").partition("/")
        # A repository named <owner>.github.io is that account's own site, served at the root.
        home = f"{owner.lower()}.github.io"
        url = f"https://{home}/" if repo.lower() == home else f"https://{home}/{repo}/"
    return url.rstrip("/") + "/"


def page_meta(title: str, description: str, url: str, root: str, base: str | None = None, noindex: bool = False,
              image: tuple[str, str] | None = None, feed: tuple[str, str] | None = None,
              share_title: str | None = None, share_description: str | None = None) -> str:
    """The <head> block index.html marks with page-meta. Messaging apps and search engines need
    absolute addresses for the page and its preview image. Every page gets a relative <base> at
    the site root ("./" on the home page, "../../" in spot/<id>/). The page moves between the list
    and spots with pushState, and without a <base> every relative link would then resolve inside
    spot/<id>/; a <base> is resolved once, as the page loads. Relative, so the pages work at any
    address (a custom domain serves the site at / rather than /dipcast/). image: a picture of the page's
    own and its description, (path from the site root, alt), in place of the shared icons/share.jpg. share_title:
    the title a shared link shows, where it differs from the browser's; share_description: likewise the words under it,
    one short line where the description is a paragraph. feed: the
    page's Atom feed, (path from the site root, title), so a feed reader given the page finds it."""
    src, alt = image or ("icons/share.jpg", f"{BRAND}: your wild swimming companion")
    return "\n".join([
        *([f'<base href="{escape(base)}">'] if base else []),
        f"<title>{escape(title)}</title>",
        f'<meta name="description" content="{escape(description)}">',
        *(['<meta name="robots" content="noindex">'] if noindex else []),
        f'<link rel="canonical" href="{escape(url)}">',
        *([f'<link rel="alternate" type="application/atom+xml" title="{escape(feed[1])}" href="{escape(root + feed[0])}">'] if feed else []),
        '<meta property="og:type" content="website">',
        f'<meta property="og:site_name" content="{escape(BRAND)}">',
        f'<meta property="og:title" content="{escape(share_title or title)}">',
        f'<meta property="og:description" content="{escape(share_description or description)}">',
        f'<meta property="og:url" content="{escape(url)}">',
        f'<meta property="og:image" content="{escape(root + src)}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{escape(alt)}">',
        '<meta name="twitter:card" content="summary_large_image">',
    ])


PAGE_TITLE = re.compile(r"<title>(.*?)</title>")
PAGE_DESCRIPTION = re.compile(r'<meta name="description" content="([^"]*)">\n?')


# One header and one phone bar for every page (1 December 2026): the redesign's (preview/app.js NAV, SITE_MORE) and the
# prose pages' were two sets with different heights, labels and items. These are the one set;
# tests/test_site_nav.py holds app.js to them. Links are relative to the built site root, or start with r on a page
# that has no <base> at the root (404.html). From 960 px the header carries SITE_LINKS; below it the header is the
# mark alone and the bar at the foot carries Today, Map, Plan, Saved and About.
# Cut on 8 December 2026 (Ethan: "a lot of menu clutter and drop down clutter"): the header lost Accuracy and For
# organisations, and the bar's More menu, a popover of four pages, became one link to About, whose opening links
# Accuracy, For organisations and Feedback. ABOUT_PAGES are the pages reached that way: on one of them the bar's About
# is marked, since below 960 px nothing else says where the reader is.
# Since 25 December 2026 the bar has the four places alone, and About stands in the header on every width, as on the
# site's own pages (DESIGN.md, "One bar, one Save, one blue for rain").
# Since 20 December 2026 the same four as the site's own pages (preview/app.js NX_NAV, "The next look" in DESIGN.md):
# Home, Plan, Map and Saved, in that order, then About.
SITE_LINKS = (("index.html", "Home"), ("plan/", "Plan"), ("index.html?map=1", "Map"), ("saved/", "Saved"), ("about.html", "About"))
ABOUT_PAGES = ("about.html", "verification.html", "clubs.html", "feedback.html")


# Discover (discover_page.py), only while its switch is on: in the header and the phone's bar. About is in the header
# at every width and in every page's foot.
DISCOVER_ENV = "DIPCAST_DISCOVER"
DISCOVER_LINK = ("discover/", "Discover")
DISCOVER_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5Z"/></svg>'


def beach_compare_on() -> bool:
    """DIPCAST_BEACH_COMPARE=1: saved beaches side by side on Saved, and the day's wind in Plan's beaches (app.js)."""
    return os.environ.get("DIPCAST_BEACH_COMPARE", "").strip() == "1"


def discover_on() -> bool:
    return os.environ.get(DISCOVER_ENV, "").strip() == "1"


def discover_guide_pages() -> list[str]:
    from dipcast import discover_collections
    return [f"guide/{s}/" for s in discover_collections.SLUGS]


def write_discover(site: Path, guides: list[tuple[str, str]], token: str | None = None, root: str | None = None) -> bool:
    """discover/index.html. True if written. Off, there is no discover/; a failure says why and the build goes on."""
    from dipcast import discover_collections, discover_page
    out = site / discover_page.FOLDER
    shutil.rmtree(out, ignore_errors=True)
    if not discover_on():
        return False
    try:
        root = root or site_url()
        rows, credits = discover_page.finder_rows(site)
        cards = discover_page.guide_cards(site, guides)
        cards += discover_collections.write(site, MARK, root, lambda html: with_counter(with_phone_nav(html, "../../"), token))
        head = page_meta(f"Discover · {BRAND}", "Find river, lake and sea swimming places near you, read the guides and learn how the water works.", f"{root}discover/", root)
        page = (
            '<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'{head}\n<meta name="theme-color" content="#edf4f3">\n'
            '<link rel="icon" href="../icons/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="../icons/apple-touch-icon.png">\n'
            '<link rel="stylesheet" href="../page.css">\n'
            '<link rel="preload" href="../fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
            f'<style>{discover_page.CSS}</style>\n'
            '</head><body class="wide"><a class="skip" href="#main">Skip to content</a>\n<header class="top"><nav><a aria-current="page" href="../discover/">Discover</a></nav></header>\n'
            f'<main class="doc wide dv" id="main">\n{discover_page.body(site, cards, rows)}\n</main>\n{discover_page.SCRIPT if rows else ""}\n'
            f'<footer class="site-foot w"><div class="rule"><p>{BRAND} is a free, non-commercial pollution risk forecast for river and lake swim spots in England, and some in Scotland as a trial, run by Ethan Buckley. A forecast, not a water test: check the signs at the water before you swim.</p>\n'
            f'<p>{foot_links("../")}</p></div></footer></body></html>\n')
        out.mkdir(parents=True, exist_ok=True)   # the finder's pictures are there already
        (out / "index.html").write_text(with_counter(with_phone_nav(page, "../"), token))
        if rows:
            discover_page.write_finder(site, rows, credits)
        return True
    except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
        announce(f"Discover page not written: {e}")
        shutil.rmtree(out, ignore_errors=True)
        return False


# "When will my water warm up?" (warmup_page.py), only while its switch is on.
WARMUP_ENV = "DIPCAST_WARMUP"


def warmup_on() -> bool:
    return os.environ.get(WARMUP_ENV, "").strip() == "1"


def write_warmup(site: Path, results: list[dict], token: str | None = None, root: str | None = None) -> list[str]:
    """warm-up/index.html; its address for the sitemap. Off, there is no warm-up/; a failure says why and the build goes on."""
    from dipcast import warmup_page
    out = site / warmup_page.FOLDER
    shutil.rmtree(out, ignore_errors=True)
    if not warmup_on():
        return []
    try:
        root = root or site_url()
        head = page_meta(f"{warmup_page.TITLE} · {BRAND}", warmup_page.DESCRIPTION, f"{root}{warmup_page.FOLDER}/", root)
        data = json.loads(warmup_page.DATA.read_text())
        page = (
            '<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'{head}\n<meta name="theme-color" content="#edf4f3">\n'
            '<link rel="icon" href="../icons/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="../icons/apple-touch-icon.png">\n'
            '<link rel="stylesheet" href="../page.css">\n'
            '<link rel="preload" href="../fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
            f'<style>{warmup_page.CSS}</style>\n'
            '</head><body class="wide"><a class="skip" href="#main">Skip to content</a>\n<header class="top"><nav></nav></header>\n'
            f'<main class="doc wu" id="main">\n{warmup_page.body(results, data)}\n</main>\n'
            f'<footer class="site-foot w"><div class="rule"><p>{foot_links("../")}</p></div></footer></body></html>\n')
        out.mkdir(parents=True)
        (out / "index.html").write_text(with_counter(with_phone_nav(page, "../"), token))
        return [f"{warmup_page.FOLDER}/"]
    except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
        announce(f"Warm-up page not written: {e}")
        shutil.rmtree(out, ignore_errors=True)
        return []


# The number on the Saved tab of a page's own bar, as the app's bar shows it (preview/app.js, savedCount): the saved places
# and the saved beaches kept in this browser. Nothing is sent. Drawn again after a press, for a beach page's Save button.
SAVED_COUNT = (
    "<script>(() => { const a = document.querySelector('.phone-nav a[aria-label^=\"Saved\"]'); if (!a) return;"
    " const list = k => { try { const v = JSON.parse(localStorage.getItem(k) || '[]'); return Array.isArray(v) ? v : []; } catch (e) { return []; } };"
    " const show = () => { const n = new Set(list('dipcast.saved')).size + list('swimsignal.waters').length; let s = a.querySelector('.n');"
    " if (!s) { s = document.createElement('span'); s.className = 'n'; s.setAttribute('aria-hidden', 'true'); a.appendChild(s); }"
    " s.textContent = n; s.hidden = !n; a.setAttribute('aria-label', n ? `Saved: ${n} place${n === 1 ? '' : 's'}` : 'Saved places'); };"
    " addEventListener('storage', show); document.addEventListener('click', () => setTimeout(show, 0)); show(); })();</script>"
)


def phone_nav(r: str = "", current: str = "") -> str:
    """The phone's bar at the foot of a page: Home, Discover while its switch is on, Plan, Map and Saved, as the site's
    own pages have them (preview/app.js, NX_NAV). About is in the header (site_header)."""
    found = ' aria-current="page"' if current == DISCOVER_LINK[0] else ""
    return (
        '<nav class="phone-nav" aria-label="Main">'
        f'<a href="{r}index.html"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-4.5v-6h-5v6H5a1 1 0 0 1-1-1Z"/></svg>Home</a>'
        + (f'<a href="{r}discover/"{found}>{DISCOVER_ICON}Discover</a>' if discover_on() else "") +
        f'<a href="{r}plan/" aria-label="Plan a swim"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4m6-4v4"/></svg>Plan</a>'
        f'<a href="{r}index.html?map=1"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 5 6-2 6 2 6-2v16l-6 2-6-2-6 2Zm6-2v16m6-14v16"/></svg>Map</a>'
        f'<a href="{r}saved/" aria-label="Saved places"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4Z"/></svg>Saved</a></nav>'
    )


PHONE_NAV = phone_nav()


TOP_HEADER = re.compile(r'<header class="top">.*?</header>', re.S)
LINK_TAG = re.compile(r"<a\b[^>]*>")
CURRENT_HREF = re.compile(r'href="([^"]*)"')


def header_current(header: str, r: str = "") -> str:
    """The href, as SITE_LINKS writes it, of the link a page's own header marks as current: "about.html" for a page
    that wrote "/about" or "about.html". Empty where none is marked."""
    tag = next((t for t in LINK_TAG.findall(header) if 'aria-current="page"' in t), "")
    m = CURRENT_HREF.search(tag)
    href = m.group(1) if m else ""
    if r and href.startswith(r):
        href = href[len(r):]
    href = href.lstrip("/")
    return href if not href or href.endswith("/") or "." in href.rsplit("/", 1)[-1] else href + ".html"


def with_phone_nav(page: str, r: str = "", count: bool = True) -> str:
    """The page with the one header (site_header, in place of the header the page wrote, keeping the link it marked
    as current) and the phone's bar just before </body>. A page that asks for its sections to fold on a phone
    (SECTIONS_MARK on its <main>) gets the script that does it, after the bar."""
    m = TOP_HEADER.search(page)
    current = header_current(m.group(0), r) if m else ""
    if m:
        page = page[:m.start()] + site_header(r, current) + page[m.end():]
    folds = f'<script id="sections">{SECTIONS_JS.read_text()}</script>' if SECTIONS_MARK in page else ""
    return page.replace("</body>", phone_nav(r, current) + (SAVED_COUNT if count else "") + folds + "</body>", 1)


def with_share_meta(page: str, path: str, root: str) -> str:
    """A prose page with page_meta's block in place of its own <title> and description: its canonical
    link and its share preview (og: and twitter: tags, with the shared icons/share.jpg), in the page's own
    title and description, at root + path. Without them a link to the page in a post or a message showed
    whatever picture and words the app picked from the page."""
    head, sep, rest = page.partition("</head>")
    titles, descriptions = PAGE_TITLE.findall(head), PAGE_DESCRIPTION.findall(head)
    if len(titles) != 1 or len(descriptions) != 1 or 'rel="canonical"' in head or 'property="og:' in head:
        raise ValueError(f"{path} needs one <title>, one description, and no canonical link or share tags of its own")
    head = PAGE_DESCRIPTION.sub("", head, count=1)
    head = PAGE_TITLE.sub(lambda _: page_meta(unescape(titles[0]), unescape(descriptions[0]), root + path, root), head, count=1)
    return with_phone_nav(head + sep + rest)


def has_spill_forecast(spot: dict) -> bool:
    """False where the trace found no monitored overflow upstream, so the page has no spill forecast to name."""
    if spot.get("error") and not str(spot["error"]).startswith("forecast failed"):
        return False
    return (spot.get("upstream_summary") or {}).get("overflows") != 0


def spot_title(spot: dict) -> str:
    """A spot page's title, in the words people search with: "sewage" and "swimming", which "pollution risk forecast"
    left out. index.html's spotTitle writes the same one when the script opens a spot."""
    what = "sewage spill risk for swimming" if has_spill_forecast(spot) else "swimming and sewage overflows"
    return f"{spot['name']}: {what} · {BRAND}"


def spot_share(spot: dict) -> dict[str, str]:
    """The title and the one line under a spot's card when its link is shared (the card itself: cards.draw_spot).
    Never a day's level, and no invitation where swimming is advised against or a danger is named."""
    from dipcast.cards import danger_words, official_restricts

    if official_restricts(spot):
        words = "A notice restricts swimming here. Read it before you go."
    elif danger_words(spot):
        words = "There is a danger in the water here. Read about it before you go."
    elif has_spill_forecast(spot):
        words = "Sewage spill forecast for the next five days. Free to check."
    else:
        words = "No spill forecast for this spot. See what to know before you go."
    return {"share_title": f"{spot['name']} · {BRAND}", "share_description": words}


def bathing_test_line(spot: dict) -> str:
    """Who tests the water here, for the description: the page's own sentence (index.html, "not a designated bathing
    water"), said where a search for the spot's water quality will find it. "" where it is designated or unchecked."""
    if spot.get("source") in ("designated", "sepa", "unlisted"):   # tested (the EA, or SEPA in the Scotland trial), or unchecked
        return ""
    who = "SEPA" if spot.get("trial") == "scotland" else "the Environment Agency"   # as index.html's check() chooses
    return f" Not a designated bathing water, so {who} does not test its water quality for bathing."


def spot_description(spot: dict) -> str:
    """The page's description, its search result's words. It opens on what the page is for, then who tests the water
    (bathing_test_line), then the spot's opening where it has one (src/dipcast/openings.py, two or three sentences of
    fact about the place, none of them today's level). Without an opening, spot_blurb and the testing line."""
    text = (spot.get("opening") or {}).get("text")
    if isinstance(text, str) and text.strip() and has_spill_forecast(spot):
        return f"Sewage spill risk for swimming at {spot['name']}, today and the next four days.{bathing_test_line(spot)} {text.strip()}"
    if isinstance(text, str) and text.strip():
        return text.strip()
    return spot_blurb(spot) + bathing_test_line(spot)


def place_html(spot: dict) -> str:
    """The opening as guide.js's placeTile draws it, for the built page: there for a crawler and a reader without
    scripts, then drawn again by the page in its place before the practical guide. "" without an opening."""
    o = spot.get("opening") or {}
    if not o.get("place"):
        return ""
    pages = [f'<a href="{escape(s["url"])}">{escape(s["name"])}</a>' for s in o.get("sources") or []
             if isinstance(s.get("url"), str) and s["url"].startswith("https://")]
    up = o.get("upstream") or ""
    return ('<section class="tile place" id="place" aria-labelledby="place-h"><h2 class="t-lab" id="place-h"><span>The place</span></h2>'
            f'<p class="t-say">{escape(o["place"])}{" " + escape(up) if up else ""}</p>'
            f'<p class="g-src">{("<span class=" + chr(34) + "g-who" + chr(34) + ">Sources</span>: " + ", ".join(pages) + ". ") if pages else ""}'
            f'{"The overflows are from this forecast&#x27;s trace of the river network." if up else ""}</p></section>')


def spot_blurb(spot: dict) -> str:
    """One sentence for a spot's search result and link preview. It leaves out today's level:
    messaging apps keep a preview for days, and a level in it would go stale."""
    name, kind = spot["name"], "lake" if spot.get("kind") == "lake" else "river"
    n = (spot.get("upstream_summary") or {}).get("overflows")
    if spot.get("error") and not str(spot["error"]).startswith("forecast failed"):
        return f"{name}: no monitored storm overflow found upstream of this {kind} on the river network, so {BRAND} has no spill forecast for it."
    if n == 0:   # not "no sewage risk", which reads as no risk at all
        return (f"{name}: no monitored storm overflow found within {config.MAX_UPSTREAM_KM:g} km upstream, so {BRAND} has no spill "
                "forecast for it. Other risks apply: algae, wildlife, runoff and bathers.")
    upstream = f" from the {n} monitored storm overflow{'' if n == 1 else 's'} upstream," if n else ""
    return (f"Five-day sewage spill risk forecast for swimming at {name},{upstream} using live overflow status, rainfall forecasts "
            f"and the river network. Updated several times a day.")


# The opening of each view, written into the built page so that its words and the picture behind them
# (the ::before of .lead and .answer, index.html) paint before data/spots.json arrives. That picture is
# the largest thing on a phone's first screen, so page-speed scores time the first load by it: drawn
# only by the script, it came 4.3 s into a slow 4G load (5 Oct 2026). The stand-in must be no taller
# than what the script draws, or the picture would sit lower and paint larger when it arrives, and that
# later paint would count instead; so it holds only what does not depend on the forecast.
SEARCH_ICON = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" '
               'aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg>')   # index.html's
# Near me, a pin at the end of the search field (index.html's NEAR_PIN, word for word; 29 Oct 2026).
NEAR_PIN = ('<button type="button" class="search-loc" data-near-cta aria-label="Spots near me">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z"/><circle cx="12" cy="10" r="2.3"/></svg></button>')
# Under the opening, the first tile's place in hairline grey, so that nothing but the opening's words
# sits on the picture (docs/DESIGN.md, the sky and the glass) and the page does not jump when it comes.
SKELETON_TILE = '<div class="skel tile" aria-hidden="true">' + '<span class="skel-r"></span>' * 4 + '</div>'


# Where the listed spots are, as the list's opening says it (index.html, spotsWhere): England, and Scotland while
# the Scotland trial lists its spots.
ENGLAND_ONLY_WHERE, WITH_SCOTLAND_WHERE = "in England", "in England, and in Scotland as a trial"


def spots_where(results: list[dict]) -> str:
    return WITH_SCOTLAND_WHERE if any(r.get("trial") == "scotland" for r in results) else ENGLAND_ONLY_WHERE


def home_lead(n: int, days: list[str] | None = None, where: str = ENGLAND_ONLY_WHERE) -> str:
    """The list's opening as index.html's renderList draws it, down to the row of controls, for n spots,
    then the list's shape in hairline grey until the forecast comes. The search works at once: what is
    typed carries over.
    data-built: the script updates this .lead where it stands rather than replacing it (index.html,
    overBuilt), so its picture is painted once, at the first paint. data-nosnippet: search engines may index
    what is in #result but not quote it in a result, where a level would outlive its forecast; they quote
    the page's description instead, which gives none (the script keeps #result, so the mark stays).
    days: the forecast's five dates, for the strip of days (index.html's list-days), today checked; its
    counts wait for the forecast."""
    return ('<div id="result" data-built data-nosnippet><div class="lead"><section class="intro"><h1>Check the water before you go</h1>'
            f'<p class="lede">Pollution risk for the next five days at {n} river and lake swim spots {where}<span class="lede-map">, and anywhere you '
            '<span class="w-touch">tap</span><span class="w-click">click</span> on the map</span>. <a href="#about">How it works</a></p>'
            f'<div class="search">{SEARCH_ICON}<label class="sr" for="q">Find a spot</label><input type="search" id="q" '
            f'placeholder="River, lake or town" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search" value="">{NEAR_PIN}</div>'
            '</section>'
            '<div class="toolbar"><fieldset class="day-strip list-days" id="listday"><legend class="sr">When are you swimming?</legend>'
            + ''.join(f'<label><input type="radio" name="list-day" value="{d}"{" checked" if i == 0 else ""}><span>'
                      f'{"Today" if i == 0 else pd.Timestamp(d).strftime("%a")} <span class="dd">\u00a0</span></span></label>' for i, d in enumerate(days or []))
            + '</fieldset></div>'
            f'</div><div class="cols"><div class="col-list"><p class="sr" aria-busy="true">Loading forecasts…</p>{SKELETON_TILE}</div>'
            # The map's tile, as index.html's MAP_TILE frames it, empty until the script moves the map in.
            '<div class="col-map"><div class="tile map-tile"></div></div></div></div>')


# Structured data for search engines (schema.org, as JSON-LD in the <head>): the spot as a Place, and, where the spot
# has a forecast, the forecast as a Dataset whose files are the ones the data page lists. Nothing in it changes with
# the day: like the description, a level here would outlive its forecast in a search engine's copy.
DATASET_LICENCE = ("SwimSignal's own forecasts may be reused for non-commercial purposes with credit; the data from the water "
                   "companies, the Environment Agency and the other providers keeps its own licence (see the data page).")


def spot_photo(spot: dict) -> dict | None:
    """The spot's picture for its Place: the guide's first overview photo, else its first photo of any topic."""
    photos = (spot.get("guide") or {}).get("photos") or []
    return next((p for p in photos if p.get("topic") == "overview"), photos[0] if photos else None)


def spot_structured_data(spot: dict, root: str, description: str) -> str:
    """The spot's page's JSON-LD: a schema.org Place (name, position, the river or lake it is on, and a photo where its
    guide has one, with its photographer and licence), and a Dataset for the forecast where there is one. The JSON is
    written so that no "<" can close the script element early."""
    url = f"{root}spot/{spot['id']}/"
    place = {"@type": "Place", "@id": f"{url}#place", "name": spot["name"], "url": url, "description": description}
    if isinstance(spot.get("lat"), (int, float)) and isinstance(spot.get("lon"), (int, float)):
        place["geo"] = {"@type": "GeoCoordinates", "latitude": round(float(spot["lat"]), 5), "longitude": round(float(spot["lon"]), 5)}
    water = (spot.get("location") or {}).get("watercourse") or spot.get("river")
    if water:
        place["containedInPlace"] = {"@type": "LakeBodyOfWater" if spot.get("kind") == "lake" else "RiverBodyOfWater", "name": water}
    photo = spot_photo(spot)
    if photo:
        img = {"@type": "ImageObject", "contentUrl": f"{root}guides/photos/{photo['file']}", "width": photo["w"], "height": photo["h"],
               "caption": photo["caption"], "creator": {"@type": "Person", "name": photo["credit"]}}
        if photo.get("status") == "historical":
            img.update({"license": photo["licence"], "acquireLicensePage": photo["source"],
                        "creditText": f"{photo['credit']}, {photo.get('source_name') or 'Geograph'}"})
        place["image"] = img
    graph = [place]
    if not spot.get("error") and not spill_forecast.none_here(spot):   # no Dataset for a forecast that is not there
        graph.append({
            "@type": "Dataset", "@id": f"{url}#forecast", "name": f"Pollution risk forecast for {spot['name']}",
            "description": (f"Five-day pollution risk forecast for {spot['name']}: a level for each day from live storm overflow "
                            "status, rainfall forecasts and the river network, with the overflows upstream and the inputs it "
                            "rests on. Updated several times a day. A forecast, not a water test."),
            "url": url, "isAccessibleForFree": True, "license": f"{root}data.html", "usageInfo": DATASET_LICENCE,
            "creator": {"@type": "Organization", "name": BRAND, "url": root},
            "spatialCoverage": {"@id": f"{url}#place"},
            "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{root}data/spots.json"}],
        })
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))
    return '<script type="application/ld+json">' + data.replace("<", "\\u003c") + "</script>"


def spot_page(template: str, spot: dict, root: str, top: str | None = None, card: tuple[str, str] | None = None,
              feed: bool = False, issued: pd.Timestamp | None = None) -> str:
    """A spot's own page: the map page with the spot's name, description and address in its
    <head>, and its share card (card: path and alt, write_spot_cards) as the preview picture. In the body, top: the spot's answer and five days as the page's script draws them
    (prerender_spots), for crawlers, readers without scripts and the moment before the script runs.
    Without it, its name under the sky, as the answer will be (see home_lead). feed: link its Atom feed
    (write_feeds). issued: the forecast's issue time, which the note for readers without scripts names
    (noscript_note)."""
    url = f"{root}spot/{spot['id']}/"
    blurb = spot_description(spot)
    page = PAGE_META.sub(lambda m: page_meta(spot_title(spot), blurb, url, root,
                                             base="../../", image=card, **spot_share(spot),
                                             feed=(f"spot/{spot['id']}/feed.xml", f"{BRAND} · {spot['name']}") if feed else None)
                       + "\n" + spot_structured_data(spot, root, blurb),
                       template, count=1)
    if top:
        # The script's own view of a spot is view-spot: the About section folded to a line, Map in the header.
        page = page.replace('<body class="view-list">', '<body class="view-spot">', 1)
        # A desktop's spot page spans the screen and draws the wide sky from 801 px (index.html, "A spot
        # opens as a page"), so each screen asks early for the picture it shows, and only that one.
        page = with_hero_first(page.replace(SKY_PRELOAD, SPOT_SKY_PRELOAD, 1), top)
        # The note goes before the answer: "Today" and "right now" in it are the issue time's, and a reader
        # without scripts meets them first. The script keeps only the answer's element (overBuilt), so the
        # note goes wherever it stands.
        return page.replace(LOADING, f'<div id="result" data-built data-nosnippet><noscript><p class="muted">{escape(noscript_note(issued))}</p></noscript>{top}{place_html(spot)}</div>', 1)
    return page.replace(LOADING, '<div id="result" data-nosnippet><div class="top-row"><a href="./" class="back">All spots</a></div>'
                                 f'<section class="answer"><h2 class="spot-name">{escape(spot["name"])}</h2>'
                                 f'<p class="muted">{escape(spot_blurb(spot))} Loading the forecast…</p></section>{SKELETON_TILE}</div>', 1)   # the short line: the stand-in must not be taller than the answer


# Above a built spot page's answer, for a reader without scripts: what they are seeing, and what not.
NOSCRIPT = ("This is the forecast as it was issued. With JavaScript on, the page updates it and adds the map, "
            "the overflows upstream and the rest of the detail.")


def noscript_note(issued: pd.Timestamp | None) -> str:
    """The note for readers without scripts. The built answer says "Today", "right now" and "Issued Sun
    17:48" as at the issue time, and a page can be read days later; so the note names the day, date and
    time in UK time, and says those words mean then. Without a readable time, NOSCRIPT alone."""
    try:
        t = pd.Timestamp(issued).tz_convert("Europe/London") if issued is not None else None
    except (TypeError, ValueError):
        t = None
    if t is None or pd.isna(t):
        return NOSCRIPT
    return (f"This forecast was issued on {t:%A} {t.day} {t:%B %Y} at {t:%H:%M} UK time. On this copy, "
            "“Today” and “right now” mean then, and the levels may have changed since. " + NOSCRIPT.split(". ", 1)[1])


def built_issue_time(site: Path) -> pd.Timestamp | None:
    """The forecast's issue time from this build's data/spots.json, the file prerender_spots reads, so
    the note and the built words agree. None if it cannot be read."""
    try:
        return pd.Timestamp(json.loads((site / "data" / "spots.json").read_text())["generated_at"])
    except (OSError, KeyError, TypeError, ValueError):
        return None


def prerender_spots(site: Path, root: str) -> dict[str, str]:
    """Each spot's answer and five days as index.html draws them, {id: html}, from this build's
    data/spots.json (scripts/prerender_spots.js runs the page's own spotTop and daysTile in Node,
    in UK time, as at the moment the forecast was issued). Without Node, or the file, {}: the pages
    keep the name-only opening, and the build says why."""
    src = site / "data" / "spots.json"
    if not src.exists():
        return {}
    try:
        run = subprocess.run(["node", str(ROOT / "scripts" / "prerender_spots.js"), str(src), "-", root], check=True,
                             capture_output=True, text=True, timeout=120, env={**os.environ, "TZ": "Europe/London"})
        return json.loads(run.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        log.warning("spot pages without their forecast in the HTML (%s)", getattr(e, "stderr", "") or e)
        return {}


# The Saved and Plan pages are drawn by their scripts alone. Without JavaScript they would say
# "Loading…" for ever, so a <noscript> note says what the page needs, in the record page's words, and
# points to spots.html, whose links to every spot's page work without it; and its style hides the
# loading line (data-wait), which the script replaces when it runs. Both pages have <base href="../">.
def noscript_needs(needs: str) -> str:
    return ('<noscript><style>#result [data-wait]{display:none}</style>'
            f'<p class="notice">This page needs JavaScript {needs}. '
            '<a href="spots.html">Every spot</a> has a page of its own with its forecast, which works without it.</p></noscript>')


def saved_page(template: str, root: str) -> str:
    """The Saved page, saved/: the map page, where the script shows the lists of spots this browser
    has saved, or a list someone shared (saved/#list=...&spots=..., lists.js). The lists live in the
    browser, not in the page, so search engines are asked to leave it out and the sitemap does not
    list it."""
    page = PAGE_META.sub(lambda m: page_meta(SAVED_TITLE, SAVED_DESCRIPTION, f"{root}saved/", root, base="../",
                                             noindex=True), template, count=1)
    return page.replace(LOADING, '<div id="result"><h1 class="page-h">Saved spots</h1>'
                                 + noscript_needs("to show your saved spots, which are kept in this browser")
                                 + '<p class="muted" data-wait>Loading your saved spots…</p></div>', 1)


# The places Plan a swim can start from: OS Open Names' cities, towns, districts and villages in England
# and Wales (scripts/make_places.py writes it; it changes only when that is run again).
PLACES = config.RAW / "places.json"
PLACES_SCOTLAND = config.RAW / "places_scotland.json"   # make_places.py --scotland: the wider search's only
# The rivers and lakes the home page's search finds on the map: OS Open Rivers' named rivers and the
# WFD lakes in England (scripts/make_waters.py writes it; likewise only when run again).
WATERS = config.RAW / "waters.json"
# The postcode districts and sectors the search and Plan a swim understand, from OS Open Names
# (scripts/make_postcodes.py writes it; likewise only when run again).
POSTCODES = config.RAW / "postcodes.json"


def plan_page(template: str, root: str) -> str:
    """Plan a swim, plan/: the map page, where the script asks for a day, a starting place and a
    distance, and lists the spots within reach (plan.js). The plan itself is after the # in the
    address, so every plan is this one page."""
    page = PAGE_META.sub(lambda m: page_meta(PLAN_TITLE, PLAN_DESCRIPTION, f"{root}plan/", root, base="../"), template, count=1)
    return page.replace(LOADING, '<div id="result"><h1 class="page-h">Plan a swim</h1>'
                                 + noscript_needs("to read the forecasts and find the spots within reach")
                                 + f'<p class="muted">{escape(PLAN_DESCRIPTION)} <span data-wait>Loading the forecasts…</span></p></div>', 1)


# The Accuracy page's six boxes, which its script fills from data/verification.json (the rail from 5 December 2026).
VERIFICATION_BOXES = {"top": '<div id="top"><p class="muted">Loading the scores…</p></div>', "answer": '<div id="answer"></div>',
                      "short": '<div id="short"></div>',
                      "live": '<div id="live"></div>', "offline": '<div id="offline"></div>', "rail": '<div id="rail"></div>'}


# The Accuracy page's <main> as its file writes it; the build adds data-built to it.
VERIFICATION_MAIN = '<main class="doc wide" id="main" data-sections="fold">'


def with_verification_figures(html: str, verification: Path) -> str:
    """The Accuracy page with its figures, tables and lists written in from this build's
    verification.json (scripts/prerender_verification.js runs the page's own script in Node, in UK
    time), and data-built on <main>: when those live scores were made, so the script draws them
    again only from newer ones. Unchanged, with the reason in the log, without Node or the file."""
    if not verification.exists():
        return html
    try:
        run = subprocess.run(["node", str(ROOT / "scripts" / "prerender_verification.js"), "-", str(verification)], input=html,
                             check=True, capture_output=True, text=True, timeout=120, env={**os.environ, "TZ": "Europe/London"})
        out = json.loads(run.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        log.warning("Accuracy page without its figures in the HTML (%s)", getattr(e, "stderr", "") or e)
        return html
    if not all(box in html for box in VERIFICATION_BOXES.values()) or VERIFICATION_MAIN not in html:
        log.warning("Accuracy page without its figures in the HTML: its boxes have changed")
        return html
    for key, box in VERIFICATION_BOXES.items():
        html = html.replace(box, f'<div id="{key}">{out[key]}</div>', 1)
    return html.replace(VERIFICATION_MAIN, VERIFICATION_MAIN[:-1] + f' data-built="{escape(out["built"])}">' if out["built"] else VERIFICATION_MAIN, 1)


def with_counts(html: str, results: list[dict]) -> str:
    """The About page's spot counts, from this build's spots, and how far upstream the tracing
    goes, from the config, so they cannot go stale."""
    # levels.js's `daily`, so the page counts what the list and map give a daily level
    forecast = [r for r in results if not r.get("error") and (r.get("upstream_summary") or {}).get("overflows", 0) > 0]
    n_bw = sum(r.get("source") == "designated" for r in forecast)
    html = re.sub(r'(<span id="n-spots">)\d+(</span>)', rf"\g<1>{len(forecast)}\g<2>", html, count=1)
    html = re.sub(r'(<span id="max-km">)\d+(</span>)', rf"\g<1>{config.MAX_UPSTREAM_KM:g}\g<2>", html, count=1)
    return re.sub(r'(<span id="n-bw">)\d+(</span>)', rf"\g<1>{n_bw}\g<2>", html, count=1)


# The place About opens on (docs/DESIGN.md, "About on the wide frame", 5 December 2026): its photo, and its headline and
# five days as its own page drew them when the forecast was issued, read from that page's prerendered opening
# (prerender_spots), so the two cannot differ. A place with spills upstream, a photo and a name a reader may know,
# and no advice or rule against swimming (tests/test_local_advice.py).
ABOUT_PLACE = "cam-grantchester"
ABOUT_SLOT = re.compile(r"<!-- ABOUT_PLACE -->.*?<!-- END_ABOUT_PLACE -->", re.DOTALL)
TOP_HEADLINE = re.compile(r'<h2 class="big(?:-head)? ([a-z]+)" id="risk-headline">(.*?)</h2>', re.DOTALL)
TOP_DAY = re.compile(r'<button class="drow ([a-z]+)[^"]*"[^>]*\bdata-day="(\d{4}-\d\d-\d\d)"')
# index.html tone()'s classes: what a day's row shows, and what a screen reader hears (dayRows' own words).
TONE_WORDS = {"low": ("Low", "low risk"), "moderate": ("Moderate", "moderate risk"), "high": ("High", "high risk"),
              "veryhigh": ("Very high", "very high risk"), "clear": ("None upstream", "no monitored overflow found upstream"),
              "na": ("No data", "no forecast")}
TONES = set(TONE_WORDS)


def about_place(r: dict | None, top: str | None, issued: pd.Timestamp | None) -> str:
    """The figure for About's opening, or "" without the place or its photo. Its five days and headline need the
    prerendered opening and the issue time; without them the photo and the link stay."""
    photo = hero_photos.hero(((r or {}).get("guide") or {}).get("photos"))
    if not r or not photo:
        return ""
    href = f"spot/{r['id']}/"
    head = TOP_HEADLINE.search(top or "")
    days = [(t, d) for t, d in TOP_DAY.findall(top or "") if t in TONES][:5]
    week = ""
    if head and head.group(1) in TONES and days and issued is not None:
        cells = "".join(
            f'<li class="{t}"><span class="sr">{pd.Timestamp(d):%A} {pd.Timestamp(d).day} {pd.Timestamp(d):%B}: '
            f'{TONE_WORDS[t][1]}.</span><span aria-hidden="true">{pd.Timestamp(d):%a}</span>'
            f'<i aria-hidden="true"></i><b aria-hidden="true">{TONE_WORDS[t][0]}</b></li>'
            for t, d in days)
        t = issued.tz_convert("Europe/London") if issued.tzinfo else issued
        week = (f'<ol class="wk5" aria-label="The next five days">{cells}</ol>'
                f'<p class="place-head {head.group(1)}">{re.sub(r"<[^>]+>", "", head.group(2)).strip()}</p>')
        said = (f"What its page said when the forecast was issued, at {t:%H:%M} on {t:%A} {t.day} {t:%B %Y}. "
                "It changes with each forecast.")
    else:
        said = "Its page has the five-day forecast."
    credit = escape(photo["credit"])
    licence = (f'<a href="{escape(photo["licence"])}">{escape(photo["licence_name"])}</a>' if photo.get("licence") and photo.get("licence_name")
               else escape(photo.get("licence_name") or ""))
    source = f', <a href="{escape(photo["source"])}">Geograph</a>' if "geograph.org.uk" in str(photo.get("source")) else ""
    if "commons.wikimedia.org" in str(photo.get("source")):
        source = f', <a href="{escape(photo["source"])}">Wikimedia Commons</a>'
    taken = pd.Timestamp(photo["taken"])
    return (f'<figure class="place"><div class="place-card"><a href="{href}"><img src="guides/photos/{escape(photo["file"])}" '
            f'width="{int(photo["w"])}" height="{int(photo["h"])}" alt="{escape(photo.get("caption") or photo.get("title") or r["name"])}"></a>'
            f'<p class="place-name"><a href="{href}">{escape(r["name"])}</a></p>{week}</div>'
            f'<figcaption>{said} Photo {taken.day} {taken:%b %Y}, {credit}{", " + licence if licence else ""}{source}.</figcaption></figure>')


def with_about_place(site: Path, results: list[dict], tops: dict[str, str], issued: pd.Timestamp | None) -> None:
    """Fill About's opening figure (about_place) in the written page, after the spot pages are prerendered."""
    page = site / "about.html"
    if not page.exists():
        return
    html = page.read_text()
    r = next((x for x in results if x.get("id") == ABOUT_PLACE), None)
    page.write_text(ABOUT_SLOT.sub(lambda _: about_place(r, tops.get(ABOUT_PLACE), issued), html, count=1))


# The warning figures on clubs.html, in words, from the live warning table (verification.json's
# live.warning_table): the share of spills warned of (hit_rate) and the share of warnings followed by a
# spill (warnings_true), each as the nearest simple fraction. The page's own words stay when the table
# or a field is missing.
WARN_FIGURES = re.compile(r'(<span id="warn-figures">).*?(</span>)', re.DOTALL)
NUMBERS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 9: "nine", 10: "ten"}
FRACTIONS = sorted({(n, d) for d in (2, 3, 4, 5, 6, 10) for n in range(1, d) if math.gcd(n, d) == 1}, key=lambda f: f[1])


def share_words(p: float) -> str:
    """A share as words a reader can picture: "about one in five". The nearest of the fractions with 2, 3, 4,
    5, 6 or 10 below the line (the smaller denominator on a tie); below 1 in 20 and above 19 in 20 it says so.
    Sixths are there because 16.7% of spills warned of would read "about one in five", the nearest of
    the others."""
    if p < 0.05:
        return "fewer than one in twenty"
    if p > 0.95:
        return "nearly all"
    n, d = min(FRACTIONS, key=lambda f: (abs(p - f[0] / f[1]), f[1]))
    return f"about {NUMBERS[n]} in {NUMBERS[d]}"


def day_words(a: pd.Timestamp, b: pd.Timestamp) -> str:
    """"29 September to 4 October 2026", with the first year only when the years differ."""
    first = f"{a.day} {a:%B}" + (f" {a.year}" if a.year != b.year else "")
    return f"{first} to {b.day} {b:%B %Y}"


# About shows the two shares as figures over its words (5 Dec 2026, docs/DESIGN.md "About on the wide frame"), and its
# words then leave them out, so each is said once. Without the table the slot goes and the hand-written words stay.
WARN_FIGS = re.compile(r"<!-- WARN_FIGS -->.*?<!-- END_WARN_FIGS -->", re.DOTALL)


def percent(p: float) -> str:
    """0.3147 as "31%": halves round up, as a reader would."""
    return f"{int(p * 100 + 0.5)}%"


def with_warning_words(html: str, verification: Path) -> str:
    try:
        w = json.loads(verification.read_text())["live"]["warning_table"]
        hit, true = float(w["hit_rate"]), float(w["warnings_true"])
        a, b = pd.Timestamp(w["first_day"]), pd.Timestamp(w["last_day"])
    except (OSError, ValueError, KeyError, TypeError):
        return WARN_FIGS.sub("", html)   # the hand-written figures stay
    figures = bool(WARN_FIGS.search(html))
    lead = "It misses most spills." if hit < 0.45 else "It misses about half of all spills." if hit <= 0.55 else "It misses some spills."
    # A count of days where the scorer gives one: "ran from 29 September to 10 October" read as an
    # unbroken run, and 8 and 9 October had nothing scored.
    n = w.get("n_days")
    when = (f"cover {n} day{'' if n == 1 else 's'} between {day_words(a, b).replace(' to ', ' and ', 1)}"
            if isinstance(n, int) and n > 0 else f"ran from {day_words(a, b)}")
    line = escape(str(w.get('level') or 'high'))
    said = f"{lead} Its live scores {when}."
    if not figures:
        said += (f" At the {line} risk line, it warned of {share_words(hit)} spills. "
                 f"{share_words(true).capitalize()} of its warnings were followed by a spill.")
    # Whose spills: on 11 Oct 2026, 208 of the 223 hits were at United Utilities, the one company the
    # spill model learned from; elsewhere it warned of 15 of 638 (forecast_log: warning_table.by_company).
    rows = w.get("by_company") or []
    own = next((r for r in rows if r.get("company") == w.get("trained_on")), None)
    rest = [r for r in rows if r is not own]
    spills = sum(r["hits"] + r["misses"] for r in rest)
    if own and own.get("hits") and w.get("hits") and spills:
        # One comparison in words (25 Dec 2026: a block of about 100 words on About and Clubs). The counts, each
        # company and which spills each model learned from are on the Accuracy page, which both link beside it.
        said += (f" It warned of {share_words(own['hits'] / (own['hits'] + own['misses']))} spills at {escape(own['company'])}, and "
                 f"{share_words(sum(r['hits'] for r in rest) / spills)} at the other companies.")
    if figures:
        html = WARN_FIGS.sub(lambda _: (f'<dl class="figs two"><div style="--share:{percent(hit)}"><dt>{percent(hit)}</dt><dd>of spills warned of, at the {line} risk line</dd></div>'
                                        f'<div style="--share:{percent(true)}"><dt>{percent(true)}</dt><dd>of its warnings followed by a spill</dd></div></dl>'), html, count=1)
    return WARN_FIGURES.sub(lambda m: m.group(1) + said + m.group(2), html, count=1)


# The foot's links, the same on every page (12 Nov 2026: the app had 12, the prose pages 7 and the Lab 4). The prose
# pages, the templates in site/ and the Lab write them by hand, word for word (tests/test_one_footer.py); the app's foot
# has the same but for Data credits, which its own credit line under them links. Cut from 12 to 7 on 8 December 2026
# (Ethan: "a lot of menu clutter"): Method is linked from Accuracy; Research and data, Every spot and Request a spot
# from About; the coverage page from the search and the map, where a beach or a water outside England is looked for.
FOOT_LINKS = (("about.html", "About SwimSignal"), ("verification.html", "How accurate is it?"), ("clubs.html", "For organisations"),
              ("feedback.html", "Feedback"), ("terms.html", "Terms of use"), ("privacy.html", "Privacy"), ("terms.html#data", "Data credits"))
SOURCE_LINK = '<a href="https://github.com/ethanbuckley/swimsignal">Source code</a> (MIT)'


def foot_links(r: str = "") -> str:
    """The foot's line of links, each under r."""
    return " · ".join(f'<a href="{r}{h}">{t}</a>' for h, t in FOOT_LINKS) + " · " + SOURCE_LINK


def site_header(r: str, current: str = "") -> str:
    """The header every page shares (page.css .top): the mark and SITE_LINKS, `current` (a link's href, such as
    "about.html") marked as the page you are on. The mark goes to the opening: "./" where r is empty, which a page at
    the root and a page with a <base> both read as the site's root. with_phone_nav puts it in place of the header a page wrote, so the
    prose pages' own headers are only a fallback. The Research Lab and Feedback are reached from About, the foot and
    the More menu (6 Nov 2026). On a page reached from About (ABOUT_PAGES), About is marked as the part of the site
    the reader is in: on a phone nothing else says so."""
    here = {current: ' aria-current="page"'}
    if current in ABOUT_PAGES:
        here.setdefault("about.html", ' aria-current="true"')
    links = SITE_LINKS[:1] + (DISCOVER_LINK,) + SITE_LINKS[1:] if discover_on() else SITE_LINKS
    nav = "".join(f'<a{here.get(h, "")} href="{r}{h}">{t}</a>' for h, t in links)
    return f'<header class="top"><a class="brand" href="{r or "./"}">{MARK}{BRAND}</a><nav aria-label="Site">{nav}</nav></header>'


def not_found_page(root: str) -> str:
    """404.html: GitHub Pages serves it for any missing address, at any depth, so every link in it
    is absolute. Without it, a mistyped or outdated link gets GitHub's own page, with no way back."""
    r = escape(root)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>Page not found · {BRAND}</title><meta name="robots" content="noindex">\n'
        '<meta name="theme-color" content="#edf4f3">\n'
        f'<link rel="icon" href="{r}icons/icon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{r}icons/apple-touch-icon.png">\n'
        f'<link rel="stylesheet" href="{r}page.css">\n'
        f'<link rel="preload" href="{r}fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>\n'
        f'</head><body class="wide">\n{site_header(r)}\n'   # the frame the header and the other prose pages use (11 Dec 2026)
        '<main class="doc wide" id="main"><div class="opening"><div><h1>No page at this address</h1>\n'
        '<p class="lead">A spot changes address when it is renamed or removed, and a link can be copied or typed wrongly.</p>\n</div></div>\n'
        f'<ul><li><a href="{r}">All spots</a>, each with its own page</li><li><a href="{r}saved/">Your saved spots</a></li>'
        f'<li><a href="{r}feedback.html?type=spot">Ask for a spot to be added</a></li></ul></main>\n'
        f'<footer class="site-foot"><div class="rule"><p>{BRAND} is a free, non-commercial pollution risk forecast for river and lake swim spots in England, and some in Scotland as a trial, run by Ethan Buckley. A forecast, not a water test.</p>'
        f'<p>{foot_links(r)}</p></div></footer></body></html>\n')


# Google Search Console proves who owns the site by fetching this file from the root. It must stay for as long as
# the property is verified. The token is public: it only says which Google account may see the search figures.
GOOGLE_VERIFY = "google9a051ccd2b65d2d2.html"


def robots(root: str) -> str:
    return f"User-agent: *\nAllow: /\nSitemap: {root}sitemap.xml\n"


def sitemap(root: str, spot_ids: list[str], day: str, extra: list[str] | None = None, overflow_ids: list[str] | None = None,
            water_ids: list[str] | None = None, river_ids: list[str] | None = None) -> str:
    urls = [root, f"{root}plan/", f"{root}about.html", f"{root}verification.html", f"{root}methods.html", f"{root}testing.html", f"{root}coverage.html", f"{root}data.html", f"{root}organisers.html", f"{root}widget.html", f"{root}sites.html", f"{root}record.html", f"{root}clubs.html", f"{root}quality.html", f"{root}spots.html", f"{root}research.html", f"{root}lakes.html", f"{root}lake-temperatures.html", f"{root}durations.html", f"{root}samples.html", f"{root}waterhead.html", f"{root}wessex-river-samples.html", f"{root}sampling-planner.html", f"{root}partners.html", f"{root}models.html"] +[f"{root}{x}" for x in extra or []] + [f"{root}spot/{i}/" for i in spot_ids] + [f"{root}spot/{i}/profile/" for i in spot_ids] + [f"{root}overflow/{i}/" for i in overflow_ids or []] + [f"{root}water/{i}/" for i in water_ids or []] + ([f"{root}river/"] if river_ids else []) + [f"{root}river/{i}/" for i in river_ids or []]
    body = "".join(f"<url><loc>{escape(u)}</loc><lastmod>{day}</lastmod></url>" for u in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n'


# Atom feeds, from this build's alerts.json: feed.xml for every spot,
# feed/<area>.xml for each of the list's areas, spot/<id>/feed.xml for each spot with a page. Each
# build adds one entry a spot, its headline and what to do, with the build's time as `updated`, so a
# reader (Slack's RSS app, Feedly, IFTTT, a Discord bot) gets every new forecast. The entry's id has
# the build's time in it, so a reader sees a new entry and not an edited one. sw.js stores none of them.
ATOM = "http://www.w3.org/2005/Atom"


def area_slug(area: str) -> str:
    """'Cumbria and the Lake District' -> 'cumbria-and-the-lake-district', the area feed's file name."""
    return re.sub(r"[^a-z0-9]+", "-", area.lower()).strip("-")


def atom_feed(url: str, alternate: str, title: str, subtitle: str, entries: list[dict], generated: pd.Timestamp,
              root: str, credits: dict | None) -> str:
    """One Atom document (RFC 4287). entries: alerts.json's spots, each with its `id`."""
    from urllib.parse import urlsplit
    from xml.etree import ElementTree as ET

    from dipcast.cards import led
    ET.register_namespace("", ATOM)
    q = lambda tag: f"{{{ATOM}}}{tag}"
    when = generated.tz_convert("UTC").floor("s")
    stamp = when.isoformat().replace("+00:00", "Z")
    feed = ET.Element(q("feed"))

    def add(parent, tag, text=None, **attrs):
        el = ET.SubElement(parent, q(tag), {k: str(v) for k, v in attrs.items()})
        if text is not None:
            el.text = text
        return el

    add(feed, "id", url)
    add(feed, "title", title)
    add(feed, "subtitle", subtitle)
    add(feed, "updated", stamp)
    add(feed, "link", rel="self", type="application/atom+xml", href=url)
    add(feed, "link", rel="alternate", type="text/html", href=alternate)
    author = add(feed, "author")
    add(author, "name", BRAND)
    add(author, "uri", root)
    add(feed, "icon", f"{root}icons/icon-192.png")
    if credits:
        add(feed, "rights", " ".join(x for x in (credits.get("attribution"), credits.get("modified"),
                                                 f"Full credits: {credits['full']}" if credits.get("full") else None) if x))
    # tag: URIs (RFC 4151), from the site's host and the build's date and time: one id a spot a build.
    host = urlsplit(root).hostname or "swimsignal.co.uk"
    for s in entries:
        e = add(feed, "entry")
        add(e, "id", f"tag:{host},{when.date().isoformat()}:spot/{s['id']}/{when.strftime('%Y%m%dT%H%M%SZ')}")
        # Official advice (spots.json `official`, cards.official_brief) before the level, never in it.
        add(e, "title", f"{s['name']} · " + (f"{led(s['official'])} · " if s.get("official") else "") + s["headline"])
        add(e, "updated", stamp)
        add(e, "link", rel="alternate", type="text/html", href=s["url"])
        add(e, "category", term=s["level"])
        said = f"{s['headline']}. {s['action']}" if s.get("action") else s["headline"]
        if s.get("official") and s["official"] not in said:   # alerts.json's action gives it already (scripts/alerts.js)
            ask = "Follow it first" if s.get("official_restricts") is True else "Read the official notice first"   # as eatoday.js eaTodayFirst
            said = f"{led(s['official'])}. {ask}; the level is {BRAND}'s sewage forecast only. {said}"
        add(e, "summary", said)
    ET.indent(feed)
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"


def write_feeds(site: Path, results: list[dict], root: str) -> dict | None:
    """feed.xml, feed/<area>.xml and spot/<id>/feed.xml from site/data/alerts.json, after the spot pages
    (write_pages clears spot/). Without alerts.json (Node missing, or a preview) there are no feeds,
    and none left from an earlier build. Returns the counts, or None."""
    shutil.rmtree(site / "feed", ignore_errors=True)
    (site / "feed.xml").unlink(missing_ok=True)
    path = site / "data" / "alerts.json"
    try:
        alerts = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    generated, credits = pd.Timestamp(alerts["generated_at"]), alerts.get("credits")
    from dipcast.cards import official_card, official_restricts
    advice = {r["id"]: official_card(r) for r in results}
    restricts = {r["id"]: official_restricts(r) for r in results}
    spots = [{"id": sid, **a, **({"official": advice[sid], "official_restricts": restricts[sid]} if advice.get(sid) else {})}
             for sid, a in alerts["spots"].items()]
    area_of = {r["id"]: r.get("area") for r in results}
    (site / "feed.xml").write_text(atom_feed(
        f"{root}feed.xml", root, f"{BRAND} · every spot", "The pollution risk forecast at every river and lake swim spot, "
        "a new entry a spot each time the forecast is issued.", spots, generated, root, credits))
    areas: dict[str, list[dict]] = {}
    for s in spots:
        if area_of.get(s["id"]):
            areas.setdefault(area_of[s["id"]], []).append(s)
    (site / "feed").mkdir()
    for area, rows in areas.items():
        (site / "feed" / f"{area_slug(area)}.xml").write_text(atom_feed(
            f"{root}feed/{area_slug(area)}.xml", root, f"{BRAND} · {area}",
            f"The pollution risk forecast at the swim spots in {area}.", rows, generated, root, credits))
    n = 0
    for s in spots:
        if SPOT_ID.fullmatch(s["id"]) and (site / "spot" / s["id"]).is_dir():
            (site / "spot" / s["id"] / "feed.xml").write_text(atom_feed(
                f"{root}spot/{s['id']}/feed.xml", s["url"], f"{BRAND} · {s['name']}",
                f"The pollution risk forecast at {s['name']}.", [s], generated, root, credits))
            n += 1
    return {"site": len(spots), "areas": {area_slug(a): len(r) for a, r in areas.items()}, "spots": n}


FEEDS = "<!-- feeds -->"


def with_feed_list(html: str, site: Path) -> str:
    """The data page's list of the area feeds this build wrote, at its FEEDS marker."""
    files = sorted((site / "feed").glob("*.xml")) if (site / "feed").is_dir() else []
    items = "".join(f'<li><a href="feed/{escape(p.name)}">feed/{escape(p.name)}</a></li>' for p in files)
    return html.replace(FEEDS, f'<ul class="feeds">{items}</ul>' if items else "", 1)


# The app's page carries its reasons as comments, kept in the source. The built pages leave out the
# CSS comments and the script lines that are only a comment: 22 kB of the page's 86 kB compressed on
# 6 Oct 2026. A comment after code on the same line stays, and so does every HTML comment (the
# page-meta block is found by its comments). js_without_comment_lines follows the strings, templates,
# regular expressions and comments, so that a line inside a template that starts with "//" stays; a
# script it cannot follow to the end is left whole.
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
INLINE_SCRIPT = re.compile(r"(<script>)(.*?)(</script>)", re.S)
STYLE_BLOCK = re.compile(r"(<style>)(.*?)(</style>)", re.S)
REGEX_AFTER = set("(,=:[!&|?{};+-*%<>~^")
REGEX_AFTER_WORDS = {"return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw", "yield", "await", "instanceof"}


def js_without_comment_lines(js: str) -> str:
    """js less each line that is only a // comment, or js itself if its strings, templates, regular
    expressions or comments do not all close."""
    out, stack, mode, last, word = [], ["code"], None, None, ""   # stack: code / template frames; mode: in a token
    for line in js.split("\n"):
        if mode is None and stack[-1] == "code" and line.lstrip().startswith("//"):
            continue
        i, n = 0, len(line)
        while i < n:
            c = line[i]
            if mode == "block":
                if line.startswith("*/", i):
                    mode, i = None, i + 2
                    continue
            elif mode in ("'", '"'):
                if c == "\\":
                    i += 1
                elif c == mode:
                    mode, last = None, c
            elif mode == "regex" or mode == "class":
                if c == "\\":
                    i += 1
                elif mode == "regex" and c == "[":
                    mode = "class"
                elif mode == "class" and c == "]":
                    mode = "regex"
                elif mode == "regex" and c == "/":
                    mode, last = None, ")"   # a division may follow, as after a value
            elif stack[-1] == "template":
                if c == "\\":
                    i += 1
                elif c == "`":
                    stack.pop()
                    last = "`"
                elif line.startswith("${", i):
                    stack.append("code")
                    i += 1
            else:   # code
                if line.startswith("//", i):
                    break
                if line.startswith("/*", i):
                    mode, i = "block", i + 2
                    continue
                if c in "'\"":
                    mode = c
                elif c == "`":
                    stack.append("template")
                elif c == "/":
                    if last is None or last in REGEX_AFTER or word in REGEX_AFTER_WORDS:
                        mode = "regex"
                    else:
                        last = c
                elif c == "{":
                    stack.append("code")
                    last = c
                elif c == "}":
                    if len(stack) > 1:
                        stack.pop()   # a block, or the end of ${...} back into its template
                    last = c
                elif not c.isspace():
                    last = c
                if c.isalnum() or c in "_$":
                    word = (word + c) if (i and (line[i - 1].isalnum() or line[i - 1] in "_$")) else c
                elif not c.isspace():
                    word = ""
            i += 1
        if mode in ("'", '"', "regex", "class"):   # these never run over a line
            return js
        out.append(line)
    return "\n".join(out) if mode is None and stack == ["code"] else js


def lean_page(html: str) -> str:
    """The page without CSS comments and comment-only script lines (js_without_comment_lines)."""
    html = STYLE_BLOCK.sub(lambda m: m.group(1) + CSS_COMMENT.sub("", m.group(2)) + m.group(3), html)
    return INLINE_SCRIPT.sub(lambda m: m.group(1) + js_without_comment_lines(m.group(2)) + m.group(3), html)


# The app page's scripts, none of them blocking the first paint (blocking, they
# held it back 850 ms on 16 Oct 2026). In the built page every <script src> is deferred and the page's
# own script, inline in the source, is app.js?v=<stamp>, deferred too, which the offline copy stores
# as it does the others. Deferred scripts run in the order of their tags once the page is parsed, so
# the order is the source's: the fourteen, then the page's script, then anypoint.js. The source keeps
# the script inline, where the tests and scripts/prerender_spots.js read it.
APP_SCRIPT = re.compile(r"<script>\n(const BRAND = .*?)</script>", re.S)
SCRIPT_TAG = re.compile(r'<script src="[^"]+"(?: integrity="[^"]+")?></script>')


def split_app_script(html: str, stamp: str) -> tuple[str, str]:
    """The built app page with its scripts deferred, and app.js: its own script, out of the page."""
    m = APP_SCRIPT.search(html)
    if not m or html.count("\nconst BRAND = ") != 1:
        raise ValueError("index.html has lost its script, which starts const BRAND = ...")
    html = html[:m.start()] + f'<script src="app.js?v={stamp}" defer></script>' + html[m.end():]
    return SCRIPT_TAG.sub(lambda t: t[0].replace("></script>", " defer></script>"), html), m.group(1)


PAGE_PHOTO = re.compile(r'<img src="guides/photos/([\w.-]+)"')


def copy_page_photos(site: Path, page: str) -> int:
    """The guide photos a prose page shows by name (For organisations, Sampling partners), into site/guides/photos/.
    copy_photos, which runs first and empties that folder, copies only the published guides' photos, and a page's
    picture should not vanish because its place's guide is not published this build."""
    names = set(PAGE_PHOTO.findall(page))
    for name in names:
        (site / "guides" / "photos").mkdir(parents=True, exist_ok=True)
        shutil.copy(GUIDES / "photos" / name, site / "guides" / "photos" / name)
    return len(names)


def write_pages(site: Path, results: list[dict], token: str | None = None, root: str | None = None,
                day: str | None = None, push: bool = False, coastal: dict | None = None, wales: dict | None = None,
                scotland: dict | None = None, email: bool = False, ireland: dict | None = None,
                northern_ireland: dict | None = None, support: str | None = None, tiles: dict | None = None,
                push_dates: bool = False, spot_cards: dict[str, str] | None = None, cards_v: str = "",
                overflows: pd.DataFrame | None = None, generated: pd.Timestamp | None = None, ask: bool = False,
                push_advice: bool = False, actions: str | None = None, push_clears: bool = False, venues: list[dict] | None = None, places: list[dict] | None = None, rivers: bool = False,
                push_suits: bool = False, push_watch: bool = False, push_watch_rivers: bool = False) -> int:
    """Every HTML page, the sitemap and the app files. Returns the number of spot pages. A spot
    whose id is not letters, digits and hyphens gets no page of its own and keeps ?spot=.
    support is the Ko-fi page tips go to (support_url), or None for no tips; tiles the map tile
    provider (tile_config), or None for OpenStreetMap's. spot_cards: {id: alt} for the spots with a share
    card in cards/spot/ (write_spot_cards); cards_v goes on its address, so a preview fetched again
    gets this build's card rather than a cached one. overflows: this build's overflow table, for the
    data-quality page (write_quality_page); generated: the forecast's issue time, which that page gives.
    ask: Ask SwimSignal is on (ask_config), which adds its section to the privacy notice. actions: the action
    counter's address (actions_url), or None for no action counts. rivers: write the river pages (write_river_pages),
    which read the river network; only a real build asks for them."""
    root = root or site_url()
    stamp = shell_stamp()
    template = with_tiles(with_build(TEMPLATE.read_text(), stamp), "index.html", tiles)
    template = with_scotland_credit(template)
    template = with_actions(template, "index.html", actions)   # the counter's address, for countAction; nothing when off
    if not (PAGE_META.search(template) and LOADING in template):
        raise ValueError("index.html has lost its page-meta block or its loading placeholder")
    template = lean_page(template)   # its CSS comments and comment-only script lines: the source keeps them
    template = with_inline_sky(template)   # the phone's sky, in the page: no request before the largest paint
    template, app_js = split_app_script(template, stamp)   # the page's own script, deferred, as app.js
    for name in ["about.html", "verification.html", "terms.html", "privacy.html", "feedback.html", "testing.html", "methods.html", "coverage.html", "clubs.html",
                 "research.html", "partners.html"]:
        s = (STATIC / name).read_text()
        if name == "verification.html":   # before REWRITES, which then reach the links the figures carry
            s = with_verification_figures(s, site / "data" / "verification.json")   # build() writes it before the pages
        for a, b in REWRITES:
            s = s.replace(a, b)
        if name == "methods.html":
            s = with_river_winter(s)   # the winter river line's paragraph, only while its switch is on
            s = with_live_status(s)   # the live-status paragraph, only while DIPCAST_LIVE_STATUS covers a company
            s = with_regional_routing(s)   # the regional routing paragraph, only while DIPCAST_REGIONAL_ROUTING is on
            s = with_own_record(s)   # the own-record sentence names the companies DIPCAST_OWN_RECORD covers
            s = with_figures(s, figures_doc())   # what each figure was tested on: the catalogue's rows, as a place's page reads them
        if name == "about.html":
            s = with_counts(s, results)
        if name in ("clubs.html", "about.html"):   # about.html since 5 Nov 2026: its "How good it is" gave no figure
            s = with_warning_words(s, site / "data" / "verification.json")   # build() writes it before the pages
        # coverage.html no longer holds the five directories (8 December 2026): 213,000 words in one 1.6 MB page, when
        # each water has its own page (water/<id>/), found by the search and on the map. It keeps the official links.
        if name == "privacy.html" and ask:
            s = with_ask(s)
        if name == "privacy.html" and config.SWIM_MAP:
            s = with_swim_map(s)
        s = with_counter(with_push(s, push, email, push_dates, push_advice, push_clears, push_suits, push_watch, push_watch_rivers) if name == "privacy.html" else s, token)
        s = with_actions(s, name, actions)   # after the counter, whose sentence it changes
        s = with_share_meta(with_tiles(s, name, tiles), name, root)
        (site / name).write_text(with_support(s, name) if support else s)
        copy_page_photos(site, s)
    if support:
        s = (STATIC / "support.html").read_text().replace("__KOFI_URL__", escape(support))
        for a, b in REWRITES:
            s = s.replace(a, b)
        (site / "support.html").write_text(with_counter(with_share_meta(s, "support.html", root), token))
    else:
        (site / "support.html").unlink(missing_ok=True)   # tips turned off: no page, no links
    shutil.copy(STATIC / "page.css", site / "page.css")
    shutil.copytree(STATIC / "fonts", site / "fonts", dirs_exist_ok=True)   # declared in page.css and index.html
    copy_app_files(site, stamp)
    (site / "app.js").write_text(app_js)
    write_figures(site)   # what each figure was tested on, for a place's page: before the pages are drawn with it
    write_preview(site, results, tiles, root, spot_cards, cards_v)   # the redesign preview at preview/, beside the live pages; after the scripts it loads
    feeds = (site / "data" / "alerts.json").is_file()   # write_feeds writes them from it, after the spot pages
    home = PAGE_META.sub(lambda m: page_meta(HOME_TITLE, DESCRIPTION, root, root, base="./", share_title=HOME_SHARE_TITLE, share_description=HOME_SHARE_WORDS,
                                             feed=("feed.xml", f"{BRAND} · every spot") if feeds else None), template, count=1)
    five = [(pd.Timestamp(day) + pd.Timedelta(days=i)).date().isoformat() for i in range(5)] if day else None
    home = home.replace(LOADING, home_lead(len(results), five, spots_where(results)), 1)
    # The app's own pages: at the site's addresses, or, while the redesign has those (redesign_on), under classic/,
    # each rewritten for where it is (classic_page). write_redesign then writes the site's addresses, below.
    redesign = redesign_on()
    shutil.rmtree(site / "classic", ignore_errors=True)   # none left behind when the switch goes off
    app, placed = (site / "classic", classic_page) if redesign else (site, lambda page: page)
    app.mkdir(exist_ok=True)
    (app / "index.html").write_text(placed(with_counter(home, token)))
    (app / "saved").mkdir(exist_ok=True)
    (app / "saved" / "index.html").write_text(placed(with_counter(saved_page(template, root), token)))
    (app / "plan").mkdir(exist_ok=True)
    (app / "plan" / "index.html").write_text(placed(with_counter(plan_page(template, root), token)))
    (site / "data").mkdir(exist_ok=True)
    shutil.copy(PLACES, site / "data" / "places.json")   # before the data page, which lists data/
    shutil.copy(WATERS, site / "data" / "waters.json")
    shutil.copy(POSTCODES, site / "data" / "postcodes.json")
    shutil.copy(PLACES_SCOTLAND, site / "data" / "places_scotland.json")
    shutil.rmtree(site / "spot", ignore_errors=True)   # a spot dropped from spots.csv loses its page
    tops = prerender_spots(site, root)
    issued = built_issue_time(site)   # the time the built answers are as at (the note without scripts)
    with_about_place(site, results, tops, issued)   # About's opening: a place's photo and five days, from its prerendered page
    ids = []
    for r in results:
        if not SPOT_ID.fullmatch(str(r["id"])):
            log.warning("spot id %r is not letters, digits and hyphens: no page of its own, it keeps ?spot=", r["id"])
            continue
        (site / "spot" / r["id"]).mkdir(parents=True, exist_ok=True)   # also holds its sign, profile and feed, whoever has its page
        (app / "spot" / r["id"]).mkdir(parents=True, exist_ok=True)
        (app / "spot" / r["id"] / "index.html").write_text(placed(with_counter(spot_page(template, r, root, tops.get(r["id"]),
            (f"cards/spot/{r['id']}.jpg?v={cards_v}", spot_cards[r["id"]]) if r["id"] in (spot_cards or {}) else None, feeds,
            issued=issued), token)))
        write_sign(site, r, root, token)   # spot/<id>/sign/, and the QR code the live sign shows
        ids.append(r["id"])
    paged = [r for r in results if r["id"] in set(ids)]
    # river/<slug>/ and river/index.json, before the place pages are drawn with their link to their river
    write_notebook(site, token, root)   # before the river pages: their passport links to it (notebook/index.json)
    river_rows = write_river_pages(site, token, root, generated, overflow_page_ids(site, paged)) if rivers else []
    if redesign:
        write_redesign(site, results, root, spot_cards, cards_v, token, feeds, actions)
        write_classic_moved(site, ids)
    write_spill_durations(site, paged)   # data/research/spill_durations*, before the profiles that show them and the data page
    write_profiles(site, paged, token, root=root)   # spot/<id>/profile/, from data/upstream/
    overflow_ids = write_overflow_pages(site, paged, token, root=root, generated=generated)   # overflow/<id>/, from the same files
    water_ids = write_water_pages(site, {"england": coastal, "wales": wales, "scotland": scotland, "ireland": ireland,
                                         "northern_ireland": northern_ireland}, token, root=root, spots=paged, venues=venues, places=places)   # water/<id>/, the coverage page's rows
    from dipcast import water_pages
    venue_ids = [v["id"] for v in [*(venues or []), *(places or [])] if (site / water_pages.FOLDER / v["id"] / "index.html").exists()]
    wildlife_page = write_wildlife_page(site, paged, {"england": coastal, "wales": wales}, water_ids, token, root)
    chosen = write_choose_map(site, token, root, actions_url())   # choose/, off unless DIPCAST_CHOOSE_MAP=1: after the place and water pages, whose files it reads
    lake_slugs = write_lake_pages(site, paged, token, root)   # lake/, off unless DIPCAST_LAKE_PAGES=1
    guides = write_region_guides(site, paged, token, root, day)   # guide/, off unless DIPCAST_REGION_GUIDES=1
    field_guide = write_field_guide(site, token, root)   # field-guide/, off unless DIPCAST_FIELD_GUIDE=1
    warm_up = write_warmup(site, results, token, root)   # warm-up/, off unless DIPCAST_WARMUP=1
    write_every_spot(site, paged, root, token, river_rows, waters=len(water_ids), lakes=bool(lake_slugs), guides=guides)   # spots.html, the spots' pages as plain links
    n_ratings = write_ratings(site, coastal, wales, paged, root, token, water_ids)   # ratings.html, this year's ratings against last year's
    write_feeds(site, results, root)   # feed.xml, feed/, spot/<id>/feed.xml: after spot/ is written, before the data page lists them
    (site / "sitemap.xml").write_text(sitemap(root, ids, day or pd.Timestamp.now(tz="Europe/London").date().isoformat(),
                                              extra=(["support.html"] if support else []) + (["ratings.html"] if n_ratings else [])
                                              + (["wildlife/"] if wildlife_page else []) + (["water/", "beaches/"] if water_ids else [])
                                              + (["choose/"] if chosen else []) + (["lake/"] + [f"lake/{s}/" for s in lake_slugs] if lake_slugs else []) + [f"guide/{s}/" for s, _ in guides] + field_guide + warm_up + (["discover/"] + discover_guide_pages() if discover_on() else []) + lab_pages(), overflow_ids=overflow_ids,
                                              water_ids=water_ids + venue_ids, river_ids=[r["slug"] for r in river_rows]))
    (site / "404.html").write_text(with_counter(with_phone_nav(not_found_page(root), root), token))
    (site / "robots.txt").write_text(robots(root))
    (site / GOOGLE_VERIFY).write_text(f"google-site-verification: {GOOGLE_VERIFY}")
    (site / ".nojekyll").write_text("")
    write_lakes(site, token, root)   # the satellite lake observations (Research): before the data page, which lists data/research/
    write_upstream_explorer(site)   # upstream-explorer/, only with DIPCAST_UPSTREAM_EXPLORER=1
    write_water_from(site, token, results=results, fetch=True)   # water-from/, only with DIPCAST_WATER_FROM=1
    write_swim_map(site)   # swims/, only with DIPCAST_SWIM_MAP set
    write_lab(site, token)   # the Research Lab's exhibits at lab/, with their own frozen copy of what they read
    write_lab_places(site, results)   # lab/places.json: the places each exhibit holds, for its links back to them
    write_samples(site, token, root, results)   # every EA E. coli sample at a bathing water, from the research export: before the data page lists data/research/
    write_waterhead(site, token, root, results=results)   # Ambleside Action for a Future's Waterhead samples: before the data page lists data/research/
    write_wessex_samples(site, token, root)   # Wessex Water's own river samples at three spots: after Waterhead, whose local-samples.json it adds to
    write_research_catalogue(site, token, root)   # every research record, its verdict and stage: before the data page lists data/research/
    write_sampling_planner(site, token, root)   # where samples are thin, and the sampling simulation's results (Research)
    write_model_scorecard(site, token, root)   # each model's test record and stage: before the data page lists data/research/
    write_lake_temperatures(site)   # data/research/lake-temperatures/, before the data page lists data/
    write_rise_history(site)   # data/research/river_rise_history.json, before the data page lists data/research/
    write_data_page(site, token, root)   # lists what is in data/, so build() writes the data files first
    write_quality_page(site, overflows, generated, token, root=root)
    write_embed(site, actions)
    write_widget(site, token, root)   # "Put SwimSignal on your website": the place picker, preview and code for the card
    write_organisers(site, token, root)
    write_sites(site, token, root)
    write_record(site, token, root)
    if event_pack_on():
        write_event(site, token, root)   # unlisted, and only with the setting on
    write_moved(site)   # the pages folded into others on 8 December 2026: their addresses open the page that holds them
    write_lake_temperatures_page(site, token, root)   # measured lake temperatures (research): the viewer
    write_durations(site, token, root)   # the spill durations viewer, from the files written before the profiles
    write_discover(site, guides, token, root)   # discover/, off unless DIPCAST_DISCOVER=1: last, as it links only the pages there are
    if support:
        add_support_links(site)   # last, so every page written above has its foot
    return len(ids)


# A comment, or a block whose text is kept as written. Whichever opens first wins, so "<!--" inside a script is not
# read as a comment, nor "<script>" inside a comment as a script.
HTML_COMMENT_OR_KEPT = re.compile(r"(<(script|style|textarea|pre)\b.*?</\2\s*>)|<!--.*?-->", re.S | re.I)


def html_without_comments(html: str) -> str:
    """html less its comments. They are notes to whoever writes the pages and no part of what a visitor reads."""
    return HTML_COMMENT_OR_KEPT.sub(lambda m: m.group(1) or "", html)


def lean_assets(site: Path) -> None:
    """The published scripts and stylesheets without their comments, as lean_page does the app page's own: the
    source keeps them. They were 29% of what the redesign's pages' files cost to download (22 December 2026), and
    on a slow phone the pages' largest paint waited behind them. sw.js and vendor/ are left as written. Every
    published page also goes out without its HTML comments."""
    for f in [*site.rglob("*.js"), *site.rglob("*.css")]:
        if f.name == "sw.js" or f.relative_to(site).parts[0] == "vendor":
            continue
        text = f.read_text()
        lean = re.sub(r"\n\s*\n+", "\n", CSS_COMMENT.sub("", text)) if f.suffix == ".css" else js_without_comment_lines(text)
        if lean != text:
            f.write_text(lean)
    for f in site.rglob("*.html"):
        if f.relative_to(site).parts[0] == "vendor":
            continue
        text = f.read_text()
        lean = html_without_comments(text)
        if lean != text:
            f.write_text(lean)


def write_any_point(site: Path, credits: dict, warnings: list[str] | None = None) -> dict | None:
    """site/data/anypoint/: what the page needs to forecast a click away from the listed spots
    (scripts/build_any_point.py). Run after the spot forecasts, from the same overflow table, model
    and rain. A failure leaves the files out and is announced; it never stops the spots publishing.
    It runs after the build's warnings are announced, so its own warning goes into `warnings` (the
    build health's list) as well: from 26 Oct 2026 11:04 UTC it failed at every build for a day
    and only the run's annotation said so.
    Scotland (scotland_trial.anypoint_spec): with DIPCAST_SCOTLAND_ANYPOINT=1 and the trial on, the Scottish rows stay
    in and the build traces taps in Scotland. Otherwise the call is the one before that setting existed."""
    import importlib.util

    from dipcast.model.forecast import _model, spill_probabilities
    try:
        spec = importlib.util.spec_from_file_location("build_any_point", ROOT / "scripts" / "build_any_point.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        model = _model()
        from dipcast import scotland_trial
        from dipcast.scotland_trial import england_only

        def probabilities(ov, days, rain):
            return spill_probabilities(ov, days, model, rain=rain)
        if not config.SCOTLAND_ANYPOINT:   # the default: click-anywhere stays England only
            return mod.build(site, _net(), england_only(_overflows()), probabilities, credits)
        ov = _overflows()
        scotland = scotland_trial.anypoint_spec(ov)
        if scotland is None:   # the trial off, or no Scottish row to trace from: England only, as above
            return mod.build(site, _net(), england_only(ov), probabilities, credits)
        return mod.build(site, _net(), ov, probabilities, credits, scotland=scotland)
    except Exception as e:  # noqa: BLE001 - an addition beside the spots must not sink the site
        warning = f"click-anywhere data not written: {e}"
        announce(warning)
        if warnings is not None:
            warnings.append(warning)
        shutil.rmtree(site / "data" / "anypoint", ignore_errors=True)   # never half a set of files
        return None


def announce(warning: str) -> None:
    """Log a build warning and, on GitHub Actions, raise it as an annotation on the run page."""
    log.warning("%s", warning)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print("::warning title=dipcast build health::" + warning.replace("%", "%25").replace("\n", "%0A"), flush=True)


# The data page, data.html: every file under data/, what it holds, its fields and its licence. The
# words are the page's (src/dipcast/pages/data.html), one table row and one section a file. The
# build fills in each file's size, marks a described file this build did not write, and adds a row
# for any file in data/ the page does not describe, with a build warning, so the list is always
# every file published. REWRITES gains the links to it, to About's embed section and to About's
# example card.
REWRITES += [('href="/data"', 'href="data.html"'), ('href="/about#embed"', 'href="about.html#embed"'),
             ('href="/embed.html?spot=wharfe-burnsall"', 'href="embed.html?spot=wharfe-burnsall"')]
DATA_ROW = re.compile(r'(<tr data-file="([^"]+)">[^\n]*?<td class="num">)[^<]*(</td></tr>)')
MORE_FILES = "<!-- more files -->"


def file_size(n: int) -> str:
    return f"{n / 1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n / 1e3))} kB"


def data_files(data: Path) -> dict[str, int]:
    """Every entry in data/ and its size in bytes; a folder counts whole, as name/."""
    if not data.is_dir():
        return {}
    return {p.name + "/" * p.is_dir(): sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() else p.stat().st_size
            for p in sorted(data.iterdir()) if not p.name.startswith(".")}


def with_data_files(html: str, data: Path) -> tuple[str, list[str]]:
    """The data page with this build's file sizes, and the files it does not describe."""
    files, described = data_files(data), set()

    def size(m: re.Match) -> str:
        described.add(m.group(2))
        return m.group(1) + (file_size(files[m.group(2)]) if m.group(2) in files else "Not in this build") + m.group(3)

    html = DATA_ROW.sub(size, html)
    if MORE_FILES not in html:
        raise ValueError(f"data.html has lost its {MORE_FILES!r} marker, where undescribed files are listed")
    extra = [n for n in files if n not in described]
    name = lambda n: escape(n) if n.endswith("/") else f'<a href="data/{escape(n)}">{escape(n)}</a>'   # a folder has no page
    rows = "".join(f'<tr data-file="{escape(n)}"><td>{name(n)}</td><td>Not described here yet.</td>'
                   f'<td class="num">{file_size(files[n])}</td></tr>\n' for n in extra)
    return html.replace(MORE_FILES, rows, 1), extra


# The overflow layer cut into map tiles: data/overflows/<x>-<y>.json, and
# index.json naming the tiles that have any. The map asks for the tiles in view (index.html, loadOverflows)
# rather than the whole 6.3 MB overflows.geojson, which stays for the data page and the download. Zoom 10:
# on 16 Oct 2026 293 tiles, and a spot's view at zoom 12 needed at most 38 kB of them gzipped (the
# median 8 kB); zoom 9's 89 tiles needed up to 92 kB. The offline copy (sw.js) stores neither.
OVERFLOW_TILE_Z = 10


def overflow_tile(lon: float, lat: float, z: int = OVERFLOW_TILE_Z) -> tuple[int, int]:
    """The Web Mercator (slippy map) tile at zoom z that holds a point, as index.html's ovTile works it out."""
    n, r = 2 ** z, math.radians(max(-85.0511, min(85.0511, lat)))
    y = (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n
    return min(n - 1, max(0, math.floor((lon + 180) / 360 * n))), min(n - 1, max(0, math.floor(y)))


def overflow_spots(upstream: dict[str, list[dict]], results: list[dict]) -> dict[str, list[str]]:
    """{overflow id: [spot ids, nearest first]} for every overflow with a record page, overflow/<id>/: the ones
    write_overflow_pages finds (overflow_reach.gather) in the upstream rows write_upstream writes, at the spots with
    a page. The map's words for an overflow name these spots and link its record (preview/app.js, mountHomeMap)."""
    from dipcast.overflow_reach import gather
    paged = {str(r["id"]): str(r["name"]) for r in results if SPOT_ID.fullmatch(str(r["id"]))}
    found = gather({sid: rows for sid, rows in upstream.items() if rows and str(sid) in paged}, paged)
    return {oid: [s["id"] for s in o["spots"]] for oid, o in found.items()}


RECENT_H = 48        # the map's "Spills in the last 48 hours": a spill that stopped this long before the poll, or less
RECENT_FEED_H = 6.0  # a stop is drawn only from a feed read this recently (ingest.live.FEED_CURRENT_H), at the poll and on the page


def recent_spills(ov: pd.DataFrame, built: pd.Timestamp) -> dict:
    """The index's recent stops (preview/map.js, the recent layer), from the overflow table, which has the poll's time
    (fetched_at) and each feed's last update (feed_updated_at); the map's own file carries neither for a live overflow.
    {"polled_at", "recent_h", "feed_h", "recent": [[site_id, lat, lon, minutes from the stop to the poll, minutes from
    the feed's last update to the poll]], "recent_unread"}. Minutes are rounded up, so on the page a stop and a feed
    look older, never newer, than they are. Fails closed: a stop is listed only where its feed read it as not
    discharging (status 0, has_live, data_state live) with an update at most RECENT_FEED_H hours before the poll and
    not after it, the spill ended at most RECENT_H hours before the poll and not after it, and no later start is on
    record. recent_unread counts the stops in that window left out because their reading is not current. Without one
    poll time that is valid, not after `built` and at most RECENT_FEED_H hours before it, there is no list at all:
    {"recent_withheld": why}, and the page says so."""
    def utc(col):
        return pd.to_datetime(ov[col], utc=True, errors="coerce") if col in ov else pd.Series(pd.NaT, index=ov.index, dtype="datetime64[ns, UTC]")
    built = built.tz_convert("UTC")
    polls = utc("fetched_at").dropna()
    if polls.empty:
        return {"recent_withheld": "no poll time"}
    polled = polls.max()
    if polled > built:
        return {"recent_withheld": "poll time after the build"}
    if built - polled > pd.Timedelta(hours=RECENT_FEED_H):
        return {"recent_withheld": "poll older than the feed limit"}
    end, start, fed = utc("latest_event_end"), utc("latest_event_start"), utc("feed_updated_at")
    window = end.notna() & (end <= polled) & (polled - end <= pd.Timedelta(hours=RECENT_H)) & ~(start.notna() & (start > end))
    current = (ov["status"].eq(0) & ov.get("has_live", pd.Series(False, index=ov.index)).eq(True)
               & ov.get("data_state", pd.Series(None, index=ov.index)).eq("live")
               & fed.notna() & (fed <= polled) & (polled - fed <= pd.Timedelta(hours=RECENT_FEED_H)))
    lat, lon = pd.to_numeric(ov["lat"], errors="coerce"), pd.to_numeric(ov["lon"], errors="coerce")
    placed = lat.notna() & lon.notna() & np.isfinite(lat) & np.isfinite(lon)
    up = lambda d: int(np.ceil(d.total_seconds() / 60))
    rows = sorted([str(ov.at[k, "site_id"]), round(float(lat[k]), 3), round(float(lon[k]), 3), up(polled - end[k]), up(polled - fed[k])]
                  for k in ov.index[window & current & placed])
    unread = int((window & ~current & ov["status"].ne(1) & placed).sum())
    return {"polled_at": polled.strftime("%Y-%m-%dT%H:%M:%SZ"), "recent_h": RECENT_H, "feed_h": RECENT_FEED_H,
            "recent": rows, "recent_unread": unread}


def feed_times(ov: pd.DataFrame, built: pd.Timestamp) -> dict[str, str]:
    """Each overflow's feed's last update, for its feature on its map tile (preview/model.js mapMark, mapLine): the
    map draws an overflow as a current "not discharging" only while this is at most six hours before the device's
    clock. overflows.geojson carries it on stale overflows alone, to keep that file small. As "YYYY-MM-DDTHH:MMZ",
    rounded down to the minute, so it never looks newer than it is. A time that cannot be read, or one after the build,
    is left out, and the map then says there is no current reading."""
    if "feed_updated_at" not in ov or "site_id" not in ov:
        return {}
    fed = pd.to_datetime(ov["feed_updated_at"], utc=True, errors="coerce")
    ok = fed.notna() & (fed <= built.tz_convert("UTC"))
    return {str(ov.at[k, "site_id"]): fed[k].floor("min").strftime("%Y-%m-%dT%H:%MZ") for k in ov.index[ok]}


def write_overflow_tiles(site: Path, geo: dict, spots: dict[str, list[str]] | None = None, recent: dict | None = None,
                         fed: dict[str, str] | None = None) -> int:
    """data/overflows/: geo's features by tile, and index.json with the zoom, the tiles and the credits. spots:
    overflow_spots, put on each overflow's feature on its tile as "spots" (the whole file, overflows.geojson, is
    written before and does not carry them). recent: recent_spills, put in the index as it is; without it the index has
    no recent stops. fed: feed_times, put on each feature on its tile as "feed_updated_at" where it has none; without
    it the map draws no overflow as a current "not discharging". Returns the number of tiles."""
    out = site / "data" / "overflows"
    shutil.rmtree(out, ignore_errors=True)   # a tile that has lost its overflows goes
    out.mkdir(parents=True)
    tiles: dict[tuple[int, int], list] = {}
    spots, fed = spots or {}, fed or {}
    for f in geo["features"]:
        lon, lat = f["geometry"]["coordinates"][:2]
        if not (math.isfinite(lon) and math.isfinite(lat)):   # nowhere on the map
            continue
        sid = str(f["properties"].get("site_id") or "")
        at, t = spots.get(sid), (None if f["properties"].get("feed_updated_at") else fed.get(sid))
        if at or t:   # a copy, so the feature the whole file was written from is left as it was
            f = {**f, "properties": {**f["properties"], **({"spots": at} if at else {}), **({"feed_updated_at": t} if t else {})}}
        tiles.setdefault(overflow_tile(lon, lat), []).append(f)
    for (x, y), feats in tiles.items():
        (out / f"{x}-{y}.json").write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":"), default=str))
    # The overflows discharging at the poll, as [lat, lon] to three places (about 100 m), and how many have a live
    # reading at all: the map draws these at any zoom, so the country's spills show without reading a tile
    # (preview/map.js, homeOverflows). Only a current discharge counts: status 1 on a feed that is not stale.
    placed = [f for fs in tiles.values() for f in fs]
    live = [f for f in placed if f["properties"].get("has_live") and f["properties"].get("data_state", "live") == "live"]
    now = sorted([round(f["geometry"]["coordinates"][1], 3), round(f["geometry"]["coordinates"][0], 3)]
                 for f in live if f["properties"].get("status") == 1)
    (out / "index.json").write_text(json.dumps({"z": OVERFLOW_TILE_Z, "tiles": [f"{x}-{y}" for x, y in sorted(tiles)],
                                                "live": len(live), "discharging": now, **(recent or {}),
                                                **({"credits": geo["credits"]} if geo.get("credits") else {})}))
    return len(tiles)


def iso_or_str(v) -> str:
    """json.dumps' default for a place's files: a time as ISO 8601 with its zone ("2026-12-20T15:31:00+00:00"), which
    the page needs to call a reading current (preview/model.js feedNow); str() would give a space for the T, and the
    page would then say there is no current reading. Anything else as str, as before."""
    if isinstance(v, (pd.Timestamp, dt.datetime)):
        return v.isoformat()
    return str(v)


def write_upstream(site: Path, upstream: dict[str, list[dict]], generated: pd.Timestamp, credits: dict) -> int:
    """data/upstream/<id>.json: every monitored overflow upstream of a spot, most reach first, with the
    fields the organisers' page lists. spots.json keeps the KEEP_CONTRIBUTORS that matter most this week,
    which left the page's table partial at 42 of 105 spots on 4 Oct 2026; one file per spot, loaded on
    demand, keeps spots.json the size it was (measured on 4 Oct 2026: 1,720 overflows at 81 spots, 506 kB
    before each file's 2 kB of credits; the largest, Warleigh Weir's 185, 55 kB). Reach does not
    change with the weather, so an event weeks away is best judged on it. A spot whose id cannot be a
    file name, or with nothing upstream, gets no file. Returns the number written."""
    out = site / "data" / "upstream"
    shutil.rmtree(out, ignore_errors=True)   # no file left from a spot that has gone
    out.mkdir(parents=True)
    n = 0
    for sid, rows in upstream.items():
        if not rows or not SPOT_ID.fullmatch(str(sid)):
            continue
        listed = sorted(({k: r.get(k) for k in UPSTREAM_FIELDS} | {k: r[k] for k in ("no_end_since",) if r.get(k)} for r in rows), key=lambda r: -(r["weight"] or 0.0))
        (out / f"{sid}.json").write_text(json.dumps({"id": sid, "generated_at": generated.isoformat(), "overflows": listed,
                                                     "credits": credits}, separators=(",", ":"), default=iso_or_str))
        n += 1
    return n


# The river each spot's forecast traced upstream (src/dipcast/trace.py), drawn on its map at zoom 10 or
# more: data/spot/<id>-trace.json, beside the spot's own file, which sw.js stores it with. `lines` are
# encoded polylines (trace.encode); `overflows` the monitored overflows counted on them, [site_id, lat, lon];
# `cut_ends` where the trace stops a river that goes on, at max_upstream_km, [lat, lon] (trace.cut_ends).
TRACE_MAX_BYTES = 50_000   # a trace file's limit; Warleigh Weir's, with the most overflows, is the largest


def write_traces(site: Path, traces: dict[str, list[str]], upstream: dict[str, list[dict]], generated: pd.Timestamp,
                 credits: dict, cuts: dict[str, list[list[float]]] | None = None) -> dict:
    """data/spot/<id>-trace.json for each spot with a traced river and an id that can be a file name.
    Returns the number written and the largest file's size; a file over TRACE_MAX_BYTES is announced."""
    out = site / "data" / "spot"
    out.mkdir(parents=True, exist_ok=True)
    n, largest = 0, (None, 0)
    for sid, lines in traces.items():
        if not lines or not SPOT_ID.fullmatch(str(sid)):
            continue
        ovs = [[o.get("site_id"), round(o["lat"], 5), round(o["lon"], 5)] for o in upstream.get(sid, [])
               if o.get("lat") is not None and o.get("lon") is not None]
        body = json.dumps({"id": sid, "generated_at": generated.isoformat(), "max_upstream_km": config.MAX_UPSTREAM_KM,
                           "simplified_m": SIMPLIFY_M, "lines": lines, "overflows": ovs,
                           **({"cut_ends": cuts.get(sid) or []} if cuts is not None else {}), "credits": credits},
                          separators=(",", ":"), default=str)
        (out / f"{sid}-trace.json").write_text(body)
        n += 1
        if len(body) > largest[1]:
            largest = (sid, len(body))
    if largest[1] > TRACE_MAX_BYTES:
        announce(f"{largest[0]}'s upstream trace is {largest[1] / 1e3:.0f} kB, over {TRACE_MAX_BYTES / 1e3:.0f} kB: "
                 "simplify it more (trace.SIMPLIFY_M)")
    return {"written": n, "largest": largest[0], "largest_bytes": largest[1]}


# What every view of the app loads first is spots.json without the fields only a spot's own page
# shows: its overflows (contributors) and its practical guide. On 6 Oct 2026 they were 52% of
# spots.json (39% and 13%), and taking them out cut the file from 115 kB to 36 kB gzipped. The
# spot's page asks for its own data/spot/<id>.json. spots.json itself stays whole, for anyone who
# reads it, for the organisers' page and the decision record, and for scripts/alerts.js. The lab
# results an organisation sent (measured) are a spot page's alone too.
DETAIL_FIELDS = ("contributors", "guide", "measured", "linked", "seasonal", "stretches", "sample_history", "lab", "rise_history", "opening", "getting_there", "amenities", "group_samples", "local_samples", "outdoors", "rain_timeline", "wildlife", "water_season", "lake_season", "water_dates", "how_today", "webcam", "around_map")   # lake_season: a lake's level against the same weeks in past years (water_season.lake_block); water_season: the reading against the same weeks in past years (water_season.py); linked: spot_links, the Nearby card's; seasonal: past spills by month; stretches: an outing's finish (stretches.py); sample_history: the link to every EA sample (attach_sample_history); rain_timeline: the Rain tile's days (rain_timeline.py); wildlife: the Wildlife recorded nearby tile (wildlife.py)


def reach_by_company(contributors: list[dict]) -> list[list]:
    """Whose overflows a spot's are, by their reach: [[company, share of the summed weight], ...], the largest
    first, shares to three places. The lite file keeps this in place of the contributors, for Plan a swim's
    evidence line (evidence.js, evidenceCoverage), which tells the company the spill model learned from apart
    from the rest. An overflow with no company counts as "unknown". [] with no weight."""
    by: dict[str, float] = {}
    for c in contributors or []:
        by[c.get("company") or "unknown"] = by.get(c.get("company") or "unknown", 0.0) + float(c.get("weight") or 0)
    total = sum(by.values())
    return [] if total <= 0 else [[k, round(w / total, 3)] for k, w in sorted(by.items(), key=lambda kv: -kv[1])]


def write_app_data(site: Path, doc: dict) -> int:
    """data/spots-lite.json, spots.json (doc) without DETAIL_FIELDS, and data/spot/<id>.json with them,
    one file a spot. A lite spot names its file in `detail_file`, relative to data/, and gives whose its
    overflows are in `reach_by_company` (reach_by_company), where it has any, and its guide's first fact for boats and
    boards in `boat_note` (guides.boat_note), where it has one. A spot whose id
    cannot be a file name keeps every field in the lite file. Returns the number of spot files."""
    out = site / "data" / "spot"
    shutil.rmtree(out, ignore_errors=True)   # no file left from a spot that has gone
    out.mkdir(parents=True)
    lite = []
    for s in doc["spots"]:
        if not SPOT_ID.fullmatch(str(s["id"])):
            lite.append(s)
            continue
        detail = {k: s[k] for k in DETAIL_FIELDS if k in s}
        (out / f"{s['id']}.json").write_text(json.dumps({"id": s["id"], "generated_at": doc["generated_at"], **detail,
                                                         "credits": doc.get("credits")}, separators=(",", ":"), default=str))
        lite.append({**{k: v for k, v in s.items() if k not in DETAIL_FIELDS}, "detail_file": f"spot/{s['id']}.json",
                     **({"reach_by_company": by} if (by := reach_by_company(s.get("contributors"))) else {}),
                     **({"boat_note": note} if (note := boat_note(s.get("guide"))) else {}),   # Plan a swim's list, for a boat or a board
                     **({"season": season} if (season := season_note(s.get("guide"))) else {}),   # and when it is closed, or who may swim
                     **({"danger_note": danger} if (danger := danger_note(s.get("guide"))) else {})})   # dangers in the water, above the forecast
    # generated_at first: the push Worker reads only the file's first 4 KB for it (push/src/dispatch.js).
    (site / "data" / "spots-lite.json").write_text(json.dumps({"generated_at": doc["generated_at"], **doc, "spots": lite},
                                                              separators=(",", ":"), default=str))
    return len(doc["spots"]) - sum(1 for s in lite if "detail_file" not in s)


def write_data_page(site: Path, token: str | None = None, root: str | None = None) -> list[str]:
    """data.html, from the files in site/data. Returns the ones it does not describe."""
    page = (STATIC / "data.html").read_text()
    for a, b in REWRITES:
        page = page.replace(a, b)
    page, extra = with_data_files(page, site / "data")
    page = with_feed_list(page, site)
    if extra:
        announce(f"data.html does not describe {', '.join(extra)}: listed without a description. "
                 "Add a row and a section for each to src/dipcast/pages/data.html")
    (site / "data.html").write_text(with_counter(with_share_meta(page, "data.html", root or site_url()), token))
    return extra


# The embed, embed.html?spot=<id>: one spot's card for a club's or a council's page (embed.js says
# what is on it). Its scripts are asked for at ?v=<a hash of them>, so that a card and its level
# rules come from one build, as the app's do (VERSIONED_SCRIPTS). It has no page-view counter: inside
# another site's page it could not see a visitor's choice not to be counted, which is kept on this one.
# It may count itself being shown, by the action counter's own rules (embed_count_on, off unless switched on).
EMBED = TEMPLATE.parent / "embed.html"
EMBED_FILES = ("levels.js", "eatoday.js", "preview/model.js", "embed.js")   # eatoday.js: official advice; model.js: the water temperature's words
EMBED_SCRIPTS = tuple(f'<script src="{f}"></script>' for f in EMBED_FILES)


def write_embed(site: Path, actions: str | None = None) -> str:
    """embed.html and embed.js beside the app (which has levels.js, page.css, the fonts and preview/model.js).
    actions: the action counter's address, put in the card's head only with embed_count_on(). Returns the scripts'
    version."""
    h = hashlib.sha256()
    for f in EMBED_FILES:
        h.update((TEMPLATE.parent / f).read_bytes())
    v = h.hexdigest()[:8]
    page = EMBED.read_text()
    for tag in EMBED_SCRIPTS:
        if tag not in page:
            raise ValueError(f"embed.html has lost {tag}, which the build versions")
        page = page.replace(tag, tag.replace('.js"', f'.js?v={v}"'), 1)
    if actions and embed_count_on():
        page = page.replace("</head>", ACTIONS_META.format(url=escape(actions)) + "</head>", 1)
    shutil.copy(TEMPLATE.parent / "embed.js", site / "embed.js")
    (site / "embed.html").write_text(page)
    return v


# The organisers' page, organisers.html: a prose page for event organisers (organisers.js says what is
# on it), with its scripts versioned as the embed's are. And a sign to print for every spot with a page,
# spot/<id>/sign/, with the QR code made here (src/dipcast/signs.py); the same code as a file,
# spot/<id>/qr.svg, is what the live sign (embed.html?spot=<id>&screen) shows. None of them is in the
# offline copy (sw.js): they are used at a desk or on a screen with a connection, ahead of the swim, and
# the live sign must show the newest forecast, so storing them would only make every visitor's offline
# copy larger. A sign asks search engines to leave it out, and the sitemap lists only the organisers' page.
ORGANISERS = TEMPLATE.parent / "organisers.html"
REWRITES += [('href="/organisers.html"', 'href="organisers.html"')]   # About links it
REWRITES += [('href="/widget.html"', 'href="widget.html"')]   # About and For organisations link it
REWRITES += [('href="/privacy#tips"', 'href="privacy.html#tips"')]   # the support page links it
# The organisers' page loads lists.js and sites.js too, for "Make a sites link" (sites.js, maker).
ORGANISERS_SCRIPTS = ("levels.js", "lists.js", "eatoday.js", "spotdate.js", "organisers.js", "sites.js")   # eatoday.js: official advice; spotdate.js: the calendar file and date alerts


def write_scripted_page(site: Path, name: str, scripts: tuple[str, ...], own: tuple[str, ...],
                        token: str | None = None, root: str | None = None) -> str:
    """A prose page from src/dipcast/site/<name> that reads spots.json with its own scripts, written
    beside the app with its scripts at ?v=<hash of the scripts>, as the embed's are, so the page and its
    level rules always come from one build. own: the scripts this page brings (the app's, levels.js,
    lists.js and evidence.js, are copied with it). Returns the scripts' version."""
    h = hashlib.sha256()
    for f in scripts:
        h.update((TEMPLATE.parent / f).read_bytes())
    v = h.hexdigest()[:8]
    page = (TEMPLATE.parent / name).read_text()
    for f in scripts:
        tag = f'<script src="{f}"></script>'
        if tag not in page:
            raise ValueError(f"{name} has lost {tag}, which the build versions")
        page = page.replace(tag, f'<script src="{f}?v={v}"></script>', 1)
    for f in own:
        shutil.copy(TEMPLATE.parent / f, site / f)
    (site / name).write_text(with_counter(with_share_meta(page, name, root or site_url()), token))
    return v


# "Put SwimSignal on your website", widget.html: a prose page where a club, a centre or an event picks a place, sees the
# card as it will look (in an iframe with &preview, so the builder's own preview is never counted) and copies the code
# (widget.js). It reads spots-lite.json, which the card itself reads. In the sitemap; not in the offline copy.
WIDGET_SCRIPTS = ("widget.js",)


def write_widget(site: Path, token: str | None = None, root: str | None = None) -> str:
    return write_scripted_page(site, "widget.html", WIDGET_SCRIPTS, WIDGET_SCRIPTS, token, root)


def write_organisers(site: Path, token: str | None = None, root: str | None = None) -> str:
    """organisers.html and organisers.js beside the app (which has levels.js, lists.js and spots.json).
    Returns the scripts' version."""
    return write_scripted_page(site, "organisers.html", ORGANISERS_SCRIPTS, ("organisers.js", "sites.js"), token, root)


# The sites view, sites.html#spots=a,b&name=...: several spots on one page, each with its five days, for a
# centre, a club or a council to print before a session (sites.js). And the decision record,
# record.html#spot=<id>&day=YYYY-MM-DD: one A4 page for one spot and one day, to attach to a written
# go/no-go decision (record.js). Both reuse organisers.js's words, so they load it, and printed.js gives both
# their issue id and data credits. Neither is in the offline copy, for the organisers' page's reasons, and
# the sitemap lists both, as it lists that page.
SITES_SCRIPTS = ("levels.js", "lists.js", "organisers.js", "printed.js", "eatoday.js", "sites.js")   # eatoday.js: official advice
RECORD_SCRIPTS = ("levels.js", "evidence.js", "organisers.js", "printed.js", "eatoday.js", "brief.js", "record.js")   # eatoday.js: official advice; brief.js: the version and a read tick


def write_sites(site: Path, token: str | None = None, root: str | None = None) -> str:
    return write_scripted_page(site, "sites.html", SITES_SCRIPTS, ("organisers.js", "printed.js", "sites.js"), token, root)


# Satellite lake observations (docs/LAKE-OBSERVATIONS-CONTRACT-v1.md; the Research page links to the viewer). The
# research side exports one file, data/research/lake_observations.v1.json (scripts/export_lake_observations.py, from
# the satellite tests' caches: no imagery is fetched by the build). The site splits it: data/research/lakes.json, every
# lake without its readings and lab values, for the viewer's list; data/research/lake/<lake_id>.json, one lake whole,
# fetched when it is picked. A file of another schema, or another major version, is not published: the viewer then
# says no observations are published, rather than read fields it does not know.
LAKE_OBSERVATIONS = config.ROOT / "data" / "research" / "lake_observations.v1.json"
LAKE_SCHEMA, LAKE_MAJOR = "swimsignal.lake-observations", "1"
LAKE_HEAVY = ("series", "lab")   # per lake, only in its own file


def write_lake_observations(site: Path, path: Path = LAKE_OBSERVATIONS) -> dict:
    """data/research/lakes.json and data/research/lake/<id>.json from the research export, or lakes.json saying
    none are published (`available` false, with why). Returns the build's health entry."""
    out = site / "data" / "research"   # shared with the other research observations: only this file's own are replaced
    shutil.rmtree(out / "lake", ignore_errors=True)
    (out / "lake").mkdir(parents=True)
    why = None
    if not path.is_file():
        why = "no export in this build"
    else:
        doc = json.loads(path.read_text())
        if doc.get("schema") != LAKE_SCHEMA or str(doc.get("version", "")).split(".")[0] != LAKE_MAJOR:
            why = f"export is {doc.get('schema')} {doc.get('version')}, not {LAKE_SCHEMA} {LAKE_MAJOR}.x"
    if why:
        (out / "lakes.json").write_text(json.dumps({"schema": LAKE_SCHEMA, "available": False, "why": why}))
        return {"available": False, "why": why}
    lakes = [x for x in doc["lakes"] if SPOT_ID.fullmatch(str(x.get("lake_id", "")))]
    for x in lakes:
        (out / "lake" / f"{x['lake_id']}.json").write_text(json.dumps(x, separators=(",", ":")))
    index = {**{k: v for k, v in doc.items() if k != "lakes"}, "available": True,
             "lakes": [{k: v for k, v in x.items() if k not in LAKE_HEAVY} | {"n_series": len(x.get("series") or []), "n_lab": len(x.get("lab") or [])}
                       for x in lakes]}
    (out / "lakes.json").write_text(json.dumps(index, separators=(",", ":")))
    return {"available": True, "lakes": len(lakes), "skipped_ids": len(doc["lakes"]) - len(lakes), "version": doc["version"],
            "processing": (doc.get("processing") or {}).get("version")}


# Real Sentinel-2 pictures of the pilot sites' usable scenes (#550, docs/LAKE-IMAGERY-CONTRACT-v1.md), made by
# scripts/satellite_imagery.py in the satellite pilot workflow: the manifest and its PNGs, copied as they are.
LAKE_IMAGERY = config.ROOT / "data" / "research" / "lake_imagery.v1.json"
LAKE_IMAGERY_DIR = config.ROOT / "data" / "research" / "lake-img"
LAKE_IMAGERY_SCHEMA = "swimsignal.lake-imagery"


def write_lake_imagery(site: Path, path: Path = LAKE_IMAGERY, images: Path = LAKE_IMAGERY_DIR) -> dict:
    """data/research/lake_imagery.json and data/research/lake-img/, or the manifest saying none are published."""
    out = site / "data" / "research"
    out.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(out / "lake-img", ignore_errors=True)
    doc = json.loads(path.read_text()) if path.is_file() else None
    if doc is None or doc.get("schema") != LAKE_IMAGERY_SCHEMA or str(doc.get("version", "")).split(".")[0] != "1":
        why = "no imagery in this build" if doc is None else f"manifest is {doc.get('schema')} {doc.get('version')}"
        (out / "lake_imagery.json").write_text(json.dumps({"schema": LAKE_IMAGERY_SCHEMA, "available": False, "why": why}))
        return {"available": False, "why": why}
    if images.is_dir():
        shutil.copytree(images, out / "lake-img")
    (out / "lake_imagery.json").write_text(json.dumps({**doc, "available": True}, separators=(",", ":")))
    return {"available": True, "scenes": sum(len(x["scenes"]) for x in doc["sites"]), "version": doc["version"]}


def write_lakes(site: Path, token: str | None = None, root: str | None = None) -> str:
    """lakes.html and lakes.js beside the app, and the observations they read. Returns the scripts' version."""
    write_lake_observations(site)
    write_lake_imagery(site)
    return write_scripted_page(site, "lakes.html", ("lakes.js",), ("lakes.js",), token, root)


# The upstream explorer (docs/UPSTREAM-EXPLORER-2026-12.md): an experiment, published only with
# DIPCAST_UPSTREAM_EXPLORER=1. Its page is asked not to be listed, no page links to it, and it is not in the sitemap or
# the offline copy. It reads the demonstration's saved records and its rules for reading them; the build fetches nothing.
UPSTREAM_EXPLORER_PAGE = TEMPLATE.parent / "upstream-explorer"
UPSTREAM_DEMO = ROOT / "prototypes" / "upstream-history-2026-12"


def write_upstream_explorer(site: Path, on: bool | None = None) -> int:
    """upstream-explorer/ beside the app, or, switched off, no such folder. Returns the number of files."""
    out = site / "upstream-explorer"
    shutil.rmtree(out, ignore_errors=True)   # nothing left from a build that had it on
    if not (config.UPSTREAM_EXPLORER if on is None else on):
        return 0
    (out / "data").mkdir(parents=True)
    files = [(f, out / f.name) for f in sorted(UPSTREAM_EXPLORER_PAGE.iterdir()) if f.is_file()] + [(UPSTREAM_DEMO / "upstream.js", out / "upstream.js")]
    files += [(f, out / "data" / f.name) for f in sorted((UPSTREAM_DEMO / "data").glob("*.json")) if not f.name.endswith(".history.json")]
    for a, b in files:
        shutil.copyfile(a, b)
    return len(files)


# "Where your water comes from" (docs/WATER-FROM-2026-12.md): the land that drains to a place and one past storm,
# published only with DIPCAST_WATER_FROM=1. Its data is made by hand (scripts/make_water_from.py); the build asks for
# nothing. No page links to it yet, and it is not in the sitemap.
WATER_FROM_PAGE = TEMPLATE.parent / "water-from"
WATER_FROM_DATA = ROOT / "data" / "research" / "water_from"


def water_from_on(on: bool | None = None) -> bool:
    return os.environ.get("DIPCAST_WATER_FROM", "").strip() == "1" if on is None else on


def attach_water_from(results: list[dict], on: bool | None = None) -> int:
    """`water_from` on each place that has a water-from/ page, so its own page links there. Returns how many."""
    ids = set()
    if water_from_on(on):
        import water_from
        for f in WATER_FROM_DATA.glob("*.v1.json"):
            doc = json.loads(f.read_text())
            if water_from.newest(doc, config.STATE):   # no storm, no page yet, so no link
                ids.add(doc["place"]["id"])
    for r in results:
        if r["id"] in ids:
            r["water_from"] = True
    return sum(r["id"] in ids for r in results)


def write_water_from(site: Path, token: str | None = None, on: bool | None = None, results: list[dict] | None = None,
                     fetch: bool = False) -> int:
    """water-from/ beside the app, or, switched off, no such folder. Returns the number of places. With `fetch` (a
    real build), a place whose river has had a big rise gets its newer storm first (water_from.refresh)."""
    out = site / "water-from"
    shutil.rmtree(out, ignore_errors=True)   # nothing left from a build that had it on
    if not water_from_on(on):
        return 0
    import water_from   # scripts/water_from.py: only when the page is on
    (out / "data").mkdir(parents=True)
    for name in ("water.js", "water.css"):
        shutil.copyfile(WATER_FROM_PAGE / name, out / name)
    # A link preview, which the page's own file has not: its title and description with the site's card.
    html, root = (WATER_FROM_PAGE / "index.html").read_text(), site_url()
    title, desc = PAGE_TITLE.search(html), CHOOSE_HEAD.search(html)
    if root and title and desc:
        said = re.search(r'content="([^"]*)"', desc.group(0)).group(1)
        head = page_meta(unescape(title.group(1)), unescape(said), f"{root}water-from/", root)
        html = CHOOSE_HEAD.sub(lambda _: head, html, count=1)
    (out / "index.html").write_text(with_counter(html, token))
    places = sorted(WATER_FROM_DATA.glob("*.v1.json"))
    by_id = {r["id"]: r for r in results or []}
    docs = [json.loads(f.read_text()) for f in places]
    made = 0
    if fetch:
        made = water_from.refresh(docs, config.STATE)
    shown = 0
    for f, doc in zip(places, docs, strict=True):
        storm = water_from.newest(doc, config.STATE)
        if storm is None:   # no big rise recorded here yet: the place has no page until it has one
            continue
        doc = water_from.with_storm(doc, storm)
        r = by_id.get(doc["place"]["id"])
        if r:   # the advice the place's own page carries, as this build has it (water.js, adviceHtml)
            doc["spot"] = {k: r.get(k) for k in ("classification", "official", "local_advice")}
        (out / "data" / f.name).write_text(json.dumps(doc, separators=(",", ":")))
        picture = f.name.replace(".v1.json", ".webp")
        shutil.copyfile(f.with_name(picture), out / "data" / picture)
        shown += 1
    if made:
        print(f"water-from: {made} newer storm(s) recorded")
    return shown


# The swim map, published only with DIPCAST_SWIM_MAP set (config.SWIM_MAP). It reads and writes the same journal as the
# rest of the site (journal.js), in the browser only. The build fetches nothing for it.
SWIM_MAP_PAGE = TEMPLATE.parent / "swims"


def write_swim_map(site: Path, on: str | None = None) -> int:
    """swims/ beside the app, or, switched off, no such folder. Returns the number of files."""
    out, on = site / "swims", config.SWIM_MAP if on is None else on
    shutil.rmtree(out, ignore_errors=True)   # nothing left from a build that had it on
    if not on:
        return 0
    shutil.copytree(SWIM_MAP_PAGE, out)
    if on == "all":
        page = out / "index.html"
        page.write_text(page.read_text().replace('data-parts="map lakes picture"', 'data-parts="map lakes year picture print"'))
    return sum(1 for f in out.rglob("*") if f.is_file())


# The Research Lab (docs/RESEARCH-LAB-LIVE-2026-11.md): exploratory exhibits on data already read, written and run
# from prototypes/research-lab/, where they read data/research/ as committed. Here the whole folder goes to lab/ as
# it is, less its screenshots and notes, with a frozen copy of the research files it reads in lab/data/; the build
# fetches nothing. Search engines may list the pages (Ethan, 1 Nov 2026): any "noindex" left in an exhibit is
# dropped here, and lab_pages puts every page in the sitemap.
LAB = ROOT / "prototypes" / "research-lab"
LAB_DATA = ("ecoli_evidence.v1.json", "lake_observations.v1.json", "lake_imagery.v1.json",
            "satellite/pilot_runs.json", "research_catalogue.v1.json", "sampling_planner.v1.json", "lake-img",
            "overflow_ledger.v1.json",   # exhibit 6 (25 Nov 2026); the season file (stage 2) stays out: no page shows it
            "coastal_rain_history.v1.json",   # exhibit 10 (11 Dec 2026): the beach pages' past samples by rain
            "storm_wharfe_2026_12.v1.json",   # exhibit 11 (19 Dec 2026): the Wharfe storm replay, records and one dated forecast
            "sat_observatory.v1.json",        # exhibit 1 section 6 (20 Dec 2026): which satellites could see the lake
            "sat_observatory_days.v1.json")   # (docs/SAT-OBSERVATORY-2026-12.md)
# The overflow ledger's public copy (exhibit 6, 25 Nov 2026): without its company dimension. Ethan decided on 19 Nov 2026
# that the table by company is not shown, and the file's `company` block would be that table at a public URL; the page
# draws no company, so `companies` and each overflow's company index go too. Everything the page reads stays.
LAB_LEDGER = "overflow_ledger.v1.json"
LAB_LEDGER_DROP = ("company", "companies")
LAB_LEDGER_DROP_COLUMNS = ("company",)
LAB_REWRITES = (("../../../data/research/", "../data/"),            # an exhibit's reads, one folder down
                ("../../data/research/", "data/"),                   # the front page's (exhibit 6's cover)
                ("../../../../src/dipcast/pages/page.css", "../../../page.css"),   # a page two folders down (workspace/whatif/)
                ("../../../src/dipcast/pages/page.css", "../../page.css"),   # an exhibit's link to the site's stylesheet
                ("../../src/dipcast/pages/page.css", "../page.css"))         # the front page's
LAB_HEADER = re.compile(r'<header class="top">.*?</header>', re.S)


def lab_pages(lab: Path = LAB) -> list[str]:
    """The Lab's pages as the sitemap gives them, relative to the site's root: lab/, each exhibit's folder, and the
    pages inside an exhibit (LAB_SUBPAGES)."""
    if not (lab / "index.html").is_file():
        return []
    pages = [f"lab/{d.name}/" for d in lab.iterdir() if (d / "index.html").is_file() and d.name not in LAB_UNPUBLISHED]
    pages += [f"lab/{p}/" for p in LAB_SUBPAGES if (lab / p / "index.html").is_file()]
    return ["lab/"] + sorted(pages)


LAB_UNPUBLISHED: tuple[str, ...] = ()   # Lab folders the build leaves out: prototypes not to be published, or listed in the sitemap
# Pages inside an exhibit's folder, linked from that exhibit only: no Lab bar entry or front-page card of their own.
# workspace/whatif/: CATCH-SIM's what-if view, published from 28 Nov 2026 in the Lab only, overflows unnamed (Ethan).
LAB_SUBPAGES = ("workspace/whatif",)


def write_lab(site: Path, token: str | None = None, lab: Path = LAB, research: Path = ROOT / "data" / "research") -> int:
    """lab/: the Research Lab's pages, scripts and exported data, and lab/data/, the research files they read.
    Returns the number of pages, 0 when there is no Lab."""
    out = site / "lab"
    shutil.rmtree(out, ignore_errors=True)
    if not (lab / "index.html").is_file():
        return 0
    # workspace/whatif/: the catchment workspace's what-if view (CATCH-SIM, docs/CATCH-SIM-2026-12.md), published from
    # 28 Nov 2026 in the Lab only, linked from exhibit 4 alone, with overflows shown as "overflow A", "overflow B", ...
    # (Ethan's decision; docs/WHATIF-LAB-PUBLISH-2026-11.md). Its files are unnamed as committed (lab_whatif_unname.py).
    # overflow-ledger/ (exhibit 6, LEDGER stage 1, docs/OVERFLOW-LEDGER-2026-11.md) is published from 25 Nov 2026 on Ethan's
    # request, without a national list of overflows or a table by company (his decisions of 19 Nov 2026).
    shutil.copytree(lab, out, ignore=shutil.ignore_patterns("shots", "*.md", *LAB_UNPUBLISHED))
    for name in LAB_DATA:
        src, dst = research / name, out / "data" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            shutil.copytree(src, dst)
        elif src.is_file():
            shutil.copy(src, dst)
    if (out / "data" / LAB_LEDGER).is_file():
        (out / "data" / LAB_LEDGER).write_text(json.dumps(lab_ledger_copy(json.loads((out / "data" / LAB_LEDGER).read_text())), separators=(",", ":")))
    pages = 0
    for f in sorted(out.rglob("*")):
        if f.suffix not in (".html", ".js", ".css") or (out / "data") in f.parents:
            continue
        s = f.read_text()
        for a, b in LAB_REWRITES:
            s = s.replace(a, b)
        if f.suffix == ".html":
            up = "../" * len(f.relative_to(site).parts[:-1])   # the site's root, so a preview build links to itself
            s = s.replace('href="https://swimsignal.co.uk/', f'href="{up}').replace('<meta name="robots" content="noindex">\n', '')
            # The site's own header, icon and phone bar in place of the stand-in a repository preview shows: one product
            # shell, with Research Lab as the page you are on.
            s = LAB_HEADER.sub(lambda _: site_header(up, "lab/"), s, count=1)
            # Its published address, as every other page gives (page_meta); the Lab's pages had none (5 Nov 2026).
            rel = f.relative_to(site).as_posix()
            canon = '' if 'rel="canonical"' in s else f'<link rel="canonical" href="{escape(site_url() + (rel[:-len("index.html")] if rel.endswith("index.html") else rel))}">\n'
            s = s.replace("</head>", f'{canon}<meta name="theme-color" content="#edf4f3">\n<link rel="icon" href="{up}icons/icon.svg" type="image/svg+xml">\n'
                                     f'<link rel="apple-touch-icon" href="{up}icons/apple-touch-icon.png">\n</head>', 1)
            s = with_counter(with_phone_nav(s, up), token)
            pages += 1
        f.write_text(s)
    write_lab_refresh(site)
    return pages


def lab_ledger_copy(doc: dict) -> dict:
    """The ledger as the site publishes it: the research file less its company dimension (LAB_LEDGER_DROP), with a note
    saying so. The research file itself is unchanged."""
    out = {k: v for k, v in doc.items() if k not in LAB_LEDGER_DROP}
    out["overflows"] = {k: v for k, v in doc.get("overflows", {}).items() if k not in LAB_LEDGER_DROP_COLUMNS}
    out["published_copy"] = ("The site's copy of data/research/overflow_ledger.v1.json without its company dimension (the "
                             "by-company totals, the company names and each overflow's company): SwimSignal does not publish "
                             "a table by company, because which spots are listed is its own choice.")
    return out


def attach_lab_links(results: list[dict], lab: Path = LAB, research: Path = ROOT / "data" / "research", listed: Path = ROOT) -> int:
    """On each spot whose record is in a Research Lab exhibit, `lab`: the key each exhibit opens it by, for the spot
    page's "Explore the evidence" (index.html labTile). `lake`: its satellite record (exhibit 1, #lake=); `bw`: its
    bathing water in the forecast record (exhibit 3, #bw=); `ws`: the workspace catchment it is in (exhibit 4, #c=);
    `lt`: a lake bathing water the lake tests read (exhibit 8, lakes/reads.json); `aw`: a lake bathing water whose algae
    checks exhibit 9 shows (algae-weather/reads.json, #lake=).
    Exhibit 2 needs no key: every spot with an overflow upstream is in it. A spot's own file only (DETAIL_FIELDS).
    Returns how many spots got one."""
    def read(path: Path) -> dict:
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            return {}
    obs = {x.get("lake_id"): x for x in read(research / "lake_observations.v1.json").get("lakes", [])}
    lakes = set(obs)
    sites = (read(lab / "forecasts" / "exploration.json").get("ecoli") or {}).get("sites", {})
    bws = set(sites)
    lt = {f"bw-{x['id']}" for x in read(lab / "lakes" / "reads.json").get("lakes", [])}
    awd = read(lab / "algae-weather" / "reads.json")
    aw = {x["spot"]: x["id"] for x in awd.get("lakes", []) if x.get("spot")}
    # What each exhibit shows at the place, for the Research Lab tile on its page (docs/DESIGN.md, "The Research Lab
    # on a place's page", 11 December 2026): `sat`, the last clear satellite pass; `checks`, the EA sampler's algae
    # checks [seen, checks, first year, last year]; `samples`, E. coli samples [held, over 900]. Readings, not test scores.
    checks = awd.get("checks") or {}
    seen: dict[int, list] = {}
    for k, d, lv in zip(checks.get("lake", []), checks.get("date", []), checks.get("level", [])):
        x = seen.setdefault(k, [0, 0, d[:4], d[:4]])
        x[0] += lv >= 1
        x[1] += 1
        x[2], x[3] = min(x[2], d[:4]), max(x[3], d[:4])
    aw_vals = {x["spot"]: seen.get(i) for i, x in enumerate(awd.get("lakes", [])) if x.get("spot")}
    ws = {}
    for c in read(lab / "workspace" / "data" / "index.json").get("catchments", []):
        for s in read(lab / "workspace" / "data" / f"{c['id']}.json").get("spots", []):
            ws.setdefault(s["id"], c["id"])
    # Exhibit 2's export is remade at every build from spots.csv and spots-osm.csv (lab_pollution_paths.spots_frame), so
    # those are the places it traces, not the repository's older copy of its index (106 places against the live 118).
    paths: set[str] = set()
    for f in ("spots.csv", "spots-osm.csv"):
        try:
            with open(listed / f, newline="") as fh:
                paths |= {row["id"] for row in csv.DictReader(fh)}
        except OSError:
            pass
    # Exhibit 5 (sampling gaps): every spot its export holds, `sg` = [EA samples, a local group's, first year, last year].
    gaps = read(lab / "sampling" / "gaps.json")
    gy = gaps.get("years") or [None]
    sg = {s["id"]: [s.get("ea") or 0, s.get("local") or 0, gy[0], gy[-1]] for s in gaps.get("spots", [])}
    # Exhibit 6 (the overflow ledger): each traced spot's own weights from the links, as the page adds them (ledger.js
    # bySpot), `lg` = [overflows counted, the largest one's share of their summed weight]. Model accounting, not a test.
    led = read(research / "overflow_ledger.v1.json")
    per: dict[int, list] = {}
    for links_ in (led.get("overflows") or {}).get("links", []):
        for ln in links_ or []:
            per.setdefault(ln[0], []).append(float(ln[1]))
    # Counted as the forecast counts them (forecast.weighted_here): the ledger traces every overflow, and one whose weight
    # is too small to count made this tile say 60 at Armathwaite beside Upstream's 59 (22 December 2026). The build's own
    # count, below, wins where the network has changed since the ledger was made.
    per = {i: [x for x in w if round(x, 3) >= COUNT_WEIGHT] or w for i, w in per.items()}
    # `lg`'s third: the fewest overflows that make up half of the summed weight ("Seven of the 59", Upstream's line).
    def half(w: list) -> int:
        run = 0.0
        for k, x in enumerate(sorted(w, reverse=True), 1):
            run += x
            if run >= sum(w) / 2:
                return k
        return len(w)
    lg = {s["id"]: [len(per[i]), round(max(per[i]) / sum(per[i]), 2), half(per[i])]
          for i, s in enumerate(led.get("spots", [])) if per.get(i) and sum(per[i]) > 0}
    n = 0
    for r in results:
        sid = str(r["id"])
        links = {k: v for k, v in (("lake", sid if sid in lakes else None),
                                   ("bw", sid[3:] if sid.startswith("bw-") and sid[3:] in bws else None),
                                   ("ws", ws.get(sid)), ("lt", True if sid in lt else None),
                                   ("aw", aw.get(sid)), ("sg", sg.get(sid)), ("lg", lg.get(sid))) if v}
        if paths and ((r.get("upstream_summary") or {}).get("overflows") or 0) > 0 and sid not in paths:
            links["op"] = False   # overflows upstream, but not in exhibit 2's export (the Scotland trial's places): no link to it
        if links.get("lg") and (r.get("upstream_summary") or {}).get("overflows"):
            links["lg"] = [r["upstream_summary"]["overflows"], *links["lg"][1:]]
        if links:
            last = (obs.get(links.get("lake")) or {}).get("latest") or {}
            if last.get("date") and last.get("ndci") is not None:
                links["sat"] = {"date": last["date"], "ndci": round(float(last["ndci"]), 2), "exp": last.get("season") == "out_of_season"}
            if links.get("aw") and aw_vals.get(sid):
                links["checks"] = aw_vals[sid]
            if links.get("bw") and sites.get(links["bw"], {}).get("samples"):
                # [samples, over 900, then of those over 900 how many the estimate rebuilt afterwards would have flagged and
                # missed, and its false alarms under 900]: exhibit 3's own per-site counts (11 December 2026), for a river
                # place's tile. Hindsight, never the forecast issued on the day.
                x = sites[links["bw"]]
                links["samples"] = [x["samples"], x.get("over_900", 0), x.get("hits", 0), x.get("misses", 0), x.get("false_alarms", 0)]
            r["lab"] = links
            n += 1
    return n


# Lab folders by the key attach_lab_links gives a place, and how each exhibit is opened on it. Exhibit 2 (no key)
# holds every listed place with a monitored overflow upstream that its export traced (not `op: False`).
LAB_PLACE_EXHIBITS = (("lake", "lake-from-space", "#lake={v}"), (None, "pollution", "#spot={id}"), ("bw", "forecasts", "#bw={v}"),
                      ("ws", "workspace", "#c={v}&spot={id}"), ("sg", "sampling", "#spot={id}"), ("lg", "overflow-ledger", "#spot={id}"),
                      ("lt", "lakes", ""), ("aw", "algae-weather", "#lake={v}"))


def write_lab_places(site: Path, results: list[dict]) -> dict:
    """lab/places.json: for each exhibit that holds places, every listed place it holds, as [id, name, the exhibit
    opened on it (relative to lab/)], by name. Each exhibit lists them under "Places in this exhibit" (lab.js,
    places), each linked to its forecast, and the Lab's front page finds a visitor's saved places in it.
    Returns the counts by folder, {} when there is no Lab."""
    out = site / "lab"
    if not out.is_dir():
        return {}
    from urllib.parse import quote
    q = lambda x: quote(str(x), safe="")  # noqa: E731
    ex: dict[str, list] = {}
    for r in sorted(results, key=lambda r: str(r.get("name") or r["id"]).lower()):
        if r.get("source") == "unlisted" or r.get("error"):
            continue
        sid, links = str(r["id"]), r.get("lab") or {}
        for key, folder, tail in LAB_PLACE_EXHIBITS:
            v = (((r.get("upstream_summary") or {}).get("overflows") or 0) > 0 and links.get("op") is not False) if key is None else links.get(key)
            if v:
                ex.setdefault(folder, []).append([sid, str(r.get("name") or sid), f"{folder}/" + tail.format(v=q(v), id=q(sid))])
    (out / "places.json").write_text(json.dumps({"exhibits": ex}, separators=(",", ":")))
    return {k: len(v) for k, v in ex.items()}


# How old each part of the Lab is (docs/RESEARCH-LAB-LIVE-2026-11.md, "Refresh"): lab/refresh.json, read by every
# exhibit's "Data as of" line. Dates come from the files themselves, so a copy that was never refreshed shows its
# real age. The two analyses are dated, versioned results on outcomes already read: they are kept as they are (a
# new season's analysis is a new version), so they are never called out of date. `stale_days`: the age past which a
# page says a part is older than its refresh should leave it.
LAB_ANALYSES = {"lake-analysis": ("lake-from-space/exploration.json", "2026-11-01"),
                "forecast-record": ("forecasts/exploration.json", "2026-11-01")}


def _lab_date(path: Path, *keys: str) -> str | None:
    try:
        d = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    d = d[-1] if isinstance(d, list) and d else d
    return next((str(d[k])[:10] for k in keys if isinstance(d, dict) and d.get(k)), None)


def write_lab_refresh(site: Path, paths_from_build: bool = False) -> dict:
    """lab/refresh.json: each part of the Lab, the date it was made, how it is refreshed and when to call it old.
    `short`: its name in the one line a page shows folded ("Data as of: satellite 31 Oct 2026")."""
    out = site / "lab"
    if not out.is_dir():
        return {}
    wsd = out / "workspace" / "data"
    ws = [f for f in sorted(wsd.glob("*.json")) if f.name != "index.json"] if wsd.is_dir() else []
    try:
        window = json.loads((wsd / "index.json").read_text()).get("window") or [None, None]
    except (OSError, ValueError):
        window = [None, None]
    wi = out / "workspace" / "whatif" / "data"   # the what-if view's run: its days end with the last year it covers
    try:
        wi_to = f"{max(json.loads((wi / 'cromwheel.json').read_text())['years'])}-12-31"
    except (OSError, ValueError, KeyError):
        wi_to = None
    parts = {
        "satellite": {"label": "Satellite pictures and readings", "short": "satellite", "as_of": _lab_date(out / "data" / "lake_imagery.v1.json", "generated_at"),
                      "refresh": "weekly, by the satellite pilot", "stale_days": 14},
        "paths": {"label": "Overflows and the rivers joining them", "short": "overflows and rivers", "as_of": _lab_date(out / "assets" / "paths" / "index.json", "made"),
                  "refresh": "at every site build" if paths_from_build else "by hand", "stale_days": 2 if paths_from_build else 90},
        "wide": {"label": "Wide cover pictures", "short": "wide pictures", "as_of": _lab_date(out / "assets" / "wide" / "wide.json", "made"),
                 "refresh": "by hand", "stale_days": 120},
        "workspace": {"label": "Catchment workspace layers", "short": "layers", "as_of": _lab_date(ws[0], "made") if ws else None,
                      "outcomes_to": window[-1],
                      "refresh": "by hand", "stale_days": 90},
        # exhibit 5: the planner's file and gaps.json, both made by hand from samples to the end of a season; a new
        # season's samples bring a new export, so they are never called out of date between seasons
        "sampling": {"label": "Lab samples and sampling gaps", "short": "sampling export", "as_of": _lab_date(out / "sampling" / "gaps.json", "made"),
                     "outcomes_to": _lab_date(out / "sampling" / "gaps.json", "outcomes_to"),
                     "refresh": "by hand, after each bathing season", "stale_days": None},
        # exhibit 6: exhibit 2's weights added up by hand on one day (scripts/export_overflow_ledger.py); the forecast remakes
        # its own trace at every build, so the ledger drifts from it and is called old after 90 days, as the workspace is
        "ledger": {"label": "Overflow ledger weights", "short": "ledger", "as_of": _lab_date(out / "data" / "overflow_ledger.v1.json", "generated_at"),
                   "refresh": "by hand, from exhibit 2's export", "stale_days": 90},
        # exhibit 7: two dated reads (RIVER-UNSEEN, RIVER-WINTER), each made once; a new read would be a new version
        "river-reads": {"label": "River tests on unseen samples", "short": "river tests", "as_of": _lab_date(out / "rivers" / "reads.json", "last_read"),
                        "refresh": "two dated reads, each made once", "stale_days": None},
        # exhibit 4's what-if view (CATCH-SIM): one dated run on 2024-25 days, by hand; a new run would be a new version
        "whatif": {"label": "What-if runs of the forecast model", "short": "what-if run", "as_of": _lab_date(wi / "index.json", "made"),
                   "outcomes_to": wi_to, "refresh": "one dated run on past days, by hand (scripts/lab_catch_sim.py)", "stale_days": None},
        # exhibit 8: dated lake reads (#584, bench reads 1 and 2) and one development check, each made once
        "lake-reads": {"label": "Lake tests on unseen samples", "short": "lake tests", "as_of": _lab_date(out / "lakes" / "reads.json", "last_read"),
                       "refresh": "dated reads, each made once", "stale_days": None},
        # exhibit 9: the frozen ALGAE-WEATHER model on every algae check to Sept 2026, read once (#880); a new read is a new version
        "algae-weather": {"label": "Algae checks and the week's weather", "short": "algae checks", "as_of": _lab_date(out / "algae-weather" / "reads.json", "made"),
                          "outcomes_to": _lab_date(out / "algae-weather" / "reads.json", "outcomes_to"),
                          "refresh": "one dated read on past summers, by hand (scripts/lab_algae_weather.py)", "stale_days": None},
        # exhibit 10: every beach's samples split by the rain before them; a new season's samples bring a new export
        "beach-rain": {"label": "Beach samples by rain", "short": "beach samples", "as_of": _lab_date(out / "data" / "coastal_rain_history.v1.json", "generated_at"),
                       "refresh": "by hand, after each bathing season (scripts/coastal_c1/export_rain_history.py)", "stale_days": None},
        # exhibit 11: one week's records and one dated forecast, assembled once (scripts/make_storm_replay.py); a replay
        # of the past, so it is never called old
        "storm": {"label": "Storm replay, River Wharfe", "short": "storm replay", "as_of": _lab_date(out / "data" / "storm_wharfe_2026_12.v1.json", "made"),
                  "outcomes_to": _lab_date(out / "data" / "storm_wharfe_2026_12.v1.json", "outcomes_to"),
                  "refresh": "one dated replay, made by hand (scripts/make_storm_replay.py)", "stale_days": None},
        "catalogue": {"label": "Research records", "short": "records", "as_of": _lab_date(out / "data" / "research_catalogue.v1.json", "written"),
                      "refresh": "with each research record", "stale_days": None},
    }
    for key, (rel, made) in LAB_ANALYSES.items():
        f = out / rel
        if f.is_file():
            parts[key] = {"label": "Analysis of the satellite readings" if key == "lake-analysis" else "Forecast record",
                          "short": "analysis" if key == "lake-analysis" else "record",
                          "as_of": made, "outcomes_to": _lab_date(f, "cutoff"),
                          "refresh": "a dated analysis: a new season brings a new version", "stale_days": None}
    # The catalogue is edited with each record and copied at every build, so the copy is as current as the build. Its
    # `written` is the day the file was first written (31 Oct 2026), which read as the records' age on 25 Nov 2026.
    now = pd.Timestamp.now(tz="UTC")
    if parts["catalogue"].get("as_of"):
        parts["catalogue"].update(as_of=now.strftime("%Y-%m-%d"), refresh="copied from the register's catalogue at every build")
    parts = {k: {kk: vv for kk, vv in v.items() if vv is not None} for k, v in parts.items() if v.get("as_of")}
    doc = {"built": now.isoformat(timespec="seconds"), "parts": parts}
    (out / "refresh.json").write_text(json.dumps(doc, indent=1) + "\n")
    return doc


def write_lab_paths(site: Path, net, ov) -> dict:
    """Exhibit 2's files, lab/assets/paths/, from this build's own network and overflow table, over the copy write_lab
    put there, then refresh.json again. Offline, about 20 s. Without the Lab, nothing."""
    out = site / "lab" / "assets" / "paths"
    if not out.is_dir():
        return {"skipped": "no Lab in this build"}
    import lab_pollution_paths as lpp
    meta = lpp.export(out, lpp.spots_frame(ROOT), net, ov, {
        "overflows": "this site build's overflow table", "network": "OS Open Rivers via this build's river network"},
        say=lambda m: None)
    lpp.overview(out, say=lambda m: None)
    write_lab_refresh(site, paths_from_build=True)
    spots = meta["spots"]
    return {"spots": len(spots), "errors": sum(1 for x in spots if "error" in x), "seconds": meta["seconds"]}


def write_record(site: Path, token: str | None = None, root: str | None = None) -> str:
    return write_scripted_page(site, "record.html", RECORD_SCRIPTS, ("organisers.js", "printed.js", "brief.js", "record.js"), token, root)


# The event-day pack, event.html#spot=<id>&day=YYYY-MM-DD&start=HH:MM: one venue on one event day for an organiser,
# with a plain summary to email (event.js). A prototype for the organiser interviews (docs/MARKETS-2026-10.md §6a),
# written only when DIPCAST_EVENT_PACK is "1". Unlisted: the page asks search engines to leave it out, the sitemap
# does not list it and no page links to it, so nothing changes for swimmers. Not in the offline copy. It reads
# spots.json, verification.json, since-last.json, data/research/local-samples.json, and for its venue
# data/spot/<id>-replay.json and data/research/ecoli/<id>.json, all written by this build. preview/model.js is the
# app's own (written with the preview), loaded for the water temperature's and the weather's words.
EVENT_PACK_ENV = "DIPCAST_EVENT_PACK"
EVENT_SCRIPTS = ("levels.js", "evidence.js", "organisers.js", "printed.js", "eatoday.js", "experience.js", "since.js", "plume.js",
                 "record.js", "preview/model.js", "event.js")


def event_pack_on() -> bool:
    return os.environ.get(EVENT_PACK_ENV, "").strip() == "1"


def write_event(site: Path, token: str | None = None, root: str | None = None) -> str:
    return write_scripted_page(site, "event.html", EVENT_SCRIPTS, ("organisers.js", "printed.js", "since.js", "plume.js", "record.js", "event.js"), token, root)


# Measured lake temperatures (docs/LAKE-TEMPERATURE-OBS-CONTRACT-v1.md): the Environment Agency's water temperature
# readings in lakes, May to September 2000-2026, as the research side exports them in one file,
# data/research/lake_temperature_obs.v1.json (scripts/export_lake_temperature_obs.py, from cached readings: the build
# fetches nothing). The site splits it into data/research/lake-temperatures/: index.json, every lake's name, summary
# and linked spots without its readings, sampling points or size (its months' counts as `n`, May to September), with
# the listed spots by spot id, which a lake spot's page reads for its one link (9 kB gzipped for 210 lakes, 30 Oct 2026); and lake/<wb_id>.json, one lake whole, fetched when it is picked.
# A file of another schema, or another major version, is not published: the viewer then says so, rather than read
# fields it does not know. Only this folder is replaced, so other research files beside it stay.
LAKE_TEMPS = config.ROOT / "data" / "research" / "lake_temperature_obs.v1.json"
LAKE_TEMP_SCHEMA, LAKE_TEMP_MAJOR = "swimsignal.lake-temperature-obs", "1"
LAKE_TEMP_HEAVY = ("readings", "points", "monthly", "area_km2", "depth_m", "reservoir")   # per lake, only in its own file
LAKE_TEMP_MONTHS = (5, 6, 7, 8, 9)   # the months fetched; the page shows no other
REWRITES += [('href="/lake-temperatures"', 'href="lake-temperatures.html"')]   # the data page links the viewer


def write_lake_temperatures(site: Path, path: Path | None = None) -> dict:
    """data/research/lake-temperatures/index.json and lake/<wb_id>.json from the research export (LAKE_TEMPS unless
    path), or index.json saying none are published (`available` false, with why). Returns the build's health entry."""
    path = path or LAKE_TEMPS
    out = site / "data" / "research" / "lake-temperatures"
    shutil.rmtree(out, ignore_errors=True)   # no file left from a lake that has gone, or from an export now refused
    (out / "lake").mkdir(parents=True)
    why = None
    if not path.is_file():
        why = "no export in this build"
    else:
        doc = json.loads(path.read_text())
        if doc.get("schema") != LAKE_TEMP_SCHEMA or str(doc.get("version", "")).split(".")[0] != LAKE_TEMP_MAJOR:
            why = f"export is {doc.get('schema')} {doc.get('version')}, not {LAKE_TEMP_SCHEMA} {LAKE_TEMP_MAJOR}.x"
    if why:
        (out / "index.json").write_text(json.dumps({"schema": LAKE_TEMP_SCHEMA, "available": False, "why": why}))
        return {"available": False, "why": why}
    lakes = [x for x in doc["lakes"] if SPOT_ID.fullmatch(str(x.get("wb_id", "")))]
    for x in lakes:
        (out / "lake" / f"{x['wb_id']}.json").write_text(json.dumps(x, separators=(",", ":")))
    month_n = lambda x: [next((m.get("n", 0) for m in x.get("monthly") or [] if m.get("month") == k), 0) for k in LAKE_TEMP_MONTHS]
    # The spots' links, by spot id: the lake, how far the spot is from its nearest sampling point, and the years.
    spots = {s["spot_id"]: {"wb_id": x["wb_id"], "lake": x["name"], "nearest_point_m": s.get("nearest_point_m"),
                            "outside_lake_m": s.get("outside_lake_m"), "first": (x.get("summary") or {}).get("first"),
                            "last": (x.get("summary") or {}).get("last"), "readings": (x.get("summary") or {}).get("readings")}
             for x in lakes for s in x.get("spots") or [] if SPOT_ID.fullmatch(str(s.get("spot_id", "")))}
    index = {**{k: v for k, v in doc.items() if k not in ("lakes", "sources")}, "available": True,
             "lakes": [{k: v for k, v in x.items() if k not in LAKE_TEMP_HEAVY} | {"n": month_n(x), "n_points": len(x.get("points") or [])}
                       for x in lakes],
             "spots": spots}
    (out / "index.json").write_text(json.dumps(index, separators=(",", ":")))
    return {"available": True, "lakes": len(lakes), "skipped_ids": len(doc["lakes"]) - len(lakes), "spots": len(spots),
            "version": doc["version"]}


def write_lake_temperatures_page(site: Path, token: str | None = None, root: str | None = None) -> str:
    """lake-temperatures.html and lake-temperatures.js beside the app, which read data/research/lake-temperatures/
    (write_lake_temperatures, run before the data page). Returns the script's version."""
    return write_scripted_page(site, "lake-temperatures.html", ("lake-temperatures.js",), ("lake-temperatures.js",), token, root)


# River rise history (docs/RIVER-RISE-HISTORY-CONTRACT-v1.md): for each river gauge of the river-rises run and each
# calendar month, 21 Nov 2024 to 24 Oct 2026, how many hours (when the site would have shown no word) were followed
# within 3 hours by a rise of more than a fifth of the gauge's usual range. The research side exports one file,
# data/research/river_rise_history.v1.json (scripts/export_river_rise_history.py, from the C3 record's committed table:
# the build fetches nothing). It is history, not a forecast: the spot page's River level cell says one line of it for
# the month (index.html, riseHistoryLine, conditionsSummary). A spot gets the line only where its tile's gauge is the gauge the history is for
# (river_state.measure's station), and only the months the export's display rule allows (enough hours counted, both
# years): any other month is null, and the page says nothing for it. Per spot, in its own file (DETAIL_FIELDS), not in
# the list's. The export is copied whole to data/research/river_rise_history.json for the data page and the Research
# page. A file of another schema, or another major version, is not used.
RISE_HISTORY = config.ROOT / "data" / "research" / "river_rise_history.v1.json"
RISE_HISTORY_SCHEMA, RISE_HISTORY_MAJOR = "swimsignal.river-rise-history", "1"


def read_rise_history(path: Path | None = None) -> tuple[dict | None, str | None]:
    """The export and None, or None and why it is not used."""
    path = path or RISE_HISTORY
    if not path.is_file():
        return None, "no export in this build"
    try:
        doc = json.loads(path.read_text())
    except ValueError:
        return None, "export is not JSON"
    if doc.get("schema") != RISE_HISTORY_SCHEMA or str(doc.get("version", "")).split(".")[0] != RISE_HISTORY_MAJOR:
        return None, f"export is {doc.get('schema')} {doc.get('version')}, not {RISE_HISTORY_SCHEMA} {RISE_HISTORY_MAJOR}.x"
    return doc, None


def gauge_ref(measure: str | None) -> str | None:
    """The station of a flood-monitoring level measure ("F1903-level-stage-i-15_min-m" is F1903), with spaces as
    underscores: the measure of Old Wye Bridge is 055807_TG_320, the station list's reference 055807_TG 320."""
    if not measure or "-level-" not in measure:
        return None
    return re.sub(r"\s+", "_", measure.split("-level-", 1)[0])


def rise_month_shown(m: dict | None, display: dict) -> bool:
    """The export's display rule (`display`): at least min_hours hours counted, and readings in min_years years."""
    return bool(m) and isinstance(m.get("hours"), int) and m["hours"] >= int(display.get("min_hours") or 10**9) \
        and (m.get("years_in_month") or 0) >= int(display.get("min_years") or 2) and isinstance(m.get("years"), list)


def attach_rise_history(results: list[dict], path: Path | None = None) -> dict:
    """`rise_history` on each river spot the export serves whose River level tile shows the same gauge: the gauge, the
    period, and the twelve months in order, each as counted or null where the display rule says nothing. Lakes, spots
    with no gauge reading, and spots whose tile shows another gauge get none. Returns the build's health entry."""
    doc, why = read_rise_history(path)
    for r in results:
        r.pop("rise_history", None)
    if why:
        return {"available": False, "why": why}
    display = doc.get("display") or {}
    by_spot = {s: g for g in doc.get("gauges") or [] for s in g.get("spots") or []}
    n, other = 0, []
    for r in results:
        g, rs = by_spot.get(r.get("id")), r.get("river_state")
        if not g or not rs or rs.get("water") == "lake" or r.get("kind") == "lake":
            continue
        if gauge_ref(rs.get("measure")) != re.sub(r"\s+", "_", str(g.get("gauge"))):
            other.append(r["id"])   # the tile names another gauge: its history would be read as this one's
            continue
        months = {m.get("month"): m for m in g.get("months") or []}
        r["rise_history"] = {"gauge": g.get("gauge"), "station": g.get("label"), "river": g.get("river"),
                             "period": doc.get("period"),
                             "months": [{k: months[i][k] for k in ("hours", "rise_hours", "rises", "years")}
                                        if rise_month_shown(months.get(i), display) else None for i in range(1, 13)]}
        n += 1
    return {"available": True, "version": doc.get("version"), "spots": n, "other_gauge": other}


def write_rise_history(site: Path, path: Path | None = None) -> dict:
    """data/research/river_rise_history.json: the export whole, or saying it is not published (`available` false, with
    why). Run before the data page lists data/research/. Returns the build's health entry."""
    out = site / "data" / "research"
    out.mkdir(parents=True, exist_ok=True)
    doc, why = read_rise_history(path)
    if why:
        (out / "river_rise_history.json").write_text(json.dumps({"schema": RISE_HISTORY_SCHEMA, "available": False, "why": why}))
        return {"available": False, "why": why}
    (out / "river_rise_history.json").write_text(json.dumps({**doc, "available": True}, separators=(",", ":"), ensure_ascii=False))
    return {"available": True, "gauges": len(doc.get("gauges") or [])}


# Spill durations (docs/SPILL-DURATIONS-CONTRACT-v1.md): how long each storm overflow's spills lasted in 2024 and 2025,
# and, per company, how often a spill already running was still running hours later, from the Environment Agency's
# start/stop records. The research side exports one file, data/research/spill_durations.v1.json
# (scripts/export_spill_durations.py; about 600 kB, 12,908 overflows). A record of the past, never a forecast: it is
# shown on durations.html and on each spot's overflow history, never on the spot's page or beside its "if it stops
# now" line. The site splits it: data/research/spill_durations.json, the export without its overflows, with the spots
# that have a file; data/research/spill_durations/<spot id>.json, the overflows in the spot's data/upstream/<id>.json
# that the export has, which the viewer fetches when a spot is picked and write_profiles puts on spot/<id>/profile/.
# Per spot, not per company or map tile, because both readers start from a spot: over the live 30 Oct 2026 data, 81 spot
# files, the largest 36 kB (6 kB gzipped; Avon at Warleigh Weir) and the median 3 kB, 407 kB in all, and the index 22 kB
# (5 kB gzipped), where one company's file would hold up to 2,192 overflows. An overflow upstream of no spot has no file of
# its own. A file of another schema, or another major version, is not published: the index then says why, and the pages
# say nothing is published. Only this dataset's files under data/research/ are replaced, so another research dataset
# can share the folder.
SPILL_DURATIONS = config.ROOT / "data" / "research" / "spill_durations.v1.json"
DURATIONS_SCHEMA, DURATIONS_MAJOR = "swimsignal.spill-durations", "1"
REWRITES += [('href="/durations"', 'href="durations.html"')]   # the Research page links the viewer
DURATIONS_FIELDS = ("spills_2024", "spills_2025", "median_h", "p90_h", "longest_h", "share_over_6h", "few")
DURATIONS_OUT = "spill_durations"   # data/research/<this>.json and data/research/<this>/


def write_spill_durations(site: Path, spots: list[dict], path: Path | None = None) -> dict:
    """data/research/spill_durations.json and data/research/spill_durations/<spot id>.json for each spot in `spots`
    with a data/upstream/<id>.json, from the research export; or the index alone, saying none are published
    (`available` false, with why). Only this dataset's own files are replaced. Returns the build's health entry."""
    from dipcast.overflow_names import overflow_names
    out = site / "data" / "research"
    shutil.rmtree(out / DURATIONS_OUT, ignore_errors=True)   # a spot that lost its overflows loses its file
    (out / DURATIONS_OUT).mkdir(parents=True)
    why, doc, path = None, {}, path or SPILL_DURATIONS   # read at call time, so a test can point it elsewhere
    if not path.is_file():
        why = "no export in this build"
    else:
        try:
            doc = json.loads(path.read_text())
        except ValueError:
            why = "export is not JSON"
        else:
            if doc.get("schema") != DURATIONS_SCHEMA or str(doc.get("version", "")).split(".")[0] != DURATIONS_MAJOR:
                why = f"export is {doc.get('schema')} {doc.get('version')}, not {DURATIONS_SCHEMA} {DURATIONS_MAJOR}.x"
    cols = doc.get("overflows") or {}
    n = len(cols.get("site_id") or [])
    if not why and any(len(cols.get(k) or []) != n for k in ("company", *DURATIONS_FIELDS)):
        why = "export's overflow columns differ in length"
    if why:
        (out / f"{DURATIONS_OUT}.json").write_text(json.dumps({"schema": DURATIONS_SCHEMA, "available": False, "why": why}))
        return {"available": False, "why": why}
    companies, row_of = doc.get("companies") or [], {sid: i for i, sid in enumerate(cols["site_id"])}
    listed = []
    for s in spots:
        f = site / "data" / "upstream" / f"{s['id']}.json"
        if not SPOT_ID.fullmatch(str(s["id"])) or not f.is_file():
            continue
        rows, absent = [], []
        for u in json.loads(f.read_text()).get("overflows") or []:   # the upstream file's order: largest weight first
            plain, own = overflow_names(u.get("site_name"), u["site_id"])
            named = {"site_id": u["site_id"], "name": plain, "own": own}
            i = row_of.get(u["site_id"])
            if i is None:
                absent.append(named | {"company": u.get("company")})
                continue
            c = cols["company"][i]
            rows.append(named | {"company": companies[c] if isinstance(c, int) and 0 <= c < len(companies) else None}
                        | {k: cols[k][i] for k in DURATIONS_FIELDS})
        (out / DURATIONS_OUT / f"{s['id']}.json").write_text(json.dumps(
            {"id": s["id"], "name": s.get("name"), "period": doc.get("period"), "overflows": rows, "absent": absent},
            separators=(",", ":"), ensure_ascii=False))
        listed.append({"id": s["id"], "name": s.get("name"), "overflows": len(rows), "absent": len(absent)})
    index = {k: v for k, v in doc.items() if k != "overflows"} | {"available": True, "spots": listed}
    (out / f"{DURATIONS_OUT}.json").write_text(json.dumps(index, separators=(",", ":"), ensure_ascii=False))
    return {"available": True, "version": doc.get("version"), "overflows": n, "spots": len(listed),
            "spot_overflows": sum(x["overflows"] for x in listed)}


def spill_durations_for(site: Path, spot_id: str) -> dict | None:
    """What write_spill_durations wrote for one spot, with the export's claim, attribution and period, for its
    overflow history page; None when no export is published or the spot has no file."""
    try:
        index = json.loads((site / "data" / "research" / f"{DURATIONS_OUT}.json").read_text())
        if not index.get("available"):
            return None
        one = json.loads((site / "data" / "research" / DURATIONS_OUT / f"{spot_id}.json").read_text())
    except (OSError, ValueError):
        return None
    return {"claim": index.get("claim") or {}, "attribution": index.get("attribution") or [], "period": index.get("period") or {},
            "method": index.get("method") or {}, "overflows": one.get("overflows") or [], "absent": one.get("absent") or []}


def write_durations(site: Path, token: str | None = None, root: str | None = None) -> str:
    """durations.html and durations.js beside the app; write_spill_durations has written the files they read.
    Returns the script's version."""
    return write_scripted_page(site, "durations.html", ("durations.js",), ("durations.js",), token, root)


# Every Environment Agency E. coli sample at the inland bathing waters (docs/ECOLI-EVIDENCE-CONTRACT-v1.md). The
# research side exports one file, data/research/ecoli_evidence.v1.json (scripts/export_ecoli_evidence.py), with a
# hindsight model estimate beside each sample that the site never showed (`issued: false`). The site splits it:
# data/research/ecoli.json, every bathing water without its samples, for the viewer's list, with this build's EA
# rating and the EA's profile page beside each; data/research/ecoli/<spot_id>.json, one bathing water whole, fetched
# when it is picked (samples.html, samples.js). A file of another schema, or another major version, is not
# published: the viewer then says no samples are published, rather than read fields it does not know. Only these
# two paths are cleared, so the other research files in data/research/ are left to their own writers.
ECOLI_EVIDENCE = config.ROOT / "data" / "research" / "ecoli_evidence.v1.json"
ECOLI_SCHEMA, ECOLI_MAJOR = "swimsignal.ecoli-evidence", "1"
EA_PROFILE = "https://environment.data.gov.uk/bwq/profiles/profile.html?site={}"
BW_ID = re.compile(r"uk[a-z]\d{4}-\d{5}")
REWRITES += [('href="/samples"', 'href="samples.html"')]   # the data page links the viewer


def read_ecoli_evidence(path: Path = ECOLI_EVIDENCE) -> tuple[dict | None, str | None]:
    """The research export and None, or None and why it is not published."""
    if not path.is_file():
        return None, "no export in this build"
    doc = json.loads(path.read_text())
    if doc.get("schema") != ECOLI_SCHEMA or str(doc.get("version", "")).split(".")[0] != ECOLI_MAJOR:
        return None, f"export is {doc.get('schema')} {doc.get('version')}, not {ECOLI_SCHEMA} {ECOLI_MAJOR}.x"
    return doc, None


def ecoli_sites(doc: dict) -> list[dict]:
    """The export's bathing waters whose ids can be file names and EA addresses."""
    return [x for x in doc.get("sites") or [] if SPOT_ID.fullmatch(str(x.get("spot_id", ""))) and BW_ID.fullmatch(str(x.get("bw_id", "")))]


def write_ecoli_evidence(site: Path, path: Path = ECOLI_EVIDENCE, results: list[dict] | None = None) -> dict:
    """data/research/ecoli.json and data/research/ecoli/<spot_id>.json from the research export, or ecoli.json
    saying none are published (`available` false, with why). results: this build's spots, whose EA rating each
    bathing water carries in the index. Returns the build's health entry."""
    out = site / "data" / "research"
    (out / "ecoli.json").unlink(missing_ok=True)
    shutil.rmtree(out / "ecoli", ignore_errors=True)
    (out / "ecoli").mkdir(parents=True)
    doc, why = read_ecoli_evidence(path)
    if why:
        (out / "ecoli.json").write_text(json.dumps({"schema": ECOLI_SCHEMA, "available": False, "why": why}))
        return {"available": False, "why": why}
    rated = {str(r["id"]): r.get("classification") for r in results or [] if r.get("classification")}
    sites = ecoli_sites(doc)
    for x in sites:
        (out / "ecoli" / f"{x['spot_id']}.json").write_text(json.dumps(x, separators=(",", ":")))
    index = {**{k: v for k, v in doc.items() if k != "sites"}, "available": True,
             "sites": [{k: v for k, v in x.items() if k != "samples"} | {"profile": EA_PROFILE.format(x["bw_id"])}
                       | ({"rating": {k: rated[x["spot_id"]].get(k) for k in ("class", "year")}} if x["spot_id"] in rated else {})
                       for x in sites]}
    (out / "ecoli.json").write_text(json.dumps(index, separators=(",", ":")))
    return {"available": True, "sites": len(sites), "skipped_ids": len(doc.get("sites") or []) - len(sites), "version": doc["version"]}


def attach_sample_history(results: list[dict], path: Path = ECOLI_EVIDENCE) -> int | None:
    """On each bathing water in the export, `sample_history`: its first and last sample's dates and how many, for
    the one link from its page's latest lab sample to every sample (evidence.js). A spot's own file only
    (DETAIL_FIELDS). Returns how many spots got it, None without a publishable export."""
    doc, why = read_ecoli_evidence(path)
    if why:
        return None
    by = {x["spot_id"]: x for x in ecoli_sites(doc)}
    n = 0
    for r in results:
        x = by.get(str(r["id"]))
        if x and x.get("samples"):
            r["sample_history"] = {"first": x["samples"][0]["t"][:10], "last": x["samples"][-1]["t"][:10], "samples": len(x["samples"])}
            n += 1
    return n


def attach_typical_readings(results: list[dict], path: Path = ECOLI_EVIDENCE) -> int | None:
    """On each bathing water in the export, `ecoli_typical` (typical.typical_readings, over-900 counted): the page gives it where the spot has no
    daily E. coli figure, a lake or river with no monitored overflow upstream. Past samples, not a forecast. Returns how
    many spots got it, None without a publishable export."""
    doc, why = read_ecoli_evidence(path)
    if why:
        return None
    by = {x["spot_id"]: x for x in ecoli_sites(doc)}
    n = 0
    for r in results:
        x = by.get(str(r["id"]))
        t = typical_readings(x.get("samples"), 900) if x else None
        if t:
            r["ecoli_typical"] = t
            n += 1
    return n


AFTER_RAIN = config.ROOT / "data" / "research" / "after_rain_samples.v1.json"


def attach_after_rain(results: list[dict], path: Path = AFTER_RAIN) -> int | None:
    """On each bathing water in the file, `ecoli_after_rain` (scripts/export_after_rain_samples.py): its own past
    samples split by the rain in the 48 hours before each, more than `line_mm` or not, how many and the middle result
    of each. The page gives it beside the past samples where the spot has them and the day's 48-hour rain is known.
    Past samples, not a forecast; no rain value is in the file. Returns how many spots got it, None without the file
    or with another schema."""
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if doc.get("schema") != "swimsignal.after-rain-samples" or str(doc.get("version", "")).split(".")[0] != "1":
        return None
    n = 0
    for r in results:
        x = (doc.get("sites") or {}).get(str(r["id"]))
        daily = not r.get("error") and ((r.get("upstream_summary") or {}).get("overflows") or 0) > 0
        if x and r.get("ecoli_typical") and not daily and r.get("days"):   # where the page can give it (levels.js daily)
            r["ecoli_after_rain"] = {"line_mm": doc["line_mm"], "after_rain": x["after_rain"],
                                     "after_less": x["after_less"], "first_year": x["first_year"],
                                     "last_year": x["last_year"]}
            n += 1
    return n


def write_samples(site: Path, token: str | None = None, root: str | None = None, results: list[dict] | None = None) -> str:
    """samples.html and samples.js beside the app, and the samples they read. Returns the script's version."""
    write_ecoli_evidence(site, results=results)
    write_sample_histories(site)
    return write_scripted_page(site, "samples.html", ("samples.js",), ("samples.js",), token, root)


# Past-sample histories outside England (docs/SAMPLE-HISTORY-CONTRACT-v1.md, src/dipcast/sample_history.py): every EPA
# sample at the Republic of Ireland's bathing waters and NRW's at every Welsh bathing water, from the committed files
# data/research/sample_history_<nation>.v1.json. The same viewer reads them (samples.html, samples.js): an index,
# data/research/history/<nation>.json, every water without its samples, and data/research/history/<nation>/<id>.json,
# one water whole. Observations only: no estimate beside them. A file of another schema or major version is not
# published, and the index says why. Only data/research/history/ is cleared.
HISTORY_NATIONS = ("ireland", "wales", "england_coast", "northern_ireland")   # england_coast: the EA's coastal and estuary waters, 2012 on (scripts/export_sample_history_england.py)
HISTORY_ID = re.compile(r"[A-Za-z0-9_-]{4,40}")


def write_sample_histories(site: Path, paths: dict[str, Path] | None = None) -> dict:
    """The index and per-water files for each nation. Returns the build's health entry for each."""
    from dipcast import sample_history as sh
    out = site / "data" / "research" / "history"
    shutil.rmtree(out, ignore_errors=True)
    health = {}
    for nation in HISTORY_NATIONS:
        (out / nation).mkdir(parents=True)
        doc, why = sh.read(nation, (paths or {}).get(nation))
        if why:
            (out / f"{nation}.json").write_text(json.dumps({"schema": sh.SCHEMA, "nation": nation, "available": False, "why": why}))
            health[nation] = {"available": False, "why": why}
            continue
        sites = [x for x in doc["sites"] if HISTORY_ID.fullmatch(str(x.get("id", ""))) and x["summary"]["samples"]]
        for x in sites:
            one = {k: v for k, v in x.items() if k not in ("in", "out", "samples", "rows")} | {"samples": sh.site_samples(nation, x)}
            (out / nation / f"{x['id']}.json").write_text(json.dumps(one, ensure_ascii=False, separators=(",", ":")))
        index = {**{k: v for k, v in doc.items() if k not in ("sites", "requests")}, "available": True,
                 "sites": [{k: v for k, v in x.items() if k not in ("in", "out", "samples", "rows")} for x in sites]}
        (out / f"{nation}.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")))
        health[nation] = {"available": True, "waters": len(sites), "samples": sum(x["summary"]["samples"] for x in sites),
                          "last": doc["period"]["last"], "version": doc["version"]}
    return health


# Waterhead bacteria samples (docs/WATERHEAD-WET-CONTRACT-v1.md): Ambleside Action for a Future's weekly E. coli and
# enterococci counts at Waterhead, Windermere, 2025-26, as scripts/export_waterhead_wet.py exports them from the sheet
# Tim Boden sent on 25 Oct 2026 (public domain, credit the group). Not EA samples and never compared with a forecast
# here. 59 samples fit in the page, so it is written whole, with no script; the file is copied to
# data/research/waterhead_wet.json for download. data/research/local-samples.json says, by spot id, which spots link
# here (the export's `spots`, 1.1), for the spot page's one historical link (index.html, localSamplesLine). A file of another schema or major version is not published: the page
# then says none are shown.
WET = config.ROOT / "data" / "research" / "waterhead_wet.v1.json"
WET_SCHEMA, WET_MAJOR = "swimsignal.waterhead-wet", "1"
REWRITES += [('href="/waterhead"', 'href="waterhead.html"')]   # Research links the page


def wet_body(doc: dict) -> str:
    """The page's lead, the link back to the forecast, then each season with its samples, newest first, so the latest
    sample is the first one read."""
    n = lambda v: f"{v:g}"
    day = lambda iso: pd.Timestamp(iso).strftime("%-d %b %Y")
    parts = [f'<p class="lead">{escape(doc["claim"]["public_wording"])}</p>']
    parts += [f'<p>For the risk from sewage spills on a given day, see <a href="spot/{escape(i)}/">SwimSignal\'s forecast for '
              'this spot</a>. The forecast is worked out from rain and overflows, not from these samples.</p>'
              for i in doc.get("spots", [])[:1] if SPOT_ID.fullmatch(i)]
    for s in reversed(doc["seasons"]):
        rows = [x for x in reversed(doc["samples"]) if x["date"].startswith(str(s["season"]))]
        parts.append(
            f'<h2>{s["season"]}</h2>'
            f'<p><b>{s["samples"]} samples, {escape(day(s["first"]))} to {escape(day(s["last"]))}.</b> {escape(s["how"])}</p>'
            f'<p class="wet-sum">E. coli: middle value {n(s["ecoli"]["median"])}, highest {n(s["ecoli"]["max"])}. '
            f'Intestinal enterococci: middle value {n(s["ie"]["median"])}, highest {n(s["ie"]["max"])}. Per 100 ml.</p>'
            f'<div class="tw"><table class="wet-samples"><caption>Each sample in {s["season"]}, newest first, per 100 ml.</caption>'
            '<thead><tr><th scope="col">Date</th><th scope="col" class="num">E. coli</th>'
            '<th scope="col" class="num">Intestinal enterococci</th></tr></thead><tbody>'
            + "".join(f'<tr><th scope="row">{escape(day(x["date"]))}</th><td class="num">{x["ecoli"]}</td>'
                      f'<td class="num">{x["ie"]}</td></tr>' for x in rows)
            + "</tbody></table></div>")
    return "\n".join(parts)


def wet_link(doc: dict) -> dict:
    """What a linked spot's page says of the samples (index.html, localSamplesLine): where, who, how many and when."""
    s = doc["samples"]
    return {"href": "waterhead.html", "place": doc["site"]["name"], "by": "Ambleside Action for a Future",
            "samples": len(s), "first": s[0]["date"], "last": s[-1]["date"],
            "data": "data/research/waterhead_wet.json"}   # every sample, for the spot's evidence timeline (timeline.js)


def wet_elsewhere(doc: dict, results: list[dict] | None) -> dict[str, dict]:
    """The other listed lake spots on the same water body as a spot the export links (the Environment Agency's own
    water body, attach_water_body: Windermere's north basin holds Waterhead, Millerground and Rayrigg), each with the
    samples' link marked `elsewhere` and how far the linked spot is in a straight line. No `data`: their evidence
    timelines do not show another place's samples as their own. Windermere's south basin is another water body, so its
    spots get no link (12 Nov 2026)."""
    by = {r["id"]: r for r in results or []}
    own = [by[i] for i in doc.get("spots", []) if i in by and (by[i].get("water_body") or {}).get("id")]
    out = {}
    for r in results or []:
        if r["id"] in doc.get("spots", []) or r.get("kind") != "lake" or not SPOT_ID.fullmatch(str(r["id"])):
            continue
        near = [o for o in own if o["water_body"]["id"] == (r.get("water_body") or {}).get("id")]
        if near:
            km = min(_km(r["lat"], r["lon"], o["lat"], o["lon"]) for o in near)
            out[r["id"]] = {k: v for k, v in wet_link(doc).items() if k != "data"} | {"elsewhere": True, "km": round(km, 1)}
    return out


def write_waterhead(site: Path, token: str | None = None, root: str | None = None, path: Path | None = None,
                    results: list[dict] | None = None) -> dict:
    """waterhead.html, and data/research/waterhead_wet.json, from the export (WET unless path), or the page saying
    none are shown. Returns the build's health entry. results: this build's spots, for the links from the other spots
    on the samples' water body (wet_elsewhere)."""
    path = path or WET
    out, local = site / "data" / "research" / "waterhead_wet.json", site / "data" / "research" / "local-samples.json"
    out.unlink(missing_ok=True)
    why = None
    if not path.is_file():
        why = "no export in this build"
    else:
        doc = json.loads(path.read_text())
        if doc.get("schema") != WET_SCHEMA or str(doc.get("version", "")).split(".")[0] != WET_MAJOR:
            why = f"export is {doc.get('schema')} {doc.get('version')}, not {WET_SCHEMA} {WET_MAJOR}.x"
    page = (TEMPLATE.parent / "waterhead.html").read_text()
    if why:
        body, attrib = '<p class="notice">No samples are published in this build.</p>', ""
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(json.dumps({"available": False, "why": why}))
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
        body = wet_body(doc)
        attrib = escape(doc["attribution"])
        local.write_text(json.dumps({"available": True, "spots": wet_elsewhere(doc, results) | {i: wet_link(doc) for i in doc.get("spots", []) if SPOT_ID.fullmatch(i)}},
                                    separators=(",", ":")))
    for marker, text in (("<!-- WET -->", body), ("<!-- WET-ATTRIB -->", attrib)):
        if marker not in page:
            raise ValueError(f"waterhead.html has lost {marker}, which write_waterhead fills")
        page = page.replace(marker, text, 1)
    (site / "waterhead.html").write_text(with_counter(with_share_meta(page, "waterhead.html", root or site_url()), token))
    return {"available": False, "why": why} if why else {"available": True, "samples": len(doc["samples"]),
                                                          "version": doc["version"]}


# Wessex Water's own river E. coli samples at three listed river spots (docs/WESSEX-RIVER-SAMPLES-CONTRACT-v1.md), as
# scripts/export_wessex_river_samples.py exports them from the company's CC BY 4.0 layer: Warleigh Weir, Tellisford
# Weir and Farleigh Hungerford, each from the nearest sampling point on the same river with the same overflows upstream
# and none between. The company's own lab results, not the Environment Agency's bathing water samples. The page is
# written whole, like Waterhead's, with each year folded; the spots' lines come from the same local-samples.json, with
# `company` and where the point is, so the line says whose samples they are and how far along the river.
WESSEX = config.ROOT / "data" / "research" / "wessex_river_samples.v1.json"
WESSEX_SCHEMA, WESSEX_MAJOR = "swimsignal.wessex-river-samples", "1"
WESSEX_PAGE = "wessex-river-samples.html"
REWRITES += [('href="/wessex-river-samples"', f'href="{WESSEX_PAGE}"')]   # Research links the page


def _wessex_value(x: dict) -> str:
    """A count as the lab gave it: a limit in words, never as the count itself."""
    v = f"{x['ecoli']:,g}" if isinstance(x["ecoli"], float) else f"{x['ecoli']:,}"
    return {"<": f"below {v}", ">": f"above {v}"}.get(x["q"], v)


def _along(m: int) -> str:
    """A distance the water travels: metres under a kilometre, else km to one place."""
    m = abs(m)
    return f"about {max(10, round(m, -1)):,} m" if m < 1000 else f"about {m / 1000:.1f} km"


def wessex_where(x: dict) -> str:
    """Where the point is from the spot, along the river, and what is upstream of both."""
    d = f"{_along(x['along_m'])} {x['direction']} of the spot along the {x['river']}"
    if abs(x["along_m"]) >= 1000:
        d += f" ({x['straight_m'] / 1000:.1f} km in a straight line)"
    n = x["overflows_upstream"]["spot"]
    return (f"The sampling point is {d}. The same {n} monitored storm overflows are upstream of both, and none "
            "discharges between them.")


def wessex_body(doc: dict) -> str:
    """The claim, then each spot: where its point is, its counts, then each year folded, newest first. Every fold
    starts closed, so the three spots and their years read in one screen; Warleigh Weir's 50 rows a year would
    otherwise push the other two spots far down."""
    day = lambda iso: pd.Timestamp(iso).strftime("%-d %b %Y")
    parts = [f'<p class="lead">{escape(doc["claim"]["public_wording"])}</p>',
             "<p>They are shown here for three river spots that have few or no other samples. The company samples "
             "these points through the year, not only in the bathing season, mostly on weekday mornings. For the risk "
             "from sewage spills on a given day, see SwimSignal's forecast for each spot: it is worked out from rain "
             "and overflows, not from these samples.</p>"]
    for x in (s for s in doc["sites"] if s.get("linked") and SPOT_ID.fullmatch(s["spot_id"])):
        sm = x["summary"]
        parts.append(f'<h2 id="{escape(x["spot_id"])}">{escape(x["spot_name"])}</h2>')
        unknown = f' One more is given only as {escape(_wessex_value(next(a for a in x["samples"] if a["over"] is None)))}.' \
            if sm["over_unknown"] == 1 else (f" {sm['over_unknown']} more are given only as a limit." if sm["over_unknown"] else "")
        parts.append(f'<p><b>{sm["samples"]} samples, {escape(day(sm["first"]))} to {escape(day(sm["last"]))}. '
                     f'{sm["over_900"]} were over {doc["line"]} E.&nbsp;coli per 100&nbsp;ml.</b>{unknown} '
                     f'{escape(wessex_where(x))} <a href="spot/{escape(x["spot_id"])}/">Today\'s forecast for this spot</a>.</p>')
        if x["spot_id"].startswith("bw-"):
            parts.append('<p>This is a designated bathing water, so the Environment Agency samples it too, in the '
                         'bathing season since 2024. <a href="samples.html">Its samples are on the E. coli samples page</a>.</p>')
        if sm["same_time_pairs"]:
            parts.append(f'<p class="wet-sum">{sm["same_time_pairs"]} times have two results each, both listed as the '
                         'layer gives them.</p>')
        have = {y["year"] for y in sm["years"]}
        gaps = [y for y in range(min(have), max(have)) if y not in have]
        if gaps:
            parts.append(f'<p class="wet-sum">No samples were published here in {" or ".join(map(str, gaps))}.</p>')
        for y in reversed(sm["years"]):
            rows = [a for a in reversed(x["samples"]) if a["t"].startswith(str(y["year"]))]
            top = _wessex_value({"ecoli": y["highest"], "q": y["highest_q"]})
            over = lambda a: "Yes" if a["over"] is True else "No" if a["over"] is False else "Not known"
            parts.append(
                f'<details class="fold"><summary>{y["year"]}: {y["samples"]} samples, '
                f'{y["over_900"]} over {doc["line"]}, highest {escape(top)}</summary>'
                f'<div class="tw"><table class="wet-samples"><caption>Each sample in {y["year"]}, newest first, E.&nbsp;coli '
                'per 100&nbsp;ml.</caption><thead><tr><th scope="col">Date</th><th scope="col">Time</th>'
                f'<th scope="col" class="num">E. coli</th><th scope="col">Over {doc["line"]}</th></tr></thead><tbody>'
                + "".join(f'<tr><th scope="row">{escape(day(a["t"]))}</th><td>{escape(a["t"][11:16])}</td>'
                          f'<td class="num">{escape(_wessex_value(a))}</td><td>{over(a)}</td></tr>' for a in rows)
                + "</tbody></table></div></details>")
    return "\n".join(parts)


def wessex_links(doc: dict) -> dict[str, dict]:
    """What each linked spot's page says of its samples (index.html, localSamplesLine): whose, how many, when, and
    where the point is along the river. No `data`: the spot's evidence timeline does not list another place's samples."""
    out = {}
    for x in doc["sites"]:
        if x.get("linked") and SPOT_ID.fullmatch(x["spot_id"]):
            out[x["spot_id"]] = {"href": f"{WESSEX_PAGE}#{x['spot_id']}", "company": True, "by": "Wessex Water",
                                 "place": f"the {x['river']}", "samples": x["summary"]["samples"],
                                 "first": x["summary"]["first"], "last": x["summary"]["last"],
                                 "along_m": abs(x["along_m"]), "direction": x["direction"]}
    return out


def write_wessex_samples(site: Path, token: str | None = None, root: str | None = None, path: Path | None = None) -> dict:
    """wessex-river-samples.html and data/research/wessex_river_samples.json from the export (WESSEX unless path), or
    the page saying none are shown; the linked spots are added to data/research/local-samples.json, which
    write_waterhead writes first. Returns the build's health entry."""
    path = path or WESSEX
    out, local = site / "data" / "research" / "wessex_river_samples.json", site / "data" / "research" / "local-samples.json"
    out.unlink(missing_ok=True)
    why = None
    if not path.is_file():
        why = "no export in this build"
    else:
        doc = json.loads(path.read_text())
        if doc.get("schema") != WESSEX_SCHEMA or str(doc.get("version", "")).split(".")[0] != WESSEX_MAJOR:
            why = f"export is {doc.get('schema')} {doc.get('version')}, not {WESSEX_SCHEMA} {WESSEX_MAJOR}.x"
    page = (TEMPLATE.parent / WESSEX_PAGE).read_text()
    if why:
        body, attrib = '<p class="notice">No samples are published in this build.</p>', ""
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
        body, attrib = wessex_body(doc), escape(doc["attribution"])
        try:
            ix = json.loads(local.read_text())
        except (OSError, ValueError):
            ix = {}
        spots = (ix.get("spots") or {}) if ix.get("available") else {}
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(json.dumps({"available": True, "spots": spots | wessex_links(doc)}, separators=(",", ":")))
    for marker, text in (("<!-- WESSEX -->", body), ("<!-- WESSEX-ATTRIB -->", attrib)):
        if marker not in page:
            raise ValueError(f"{WESSEX_PAGE} has lost {marker}, which write_wessex_samples fills")
        page = page.replace(marker, text, 1)
    (site / WESSEX_PAGE).write_text(with_counter(with_share_meta(page, WESSEX_PAGE, root or site_url()), token))
    return {"available": False, "why": why} if why else {"available": True, "samples": doc["coverage"]["samples"],
                                                          "sites": doc["coverage"]["sites"], "version": doc["version"]}


def attach_local_samples(results: list[dict], wet: Path | None = None, wessex: Path | None = None) -> int:
    """`local_samples` on each spot whose published samples have a page of their own (waterhead.html,
    wessex-river-samples.html): the same link data/research/local-samples.json gives, in the place's own file, so its
    "The last water test" box does not say none are held. Another place's samples (`elsewhere`) are not attached.
    An export the pages would not publish attaches nothing. Returns how many places got one."""
    links: dict[str, dict] = {}
    for path, schema, major, read in ((wet or WET, WET_SCHEMA, WET_MAJOR, lambda d: {i: wet_link(d) for i in d.get("spots", []) if SPOT_ID.fullmatch(i)}),
                                      (wessex or WESSEX, WESSEX_SCHEMA, WESSEX_MAJOR, wessex_links)):
        if not path.is_file():
            continue
        doc = json.loads(path.read_text())
        if doc.get("schema") == schema and str(doc.get("version", "")).split(".")[0] == major:
            links |= read(doc)
    n = 0
    for r in results:
        if r["id"] in links:
            r["local_samples"] = {k: v for k, v in links[r["id"]].items() if k != "data"}
            n += 1
    return n


# The research catalogue (docs/RESEARCH-CATALOGUE-CONTRACT-v1.md): one entry per record in the recovery register
# (docs/RESEARCH-RECOVERY-2026-10.md), each with its original verdict kept apart from its current stage, its scope, its
# records and PRs (closed ones with their branch), and, for an archived version, what would reopen it. Edited by hand;
# tests/test_research_catalogue.py checks every quote against its record. Published as a file only (8 December 2026).
CATALOGUE = config.ROOT / "data" / "research" / "research_catalogue.v1.json"
CATALOGUE_SCHEMA, CATALOGUE_MAJOR = "swimsignal.research-catalogue", "1"
def write_research_catalogue(site: Path, token: str | None = None, root: str | None = None, path: Path | None = None) -> dict:
    """data/research/research_catalogue.json, from the catalogue (CATALOGUE unless path). Returns the build's health
    entry."""
    path = path or CATALOGUE
    out = site / "data" / "research" / "research_catalogue.json"
    out.unlink(missing_ok=True)
    why = None
    if not path.is_file():
        why = "no catalogue in this build"
    else:
        doc = json.loads(path.read_text())
        if doc.get("schema") != CATALOGUE_SCHEMA or str(doc.get("version", "")).split(".")[0] != CATALOGUE_MAJOR:
            why = f"catalogue is {doc.get('schema')} {doc.get('version')}, not {CATALOGUE_SCHEMA} {CATALOGUE_MAJOR}.x"
    # No page of its own since 8 December 2026: it repeated the register kept in docs/, for no reader of the forecast.
    # The file stays, for anyone reusing it; Data files lists it.
    if not why:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    return {"available": False, "why": why} if why else {"available": True, "entries": len(doc["entries"]), "version": doc["version"]}
# What each figure was tested on (docs/RESEARCH-ON-THE-SITE-2026-11.md, items 2, 3 and 9): the catalogue's `figures`, one
# row for each figure a place's page can show (the sewage spill risk, the E. coli estimate, the winter word, the water
# temperature, how far spill water travels), with what it was tested on, the result in one line and what is not known.
# The rows are hand-written in the catalogue beside the entries they rest on; tests/test_research_figures.py holds every
# number in a row to those entries or to a quote. The build writes the small public file a place's page reads,
# data/research/figures.json, and the method page's section, both from the same rows, so the two cannot disagree. Each
# row's label for its basis comes from the catalogue's `bases`, never from the row: an untested figure cannot read as
# tested, and a development result always says so. A new figure is a row here and its key where the page draws it
# (preview/model.js, figuresShown); a coastal one is a row with "kinds": ["coast"].
FIGURES_SCHEMA = "swimsignal.figures"
FIGURES_MARK = "<!-- FIGURES_TESTED -->\n"
FIGURE_KINDS = {"river": "rivers", "lake": "lakes", "coast": "beaches"}


def figures_doc(path: Path | None = None) -> dict | None:
    """The public file's content, from the catalogue's `figures` (CATALOGUE unless path), or None when the catalogue is
    missing, of another schema or major version, or has no figures."""
    path = path or CATALOGUE
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if doc.get("schema") != CATALOGUE_SCHEMA or str(doc.get("version", "")).split(".")[0] != CATALOGUE_MAJOR or not doc.get("figures"):
        return None
    keep = ("id", "figure", "kinds", "label", "basis", "tested_on", "result", "not_known", "links", "shown_on")
    figures = [{k: f[k] for k in keep if k in f} for f in doc["figures"]]
    if live_status.switch_doc():   # the catalogue's line is true of the one-company model alone
        old, new = FIGURES_LIVE_STATUS_REWORD
        for f in figures:
            f["not_known"] = f["not_known"].replace(old, new)
    return {"schema": FIGURES_SCHEMA, "version": "1.0.0", "from": f"data/research/research_catalogue.v1.json {doc['version']}",
            "bases": doc["bases"], "figures": figures}


def write_figures(site: Path, path: Path | None = None) -> dict:
    """data/research/figures.json for a place's page (preview/app.js, testedHtml), or no file: the page then shows no
    such section. Returns the build's health entry."""
    out = site / "data" / "research" / "figures.json"
    out.unlink(missing_ok=True)
    doc = figures_doc(path)
    if not doc:
        return {"available": False, "why": "no figures in the research catalogue"}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    return {"available": True, "figures": len(doc["figures"])}


def figures_section(doc: dict | None) -> str:
    """The method page's "What each figure was tested on": every row, for every kind of place, each with its anchor."""
    if not doc:
        return ""
    def row(f: dict) -> str:
        kinds = " and ".join(FIGURE_KINDS.get(k, k) for k in f["kinds"])
        links = " · ".join(f'<a href="{escape(x["href"])}">{escape(x["label"])}</a>' for x in f["links"])
        on = f'<p>Tested on: {escape(f["tested_on"])}</p>' if f["tested_on"] else ""
        return (f'<dt id="tested-{escape(f["id"])}">{escape(f["label"])}</dt><dd>'
                f'<p class="small muted">{escape(doc["bases"][f["basis"]])} · {escape(kinds.capitalize())}</p>'
                f'{on}<p>{escape(f["result"])}</p><p>Not known: {escape(f["not_known"])}</p>'
                + (f"<p>{links}</p>" if links else "") + "</dd>")
    return ('<section id="tested">\n<h2>What each figure was tested on</h2>\n'
            "<p>Each figure a place's page can show, with what it was tested on, the result in one line and what is not "
            "known. A place's page shows the same lines for the figures it shows that day. Readings (the overflows' "
            "monitors, river gauges and the Environment Agency's samples, ratings and algae checks) are measurements, "
            "not models, and each says where it is from where it is shown. "
            '<a href="research-catalogue.html">Every research record</a>.</p>\n'
            f'<dl class="fields">{"".join(row(f) for f in doc["figures"])}</dl>\n</section>\n\n')


def with_figures(html: str, doc: dict | None) -> str:
    """methods.html with its figures section in place of the marker, or with the marker gone when there are none."""
    if html.count(FIGURES_MARK) != 1:
        raise ValueError("methods.html has lost its FIGURES_TESTED marker")
    return html.replace(FIGURES_MARK, figures_section(doc))


# The sampling planner (docs/SAMPLING-PLANNER-CONTRACT-v1.md, issue #482): where the EA's E. coli samples behind the
# model are thin, by spot, year, month and rain, and the sampling-priorities simulation's results (#381, failed) for its
# four ways of spending a budget, from scripts/export_sampling_planner.py. Written whole, as the Waterhead page is;
# sampling-planner.js only does the cost lines from the form, with the simulation's runs on the form. Suggests nothing
# to anyone and allocates no sample. A file of another schema or major version is not published: the page says so.
PLANNER = config.ROOT / "data" / "research" / "sampling_planner.v1.json"
PLANNER_SCHEMA, PLANNER_MAJOR = "swimsignal.sampling-planner", "1"
REWRITES += [('href="/sampling-planner"', 'href="sampling-planner.html"')]   # Research links the page


def planner_body(doc: dict) -> str:
    """The lead, then where samples are thin, the simulation's four policies and its verdict, the cost form and the
    suggested priorities, kept apart from any plan."""
    c, sim, n = doc["coverage"], doc["simulation"], lambda v, d=0: f"{v:,.{d}f}"
    sites, sp, wet = c["sites"], c["spots"], c["wet"]
    none = sp["total"] - sp["with_ea"] - sp["with_local"]
    one = [s for s in sites if sum(1 for y in s["by_year"] if y) == 1]
    rained = lambda k: [s for s in sites if s["kind"] == k and s["rain_rows"]]
    wet_of = lambda ss: (sum(s["wet_rows"] for s in ss), sum(s["rain_rows"] for s in ss))
    (rw, rn), (lw, ln) = wet_of(rained("river")), wet_of(rained("lake"))
    names = lambda ss: "; ".join(escape(s["name"]) for s in ss[:-1]) + ("; and " if len(ss) > 1 else "") + escape(ss[-1]["name"])   # names hold commas
    small = lambda v: f"{v:.6f}".replace("-", "−")
    month = dict(zip(c["months"], c["by_month"]))
    word = {"05": "May", "06": "June", "07": "July", "08": "August", "09": "September"}
    parts = [f'<p class="lead">{escape(doc["claim"]["public_wording"])}</p>',
             "<h2>Where samples are thin</h2>",
             f'<p>SwimSignal\'s E. coli model learns only from lab samples. All of them are the Environment Agency\'s, at the '
             f'{len(sites)} inland bathing waters: {n(c["samples"])} samples from {c["years"][0]} to {c["years"][-1]}.</p><ul>'
             f'<li><b>Most spots have none.</b> {none} of SwimSignal\'s {sp["total"]} spots ({sp["none_rivers"]} rivers and '
             f'{sp["none_lakes"]} lakes) have no lab samples here.'
             + (f' {"One" if sp["with_local"] == 1 else sp["with_local"]} more has a local group\'s samples (<a href="waterhead.html">Waterhead</a>), which are '
                'not part of the model\'s data.' if sp["with_local"] else "") + "</li>"
             f'<li><b>Only May to September.</b> No sample here was taken from October to April. May ({n(month["05"])}) '
             f'and September ({n(month["09"])}) have fewer than June ({n(month["06"])}) and July ({n(month["07"])}).</li>'
             f'<li><b>{len(one)} bathing waters have one season.</b> {names(one)} have only {c["years"][-1]} samples here, '
             'about 20 each.</li>'
             f'<li><b>Few samples after rain.</b> Of the {n(wet["rows"])} samples from 2024 to 2026 with archived rain, '
             f'{n(wet["wet_rows"])} ({round(100 * wet["wet_rows"] / wet["rows"])}%) came after more than {wet["mm_48h"]} mm '
             f'in 48 hours: {rw} of {rn} at rivers and {lw} of {ln} at lakes. The {len(sites) - wet["sites"]} bathing waters '
             'with no monitored overflow upstream have no rain figures here.</li></ul>']
    parts.append('<div class="tw" tabindex="0" role="region" aria-label="Spots by area, scrolls sideways"><table class="sp-areas"><caption>SwimSignal\'s spots by area.</caption><thead><tr>'
                 '<th scope="col">Area</th><th scope="col" class="num">Spots</th><th scope="col" class="num">With EA samples</th>'
                 '<th scope="col" class="num">With none</th></tr></thead><tbody>'
                 + "".join(f'<tr><th scope="row">{escape(a["area"])}</th><td class="num">{a["spots"]}</td>'
                           f'<td class="num">{a["with_ea"]}</td><td class="num">{a["spots"] - a["with_ea"] - a["with_local"]}</td></tr>'
                           for a in sp["by_area"]) + "</tbody></table></div>")
    ordered = sorted(sites, key=lambda s: (s["samples"], s["name"]))
    after = lambda s: f'{s["wet_rows"]} of {s["rain_rows"]}' if s["rain_rows"] else "–"
    parts.append('<div class="tw" tabindex="0" role="region" aria-label="Bathing waters, scrolls sideways"><table class="sp-sites"><caption>Each bathing water, fewest samples first. After rain: '
                 f'samples after more than {wet["mm_48h"]} mm in 48 hours, of those with archived rain, 2024 to 2026.</caption>'
                 '<thead><tr><th scope="col">Bathing water</th><th scope="col">Kind</th><th scope="col" class="num">Samples</th>'
                 + "".join(f'<th scope="col" class="num">{y}</th>' for y in c["years"])
                 + "".join(f'<th scope="col" class="num">{word[m][:3]}</th>' for m in c["months"])
                 + '<th scope="col" class="num">After rain</th></tr></thead><tbody>'
                 + "".join(f'<tr><th scope="row">{escape(s["name"])}</th><td>{escape(s["kind"])}</td>'
                           f'<td class="num">{s["samples"]}</td>' + "".join(f'<td class="num">{y}</td>' for y in s["by_year"])
                           + "".join(f'<td class="num">{m}</td>' for m in s["by_month"]) + f'<td class="num">{after(s)}</td></tr>'
                           for s in ordered) + "</tbody></table></div>")
    main, w = sim["runs"][0], sim["world"]
    st, cov = main["strategies"], main["info_vs"]["COVER"]
    rnd = main["info_vs"]["RANDOM"]
    lower = lambda k: round(100 * (st["RANDOM"]["P"] - st[k]["P"]) / st["RANDOM"]["P"])
    parts += ["<h2>Four ways to spend a budget, in a simulation</h2>",
              f'<p>A simulation tried four ways of choosing where and when to take {main["budget"]} extra samples in one '
              f'season. Its world was made up: {escape(w["note"])} Nothing here has been tried on real water.</p><dl class="fields">'
              + "".join(f'<dt>{escape(p["name"])}</dt><dd>{escape(p["rule"])}</dd>' for p in doc["policies"]) + "</dl>",
              '<div class="tw" tabindex="0" role="region" aria-label="Simulation results, scrolls sideways"><table class="sp-runs"><caption>The simulation\'s results, means over '
              f'{main["replications"]} made-up worlds. Error is how far the model\'s rate for each site was from the true '
              'rate in a later season: lower is better. A high result is a made-up sample over the line.</caption><thead><tr><th scope="col">Policy</th>'
              '<th scope="col" class="num">Error</th><th scope="col" class="num">Lower than random</th>'
              '<th scope="col" class="num">Error at sites never sampled before</th>'
              f'<th scope="col" class="num">High results, of {main["budget"]}</th>'
              '<th scope="col" class="num">Rain in the 48 hours before, mm</th></tr></thead><tbody>'
              + "".join(f'<tr><th scope="row">{escape(p["name"])}</th><td class="num">{st[p["id"]]["P"]:.5f}</td>'
                        f'<td class="num">{"–" if p["id"] == "RANDOM" else str(lower(p["id"])) + "%"}</td>'
                        f'<td class="num">{st[p["id"]]["P_never"]:.5f}</td><td class="num">{st[p["id"]]["S4_exceedances"]:.1f}</td>'
                        f'<td class="num">{st[p["id"]]["mean_rain48"]:.1f}</td></tr>' for p in doc["policies"])
              + "</tbody></table></div>",
              f'<p><b>The information policy failed its test.</b> It needed lower error than equal coverage in at least 60% '
              f'of the {main["replications"]} worlds, and had it in {cov["share_info_lower"] * 100:.1f}%. Its mean gain over '
              f'equal coverage was {small(cov["mean_gain"])} (95% interval {small(cov["ci95"][0])} to {small(cov["ci95"][1])}), '
              f'about {round(100 * cov["mean_gain"] / st["COVER"]["P"])}% of equal coverage\'s error. Against random it '
              f'had lower error in {rnd["share_info_lower"] * 100:.0f}%. Nothing was adopted, and this page does not change '
              'that.</p>',
              '<p>Almost all of the difference was at sites never sampled before. Equal coverage and the information policy '
              'both went mostly there; the information policy also chose wetter days. The wettest, riskiest days caught the '
              'most samples over the line, but taught the model little more than random did.</p>']
    near = lambda r: {"main": f'The test: {n(r["per_site"])} per new site', "tau0": f'Check: {n(r["per_site"])} per new '
                      'site, sites truly alike', "budget120": f'Check: {n(r["per_site"])} per new site'}.get(r["run"], r["run"])
    parts.append('<div class="tw" tabindex="0" role="region" aria-label="Each simulated run, scrolls sideways"><table class="sp-runs"><caption>The information policy against equal coverage, in '
                 'each simulated run. The runs other than the first were checks that decided nothing.</caption><thead><tr>'
                 '<th scope="col">Run</th><th scope="col" class="num">Samples</th><th scope="col" class="num">Lower error in</th>'
                 '<th scope="col" class="num">Mean gain</th><th scope="col">95% interval</th></tr></thead><tbody>'
                 + "".join(f'<tr><th scope="row">{escape(near(r))}</th><td class="num">{r["budget"]}</td>'
                           f'<td class="num">{r["info_vs"]["COVER"]["share_info_lower"] * 100:.1f}%</td>'
                           f'<td class="num">{small(r["info_vs"]["COVER"]["mean_gain"])}</td>'
                           f'<td>{small(r["info_vs"]["COVER"]["ci95"][0])} to {small(r["info_vs"]["COVER"]["ci95"][1])}</td></tr>'
                           for r in sim["runs"]) + "</tbody></table></div>"
                 '<p>With about 10 samples per new site, equal coverage caught up: the interval includes 0.</p>')
    k, runs = doc["cost"], [{f: r[f] for f in ("run", "tau", "budget", "per_site", "replications", "info_vs")} for r in sim["runs"]]
    parts += ["<h2>What a season would cost</h2>",
              f'<p>Set the samples, the price of one sample and the sites to share them over. {escape(k["note"])}</p>',
              f'<form class="sp-calc" id="sp-calc" data-runs="{escape(json.dumps(runs, separators=(",", ":")))}">'
              f'<label>Samples in the season<input name="samples" type="number" inputmode="numeric" min="1" step="1" value="{k["samples"]}"></label>'
              f'<label>Price per sample, £ (your assumption)<input name="price" type="number" inputmode="decimal" min="0" step="any" value="{k["per_sample_gbp"]}"></label>'
              f'<label>Sites to share them over<input name="sites" type="number" inputmode="numeric" min="1" step="1" value="{k["sites"]}"></label></form>',
              '<div id="sp-out" aria-live="polite"><noscript><p>The cost lines need JavaScript.</p></noscript></div>',
              '<p class="sp-note">Every policy here takes the same number of samples, so the lab bill is the same. What '
              'differs is which sites and which days.</p>']
    by_none = sorted(sp["by_area"], key=lambda a: -(a["spots"] - a["with_ea"] - a["with_local"]))[:3]
    dry = sorted((s for s in sites if s["kind"] == "river" and s["rain_rows"]), key=lambda s: (s["wet_rows"], s["name"]))[:4]
    parts += ["<h2>Suggested priorities, not a plan</h2>",
              '<p>If a sampler asks where one more sample would add most, the rule of thumb recorded on 26 October 2026 is: '
              'the least-sampled sites, on wetter days. It comes from the simulation above, not from real water. On '
              'these files it points to:</p><ul>'
              f'<li>the {none} spots with no samples, most of them in '
              + ", ".join(f'{escape(a["area"])} ({a["spots"] - a["with_ea"] - a["with_local"]})' for a in by_none) + "</li>"
              f'<li>the bathing waters with one season of samples: {names(one)}</li>'
              f'<li>the rivers with fewest samples after rain: ' + "; ".join(f'{escape(s["name"])} ({after(s)})' for s in dry)
              + "</li></ul>",
              '<p>These are things to talk about. SwimSignal does not choose where or when anyone samples, and sends no '
              'list to a sampler. It has not shown that any of these choices teaches the model more than a fixed '
              'schedule.</p>']
    return "\n".join(parts)


def write_sampling_planner(site: Path, token: str | None = None, root: str | None = None, path: Path | None = None) -> dict:
    """sampling-planner.html and sampling-planner.js from the export (PLANNER unless path), or the page saying nothing
    is shown. Returns the build's health entry."""
    path, why = path or PLANNER, None
    if not path.is_file():
        why = "no export in this build"
    else:
        doc = json.loads(path.read_text())
        if doc.get("schema") != PLANNER_SCHEMA or str(doc.get("version", "")).split(".")[0] != PLANNER_MAJOR:
            why = f"export is {doc.get('schema')} {doc.get('version')}, not {PLANNER_SCHEMA} {PLANNER_MAJOR}.x"
    page = (TEMPLATE.parent / "sampling-planner.html").read_text()
    js = TEMPLATE.parent / "sampling-planner.js"
    body = '<p class="notice">No planning figures are published in this build.</p>' if why else planner_body(doc)
    for marker, text in (("<!-- SP -->", body), ("<!-- SP-ATTRIB -->", "" if why else escape(" ".join(doc["attribution"])) + ".")):
        if marker not in page:
            raise ValueError(f"sampling-planner.html has lost {marker}, which write_sampling_planner fills")
        page = page.replace(marker, text, 1)
    tag = '<script src="sampling-planner.js"></script>'
    if tag not in page:
        raise ValueError(f"sampling-planner.html has lost {tag}, which the build versions")
    page = page.replace(tag, f'<script src="sampling-planner.js?v={hashlib.sha256(js.read_bytes()).hexdigest()[:8]}"></script>', 1)
    shutil.copy(js, site / "sampling-planner.js")
    (site / "sampling-planner.html").write_text(with_counter(with_share_meta(page, "sampling-planner.html", root or site_url()), token))
    return {"available": False, "why": why} if why else {"available": True, "version": doc["version"]}
# The model scorecard (docs/MODEL-SCORECARD-CONTRACT-v1.md): each forecast model or candidate, its test record against
# a simple reference, and its stage, as scripts/export_model_scorecard.py exports it from the test records in docs/.
# A prose page with no script, models.html, one section a model; the file is copied to data/research/model_scorecard.json.
# The stage line is worked out from the build's own date, so a window that has closed says so without a new export,
# and a score from inside a window is never shown before its read date, whatever the file holds.
SCORECARD = config.ROOT / "data" / "research" / "model_scorecard.v1.json"
SCORECARD_SCHEMA, SCORECARD_MAJOR = "swimsignal.model-scorecard", "1"
REWRITES += [('href="/models"', 'href="models.html"')]   # Research links the page
SCORECARD_DATA = {"held_out": "Held out", "seen": "Seen: a direction only", "live": "Live record",
                  "pre_window": "Before its window: not deciding", "prospective": "In its window"}


def scorecard_stage(m: dict, today: date) -> str:
    """The model's stage in one sentence, as at the build's date."""
    day = lambda iso: pd.Timestamp(iso).strftime("%-d %b %Y")
    w, nxt = m.get("window"), m.get("milestones") or []
    later = [x for x in nxt if date.fromisoformat(x["date"]) >= today]
    tail = f' Next, {day(later[0]["date"])}: {later[0]["what"]}.' if later else ""
    if m["stage"] == "live":
        return "Live: this is the forecast the site shows."
    if m["stage"] == "lab":
        return "In the lab: not good enough yet to run beside the forecast." + tail
    if m["stage"] == "not_started":
        return "Not started." + tail
    start, end, read = (date.fromisoformat(w[k]) for k in ("start", "end", "read_on"))
    span = f"{day(w['start'])} to {day(w['end'])}"
    if today < start:
        return f"Scheduled: its window runs {span}, read on or after {day(w['read_on'])}."
    if today <= end:
        return f"Running test: window {span}. Read on or after {day(w['read_on'])}; no score from the window is shown before then."
    if today < read:
        return f"Window closed on {day(w['end'])}. Read on or after {day(w['read_on'])}."
    return (f"Window closed on {day(w['end'])}. The read was due on or after {day(w['read_on'])}; "
            "its result is not on this page yet.")


def scorecard_section(m: dict, doc: dict, today: date) -> str:
    """One model: its stage, then each of the scorecard's questions as a field, with its results as a table."""
    n = lambda v: "" if v is None else f"{v:.6f}".rstrip("0").rstrip(".").replace("-", "−")   # 0.00007, never 7e-05
    day = lambda iso: pd.Timestamp(iso).strftime("%-d %b %Y")
    w = m.get("window")
    results = [x for x in m.get("results", [])
               if x["data"] != "prospective" or (w and today >= date.fromisoformat(w["read_on"]))]
    fields = [("What it predicts", escape(m["predicts"])), ("Where and when it was tested", escape(m["tested"])),
              ("Compared with", escape(m["reference"]))]
    if results:
        rows = "".join(
            f'<tr><th scope="row">{escape(x["label"])}<small>{escape(x["measure"])}, {escape(SCORECARD_DATA[x["data"]].lower())}.'
            f'{" " + escape(x["note"]) if x.get("note") else ""}</small></th>'
            f'<td class="num">{n(x["model"])}</td>'
            f'<td>{n(x["reference"]) + " " if x["reference"] is not None else ""}<small>{escape(x["reference_name"])}</small></td>'
            f'<td class="num">{n(x.get("difference"))}{" " if x.get("difference") is not None and x.get("interval") else ""}'
            f'{f"[{n(x["interval"][0])}, {n(x["interval"][1])}]" if x.get("interval") else ""}</td></tr>' for x in results)
        table = (f'<div class="tw" tabindex="0" role="region" aria-label="{escape(m["name"])}, results, scrolls sideways"><table class="sc-results"><thead><tr><th scope="col">Result</th>'
                 '<th scope="col" class="num">This model</th><th scope="col">Reference</th>'
                 f'<th scope="col" class="num">Difference [95% interval]</th></tr></thead><tbody>{rows}</tbody></table></div>')
    else:
        table = "No score yet."
    verdict = m.get("verdict")
    fields.append(("How it did", (f"<p>{escape(verdict['plain'])}</p>" if verdict else "") + table))
    fields += [("What it misses", escape(m["misses"])), ("How often it was wrong", escape(m["wrong"])),
               ("Is a result shown?", f'{"Yes" if m["show"]["shown"] else "No"}. {escape(m["show"]["why"])}')]
    if (lg := m.get("log")) and lg.get("rows") is not None:
        fields.append(("Rows logged so far", f'{lg["rows"]:,} rows from {escape(day(lg["first"]))} to '
                                             f'{escape(day(lg["last"]))}. A count only: no score is worked out from them before the read.'))
    elif m.get("how"):
        fields.append(("What is logged", escape(m["how"])))
    if w:
        fields.append(("The rule at the read", escape(w["rule"]) + (f" {escape(w['extension'])}" if w.get("extension") else "")))
    fields.append(("Records", ", ".join(f'<a href="{escape(x["href"])}">{escape(x["title"])}</a>' for x in m["records"])))
    return (f'<section>\n<h2 id="{escape(m["id"])}">{escape(m["name"])}</h2>\n<p class="sc-stage">{escape(scorecard_stage(m, today))}</p>\n'
            '<dl class="fields">' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in fields) + "</dl>\n</section>")


def scorecard_body(doc: dict, today: date) -> str:
    """The lead, the list of models with their stages, the measures in words, then a section for each model."""
    ms = doc["models"]
    return "\n".join(
        [f'<p class="lead">{escape(doc["claim"]["public_wording"])}</p>',
         '<ul class="sc-list">' + "".join(f'<li><a href="#{escape(m["id"])}">{escape(m["name"])}</a>: '
                                          f'{escape(scorecard_stage(m, today).split(":")[0].split(".")[0])}</li>' for m in ms) + "</ul>",
         "<p>" + " ".join(escape(v) for v in doc["measures"].values()) + " A 95% interval is the range the difference "
         "would fall in 95 times in 100 if the rows were drawn again. When it does not include zero, the difference is "
         "unlikely to be chance alone.</p>",
         *(scorecard_section(m, doc, today) for m in ms)])


def write_model_scorecard(site: Path, token: str | None = None, root: str | None = None, path: Path | None = None,
                          today: date | None = None) -> dict:
    """models.html, and data/research/model_scorecard.json, from the export (SCORECARD unless path), or the page saying
    none is shown. Returns the build's health entry."""
    path, today = path or SCORECARD, today or pd.Timestamp.now(tz="Europe/London").date()
    out = site / "data" / "research" / "model_scorecard.json"
    out.unlink(missing_ok=True)
    why = None
    if not path.is_file():
        why = "no export in this build"
    else:
        doc = json.loads(path.read_text())
        if doc.get("schema") != SCORECARD_SCHEMA or str(doc.get("version", "")).split(".")[0] != SCORECARD_MAJOR:
            why = f"export is {doc.get('schema')} {doc.get('version')}, not {SCORECARD_SCHEMA} {SCORECARD_MAJOR}.x"
    page = (TEMPLATE.parent / "models.html").read_text()
    if why:
        body = '<p class="notice">No scorecard is published in this build.</p>'
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
        body = scorecard_body(doc, today)
    if "<!-- SCORECARD -->" not in page:
        raise ValueError("models.html has lost <!-- SCORECARD -->, which write_model_scorecard fills")
    page = page.replace("<!-- SCORECARD -->", body, 1)
    (site / "models.html").write_text(with_counter(with_share_meta(page, "models.html", root or site_url()), token))
    return {"available": False, "why": why} if why else {"available": True, "models": len(doc["models"]),
                                                          "version": doc["version"]}


# A spot's overflow history, spot/<id>/profile/ (docs/MARKETS-2026-10.md): every monitored overflow
# upstream with its spills and spill hours each year 2021-2025, from the Environment Agency's annual returns
# (data/processed/annual_returns.parquet, OGL v3, credited in the terms). The list is the spot's
# data/upstream/<id>.json, which build() writes (write_upstream) before the pages, so the pages can be
# written again from a downloaded data/ alone. A prose page with no script, in the sitemap beside the
# spot's page; not in the offline copy, and not on the data page, which lists data files.
REWRITES += [('href="/clubs"', 'href="clubs.html"')]   # the page for clubs, centres and leaders (About links it)
# The page for sampling partners (docs/PARTNER-PROGRAMME-2026-11.md): groups and labs that share water-sample results.
REWRITES += [('href="/partners"', 'href="partners.html"')]


def write_quality_page(site: Path, overflows: pd.DataFrame | None, generated: pd.Timestamp | None = None,
                       token: str | None = None, live: Path | None = None, returns: Path | None = None,
                       root: str | None = None, longest_events: Path | None = None) -> None:
    """quality.html: the overflow records to correct, from the position conflicts' cases
    file, the live snapshot's positions, the annual returns' outlets, this build's overflow table
    (src/dipcast/quality.py) and each overflow's longest spill on record (monitor_anomalies.LONGEST_FILE,
    for the long_run list). A missing input leaves its part of the page saying so; nothing here stops
    the build."""
    from dipcast import quality
    try:
        cases = quality.load_cases()
    except Exception as e:  # noqa: BLE001 - a page of corrections must not stop the forecast publishing
        announce(f"quality.html without the position conflicts ({quality.CASES}): {e}")
        cases = pd.DataFrame(columns=["site_id", "company", "site_name", "gap_m", "rw_live", "rw_ar", "outcome", "reason"])
    empty = pd.DataFrame(columns=["lat", "lon"])
    try:
        snap = pd.read_parquet(live or config.state_read("live_latest.parquet"), columns=["site_id", "lat", "lon"])
        positions = snap.dropna(subset=["site_id"]).drop_duplicates("site_id", keep="last").set_index("site_id")
    except Exception as e:  # noqa: BLE001
        announce(f"quality.html without the live positions: {e}")
        positions = empty
    try:
        outlets = quality.latest_outlets(pd.read_parquet(returns or quality.RETURNS, columns=["site_id", "year", "lat", "lon"]))
    except Exception as e:  # noqa: BLE001
        announce(f"quality.html without the annual returns' outlets: {e}")
        outlets = empty
    from dipcast import monitor_anomalies
    try:   # each overflow's longest spill on record, for the long_run list: without it the list is left out
        longest = monitor_anomalies.load_longest(longest_events)
    except Exception as e:  # noqa: BLE001
        announce(f"quality.html without the long_run list (no {longest_events or monitor_anomalies.LONGEST_FILE}): {e}")
        longest = None
    as_of = generated or pd.Timestamp.now(tz="UTC")
    when = as_of.tz_convert("Europe/London").strftime("%-d %b %Y, %H:%M")
    try:   # as_of: live readings over FEED_CURRENT_H older than the build leave the long_run list "could not be checked"
        page = quality.site_page(cases, positions, outlets, overflows, when, MARK, longest=longest, as_of=as_of)
    except Exception as e:  # noqa: BLE001 - a display-only list must not stop the page or the build
        if longest is None:
            raise
        announce(f"quality.html without the long_run list: {e}")
        page = quality.site_page(cases, positions, outlets, overflows, when, MARK)
    (site / "quality.html").write_text(with_counter(with_share_meta(page, "quality.html", root or site_url()), token))


def write_profiles(site: Path, spots: list[dict], token: str | None = None, returns: Path | None = None,
                   root: str | None = None) -> int:
    """spot/<id>/profile/index.html for each spot (each with a page), joining its data/upstream/<id>.json
    to the annual returns. A spot with no file gets a short page saying why. Returns the number of pages
    with overflows listed. root: the published address, for each page's canonical link (site_url)."""
    from dipcast import profile
    root = root or site_url()
    lists = {}
    for r in spots:
        f = site / "data" / "upstream" / f"{r['id']}.json"
        if f.exists():
            lists[r["id"]] = pd.DataFrame(json.loads(f.read_text()).get("overflows") or [])
    wide = None
    if any(len(t) for t in lists.values()):
        path = returns or profile.RETURNS
        try:   # read once, pivot once, for every spot's overflows
            ids = set().union(*(set(t["site_id"]) for t in lists.values() if len(t)))
            wide = profile.yearly(profile.load_returns(path), ids)
        except Exception as e:  # noqa: BLE001 - the history beside the forecast must not stop the site
            announce(f"overflow history pages without the annual returns ({path}): {e}")
            wide = profile.yearly(pd.DataFrame(columns=profile.RETURN_FIELDS))
    n = 0
    for r in spots:
        t = lists.get(r["id"])
        t = profile.with_returns(t, wide=wide) if t is not None and len(t) else None
        n += t is not None
        (site / "spot" / r["id"] / "profile").mkdir(parents=True, exist_ok=True)
        if t is not None:
            (site / "spot" / r["id"] / "profile" / "monitored-storm-overflows.csv").write_text(
                profile.upstream_csv(r, t), encoding="utf-8")
        (site / "spot" / r["id"] / "profile" / "index.html").write_text(
            with_counter(with_phone_nav(profile.site_page(r, t, MARK, url=f"{root}spot/{r['id']}/profile/", root=root,
                                           durations=spill_durations_for(site, r["id"]) if t is not None else None)), token))
    return n


# One page for each monitored overflow upstream of a spot with a page, overflow/<id>/ (src/dipcast/overflow_record.py):
# its permit, spills each year, recent spills, the improvements recorded and a draft to send on, from open sources only.
# Written from data/upstream/ like the profiles, so they too can be written again from a downloaded data/. Prose pages
# with no script, in the sitemap; not in the offline copy, and not on the data page.


def upstream_rows(site: Path, spots: list[dict]) -> dict[str, list[dict]]:
    """{spot id: the overflows in its data/upstream/<id>.json}, for the spots whose id can be a folder name."""
    upstream = {}
    for r in spots:
        f = site / "data" / "upstream" / f"{r['id']}.json"
        if SPOT_ID.fullmatch(str(r["id"])) and f.is_file():
            upstream[r["id"]] = json.loads(f.read_text()).get("overflows") or []
    return upstream


def overflow_page_ids(site: Path, spots: list[dict]) -> set[str]:
    """The overflows write_overflow_pages gives a page, known before it runs: for the river pages' links."""
    from dipcast.overflow_reach import gather
    return set(gather(upstream_rows(site, spots), {r["id"]: str(r["name"]) for r in spots}))


def write_overflow_pages(site: Path, spots: list[dict], token: str | None = None, root: str | None = None,
                         generated: pd.Timestamp | None = None, returns: Path | None = None, record: Path | None = None,
                         winep: Path | None = None, upgrades: Path | None = None, dry: Path | None = None,
                         lengths: Path | None = None) -> list[str]:
    """overflow/<id>/index.html for every overflow in a spot's data/upstream/<id>.json whose id can be a folder name.
    A missing or unreadable source leaves its part of each page saying so; nothing here stops the build. Returns the
    ids written, sorted, for the sitemap."""
    from dipcast import overflow_record as orec
    from dipcast.overflow_reach import gather
    root = root or site_url()
    shutil.rmtree(site / "overflow", ignore_errors=True)   # an overflow no longer upstream of any spot loses its page
    found = gather(upstream_rows(site, spots), {r["id"]: str(r["name"]) for r in spots})
    if not found:
        return []

    def read(what: str, fn, default):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - a public record beside the forecast must not stop the site
            announce(f"overflow pages without {what}: {e}")
            return default
    returns_by = read("the annual returns", lambda: orec.load_returns(returns or config.PROCESSED / "annual_returns.parquet", found), {})
    record_by = read("the permits and improvement activity", lambda: orec.load_record(record or orec.RECORD), {})
    actions = read("the WINEP deadlines", lambda: orec.winep_actions(pd.read_parquet(winep or orec.WINEP), record_by), None)
    ups = read("the upgrade notes", lambda: read_upgrades(upgrades or UPGRADES), {})
    drys = read("the dry-weather counts", lambda: read_dry_weather(dry or DRY_WEATHER), {})
    spill = orec.spill_lengths(lengths or SPILL_DURATIONS)
    generated = generated if generated is not None else pd.Timestamp.now(tz="Europe/London")
    as_of = generated.tz_convert("Europe/London").strftime("%-d %b %Y, %H:%M")
    template = orec.TEMPLATE.read_text()
    for oid, o in found.items():
        company = o["row"].get("company")
        u = ups.get(oid)
        d = drys.get(oid)
        (site / "overflow" / oid).mkdir(parents=True, exist_ok=True)
        (site / "overflow" / oid / "index.html").write_text(with_counter(with_phone_nav(orec.site_page(
            oid, o, MARK, returns=returns_by.get(oid), record=record_by.get(oid), actions=None if actions is None else actions.get(oid, []),
            upgrade=u if u and u.get("company") == company else None, dry=d if d and d.get("company") == company else None,
            lengths=spill, root=root, as_of=as_of, template=template, generated=generated)), token))
    return sorted(found)


def write_wildlife_page(site: Path, spots: list[dict], directories: dict, water_ids: list[str], token: str | None = None,
                        root: str | None = None) -> bool:
    """wildlife/index.html: find a place by the wildlife recorded near it (wildlife_page.py; docs/DESIGN.md, "Wildlife
    near swim spots"). From the committed wildlife files only; no request. Spots and English and Welsh bathing waters
    with a page. Nothing here stops the build: a failure leaves the page out. Returns whether it was written."""
    from dipcast import water_pages, wildlife_page
    try:
        doc, sea = wildlife_page.held()
        if doc is None and sea is None:
            return False
        try:
            points = json.loads(BATHING_WATER_POINTS.read_text())
        except (OSError, ValueError):
            points = {}
        have = set(water_ids)
        waters = [(n, w) for n, w, _ in water_pages.waters(directories) if w["id"] in have]
        rows, unchecked = wildlife_page.rows(wildlife_page.places_from(spots, waters, points), doc, sea)
        html = wildlife_page.page(water_pages.TEMPLATE.read_text(), rows, unchecked, wildlife_page.made_day(doc), MARK,
                                  root or site_url())
        (site / wildlife_page.FOLDER).mkdir(parents=True, exist_ok=True)
        (site / wildlife_page.FOLDER / "index.html").write_text(with_counter(with_phone_nav(html), token))
        return True
    except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
        announce(f"Wildlife near swim spots not written: {e}")
        return False


def write_lake_pages(site: Path, spots: list[dict], token: str | None = None, root: str | None = None,
                     returns: Path | None = None, temps: Path | None = None, now: pd.Timestamp | None = None) -> list[str]:
    """lake/<slug>/ and lake/ (src/dipcast/lake_pages.py, docs/SEARCH-2026-12.md), with DIPCAST_LAKE_PAGES=1 only.
    Returns the slugs written, for the sitemap; with the switch off, or on any failure, none and no lake/ folder."""
    from dipcast import lake_pages, overflow_record
    shutil.rmtree(site / lake_pages.FOLDER, ignore_errors=True)
    if os.environ.get("DIPCAST_LAKE_PAGES", "").strip() != "1":
        return []
    try:
        root = root or site_url()
        lakes = lake_pages.plan(spots)
        if not lakes:
            return []
        upstream = upstream_rows(site, spots)
        ids = {o["id"] for lake in lakes for o in lake_pages.overflows(lake, upstream)}
        try:
            held = overflow_record.load_returns(returns or config.PROCESSED / "annual_returns.parquet", ids)
        except Exception as e:  # noqa: BLE001 - without the returns the table cannot say what was counted
            announce(f"Lake pages not written: the annual returns could not be read ({e})")
            return []
        doc = lake_pages.read_temperatures(temps or LAKE_TEMPS)
        paged = overflow_page_ids(site, spots)
        now = now if now is not None else pd.Timestamp.now(tz="Europe/London")
        as_of = now.tz_convert("Europe/London").strftime("%-d %B %Y")
        pages = {lake["slug"]: lake_pages.page(lake, upstream, held, doc, paged, as_of, root, MARK) for lake in lakes}
        pages[""] = lake_pages.index_page(lakes, root, MARK)
        for name, html in pages.items():
            folder = site / lake_pages.FOLDER / name
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "index.html").write_text(with_counter(with_phone_nav(html), token))
        return [lake["slug"] for lake in lakes]
    except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
        announce(f"Lake pages not written: {e}")
        shutil.rmtree(site / "lake", ignore_errors=True)
        return []


def guide_waters(site: Path, history: Path = config.RAW / "wales_rating_history.json") -> dict[str, dict]:
    """The water pages this build wrote, for the guides' shores the forecast does not cover: {id: {"classification":
    ...}}, with Natural Resources Wales' latest rating where it has one, {id: {"name": id}} where it has none."""
    rated = json.loads(history.read_text())["sites"] if history.exists() else {}
    out = {}
    for i in water_page_ids(site):
        years = rated.get(i) or []
        out[i] = {"id": i} | ({"classification": {"class": years[0][1].lower(), "year": years[0][0],
                                                   "history": [[y, c.lower()] for y, c in years]}} if years else {})
    return out


def write_region_guides(site: Path, spots: list[dict], token: str | None = None, root: str | None = None, day: str | None = None) -> list[tuple[str, str]]:
    """guide/<slug>/ (src/dipcast/region_guide.py), with DIPCAST_REGION_GUIDES=1 only. Today's levels are read from
    data/spots-lite.json by levels.js, as the river pages' are. Returns (slug, title) for each page written, for the
    sitemap and spots.html; with the switch off, or on any failure, none and no guide/ folder."""
    from dipcast import region_guide, river_pages
    shutil.rmtree(site / region_guide.FOLDER, ignore_errors=True)
    if os.environ.get("DIPCAST_REGION_GUIDES", "").strip() != "1":
        return []
    try:
        today = day or pd.Timestamp.now(tz="Europe/London").date().isoformat()
        run = subprocess.run(["node", str(river_pages.LEVELS_JS), str(site / "data" / "spots-lite.json"), today], check=True,
                             capture_output=True, text=True, timeout=120)
        made = region_guide.write(site, spots, json.loads(run.stdout), MARK, root or site_url(),
                                  wrap=lambda html: with_counter(with_phone_nav(html), token), waters=guide_waters(site))
        for g in made:
            if g["left"]:
                log.info("guide %s leaves out %s", g["slug"], "; ".join(f"{i} ({why})" for i, why in g["left"]))
        return [(g["slug"], g["title"]) for g in made]
    except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
        announce(f"Region guides not written: {e}")
        shutil.rmtree(site / region_guide.FOLDER, ignore_errors=True)
        return []


def waters_outside(directories: dict, results: list[dict]) -> int:
    """How many official bathing waters have no place of their own among the spots: the number the home page gives. A
    water that is a place under its own id, or 'bw-' and it (water_pages.forecast_place's rule), is counted once, as
    that place."""
    ids = {str(w["id"]) for d in directories.values() for w in (d or {}).get("sites") or [] if w.get("id")}
    spots = {r.get("id") for r in results}
    return sum(i not in spots and f"bw-{i}" not in spots for i in ids)


def water_page_ids(site: Path) -> list[str]:
    """The bathing waters this build wrote a page for: swimmers can leave a note at each (visits.js)."""
    # The folder's name as written here, not water_pages.FOLDER: the forecast half must import no page source (test_page_only.py).
    return sorted(p.parent.name for p in (site / "water").glob("*/index.html"))


def write_water_pages(site: Path, directories: dict, token: str | None = None, root: str | None = None,
                      spots: list[dict] | None = None, venues: list[dict] | None = None, places: list[dict] | None = None) -> list[str]:
    """water/<id>/index.html for every bathing water in the coverage page's five directories (water_pages.py): the
    row's own lines on a page with an address, so a beach can be linked and found by its name. directories:
    {nation: snapshot or None}. A water whose page cannot be written is announced and left out; nothing here stops
    the build. venues: the paid swimming venues to page beside them (venue_pages.py), listed in the same hub and
    index.json. places: the free swimming places with no official test (swim_places.py), in the same way.
    Returns the official waters' ids written, in the directories' order, for the sitemap."""
    from dipcast import water_pages
    root, actions = root or site_url(), actions_url()
    shutil.rmtree(site / water_pages.FOLDER, ignore_errors=True)   # a water a source drops loses its page
    template, ids, failed = water_pages.TEMPLATE.read_text(), [], []
    try:
        points = json.loads(BATHING_WATER_POINTS.read_text())
    except (OSError, ValueError):
        points = {}   # England and Wales then have no position: found by name only, and no Nearby section
    # Each water's Nearby section: the forecast places and the other waters near it (spots: those with a page).
    where = {w["id"]: water_pages.position(n, w, points) for n, w, _ in water_pages.waters(directories)}
    placed = [(w["id"], w["name"], where[w["id"]]) for _, w, _ in water_pages.waters(directories) if where[w["id"]]]
    # Each water's samples figure, from the committed sample histories (sample_history.py): no request.
    # The wave buoys' latest readings, one request for every page (wavenet.py); down or off: no section anywhere.
    from dipcast import buoy_temp, wavenet
    buoys = wavenet.load()
    measured_sea = buoy_temp.load()   # the sea's temperature at the regional buoys; off unless its switch is on
    if buoys["state"] != "shown":
        announce(f"Wave buoys {buoys['state']}: no buoy readings on beach pages")
    log.info("buoy sea temperature: %s", measured_sea)   # the record of use the licence asks for
    if measured_sea["state"] == "unavailable":
        announce("Regional wave buoys unavailable: no measured sea temperature on beach pages")
    # Rain at the EA gauges nearest each English beach (beach_gauges.py): fetched in a thread from the start of the
    # build (build() starts it), taken here after at most COLLECT_S; off or down: no gauge tile anywhere.
    from dipcast import beach_gauges
    rain_gauges = beach_gauges.collect()
    log.info("beach rain gauges: %s", rain_gauges)
    if rain_gauges["state"] in ("unavailable", "no table"):
        announce(f"Beach rain gauges {rain_gauges['state']}: no gauge readings on beach pages")
    elif rain_gauges["state"] != "shown":
        announce(f"Beach rain gauges {rain_gauges['state']}: some readings are from earlier builds")
    # Waves and wind by the hour at UK sea waters (coast_hours.py), read in the same way; off or down: no section.
    from dipcast import coast_hours
    sea_hours = coast_hours.collect()
    log.info("coast hours: %s", sea_hours)
    if sea_hours["state"] in ("unavailable", "late") or sea_hours.get("note"):
        announce(f"Waves and wind by the hour {sea_hours['state']}: {sea_hours.get('note') or 'not on beach pages'}")
    n = coast_hours.write_weather(site / coast_hours.WEATHER_FOLDER)
    log.info("beach weather: %d files", n)
    # A real photo at the top of a few much-visited beach pages (water_photos.py).
    from dipcast import water_photos
    log.info("water photos: %d", water_photos.place(site))
    # The satellite picture under that section's arrows (beach_pictures.py); none held: the section without it.
    from dipcast import beach_pictures
    if coast_hours.on():
        n = beach_pictures.place(site)
        log.info("beach pictures: %d", n)
        if n:
            log.info("recent beach pictures: %s", attach_beach_recent(site))
        if not n:
            announce("Beach pictures: none on beach pages")
    from dipcast import sample_history as sh
    histories = {}
    for nation, (key, _) in water_pages.HISTORY_KEYS.items():
        doc, why = sh.read(key)
        histories[nation] = {} if why else {x["id"]: (key, x) for x in doc["sites"]}
    # Each water's share card (water_cards.py, 11 December 2026): drawn only when its words changed since the card kept
    # in the cache (which persists with the state), and for at most DRAW_BUDGET_S a build.
    from dipcast import water_cards
    shutil.rmtree(site / water_cards.FOLDER, ignore_errors=True)
    card_cache, drawing, cards_s, n_cards = config.CACHE / "water_cards", 0.0, 0.0, {"drawn": 0, "kept": 0, "none": 0}
    for nation, water, snapshot in water_pages.waters(directories):
        try:
            near = water_pages.nearby(where[water["id"]], water["id"], spots or [], placed)
            key, held = histories.get(nation, {}).get(water["id"], (None, None))
            history = {"samples": sh.site_samples(key, held), "line": held.get("line")} if held else None
            # A forecast place that is this water (the Scotland trial's three SEPA waters): the opening links it.
            html = water_pages.page(nation, water, snapshot, MARK, root=root, template=template, near=near, history=history,
                                    at=where[water["id"]], place=water_pages.forecast_place(water, spots))
        except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
            failed.append(f"{water.get('id')}: {e}")
            continue
        t0 = time.perf_counter()
        try:
            card = water_cards.write(site, nation, water, html, card_cache, may_draw=drawing < water_cards.DRAW_BUDGET_S)
        except Exception as e:  # noqa: BLE001 - a preview picture must never stop the page
            log.warning("share card for water %s not made: %s", water.get("id"), e)
            card = None
        cards_s += time.perf_counter() - t0
        if card and card[2]:
            drawing += time.perf_counter() - t0
        if card:
            html = water_cards.with_card(html, root, card[0], card[1], water["name"])
        n_cards["drawn" if card and card[2] else "kept" if card else "none"] += 1
        if actions and "data-save-water=" in html:   # the counter's address, for a save and a return (preview/savedback.js)
            html = html.replace("</head>", ACTIONS_META.format(url=escape(actions)) + "</head>", 1)
        (site / water_pages.FOLDER / water["id"]).mkdir(parents=True, exist_ok=True)
        (site / water_pages.FOLDER / water["id"] / "index.html").write_text(with_counter(with_phone_nav(html), token))
        ids.append(water["id"])
    # Paid swimming venues (venue_pages.py) and free swimming places with no official test (swim_places.py): beside the
    # official waters, with no forecast.
    from dipcast import swim_places, venue_pages
    held, held_places = [], []
    # A place that has become a forecast spot keeps its address, which opens the spot's page, and is listed only there.
    with_page = {s["id"] for s in spots or []}
    moved = [p for p in places or [] if p.get("spot") in with_page]
    for p in moved:
        (site / water_pages.FOLDER / p["id"]).mkdir(parents=True, exist_ok=True)
        (site / water_pages.FOLDER / p["id"] / "index.html").write_text(swim_places.moved_page(p, root))
    places = [p for p in places or [] if p not in moved]
    for v, pages, kept in [(v, venue_pages, held) for v in venues or []] + [(p, swim_places, held_places) for p in places or []]:
        try:
            near = water_pages.nearby((v["lat"], v["lon"]), v["id"], spots or [], placed)
            html = pages.page(v, MARK, root=root, template=template, near=near)
        except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
            failed.append(f"{v.get('id')}: {e}")
            continue
        (site / water_pages.FOLDER / v["id"]).mkdir(parents=True, exist_ok=True)
        (site / water_pages.FOLDER / v["id"] / "index.html").write_text(with_counter(with_phone_nav(html), token))
        if v.get("photo"):
            shutil.copy(venue_pages.PHOTOS / v["photo"]["file"], site / water_pages.FOLDER / v["id"] / "photo.jpg")
        kept.append(v)
    if failed:
        announce(f"{len(failed)} bathing-water pages not written: {'; '.join(failed[:5])}")
    log.info("water share cards: %d drawn, %d kept from the cache, %d left with the shared picture, %.1f s",
             n_cards["drawn"], n_cards["kept"], n_cards["none"], cards_s)
    if ids or held or held_places:   # water/, every one of these pages as a plain link: without it some had no link from any page
        hub = water_pages.hub_page(directories, set(ids), MARK, root, venue_pages.index_html(held) + swim_places.index_html(held_places))
        (site / water_pages.FOLDER / "index.html").write_text(with_counter(with_phone_nav(hub), token))
        from dipcast import beaches_page   # beaches/, where Home's Beaches button goes
        (site / beaches_page.FOLDER).mkdir(parents=True, exist_ok=True)
        (site / beaches_page.FOLDER / "index.html").write_text(with_counter(with_phone_nav(beaches_page.page(directories, set(ids), where, MARK, root)), token))
    if ids or held or held_places:   # the names, for the home page's search (preview/app.js, findWaters): read only when someone searches
        found = water_pages.index(directories, set(ids), points)
        found["waters"] += venue_pages.rows(held) + swim_places.rows(held_places)
        (site / water_pages.FOLDER / "index.json").write_text(json.dumps(found, ensure_ascii=False, separators=(",", ":")))
        from dipcast import beach_quick   # the map's previews and cards of beaches
        try:
            (site / water_pages.FOLDER / "quick.json").write_text(json.dumps(beach_quick.quick(directories, set(ids), points),
                                                                             ensure_ascii=False, separators=(",", ":")))
        except Exception as e:  # noqa: BLE001 - the map then says less of a beach; its page has it all
            announce(f"The map's beach previews not written: {e}")
    return ids


# Every spot, spots.html: the spots with a page of their own, each an ordinary link to it, by area
# (spots.csv's `area`) A-Z and A-Z within each. The home list and the map are drawn by the page's script,
# so until 24 Oct 2026 no page linked a spot's page in its HTML; search engines had the sitemap alone, and
# Google listed the home page alone. The app's foot links it, on the home page and every spot's page. A
# prose page with no script, in the sitemap; not in the offline copy. It gives no counts or levels, which
# would go stale between builds.
EVERY_SPOT = TEMPLATE.parent / "spots.html"
EVERY_SPOT_DESCRIPTION = ("Every river and lake swim spot on SwimSignal, in England and on trial in Scotland, by area, "
                          "each linked to its page, with a five-day pollution risk forecast where there is one.")
NO_AREA = "Other spots"   # a spot with no area in spots.csv: last, so no group is without a name


def write_notebook(site: Path, token: str | None, root: str) -> dict:
    """notebook/: each river group's published results as a timeline, with the river level and rain around each sampling
    day and room for a reader's own notes kept in their browser (src/dipcast/notebook.py, docs/NOTEBOOK-2026-12.md).
    From the group files, their fetched context and what the build has written; no request. A failure leaves no
    notebook and the river pages without its link."""
    from dipcast import notebook, river_pages as rp
    try:
        foot = re.search(r'<footer class="site-foot">.*?</footer>', (TEMPLATE.parent / "water.html").read_text(), re.S).group(0)
        h = notebook.write(site, rp.BRAND_SVG, foot, wrap=lambda html, path: with_counter(with_share_meta(html, path, root), token))
    except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
        shutil.rmtree(site / notebook.FOLDER, ignore_errors=True)
        announce(f"community notebook not written: {e}")
        return {}
    log.info("community notebook: %d groups, %d rivers", h["notebook_groups"], h["notebook_rivers"])
    return h


def write_river_pages(site: Path, token: str | None, root: str, generated: pd.Timestamp | None,
                      overflow_ids: set[str] | None = None) -> list[dict]:
    """river/<slug>/index.html for every river with a listed place or at least river_pages.MIN_OVERFLOWS monitored
    overflows on it (src/dipcast/river_pages.py, docs/DESIGN.md "River pages" and "Every river"), river/index.html (the
    rivers by region), river/index.json (each place's river page, for the place page's link), and a page that sends a
    reader on from each first page's address whose river is now named otherwise (river_pages.moved). From what the build
    has already written or holds: data/spots-lite.json (the places' levels, by levels.js in Node: river_pages.LEVELS_JS),
    data/anypoint/ (the forecast along each river, by anypoint.js in Node: river_pages.ALONG_JS), data/overflows.geojson
    (each overflow's live state), the river network and overflow table the forecast loaded, and the poll history in the
    state (every spill of the last 48 hours; without it, each overflow's latest event). So it makes no request, and a
    page-only build writes the same pages from the published data. Returns a row for each page written; on any failure
    no river page is written, the build says why, and the site publishes without them."""
    from dipcast import river_pages as rp
    out = site / rp.FOLDER
    shutil.rmtree(out, ignore_errors=True)   # a river that loses its last listed place loses its page
    lite, geo = site / "data" / "spots-lite.json", site / "data" / "overflows.geojson"
    if not (lite.is_file() and geo.is_file()):
        announce("river pages not written: data/spots-lite.json or data/overflows.geojson is missing")
        return []
    t0 = time.perf_counter()
    try:
        from dipcast.scotland_trial import england_only
        ov = england_only(_overflows())   # the forecast's table: loading it loaded the network, so _net() costs nothing
        if ov is None or not len(ov):
            announce("river pages not written: no overflow table")
            return []
        net = _net()
        table = rp.with_live(ov, rp.live_table(json.loads(geo.read_text())))
        now = (generated if generated is not None else pd.Timestamp.now(tz="UTC")).tz_convert("UTC")
        today = now.tz_convert("Europe/London").date().isoformat()
        run = subprocess.run(["node", str(rp.LEVELS_JS), str(lite), today], check=True,
                             capture_output=True, text=True, timeout=120)
        levels = json.loads(run.stdout)
        spills = rp.Spills.read(config.state_read("live_history.parquet"), config.state_read("live_latest.parquet"),
                                config.state_read("poll_log.parquet"), set(table["site_id"]), now)
        if spills is None:
            announce("river pages: no poll history in the state, so each overflow's latest spill alone is drawn")
        foot = re.search(r'<footer class="site-foot">.*?</footer>', (TEMPLATE.parent / "water.html").read_text(), re.S).group(0)
        from dipcast import york_page
        rows = rp.build_pages(site, net, table, levels, now, set(overflow_ids or []), foot,
                              wrap=lambda html, path: with_counter(with_share_meta(html, path, root), token),
                              spills=spills, anypoint=site, root=root, say=log.info,
                              passport=rp.river_passport.Inputs.read(site),
                              york=york_page.read_saved(config.CACHE / "york_readings.json") if york_page.SPOT in levels else None)
        (out / "index.json").write_text(json.dumps(rp.index(rows), ensure_ascii=False, separators=(",", ":")))
        (out / "find.json").write_text(json.dumps(rp.find_index(rows), ensure_ascii=False, separators=(",", ":")))
        for old, new in rp.moved(rows).items():   # a first page's address whose river is now named otherwise
            (out / old).mkdir(parents=True, exist_ok=True)
            (out / old / "index.html").write_text(moved_page(f"{root}{rp.FOLDER}/{new}/"))
    except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
        shutil.rmtree(out, ignore_errors=True)
        announce(f"river pages not written: {e}")
        return []
    log.info("river pages: %d written in %.1f s", len(rows), time.perf_counter() - t0)
    return rows


def every_spot_body(spots: list[dict], rivers: list[dict] | None = None, waters: int = 0, lakes: bool = False, guides: list[tuple[str, str]] | None = None) -> str:
    """The page's <main>: the opening, the areas as a contents list, then each area's spots, then the river pages
    (write_river_pages' rows), when there are any."""
    by: dict[str, list[dict]] = {}
    for s in spots:
        by.setdefault(str(s.get("area") or "").strip() or NO_AREA, []).append(s)
    areas = sorted(by, key=lambda a: (a == NO_AREA, a.casefold()))
    out = ['<h1>Every spot</h1>',
           '<p class="lead">These are the river and lake swim spots on SwimSignal, by area. Each has its own page. '
           'Where a monitored storm overflow is found upstream, the page has the pollution risk for the next five days. '
           'It is a forecast, not a water test.</p>',
           '<nav class="toc" aria-labelledby="toc-h"><h2 id="toc-h">Areas</h2><ol>'
           + "".join(f'<li><a href="#{area_slug(a)}">{escape(a)}</a></li>' for a in areas) + '</ol></nav>']
    for a in areas:
        rows = sorted(by[a], key=lambda s: str(s["name"]).casefold())
        out.append(f'<h2 id="{area_slug(a)}">{escape(a)}</h2>')
        out.append('<ul class="spots">' + "".join(f'<li><a href="spot/{escape(str(s["id"]))}/">{escape(str(s["name"]))}</a></li>'
                                                   for s in rows) + '</ul>')
    if rivers:   # the rivers with a listed place here; every river, by region, on river/ (river_pages.index_page)
        placed = [r for r in rivers if r.get("places")]
        out.append(f'<h2 id="rivers">Rivers</h2><p><a href="river/">Every river: {len(rivers)} rivers, by region</a>. '
                   'Each page has the sewage spill risk along the river for the next five days, every storm overflow on it '
                   'and up the streams that feed it, and which spilled in the last 48 hours. The rivers with a listed place:</p>')
        out.append('<ul class="spots">' + "".join(f'<li><a href="river/{escape(r["slug"])}/">{escape(r["title"])}</a></li>'
                                                   for r in sorted(placed, key=lambda r: r["title"].casefold())) + '</ul>')
    if guides:
        out.append('<h2 id="guides">Guides</h2><ul class="spots">'
                   + "".join(f'<li><a href="guide/{escape(s)}/">Where to swim: {escape(t)}</a></li>' for s, t in guides) + '</ul>')
    if lakes:
        out.append('<h2 id="lakes">Lakes</h2><p><a href="lake/">Lakes with more than one listed place</a>.</p>')
    if waters:
        out.append(f'<h2 id="waters">Bathing waters</h2><p><a href="water/">{waters} bathing and monitored waters</a> on the '
                   'coast and inland in the UK and Ireland, each with what its official body publishes.</p>')
    out.append('<p>A spot missing? <a href="feedback.html?type=spot">Ask for it to be added</a>.</p>')
    return "\n".join(out)


def write_every_spot(site: Path, spots: list[dict], root: str, token: str | None = None, rivers: list[dict] | None = None,
                     waters: int = 0, lakes: bool = False, guides: list[tuple[str, str]] | None = None) -> None:
    """spots.html, from the spots with a page of their own (write_pages passes the ones it wrote) and the river pages."""
    slots = {"mark": MARK, "body": every_spot_body(spots, rivers, waters, lakes, guides), "description": escape(EVERY_SPOT_DESCRIPTION)}
    page = EVERY_SPOT.read_text()
    missing = set(re.findall(r"\{\{(\w+)\}\}", page)) - slots.keys()
    if missing:
        raise ValueError(f"spots.html has slots this build does not fill: {sorted(missing)}")
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: slots[m.group(1)], page)
    (site / "spots.html").write_text(with_counter(with_share_meta(page, "spots.html", root), token))


def write_ratings(site: Path, coastal: dict | None, wales: dict | None, spots: list[dict], root: str,
                  token: str | None = None, water_ids: list[str] | None = None) -> int:
    """ratings.html: this year's bathing water ratings in England and Wales against last year's (ratings_page.py),
    from the rating histories the directories already carry. Returns how many waters it lists; with none, or on any
    failure, no page is written and the build goes on."""
    from dipcast import ratings_page
    (site / "ratings.html").unlink(missing_ok=True)
    try:
        rows = ratings_page.rows(coastal, wales, spots, set(water_ids or []), {s["id"] for s in spots})
        if not rows:
            return 0
        slots = {"mark": MARK, "body": ratings_page.body(rows, ratings_page.years(coastal, wales, spots)), "description": escape(ratings_page.description(rows)),
                 "title": f'Bathing water ratings, {rows[0]["year"]}: what changed'}
        page = ratings_page.TEMPLATE.read_text()
        page = re.sub(r"\{\{(\w+)\}\}", lambda m: slots[m.group(1)], page)
        (site / "ratings.html").write_text(with_counter(with_share_meta(page, "ratings.html", root), token))
        return len(rows)
    except Exception as e:  # noqa: BLE001 - a page beside the forecast must not stop the site
        announce(f"ratings.html not written: {e}")
        return 0


def write_cards(site: Path, results: list[dict], generated_at: str, root: str, alerts_ok: bool = True) -> dict:
    """site/cards/: the weekend and storm cards, their captions and the unlisted page that shows them
    (src/dipcast/cards.py). The weekend levels are this run's alerts.json, the page's own rules; a
    copy left from an earlier run is not used. Nothing here stops the build: a failure is a warning
    in the build log, and the site publishes without the cards."""
    try:
        from dipcast import cards
        path = site / "data" / "alerts.json"
        alerts = json.loads(path.read_text()) if alerts_ok and path.exists() else None
        if alerts is not None and alerts.get("generated_at") != generated_at:
            alerts = None
        return cards.write_cards(site / "cards", results, alerts, generated_at, root)
    except Exception as e:  # noqa: BLE001 - cards to post must never stop the site publishing
        log.warning("cards not written: %s", e)
        return {"warning": f"cards not written: {e}"}


def write_spot_cards(site: Path, results: list[dict], generated_at: str, alerts_ok: bool = True) -> dict[str, str]:
    """site/cards/spot/<id>.jpg, each spot's share card with its level in the page's own words (this
    run's alerts.json; src/dipcast/cards.py). Returns {id: alt}. Nothing here stops the build: without
    the cards the pages keep the shared picture, and the log says why."""
    try:
        from dipcast import cards
        path = site / "data" / "alerts.json"
        alerts = json.loads(path.read_text()) if alerts_ok and path.exists() else None
        return cards.write_spot_cards(site / "cards" / "spot", results, alerts, generated_at)
    except Exception as e:  # noqa: BLE001 - a picture for previews must never stop the site publishing
        log.warning("spot share cards not written: %s", e)
        return {}


def write_sign(site: Path, spot: dict, root: str, token: str | None = None) -> None:
    """A spot's sign, spot/<id>/sign/index.html, and its QR code as a file, spot/<id>/qr.svg."""
    from dipcast.signs import page_url, qr_file, sign_page
    (site / "spot" / spot["id"] / "sign").mkdir(parents=True, exist_ok=True)
    (site / "spot" / spot["id"] / "sign" / "index.html").write_text(with_counter(with_phone_nav(sign_page(spot, root, MARK), count=False), token))
    (site / "spot" / spot["id"] / "qr.svg").write_text(qr_file(page_url(root, spot["id"])))


def replay_files(site: Path, results: list[dict], upstream: dict[str, list[dict]], generated: pd.Timestamp,
                 write=None) -> dict:
    """data/spot/<id>-replay.json, the last 48 hours upstream (prototype, ?replay=1 only, src/dipcast/replay.py):
    from the poll history, the poll log, the rain cache and this build's results, so no request. After
    write_app_data, which clears data/spot/. A failure is announced and recorded in the build health,
    {"written": 0, "warning": ...}: a replay must never stop the site publishing."""
    try:
        if write is None:
            from dipcast.replay import write_replays as write
        out = write(site, results, upstream, generated.tz_convert("UTC"))
    except Exception as e:  # noqa: BLE001
        out = {"written": 0, "warning": f"catchment replay not written: {e}"}
    if out.get("warning"):
        announce(out["warning"])
    return out


def plume_files(site: Path, results: list[dict], upstream: dict[str, list[dict]], generated: pd.Timestamp,
                write=None) -> dict:
    """data/spot/<id>-plume.json, the routes the spill map moves the replay's spills along (src/dipcast/plume.py,
    site/plume.js): from the river network and the replay files, so no request. After replay_files. A failure is
    announced and recorded in the build health, as the replay's is: a map must never stop the site publishing."""
    try:
        if write is None:
            from dipcast.plume import write_plumes as write
        out = write(site, results, upstream, generated.tz_convert("UTC"))
    except Exception as e:  # noqa: BLE001
        out = {"written": 0, "warning": f"spill map routes not written: {e}"}
    if out.get("warning"):
        announce(out["warning"])
    return out


def write_site_pages(site: Path, results: list[dict], generated: pd.Timestamp, spot_cards: dict[str, str], *, coastal: dict,
                     wales: dict, scotland: dict, ireland: dict, northern_ireland: dict) -> int:
    """write_pages with this run's settings. build() and rebuild_pages() both write the pages through here, so a
    page-only build cannot be given different arguments from a full one."""
    from dipcast import swim_places, venue_pages
    push, email, ask = push_config(), email_config(), ask_config()
    n = write_pages(site, results, os.environ.get(COUNTER_TOKEN_ENV, "").strip(), day=generated.date().isoformat(),
                       push=push is not None, coastal=coastal, wales=wales, scotland=scotland, email=email is not None,
                       ireland=ireland, northern_ireland=northern_ireland, support=support_url(), tiles=tile_config(),
                       push_dates=bool(push and push.get("dates")), ask=ask is not None,
                       push_advice=bool(push and push.get("advice")), push_clears=bool(push and push.get("clears")),
                       push_suits=bool(push and push.get("suits")),
                       push_watch=bool(push and push.get("watch")), push_watch_rivers=bool(push and push.get("watch_rivers")), actions=actions_url(), spot_cards=spot_cards, cards_v=generated.strftime("%Y%m%d%H%M"),
                       overflows=_overflows(), generated=generated, rivers=True, venues=venue_pages.read(), places=swim_places.read())
    lean_assets(site)   # after every script and stylesheet is copied
    return n


# A page-only build (docs/PAGE-ONLY-BUILDS-2026-11.md). A push to main that changes only what the pages are made from
# (scripts/page_only.py decides) need not forecast again: rebuild_pages writes the pages over the last build's
# published site, whose data/ it leaves as it is, so every page gives that forecast's own issue time. BUILT_FILE is
# the full build's note to it, kept with the state: which forecast the state belongs to, and the settings it had.
BUILT_FILE = "site_build.json"
NATIONS = ("wales", "scotland", "ireland", "northern_ireland")
# Settings that are paths on the machine, not choices about the site. The Open-Meteo key is a secret: only whether
# it is set goes into the hash.
WRITTEN_AFTER_PAGES = ("since-last.json", "since-yesterday.json", "watch.json")   # issue_history.record_and_publish, the last thing build() writes, and write_watch
SETTINGS_NOT_HASHED = ("DIPCAST_ROOT", "DIPCAST_STATE", "DIPCAST_CACHE")
SETTINGS_SET_ONLY = ("DIPCAST_OPEN_METEO_KEY",)


class PagesOnlyUnsafe(RuntimeError):
    """The pages cannot be written from the published data as a full build would write them: build in full."""


def build_settings() -> str:
    """A hash of the DIPCAST_ settings this run has, names and values (for a secret, only whether it is set). A
    setting changed since the forecast was made can change the data as well as the pages, so a page-only build
    whose hash differs from the full build's is not safe."""
    h = hashlib.sha256()
    for k in sorted(os.environ):
        if not k.startswith("DIPCAST_") or k in SETTINGS_NOT_HASHED or not os.environ[k].strip():
            continue
        h.update(f"{k}={'set' if k in SETTINGS_SET_ONLY else os.environ[k].strip()}\n".encode())
    return h.hexdigest()[:16]


def rebuild_pages(site: Path = SITE, built: Path | None = None) -> dict:
    """Every page again, over a published site whose data/ stays as it is: the last build's forecast with this
    commit's pages. Raises PagesOnlyUnsafe, before anything is written, unless the state is that forecast's and
    the settings are the ones it was made with. It asks the network for the reviews alone, as a build does.
    What it runs again is what reads the page sources (src/dipcast/site, src/dipcast/pages, the prerender scripts
    and alerts.js): alerts.json and the cards, by the page's own rules, the pages, and the reviews' sections in
    them. The Lab's paths, which a build makes from its own network, are the last build's, put back."""
    t0 = time.time()
    data = site / "data"
    try:
        doc = json.loads((data / "spots.json").read_text())
        results, generated = doc["spots"], pd.Timestamp(doc["generated_at"])
        coastal = json.loads((data / "coastal.json").read_text())
        nations = {name: json.loads((data / f"{name}.json").read_text()) for name in NATIONS}
    except (OSError, KeyError, TypeError, ValueError) as e:
        raise PagesOnlyUnsafe(f"the published data cannot be read ({e})") from e
    try:
        note = json.loads((built or config.state_read(BUILT_FILE)).read_text())
    except (OSError, ValueError) as e:
        raise PagesOnlyUnsafe(f"no note from the full build in the state ({e})") from e
    if note.get("generated_at") != doc["generated_at"]:
        raise PagesOnlyUnsafe(f"the state is the forecast of {note.get('generated_at')}, the published data that of {doc['generated_at']}")
    if note.get("settings") != build_settings():
        raise PagesOnlyUnsafe("a DIPCAST_ setting has changed since the forecast was made")
    push, email, ask = push_config(), email_config(), ask_config()
    for key, now in (("push", push), ("email", email), ("ask", ask), ("credits", data_credits(site_url()))):
        if doc.get(key) != now:
            raise PagesOnlyUnsafe(f"spots.json was written with another {key} setting")
    health: dict = {"pages_only": True, "generated_at": doc["generated_at"], "forecast_commit": doc.get("commit")}
    paths, kept = site / "lab" / "assets" / "paths", None
    if paths.is_dir():   # write_lab puts the repository's copy there; the last build's own goes back below
        kept = site / ".lab-paths-kept"
        shutil.rmtree(kept, ignore_errors=True)
        shutil.copytree(paths, kept)
    # What a build writes into data/ after the pages, so the data page, which lists data/, does not list it:
    # set aside while the pages are written, as it was not there when the full build wrote them.
    later = [(data / name, site / f".{name}.kept") for name in WRITTEN_AFTER_PAGES if (data / name).is_file()]
    for f, aside in later:
        f.replace(aside)
    try:
        alerts_ok = write_alerts(site, site_url(), push is not None or email is not None)
        spot_cards = write_spot_cards(site, results, generated.isoformat(), alerts_ok)
        health["spot_cards"] = len(spot_cards)
        health["spot_pages"] = write_site_pages(site, results, generated, spot_cards, coastal=coastal, **nations)
    finally:
        for f, aside in later:
            aside.replace(f)
    from dipcast.reviews import write_reviews
    try:
        health["reviews"] = write_reviews(site, spot_ids=[*(r["id"] for r in results), *water_page_ids(site)], fetch=True)
    except Exception as e:  # noqa: BLE001 - as in build(): reviews must never stop the site publishing
        health["reviews"] = {"warning": f"reviews not written, so the site shows none this time: {e}"}
    if health["reviews"].get("warning"):
        announce(health["reviews"]["warning"])
    if kept is not None:
        if paths.is_dir():
            shutil.rmtree(paths)
            shutil.copytree(kept, paths)
            write_lab_refresh(site, paths_from_build=True)
        shutil.rmtree(kept)
    health["cards"] = write_cards(site, results, generated.isoformat(), site_url(), alerts_ok)
    summary = {**health, "seconds": round(time.time() - t0, 1)}
    log.info("pages rebuilt on the forecast of %s: %s", doc["generated_at"], summary)
    return summary


# River places whose Welsh overflows within 60 km are all Hafren Dyfrdwy's (src/dipcast/hafren.py), checked 2 January 2027.
HAFREN_COVERS = {"bw-ukg2200-36060", "bw-ukg2200-36071"}


def build(refresh: bool = True) -> dict:
    t0 = time.time()
    require_spill_model()
    from dipcast import beach_gauges
    beach_gauges.start()   # the EA's slow rain readings for the beach pages, while the forecast runs
    from dipcast import coast_hours
    coast_hours.start()   # waves and wind by the hour for the beach pages, the same way; nothing while its switch is off
    if refresh:
        refresh_all(_net())
        reload_caches()
    spots = load_spots()
    prefetch_rain(spots)
    results, upstream, traces, cuts = [], {}, {}, {}
    from dipcast import input_log, welsh_gap
    input_log.start()
    for r in spots.itertuples(index=False):
        try:
            kind, river = spot_hints(r.kind, r.river)
            f = forecast_point(float(r.lat), float(r.lon), gauge=False, include_contributors=ALL_CONTRIBUTORS,
                               kind_hint=kind, river_hint=river, name=r.name, ensemble=True)
            upstream[r.id] = f.get("contributors", [])   # all of them, for the organisers' page
            f["contributors"] = f.get("contributors", [])[:KEEP_CONTRIBUTORS]
        except Exception as e:  # noqa: BLE001 - one bad spot must not sink the site
            log.error("%s: %s", r.name, e)
            f = {"error": f"forecast failed: {e}"}
        try:   # the river the forecast traced, for the spot's map (write_traces)
            traces[r.id], cuts[r.id] = spot_trace_parts(_net(), float(r.lat), float(r.lon), r.kind, r.river, r.name)
        except Exception as e:  # noqa: BLE001 - a map line must not sink the site
            log.warning("%s: no upstream trace (%s)", r.name, e)
        f = welsh_gap.withhold(r.id, f)   # after the forecast and its log, which the 2027 reads use
        results.append({"id": r.id, "name": r.name, "kind": r.kind, "river": _river_of(r), "source": r.source,
                        "notes": r.notes, "lat": float(r.lat), "lon": float(r.lon),
                        **({"area": r.area} if getattr(r, "area", "") else {}),   # the list's groups in A-Z
                        **({"osm_id": r.osm_id} if getattr(r, "osm_id", "") else {}),
                        **({"trial": r.trial} if getattr(r, "trial", "") else {}), **f})
    # The model inputs behind the spots' logged chances, right after they are logged (src/dipcast/input_log.py).
    inputs_kept = input_log.flush()
    for r, row in zip(results, spots.itertuples(index=False), strict=True):   # the Scotland trial
        if r.get("trial") != "scotland":
            continue
        # No loch outline is loaded for Scotland, so a lake's water is named by its link, which can be a burn
        # running into it (Dores: "Allt a' Mhinisteir"): the spot's own loch from spots-scotland.csv instead.
        if r.get("kind") == "lake" and str(row.river or "").strip() and isinstance(r.get("location"), dict):
            r["location"] = {**r["location"], "watercourse": str(row.river).strip()}
        if isinstance(r.get("ecoli_scope"), dict):   # the E. coli model was fitted on English samples only
            note = r["ecoli_scope"].get("note") or ""
            r["ecoli_scope"] = {**r["ecoli_scope"], "water_body_validated": False,
                                "note": ("Not validated in Scotland: fitted on English samples only. " + note).strip()}
    attach_companies(results, upstream)
    for r in results:   # their Welsh overflows are counted (src/dipcast/hafren.py), so no "not counted" line
        if r["id"] in HAFREN_COVERS:
            (r.get("upstream_summary") or {}).pop("wales_share", None)
    attach_access(results)
    attach_local_advice(results)   # who says not to swim here: before the level on every page, never part of it
    guides = attach_guides(results)   # practical guides from guides/: parking, paths, entry and exit
    openings = attach_openings(results)   # the place in two or three sentences, from guides/openings/openings.toml and the trace
    from dipcast import getting_there
    reach = getting_there.attach(results)   # nearest bus stops and stations, from data/raw/getting_there.json: no request
    if reach["missing"]:
        announce(f"{len(reach['missing'])} spot{'' if len(reach['missing']) == 1 else 's'} not in "
                 f"data/raw/getting_there.json (rerun scripts/make_getting_there.py): {', '.join(reach['missing'][:10])}")
    from dipcast import amenities
    mapped = amenities.attach(results)   # toilets and car parks within 1 km, from data/raw/amenities.json (OSM): no request
    if mapped["missing"]:
        announce(f"{len(mapped['missing'])} spot{'' if len(mapped['missing']) == 1 else 's'} not in "
                 f"data/raw/amenities.json (rerun scripts/make_amenities.py): {', '.join(mapped['missing'][:10])}")
    from dipcast import around_map
    drawn = around_map.attach(results)   # the drawn map under "Around here", from data/raw/around_maps.json: no request
    if drawn["moved"]:
        announce(f"Marked point moved since its map was drawn (rerun scripts/make_around_maps.py): {', '.join(drawn['moved'][:10])}")
    from dipcast import designations
    designations.attach(results)   # national parks, access land and nature sites, from data/raw/designations.json: no request
    from datetime import UTC as _UTC
    from datetime import datetime as _datetime

    from dipcast import wildlife
    wildlife.attach(results, _datetime.now(_UTC))   # Wildlife recorded nearby, from data/raw/wildlife.json: no request
    n_algae = attach_algae(results, fetch=refresh)
    n_lab = attach_lab_samples(results)   # read from the samples refresh_all's scoring fetched: no request
    n_history = attach_sample_history(results)   # from the research export, a file: no request
    n_lab_links = attach_lab_links(results)   # which Research Lab exhibits hold this spot's record: files, no request
    n_typical = attach_typical_readings(results)   # the same export: typical readings where no daily figure is
    n_after_rain = attach_after_rain(results)   # past samples split by the rain before them, from a file: no request
    measured = attach_measured(results)   # lab results organisations sent, from samples/: not part of the level
    from dipcast import group_samples   # river-testing groups' published results, data/group-samples/: not part of the level
    groups = group_samples.attach_group_samples(results)
    (SITE / "data" / "research").mkdir(parents=True, exist_ok=True)
    (SITE / "data" / "research" / "group-samples.json").write_text(json.dumps({k: v for k, v in groups.items() if k != "warnings"},
                                                                              ensure_ascii=False, separators=(",", ":")))
    attach_local_samples(results)   # samples with a page of their own (Waterhead, Wessex Water): files, no request
    n_classified = attach_classifications(results)
    water_body = attach_water_body(results)   # the EA's reasons for not reaching good status, from a file: no request
    upgrades = attach_upgrades(results)   # notes on announced upgrades, after the forecasts: the model never reads them
    dry = attach_dry_weather(results)   # notes on past dry-weather spills, from a file: the model never reads them
    from dipcast import seasonal   # past spills upstream by month, from a committed table: no request, the model never reads it
    past = seasonal.attach(results, upstream, SEASONAL)
    official = attach_official_advice(results)   # reviewed official advice, from two files: no request, never a level
    # Network only, like the levels, and before their EA requests: one request for the national flood
    # list, two for the water temperatures, two for the sondes' readings and one for their usual turbidity.
    any_floods = asked_now(ask_flood_list) if refresh else None
    n_water_temp = attach_water_temperature(results) if refresh else 0
    from dipcast import water_season   # the reading just attached, against the same sensor's earlier years: a frozen file, no request
    log.info("water temperature for the time of year: %s", water_season.attach(results))
    from dipcast import water_dates   # where samples near the date fell: a frozen file, no request
    log.info("water sample ranges for the date: %s", water_dates.attach(results))
    from dipcast import webcams   # links to live webcams, from a file: no request; off unless DIPCAST_WEBCAMS=1
    log.info("live webcams linked: %d", webcams.attach(results, pd.Timestamp.now(tz="Europe/London")))
    sonde_doc = attach_sondes(results) if refresh else None   # two or three more EA requests for the whole build, never one per spot
    water_est = attach_water_temperature_estimate(results) if refresh else {"estimated": 0, "routes": {}, "missing": {"no refresh": 1}}   # every river and lake spot, all year (#492); cached rain cells
    if config.LAKE_WEATHER and refresh:   # English lakes with no thermometer: today's figure from the weather; off unless DIPCAST_LAKE_WEATHER=1
        from dipcast import lake_weather
        try:
            water_est["lake_weather"] = lake_weather.apply(results, config.state_write(lake_weather.CACHE_NAME), pd.Timestamp.now(tz="UTC").to_pydatetime())
        except Exception as e:  # noqa: BLE001 - the air-curve figure stands
            log.warning("lake weather estimate: %s", e)
            water_est["lake_weather"] = {"failed": str(e)[:200]}
        log.info("lake water from the weather: %s", water_est["lake_weather"])
    lake_sat = attach_lake_sat(results) if refresh else {"on": config.LAKE_SAT, "no refresh": True}   # a dated Landsat reading at lakes; off unless DIPCAST_LAKE_SAT=1
    satview = attach_lake_satview(results) if refresh else {"on": config.LAKE_SATVIEW, "no refresh": True}   # a lake from space; off unless DIPCAST_LAKE_SATVIEW=1
    space = attach_lake_space(results) if refresh else {"on": config.LAKE_SPACE, "no refresh": True}   # a year from space; off unless DIPCAST_LAKE_SPACE=1
    attach_water_from(results)   # the link from a place to its water-from/ page; off unless DIPCAST_WATER_FROM=1
    n_levels = attach_river_levels(results) if refresh else 0   # observations beside the forecast, network only
    if refresh:
        from dipcast import york_page
        york_page.fill_level(results, config.CACHE / "york_readings.json")   # Blue Bridge, where the lookup gave none
    # A faulty latest reading is held back before anything below compares it (level_history.trusted).
    from dipcast import level_history
    level_history.screen(results, config.state_write(level_history.STORE_NAME))
    log.info("lake level for the time of year: %s", water_season.attach_lake(results))   # the lake gauge just read, against its own 2006 to 2025: a frozen file, no request
    # Level, 30-day rain and water temperature against the same gauges' own past (place_past; preview/howtoday.js). The
    # past is a committed file; the days since it are asked for twice a day at most, a few requests for every gauge.
    from dipcast import place_past
    try:
        log.info("how today compares: %s", place_past.attach(results, SITE / "data" / "past", config.CACHE / place_past.STORE_NAME, ask=refresh))
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("how today compares not attached: %s", e)
    # SEPA's levels at the Scotland trial's spots, before the flow words read them: one request a build, network only.
    sepa_levels = attach_sepa_levels(results) if refresh else None
    # The last week of each spot gauge's level, for the chart on a place's page (level_history; docs/DESIGN.md, "River level
    # over the last week on a place's page"). Readings since the newest kept: one EA request a gauge, one for SEPA's.
    # Before the flow words: a spot whose kept readings run past its latest reading takes the newest one
    # (level_history.newest_reading), so the River level row, the flow word and the chart's last point agree.
    try:
        level_hist = level_history.update(results, config.state_write(level_history.STORE_NAME), SITE / "data" / "levels",
                                          sepa_picks=config.CACHE / "sepa_level_stations.json") if refresh else {"no refresh": True}
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        level_hist = {"error": str(e)}
    # What each gauge did since its highest reading of the week, measured only (river_recovery; docs/DESIGN.md, "Since
    # the peak"): from the files level_history has just written. No request, and nothing here changes a level.
    from dipcast import river_recovery
    try:
        log.info("river recovery facts: %d places", river_recovery.attach(results, SITE / "data" / "levels"))
    except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
        log.warning("river recovery facts not attached: %s", e)
    n_flows = attach_flow_state(results, any_alerts=any_floods,
                                kept_levels=level_history.read_store(config.state_write(level_history.STORE_NAME))) if refresh else {}   # river high or rising, flood alerts: not part of the level
    thames = attach_thames_stream(results) if refresh else None   # the EA's Thames stream boards, one request: not part of the level
    rise_history = attach_rise_history(results)   # past quick rises at the tile's gauge, from a file: history, never a level
    n_weather = attach_weather(results) if refresh else 0
    n_shore = attach_lake_shore(results)   # lake outlines from a file: which shore a day's wind falls on, no request
    # Rain day by day for the Rain tile (rain_timeline.py): the last 7 days, estimated, and the forecast days, from the
    # forecast cache this build already filled; the catchment's mean where the place reads a river-level-ahead gauge.
    from dipcast import rain_timeline
    n_rain_days = rain_timeline.attach(results, pd.Timestamp.now(tz="Europe/London"))
    rain_timeline.day_totals(results)   # each weather day's rain, for Home to compare with the gauge later (returning.js)
    log.info("rain day by day: %d places", n_rain_days)
    generated = pd.Timestamp.now(tz="Europe/London")
    # RIVER-LEVEL-AHEAD (docs/RIVER-LEVEL-AHEAD-2026-12.md): the frozen river level forecast at the 44 scored gauges, off
    # unless DIPCAST_RIVER_LEVEL_AHEAD_SHADOW=1 (a log in the state database) or DIPCAST_RIVER_LEVEL_AHEAD=a, b or c
    # (days 1 to 3 on river places, in that wording). One EA request a gauge, once a UTC day; no Open-Meteo call.
    from dipcast import river_level_ahead
    rla_log = river_level_ahead.log_day(results, generated, version=__version__) if refresh else {
        "on": bool(river_level_ahead.setting() or river_level_ahead.shadow_on()), "no refresh": True}
    rla_shown = river_level_ahead.attach(results, generated)
    # The Wharfe twin's prospective log (docs/RIVER-TWIN-PHASE2-2026-12.md, section 8): off unless
    # DIPCAST_RIVER_TWIN_LOG=1; twice a UTC day, ten EA requests and one Open-Meteo request of 65 calls, only when
    # spare. State database only: nothing reaches the site.
    from dipcast import river_twin_log
    twin_log = river_twin_log.log_issue(generated, version=__version__) if refresh else {
        "on": river_twin_log.enabled(), "no refresh": True}
    # Raises before anything is written if the build is bad. The live check needs this run's poll.
    poll_log = load_poll_log() if refresh else None
    health = build_health(results, samples_status(), poll_log,
                          duplicate_overflow_ids=snapshot_duplicates(), rain_fallback=fallback_summary())
    if refresh:   # whole-feed monitor checks: warnings only (monitor_feed_checks); like the live check, they need this run's poll
        feed_warns, health["monitor_checks"] = monitor_feed_checks(poll_log)
        health["warnings"] += feed_warns
    if refresh and live_status.switch_doc():   # how much of the live-status model is in use (monitoring/launch_monitor.py)
        try:
            health["live_status"] = live_status.coverage(with_data_states(_overflows()), generated)
        except Exception as e:  # noqa: BLE001 - a health figure must never sink the build
            health["live_status"] = {"error": str(e)[:200]}
            health["warnings"].append(f"live status coverage not measured this update: {e}")
    health["algae_checks"], health["classifications"] = n_algae, n_classified
    health["official_advice"] = official
    health["upgrade_notes"] = {"overflows": upgrades["overflows"], "spots": upgrades["spots"]}
    health["warnings"] += upgrades["warnings"]
    health["dry_weather_notes"] = {"overflows": dry["overflows"], "spots": dry["spots"]}
    health["warnings"] += dry["warnings"]
    health["lab_samples"] = n_lab
    health["sample_history"] = n_history
    health["lab_links"] = n_lab_links
    health["river_rise_history"] = rise_history
    health["river_level_ahead"] = {**rla_log, "spots_shown": rla_shown}
    health["river_level_history"] = level_hist
    health["river_twin_log"] = twin_log
    health["typical_readings"] = n_typical
    health["after_rain_samples"] = n_after_rain
    if water_body is None:
        health["warnings"].append("data/raw/rnags.json is missing or unreadable: no spot says what the Environment Agency lists on its water body")
    else:
        health["water_bodies"] = water_body[0]
        if water_body[1]:
            health["warnings"].append(f"{len(water_body[1])} spot{'' if len(water_body[1]) == 1 else 's'} not in data/raw/rnags.json "
                                      f"(rerun scripts/make_rnags.py): {', '.join(water_body[1][:10])}")
    health["seasonal"] = {k: v for k, v in past.items() if k != "warnings"}
    health["warnings"].extend(past.get("warnings", []))
    near = near_uncounted(results, upstream, _overflows())
    if near:
        health["near_uncounted"] = near
        health["warnings"].append(
            f"{len(near)} overflow{'' if len(near) == 1 else 's'} within {NEAR_SPOT_M:.0f} m of a spot not counted there "
            "(an outfall at the spot should count; place it in data/raw/overflow_joins.csv): "
            + "; ".join(f"{n['site_id']} {n['metres']} m from {n['spot']}" for n in near))
    unsure = unsure_joins(upstream)
    if unsure:
        health["unsure_joins"] = unsure
        health["warnings"].append(
            f"{len(unsure)} counted overflow{'' if len(unsure) == 1 else 's'} may join the river below the spot "
            "(check where each one's stream meets the river and add it to data/raw/overflow_joins.csv): "
            + "; ".join(f"{u['site_id']} for {u['spot']}, {u['snap_m']} m off the river, {u['km']} km above, "
                        f"into {u['receiving']}" for u in unsure))
    # How the spots are joined by water, for the reasons on the Nearby card (spot_links), from every overflow
    # each forecast counted, not the ten a spot keeps: the catchment in the lite file, the links in each
    # spot's own (DETAIL_FIELDS), which only its page reads.
    # A reason beside a suggestion must never sink the site: if the links fail, the cards give none.
    try:
        health["spot_links"] = attach_spot_links(results, spots, upstream, _net())
    except Exception as e:  # noqa: BLE001
        health["spot_links"] = 0
        health["warnings"].append(f"Nearby reasons not made this update: {e}")
    # A paddle from one listed river spot to another downstream, and the overflows on the way (stretches.py): for an
    # outing's finish. Like the Nearby reasons, it must never sink the site: if it fails, no finish is offered.
    try:
        health["stretches"] = attach_stretches(results, spots, upstream, _net(), _overflows())
    except Exception as e:  # noqa: BLE001
        health["stretches"] = 0
        health["warnings"].append(f"Outing finishes not made this update: {e}")
    health["river_levels"], health["weather"], health["lake_shore"] = n_levels, n_weather, n_shore
    if sepa_levels is not None:   # the Scotland trial's gauges, and the requests they took
        health["sepa_levels"] = sepa_levels
        if sepa_levels["state"] == "error":
            health["warnings"].append(f"SEPA river levels not read this update: {sepa_levels['error']}")
    health.update(n_flows)
    health["warnings"] += flood_warnings(n_flows, len(results))
    if thames is not None:
        health["thames_stream"] = thames
        health["warnings"] += thames_warnings(thames)
    health["water_temperature"] = n_water_temp
    if sonde_doc is not None:   # observations beside the forecast; the counts and the requests they took
        health["sondes"] = {"status": sonde_doc["status"], **sonde_doc["coverage"], "requests": sonde_doc["fetch"]["requests"]}
        if sonde_doc["status"] != "ok":
            health["warnings"].append(f"EA sonde readings not read this update: {sonde_doc['fetch']['error']}")
        elif sonde_doc["fetch"].get("usual_error"):
            health["warnings"].append(f"EA sondes' usual turbidity not read this update: {sonde_doc['fetch']['usual_error']}")
    health["water_temperature_estimate"] = water_est   # counts by route and by gap (#492)
    health["lake_sat"] = lake_sat   # docs/LAKE-SAT-READING-2026-12.md; {"on": False} while the switch is off
    if lake_sat.get("error") or lake_sat.get("stopped"):
        health["warnings"].append(f"Lake satellite readings not read this update: {lake_sat.get('error') or lake_sat.get('stopped')}")
    health["lake_space"] = space   # docs/LAKE-SPACE-2026-12.md; {"on": False} while the switch is off
    if space.get("error"):
        health["warnings"].append(f"Lake pictures of the year not read this update: {space['error']}")
    health["lake_satview"] = satview   # docs/LAKE-SATVIEW-2026-12.md; {"on": False} while the switch is off
    if satview.get("error") or satview.get("stopped"):
        health["warnings"].append(f"Lake pictures from space not read this update: {satview.get('error') or satview.get('stopped')}")
    if refresh:   # every estimate saved before its observations arrive, to be scored against the EA's sensors
        issued = pd.Timestamp.now(tz="UTC")
        health["water_temperature_estimate"]["logged"] = log_water_temp_estimates(results, issued)
        # Every figure the days ahead issued, today's beside them, for the monitoring read (water_temp_ahead, PR #902)
        if "days_ahead" in water_est:
            from dipcast import water_temp_ahead
            water_est["days_ahead"]["logged"] = water_temp_ahead.log_days(results, issued, __version__)
    health["guides"] = guides["guides"]
    health["warnings"] += guides["warnings"]
    health["openings"] = openings["openings"]
    health["warnings"] += openings["warnings"]
    health["measured"] = {"spots": measured["spots"], "samples": measured["samples"]}
    health["group_samples"] = {"groups": len(groups["groups"]), "results": groups["results"], "places": len({m["spot_id"] for m in groups["matched"]}),
                               "unmatched_points": sum(len(v) for v in groups["unmatched_by_river"].values()), "left_out": len(groups["warnings"])}
    health["warnings"] += measured["warnings"]
    for w in health["warnings"]:
        announce(w)
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    if sonde_doc is not None:   # docs/SONDE-READINGS-CONTRACT-v1.md; the spot pages read `sonde` from spots-lite.json
        (SITE / "data" / "sonde-readings.json").write_text(json.dumps(sonde_doc, separators=(",", ":")))
    credits = data_credits(site_url())
    health["anypoint"] = write_any_point(SITE, credits, health["warnings"])   # its warning is announced there
    health["guide_photos"] = copy_photos(SITE, results)
    from dipcast.coastal import attach_samples
    from dipcast.coastal import attach_typical as attach_coastal_typical
    from dipcast.coastal import fetch as fetch_coastal
    # The latest statutory sample at each site from the EA's archive, kept six hours in the cache.
    coastal = attach_samples(fetch_coastal(), cache=config.CACHE / "coastal_samples.json")
    from dipcast import coastal as coastal_module
    from dipcast.coastal import attach_rating_history
    attach_rating_history(coastal)   # each beach's rating in every year since 2015, a committed file: no request
    attach_history(coastal, "england_coast")   # the link to every sample since 2012 at each coastal water (sample_history.py): no request
    n_coastal_typical = attach_coastal_typical(coastal)   # a committed export: no request
    from dipcast import rain_history
    n_coastal_rain = rain_history.attach(coastal, "england")   # a committed export: no request
    try:   # today's rain at each beach's square, from the click-anywhere file this build wrote: no request
        _days = json.loads((SITE / "data" / "anypoint" / "overflow_days.json").read_text())
        _points = json.loads(BATHING_WATER_POINTS.read_text()).get("england") or {}
        n_coastal_rain_now = rain_history.attach_live(coastal, _days, _points)
    except Exception as e:  # noqa: BLE001 - a line beside the directory must not sink the build
        log.warning("coastal rain now: %s", e)
        _days, n_coastal_rain_now = None, 0
    coastal_water = attach_directory_water_temp(coastal["sites"], anypoint_water_air(SITE))
    # The Copernicus sea model's day average at the 368 checked coastal waters (sea_temp.py), in place of the provisional
    # line, from the daily file the Mac uploads to the sea-temp release (DIPCAST_SEA_TEMP overrides; "off" reads nothing).
    # Missing or over 48 h old: the provisional line stays. The last good file is kept in the state folder and used
    # when the release has none newer (15 Dec 2026: the release was empty for a day); the line names its day. With no
    # file from today by 07:00, the build reads the model's open store itself, once a day (sea_temp_store.py).
    from dipcast import sea_temp, sea_temp_store
    try:
        coastal_sea = sea_temp.attach(coastal["sites"], keep=config.STATE / sea_temp.KEPT_NAME, make=sea_temp_store.read)
    except Exception as e:  # noqa: BLE001 - a line beside the directory must not sink the build
        log.warning("sea temperature: %s", e)
        coastal_sea = {"state": "error", "shown": 0}
    # The wave model's daytime wave height (waves_ahead.py, docs/WAVES-AHEAD-2026-12.md): only with
    # DIPCAST_WAVES_AHEAD=1, and only the days the WAVES check passed (data/research/waves/passed.json).
    from dipcast import waves_ahead
    try:
        coastal_waves = waves_ahead.attach(coastal["sites"], keep=config.STATE / waves_ahead.KEPT_NAME)
    except Exception as e:  # noqa: BLE001
        log.warning("waves ahead: %s", e)
        coastal_waves = {"state": "error", "shown": 0}
    coastal_spills = attach_coastal_spills(coastal["sites"], generated)
    # C1 at issue time (docs/COASTAL-C1-SHADOW-2027.md): from May to September, English beaches' forecast cells join the
    # directory fetch on their own budget (spare-capacity gated), then the day's shadow rows. Nothing reaches the site.
    from dipcast import coastal_c1_shadow
    try:
        _eng = json.loads(BATHING_WATER_POINTS.read_text()).get("england") or {}
    except Exception:  # noqa: BLE001
        _eng = {}
    if coastal_c1_shadow.in_season(generated) and _eng:
        _, health["coastal_c1_air"] = directory_air([(float(p[0]), float(p[1])) for p in _eng.values()],
                                                    budget=coastal_c1_shadow.CELLS_PER_BUILD)
    health["coastal_c1_shadow"] = coastal_c1_shadow.log_day(coastal, _eng, generated, rainfall.CACHE, __version__)
    health["coastal_c1e_shadow"] = coastal_c1_shadow.log_day(coastal, _eng, generated, rainfall.CACHE, __version__,
                                                             spec=coastal_c1_shadow.C1E)
    # LAKE-SAT-FRESH's shadow log (docs/LAKE-SAT-FRESH-2027.md): off unless DIPCAST_LAKE_SAT_SHADOW=1; once a UK day,
    # May to September, from 06:00. Logs to the state database only; nothing reaches the site, and it cannot stop a build.
    import lake_sat_shadow   # scripts/, beside this file
    health["lake_sat_shadow"] = lake_sat_shadow.log_day(generated, version=__version__) if refresh else {
        "on": config.LAKE_SAT_SHADOW, "no refresh": True}
    # ALGAE-WEATHER's 2027 shadow log (docs/LAKE-ALGAE-WEATHER-2027.md): off unless DIPCAST_ALGAE_WEATHER_SHADOW=1; once a
    # UK day, May to September, from 06:00, one Open-Meteo request on spare calls. State database only; nothing reaches
    # the site, and it cannot stop a build.
    import lake_algae_weather_shadow   # scripts/, beside this file
    health["algae_weather_shadow"] = lake_algae_weather_shadow.log_day(generated, version=__version__) if refresh else {
        "on": config.ALGAE_WEATHER_SHADOW, "no refresh": True}
    # The same log's chance on the 18 lake pages, May to September (DIPCAST_ALGAE_OUTLOOK=1).
    health["algae_outlook"] = lake_algae_weather_shadow.attach_outlook(results, generated)
    # How late the EA's live rain gauges are at the first build after 06:00 (docs/COASTAL-C1F-STATEMENT-2026-12.md): one
    # request a day, one row a gauge, to 30 September 2027. A log: nothing reaches the site.
    from dipcast import gauge_feed_delay
    health["gauge_feed_delay"] = gauge_feed_delay.log_day(generated, __version__)
    # The forecast engine shadow (docs/FORECAST-ENGINE-2026-12.md): off unless DIPCAST_ENGINE_SHADOW=1. Every active model
    # in the engine's registry, from this build's own E. coli rows, with fallback to production, to its own monthly files,
    # before the archive copies them. Nothing reaches the site, and it cannot stop a build.
    from dipcast.engine import build as engine_build
    health["engine_shadow"] = engine_build.run_build(generated) if refresh else {"on": engine_build.enabled(),
                                                                                  "no refresh": True}
    # The forecast verification archive (docs/VERIFICATION-ARCHIVE-2026-12.md): every issued forecast in one record shape,
    # the sea temperature, wave and EA risk forecasts no provider keeps, and the observations that verify them, with
    # sealed outcomes kept out. Its own files in the state folder; nothing reaches the site, and it cannot stop a build.
    from dipcast import verification_archive
    health["verification_archive"] = verification_archive.run(generated, coastal_sites=coastal.get("sites")) if refresh else {
        "no refresh": True}
    (SITE / "data" / "coastal.json").write_text(json.dumps(coastal))
    health["coastal"] = {"status": coastal["status"], "sites": len(coastal["sites"]),
                         "samples": coastal.get("samples", {}).get("state"),
                         "with_sample": sum((s.get("sample") or {}).get("state") == "ok" for s in coastal["sites"]),
                         "water_temperature_estimate": coastal_water, "sea_temperature": coastal_sea, "waves_ahead": coastal_waves,
                         "typical_readings": n_coastal_typical,
                         "rain_history": n_coastal_rain, "rain_now": n_coastal_rain_now,
                         "spills_nearby": coastal_spills}
    # Welsh bathing waters: NRW's sites and latest samples, live or from the dated snapshot (wales.py).
    from dipcast.wales import fetch as fetch_wales
    wales = fetch_wales()
    attach_typical(wales, "wales")   # committed past samples (scripts/export_typical_readings.py): no request
    rain_history.attach(wales, "wales")   # past samples by rain (scripts/coastal_c1/export_rain_history.py): no request
    for label, snap in (("English", coastal), ("Welsh", wales)):
        behind = coastal_module.stale_ratings(snap, pd.Timestamp.now(tz="Europe/London").date())
        if behind:
            announce(f"{label} bathing water ratings are {behind}'s: this year's are usually out by late November. "
                     "Run scripts/refresh_coastal_catalogue.py, fetch_classifications.py and fetch_wales.py, and commit.")
    attach_rating_history(wales, coastal_module.WALES_RATINGS)   # each Welsh water's rating in every year since 2015: no request
    attach_history(wales, "wales")   # the link to every sample at each Welsh bathing water (sample_history.py): no request
    health["wales"] = {"state": wales["state"], "sites": len(wales["sites"]), "fetched_at": wales["fetched_at"],
                       **({"error": wales["error"]} if wales.get("error") else {})}
    # Scottish bathing waters: SEPA's points layer, names, ratings and links (scotland.py).
    from dipcast.scotland import fetch as fetch_scotland
    scotland = fetch_scotland()
    n_sepa = attach_sepa(results, scotland)   # the Scotland trial's spots: SEPA's rating and page
    scottish_spills = attach_scottish_spills(scotland["sites"], generated)   # Scottish Water's monitors nearby: no request
    health["scotland"] = {"state": scotland["state"], "sites": len(scotland["sites"]), "fetched_at": scotland["fetched_at"], "trial_spots_rated": n_sepa,
                          "spills_nearby": scottish_spills,
                          **({"error": scotland["error"]} if scotland.get("error") else {})}
    # The Republic of Ireland's bathing waters: the EPA's list, samples and restrictions (ireland.py).
    from dipcast.ireland import fetch as fetch_ireland
    ireland = fetch_ireland()
    attach_typical(ireland, "ireland")
    attach_history(ireland, "ireland")
    rain_history.attach(ireland, "ireland")   # past samples by rain (ANYWATER-IE): no request
    health["ireland"] = {"state": ireland["state"], "sites": len(ireland["sites"]),
                         "restrictions": sum(len(s["alerts"] or []) for s in ireland["sites"]),
                         **({"error": ireland["error"]} if ireland.get("error") else {})}
    # Northern Ireland's bathing waters: DAERA's monitoring points layer (northern_ireland.py).
    from dipcast.northern_ireland import fetch as fetch_ni
    northern_ireland = fetch_ni()
    attach_history(northern_ireland, "northern_ireland")   # the link to every sample since 2017 (sample_history.py): no request
    attach_typical(northern_ireland, "northern_ireland")
    rain_history.attach(northern_ireland, "northern_ireland")   # past samples by rain: no request
    from dipcast.northern_ireland import attach_extras as ni_extras
    ni_more = ni_extras(northern_ireland)   # DAERA's daily predictions and NIEA's algae confirmations: two requests
    health["northern_ireland"] = {"state": northern_ireland["state"], "sites": len(northern_ireland["sites"]),
                                  "extras": ni_more,
                                  **({"error": northern_ireland["error"]} if northern_ireland.get("error") else {})}
    # Their water temperature (#492 stage 4): the cached air around them, and cells of their own where none reaches.
    nations = {"wales": wales, "scotland": scotland, "ireland": ireland, "northern_ireland": northern_ireland}
    try:
        wales_points = json.loads(BATHING_WATER_POINTS.read_text()).get("wales") or {}
    except Exception:  # noqa: BLE001
        wales_points = {}
    where = [p for snap in nations.values() for x in snap["sites"] if (p := site_point(x, wales_points))]
    # English beaches with past samples by rain that the click-anywhere squares missed: their cells join the same fetch,
    # so their cards can take today's rain too (docs/RAIN-LINES-MORE-2026-11.md).
    try:
        _eng_pts = json.loads(BATHING_WATER_POINTS.read_text()).get("england") or {}
    except Exception:  # noqa: BLE001
        _eng_pts = {}
    where += [(float(p[0]), float(p[1])) for x in coastal["sites"]
              if x.get("rain_history") and not x.get("rain_now") and (p := _eng_pts.get(x.get("id")))]
    air, health["directory_air"] = directory_air(where)
    n_more = rain_history.attach_cached(coastal, _eng_pts, rainfall.CACHE, generated, DIRECTORY_AIR_MAX_AGE_H,
                                        only_missing=True)
    health["coastal"]["rain_now"] = health["coastal"].get("rain_now", 0) + n_more
    health["coastal"]["rain_now_cached"] = n_more
    (SITE / "data" / "coastal.json").write_text(json.dumps(coastal))
    for name, snap in nations.items():
        health[name]["water_temperature_estimate"] = attach_directory_water_temp(snap["sites"], air, nation=name)
        # Today's rain beside the past samples by rain, from the same cached cells (docs/DIRECTORY-RAIN-NOW-2026-11.md).
        health[name]["rain_now"] = rain_history.attach_cached(snap, wales_points, rainfall.CACHE, generated,
                                                              DIRECTORY_AIR_MAX_AGE_H,
                                                              require_history=name != "scotland")
        (SITE / "data" / f"{name}.json").write_text(json.dumps(snap))
    push, email, ask = push_config(), email_config(), ask_config()
    # Rain measured at the EA gauge nearest each place, for its Rain day by day sheet (place_gauges.py): the beach gauge
    # fetch's readings, which this waits for at most COLLECT_S (the water pages take them the same way). No request.
    from dipcast import beach_gauges, place_gauges
    beach_gauges.collect()
    health["place_rain_gauges"] = place_gauges.attach(results)
    status_switch = live_status.switch_doc()   # None while DIPCAST_LIVE_STATUS is off: then the data says nothing new
    doc = {"generated_at": generated.isoformat(), "version": __version__, "n": len(results), "build": health,
           "lead_skill": lead_skill(), "ecoli_check": ecoli_check(),
           **({"live_status": status_switch} if status_switch else {}),
           **({"swim_map": True} if config.SWIM_MAP else {}),   # the Saved page's link to swims/
           **({"swim_compare": True} if config.SWIM_COMPARE else {}),   # "Compared with your last swim" (app.js)
           **({"push": push} if push else {}), **({"email": email} if email else {}), **({"ask": ask} if ask else {}),
           # Tips on: the app's foot links Support SwimSignal and Home shows its short section (app.js supportHtml),
           # since the app draws its own foot over the one add_support_links fills in. The page, not Ko-fi's address.
           **({"support": "support.html"} if support_url() else {}),
           "waters_outside": waters_outside({"england": coastal, **nations}, results),
           "commit": code_commit(), "credits": credits, "spots": results}
    (SITE / "data" / "spots.json").write_text(json.dumps(doc, default=str))
    write_app_data(SITE, doc)   # spots-lite.json and data/spot/<id>.json, what the app loads
    from dipcast import hourly
    from dipcast.ingest import rainfall as rain_cache
    # data/hourly/<id>.json: weather beside the forecast, no part of a level; never stops the build (docs/HOURLY-CONDITIONS-2026-12.md)
    health["hourly_weather"] = hourly.write(SITE / "data" / "hourly", [r for r in results if SPOT_ID.fullmatch(str(r["id"]))], rain_cache.CACHE / hourly.CACHE_NAME) if refresh else {"files": 0}
    if note := health["hourly_weather"].get("note"):
        announce(f"Hourly weather: {note}")
    health["trace_files"] = write_traces(SITE, traces, upstream, generated, credits, cuts)   # data/spot/<id>-trace.json, after write_app_data clears data/spot/
    health["replay_files"] = replay_files(SITE, results, upstream, generated)   # ?replay=1 only; never stops the build
    health["plume_files"] = plume_files(SITE, results, upstream, generated)   # the spill map's routes, from the replay files; never stops the build
    alerts_ok = write_alerts(SITE, site_url(), push is not None or email is not None)   # carries the credits from spots.json
    spot_cards = write_spot_cards(SITE, results, generated.isoformat(), alerts_ok)   # before the pages, which point at them
    health["spot_cards"] = len(spot_cards)
    health["upstream_files"] = write_upstream(SITE, upstream, generated, credits)
    try:   # what spilled and stopped between visits (Home, returning.js); the page says nothing of it without the file
        health["since_visit_spills"] = since_visit.write(SITE / "data" / "since-visit.json", upstream, generated,
            config.state_read("live_history.parquet"), config.state_read("live_latest.parquet"), config.state_read("poll_log.parquet"), results)
    except Exception as e:  # noqa: BLE001 - a line on Home must not stop the site
        announce(f"since-visit.json not written: {e}")
    # GeoJSON allows extra top-level members, so the credits sit beside the features.
    geo = {**overflows_geojson(limit=20000), "credits": credits}
    (SITE / "data" / "overflows.geojson").write_text(json.dumps(geo, default=str))
    fed: dict[str, str] = {}
    try:   # the recent layer's stops and the tiles' feed times need the poll's and each feed's times (the table's)
        table = _overflows()
        recent = recent_spills(table, generated)
        fed = feed_times(table, generated)
    except Exception as e:  # noqa: BLE001 - the map's layer must not stop the site; the page then says none is shown
        recent = {"recent_withheld": f"not worked out: {type(e).__name__}"}
    health["inputs_kept"] = inputs_kept
    if inputs_kept.get("warning"):
        announce(f"model inputs not kept this time: {inputs_kept['warning']}")
    health["recent_spills"] = len(recent.get("recent", [])) if "recent" in recent else recent["recent_withheld"]
    health["overflow_feed_times"] = len(fed)
    health["overflow_tiles"] = write_overflow_tiles(SITE, geo, overflow_spots(upstream, results), recent, fed)   # what the map loads, a few tiles at a time
    if refresh:   # the run log, before verification.json reads it (forecast_log.service_record)
        from dipcast.forecast_log import log_build
        log_build(health, generated)
    (SITE / "data" / "verification.json").write_text(json.dumps({**load_verification(), "credits": credits}, default=str))
    health["scored_rows_published"] = publish_scored_csv(SITE, credits, site_url())
    health["spot_rows_published"] = publish_spots_csv(SITE, credits, site_url())
    # How the forecast has done at each spot's upstream overflows, from that CSV: before the pages, for data.html.
    from dipcast import spot_scores
    health["spot_scores"] = spot_scores.write(SITE, upstream, generated, credits)
    from dipcast import spot_record
    health["spot_record"] = spot_record.write(SITE, generated, credits)
    health["spot_pages"] = write_site_pages(SITE, results, generated, spot_cards, coastal=coastal, **nations)
    write_watch(SITE, results, [coastal, *nations.values()], doc["generated_at"], push)
    # Swimmers' reviews: the published ones into site/reviews/, and their sections into the pages just written.
    from dipcast.reviews import write_reviews
    try:
        health["reviews"] = write_reviews(SITE, spot_ids=[*(r["id"] for r in results), *water_page_ids(SITE)], fetch=refresh)
    except Exception as e:  # noqa: BLE001 - reviews beside the forecast must never stop the site publishing
        health["reviews"] = {"warning": f"reviews not written, so the site shows none this time: {e}"}
    if health["reviews"].get("warning"):
        announce(health["reviews"]["warning"])
    # The Research Lab's exhibit 2 from this build's own network and overflows, over the repository's copy that
    # write_pages put in lab/. Never stops the site: on a failure the copy stays, and refresh.json keeps its date.
    try:
        health["lab_paths"] = write_lab_paths(SITE, _net(), _overflows())
    except Exception as e:  # noqa: BLE001 - a Lab file must never stop the forecast publishing
        health["lab_paths"] = {"warning": f"Lab paths not refreshed, so lab/ keeps the repository's copy: {e}"}
        announce(health["lab_paths"]["warning"])
    # Cards to post to Instagram and Facebook, at site/cards/: last, from what is written above.
    health["cards"] = write_cards(SITE, results, generated.isoformat(), site_url(), alerts_ok)
    # The issued-forecast history (docs/ISSUED-HISTORY-2026-10.md): the previous issue into data/since-last.json
    # for the pages to compare with, then this issue kept, after everything it records has been written. Only a
    # build that forecast (refresh) keeps one: a rebuild from cached results is not a new issue. "Previous" is the
    # issue the live site shows now, so one kept by a build that then failed to deploy is never compared with.
    # Never stops the site.
    from dipcast import issue_history
    try:
        health["issue_history"] = issue_history.record_and_publish(
            SITE, doc.get("commit"), keep=refresh, published_at=issue_history.published_issue(site_url()) if refresh else None)
    except Exception as e:  # noqa: BLE001 - the history beside the forecast must never stop it publishing
        health["issue_history"] = {"warning": f"issue history not kept or published this time: {e}"}
        announce(health["issue_history"]["warning"])
    if refresh:   # what the sources changed since the last build, from the stores this one has written: no request, never raises
        from dipcast import change_log
        health["change_log"] = change_log.run(doc.get("commit"))
        if failed := [f"{k}: {v['warning']}" for k, v in health["change_log"].items() if isinstance(v, dict) and v.get("warning")]:
            announce(f"changes in the sources not logged this time: {'; '.join(failed)}")
    if refresh:   # what rebuild_pages checks before it writes pages from this build's data
        config.state_write(BUILT_FILE).write_text(json.dumps({"generated_at": generated.isoformat(), "settings": build_settings()}))
    summary = {**health, "seconds": round(time.time() - t0, 1), "generated_at": generated.isoformat()}
    summary.pop("failed_spots", None)
    if refresh and config.SCOTTISH_WATER:
        # Shadow only (docs/SCOTLAND-PLAN-2026-10.md, S5): after everything the site publishes is written, so it can
        # change none of it, and last, away from the spots' and click-anywhere's rain requests. It writes
        # to the state directory alone; the build log gets counts and costs, no scores.
        from dipcast.scottish_shadow import run as scottish_shadow
        summary["scottish_water_shadow"] = scottish_shadow(_net())
    if refresh:
        # Open-Meteo calls since 00:00 UTC by every build that day, and what the ration held back; the
        # requests this build sent, retries included, and what the ensemble's did. Over
        # MAX_OPEN_METEO_REQUESTS, the build warns.
        summary["open_meteo"] = rainfall.calls_today()
        summary["open_meteo_requests"] = rainfall.requests_made()
        summary["rain_ensemble"] = rainfall.ensemble_summary()
        if summary["open_meteo_requests"]["total"] > MAX_OPEN_METEO_REQUESTS:
            announce(f"{summary['open_meteo_requests']['total']} Open-Meteo requests in this build, over "
                     f"{MAX_OPEN_METEO_REQUESTS}: {summary['open_meteo_requests']['by_host']}")
    log.info("site built: %s", summary)
    return summary


if __name__ == "__main__":
    if "--pages-only" in sys.argv:   # the pages again from the data already in site/; exit 3 = not safe, build in full
        try:
            print(rebuild_pages())
        except PagesOnlyUnsafe as e:
            log.warning("pages not rebuilt from the published data: %s", e)
            sys.exit(3)
        sys.exit(0)
    try:
        print(build(refresh="--no-refresh" not in sys.argv))
    except BuildUnhealthy as e:
        log.error("%s", e)
        if "--no-refresh" not in sys.argv:   # a run that did not publish is in the run log too
            from dipcast.forecast_log import log_build
            log_build(None, pd.Timestamp.now(tz="Europe/London"), failed=str(e))
        sys.exit(2)
