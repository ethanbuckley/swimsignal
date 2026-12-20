"""The community water-health notebook: notebook/<group>/ for each river group whose results SwimSignal republishes
(data/group-samples/, under each group's open licence), and notebook/index.html listing them (docs/NOTEBOOK-2026-12.md;
docs/DESIGN.md, "Community notebook").

Each group's page is a timeline of its published results, by sampling day: the points, the counts as published
(with "<" and ">"), how they were tested and by whom, a link to the group's own record, and around each day the river
level and rain from one EA gauge of each (data/group-samples/context/, fetched once by scripts/notebook/context.py).
The rain and level are split by notebook_windows: "before" ends by the start of the sampling day in UK time, since no
group gives a time of day; "around" holds the whole sampling day, may include rain after the sample, and says so.
What the data does not say is said: no time of day, no lab named, a day with no gauge value, days the EA has not
published yet. Nothing here is a judgement of the water, and nothing is compared with a threshold.

Notes are local-first (notebook.js): kept in this browser only, never sent, with export and import as a JSON file.
The page says so, and says sharing with a group is not built.

From files the build has already written or holds: data/research/group-samples.json (which points show on a place's
page), data/spots-lite.json (place names), the group files and their context. No request.
"""

from __future__ import annotations

import html
import shutil
import json
from collections import defaultdict
from datetime import date, datetime, time
from pathlib import Path

from dipcast import group_samples as gs
from dipcast import notebook_windows as nw

FOLDER = "notebook"
CONTEXT = gs.FOLDER / "context"
SCRIPT = Path(__file__).resolve().parent / "site" / "notebook.js"
e = html.escape


def uk_day(d: date) -> str:
    return f"{d:%A} {d.day} {d:%B %Y}"


def short_day(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{d:%a} {d.day} {d:%b %Y}"


def count(c: list | None) -> str:
    if not c:
        return '<span class="nb-none">not tested</span>'
    v, q = c[0], c[1]
    return f"{e(q or '')}{v:,.0f}"


def read_context(slug: str, folder: Path = CONTEXT) -> dict | None:
    try:
        return json.loads((folder / f"{slug}.json").read_text())
    except (OSError, ValueError):
        return None


def rank(days: dict[str, float], v: float) -> int:
    """The share of the fetched days with a value below v, in whole per cent (a description of the period shown)."""
    vals = list(days.values())
    return round(100 * sum(x < v for x in vals) / len(vals)) if vals else 0


def context_line(ctx: dict | None, d: date) -> str:
    if not ctx:
        return '<p class="nb-ctx">No river level or rain fetched for this group.</p>'
    t = datetime.combine(d, time(12), nw.UK)   # any time that day: with no time of day, the windows use the day's start
    lv, rn = ctx.get("level") or {}, ctx.get("rain") or {}
    L = nw.level(lv.get("days", {}), t, False, lv.get("last"))
    R = nw.rain(rn.get("days", {}), t, False, rn.get("last"))

    def why(w: dict) -> str:
        return "not published by the EA yet" if w.get("not_published") else "no value from the EA"

    b, a = L["before"], L["around"]
    lvl = (f"{b['m']:.2f} m highest in the water day to {gmt(b['to'])}" if b["m"] is not None else f"{why(b)} for the water day to {gmt(b['to'])}")
    lvl_a = (f"{a['m']:.2f} m highest from {gmt(a['from'])} to {gmt(a['to'])}, higher than {rank(lv['days'], a['m'])}% of the daily highs from {short_day(min(lv['days']))} to {short_day(max(lv['days']))}"
             if a["m"] is not None else f"{why(a)} from {gmt(a['from'])} to {gmt(a['to'])}")
    rb, ra = R["before"], R["around"]
    rain_b = f"{rb['mm']:.1f} mm" if rb["mm"] is not None else why(rb)
    rain_a = f"{ra['mm']:.1f} mm" if ra["mm"] is not None else why(ra)
    return (f'<dl class="nb-ctx"><dt>Before the sampling day</dt><dd>Rain at {e(rn.get("station", ""))}: {rain_b} in the 48 hours '
            f'from {gmt(rb["from"])} to {gmt(rb["to"])}. {e(lv.get("river", "River"))} at {e(lv.get("station", ""))}: {lvl}.</dd>'
            f'<dt>Around the sampling day <span>(may include rain and river after the sample)</span></dt><dd>Rain: {rain_a} from '
            f'{gmt(ra["from"])} to {gmt(ra["to"])}. River: {lvl_a}.</dd></dl>')


def gmt(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{iso[11:16]} GMT {d:%a} {d.day} {d:%b}"


def group_data(rows: list[dict], matched: list[dict], names: dict[str, str]) -> dict:
    """{group: {meta, points, days}} from the group rows: days maps a UK date to [(point, occasion)]."""
    place = {(m["group"], m["site"]): m["spot_id"] for m in matched}
    out: dict[str, dict] = {}
    for s in gs.sites(rows):
        g = out.setdefault(s["group"], {"group": s["group"], "slug": gs.slug(s["group"]), "rows": [], "points": [], "days": defaultdict(list)})
        r0 = s["rows"][0]
        g.update(url=r0["group_url"], licence=r0["licence"], licence_name=gs.LICENCE_NAMES[r0["licence"]],
                 credit=r0["attribution"] or r0["group"])
        sid = place.get((s["group"], s["site_name"]))
        occ = gs.occasions(s["rows"])
        pt = {"site": s["site_name"], "river": s["river"], "lat": s["lat"], "lon": s["lon"], "samples": len(occ),
              "first": occ[-1]["t"][:10], "last": occ[0]["t"][:10], "place": (sid, names.get(sid, sid)) if sid else None,
              "links": sorted({r["link"] for r in s["rows"] if r["link"]}),
              "how": sorted({(r["method_kind"], r["method"], r["lab"]) for r in s["rows"]})}
        g["points"].append(pt)
        g["rows"] += s["rows"]
        for o in occ:
            link = pt["links"][0] if len(pt["links"]) == 1 else ""
            g["days"][o["t"][:10]].append((pt, o, link))
    return out


def missing_said(g: dict, ctx: dict | None) -> list[str]:
    rows = g["rows"]
    out = []
    n_time = sum(not r["time_known"] for r in rows)
    if n_time:
        out.append(f"{n_time:,} of {len(rows):,} results give a date but no time of day. So the rain and river level shown as "
                   "before a sampling day end at 09:00 GMT the day before: the last EA water day that certainly ended before the sample.")
    n_lab = sum(not r["lab"] for r in rows)
    if n_lab:
        out.append(f"{n_lab:,} results name no laboratory" + (" (tested with a field kit)." if all(r["method_kind"] == "kit" for r in rows if not r["lab"]) else "."))
    n_river = sum(1 for p in g["points"] if not p["river"])
    if n_river:
        out.append(f"{n_river} of {len(g['points'])} points name no river.")
    n_ent = sum(1 for d in g["days"].values() for _, o, _ in d if not o.get("enterococci"))
    if n_ent:
        out.append(f"{n_ent:,} sampling occasions have no enterococci result.")
    if ctx:
        for k, word in (("level", "river level"), ("rain", "rain")):
            s = ctx.get(k) or {}
            if s.get("last") and s["last"] < ctx.get("to", ""):
                out.append(f"The EA has published checked {word} data at {s.get('station')} to {s['last']} only.")
    return out


def method_words(how: list[tuple]) -> str:
    out = []
    for kind, method, lab in how:
        w = "laboratory" if kind == "lab" else "field kit"
        out.append(f"{w}{': ' + method if method else ''}{' (' + lab + ')' if lab else ''}")
    s = "; ".join(out)
    return s[:1].upper() + s[1:]


CSS = """
.nb-facts { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:8px 16px; margin:12px 0 0; }
.nb-facts div { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:10px 12px; }
.nb-facts b { display:block; font-size:var(--fs-head); font-variant-numeric:tabular-nums; }
.nb-facts span { font-size:var(--fs-meta); color:var(--muted); }
.nb-day { border-top:1px solid var(--line); padding:12px 0; }
.nb-day h4 { margin:0; font-size:var(--fs-body); }
.nb-ctx { margin:6px 0 0; font-size:var(--fs-meta); color:var(--ink); max-width:720px; }
.nb-ctx dt { font-weight:600; margin-top:4px; } .nb-ctx dt span { font-weight:400; color:var(--muted); } .nb-ctx dd { margin:0; }
.nb-scroll { overflow-x:auto; }
.nb-t { border-collapse:collapse; margin-top:8px; font-size:var(--fs-meta); font-variant-numeric:tabular-nums; min-width:100%; }
.nb-t th, .nb-t td { text-align:left; padding:4px 8px 4px 0; border:0; border-top:1px solid var(--line); vertical-align:top; }
.nb-t tbody th { font-weight:500; }
.nb-t td.n { text-align:right; white-space:nowrap; }
.nb-none { color:var(--muted); }
.nb-year > summary { cursor:pointer; font-weight:700; font-size:var(--fs-head); padding:10px 0; color:var(--brand); }
.nb-miss li { margin:4px 0; }
.nb-mine { margin:8px 0 0; padding:8px 12px; border-left:3px solid var(--brand); background:var(--card); font-size:var(--fs-note); }
.nb-notes form { display:grid; gap:8px; max-width:560px; margin-top:8px; }
.nb-notes label { font-weight:600; font-size:var(--fs-meta); }
.nb-notes input, .nb-notes select, .nb-notes textarea { font:inherit; font-size:var(--fs-note); padding:8px; border:1px solid var(--line); border-radius:8px; width:100%; box-sizing:border-box; }
.nb-notes .row { display:flex; flex-wrap:wrap; gap:8px; }
.nb-notes button, .nb-notes .btn { line-height:1.2; white-space:nowrap; display:inline-block; font:inherit; font-size:var(--fs-note); padding:8px 14px; border-radius:999px; border:1px solid var(--line); background:var(--card); color:var(--brand); cursor:pointer; }
.nb-warn { font-size:var(--fs-note); max-width:640px; }
"""


def head(title: str, desc: str, base: str) -> str:
    return (f'<!doctype html>\n<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<base href="{base}"><title>{e(title)} · SwimSignal</title><meta name="description" content="{e(desc)}">'
            '<link rel="icon" href="icons/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="page.css">'
            f'<link rel="preload" href="fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin><style>{CSS}</style></head>')


def top(brand: str) -> str:
    return (f'<body class="wide"><header class="top"><a class="brand" href="./">{brand}SwimSignal</a><nav aria-label="Site">'
            '<a href="index.html?map=1">Map</a><a href="plan/">Plan a swim</a><a href="saved/">Saved places</a><a href="about.html">About</a></nav></header>')


def result_row(p: dict, o: dict, link: str, src: bool) -> str:
    place = f' · <a href="spot/{e(p["place"][0])}/">{e(p["place"][1])}</a>' if p["place"] else ""
    cell = (f'<td><a href="{e(link)}">record</a></td>' if link else '<td><span class="nb-none">no link</span></td>') if src else ""
    return (f'<tr><th scope="row">{e(p["site"])}{place}</th><td class="n">{count(o.get("ecoli"))}</td>'
            f'<td class="n">{count(o.get("enterococci"))}</td>{cell}</tr>')


def group_page(g: dict, ctx: dict | None, brand: str, foot: str) -> str:
    days = sorted(g["days"], reverse=True)
    n_res = len(g["rows"])
    first, last = min(days), max(days)
    years: dict[str, list[str]] = defaultdict(list)
    for d in days:
        years[d[:4]].append(d)
    tl = []
    for i, (y, ds) in enumerate(sorted(years.items(), reverse=True)):
        items = []
        for d in ds:
            rows = sorted(g["days"][d], key=lambda x: x[0]["site"])
            src = any(p["links"] for p in g["points"])
            body = "".join(result_row(p, o, link, src) for p, o, link in rows)
            dd = date.fromisoformat(d)
            items.append(f'<div class="nb-day" data-nb-day="{d}"><h4>{e(uk_day(dd))}</h4>{context_line(ctx, dd)}'
                         f'<div class="nb-scroll"><table class="nb-t"><thead><tr><th scope="col">Point</th><th scope="col">E. coli</th>'
                         f'<th scope="col">Enterococci</th>{"<th scope=\"col\">Source</th>" if src else ""}</tr></thead><tbody>{body}</tbody></table></div></div>')
        tl.append(f'<details class="nb-year"{" open" if i == 0 else ""}><summary>{y}: {len(ds)} sampling day{"s" if len(ds) != 1 else ""}</summary>{"".join(items)}</details>')
    pts = "".join(
        f'<tr><th scope="row">{e(p["site"])}</th><td>{e(p["river"]) or "<span class=nb-none>not given</span>"}</td>'
        f'<td class="n">{p["samples"]}</td><td>{e(short_day(p["first"]))} to {e(short_day(p["last"]))}</td>'
        f'<td>{("<a href=\"spot/" + e(p["place"][0]) + "/\">" + e(p["place"][1]) + "</a>") if p["place"] else "<span class=nb-none>none within 1 km</span>"}</td></tr>'
        for p in sorted(g["points"], key=lambda p: p["site"]))
    hows = sorted({h for p in g["points"] for h in p["how"]})
    miss = "".join(f"<li>{e(m)}</li>" for m in missing_said(g, ctx))
    ctx_src = ""
    if ctx:
        lv, rn = ctx.get("level") or {}, ctx.get("rain") or {}
        ctx_src = (f'<p class="small">River level: daily highest at {e(lv.get("station", ""))} ({e(lv.get("river", ""))}); rain: daily totals at '
                   f'{e(rn.get("station", ""))}. {e(lv.get("why", ""))} {e(rn.get("why", ""))} One gauge each for every point, not a reading at the point. '
                   f'EA water days run 09:00 to 09:00 GMT. {e(ctx.get("credit", ""))}, <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">'
                   f'Open Government Licence v3</a>; quality-checked data, fetched {e(ctx.get("fetched_at", "")[:10])}.</p>')
    title = f"{g['group']}: community notebook"
    desc = f"Every published result from {g['group']}, by sampling day, with the river level and rain around each day."
    return f"""{head(title, desc, "../../")}
{top(brand)}
<main class="doc wide" data-nb="{e(g['slug'])}">
<div class="opening"><div><h1>{e(g['group'])}</h1>
<p class="dateline">Community notebook · {n_res:,} published results · {e(short_day(first))} to {e(short_day(last))}</p>
<p>Every result {e(g['group'])} has published, by sampling day, with the river level and rain from one Environment Agency gauge of each around that day. Past samples, not today's water. SwimSignal did not take or check them, and they do not change the forecast.</p>
</div></div>
<div class="nb-facts"><div><b>{len(g['points'])}</b><span>sampling points</span></div><div><b>{len(days)}</b><span>sampling days</span></div><div><b>{n_res:,}</b><span>results</span></div><div><b>{e(g['licence_name'])}</b><span>licence</span></div></div>
<section class="rv"><h2>How the samples were tested</h2><p>{e(method_words(hows))}. Counts are as the group published them, per 100 ml, with "&lt;" (below) and "&gt;" (above) kept.</p>
<p>Data: <a href="{e(g['url'])}">{e(g['credit'])}</a>.</p></section>
<section class="rv"><h2>What this data does not say</h2><ul class="nb-miss">{miss}</ul></section>
<section class="rv nb-notes" id="notes"><h2>Your notes</h2>
<p class="nb-warn"><b>Kept only in this browser on this device.</b> Your notes are not sent to SwimSignal, not shared with {e(g['group'])} or anyone else, and not backed up: clearing this browser's data deletes them. Export a file to keep a copy or to pass it on yourself.</p>
<noscript><p>Notes need JavaScript. The timeline below works without it.</p></noscript>
<div data-nb-notes hidden><form data-nb-form><label for="nb-day">Day</label><input id="nb-day" name="day" type="date" required min="1990-01-01" max="2100-12-31">
<label for="nb-text">Note</label><textarea id="nb-text" name="text" rows="3" maxlength="2000" required placeholder="What you saw, a field reading, who sampled"></textarea>
<div class="row"><button type="submit">Add note</button></div></form>
<div class="row"><button type="button" data-nb-export>Export notes (JSON)</button><label class="btn" for="nb-import">Import notes</label><input id="nb-import" type="file" accept="application/json,.json" data-nb-import hidden></div>
<p class="small" data-nb-said role="status"></p><ul data-nb-list></ul></div>
<p class="small">Sharing notes with a group is not built. It would need sign-in, the group's agreement and moderation, a place to store notes that someone runs and pays for, and a privacy notice; none exists yet.</p></section>
<section class="rv"><h2>Timeline</h2>{"".join(tl)}</section>
<section class="rv"><h2>Sampling points</h2><div class="nb-scroll"><table class="nb-t"><thead><tr><th scope="col">Point</th><th scope="col">River</th><th scope="col">Days</th><th scope="col">Dates</th><th scope="col">Shown on</th></tr></thead><tbody>{pts}</tbody></table></div></section>
{ctx_src}
</main>
{foot}
<script src="notebook.js"></script>
</body></html>
"""


def index_page(groups: list[dict], brand: str, foot: str) -> str:
    li = "".join(f'<li><a href="notebook/{e(g["slug"])}/">{e(g["group"])}</a>: {len(g["rows"]):,} results at {len(g["points"])} points, '
                 f'{e(short_day(min(g["days"])))} to {e(short_day(max(g["days"])))}</li>' for g in groups)
    return f"""{head("Community notebooks", "River groups' published water samples, by sampling day, with the river level and rain around each.", "../")}
{top(brand)}
<main class="doc wide"><div class="opening"><div><h1>Community notebooks</h1>
<p>River groups' published results, one timeline each, with the river level and rain around each sampling day and room for your own notes, kept in your browser. Only groups whose licence allows republishing are here.</p></div></div>
<section class="rv"><ul>{li}</ul></section></main>
{foot}
</body></html>
"""


def write(site: Path, brand: str, foot: str, rows: list[dict] | None = None, context: Path = CONTEXT, wrap=None) -> dict:
    """notebook/<slug>/index.html for each group, notebook/index.html, notebook/index.json ({groups, rivers}: river
    key to the group page, for the river pages' link) and notebook.js. Returns the build's health entry."""
    rows = rows if rows is not None else gs.load()[0]
    try:
        doc = json.loads((site / "data" / "research" / "group-samples.json").read_text())
        matched = doc.get("matched", [])
    except (OSError, ValueError):
        matched = []
    try:
        spots = json.loads((site / "data" / "spots-lite.json").read_text()).get("spots", [])
    except (OSError, ValueError):
        spots = []
    names = {s["id"]: s.get("name", s["id"]) for s in spots}
    rivers_of = {s["id"]: s.get("river") for s in spots}
    groups = sorted(group_data(rows, matched, names).values(), key=lambda g: g["group"])
    out = site / FOLDER
    shutil.rmtree(out, ignore_errors=True)   # a group taken out loses its page
    out.mkdir(parents=True)
    index = {"schema": "swimsignal.notebook-index", "version": "1.0", "groups": [], "rivers": {}}
    for g in groups:
        ctx = read_context(g["slug"], context)
        (out / g["slug"]).mkdir(exist_ok=True)
        page = group_page(g, ctx, brand, foot)
        (out / g["slug"] / "index.html").write_text(wrap(page, f"{FOLDER}/{g['slug']}/") if wrap else page)
        rivs = sorted({gs.river_key(p["river"]) for p in g["points"] if p["river"]}
                      | {gs.river_key(rivers_of.get(p["place"][0])) for p in g["points"] if p["place"] and rivers_of.get(p["place"][0])})
        href = f"{FOLDER}/{g['slug']}/"
        index["groups"].append({"slug": g["slug"], "group": g["group"], "href": href, "rivers": rivs,
                                "results": len(g["rows"]), "context": bool(ctx)})
        for r in rivs:
            index["rivers"].setdefault(r, href)
    page = index_page(groups, brand, foot)
    (out / "index.html").write_text(wrap(page, f"{FOLDER}/") if wrap else page)
    (out / "index.json").write_text(json.dumps(index, separators=(",", ":")))
    (site / "notebook.js").write_text(SCRIPT.read_text())
    return {"notebook_groups": len(groups), "notebook_rivers": len(index["rivers"])}
