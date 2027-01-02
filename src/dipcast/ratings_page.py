"""This year's bathing water ratings in England and Wales against last year's (ratings.html): how many waters hold
each rating, every water rated Poor, and every water whose rating changed, each linked to its own page.

The ratings are the official bodies' own: the Environment Agency's and Natural Resources Wales's yearly
classification, read from the committed copies the directories use (data/raw/coastal_catalogue.json and
coastal_rating_history.json, wales_bathing_waters.json and wales_rating_history.json,
bathing_water_classifications.json). The page adds no level, no colour and no verdict of SwimSignal's own. Scotland,
the Republic of Ireland and Northern Ireland are not on it: no rating history for them is held here.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

TEMPLATE = Path(__file__).parent / "site" / "ratings.html"
ORDER = ("Excellent", "Good", "Sufficient", "Poor")
GROUPS = (("england_coast", "England, coast and estuary"), ("england_inland", "England, lakes and rivers"),
          ("wales", "Wales"))


def _row(group: str, name: str, href: str | None, history: list) -> dict | None:
    """One water: its rating in the newest year held and in the year before (None when it had none)."""
    rows = sorted(([int(y), str(v).title()] for y, v in history or [] if str(v).title() in ORDER), reverse=True)
    if not rows:
        return None
    year, now = rows[0]
    before = next((v for y, v in rows if y == year - 1), None)
    return {"group": group, "name": name, "href": href, "year": year, "now": now, "before": before}


def rows(coastal: dict | None, wales: dict | None, spots: list[dict] | None, water_ids: set[str] | None = None,
         spot_ids: set[str] | None = None) -> list[dict]:
    """Every rated water in the three groups. coastal and wales: the directories' snapshots, each site with `rating`
    and `rating_history`; spots: the forecast's results, an inland bathing water carrying `classification` with its
    `history`. A water links to its own page when one was written (water_ids, spot_ids)."""
    out = []
    for group, snap in (("england_coast", coastal), ("wales", wales)):
        for s in (snap or {}).get("sites") or []:
            href = f'water/{s["id"]}/' if water_ids is None or s["id"] in water_ids else None
            out.append(_row(group, s["name"], href, s.get("rating_history")))
    for r in spots or []:
        c = r.get("classification") or {}
        if c.get("history"):
            href = f'spot/{r["id"]}/' if spot_ids is None or r["id"] in spot_ids else None
            out.append(_row("england_inland", r.get("name") or r["id"], href, c["history"]))
    out = [x for x in out if x]
    year = max((x["year"] for x in out), default=None)
    return sorted((x for x in out if x["year"] == year), key=lambda x: x["name"].casefold())


def years(coastal: dict | None, wales: dict | None, spots: list[dict] | None) -> dict:
    """How many waters held each rating in each year held, for England (coast, estuary and inland together) and for
    Wales: {"England": {2026: {"Excellent": 302, ...}, ...}, "Wales": {...}}. A year with no rating has no entry, nor
    one where under half as many waters were rated as in the newest year."""
    out: dict = {"England": {}, "Wales": {}}
    def add(nation: str, history) -> None:
        for y, v in history or []:
            v = str(v).title()
            if v in ORDER:
                year = out[nation].setdefault(int(y), dict.fromkeys(ORDER, 0))
                year[v] += 1
    for nation, snap in (("England", coastal), ("Wales", wales)):
        for s in (snap or {}).get("sites") or []:
            add(nation, s.get("rating_history"))
    for r in spots or []:
        add("England", (r.get("classification") or {}).get("history"))
    # A year counts only when at least half as many waters hold a rating as in the newest year: a few inland waters'
    # histories run back past the coastal copies' first year, and nine waters are not a nation's year.
    for nation, by in out.items():
        newest = sum(by[max(by)].values()) if by else 0
        out[nation] = {y: c for y, c in by.items() if 2 * sum(c.values()) >= newest}
    return {k: v for k, v in out.items() if len(v) > 2}


def _years(by_year: dict) -> list[str]:
    """The section "Since <first year>": one table a nation, newest year first."""
    if not by_year:
        return []
    first = min(min(v) for v in by_year.values())
    out = [f"<h2>Each year since {first}</h2>",
           '<p class="small">How many waters held each rating, with the share rated Poor. The list of designated '
           "waters grows and shrinks, so compare the shares, not the counts. Only waters designated today are "
           "counted: one taken off the list since is missing from its earlier years."
           + (" England has no 2020 row: no ratings were made that year, when the pandemic cut sampling short."
              if "England" in by_year and 2020 not in by_year["England"] and first < 2020 else "") + "</p>"]
    for nation, rows_ in by_year.items():
        out.append(f'<div class="tw" tabindex="0" role="region" aria-label="{nation}, ratings each year, scrolls sideways"><table><thead><tr><th scope="col">{nation}</th><th scope="col">Rated</th>'
                   + "".join(f'<th scope="col">{v}</th>' for v in ORDER) + '<th scope="col">Poor, share</th></tr></thead><tbody>')
        for y in sorted(rows_, reverse=True):
            c = rows_[y]
            n = sum(c.values())
            out.append(f'<tr><th scope="row">{y}</th><td>{n}</td>' + "".join(f"<td>{c[v]}</td>" for v in ORDER)
                       + f'<td>{100 * c["Poor"] / n:.1f}%</td></tr>')
        out.append("</tbody></table></div>")
    return out


def _name(x: dict) -> str:
    return f'<a href="{escape(x["href"], quote=True)}">{escape(x["name"])}</a>' if x["href"] else escape(x["name"])


def _list(items: list[dict], said) -> str:
    return '<ul class="rt">' + "".join(f"<li>{_name(x)}{said(x)}</li>" for x in items) + "</ul>"


def _by_group(items: list[dict], said) -> list[str]:
    out = []
    for key, label in GROUPS:
        part = [x for x in items if x["group"] == key]
        if part:
            out += [f"<h3>{escape(label)} ({len(part)})</h3>", _list(part, said)]
    return out


def body(all_rows: list[dict], by_year: dict | None = None) -> str:
    """The page's <main>. Empty when no rating is held: the build then writes no page. by_year: years()'s counts,
    drawn as the last section before the sources; left out when not given."""
    if not all_rows:
        return ""
    year = all_rows[0]["year"]
    rank = {v: i for i, v in enumerate(ORDER)}
    poor = [x for x in all_rows if x["now"] == "Poor"]
    down = [x for x in all_rows if x["before"] and rank[x["now"]] > rank[x["before"]]]
    up = [x for x in all_rows if x["before"] and rank[x["now"]] < rank[x["before"]]]
    first = [x for x in all_rows if not x["before"]]
    table = ['<div class="tw" tabindex="0" role="region" aria-label="Rated waters, scrolls sideways"><table><thead><tr><th scope="col">Rated waters</th>'
             + "".join(f'<th scope="col">{v}</th>' for v in ORDER) + "</tr></thead><tbody>"]
    for key, label in GROUPS:
        part = [x for x in all_rows if x["group"] == key]
        if part:
            cells = "".join(f'<td>{sum(x["now"] == v for x in part)} <span class="was">({sum(x["before"] == v for x in part)})</span></td>'
                            for v in ORDER)
            table.append(f'<tr><th scope="row">{escape(label)}: {len(part)}</th>{cells}</tr>')
    table.append("</tbody></table></div>")
    def was(x: dict) -> str:
        if not x["before"]:
            return f", no rating in {year - 1}"
        return f", also Poor in {year - 1}" if x["before"] == "Poor" else f', {x["before"]} in {year - 1}'
    out = [f"<h1>Bathing water ratings, {year}: what changed</h1>",
           f'<p class="lead">The Environment Agency and Natural Resources Wales rate each designated bathing water once a '
           f"year, from its samples of up to four seasons. {len(all_rows)} waters in England and Wales have a {year} "
           f"rating. {len(poor)} are rated Poor, {len(down)} were rated lower than in {year - 1} and {len(up)} higher.</p>",
           "<p>A rating describes past seasons. It is not a forecast and not a test of today's water. Where a water "
           "is rated Poor, advice against bathing applies while it stays Poor, from 15 May to 30 September in England "
           "and from 1 May to 30 September in Wales, and should be shown on signs at the water. Each name below opens that "
           "water's page, with its samples and the official body's own page.</p>",
           # Exhibit 10 holds every beach's samples split by rain (docs/DESIGN.md, 11 December 2026).
           '<p>For a beach, how often its past samples were over 500 E. coli after rain, and after dry days: '
           '<a href="lab/beach-rain/">Rain at the beach</a>, in the Research Lab.</p>',
           f'<h2>How many hold each rating</h2><p class="small">{year}, with {year - 1} in brackets. A water with '
           f"no rating in {year - 1} is counted only in {year}.</p>", *table,
           f"<h2>Rated Poor in {year} ({len(poor)})</h2>", *_by_group(poor, was),
           f"<h2>Rated lower than in {year - 1} ({len(down)})</h2>",
           *_by_group(down, lambda x: f': {x["before"]} to {x["now"]}'),
           f"<h2>Rated higher than in {year - 1} ({len(up)})</h2>",
           *_by_group(up, lambda x: f': {x["before"]} to {x["now"]}')]
    if first:
        out += [f"<h2>No rating in {year - 1} ({len(first)})</h2>",
                '<p class="small">Mostly waters designated too recently to have had one.</p>',
                *_by_group(first, lambda x: f': {x["now"]}')]
    out += _years(by_year or {})
    out += ["<h2>Sources</h2>",
            '<p class="small">Contains Environment Agency data, © Environment Agency copyright and/or database right, '
            "and Natural Resources Wales information © Natural Resources Wales and Database Right, Open Government "
            'Licence v3.0. The ratings are theirs; the counts and the comparison with the year before are '
            "SwimSignal's. Scotland, the Republic of Ireland and Northern Ireland rate their waters too: "
            '<a href="coverage.html">their official services</a> give each rating, and each water has its own page here.</p>']
    return "\n".join(out)


def description(all_rows: list[dict]) -> str:
    year = all_rows[0]["year"]
    return (f"The {year} bathing water ratings for England and Wales: every water rated Poor, and every water rated "
            f"higher or lower than in {year - 1}, each linked to its samples and official page.")
