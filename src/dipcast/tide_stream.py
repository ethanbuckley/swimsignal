"""The tide's stream off a beach, on its water page: which way the sea is moving and how fast, through the next day.

The numbers are data/raw/tide_streams.json (scripts/make_tide_streams.py): for each coastal bathing water in England, Wales, Scotland and Ireland, the
tide's waves fitted to the Copernicus Marine model's hourly surface current at the sea square nearest its sampling
point. From them the stream at any hour is a sum, with no request. The build works out the next HOURS hours in
STEP-minute steps; the page's script only reads the clock and picks the step.

A fact about the sea a kilometre or so out, tide only. It is not a level, not rip currents at the shore, and says
nothing about whether to swim: the section says so.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "tide_streams.json"
UK = ZoneInfo("Europe/London")
HOURS, STEP = 30, 10
MIN_R2 = 0.7        # under this the tide did not explain the model's current in the months kept back: no picture
QUIET = 0.1         # m/s: a beach whose stream stays under this 95% of the time gets one line and no picture
STILL = 0.1         # m/s, about 0.2 mph: under this the stream has no direction worth naming
KNOTS, MPH = 1.9438, 2.2369
POINTS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
CREDIT = ('Generated using E.U. Copernicus Marine Service Information; '
          '<a href="https://doi.org/10.48670/moi-00054">doi.org/10.48670/moi-00054</a>.')

_doc: dict | None = None


def read() -> dict:
    """The file, or an empty one when it is missing or unreadable: the pages then have no section."""
    global _doc
    if _doc is None:
        try:
            _doc = json.loads(FILE.read_text())
        except (OSError, ValueError):
            _doc = {"sites": {}}
    return _doc


def stream(doc: dict, fit: dict, at: datetime) -> tuple[float, float]:
    """(speed in m/s, the compass bearing the water is moving towards, degrees) at `at`."""
    h = (at - datetime.fromisoformat(doc["t0"]).replace(tzinfo=UTC)).total_seconds() / 3600
    u, v = fit["u"][0], fit["v"][0]
    for k, deg in enumerate(doc["waves"].values()):
        w = math.radians(deg) * h
        c, s = math.cos(w), math.sin(w)
        u += fit["u"][2 * k + 1] * c + fit["u"][2 * k + 2] * s
        v += fit["v"][2 * k + 1] * c + fit["v"][2 * k + 2] * s
    return math.hypot(u, v), math.degrees(math.atan2(u, v)) % 360


def series(doc: dict, fit: dict, start: datetime) -> list[tuple[datetime, float, float]]:
    """(time, speed, bearing) every STEP minutes for HOURS hours from `start`."""
    return [(t, *stream(doc, fit, t)) for t in (start + timedelta(minutes=STEP * i) for i in range(HOURS * 60 // STEP + 1))]


def turns(rows: list[tuple[datetime, float, float]]) -> list[tuple[str, datetime, float, float]]:
    """The stream's slowest and fastest moments inside the rows, in order: ("slowest" or "fastest", time, speed,
    bearing). The ends are not counted: the stream may still be rising or falling there."""
    out = []
    for a, b, c in zip(rows, rows[1:], rows[2:], strict=False):
        if b[1] < a[1] and b[1] <= c[1]:
            out.append(("slowest", *b))
        elif b[1] > a[1] and b[1] >= c[1]:
            out.append(("fastest", *b))
    return out


def towards(bearing: float) -> str:
    return POINTS[round(bearing / 45) % 8]


def speed_said(ms: float) -> str:
    """"0.9 mph (0.8 knots)": miles an hour for a swimmer, knots for a paddler or sailor."""
    return f"{ms * MPH:.1f} mph ({ms * KNOTS:.1f} knots)"


def said(ms: float, bearing: float) -> str:
    return "Hardly moving" if ms < STILL else f"Moving {towards(bearing)} at {speed_said(ms)}"


def _clock(t: datetime) -> str:
    return t.astimezone(UK).strftime("%H:%M")


def _day(t: datetime) -> str:
    return t.astimezone(UK).strftime("%A")


def _arrow(cx: float, cy: float, r: float, bearing: float, cls: str) -> str:
    """An arrow through (cx, cy), r long each side, pointing the way the water moves."""
    return (f'<g transform="translate({cx:.1f} {cy:.1f}) rotate({bearing:.0f})" class="{cls}">'
            f'<path d="M0 {r:.1f}V{-r:.1f}M{-r * 0.45:.1f} {-r * 0.4:.1f}L0 {-r:.1f}L{r * 0.45:.1f} {-r * 0.4:.1f}"/></g>')


def _dial(ms: float, bearing: float, top: float) -> str:
    """The compass: north up, the arrow the way the water moves, longer the nearer the stream is to its fastest."""
    r = 0 if ms < STILL else 12 + 20 * min(1.0, ms / top)
    arrow = _arrow(48, 48, r, bearing, "ts-arrow") if r else '<circle cx="48" cy="48" r="3" class="ts-still"/>'
    return ('<svg class="ts-dial" viewBox="0 0 96 96" aria-hidden="true"><circle cx="48" cy="48" r="38" class="ts-ring"/>'
            '<path d="M48 6v6M48 84v6M6 48h6M84 48h6" class="ts-tick"/><text x="48" y="24" class="ts-n">N</text>'
            f'<g class="ts-now-arrow">{arrow}</g></svg>')


def _strip(rows: list[tuple[datetime, float, float]], top: float) -> str:
    """Speed through the hours as a filled curve, a small arrow every three hours for the way, clock times beneath."""
    w, left, right, head, height = 340, 6, 6, 16, 64
    span = (rows[-1][0] - rows[0][0]).total_seconds()

    def x(t: datetime) -> float:
        return left + (w - left - right) * (t - rows[0][0]).total_seconds() / span

    def y(ms: float) -> float:
        return head + height * (1 - min(1.0, ms / top))

    line = " ".join(f"{x(t):.1f},{y(ms):.1f}" for t, ms, _ in rows)
    g = [f'<line x1="{left}" x2="{w - right}" y1="{head}" y2="{head}" class="ts-grid"/>',
         f'<text x="{w - right}" y="{head - 4}" class="ts-top">{top * MPH:.1f} mph</text>',
         f'<polygon points="{left},{head + height} {line} {w - right},{head + height}" class="ts-area"/>',
         f'<polyline points="{line}" class="ts-curve"/>',
         f'<line x1="{left}" x2="{w - right}" y1="{head + height}" y2="{head + height}" class="ts-base"/>']
    first = rows[0][0].astimezone(UK)
    hour = first.replace(minute=0, second=0, microsecond=0)
    hour += timedelta(hours=(3 - hour.hour % 3) % 3 or (3 if first > hour else 0))
    while hour <= rows[-1][0]:
        local = hour.astimezone(UK)
        ms, bearing = min(rows, key=lambda r: abs((r[0] - hour).total_seconds()))[1:]
        if left + 12 <= x(hour) <= w - right - 12:
            label = local.strftime("%a") if local.hour == 0 else local.strftime("%H:%M")
            g.append(f'<line x1="{x(hour):.1f}" x2="{x(hour):.1f}" y1="{head + height}" y2="{head + height + 4}" class="ts-base"/>')
            g.append(_arrow(x(hour), head + height + 16, 6, bearing, "ts-way") if ms >= STILL
                     else f'<circle cx="{x(hour):.1f}" cy="{head + height + 16}" r="1.5" class="ts-still"/>')
            g.append(f'<text x="{x(hour):.1f}" y="{head + height + 38}" class="ts-hr{" ts-day" if local.hour == 0 else ""}">{label}</text>')
        hour += timedelta(hours=3)
    g.append(f'<line x1="{left}" x2="{left}" y1="{head}" y2="{head + height}" class="ts-mark"/>')
    return f'<svg class="ts-strip" viewBox="0 0 {w} {head + height + 42}" aria-hidden="true">{"".join(g)}</svg>'


def section(site_id: str, now: datetime) -> list[str]:
    """The section's HTML lines for one water, or none: no fit on file, or one the kept-back months did not bear out."""
    doc = read()
    fit = doc["sites"].get(site_id)
    if not fit:
        return []
    head = '<h2 id="tide">The tide\'s stream off this beach</h2>'
    where = "under 1 km" if fit["km"] < 1 else f"about {fit['km']:.0f} km"
    note = (f'The tide\'s stream {where} off this beach, worked out by SwimSignal from seven months of hourly '
            "currents in the Copernicus Marine model of the seas round Britain and Ireland, which works in 1.5&nbsp;km squares. "
            "Tide only: wind, waves and rivers move the water too. It does not show rip currents or the water at the "
            "shore, and it says nothing about whether to swim.")
    if fit["p95"] < QUIET:
        return [head, f'<p>Hardly any: the tide\'s stream here stays under {speed_said(QUIET)} nearly all the time.</p>',
                f'<p class="small">{note} {CREDIT}</p>']
    if fit["r2"] < MIN_R2:
        return []
    start = now.astimezone(UTC).replace(second=0, microsecond=0)
    start -= timedelta(minutes=start.minute % STEP)
    rows = series(doc, fit, start)
    top = max(ms for _, ms, _ in rows)
    ms, bearing = rows[0][1], rows[0][2]
    events = [f'<li><b>{"Slowest" if kind == "slowest" else "Fastest"}</b> about {_clock(t)} on {_day(t)}: '
              + ("hardly moving" if s < STILL else speed_said(s) if kind == "slowest"
                 else f"{speed_said(s)}, moving {towards(b)}") + "</li>"
              for kind, t, s, b in turns(rows)[:4]]
    data = {"t0": int(start.timestamp()), "step": STEP * 60, "top": round(top, 3),
            "s": [round(r[1], 3) for r in rows], "b": [round(r[2]) for r in rows]}
    label = (f"The tide's stream at {_clock(start)} on {_day(start)}: {said(ms, bearing).lower()}. "
             f"Its speed over the next {HOURS} hours is in the list below.")
    return [head,
            f'<figure class="ts" role="img" aria-label="{escape(label, quote=True)}" data-ts=\'{json.dumps(data, separators=(",", ":"))}\'>'
            f'<div class="ts-now">{_dial(ms, bearing, top)}<p><b class="ts-say">{said(ms, bearing)}</b>'
            f'<span class="ts-at">at {_clock(start)} on {_day(start)}</span></p></div>{_strip(rows, top)}'
            '<figcaption>The curve is how fast the water moves; the small arrows show which way, north at the top. '
            'The upright line marks the time given above.</figcaption></figure>',
            '<ul class="lines">' + "".join(events) + "</ul>",
            f'<p class="small">{note} {CREDIT}</p>']


def row_line(site_id: str, page: str) -> list[str]:
    """A directory row's tide line on the coverage page, as a list of one, or none where the water's page has no
    section. `page` is the water's own page. The row's script (ROW_SCRIPT) puts the stream at this minute in
    `.tide-say`; without it the line is the link to the picture."""
    fit = read()["sites"].get(site_id)
    if not fit:
        return []
    if fit["p95"] < QUIET:
        return ["Tide: hardly any stream off this beach"]
    if fit["r2"] < MIN_R2:
        return []
    return [f'<span class="tide-row" data-tide="{escape(site_id, quote=True)}"><span class="tide-say">The tide\'s '
            f'stream off this beach</span> · <a href="{escape(page, quote=True)}#tide">the next {HOURS} hours</a></span>']


def rows_file() -> dict:
    """site/data/tide_now.json, which the coverage page fetches when a directory is first opened: the waves and
    each pictured water's numbers, enough for the stream at any minute."""
    doc = read()
    return {"t0": doc.get("t0"), "waves": list(doc.get("waves", {}).values()),
            "sites": {k: [[round(x, 3) for x in f["u"]], [round(x, 3) for x in f["v"]]]
                      for k, f in doc["sites"].items() if f["p95"] >= QUIET and f["r2"] >= MIN_R2}}


# The coverage page's script: the same sum as stream(), and said()'s words after "Tide now:".
ROW_SCRIPT = """<script>(() => {
  if (typeof document === 'undefined' || typeof fetch === 'undefined') return;
  const P = ['north','north-east','east','south-east','south','south-west','west','north-west'];
  let asked = false;
  const draw = d => {
    const h = (Date.now() - Date.parse(d.t0 + 'Z')) / 3600000;
    const cs = d.waves.map(deg => { const w = deg * Math.PI / 180 * h; return [Math.cos(w), Math.sin(w)]; });
    for (const row of document.querySelectorAll('.tide-row[data-tide]')) {
      const f = d.sites[row.dataset.tide]; if (!f) continue;
      let u = f[0][0], v = f[1][0];
      cs.forEach(([c, s], k) => { u += f[0][2 * k + 1] * c + f[0][2 * k + 2] * s; v += f[1][2 * k + 1] * c + f[1][2 * k + 2] * s; });
      const ms = Math.hypot(u, v), b = (Math.atan2(u, v) * 180 / Math.PI + 360) % 360;
      row.querySelector('.tide-say').textContent = ms < 0.1 ? 'Tide now: hardly moving'
        : 'Tide now: moving ' + P[Math.round(b / 45) % 8] + ' at ' + (ms * 2.2369).toFixed(1) + ' mph (' + (ms * 1.9438).toFixed(1) + ' knots)';
    }
  };
  const load = async () => {
    if (asked) return; asked = true;
    try {
      const r = await fetch('data/tide_now.json'); if (!r.ok) return;
      const d = await r.json(); draw(d); setInterval(() => draw(d), 60000);
    } catch (e) { /* the rows keep their link to the picture */ }
  };
  for (const fold of document.querySelectorAll('details.fold')) {
    if (!fold.querySelector('.tide-row')) continue;
    if (fold.open) load(); else fold.addEventListener('toggle', () => { if (fold.open) load(); });
  }
})();</script>"""


# The page's script: the clock picks the step, then the sentence, the dial's arrow and the upright line follow it.
SCRIPT = """<script>(() => {
  const f = document.querySelector('figure.ts[data-ts]'); if (!f) return;
  const d = JSON.parse(f.dataset.ts), P = ['north','north-east','east','south-east','south','south-west','west','north-west'];
  const draw = () => {
    const i = Math.round((Date.now() / 1000 - d.t0) / d.step), at = f.querySelector('.ts-at');
    if (i < 0) return;
    if (i >= d.s.length) { at.textContent = 'This picture is out of date: reload the page'; return; }
    const s = d.s[i], b = d.b[i], still = s < 0.1;
    f.querySelector('.ts-say').textContent = still ? 'Hardly moving'
      : 'Moving ' + P[Math.round(b / 45) % 8] + ' at ' + (s * 2.2369).toFixed(1) + ' mph (' + (s * 1.9438).toFixed(1) + ' knots)';
    at.textContent = 'now';
    const r = still ? 0 : 12 + 20 * Math.min(1, s / d.top), k = 0.45 * r, m = 0.4 * r;
    f.querySelector('.ts-now-arrow').innerHTML = still ? '<circle cx="48" cy="48" r="3" class="ts-still"/>'
      : '<g transform="translate(48 48) rotate(' + b + ')" class="ts-arrow"><path d="M0 ' + r + 'V' + -r + 'M' + -k + ' ' + -m + 'L0 ' + -r + 'L' + k + ' ' + -m + '"/></g>';
    const x = 6 + 328 * i / (d.s.length - 1), mark = f.querySelector('.ts-mark');
    mark.setAttribute('x1', x); mark.setAttribute('x2', x);
  };
  draw(); setInterval(draw, 60000);
})();</script>"""
