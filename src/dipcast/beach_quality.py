"""What a bathing water's page draws for water quality, and the groups its tiles stand in (docs/DESIGN.md, "Water
quality first on a beach's page", 23 December 2026).

Every figure is one the page already holds: the official ratings, the official samples and the rain at the beach. The one
addition is how often the overflows within 2 km spilled in the latest year of the Environment Agency's annual returns
(data/processed/annual_returns.parquet). Nothing here is a level, a chance or a forecast, and no colour says good or bad.
"""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from functools import cache
from html import escape
from zoneinfo import ZoneInfo

from dipcast import config, daylight

log = logging.getLogger(__name__)
UK = ZoneInfo("Europe/London")
CLASSES = ("Poor", "Sufficient", "Good", "Excellent")   # the four of the bathing water rules, lowest first
NEAR_KM = 2.0            # coastal_spills.NEAR_KM: the straight-line reach the live count uses
MIN_UPTIME = 90.0        # per cent of the year a monitor worked, as the seasonal record asks (seasonal_spills.json)
SEASONS = 5


# ------------------------------------------------------------------------------------------------ the rating
def rating_figure(value: str | None, year: int | None, history: list | None) -> str:
    """The four classes with this one marked, then each year's rating as a step, newest last. A year with no rating is a
    gap. The history is drawn only where its newest year is the rating's, as its line is (coastal.earlier_ratings)."""
    if value not in CLASSES:
        return ""
    scale = "".join(f'<span{" class=on" if c == value else ""}>{c}</span>' for c in CLASSES)
    out = f'<span class="bq-scale" aria-hidden="true">{scale}</span>'
    rows = {int(y): c for y, c in history or [] if c in CLASSES}
    if len(rows) < 2 or max(rows) != year:
        return out
    years = list(range(max(min(rows), year - 11), year + 1))
    w, h = 26, 11
    marks = "".join(f'<rect x="{i * w + 2}" y="{(3 - CLASSES.index(rows[y])) * h}" width="{w - 4}" height="{h * (CLASSES.index(rows[y]) + 1) - 1}" rx="2" class="bq-step" data-say="{y}: {rows[y]}"/>'
                    for i, y in enumerate(years) if y in rows)
    said = ", ".join(f"{y} {rows[y].lower()}" if y in rows else f"{y} none" for y in years)
    return (f'{out}<svg class="bq-years" viewBox="0 0 {w * len(years)} {4 * h + 16}" role="img" data-marks="x" aria-label="Rating by year: {escape(said, quote=True)}">'
            f'<path class="bq-base" d="M0 {4 * h}H{w * len(years)}"/>{marks}'
            f'<text x="2" y="{4 * h + 13}">{years[0]}</text><text x="{w * len(years) - 2}" y="{4 * h + 13}" text-anchor="end">{years[-1]}</text></svg>')


# ------------------------------------------------------------------------------------------------ the samples
def _dry(samples: list[dict]) -> list[dict]:
    return [x for x in samples or [] if isinstance(x.get("ecoli"), int | float) and str(x.get("t", ""))[5:7] in ("05", "06", "07", "08", "09")]


def latest(samples: list[dict] | None) -> dict | None:
    """The newest sample with an E. coli count, or None."""
    got = [x for x in samples or [] if isinstance(x.get("ecoli"), int | float)]
    return max(got, key=lambda x: x["t"]) if got else None


def said(v: float, q: str | None) -> str:
    return f'{q if q in ("<", ">") else ""}{v:,.0f}'


def samples_figure(samples: list[dict] | None, line: int | None) -> str:
    """The last seasons' official samples as dots on one scale, 10 to 10,000 E. coli per 100 ml, each step ten times the one
    below, with the "sufficient" standard's line, and how many were over it in words. The full charts stay in the sheet."""
    from dipcast import sample_history, water_pages
    pts = _dry(samples)
    years = sorted({int(x["t"][:4]) for x in pts})[-SEASONS:]
    pts = [x for x in pts if int(x["t"][:4]) in years]
    if len(pts) < 5 or not isinstance(line, int):
        return ""
    over = sum(1 for x in pts if sample_history.over(x["ecoli"], x.get("q"), line))
    svg, _ = water_pages._chart(pts, years, line, "ecoli", "q", "E. coli")
    span = str(years[0]) if len(years) == 1 else f"{years[0]} to {years[-1]}"
    count = "None" if not over else f"{over:,}"
    return (f'<span class="bq-dots">{svg}</span><span class="say">{count} of {len(pts):,} samples, {span}, {"were" if over != 1 else "was"} over '
            f'{line:,}, the dashed line.</span>')


def age(day: date, now: datetime) -> str:
    n = (now.astimezone(UK).date() - day).days
    return "today" if n <= 0 else "yesterday" if n == 1 else f"{n} days ago"


# ------------------------------------------------------------------------------------------------ after rain
def rain_figure(wet: tuple[int, int], dry: tuple[int, int] | None, mm: str) -> str:
    """Two bars: the share of past samples over the line after rain, and after dry days. A full bar is every sample."""
    rows = [(f"After {mm} mm or more", *wet)] + ([("After 2 dry days", *dry)] if dry and dry[1] else [])
    out = "".join(f'<span class="bq-bar"><span>{escape(k)}</span><b>{n:,} of {m:,}</b><i><i style="width:{n / m:.1%}"></i></i></span>'
                  for k, n, m in rows if m)
    return f'<span class="bq-bars">{out}</span>'


def rain_ahead(water: str, now: datetime) -> str:
    """The rain forecast at the beach for each of the next days, from the hours the page's weather draws (coast_hours.py).
    Whole days only; today is what is left of it."""
    from dipcast import coast_hours
    part = (coast_hours._doc.get("wind") or {}) if coast_hours.on() else {}
    r = ((part.get("waters") or {}).get(water) or {}).get("r")
    if not r or "start" not in part:
        return ""
    days: dict[date, list] = {}
    for k, v in enumerate(r):
        t = datetime.fromtimestamp(part["start"] + 3600 * k, UTC)
        if t.timestamp() + 3600 > now.timestamp():
            days.setdefault(t.astimezone(UK).date(), []).append(v)
    today = now.astimezone(UK).date()
    got = [(d, sum(v)) for d, v in sorted(days.items()) if None not in v and (d == today or len(v) >= 23)][:6]
    if len(got) < 3:
        return ""
    top = max(10.0, *(v for _, v in got))
    cols = "".join(f'<span><b>{"0" if v < 0.05 else "&lt;1" if v < 1 else f"{v:.0f}"}</b><i style="height:{max(2, v / top * 44):.0f}px"></i>'
                   f'{"Today" if d == today else f"{d:%a}"}</span>' for d, v in got)
    words = ", ".join(f'{d:%A} {v:.0f}' for d, v in got)
    return (f'<span class="say">Rain to come, mm a day. Not a forecast of the water.</span><span class="bq-ahead" role="img" '
            f'aria-label="Rain forecast, mm: {words}">{cols}</span>')


# ------------------------------------------------------------------------------------------------ a year of spills
@cache
def _returns():
    """The latest year's returns with a place, a count and a monitor that worked for MIN_UPTIME of the year."""
    import numpy as np
    import pandas as pd
    df = pd.read_parquet(config.PROCESSED / "annual_returns.parquet",
                         columns=["site_id", "year", "site_name", "spills", "spill_hours", "edm_operational_pct", "lat", "lon"])
    year = int(df["year"].max())
    df = df[(df["year"] == year) & df["lat"].notna() & df["lon"].notna()]
    return year, df["lat"].to_numpy(float), df["lon"].to_numpy(float), df.reset_index(drop=True), np


def year_of_spills(at: tuple[float, float] | None) -> dict | None:
    """{"year", "listed", "counted", "spills", "hours", "top"} for the overflows within NEAR_KM of the sampling point, or
    None: no position, no returns or none near. `counted` leaves out a monitor that worked too little of the year."""
    if not at:
        return None
    try:
        year, lat, lon, df, np = _returns()
    except (OSError, ValueError, KeyError) as e:
        log.warning("annual returns not read: %s", e)
        return None
    km = np.hypot((lat - at[0]) * 111.2, (lon - at[1]) * 111.2 * np.cos(np.radians(at[0])))
    near = df[km <= NEAR_KM]
    if near.empty:
        return None
    ok = near[near["spills"].notna() & (near["edm_operational_pct"].astype(float) >= MIN_UPTIME)]
    top = ok.sort_values("spills", ascending=False).iloc[0] if len(ok) else None
    from dipcast.overflow_names import plain_name
    return {"year": year, "listed": len(near), "counted": len(ok), "spills": int(ok["spills"].sum()),
            "hours": round(float(ok["spill_hours"].sum())),
            "top": {"name": plain_name(top["site_name"]), "spills": int(top["spills"])}
            if top is not None and isinstance(top["site_name"], str) else None}


def year_face(y: dict | None) -> str:
    if not y or not y["counted"]:
        return ""
    n, s = y["counted"], y["spills"]
    who = "The one overflow" if n == y["listed"] == 1 else f"The {n} overflows" if n == y["listed"] else f"{n} of the {y['listed']} overflows"
    return (f'<span class="say">{who} within 2&nbsp;km spilled <b>{s:,} time{"s" if s != 1 else ""}</b> in {y["year"]}'
            + (f", {y['hours']:,} hours in all" if y["hours"] else "") + '.</span>')


def year_sheet(y: dict | None) -> str:
    if not y or not y["counted"]:
        return ""
    left = y["listed"] - y["counted"]
    return (f'<p class="small"><b>Spills in {y["year"]}.</b> From the Environment Agency\'s annual returns, for overflows within 2&nbsp;km of the '
            'sampling point in a straight line, so the list differs from the one above. The first 12 hours of a spill count as one, and each '
            'further 24 hours as one more.'
            + (f' The most, {y["top"]["spills"]:,}, were at {escape(y["top"]["name"])}.' if y["top"] and y["top"]["spills"] and y["counted"] > 1 else "")
            + (f' {left} more {"is" if left == 1 else "are"} left out: the monitor gave no count or worked for less than nine tenths of the year.' if left else "")
            + ' A count does not say how much came out or where it went. © Environment Agency copyright and/or database right 2025, Open Government Licence v3.0.</p>')


# ------------------------------------------------------------------------------------------------ the groups
WHY = ('<p>We tested what helps to tell when beach samples will come back high. Rain did. Spill records and sea currents added '
       'nothing we could measure on top of rain. Rain alone is not enough for us to give a beach a level for the day, so we show '
       'what was measured, and when.</p>')
# Which tile stands in which group, in order (water_tiles.tiles). A tile in no group goes in the last one.
GROUPS = (("quality", "Water quality", ("rating", "samples", "lab", "overflows", "rain", "rain-word", "gauges", "forecast")),
          ("in-the-water", "In the water", ("webcam", "sea", "sea-buoy", "waves", "waves-ahead", "tide-times", "tide", "daylight")),
          ("before", "Before you get in", ("cold", "stings", "lifeguards")),
          ("at-the-place", "Getting in and out", ("toilets", "access", "after")),
          ("nature", "Nature nearby", ("outdoors", "wildlife", "sealife")))


def groups(tiles: list[tuple[str, str]], lead: str) -> str:
    """The tiles, [(id, html)], under their headings; a group with none has no heading. lead: the words that open the
    water quality group."""
    placed = {k for _, _, keys in GROUPS for k in keys}
    out = []
    for i, (key, title, keys) in enumerate(GROUPS):
        got = [h for k in keys for name, h in tiles if name == k]
        if i == len(GROUPS) - 1:
            got += [h for name, h in tiles if name not in placed]
        if not got:
            continue
        first = i == 0
        out.append(f'<section class="bq{" bq-deep" if first else ""}" id="{key}" aria-labelledby="{key}-h"><h2 id="{key}-h">{title}</h2>'
                   + (f'<p class="bq-lead">{lead}</p>' if first else "") + '\n<div class="wt-grid">\n' + "\n".join(got) + "\n</div>" + "</section>")
    return "\n".join(out)


STYLE = """<style>
  /* A bathing water's groups of tiles (beach_quality.py). Water quality stands on the site's deep water, as a place's
     readings do; its colours are the swimmer pages' (waterline.css). No colour here says good or bad. */
  body.wide { overflow-x:clip; }
  section.bq { margin:32px 0 0; min-width:0; }
  main.doc.wide section.bq > h2 { margin:0 0 12px; padding:0; border:0; }
  section.bq-deep { --on:#f2f9f8; --soft:#a9cacc; --rule:rgba(214, 240, 240, .2); position:relative; margin:48px 0 64px; padding:20px 0 32px; color:var(--on); }
  section.bq-deep::before { content:""; position:absolute; z-index:-1; top:0; bottom:0; left:50%; width:100vw; transform:translateX(-50%); background:linear-gradient(#0b434b, #07303a); }
  section.bq-deep::after { content:""; position:absolute; z-index:-1; top:-17px; left:50%; width:100vw; height:18px; transform:translateX(-50%); background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='400' height='18' preserveAspectRatio='none' viewBox='0 0 400 18'%3E%3Cpath d='M0 9C50 -3 100 -3 200 9S350 21 400 9V18H0Z' fill='%230b434b'/%3E%3C/svg%3E") repeat-x 0 0/400px 18px; }
  .bq-lead { margin:0 0 20px; max-width:44em; color:var(--soft); }
  .bq-deep .wt-grid { gap:0 32px; }
  .bq-deep section.wt { background:none; border:0; border-top:1px solid var(--rule); border-radius:0; padding:16px 0 20px; }
  .bq-deep button.wt-h::before { border-radius:4px; } .bq-deep button.wt-h::after { border-color:var(--soft); }
  .bq-deep button.wt-h:focus-visible::before { outline-color:#fff; }
  main.doc.wide .bq-deep section.wt > h2.wt-name { color:var(--soft); }
  .bq-deep .wt-face .say, .bq-deep .wt-face .fig small { color:var(--soft); } .bq-deep .wt-face .say b { color:var(--on); }
  .wt-body { color:var(--ink); }
  /* Without the script a tile's sheet lies open under its face: on paper here, not on the water. */
  html:not(.wt-js) .bq-deep .wt-body { margin-top:12px; padding:4px 16px 12px; border-radius:12px; background:var(--card); }
  @media (max-width:619px) { .bq-deep .wt-grid { grid-template-columns:minmax(0, 1fr); } }
  @media (min-width:620px) { .bq-deep .wt-grid { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
  @media (min-width:960px) { .bq-deep .wt-grid { grid-template-columns:repeat(3, minmax(0, 1fr)); } }
  .bq-scale { display:grid; grid-template-columns:repeat(4, 1fr); gap:3px; margin-top:8px; font-size:0.8125rem; line-height:1.3; }
  .bq-scale span { padding-top:14px; color:var(--soft, var(--muted)); background:linear-gradient(var(--rule, var(--line)) 0 0) 0 0/100% 8px no-repeat; }
  .bq-scale .on { color:inherit; font-weight:600; background-image:linear-gradient(currentColor 0 0); }
  .bq-years { display:block; width:100%; max-width:340px; height:auto; margin-top:10px; font:400 11px/1 var(--font-text); fill:var(--soft, var(--muted)); }
  .bq-step { fill:#8cc4cc; } .bq-base { stroke:var(--rule, var(--line)); }
  .bq-dots svg { display:block; width:100%; max-width:420px; height:auto; margin-top:6px; }
  .bq-deep .wt-face .wf-band { fill:rgba(214, 240, 240, .08); } .bq-deep .wt-face .wf-grid { stroke:var(--rule); } .bq-deep .wt-face .wf-line { stroke:var(--on); }
  .bq-deep .wt-face .wf-dot { fill:#8cc4cc; } .bq-deep .wt-face .wf-lim { fill:none; stroke:#8cc4cc; } .bq-deep .wt-face :is(.wf-ax, .wf-yr) { fill:var(--soft); } .bq-deep .wt-face .wf-ax-line { fill:var(--on); }
  .bq-bars { display:grid; gap:10px; margin-top:8px; } .bq-bar { display:grid; grid-template-columns:1fr auto; gap:4px 12px; font-size:var(--fs-note); }
  .bq-bar > i { grid-column:1 / -1; height:8px; border-radius:4px; background:var(--rule, var(--line)); overflow:hidden; } .bq-bar i i { display:block; height:100%; background:#8cc4cc; }
  .bq-ahead { display:grid; grid-auto-flow:column; grid-auto-columns:1fr; gap:4px; align-items:end; max-width:340px; margin-top:6px; text-align:center; font-size:0.8125rem; color:var(--soft, var(--muted)); }
  .bq-ahead b { display:block; color:var(--on, var(--ink)); } .bq-ahead i { display:block; margin:3px 0 5px; border-radius:3px 3px 0 0; background:#7db4d8; }
  .bq-deep summary:focus-visible { outline-color:#fff; }
  @media (min-width:960px) { main.doc.wide section.bq:not(.bq-deep) .wt-grid { grid-template-columns:repeat(auto-fit, minmax(250px, 1fr)); } main.doc.wide section.bq:not(.bq-deep) + section.co { margin-top:40px; } }
  /* The other groups are lists, not boxes: on a phone a row each, its name on the left and its figure on the right. */
  .bq:not(.bq-deep) section.wt { background:none; border:0; border-top:1px solid var(--line); border-radius:0; padding:14px 0 16px; } .bq:not(.bq-deep) .wt-grid { gap:0 28px; }
  .bq:not(.bq-deep) button.wt-h::before { border-radius:4px; }
  @media (max-width:619px) { .bq:not(.bq-deep) .wt-grid { grid-template-columns:minmax(0, 1fr); }
    .bq:not(.bq-deep) section.wt { display:grid; grid-template-columns:minmax(0, 1fr) auto; gap:2px 12px; align-items:baseline; padding:13px 20px 13px 0; } .bq:not(.bq-deep) .wt-face { display:contents; }
    main.doc.wide .bq:not(.bq-deep) section.wt > h2.wt-name { color:var(--ink); font-size:var(--fs-body); }
    .bq:not(.bq-deep) .wt-face .fig { max-width:190px; font-size:var(--fs-body); font-weight:600; letter-spacing:-.01em; line-height:1.3; text-align:right; } .bq:not(.bq-deep) .wt-face .fig small { margin-left:4px; font-weight:400; }
    .bq:not(.bq-deep) .wt-face .say, .bq:not(.bq-deep) section.wt > .wt-body { grid-column:1 / -1; } .bq:not(.bq-deep) button.wt-h::after { position:absolute; right:2px; top:20px; margin:0; } }
  .opening:has(> div:empty) { display:none; }
  section.co.bh { margin-top:0; } .bh-head > h1 { margin:8px 0 2px; font-size:2.25rem; letter-spacing:-.025em; line-height:1.1; }
  .bh-head .official { margin:8px 0 12px; font-size:var(--fs-note); } .bh .co-top { margin-top:16px; }
  main.doc:has(.co.bh) { padding-top:12px; } .bh-head .wt-top { margin-top:0; }
  @media (min-width:900px) { section.co.bh:not(.bh-nopic) { display:grid; grid-template-columns:minmax(0, 1fr) minmax(0, 1.1fr); column-gap:32px; align-content:start; }
    section.co.bh:not(.bh-nopic) > * { grid-column:1; } section.co.bh > figure.co-pic { grid-column:2; grid-row:1 / span 3; margin:8px 0 0; align-self:start; }
    section.co.bh:not(.bh-nopic) > .co-view, section.co.bh:not(.bh-nopic) > .co-folds { grid-column:1 / -1; } section.co.bh .co-light { margin-bottom:8px; } }
  .wt-spill { max-width:720px; margin:12px 0; padding:2px 0 2px 12px; border-left:3px solid var(--ink); text-wrap:pretty; }
  .bq-glance:not([hidden]) { display:flex; flex-wrap:wrap; gap:4px 24px; margin:12px 0 4px; }
  .bq-glance div { min-width:0; } .bq-glance dt { font-size:var(--fs-meta); color:var(--muted); } .bq-glance dd { margin:0; font-weight:600; font-size:var(--fs-head); letter-spacing:-.015em; font-variant-numeric:tabular-nums; }
  @media (max-width:619px) { .bq-glance:not([hidden]) { column-gap:14px; } main.doc.wide section.bq + section.co { margin-top:32px; } }
  @media print { html .bq-deep .wt-body { padding:0 !important; } section.bq-deep { color:var(--ink); --on:var(--ink); --soft:var(--muted); --rule:var(--line); margin:16px 0; } section.bq-deep::before, section.bq-deep::after { display:none; } }
</style>"""


GLANCE_SCRIPT = """<script>(() => { const g = document.querySelector('.bq-glance');
  if (new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()) !== g.dataset.day) g.hidden = true; })();</script>"""


def glance(site: dict, at: tuple[float, float] | None, now: datetime) -> str:
    """The page in up to three figures under its name: the official rating or last test, the water's temperature, and
    sunrise and sunset. The waves are straight under it. They leave when the reader's day is no longer the build's. Each is a figure the page gives further down, with its source and how far to trust it."""
    rows = []
    r = site.get("rating")
    if r and r.get("value"):
        rows.append((f"Rated in {r['year']}", escape(str(r["value"]))))
    elif (site.get("indicator") or {}).get("code") in ("Excellent", "Good", "Satisfactory", "Poor"):
        rows.append(("Last water test", escape(site["indicator"]["code"])))
    st, today = site.get("sea_temp") or {}, now.astimezone(UK).date().isoformat()
    t = next((x[1] for x in st.get("days") or [] if x[0] == today), None)
    e = site.get("water_temp_est")
    if t is not None:
        rows.append(("Sea, modelled", f"{t}&nbsp;°C"))
    elif e and e.get("date") == today:
        rows.append(("Water, estimate", f'{e["temp_c"]}&nbsp;°C'))
    light = daylight.days(*at, now, 1) if at else []
    if light:
        rows.append(("Daylight", f'{light[0]["sunrise"]} to {light[0]["sunset"]}'))
    return (f'<dl class="bq-glance" data-day="{today}">' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows) + "</dl>" + GLANCE_SCRIPT) if len(rows) > 1 else ""
