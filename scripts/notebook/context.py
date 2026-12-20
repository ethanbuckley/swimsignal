"""Fetch the river level and rain around each group's sampling dates, once, for the community notebook
(src/dipcast/notebook.py; docs/NOTEBOOK-2026-12.md). Writes data/group-samples/context/<group slug>.json.

From the Environment Agency's Hydrology API (environment.data.gov.uk/hydrology, Open Government Licence v3): the
quality-checked ("qualified") daily maximum level at one gauge on the group's river, and the daily rain total at one
rain gauge in its catchment, from three days before the group's first sample to its last. One request per series, so
a group costs two requests. The gauges are chosen by hand below, with the reason, and never per sampling point: each
date shows the same two gauges, which is the context of the river that day, not a reading at the point.

The EA's daily values are on 09:00-to-09:00 GMT water days, with GMT timestamps all year (src/dipcast/
notebook_windows.py says how this was checked). Each value is kept under the water day its timestamp falls in
(notebook_windows.label_of), never under the API's "date" field: a daily maximum level is timestamped at the moment of
the maximum, so two can share a date. Which water days count as before a sample is notebook_windows' rule, not this
file's.

Quality-checked data is published months after it is measured, so the latest dates have none yet: the file says the
last date each series has, and the page says "not published yet" after it rather than "none".

    PYTHONPATH=src python scripts/notebook/context.py [group slug ...]
"""

from __future__ import annotations

import json
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from dipcast import group_samples as gs
from dipcast import notebook_windows as nw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "group-samples" / "context"
API = "https://environment.data.gov.uk/hydrology/id/measures/"
SCHEMA, VERSION = "swimsignal.notebook-context", "1.0"

# One level gauge and one rain gauge per group. Why each: on the group's main river, open throughout its sampling
# years, with a qualified daily series (checked 20 December 2026).
GAUGES = {
    "iwharfe-citizen-science": {
        "level": {"station": "Ilkley", "id": "F1902", "river": "River Wharfe",
                  "measure": "57f6d273-427d-4f3b-8ce9-1bc17c8b11df-level-max-86400-m-qualified",
                  "why": "On the Wharfe in the middle of the sampled reach (Grassington to Wetherby); open since 1982."},
        "rain": {"station": "Grimwith", "id": "062046",
                 "measure": "e02a1b65-521b-4672-a336-14aae201ac78_062046-rainfall-t-86400-mm-qualified",
                 "why": "In the upper Wharfe catchment, above most sampling points; open since 2000."}},
    "friends-of-the-dart": {
        "level": {"station": "Austins Bridge", "id": "SX76F051", "river": "River Dart",
                  "measure": "fd8ea26c-8052-48c5-a1bb-bbd5ebbbb3d3-level-max-86400-m-qualified",
                  "why": "The Dart's lowest long-running gauge above Totnes, where most points are; open since 1958."},
        "rain": {"station": "Austins Bridge", "id": "364176",
                 "measure": "fd8ea26c-8052-48c5-a1bb-bbd5ebbbb3d3_364176-rainfall-t-86400-mm-qualified",
                 "why": "At the same place as the level gauge; open since 1998."}},
}


def fetch(measure: str, start: date, end: date) -> tuple[dict[str, float], dict[str, str]]:
    """({water day label: value}, {label: GMT time of the value}) for one daily series."""
    url = f"{API}{measure}/readings.json?mineq-date={start}&max-date={end + timedelta(days=2)}&_limit=100000"
    req = urllib.request.Request(url, headers={"User-Agent": "swimsignal-notebook/1"})
    with urllib.request.urlopen(req, timeout=120) as r:
        items = json.load(r)["items"]
    vals: dict[str, float] = {}
    at: dict[str, str] = {}
    for i in items:
        # A day counts only where the EA gives a value and does not call it incomplete: else missing, never zero.
        if i.get("value") is None or str(i.get("completeness", "Complete")) != "Complete":
            continue
        t = datetime.fromisoformat(i["dateTime"][:19])
        k = nw.label_of(t).isoformat()
        if k not in vals or float(i["value"]) > vals[k]:
            vals[k], at[k] = round(float(i["value"]), 3), t.strftime("%Y-%m-%dT%H:%MZ")
    return vals, at


def run(slugs: list[str]) -> None:
    rows, _ = gs.load()
    OUT.mkdir(parents=True, exist_ok=True)
    for slug in slugs or sorted(GAUGES):
        mine = [r for r in rows if gs.slug(r["group"]) == slug]
        if not mine:
            print(f"{slug}: no rows, skipped")
            continue
        first = min(r["at"] for r in mine).date() - timedelta(days=3)
        last = max(r["at"] for r in mine).date()
        doc = {"schema": SCHEMA, "version": VERSION, "group": mine[0]["group"],
               "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "source": "Environment Agency Hydrology API, qualified daily data", "licence": "OGL-3.0",
               "credit": "Contains Environment Agency information © Environment Agency and database right",
               "from": first.isoformat(), "to": last.isoformat(),
               "water_day": "09:00 to 09:00 GMT, named by the date it starts; timestamps GMT all year", "rule": nw.RULE}
        for k, g in GAUGES[slug].items():
            days, at = fetch(g["measure"], first, last)
            doc[k] = {**{x: g[x] for x in g if x != "measure"}, "measure": g["measure"],
                      "url": f"{API}{g['measure']}",
                      "last": max(days) if days else None, "days": dict(sorted(days.items())),
                      **({"at": dict(sorted(at.items()))} if k == "level" else {})}
            print(f"{slug} {k} {g['station']}: {len(days)} days, last {doc[k]['last']}")
        (OUT / f"{slug}.json").write_text(json.dumps(doc, indent=0, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    run(sys.argv[1:])
