"""A river's passport: the measured and published context on a river page, beside its overflows and forecast
(docs/DESIGN.md, "River passports: levels, rain, group samples and sources on a river page", 20 December 2026).

The river pages (river_pages.py) already hold the river's overflows, its listed places and their forecast, the spill
water and the named streams. This adds what the build already has about the same river, each with its source and time:

- **River levels**: every gauge a listed place on the river reads (the place's river_state, same river only), placed
  down the river in km, with its latest reading and time, where that sits against its usual range, and its last seven
  days drawn from the page file the place page draws (data/levels/<gauge>.json), with the measured facts of
  river_recovery (highest reading, any spell above the usual range and when it ended). A gauge no listed place reads
  is not here: the build fetches no other.
- **Rain**: each listed place's estimated rain for the last seven days (rain_timeline, Open-Meteo), and the mean over a
  catchment where the build has one. Estimates, never called measurements; a day with too few hours is no figure,
  never 0.
- **Samples by river groups**: each group's published sampling point on the river, matched to a place or not
  (group_samples: data/research/group-samples.json), with its dates, count, licence and link. Past samples, never
  today's water.
- **Explore**: Research Lab exhibits about this river and the community notebook, when there is one.
- **Sources and times**: every input on the page, its licence and its time, and what a missing input means.

Nothing here fetches, and nothing here changes a forecast or a level. Everything is read from the files the build
has just written (site/data/spots.json, site/data/levels/, site/data/research/group-samples.json). A missing input
leaves its section saying so; a page never shows a missing value as zero.
"""

from __future__ import annotations

import html
import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dipcast import river_recovery as rr

log = logging.getLogger(__name__)
LONDON = ZoneInfo("Europe/London")
STALE_H = 6.0     # a reading older than this at the update is not current (the river warning's rule)
OLD_H = 24.0      # older than this: the date and time only, no word against the range
e = html.escape

# Research Lab exhibits and other pages about one river, by the river's network name: (address, title, sentence).
# The storm replay is a record of one week, never a live view (docs/DESIGN.md, "Exhibit 11").
EXPLORE = {
    "River Wharfe": [("lab/storm/", "A storm on the Wharfe",
                      "How the river rose from 12 to 19 December 2026, replayed from records in the Research Lab. A replay, not a live view.")],
}


@dataclass
class Inputs:
    """What the build has, read once for every river page."""
    spots: list[dict] = field(default_factory=list)
    levels_dir: Path | None = None
    unmatched: dict[str, list[dict]] = field(default_factory=dict)
    groups: dict[str, dict] = field(default_factory=dict)  # group name -> {url, licence, credit}
    notebook: dict[str, str] = field(default_factory=dict)  # river key -> its community notebook page
    _docs: dict[str, dict | None] = field(default_factory=dict)

    @classmethod
    def read(cls, site: Path) -> Inputs:
        """From the site folder the build is writing. Any file missing gives an empty part, never an error."""
        spots, unmatched, groups = [], {}, {}
        try:
            spots = json.loads((site / "data" / "spots.json").read_text()).get("spots", [])
        except (OSError, ValueError) as ex:
            log.warning("river passports: no data/spots.json (%s)", ex)
        try:
            gs = json.loads((site / "data" / "research" / "group-samples.json").read_text())
            unmatched = gs.get("unmatched_by_river", {})
            groups = {g["group"]: g for g in gs.get("groups", []) if g.get("group")}
        except (OSError, ValueError):
            pass
        nb: dict[str, str] = {}
        try:
            nb = dict(json.loads((site / "notebook" / "index.json").read_text()).get("rivers", {}))
        except (OSError, ValueError):
            pass
        return cls(spots=spots, levels_dir=site / "data" / "levels", unmatched=unmatched, groups=groups, notebook=nb)

    def level_doc(self, history: str | None) -> dict | None:
        if not history or not history.startswith("levels/") or self.levels_dir is None:
            return None
        if history not in self._docs:
            try:
                self._docs[history] = json.loads((self.levels_dir / history[len("levels/"):]).read_text())
            except (OSError, ValueError):
                self._docs[history] = None
        return self._docs[history]

    def on(self, river: str) -> list[dict]:
        """The listed places whose river is this one (England and Scotland trial alike)."""
        return [s for s in self.spots if s.get("river") == river or (s.get("location") or {}).get("watercourse") == river]


def short_name(name: str | None, river: str) -> str:
    """A place's name less its river's, as the river page's places list says it (river_pages.places_on)."""
    import re
    n = str(name or "")
    n = re.sub(rf"^{re.escape(river)}(,| at| in)\s*|,\s*{re.escape(river)}$", "", n)
    return re.sub(rf"^{re.escape(river.removeprefix('River '))} at\s+", "", n) or str(name or "")


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def river_key(name: str | None) -> str:
    from dipcast.group_samples import river_key as k
    return k(name)


# --------------------------------------------------------------------------- times and words

def _t(iso: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def uk(iso: str | None, with_day: bool = True) -> str:
    """A time as the pages say it, in UK time: "14:30 on Sat 19 Dec"."""
    t = _t(iso)
    if t is None:
        return "an unknown time"
    t = t.astimezone(LONDON)
    return t.strftime("%H:%M on %a %-d %b") if with_day else t.strftime("%H:%M")


def m(mm: float) -> str:
    return f"{mm / 1000:.2f} m"


def km_said(km: float) -> str:
    return f"{km:.0f} km" if km >= 10 else f"{km:.1f} km"


def against_range(level_m: float, rng: dict | None) -> str | None:
    """Where a reading sits against the gauge's usual range, in plain words, or None with no range."""
    if not rng or not isinstance(rng.get("high_m"), (int, float)) or not isinstance(rng.get("low_m"), (int, float)):
        return None
    if level_m > rng["high_m"]:
        return "above the usual range"
    if level_m < rng["low_m"]:
        return "below the usual range"
    return "inside the usual range"


def recovery_said(f: dict | None) -> str:
    """river_recovery's facts as one or two sentences, measured only. Empty with no facts or no range."""
    if not f:
        return ""
    peak = f"{m(f['peak_mm'])} at {uk(f['peak_at'])}" + (" (it may have been higher before these readings start)" if f.get("peak_at_start") else "")
    if f.get("ever_above") is None:
        return f"Highest in these readings: {peak}. This gauge has no usual range."
    if not f["ever_above"]:
        return f"Highest in these readings: {peak}. No reading was above the usual range."
    since = ("since before these readings start" if f.get("above_from_start") else f"from {uk(f['above_from'])}")
    if f.get("above_now"):
        return (f"Highest in these readings: {peak}. Above the usual range {since}, and still above it at the latest "
                f"reading, by {m(f['over_top_mm'])}.")
    back = (f"between {uk(f['last_above_at'])} and {uk(f['back_at'])} (readings missing between)" if f.get("back_gap")
            else f"at {uk(f['back_at'])}")
    h = f.get("hours_after_peak")
    after = ("" if h is None else ", less than an hour after the highest reading" if h < 1
             else f", {round(h)} hour{'' if round(h) == 1 else 's'} after the highest reading")
    return f"Highest in these readings: {peak}. Above the usual range {since}; back inside it {back}{after}."


# --------------------------------------------------------------------------- gauges

def spark(doc: dict, f: dict | None, w: int = 240, h: int = 44) -> str:
    """The gauge's last seven days as a small SVG: the line with gaps where readings are missing, the usual range
    shaded where it crosses the drawn span, the highest reading marked. role=img with the sentence it shows."""
    pts = rr.points(doc)
    got = [(t, v) for t, v in pts if v is not None]
    if len(got) < 2:
        return ""
    t0, t1 = pts[0][0], pts[-1][0]
    lo, hi = min(v for _, v in got), max(v for _, v in got)
    span = max(hi - lo, 20)
    lo, hi = lo - span * 0.08, hi + span * 0.08
    x = lambda t: 2 + (t - t0) / max(t1 - t0, 1) * (w - 4)   # noqa: E731
    y = lambda v: 2 + (hi - v) / (hi - lo) * (h - 4)          # noqa: E731
    band = ""
    rng = doc.get("range") or {}
    if isinstance(rng.get("low_m"), (int, float)) and isinstance(rng.get("high_m"), (int, float)):
        top, bot = min(hi, rng["high_m"] * 1000), max(lo, rng["low_m"] * 1000)
        if top > bot:
            band = f'<rect class="pp-band" x="0" y="{y(top):.1f}" width="{w}" height="{y(bot) - y(top):.1f}"/>'
    segs, cur = [], []
    for t, v in pts:
        if v is None:
            if cur:
                segs.append(cur)
            cur = []
        else:
            cur.append((t, v))
    if cur:
        segs.append(cur)
    path = " ".join("M" + " L".join(f"{x(t):.1f} {y(v):.1f}" for t, v in s) for s in segs if len(s) > 1)
    dots = "".join(f'<circle class="pp-dot" cx="{x(s[0][0]):.1f}" cy="{y(s[0][1]):.1f}" r="1.6"/>' for s in segs if len(s) == 1)
    peak = ""
    if f:
        pt = _t(f["peak_at"])
        if pt is not None:
            peak = f'<circle class="pp-peak" cx="{x(pt.timestamp() * 1000):.1f}" cy="{y(f["peak_mm"]):.1f}" r="3"/>'
    label = (f"River level at {doc.get('station') or 'the gauge'} over the last seven days, from {m(got[0][1])} to {m(got[-1][1])}."
             f" {recovery_said(f)}").strip()
    # The readings the label under a pointer gives (preview/marks.js): one an hour, and the highest, each a real one.
    keep = {i for i, (t, _) in enumerate(got) if (t - t0) % 3600000 == 0} | {0, len(got) - 1, max(range(len(got)), key=lambda i: got[i][1])}
    line = ",".join(f"{(got[i][0] - t0) / 60000:.0f}:{got[i][1]}" for i in sorted(keep))
    return (f'<div class="pp-draw" role="img" tabindex="0" aria-label="{e(label)}" data-line="{line}" data-start="{t0:.0f}" '
            f'data-scale="3" data-dp="2" data-unit="m" data-gap="90"><svg class="pp-spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true">'
            f'{band}<path class="pp-line" d="{path}"/>{dots}{peak}</svg></div>')


def gauges(stem, net, eidx, inp: Inputs, now: datetime, place_km) -> list[dict]:
    """The river's gauges, as its listed places read them (same river only), one each, top first."""
    out: dict[str, dict] = {}
    for s in inp.on(stem.name):
        rs = s.get("river_state")
        if not isinstance(rs, dict) or rs.get("same_river") is False or rs.get("river") not in (None, stem.name):
            continue
        key = rs.get("measure") or rs.get("station_no") or rs.get("station")
        if not key or rs.get("station_lat") is None:
            continue
        g = out.get(key)
        if g is None:
            km = place_km(net, stem, rs["station_lon"], rs["station_lat"], eidx)
            if km is None:
                continue
            doc = inp.level_doc(rs.get("history"))
            g = out[key] = {"station": rs.get("station"), "km": km, "rs": rs, "doc": doc,
                            "facts": rs.get("recovery") or (rr.facts(doc, rs.get("observed_at")) if doc else None),
                            "source": "SEPA" if rs.get("source") == "SEPA" else "EA", "places": []}
        g["places"].append((s["id"], short_name(s.get("name"), stem.name)))
    return sorted(out.values(), key=lambda g: g["km"])


def gauges_section(river: str, gs: list[dict], now: datetime) -> str:
    if not gs:
        return (f'<section class="rv" id="levels"><h2>River levels</h2><p>No river level gauge read by a listed place is on the '
                f'{e(river)}, so this page has no level. That is not a reading of a usual or low river.</p></section>')
    rows = []
    for g in gs:
        rs, f, doc = g["rs"], g["facts"], g["doc"]
        age = rr.age_hours(rs.get("observed_at"), now)
        lv = rs.get("level_m")
        rng = (doc or {}).get("range") or ({"low_m": rs.get("typical_low_m"), "high_m": rs.get("typical_high_m")}
                                          if rs.get("typical_high_m") is not None else None)
        if age is None or lv is None:
            now_said = "No reading time is known, so no level is shown."
        elif age > OLD_H:
            now_said = f"No reading in the 24 hours before this update. The last was {m(lv * 1000)} at {uk(rs['observed_at'])}."
        else:
            where = against_range(lv, rng)
            fresh = f"{age:.0f} hours before this update" if age >= 1.5 else "within the hour before this update"
            now_said = (f"<b>{m(lv * 1000)}</b> at {uk(rs['observed_at'])}, {fresh}"
                        + (f", {where}" if where and age <= STALE_H else "") + ".")
            if age > STALE_H:
                now_said += " Not current, so no word against the usual range."
        rng_said = (f"Usual range {rng['low_m']:.2f} to {rng['high_m']:.2f} m "
                    + ("(the EA's typical range; the EA does not publish the years it covers)." if g["source"] == "EA"
                       else f"({e(str((doc or {}).get('range', {}).get('from') or 'from SEPA daily means'))}).")
                    if rng and rng.get("high_m") is not None else "This gauge has no usual range.")
        week = ""
        if doc and f:
            miss = f" {f['missing']} of {f['slots']} readings missing." if f.get("missing") else ""
            week = (f'<div class="pp-week">{spark(doc, f)}<p class="pp-small">Last 7 days to {uk(f["to"])}. '
                    f'{e(recovery_said(f))}{e(miss)}</p></div>')
        else:
            week = '<p class="pp-small">No week of readings in this build.</p>'
        places = ", ".join(f'<a href="spot/{e(i)}/">{e(n or i)}</a>' for i, n in g["places"])
        src = "Environment Agency" if g["source"] == "EA" else "SEPA"
        rows.append(f'<li class="pp-g"><div class="pp-gh"><b>{e(g["station"] or "Gauge")}</b> <span class="pkm">{km_said(g["km"])} down</span>'
                    f'<span class="pp-src">{src} gauge</span></div><p class="pp-now">{now_said}</p>{week}'
                    f'<p class="pp-small">{rng_said} Read by {places}.</p></li>')
    return (f'<section class="rv" id="levels"><h2>River levels</h2>'
            f'<p class="rl-note">Measured water level at each gauge a listed place on the {e(river)} reads, top first. The river '
            'level is not a measure of water quality: a river back inside its usual range can still carry sewage or farm run-off, '
            'so the level says nothing about bacteria in the water. Other gauges on the river are not shown.</p>'
            f'<ul class="pp-gs">{"".join(rows)}</ul></section>')


# --------------------------------------------------------------------------- rain

def rain_rows(stem, net, eidx, inp: Inputs, place_km) -> list[dict]:
    out, seen_catch = [], set()
    for s in inp.on(stem.name):
        rt = s.get("rain_timeline")
        if not isinstance(rt, dict) or s.get("lat") is None:
            continue
        km = place_km(net, stem, s["lon"], s["lat"], eidx)
        if km is None:
            continue
        past = [d for d in rt.get("days", []) if d.get("date") and "ahead" not in d][-7:]
        c = rt.get("catchment") if isinstance(rt.get("catchment"), dict) else None
        if c and c.get("gauge") in seen_catch:
            c = None
        if c:
            seen_catch.add(c.get("gauge"))
        out.append({"id": s["id"], "name": short_name(s.get("name"), stem.name), "km": km, "days": past, "fetched_at": rt.get("fetched_at"), "catchment": c})
    return sorted(out, key=lambda r: r["km"])


def _total(days: list[dict]) -> tuple[float | None, int]:
    vals = [d.get("fallen") for d in days]
    ok = [v for v in vals if isinstance(v, (int, float))]
    return (round(sum(ok), 1) if len(ok) == len(vals) and vals else None), len(vals) - len(ok)


def rain_section(river: str, rows: list[dict]) -> str:
    if not rows:
        return (f'<section class="rv" id="rain"><h2>Rain</h2><p>No rain estimate for a listed place on the {e(river)} in this build. '
                'That is not a reading of no rain.</p></section>')
    days = rows[0]["days"]
    head = "".join(f'<th scope="col">{e(datetime.fromisoformat(d["date"]).strftime("%a %-d"))}</th>' for d in days)
    body = []
    for r in rows:
        tot, miss = _total(r["days"])
        cells = "".join(f'<td>{d["fallen"]:.1f}</td>' if isinstance(d.get("fallen"), (int, float)) else '<td class="pp-gap">no estimate</td>'
                        for d in r["days"])
        body.append(f'<tr><th scope="row"><a href="spot/{e(r["id"])}/">{e(r["name"])}</a><span>{km_said(r["km"])} down</span></th>{cells}'
                    f'<td><b>{f"{tot:.1f}" if tot is not None else "no total"}</b></td></tr>')
    catch = []
    for c in (r["catchment"] for r in rows if r["catchment"]):
        tot, _ = _total([d for d in c.get("days", []) if "ahead" not in d][-7:])
        if tot is not None:
            catch.append(f'above {e(str(c.get("gauge")))} {tot:.1f} mm ({plural(int(c.get("used") or 0), "square")})')
    csaid = (" Over the catchment above a gauge, the mean of the weather model's squares that the river level forecast reads, "
             f'the same 7 days: {"; ".join(catch)}.') if catch else ""
    fetched = max((r["fetched_at"] for r in rows if r["fetched_at"]), default=None)
    return (f'<section class="rv" id="rain"><h2>Rain</h2><p class="rl-note">Rain at each listed place over the last 7 whole days, in mm, '
            f'estimated by a weather model, not measured by a rain gauge. Fetched at {uk(fetched)}. A day with too few hours of '
            f'estimate is "no estimate", never 0.{csaid}</p>'
            f'<div class="pp-scroll"><table class="fa-t pp-rain"><caption>Estimated rain, mm a day</caption><thead><tr><th scope="col">Place</th>{head}'
            f'<th scope="col">7 days</th></tr></thead><tbody>{"".join(body)}</tbody></table></div></section>')


# --------------------------------------------------------------------------- group samples

def sample_points(stem, net, eidx, inp: Inputs, place_km) -> list[dict]:
    pts: dict[tuple, dict] = {}
    for s in inp.on(stem.name):
        for g in s.get("group_samples") or []:
            k = (g.get("group"), g.get("site"))
            pts.setdefault(k, {**g, "place": (s["id"], short_name(s.get("name"), stem.name))})
    for g in inp.unmatched.get(river_key(stem.name), []):
        pts.setdefault((g.get("group"), g.get("site")), {**g, "place": None})
    out = []
    for p in pts.values():
        g = inp.groups.get(p.get("group")) or {}
        p = {**p, "url": p.get("url") or g.get("url"), "licence": p.get("licence") or g.get("licence")}
        km = place_km(net, stem, p["lon"], p["lat"], eidx) if p.get("lat") is not None else None
        out.append({**p, "km": km})
    return sorted(out, key=lambda p: (p["km"] is None, p["km"] or 0, p.get("site") or ""))


def samples_section(river: str, pts: list[dict], notebook: str | None) -> str:
    nb = (f' <a href="{e(notebook)}">Open the community notebook</a> of a group that samples the {e(river)}: every result it '
          'published as a timeline, with the rain and river level around each date.') if notebook else ""
    if not pts:
        return (f'<section class="rv" id="samples"><h2>Samples by river groups</h2><p>SwimSignal holds no published river group '
                f'samples on the {e(river)}. Groups may sample here and publish elsewhere.{nb}</p></section>')
    items, groups = [], {}
    for p in pts:
        groups.setdefault(p.get("group"), p)
        where = f'{km_said(p["km"])} down' if p.get("km") is not None else "off the main river line"
        place = (f' Shown on <a href="spot/{e(p["place"][0])}/">{e(p["place"][1] or p["place"][0])}</a>.' if p.get("place") else "")
        ec = p.get("ecoli") or {}
        over = (f' E. coli over 900 per 100 ml in {ec["over"]} of {ec["n"]}.' if ec.get("n") else "")
        method = ""
        if p.get("method_kind"):
            method = (" Counted by the group with a field test kit, not by a laboratory." if p["method_kind"] == ["kit"]
                      else " Tested by a laboratory." if p["method_kind"] == ["lab"] else " Laboratory and field kit results.")
        items.append(f'<li><b>{e(p.get("site") or "Sampling point")}</b> <span class="pkm">{where}</span> '
                     f'<span class="pp-small">{e(p.get("group") or "")}: {plural(int(p.get("samples") or 0), "sampling occasion")}, '
                     + (f'{e(p.get("first") or "?")}.' if p.get("first") == p.get("last") else f'{e(p.get("first") or "?")} to {e(p.get("last") or "?")}.')
                     + f'{e(over)}{e(method)}{place}</span></li>')
    credits = " ".join(f'<a href="{e(g.get("url") or "")}">{e(n or "")}</a> ({e(g.get("licence") or "licence not given")}).'
                       for n, g in groups.items())
    FIRST = 8
    more = (f'<details class="more"><summary>The other {len(items) - FIRST} points</summary><ul class="ovs pp-sp">{"".join(items[FIRST:])}</ul></details>'
            if len(items) > FIRST else "")
    return (f'<section class="rv" id="samples"><h2>Samples by river groups</h2><p class="rl-note">Bacteria counts that river groups '
            f'have published for the {e(river)}: {plural(len(pts), "sampling point")}, top first. Past samples, not today\'s water. SwimSignal did '
            f'not take or check them, and they do not change the forecast.{nb}</p><ul class="ovs pp-sp">{"".join(items[:FIRST])}</ul>{more}'
            f'<p class="pp-small">From {credits}</p></section>')


# --------------------------------------------------------------------------- explore and sources

def explore_section(river: str, notebook: str | None) -> str:
    links = [(u, t, s) for u, t, s in EXPLORE.get(river, [])]
    if notebook:
        links.append((notebook, "Community notebook",
                      f"A group that samples the {river}: its published results as a timeline, with the rain and river level around each date, and notes you keep in this browser."))
    if not links:
        return ""
    return ('<section class="rv" id="explore"><h2>Explore</h2><ul class="pp-ex">'
            + "".join(f'<li><a href="{e(u)}"><b>{e(t)}</b></a> <span class="pp-small">{e(s)}</span></li>' for u, t, s in links)
            + '</ul></section>')


def sources_section(river: str, now: datetime, gs: list[dict], rain: list[dict], pts: list[dict], n_places: int) -> str:
    rows = [("Storm overflow spills", "The water companies' live feeds, via the National Storm Overflow Hub",
             f"Read at the update, {uk(now.isoformat())}. An overflow with no current reading is counted apart, never as quiet."),
            ("Sewage spill risk", "SwimSignal's forecast", f"Issued {uk(now.isoformat())}. A forecast, not a water test." if n_places else
             "No listed place on this river: the stretches' forecast only.")]
    if gs:
        times = sorted(g["rs"].get("observed_at") for g in gs if g["rs"].get("observed_at"))
        src = sorted({"Environment Agency real-time data API (Beta), Open Government Licence v3.0" if g["source"] == "EA"
                      else "SEPA water level data, Open Government Licence v3.0" for g in gs})
        rows.append(("River levels", "; ".join(src),
                     f"{len(gs)} gauge{'s' if len(gs) != 1 else ''}; latest readings from {uk(times[0])} to {uk(times[-1])}." if times else "No reading times."))
    else:
        rows.append(("River levels", "None on this page", "No gauge a listed place reads is on this river."))
    if rain:
        f = max((r["fetched_at"] for r in rain if r["fetched_at"]), default=None)
        rows.append(("Rain", "Open-Meteo (CC BY 4.0), from the Met Office's model (Crown copyright, CC BY-SA 4.0); an estimate, not a gauge",
                     f"Fetched at {uk(f)}."))
    else:
        rows.append(("Rain", "None on this page", "No rain estimate for a listed place on this river in this build."))
    if pts:
        groups = sorted({f'{p.get("group")} ({p.get("licence") or "licence not given"})' for p in pts})
        first = min((p.get("first") for p in pts if p.get("first")), default="?")
        last = max((p.get("last") for p in pts if p.get("last")), default="?")
        rows.append(("Samples by river groups", "; ".join(groups), f"Samples dated {first} to {last}. The latest may be years old."))
    else:
        rows.append(("Samples by river groups", "None held", "No published group samples on this river in SwimSignal's files."))
    rows.append(("River network", "OS Open Rivers, contains OS data © Crown copyright and database right", "As the build loaded it."))
    body = "".join(f'<tr><th scope="row">{e(a)}</th><td>{e(b)}</td><td>{e(c)}</td></tr>' for a, b, c in rows)
    return (f'<section class="rv" id="sources"><h2>Sources and times</h2><div class="pp-scroll"><table class="fa-t pp-srcs">'
            f'<caption>What this page about the {e(river)} is made from</caption><thead><tr><th scope="col">What</th>'
            f'<th scope="col">From</th><th scope="col">When</th></tr></thead><tbody>{body}</tbody></table></div>'
            '<p class="pp-small">Times are UK time. "None" means SwimSignal has no such data for this river, not that there is '
            'none or that it was zero. See <a href="terms.html#data">Data sources and credits</a>.</p></section>')


def notebook_href(river: str, inp: Inputs) -> str | None:
    k = river_key(river)
    href = inp.notebook.get(k) if k else None
    return href if isinstance(href, str) and href.startswith("notebook/") else None


def sections(stem, net, eidx, inp: Inputs | None, now, place_km, n_places: int = 0) -> tuple[str, str]:
    """The passport's HTML in two parts: (after the places: levels, rain and samples; at the foot: explore and
    sources). ("", "") without inputs."""
    if inp is None:
        return "", ""
    now_dt = now.to_pydatetime() if hasattr(now, "to_pydatetime") else now
    now_dt = now_dt.astimezone(UTC)
    gs = gauges(stem, net, eidx, inp, now_dt, place_km)
    rain = rain_rows(stem, net, eidx, inp, place_km)
    pts = sample_points(stem, net, eidx, inp, place_km)
    nb = notebook_href(stem.name, inp)
    body = gauges_section(stem.name, gs, now_dt) + rain_section(stem.name, rain) + samples_section(stem.name, pts, nb)
    foot = explore_section(stem.name, nb) + sources_section(stem.name, now_dt, gs, rain, pts, n_places)
    return body, foot


def summary(stem, net, eidx, inp: Inputs | None, now, place_km) -> dict:
    """For the build's index row: how many gauges, rain places and sampling points the page has."""
    if inp is None:
        return {}
    now_dt = (now.to_pydatetime() if hasattr(now, "to_pydatetime") else now).astimezone(UTC)
    return {"gauges": len(gauges(stem, net, eidx, inp, now_dt, place_km)),
            "rain_places": len(rain_rows(stem, net, eidx, inp, place_km)),
            "sample_points": len(sample_points(stem, net, eidx, inp, place_km))}


CSS = """
/* The passport (river_passport.py): gauges, rain, group samples, explore, sources. Brand ink and the river colour only:
   a measurement takes no level colour. */
.pp-gs { list-style:none; padding:0; margin:8px 0 0; display:grid; gap:12px; }
@media (min-width: 900px) { .pp-gs { grid-template-columns:repeat(2, minmax(0, 1fr)); } }
.pp-g { padding:14px 16px; background:var(--card); border:1px solid var(--line); border-radius:18px; min-width:0; }
.pp-gh { display:flex; flex-wrap:wrap; gap:4px 10px; align-items:baseline; }
.pp-src { font-size:var(--fs-note); color:var(--muted); margin-left:auto; }
.pp-now { margin:6px 0 4px; }
.pp-small { font-size:var(--fs-note); color:var(--muted); margin:4px 0 0; }
.pp-spark { width:100%; height:44px; display:block; margin:6px 0 2px; }
.pp-band { fill:var(--river); opacity:.45; } .pp-line { fill:none; stroke:var(--brand); stroke-width:1.6; vector-effect:non-scaling-stroke; }
.pp-dot { fill:var(--brand); } .pp-peak { fill:var(--card); stroke:var(--ink); stroke-width:1.5; vector-effect:non-scaling-stroke; }
.pp-scroll { overflow-x:auto; } .pp-rain td, .pp-rain th { white-space:nowrap; font-variant-numeric:tabular-nums; }
.pp-gap { color:var(--muted); font-style:italic; }
.pp-ex { list-style:none; padding:0; margin:8px 0 0; } .pp-ex li { padding:8px 0; border-top:1px solid var(--line); }
.pp-ex a { display:inline-block; min-height:24px; }
.pp-srcs td, .pp-srcs th { font-size:0.8125rem; }
"""
