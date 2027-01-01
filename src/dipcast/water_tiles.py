"""A water's page as tiles (docs/DESIGN.md, "A beach's page as tiles" and "Every water's page as tiles", 11 December
2026): England's coast and estuaries first, then Wales, Scotland, Northern Ireland and the Republic from their own
lines (other_tiles), each directory's opening and official advice unchanged.

The prose page (water_pages.body) put a beach's figures in one long list and its pictures and notes under it: on a
phone the sea temperature sat about a screen and a half down, and the next high water about four. Here each kind of
figure is a tile that leads with its value, as a place's page does since "The app look" and "Every tile leads with a
figure" (8 and 9 December 2026): the sea temperature, the waves at the nearest buoy, the next high water, the tide's
stream, the rain, the overflows that spilled in 48 hours, the RNLI's lifeguards, the bathing water rating and the last
sample. A tile's name, figure
and one line are written by the build; what explains the figure (the lines, the pictures, the notes) is in the tile's
sheet. The page's script turns each name into a button that opens the sheet, moves the sea temperature, the next high
water and the tide's stream to the reader's clock, and opens a tile named in the address (#tide).

Every line and note the prose page printed is kept, in the sheet of the tile it explains; official advice and what a
Poor rating means stay in view above the tiles. No level, no chance, no colour: SwimSignal forecasts none of these
waters but the three the Scotland trial lists under their own ids, whose opening links that place (water_pages.opening). Without the script every tile is open, one under another; printed, every tile is whole.

Another tile is one more entry in `tiles()`, with its face and its sheet.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

from dipcast import (amenities, buoy_temp, designations, beach_gauges, beach_quality, beach_rain_word, beach_winter_word, coast_hours, coastal, coastal_spills, daylight, lifeguards, rain_history, scotland_spills, sea_life, sea_temp, tide_gauge, wildlife, water_photos,
                     tide_stream, typical, water_pages, waves_ahead, wavenet, webcams)

UK = ZoneInfo("Europe/London")
# The close button's cross: the swimmer pages' own (preview/app.js, IC.x).
CROSS = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" '
         'stroke-linejoin="round" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>')
# Set in the head, before the page is drawn, so a shut tile never shows its sheet's contents first.
HEAD = "<script>document.documentElement.classList.add('wt-js')</script>" + beach_quality.STYLE


def _fig(value: str, small: str = "", attrs: str = "") -> str:
    return f'<span class="fig">{value}' + (f'<small{attrs}>{small}</small>' if small else "") + '</span>'


def _words(text: str) -> str:
    return f'<span class="fig words">{text}</span>'


def _say(text: str) -> str:
    return f'<span class="say">{text}</span>'


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _day(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def tile(key: str, name: str, face: str, sheet: list[str], data: str = "") -> str:
    """One tile: its name, its face (a figure and one line) and its sheet. key is the section's id, which an address
    can name (#tide); data, any data-* attributes the script reads."""
    k = escape(key, quote=True)
    return (f'<section class="wt" id="{k}"{data}><h2 class="wt-name">{escape(name)}</h2><p class="wt-face">{face}</p>'
            f'<div class="wt-body" id="{k}-body"><p class="sheet-top"><b class="sheet-h" aria-hidden="true">{escape(name)}</b>'
            f'<button type="button" class="sheet-x" aria-label="Close">{CROSS}</button></p>\n' + "\n".join(sheet)
            + '\n</div></section>')


def inside(section: str, script: str) -> str:
    """A tile's own script goes inside its section: the grid's CSS counts its children, so it must hold only tiles."""
    return section[: -len("</section>")] + script + "</section>" if script else section


def _no_head(lines: list[str]) -> list[str]:
    """A section's lines without its own heading: the tile's name is the sheet's."""
    return lines[1:] if lines and lines[0].startswith("<h2") else lines


def coastal_sea_line(site: dict, snapshot: dict) -> str:
    """The sea line as the record prints it (coastal.card_lines), so the pages' day script can say it again from the
    reader's day after midnight, as it does on the prose pages."""
    return next((x for x in coastal.card_lines(site, snapshot, True) if "Sea about" in x),
                escape(sea_temp.line(site["sea_temp"])))


# The cold-water line (idea 7, docs/USEFUL-IDEAS-2026-12.md; wording for Ethan to sign off, docs/DESIGN.md "A cold-water
# line beside the water temperature"). The RNLI's page defines water below 15 °C as cold, says the first effects pass
# in less than a minute, and says "Relax and Float to Live". The place pages say the same words (preview/model.js,
# COLD_LINE); a test holds them equal.
COLD_C = 15
COLD_URL = "https://rnli.org/water-safety/know-the-risks/cold-water-shock"
COLD_LINE = ("Below 15 °C is cold water, the RNLI says. The shock can make you gasp and breathe fast. It passes in less "
             "than a minute: don't try to swim straight away, relax and float.")
COLD_FACE = "Cold water, by the RNLI's measure."


def cold_html() -> str:
    """The line in full, with the RNLI's page, first in the water tile's sheet."""
    return f'<p class="cold"><b>Cold water.</b> {escape(COLD_LINE)} <a href="{COLD_URL}">RNLI: cold water shock</a></p>'


# Before you get in (Ethan, 23 December 2026: "cold water and weever fish advice"). The words are the RNLI's and the
# NHS's, read on 23 December 2026: the RNLI's cold water dipping page (your depth, the ways out, drying, 999), its bites and
# stings page, and the NHS page on sea creature stings (reviewed 19 June 2024). The two differ on covering a weever wound:
# this follows the NHS, which says not to. SwimSignal does not know which animals are at a beach, and the sheet says so.
DIP_URL = "https://rnli.org/water-safety/choose-your-activity/cold-water-dipping"
RNLI_STINGS = "https://rnli.org/water-safety/beach-safety/bites-and-stings"
NHS_STINGS = "https://www.nhs.uk/conditions/jellyfish-and-other-sea-creature-stings/"


def cold_tile() -> str:
    """What to do when cold water takes your breath, on every water's page and at any temperature: the day's figure is the
    sea tile's, and an estimate a degree out must not take this away."""
    face = _words("Relax and float") + _say("Below 15&nbsp;°C the shock can make you gasp. It passes in less than a minute, the RNLI says.")
    return tile("cold", "Cold water", face, [
        cold_html(),
        f'<p>Stay within your depth, close to where you can get out. Dry yourself as soon as you are out, then warm up. '
        f'<a href="{DIP_URL}">RNLI: cold water dipping</a></p>',
        '<p><b>In an emergency</b> call 999 or 112. At the coast, ask for the coastguard.</p>'])


def forecast_tile() -> str:
    """Why a beach has no pollution level, from the published tests (docs/COASTAL-C1 to C4). Sea waters only: they were on
    the coast."""
    face = _words("None for beaches") + _say("Rain helps to tell when samples will come back high, but not enough to give a beach a level.")
    return tile("forecast", "Pollution forecast", face, [beach_quality.WHY])


def stings_tile() -> str:
    """Weever fish and jellyfish: how to avoid a sting, and what to do about one. Sea waters only."""
    face = _words("Wear shoes in the shallows") + _say("Weever fish hide in sand in very shallow water and sting if trodden on. Open for what to do about a sting.")
    return tile("stings", "Weever fish and jellyfish", face, [
        '<h3>To avoid a sting</h3>',
        '<ul class="lines"><li>Wear waterproof shoes or sandals in shallow water.</li><li>A wetsuit or rash vest covers skin from most jellyfish.</li>'
        '<li>Do not touch a jellyfish on the sand. It can still sting when it is dead.</li></ul>',
        '<h3>If you are stung</h3>',
        '<ul class="lines"><li>Ask a lifeguard or a first aider for help.</li><li>Rinse the sting with sea water, not fresh water.</li>'
        '<li>Take out any spines with tweezers or the edge of a bank card.</li>'
        '<li>Soak it in very warm water, as hot as you can bear, for at least 30 minutes.</li>'
        '<li>Do not pee on it, use ice, touch spines or tentacles with bare hands, or cover the wound.</li></ul>',
        '<p><b>Call 999 or go to A&amp;E</b> for trouble breathing, chest pain, severe swelling round the sting, or feeling faint or passing out. '
        'Do not drive yourself.</p>',
        '<p><b>Go to a minor injuries unit</b> for severe pain that does not go away, or a sting to the mouth, the throat or near the eyes.</p>',
        f'<p class="small">From the <a href="{NHS_STINGS}">NHS page on sea creature stings</a> and the '
        f'<a href="{RNLI_STINGS}">RNLI page on bites and stings</a>. The same words are on every beach\'s page: '
        'SwimSignal does not know whether weever fish or jellyfish are here today.</p>'])


def _cold_face(cold: bool) -> str:
    """The face's short pointer, hidden when the day shown is not under 15 °C (the script shows it again by the day)."""
    return f' <span data-cold{"" if cold else " hidden"}>{COLD_FACE}</span>'


def sea_tile(site: dict, snapshot: dict, now: datetime) -> str:
    """The sea model's figure for the day (sea_temp.py), or the provisional estimate from the air where there is none.
    The script moves the figure to the reader's day while the page's five days last. Under 15 °C on any of the page's
    days, the cold-water line opens the sheet and the face says so on the days it applies."""
    st = site.get("sea_temp")
    if st and st.get("days"):
        days, today = st["days"], now.astimezone(UK).date().isoformat()
        d, t = next((x for x in days if x[0] == today), days[0])
        km = st.get("km")
        where = "under 1 km" if km is not None and km < 1 else f"about {round(km)} km" if km is not None else "just"
        any_cold = any(isinstance(x[1], (int, float)) and x[1] < COLD_C for x in days)
        face = (_fig(f"{t} °C") + _say(f'<span data-today>{_day(date.fromisoformat(d))}</span>. Modelled {where} off, '
                                       'typically within 1.6&nbsp;°C.'
                                       + (f" From its forecast of {_day(date.fromisoformat(st['issued']))}."
                                          if st.get("issued") else "")
                                       + (_cold_face(t < COLD_C) if any_cold else "")))
        data = f" data-sea-days='{json.dumps(days, separators=(',', ':'))}'"
        sheet = [*([cold_html()] if any_cold else []), f"<p>{coastal_sea_line(site, snapshot)}</p>", sea_temp.NOTE_HTML]
        return tile("sea", "Sea temperature", face, sheet, data)
    e = site.get("water_temp_est")
    if e:
        d = date.fromisoformat(e["date"])
        cold = isinstance(e["temp_c"], (int, float)) and e["temp_c"] < COLD_C
        # The face keeps the line's "Provisional: ..." clause (a tested error, or "not yet checked in these months"):
        # without it a December figure no test has checked would stand as the tile's headline with no caveat.
        how = coastal.water_line(site).partition("Provisional: ")[2].rstrip(".")
        face = _fig(f'{e["temp_c"]} °C') + _say(f"{_day(d)}. Estimated from the air, not measured."
                                                + (f" Provisional: {escape(how)}." if how else "")
                                                + (_cold_face(True) if cold else ""))
        return tile("sea", "Water temperature", face,
                    [*([cold_html()] if cold else []), f"<p>{escape(coastal.water_line(site))}</p>"])
    return ""


def buoy_temp_tile(site: dict, at: tuple[float, float] | None, now: datetime) -> str:
    """The sea temperature measured at the beach's regional wave buoy (buoy_temp.py), up to six hours old."""
    chosen = buoy_temp.pick(site["id"], now) if at else None
    if not chosen:
        return ""
    r, start = chosen["reading"], chosen["reading"]["t"].astimezone(UK)
    far = water_pages.miles_said(at, (r["lat"], r["lon"]))
    until = r["t"] + timedelta(hours=buoy_temp.MAX_AGE_H)
    face = (_fig(f"{r['temp']:.1f} °C")
            + _say(f"Measured at the {chosen['name']} buoy, {escape(far)}, at {start:%H:%M} on {start:%A}.")
            + f'<span class="say" data-aged="{r["t"]:%Y-%m-%dT%H:%M:%SZ}"></span>')
    sheet = [*([cold_html()] if r["temp"] < COLD_C else []),
             '<p class="small">This is the sea at the buoy, offshore, not at this beach: the shallows can be warmer or '
             "colder. The reading is live and not fully checked. Shown for up to "
             f"{buoy_temp.MAX_AGE_H:.0f} hours after it was measured. It says nothing about whether to swim. "
             + buoy_temp.CREDIT + "</p>"]
    return inside(tile("sea-buoy", "Sea temperature at a buoy", face, sheet, f' data-until="{until:%Y-%m-%dT%H:%M:%SZ}"'),
                  buoy_temp.SCRIPT)


def waves_tile(chosen: dict | None, distance: str) -> str:
    """The latest reading at the nearest Cefas wave buoy (wavenet.py), named as the buoy's sea: the wave height leads.
    The block's own script removes the tile once the reading is too old in the reader's browser."""
    lines = wavenet.section(chosen, distance)
    if not lines:
        return ""
    r, start = chosen["reading"], chosen["reading"]["t"].astimezone(UK)
    until = re.search(r'data-until="([^"]+)"', lines[0])
    inner = [x for x in lines if not x.startswith(("<section", "<h2", "</section", "<script"))]
    # The period and the buoy's sea temperature in wavenet.section's own words and checks, then where and when.
    said = re.search(r"<strong>Waves about [\d.]+&nbsp;m[,;]? ?(.*?)\.</strong>", "".join(lines)).group(1)
    face = (_fig(f"{r['Hm0']:.1f}", "m")
            + _say(f"{_cap(said) + '. ' if said else ''}At the {escape(chosen['name'])} buoy, {escape(distance)}, "
                   f"at {start:%H:%M} on {start:%A}."))
    return (tile("waves", "Waves at the nearest buoy", face, inner, f' data-until="{until.group(1)}"' if until else "")
            + "".join(x for x in lines if x.startswith("<script")))


def waves_ahead_tile(site: dict) -> str:
    """The wave model's day figure (waves_ahead.py), only where the WAVES check passed and the switch is on: today's
    figure leads, then the days that passed."""
    st = site.get("waves_ahead")
    if not st or not st.get("days"):
        return ""
    v0 = st["days"][0][1]
    face = _fig(f"{v0:.1f}", "m") + _say(escape(waves_ahead.line(st)))
    return tile("waves-ahead", "Waves forecast", face, [waves_ahead.NOTE_HTML])


def high_water_tile(chosen: dict | None, distance: str, nation: str, now: datetime) -> str:
    """The next high water at the nearest gauge that passed the check (tide_gauge.py), named as the gauge's. The script
    picks the next one on the reader's clock from the page's five days."""
    lines = tide_gauge.section(chosen, distance, nation, now)
    if not lines:
        return ""
    g, zone = chosen["gauge"], tide_gauge.ZONES.get(nation, UK)
    highs = [t for _, found in tide_gauge.times(g, chosen["items"], now.astimezone(zone).date(), zone)
             for t in found.get("high", [])]
    nxt = next((t for t in highs if t > now), None)
    if nxt is None:
        return ""
    face = (_fig(f"{nxt:%H:%M}", f"{nxt:%a}", " data-when")
            + _say(f"About then at the {escape(g['name'])} gauge, {escape(distance)}. Not this beach's time."))
    data = f" data-hw='{json.dumps([int(t.timestamp()) for t in highs])}'"
    return tile("tide-times", "High water", face, _no_head(lines), data)


def stream_tile(site_id: str, now: datetime) -> str:
    """The tide's stream off the beach (tide_stream.py): its speed now, and the picture in the sheet."""
    lines = tide_stream.section(site_id, now)
    if not lines:
        return ""
    fit = tide_stream.read()["sites"][site_id]
    where = "under 1 km" if fit["km"] < 1 else f"about {fit['km']:.0f} km"
    if fit["p95"] < tide_stream.QUIET:
        face = _words("Hardly any") + _say(f"Under {tide_stream.speed_said(tide_stream.QUIET)} nearly all the time.")
        return tile("tide", "The tide's stream", face, _no_head(lines))
    start = now.astimezone(UTC).replace(second=0, microsecond=0)
    start -= timedelta(minutes=start.minute % tide_stream.STEP)
    ms, bearing = tide_stream.stream(tide_stream.read(), fit, start)
    at = f"at {start.astimezone(UK):%H:%M} on {start.astimezone(UK):%A}"
    if ms < tide_stream.STILL:
        face = _words("Hardly moving") + _say(f"{_cap(at)}, {where} off this beach.")
    else:
        face = (_fig(f"{ms * tide_stream.MPH:.1f}", "mph")
                + _say(f"Moving {tide_stream.towards(bearing)} {at}, {where} off. In knots: {ms * tide_stream.KNOTS:.1f}."))
    return tile("tide", "The tide's stream", face, _no_head(lines), f' data-where="{escape(where, quote=True)}"')


# Days of daylight on the page: the build's day and the four after it, as the tide times' (tide_gauge.SHOWN), and one
# more, hidden, that the page's day script shows after midnight until the next build.
LIGHT_SHOWN = 5


def daylight_tile(at: tuple[float, float] | None, now: datetime) -> str:
    """Sunset as the figure, with sunrise and last light, worked out from the water's position and the date (daylight.py):
    no request. The rows in the sheet follow the reader's day after midnight (water_pages.DAY_SCRIPT), the face by the
    tiles' script from data-light."""
    if not at:
        return ""
    days = daylight.days(at[0], at[1], now, LIGHT_SHOWN + 1)
    if not days:
        return ""
    d0 = days[0]
    # No small word beside the figure: "sunset" broke in two beside it in a 375 px tile. The line names it first.
    face = (_fig(d0["sunset"])
            + _say(f'Sunset, <span data-today>{_day(date.fromisoformat(d0["date"]))}</span>. Sunrise {d0["sunrise"]}. '
                   f'Light until about {d0["last"]}.'))
    rows = "".join(f'<li data-day="{x["date"]}"{" hidden" if i >= LIGHT_SHOWN else ""}>{_day(date.fromisoformat(x["date"]))}: '
                   f'sunrise {x["sunrise"]}, sunset {x["sunset"]}, {daylight.length_said(x["minutes"])} of daylight. '
                   f'First light {x["first"]}, last light {x["last"]}.</li>' for i, x in enumerate(days))
    sheet = [f'<ul class="lines" data-days="{LIGHT_SHOWN}">{rows}</ul>',
             '<p class="small">Worked out by SwimSignal from where this water is and the date, for a clear, flat horizon '
             'at sea level. First and last light are when the sun is 6 degrees below the horizon: the sky is light '
             'enough to see without a torch. Cliffs, hills and cloud make it darker sooner. UK time.</p>']
    data = " data-light='" + json.dumps([[x["date"], x["sunrise"], x["sunset"], x["last"]] for x in days],
                                        separators=(",", ":")) + "'"
    return tile("daylight", "Daylight", face, sheet, data)


def rain_tile(site: dict, snapshot: dict, now: datetime) -> str:
    """The rain in the two days to midday at the beach's square, with the past samples by rain in the sheet."""
    r = site.get("rain_now")
    if not r:
        return ""
    d = date.fromisoformat(r["date"])
    where = f', {r["km"]} km away' if r.get("km") else ""
    face = _fig(f'{r["mm"]:g}', "mm") + _say(f"In the 2 days to midday on {d.day} {d:%b}{where}.") + beach_quality.rain_ahead(site["id"], now)
    rule = (snapshot.get("rain_history") or {}).get("rule")
    said = rain_history.card_lines(site, snapshot) or [escape(rain_history.now_line(site, rule, groups=False) or "")]
    note = rain_history.note(snapshot) if rain_history.card_lines(site, snapshot) else ""
    return tile("rain", "Rain", face, ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in said if x) + "</ul>", note])


def gauge_line(g: dict, distance: str) -> str:
    """One gauge's line in the sheet: its totals and when it last read, or that it has none."""
    s, who = g["summary"], escape(_cap(beach_gauges.said_name(g)))
    where = f"{who}, {escape(distance)}"
    if s["state"] == "no reading":
        return f"{where}: no reading in the last {beach_gauges.KEEP_H // 24} days."
    if s["state"] == "no recent reading":
        return f"{where}: no reading since {beach_gauges.when(s['latest'])}."
    h3, h24 = s["mm"].get(3), s["mm"].get(24)
    parts = [f"{beach_gauges.mm(x)}&nbsp;mm in the last {h} hours" for h, x in ((3, h3), (24, h24)) if x is not None]
    said = " and ".join(parts) if parts else "readings missing, so no total"
    gap = "" if h24 is not None or not parts else " Readings are missing in the last 24 hours, so no total for them."
    return f"{where}: {said}, to {beach_gauges.when(s['latest'])}.{gap}"


GAUGE_NOTE = ("Measured at the gauge, not at this beach. A gauge catches the rain over one spot: a shower can miss it or "
              "miss the beach, and wind lowers what it catches. The readings are live and not checked. A gauge with "
              "readings missing gets no total, and one that has stopped reading is shown as no reading, never as a "
              "dry spell. This is the rain itself, not a test of the water, and it says nothing about whether to swim. "
              f"Shown for {beach_gauges.SHOW_H:.0f} hours after the gauge last read.")


BEACH_WORD_NOTE = ("Rain at one gauge, not a test of the water. In the samples taken here and at 341 other English beaches "
                   "from May to September since 2012, 3.4 in 100 on days this word would have said more rain than usual "
                   "were over 500 E. coli per 100 ml, against 1.2 on usual days and 0.6 on drier ones. No word on a day "
                   "means the gauge's readings were not full, not that it was dry.")


def word_tile(site_id: str, at: tuple[float, float] | None, now: datetime) -> str:
    """Today's rain against usual at the beach's C1G gauge (beach_rain_word.py), behind DIPCAST_BEACH_RAIN_WORD, May to
    September only. The word leads; the sheet gives the two totals, the gauge and what the word rests on. Its script
    takes it away at midnight, as the word is today's."""
    w = beach_rain_word.today(site_id, now)
    if not w:
        return ""
    b = (beach_rain_word.rules().get("beaches") or {}).get(site_id, {})
    who = f"the {escape(w['name'])} gauge" if w.get("name") else "the Environment Agency gauge"
    far = f", {escape(water_pages.miles_said(at, (b['lat'], b['lon'])))}" if at and "lat" in b else ""
    face = (_words(escape(w["said"]))
            + _say(f"At {who}{far}, in the 3 days to 6am today, against May to September here."))
    sheet = [f"<p>{beach_gauges.mm(w['mm24'])}&nbsp;mm in the 24 hours and {beach_gauges.mm(w['mm72'])}&nbsp;mm in the "
             f"72 hours to 06:00 today at {who}. The word weighs the two as the tested beach model does, and compares them with this gauge's "
             f"May to September days since {escape(str(w.get('first') or 2012))}: the wettest third is more than usual, "
             "the driest third less.</p>",
             f'<p class="small">{escape(BEACH_WORD_NOTE)}</p>']
    until = w["until"].strftime("%Y-%m-%dT%H:%M:%SZ")
    return inside(tile("rain-word", "Rain against usual", face, sheet, f' data-until="{until}"'),
                  "<script>(function(){var s=document.getElementById('rain-word');"
                  "if(s&&Date.now()>Date.parse(s.dataset.until))s.remove();})();</script>")


WINTER_WORD_NOTE = ("Rain at the beach's grid square, not a test of the water. In past winters at ten English beaches, nine "
                    "of them in the South West, samples taken after more rain than usual tended to read higher than samples "
                    "after usual or less rain: 25 in 100 were over 500 E. coli per 100 ml, against 3 in 100. Most of those "
                    "samples were taken to investigate a beach, not on routine visits.")


def winter_word_tile(site: dict, at: tuple[float, float] | None, now: datetime) -> str:
    """Today's rain at the beach's square against usual for October to April there (beach_winter_word.py), behind
    DIPCAST_BEACH_WINTER_WORD. The summer word's tile, name and place (word_tile), which shows only from May to
    September, so the two never show together. The word leads; the sheet gives the Rain tile's figure, the thirds and
    what the word rests on. Its script takes it away at midnight, as the word is today's."""
    w = beach_winter_word.today(site, at, now)
    if not w:
        return ""
    face = _words(escape(w["said"])) + _say("In the 2 days to midday today, against October to April here.")
    sheet = [f"<p>{w['mm']:g}&nbsp;mm in the 2 days to midday today at this beach's grid square, the Rain tile's figure. "
             f"The word compares it with the same square's October to April days since 2012: over {w['high']:g}&nbsp;mm, "
             f"the wettest third, is more than usual; under {w['low']:g}&nbsp;mm, the driest third, is less. Those days come "
             "from ERA5-Land, a reanalysis of past weather, and today's figure from the forecast service, so on a day of "
             "light rain the two can differ.</p>",
             f'<p class="small">{escape(WINTER_WORD_NOTE)}</p>']
    until = w["until"].strftime("%Y-%m-%dT%H:%M:%SZ")
    return inside(tile("rain-word", "Rain against usual", face, sheet, f' data-until="{until}"'),
                  "<script>(function(){var s=document.getElementById('rain-word');"
                  "if(s&&Date.now()>Date.parse(s.dataset.until))s.remove();})();</script>")


def gauges_tile(site_id: str, at: tuple[float, float] | None, now: datetime) -> str:
    """Rain measured at the one or two Environment Agency gauges within 10 km (beach_gauges.py): the 24 hours to the
    latest reading at the nearest gauge with a full day leads; with none, the last 3 hours at the nearest gauge with
    those. With neither the face says "No reading", never a figure. The tile's script takes it away SHOW_H after that reading in the reader's browser."""
    if beach_gauges.off():
        return ""
    found = beach_gauges.pick(site_id, now)
    if not found or not at:
        return ""
    far = {g["ref"]: water_pages.miles_said(at, (g["lat"], g["lon"])) for g in found}
    ok = [g for g in found if g["summary"]["state"] == "ok"]
    day = next((g for g in ok if g["summary"]["mm"].get(24) is not None), None)
    lead = day or next((g for g in ok if g["summary"]["mm"].get(3) is not None), None)
    if lead:
        s, h = lead["summary"], 24 if day else 3
        h3 = s["mm"].get(3)
        nearer = (" The nearer gauge has no full day." if day else " The nearer gauge has no reading.") if lead is not found[0] else ""
        face = (_fig(beach_gauges.mm(s["mm"][h]), "mm")
                + _say(f"In the {h} hours to {beach_gauges.when(s['latest'])}, at {escape(beach_gauges.said_name(lead))}, "
                       f"{escape(far[lead['ref']])}."
                       + (f" {beach_gauges.mm(h3)}&nbsp;mm in the last 3 hours." if day and h3 is not None else "")
                       + ("" if day else " No full day of readings yet.") + nearer))
        until = (s["latest"] + timedelta(hours=beach_gauges.SHOW_H)).strftime("%Y-%m-%dT%H:%M:%SZ")
        data = f' data-until="{until}"'
    else:
        n = "gauge" if len(found) == 1 else f"{len(found)} gauges"
        face = _words("No reading") + _say(f"No recent readings from the {n} within 10 km. That is not a reading of no rain.")
        data = ""
    sheet = ['<ul class="lines">' + "".join(f"<li>{gauge_line(g, far[g['ref']])}</li>" for g in found) + "</ul>",
             f'<p class="small">{escape(GAUGE_NOTE)} {beach_gauges.CREDIT}</p>']
    script = ("<script>(function(){var s=document.getElementById('gauges');"
              "if(s&&s.dataset.until&&Date.now()>Date.parse(s.dataset.until))s.remove();})();</script>") if data else ""
    return inside(tile("gauges", "Rain at the nearest gauge", face, sheet, data), script)


# The Research Lab on a beach's page (docs/DESIGN.md, "The Research Lab on a beach's page", 11 December 2026): exhibit
# 10, rain at the beach, holds every beach's own samples split by the rain in the 2 days before each one, and the
# coastal C1 test that supports reading them that way. The tile leads with this beach's after-rain count, as a river
# place's tile leads with its own result (#907). Coast only: the inland lines count over 900 and were not tested.
LAB_EXHIBIT = "lab/beach-rain/"


def lab_has(site: dict) -> bool:
    """A Research Lab tile here: the beach's past samples after rain are counted, on the coast's line of 500."""
    h = site.get("rain_history") or {}
    return h.get("line", 500) == 500 and bool((h.get("after_rain") or {}).get("samples"))


def lab_tile(site: dict, snapshot: dict, where: str = "Rain") -> str:
    """Its face: how many of this beach's past samples after rain were over 500, then the same for 2 dry days. Its
    sheet: what the figure is, the way into exhibit 10 opened on this beach, and where on the page the full line is
    (`where`, the tile that holds the past samples by rain): the line itself stays where it was, so it is on the page
    once."""
    if not lab_has(site):
        return ""
    h, rule = site["rain_history"], {**rain_history.RULE, **((snapshot.get("rain_history") or {}).get("rule") or {})}
    wet, dry = h["after_rain"], h.get("dry") or {}
    years = str(h["first_year"]) if h["first_year"] == h["last_year"] else f'{h["first_year"]} to {h["last_year"]}'
    mm, n = f'{rule["after_rain_mm"]:g}', wet.get("over_500") or 0
    said = f'Past E. coli samples here after {mm} mm or more of rain in the 2 days before, {years}.'
    face = (_fig(f'{n:,}', f'of {wet["samples"]:,} over 500') + _say(escape(said))
            + beach_quality.rain_figure((n, wet["samples"]), (dry.get("over_500") or 0, dry["samples"]) if dry.get("samples") else None, mm))
    what = (f'<p>Of {wet["samples"]:,} past samples here taken after {mm} mm or more of rain in the 2 days before, '
            f'{"none was" if not n else f"{n:,} was" if n == 1 else f"{n:,} were"} over 500 E. coli per 100 ml. On seasons '
            'it never saw, a model with rain put past samples in order better than the same model without. That supports '
            'reading past samples by rain. It is not a chance for today, and not a water test.</p>')
    href = escape(f'{LAB_EXHIBIT}#bw={site["id"]}', quote=True)
    route = (f'<p><a href="{href}">Rain at the beach, in the Research Lab</a>: this beach\'s samples by rain beside '
             'every other beach\'s, and the test. Exploratory, on data already read.</p>')
    return tile("lab", "Samples after rain", face, [what, route,
                                              f'<p class="small">The full line, with today\'s rain beside it, is in the '
                                              f'{escape(where)} tile.</p>'])


def _nearest(site: dict) -> str:
    """The nearest overflow that spilled, on the tile's face: its name, how far, and when."""
    rows = (site.get("spills_nearby") or {}).get("spilled_list") or []
    if not rows:
        return ""
    x = rows[0]
    when = "still spilling at the last update" if x.get("running") else f'ended {coastal.when(x["end"])}' if x.get("end") else "end not given"
    return _say(f'Nearest: <b>{escape(x.get("name") or "an overflow with no name on record")}</b>, {x["km"]:g}&nbsp;km, {when}.')


def overflows_tile(site: dict, at: tuple[float, float] | None = None) -> str:
    """How many of the overflows near the sampling point reported a spill in the 48 hours to the build
    (coastal_spills.py): a count in ink, never a level. A quiet result is qualified by the reporting monitors, with
    their count; with none reporting, "Unavailable" (as scotland_overflows_tile)."""
    s = site.get("spills_nearby")
    if not s:
        return ""
    wider = coastal_spills.wider_line(s)   # listed for this beach, further off: its own line, never in the count
    apart = _say(wider) if wider else ""
    if not s.get("overflows"):
        # "None nearby" stood above "2 of them reported a spill" for the ones further off (iPhone check, 1 Jan 2027).
        # Where one of those has spilled, and not only from a monitor that looks stuck, the large words say so.
        w = s.get("listed_wider") or {}
        off = w.get("spilled", 0) - w.get("long", 0) > 0
        face = (_words("Spill further off" if off else "None nearby" if wider else "None on our map")
                + _say("No monitored overflow near or upstream of the sampling point. Other sources can still pollute the water.") + apart)
        return tile("overflows", "Sewage overflows", face,
                    [f"<p>{coastal_spills.line(site)}.</p>", coastal_spills.listed_note(s), coastal_spills.NOTE])
    year = beach_quality.year_of_spills(at)
    past = beach_quality.year_face(year)
    sheet = [*_no_head(coastal_spills.section(site)), beach_quality.year_sheet(year), coastal_spills.NOTE]
    n, k, rep = s["overflows"], s.get("spilled") or 0, s.get("reporting", s["overflows"])
    if not rep:
        return tile("overflows", "Sewage overflows", _words("Unavailable") + _say(f"{coastal_spills.coverage(s)}.") + apart + past, sheet)
    to = coastal.instant(s["to"]).astimezone(UK)
    window = (f'in the {s["window_h"]} hours to <time datetime="{escape(to.isoformat(), quote=True)}">'
              f'{to:%H:%M} on {to.day} {to:%b}</time>')
    if not k:
        face = _words("None reported") + _say(f"By reporting monitors {window}. {coastal_spills.coverage(s)}.") + apart + past
        return tile("overflows", "Sewage overflows", face, sheet)
    said = f'Reported a spill {window}.'
    if s.get("running"):
        said += f' {s["running"]} still spilling at the last update.' + _stuck(s)
    said += f" {coastal_spills.coverage(s)}."
    return tile("overflows", "Sewage overflows", _fig(f"{k:,}", f"of {n:,}") + _say(said) + _nearest(site) + apart + past, sheet)


def scotland_overflows_tile(site: dict) -> str:
    """How many of Scottish Water's monitors near the water indicated an overflow in the 48 hours to the snapshot
    (scotland_spills.py): a count in ink, never a level. Unread monitors say so, never "none"."""
    s = site.get("spills_nearby")
    if not s:
        return ""
    sheet = scotland_spills.section(site, heading=False)
    if s.get("unavailable"):
        return tile("overflows", "Sewage overflows", _words("Unavailable") + _say("Scottish Water's monitors could not be read this update."), sheet)
    if not s.get("overflows"):
        return tile("overflows", "Sewage overflows", _words("None on our map") + _say("No monitored overflow near or upstream of this water. Other sources can still pollute it."), sheet)
    n, k, rep = s["overflows"], s.get("spilled") or 0, s.get("reporting", s["overflows"])
    if not rep:   # no monitor reporting: unavailable, never "none"
        return tile("overflows", "Sewage overflows", _words("Unavailable") + _say(f"{scotland_spills.coverage(s)}."), sheet)
    to = coastal.instant(s["to"]).astimezone(UK)
    window = (f'in the {s["window_h"]} hours to <time datetime="{escape(to.isoformat(), quote=True)}">'
              f'{to:%H:%M} on {to.day} {to:%b}</time>')
    if not k:   # Ethan's review, 15 Dec 2026: qualified by the reporting monitors, with the count beside it
        face = _words("None indicated") + _say(f"By reporting monitors {window}. {scotland_spills.coverage(s)}.")
        return tile("overflows", "Sewage overflows", face, sheet)
    said = f'Indicated an overflow {window}.'
    if s.get("running"):
        said += f' {s["running"]} still indicating one at the last update.' + _stuck(s)
    said += f" {scotland_spills.coverage(s)}."
    return tile("overflows", "Sewage overflows", _fig(f"{k:,}", f"of {n:,}") + _say(said), sheet)


def webcam_tile(site_id: str, now: datetime) -> str:
    """A link to a live webcam near the beach, behind DIPCAST_WEBCAMS (webcams.py)."""
    w = webcams.said(site_id, now)
    if not w:
        return ""
    return tile("webcam", "Live webcam", _words(escape(w["value"])) + _say(escape(w["line"])),
                [f'<p><a class="btn primary" href="{escape(w["page"], quote=True)}" target="_blank" rel="noopener noreferrer">{w["button"]}</a></p>',
                 f'<p class="small">Opens {escape(w["site"])} in a new tab.</p>',
                 *_ul([escape(w["shows"]), f'The camera is at {escape(w["host"])}.', escape(w["checked"])]),
                 f'<p>{webcams.LIMITS}</p>',
                 '<p class="small">Run by others, not by SwimSignal. If it is yours and you would rather we did not link to it, '
                 '<a href="feedback.html">tell us</a> and we will take the link away.</p>'])


def lifeguards_tile(chosen: dict | None, distance: str, fetched: str | None) -> str:
    """The RNLI's lifeguard unit at this beach, or the nearest within 5 miles (lifeguards.py), with its link and what
    the list leaves out in the sheet."""
    lines = lifeguards.section(chosen, distance, fetched)
    if not lines:
        return ""
    if chosen["here"]:
        # "Seasonal", not "In season": on a December page "In season" as the figure reads as "on duty now". The
        # caveat from lifeguards.section stays on the face, not only in the sheet.
        face = _words("Seasonal") + _say("The RNLI lists a lifeguard unit at this beach. Not on duty all year.")
    else:
        name = escape(" ".join(chosen["unit"]["Name"].split()))
        face = _words(f"Nearest: {name}") + _say(f"{escape(_cap(distance))}. None listed at this beach.")
    return tile("lifeguards", "RNLI lifeguards", face, _no_head(lines))


def amenities_tile(site_id: str) -> str:
    """Public toilets and car parks within 1 km, from OpenStreetMap (amenities.py): the nearest toilets lead, then the
    nearest car park. Nothing mapped: no tile, since a gap on the map is not a gap on the ground."""
    got = amenities.near("waters", site_id)
    if not got or not (got.get("toilets") or got.get("parking")):
        return ""
    label, value, line = amenities.face(got)
    face = _words(f'{escape(label)} {escape(value).replace(" ", "&nbsp;")}') + _say(escape(line))   # "150 m" on one line
    return tile("toilets", "Toilets and parking", face, amenities.sheet(got))


def after_tile(site_id: str) -> str:
    """Pubs, ice cream and baths or saunas within 1 km, from OpenStreetMap (amenities.py, AFTER). Nothing mapped: no
    tile. DESIGN.md, "Pubs, ice cream, baths, parks and nature near a place"."""
    got = amenities.near("waters", site_id)
    said = amenities.after_face(got) if got else None
    if not said:
        return ""
    label, value, line = said
    face = _words(f'{escape(label)} {escape(value).replace(" ", "&nbsp;")}') + _say(line)
    return tile("after", "After a swim", face, amenities.after_sheet(got))


def outdoors_tile(site_id: str) -> str:
    """The national park or National Landscape a beach is in, open access land and protected nature sites near it,
    from Natural England (designations.py). Nothing found: no tile."""
    got = designations.near("waters", site_id)
    if not got:
        return ""
    label, value, line = designations.face(got)
    face = _words(f'{escape(label)}: {escape(value)}') + (_say(escape(line)) if line else "")
    return tile("outdoors", "Parks, access and nature", face, designations.sheet(got))


def wildlife_tile(site: dict, at: tuple[float, float] | None, now: datetime) -> str:
    """Wildlife recorded nearby: open-licence NBN Atlas records within about 2 km, and in England the EA's fish surveys
    within 1 km where the water is a lake or a river (wildlife.py). Nothing in the file for the water: no tile. DESIGN.md,
    "Wildlife recorded nearby"."""
    got = wildlife.near("waters", site["id"])
    if not got:
        return ""
    month = wildlife.month_now(now)
    label, value, line = wildlife.face(got, month)
    face = (_fig(escape(value), "species") if value[:1].isdigit() else _words(escape(value))) + _say(escape(line))
    inland = {"lake": True, "river": True, "coast": False, "estuary": False}.get(site.get("kind"))
    return tile("wildlife", "Wildlife recorded nearby", face,
                wildlife.sheet(got, month, at=at, inland=inland, key=site["id"]))


def sea_life_tile(site: dict) -> str:
    """Sea life recorded offshore: whales, dolphins, seals, big fish and jellyfish within about 25 km in the last ten
    years, with jellyfish identification and sting guidance, on a coast or estuary water's page (sea_life.py). Not in the
    file: no tile. DESIGN.md, "Sea life and jellyfish on a beach's page"."""
    if site.get("kind") not in ("coast", "estuary"):
        return ""
    got = sea_life.near(site["id"])
    if got is None:
        return ""
    label, value, line = sea_life.face(got)
    face = (_fig(escape(value), "species") if value[:1].isdigit() else _words(escape(value))) + _say(escape(line))
    return tile("sealife", label, face, sea_life.sheet(got))


def access_tile(site_id: str) -> str:
    """The nearest accessible toilet and disabled parking within 1 km, as mapped in OpenStreetMap (amenities.py), with
    any beach or slipway's wheelchair tag in the sheet. Neither mapped: no tile, since most places carry no tag."""
    got = amenities.near("waters", site_id)
    said = amenities.access_face(got) if got else None
    if not said:
        return ""
    label, value, line = said
    face = _words(f'{escape(label)} {escape(value).replace(" ", "&nbsp;")}') + _say(escape(line))
    return tile("access", "Accessible toilet and parking", face, amenities.access_sheet(got))


def rating_tile(site: dict, snapshot: dict, extra: list[str]) -> str:
    """The Environment Agency's rating, with its earlier ones, the advice at the snapshot and when the lines were read
    in the sheet. extra: lines of the record no other tile holds."""
    rating = site.get("rating")
    if rating:
        face = (_words(escape(str(rating["value"]))) + _say(f'{rating["year"]}, by the Environment Agency.')
                + beach_quality.rating_figure(rating["value"], rating["year"], site.get("rating_history")))
    else:
        face = _words("Not rated") + _say("Historical rating unavailable.")
    record = coastal.card_lines(site, snapshot, coastal.advice_unavailable(snapshot))
    # The advice and what a Poor rating means are above the tiles (in_view), so they are not said twice.
    earlier = [x for x in coastal.earlier_ratings(site) if not x.startswith("<b>")]
    notes = water_pages.notes("england", site, snapshot)
    dated = [x for x in notes if x.startswith('<p class="small">Snapshot ') or "could not be fetched" in x
             or "live catalogue could not be retrieved" in x]
    rows = [record[0], *earlier, *extra]
    return tile("rating", "Bathing water rating", face,
                ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in rows) + "</ul>", *dated,
                 '<p><a href="ratings.html">This year\'s ratings in England and Wales, and what changed</a>.</p>'])


def _past(history: dict | None) -> str:
    """The last seasons' samples on the tile's face (beach_quality.samples_figure)."""
    return beach_quality.samples_figure(history.get("samples"), history.get("line")) if history else ""


def sample_tile(site: dict, snapshot: dict, history: dict | None, rain_shown: bool, now: datetime) -> str:
    """The last sample in the Environment Agency's archive, with the past samples, the charts of the last five
    seasons and every sample in the sheet. rain_shown: the past samples by rain are in the rain tile's sheet."""
    sample = site.get("sample")
    if sample is None:
        return ""
    since = (snapshot.get("samples") or {}).get("since")
    if sample.get("state") == "ok":
        e, ent, taken = sample["ecoli"], sample.get("enterococci"), coastal.instant(sample["taken_at"]).astimezone(UK)
        count = lambda r: escape(f'{"" if r["qualifier"] == "=" else r["qualifier"]}{r["value"]:,.0f}')   # noqa: E731
        face = (_fig(count(e), "E. coli")
                + _say(f"Per 100&nbsp;ml, {taken.day} {taken:%b %Y}, {beach_quality.age(taken.date(), now)}." + (f" Enterococci {count(ent)}." if ent else ""))
                + _past(history))
    else:
        word = {"none": "None this season", "unavailable": "Unavailable"}.get(sample.get("state"), "On the profile")
        face = _words(word) + _say(coastal.sample_line(sample, since) + ".") + _past(history)
    rows = [coastal.sample_line(sample, since)]
    if site.get("typical"):
        rows.append(escape(typical.line(site["typical"])))
    if not rain_shown:
        rows += rain_history.card_lines(site, snapshot)
    if site.get("history"):
        from dipcast import sample_history
        rows.append(f'<a href="samples.html#coast={escape(site["id"], quote=True)}">'
                    f'{escape(sample_history.history_line(site["history"]))}</a>')
    figure = [x.replace("<h2>", "<h3>").replace("</h2>", "</h3>") for x in water_pages.history_html("england", site, history)]
    notes = [coastal.samples_note(snapshot), typical.note(snapshot) if site.get("typical") else "",
             rain_history.note(snapshot) if not rain_shown and rain_history.card_lines(site, snapshot) else ""]
    return tile("samples", "Last sample", face,
                ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in rows) + "</ul>", *figure, *[x for x in notes if x]])


def in_view(site: dict, snapshot: dict) -> list[str]:
    """What stays above the tiles: the Environment Agency's advice at the snapshot, with its dates, and what a Poor
    rating means for a swimmer. Official advice is never inside a sheet."""
    record = coastal.card_lines(site, snapshot, coastal.advice_unavailable(snapshot))
    advice = [x for x in record if "At snapshot:" in x or x.startswith("Issued ")]
    poor = [x for x in coastal.earlier_ratings(site) if x.startswith("<b>")]
    return [f'<p class="wt-advice">{x}</p>' for x in [*poor, *advice]]


# The other four directories (11 December 2026): the same tiles from each one's own lines (water_pages.lines), sorted
# by what they say. The record's agency, as a tile's line names it.
TILED = {"england", "wales", "scotland", "ireland", "northern_ireland"}
BY = {"england": "the Environment Agency", "wales": "Natural Resources Wales", "scotland": "SEPA",
      "ireland": "the EPA", "northern_ireland": "DAERA"}


def _in_view(x: str) -> bool:
    """Official advice and where to find it, which stays above the tiles: a Poor rating's meaning, NRW's forecast, the
    pointer to SEPA's page, the EPA's restrictions, DAERA's advice against bathing."""
    return (x.startswith(("<b>", "<strong>")) or 'class="wales-advice"' in x or "on SEPA's page" in x
            or "DAERA's note" in x)


def _latest(nation: str, x: str) -> bool:
    """The line of the latest sample, or of DAERA's indicator."""
    if nation == "wales":
        return 'class="wales-sample"' in x
    if nation == "ireland":
        return x.startswith(("Latest sample", "No sample listed"))
    return nation == "northern_ireland" and x.startswith(("DAERA's indicator", "No indicator"))


def split(nation: str, site: dict, snapshot: dict) -> dict[str, list[str]]:
    """The row's lines by the tile that holds them: "water" (the water temperature tile), "rain", "past" (the past
    samples and every sample), "view" (above the tiles), "latest" (the last sample) and "record" (the rest). Every
    line lands in one, so none is lost."""
    water, rain = coastal.water_line(site), set(rain_history.card_lines(site, snapshot))
    if nation == "scotland" and rain_history.now_line(site, groups=False):   # its rain line, with no samples to compare
        rain.add(escape(rain_history.now_line(site, groups=False)))
    past = escape(typical.line(site["typical"])) if site.get("typical") else None
    out: dict[str, list[str]] = {k: [] for k in ("water", "rain", "past", "view", "latest", "record")}
    spills = scotland_spills.line(site) if nation == "scotland" else None   # its own tile (scotland_overflows_tile)
    for x in water_pages.lines(nation, site, snapshot):
        if spills and x == spills:
            continue
        key = ("water" if water and x == escape(water) else "rain" if x in rain
               else "past" if x == past or 'href="samples.html#' in x else "view" if _in_view(x)
               else "latest" if _latest(nation, x) else "record")
        out[key].append(x)
    return out


def _ul(rows: list[str]) -> list[str]:
    return ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in rows) + "</ul>"] if rows else []


def record_tile(nation: str, site: dict, rows: list[str], notes: list[str]) -> str:
    """The rating by Natural Resources Wales, SEPA or the EPA, with the record's other lines in the sheet. Northern
    Ireland's DAERA lists no rating: its indicator is the last sample's tile."""
    r = site.get("rating")
    if nation == "ireland" and not site.get("designated"):
        face = _words("Not rated") + _say("Not a designated bathing water.")
    elif r:
        face = (_words(escape(str(r["value"]))) + _say(f'{r["year"]}, by {BY[nation]}.')
                + beach_quality.rating_figure(r["value"], r["year"], site.get("rating_history")))
    elif site.get("unrated_year"):
        said = f'Unclassified by SEPA in {site["unrated_year"]}.' if nation == "scotland" else f'Not classified in {site["unrated_year"]}.'
        face = _words("Not rated") + _say(said)
    else:
        face = _words("Not rated") + _say("No rating yet." if nation == "wales" else "No rating listed.")
    link = (['<p><a href="ratings.html">This year\'s ratings in England and Wales, and what changed</a>.</p>']
            if nation == "wales" else [])
    return tile("rating", "Bathing water rating", face, [*_ul(rows), *notes, *link])


def _count(r: dict) -> str:
    return escape(f'{"" if r["qualifier"] == "=" else r["qualifier"]}{r["value"]:,.0f}')


def latest_tile(nation: str, site: dict, rows: list[str], history: dict | None, notes: list[str], now: datetime) -> str:
    """The last sample NRW or the EPA lists, or DAERA's water quality indicator with its sampling day, with the past
    samples, the chart of the last five seasons and the notes in the sheet."""
    figure = [x.replace("<h2>", "<h3>").replace("</h2>", "</h3>") for x in water_pages.history_html(nation, site, history)]
    sheet = [*_ul(rows), *figure, *notes]
    if nation == "northern_ireland":
        ind, taken = site.get("indicator"), site.get("sampled_at")
        word = (escape(ind["code"]) if ind and ind["code"] in ("Excellent", "Good", "Satisfactory", "Poor")
                else escape(ind["words"]) if ind and ind.get("words") else "Not listed")
        day = coastal.instant(taken).astimezone(UK) if taken else None
        face = (_words(word) + _say(f"Sampled {day.day} {day:%b %Y}, by DAERA, {beach_quality.age(day.date(), now)}." if day else "No sampling time listed.")
                + _past(history))
        return tile("samples", "Water quality", face, sheet)
    s = site.get("sample") or {}
    kept = beach_quality.latest((history or {}).get("samples"))
    if s.get("state") == "ok":
        taken = (coastal.instant(s["taken_at"]).astimezone(UK).date() if nation == "wales"
                 else date.fromisoformat(s["date"]))
        out = ", out of season" if nation == "ireland" and s.get("season") != "in" else ""
        ent = s.get("enterococci")
        face = (_fig(_count(s["ecoli"]), "E. coli")
                + _say(f"Per 100&nbsp;ml, {taken.day} {taken:%b %Y}{out}, {beach_quality.age(taken, now)}." + (f" Enterococci {_count(ent)}." if ent else "")))
    elif s.get("state") == "unavailable" and kept:   # the source did not answer: the newest in the record SwimSignal keeps, said so
        taken = date.fromisoformat(kept["t"][:10])
        ent = f' Enterococci {beach_quality.said(kept["ie"], kept.get("ie_q"))}.' if isinstance(kept.get("ie"), int | float) else ""
        face = (_fig(escape(beach_quality.said(kept["ecoli"], kept.get("q"))), "E. coli")
                + _say(f"Per 100&nbsp;ml, {taken.day} {taken:%b %Y}, {beach_quality.age(taken, now)}.{ent} The newest in our copy of the record: "
                       f"{BY[nation]} did not answer for this update, so there may be a later one."))
    elif s.get("state") == "unavailable":
        face = _words("Unavailable") + _say("Not read for this build.")
    else:
        face = _words("None listed") + _say("No in-season sample listed." if nation == "wales" else "No sample listed.")
    return tile("samples", "Last sample", face + _past(history), sheet)


def other_tiles(nation: str, site: dict, snapshot: dict, history: dict | None, now: datetime) -> tuple[list[str], str, str, str]:
    """Wales, Scotland, Northern Ireland and the Republic: what stays in view, the rain tile, the rating tile and the
    last sample's tile, each line and note of the prose page in the one that it explains."""
    parts, notes = split(nation, site, snapshot), water_pages.notes(nation, site, snapshot)
    typical_note = typical.note(snapshot, inland=True) if site.get("typical") else ""
    rain_note = rain_history.note(snapshot) if rain_history.card_lines(site, snapshot) else ""
    rain = rain_tile(site, snapshot, now)
    dated = [x for x in notes if x not in (typical_note, rain_note)]
    view = [f'<p class="wt-advice">{x}</p>' for x in parts["view"]]
    if nation == "ireland":   # when the EPA's restrictions were read stays with them, above the tiles
        view, dated = view + dated[:1], dated[1:]
    water = [] if site.get("water_temp_est") else parts["water"]   # "No water temperature estimate ...": no figure
    past = [*parts["past"], *([] if rain else parts["rain"])]
    past_notes = [x for x in (typical_note, "" if rain else rain_note) if x]
    if nation == "scotland":   # SEPA's list holds no samples: the rating's sheet holds the rest
        return view, rain, record_tile(nation, site, [*parts["record"], *water, *past], [*dated, *past_notes]), ""
    if nation == "northern_ireland":   # DAERA lists no rating: its indicator's sheet holds the record
        return view, rain, "", latest_tile(nation, site, [*parts["latest"], *parts["record"], *past, *water], history,
                                           [*dated, *past_notes], now)
    return (view, rain, record_tile(nation, site, [*parts["record"], *water], []),
            latest_tile(nation, site, [*parts["latest"], *past], history, [*dated, *past_notes], now))


def lead(ids: set[str]) -> str:
    """The words under "Water quality": what is in it, from the tiles this water has."""
    has = ["The official rating"] if ids & {"rating", "record"} else []
    has += ["past samples"] if "samples" in ids else []
    has += ["the sewage overflows near here"] if "overflows" in ids else []
    has += ["rain"] if ids & {"rain", "rain-word", "gauges"} else []
    said = _cap(", ".join(has[:-1]) + " and " + has[-1] if len(has) > 1 else "".join(has) or "What is known of the water")
    return said + (". Most samples are taken from May to September" if "samples" in ids else "") + ". Not a test of today's water."


def tiles(nation: str, site: dict, snapshot: dict, history: dict | None, now: datetime,
          at: tuple[float, float] | None) -> tuple[list[str], str]:
    """What stays in view, and the tiles in their groups (beach_quality.GROUPS): water quality first."""
    buoy = wavenet.pick(at, nation, now)
    buoy_far = water_pages.miles_said(at, (buoy["reading"]["lat"], buoy["reading"]["lon"])) if buoy else ""
    gauge = tide_gauge.pick(at) if at and site["id"] in tide_stream.read()["sites"] else None
    gauge_far = water_pages.miles_said(at, (gauge["gauge"]["lat"], gauge["gauge"]["lon"])) if gauge else ""
    guard = lifeguards.pick(at, nation)
    guard_far = water_pages.miles_said(at, lifeguards.unit_place(guard)) if guard else ""
    sea = water_pages.INDEX_KINDS.get(str(site.get("kind") or "").lower()) == "sea"
    if nation == "england":
        rain = rain_tile(site, snapshot, now)
        water = coastal.water_line(site)
        extra = [escape(water)] if water and not (site.get("sea_temp") or site.get("water_temp_est")) else []
        view, spills = in_view(site, snapshot), overflows_tile(site, at)
        record, latest = rating_tile(site, snapshot, extra), sample_tile(site, snapshot, history, bool(rain), now)
    else:
        (view, rain, record, latest), spills = other_tiles(nation, site, snapshot, history, now), ""
        if nation == "scotland":
            spills = scotland_overflows_tile(site)
    # The Research Lab tile names the tile that holds the beach's full past-samples-by-rain line: the rain tile, or
    # without today's rain the last sample's.
    held = re.search(r'<h2 class="wt-name">(.*?)</h2>', rain or latest or "")
    lab = lab_tile(site, snapshot, held.group(1) if held else "Last sample")
    # Not beside a second buoy's temperature: where the Cefas tile gives one, that one stands.
    waves = waves_tile(buoy, buoy_far)
    measured = "" if "°C" in waves.partition('<div class="wt-body"')[0] else buoy_temp_tile(site, at, now)
    out = [webcam_tile(site["id"], now), sea_tile(site, snapshot, now), measured, waves, waves_ahead_tile(site), high_water_tile(gauge, gauge_far, nation, now),
           stream_tile(site["id"], now), daylight_tile(at, now), rain,
           word_tile(site["id"], at, now) if nation == "england" else "",
           winter_word_tile(site, at, now) if nation == "england" else "",
           cold_tile(), *([stings_tile(), forecast_tile()] if sea else []),
           gauges_tile(site["id"], at, now) if nation == "england" else "", spills,
           lifeguards_tile(guard, guard_far, water_pages.fetched_day(lifeguards.read().get("fetched_at"))),
           amenities_tile(site["id"]), access_tile(site["id"]), after_tile(site["id"]), outdoors_tile(site["id"]),
           wildlife_tile(site, at, now), sea_life_tile(site), record, latest, lab]
    named = [(re.match(r'<section class="wt" id="([^"]+)"', x).group(1), x) for x in out if x]
    return view, beach_quality.groups(named, lead({k for k, _ in named}))


def main(nation: str, site: dict, snapshot: dict, near: dict | None, history: dict | None, now: datetime,
         at: tuple[float, float] | None, place: dict | None = None) -> str:
    """The page's main content: the opening as on every water's page (water_pages.opening, so each directory's
    framing as official information is unchanged), the advice in view, the tiles, then what is nearby, the other
    waters and the sources, on the prose pages' frame. place: the forecast place that is this water, or None."""
    n = water_pages.NATIONS[nation]
    href = escape(water_pages.official_href(nation, site), quote=True)
    view, grid = tiles(nation, site, snapshot, history, now, at)
    hours = "" if place else coast_hours.section(site["id"], at, now, nation, (near or {}).get("waters"), site["name"])   # above the tiles, not one of them
    sea = water_pages.INDEX_KINDS.get(str(site.get("kind") or "").lower()) == "sea"
    if hours and near:   # listed above with their waves, so not a second time under Nearby
        near = {**near, "waters": [w for w in near["waters"] if w["id"] not in coast_hours.listed(near["waters"], now)]}
    save = [] if place else [water_pages.SAVE_BUTTON.format(id=escape(site["id"], quote=True), name=escape(site["name"], quote=True))]
    photo = "" if advised_against(site, view) else water_photos.figure(site["id"])
    head = [*(['<div class="wt-top">', f'<p class="wt-back"><a href="beaches/#{nation.replace("_", "-")}">Beaches in {escape(n["place"])}</a></p>', *save, '</div>'] if sea else []),
            f'<h1>{escape(site["name"])}</h1>',
            *water_pages.opening(nation, site, place, sea=bool(hours)),
            *([] if hours else [f'<p class="official"><a href="{href}">{escape(site["name"])} on {escape(n["official"])}</a>: '
                                'today\'s advice, the signs and the full record.</p>']),
            *([] if sea else save),
            *view, spill_now(nation, site), '' if hours else photo, *([beach_quality.glance(site, at, now)] if hours else []), '<p class="rv-rate" id="rate-line"></p>', '<div class="td-line" id="today-line"></div>']
    nearby = water_pages.near_html(near)
    rest = [*(nearby or ['<h2>More waters</h2>']),   # one part, not two: the links to every other water end the list of near ones
            '<p><a href="index.html?map=1">Every bathing water on the map</a>, and the search finds one by name. '
            '<a href="spots.html">The river and lake spots SwimSignal does forecast</a>.'
            + (' <a href="ratings.html">This year\'s ratings in England and Wales, and what changed</a>.'
               if nation in ("england", "wales") else "") + '</p>',
            '<h2>Sources</h2>', '<div class="wt-credits">', water_pages.credit(nation, snapshot), *(coast_hours.credits(site["id"]) if hours else []), *credits_seen(grid), '</div>']
    # The weather by the hour follows the water quality: it was below the wildlife (docs/DESIGN.md, 29 December 2026).
    weather = coast_hours.weather(site["id"]) if hours else ""
    top, mark, under = grid.partition('<section class="bq" ')
    grid = "\n".join(x for x in (top, weather, mark + under) if x) if weather else grid
    if hours:   # a beach's name, its picture and the day's figures first (bold_top)
        hours, head = bold_top(hours, head), []
    return water_pages.framed("\n".join([*head, *rest]), water_pages.path(site),
                              "\n".join(x for x in (hours, photo if hours else "", grid, today_slot(site, view, place)) if x))


def spill_now(nation: str, site: dict) -> str:
    """One line under the page's opening where an overflow near a beach in England or Scotland reported a spill in the
    last 48 hours: the fact the overflows tile holds further down, where a swimmer sees it first. No level and no
    colour. "" where none did, or where the monitors could not be read. A monitor that has read as spilling for over
    coastal_spills.LONG_D days is not counted here: it may be stuck, and the tile says so."""
    s = site.get("spills_nearby")
    if nation not in ("england", "scotland") or not s or s.get("unavailable") or not s.get("spilled"):
        return ""
    stuck = s.get("long") or 0
    n, running = s["spilled"] - stuck, (s.get("running") or 0) - stuck
    if n <= 0:
        return ""
    to = coastal.instant(s["to"]).astimezone(UK)
    at = f'<time datetime="{escape(to.isoformat(), quote=True)}">{to:%H:%M} on {to.day} {to:%b}</time>'
    k = running or n
    if nation == "scotland":   # Scottish Water's monitors "indicate" an overflow; they do not report a spill
        many = "A monitor near here or upstream" if k == 1 else f"{k} monitors near here or upstream"
        said = (f'<b>{many} {"was" if k == 1 else "were"} still indicating a sewage overflow</b> at the last update, {at}.' if running
                else f'<b>{many} indicated a sewage overflow</b> in the {s["window_h"]} hours to {at}.')
    else:
        many = "A sewage overflow near here or upstream" if k == 1 else f"{k} sewage overflows near here or upstream"
        said = (f'<b>{many} {"was" if k == 1 else "were"} still spilling</b> at the last update, {at}.' if running
                else f'<b>{many} reported a spill</b> in the {s["window_h"]} hours to {at}.')
    return (f'<p class="wt-spill">{said} <a href="{escape(water_pages.path(site), quote=True)}#overflows">'
            f'Which {"one" if k == 1 else "ones"}</a></p>')


def _stuck(s: dict) -> str:
    """For the overflows tile's face: how many of those still spilling have done so for too long to take at its word."""
    k = s.get("long") or 0
    if not k:
        return ""
    who = "One has" if k == 1 else f"{k} have"
    return f' {who} read that way for over {coastal_spills.LONG_D} days, so {"its monitor" if k == 1 else "their monitors"} may be faulty.'


def bold_top(hours: str, head: list[str]) -> str:
    """A beach's opening and its waves section as one block: the name and its lines, the satellite picture, then the
    day's figures. On a wide screen the picture stands beside the words. The picture stays inside the section, where
    the section's script draws on it."""
    figure = re.search(r'<figure class="co-pic">.*?</figure>', hours, re.DOTALL)
    pic = figure.group(0) if figure else ""
    hours = hours.replace(pic, "", 1) if pic else hours
    top = '<div class="bh-head">\n' + "\n".join(head) + "\n</div>\n" + pic + "\n"
    hours = hours.replace('<div class="co-top">', top + '<div class="co-top">', 1)
    return hours.replace('<section class="co"', f'<section class="co bh{"" if pic else " bh-nopic"}"', 1)


# Advice or a rating that says not to swim, in what stays above the tiles: the Environment Agency's raised risk, and the
# lines that open in bold (a Poor rating's meaning, the EPA's restrictions, DAERA's advice).
ADVISED = ("<b>", "<strong>")


def advised_against(site: dict, view: list[str]) -> bool:
    """Whether what stays above the tiles says not to swim, or that the risk is raised."""
    said = [re.sub(r'^<p class="wt-advice">', "", x) for x in view]
    return (site.get("advice") or {}).get("state") == "increased" or any(x.startswith(ADVISED) for x in said)


def today_slot(site: dict, view: list[str], place: dict | None) -> str:
    """Where visits.js draws "Today at the water" (docs/DESIGN.md) and reviews.js the reviews after it, each empty until
    the service has it on. A water that is a forecast place takes that place's notes and reviews, so one beach never has two lists. data-advised: no "good swim" is asked for
    or shown, and nobody is invited to write; read from the page as built, so advice since lifted still counts until
    the next build."""
    advised = advised_against(site, view)
    sea = water_pages.INDEX_KINDS.get(str(site.get("kind") or "").lower()) == "sea"
    return (f'<div class="wt-talk"><div class="td-slot" id="today-slot" data-spot="{escape((place or site)["id"], quote=True)}"'
            f'{" data-by-sea" if sea else ""}{" data-advised" if advised else ""}></div>\n<div class="rv-slot" id="reviews-slot"></div></div>')


# reviews.js reads the list and shrinks a photo; visits.js draws. Both are the site's own, and wait for the page.
TODAY_SCRIPT = """<link rel="stylesheet" href="visits.css"><script src="reviews.js" defer></script><script src="visits.js" defer></script>
<script>addEventListener('DOMContentLoaded', () => { const s = document.getElementById('today-slot').dataset;
  const d = { id: s.spot, sea: 'bySea' in s, restricted: 'advised' in s };
  if (typeof mountVisits === 'function') mountVisits(d); if (typeof mountReviews === 'function') mountReviews(d); });</script>"""


def credits_seen(grid: str) -> list[str]:
    """The credits the licences ask for on a page that shows their data, said once where they are seen without opening
    a sheet: each sheet keeps its own, with its notes."""
    own_tide = next((c for c in tide_gauge.OWN_CREDITS.values() if c in grid), None)
    marine = [name for name, there in (("Sea temperature", 'id="sea" data-sea-days='), ("tide times", 'id="tide-times"'),
                                       ("the tide's stream", 'id="tide"'))
              if there in grid and not (name == "tide times" and own_tide)]
    out = []
    if marine:
        said = marine[0] if len(marine) == 1 else ", ".join(marine[:-1]) + " and " + marine[-1]
        out.append(f'<p class="small">{escape(_cap(said))}: generated using E.U. Copernicus Marine Service Information; '
                   f'<a href="{sea_temp.DOI}">doi.org/10.48670/moi-00054</a>.</p>')
    if own_tide:
        out.append(f'<p class="small">{own_tide}</p>')
    waves = re.search(r'id="waves" data-until="(\d{4})', grid)   # the reading's year, for "© Crown copyright"
    if waves:
        out.append(f'<p class="small">{wavenet.CREDIT.format(year=waves.group(1))}</p>')
    if 'id="sea-buoy"' in grid:
        out.append(f'<p class="small">{buoy_temp.CREDIT}</p>')
    if 'id="gauges"' in grid:
        out.append(f'<p class="small">{beach_gauges.CREDIT}</p>')
    if 'id="overflows"' in grid and "Overflow monitoring: Scottish Water" in grid:   # the credit its open licence asks for
        out.append(scotland_spills.CREDIT_HTML)
    if 'id="lifeguards"' in grid:
        out.append('<p class="small">RNLI lifeguard units: contains Open Data licensed under the '
                   f'<a href="{lifeguards.LICENCE}">GIS Open Data Licence</a>.</p>')
    if 'id="toilets"' in grid or 'id="access"' in grid or 'id="after"' in grid:
        out.append(f'<p class="small">Toilets, car parks, pubs, ice cream and baths: <a href="{amenities.COPYRIGHT}">'
                   f'{amenities.CREDIT}</a>, <a href="{amenities.ODBL}">ODbL</a>.</p>')
    if 'id="outdoors"' in grid:
        out.append(f'<p class="small">Parks, open access land and nature sites: {escape(designations.CREDIT)} '
                   f'<a href="{designations.OGL}">Open Government Licence v3.0</a>.</p>')
    if 'id="wildlife"' in grid or 'id="sealife"' in grid:
        out.append(f'<p class="small">Wildlife records: the <a href="{wildlife.NBN_HOME}">NBN Atlas</a> and its data partners, '
                   'each named in the wildlife sheets with its licence (CC0, CC BY 4.0 or the Open Government '
                   'Licence).</p>')
    return out


# The tiles' script: a button for each tile's name, one sheet open at a time (Escape, Close and a tap outside shut it,
# and focus goes back to the tile; focus that leaves the sheet, Tab past its last control, shuts it too), the day's sea temperature, the next high water and the tide's stream on the
# reader's clock, and a tile named in the address opened. Times are UK time, as the page's are.
SCRIPT = """<script>(() => {
  const tiles = [...document.querySelectorAll('section.wt')]; if (!tiles.length) return;
  const at = (o) => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', ...o });
  const ymd = t => at({ year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(t).reduce((o, p) => (o[p.type] = p.value, o), {});
  const day = t => { const p = ymd(t); return p.year + '-' + p.month + '-' + p.day; };
  const now = Date.now(), today = day(now), tomorrow = day(now + 864e5);
  for (const s of tiles) {
    const h = s.querySelector('.wt-name'), b = document.createElement('button');
    b.type = 'button'; b.className = 'wt-h'; b.setAttribute('aria-expanded', 'false'); b.setAttribute('aria-controls', s.id + '-body');
    b.textContent = h.textContent; h.textContent = ''; h.append(b);
  }
  let open = null;
  // What was last used, for the focus ring (page.css, .by-pointer).
  document.addEventListener('pointerdown', () => document.documentElement.classList.add('by-pointer'), true);
  document.addEventListener('keydown', e => { if (!e.metaKey && !e.ctrlKey && !e.altKey && e.key !== 'Shift') document.documentElement.classList.remove('by-pointer'); }, true);
  const shut = () => { const s = open; if (!s) return null; open = null; s.classList.remove('open');
    const b = s.querySelector('.wt-h'); b.setAttribute('aria-expanded', 'false'); return b; };
  const show = s => { shut(); open = s; s.classList.add('open'); s.querySelector('.wt-h').setAttribute('aria-expanded', 'true');
    s.querySelector('.wt-body').scrollTop = 0; s.querySelector('.sheet-x').focus({ preventScroll: true }); };
  document.addEventListener('click', e => {
    const b = e.target.closest('.wt-h');
    if (b) { const s = b.closest('section.wt'); if (s === open) { shut(); b.focus(); } else show(s); return; }
    if (open && (e.target.closest('.sheet-x') || !e.target.closest('.wt-body'))) { const r = shut(); if (r) r.focus(); }
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && open) { const r = shut(); if (r) r.focus(); } });
  document.addEventListener('focusin', e => { const t = e.target; if (!open || !t || t === open) return;
    const own = open.querySelector('.wt-h'); if (t === own ? t.matches(':focus-visible') : !open.contains(t)) shut(); });
  const sea = document.getElementById('sea');
  if (sea && sea.dataset.seaDays) { const d = JSON.parse(sea.dataset.seaDays).find(x => x[0] === today);
    if (d) { sea.querySelector('.fig').textContent = d[1] + ' \\u00b0C'; sea.querySelector('[data-today]').textContent = 'Today';
      const c = sea.querySelector('[data-cold]'); if (c) c.hidden = !(d[1] < 15); } }
  const hw = document.getElementById('tide-times');
  if (hw && hw.dataset.hw) { const t = JSON.parse(hw.dataset.hw).map(x => x * 1000).find(x => x > now), f = hw.querySelector('.fig');
    if (t) { f.firstChild.textContent = at({ hour: '2-digit', minute: '2-digit' }).format(t);
      f.querySelector('[data-when]').textContent = day(t) === today ? 'today' : day(t) === tomorrow ? 'tomorrow' : at({ weekday: 'short' }).format(t); }
    else { f.textContent = 'Passed'; f.classList.add('words'); hw.querySelector('.say').textContent = 'The times on this page have passed. Reload it for the next ones.'; } }
  const ts = document.querySelector('figure.ts[data-ts]'), tt = document.getElementById('tide');
  if (ts && tt && tt.dataset.where) { const d = JSON.parse(ts.dataset.ts), i = Math.round((now / 1000 - d.t0) / d.step);
    if (i >= 0 && i < d.s.length) { const s = d.s[i], still = s < 0.1, f = tt.querySelector('.fig');
      const P = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
      f.classList.toggle('words', still); f.innerHTML = still ? 'Hardly moving' : (s * 2.2369).toFixed(1) + '<small>mph</small>';
      tt.querySelector('.say').textContent = still ? 'Now, ' + tt.dataset.where + ' off this beach.'
        : 'Moving ' + P[Math.round(d.b[i] / 45) % 8] + ' at ' + at({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format((d.t0 + i * d.step) * 1000) + ', ' + tt.dataset.where + ' off. In knots: ' + (s * 1.9438).toFixed(1) + '.'; } }
  const dl = document.getElementById('daylight');
  if (dl && dl.dataset.light) { const d = JSON.parse(dl.dataset.light).find(x => x[0] === today);
    if (d) { dl.querySelector('.fig').firstChild.textContent = d[2];
      dl.querySelector('.say').textContent = 'Sunset today. Sunrise ' + d[1] + '. Light until about ' + d[3] + '.'; } }
  const byHash = () => { const named = location.hash && document.getElementById(location.hash.slice(1));
    if (named && named.matches('section.wt')) show(named); };
  byHash(); addEventListener('hashchange', byHash);
})();</script>"""
