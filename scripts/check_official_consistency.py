"""Does every part of a built site that gives a level at a spot under an official notice also give the notice?

    python scripts/check_official_consistency.py site/                        # a build on disk
    python scripts/check_official_consistency.py https://swimsignal.co.uk/    # the live site (reads only)

It reads the build's own data/spots.json for the spots with a notice, then alerts.json, spots-lite.json, the feeds,
the spot's page and the river pages that list it. It cannot read pictures (share cards) or what a script draws in a
browser (tests/site_official_consistency.test.cjs covers those). Exit code 1 when something is missing.
Standard library only, plus dipcast.cards for the rule of which notices a page shows.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dipcast import cards  # noqa: E402

ATOM = "{http://www.w3.org/2005/Atom}"


def reader(site: str):
    """read(path) -> text, or None when the site has no such file. Any other failure raises: a file that could
    not be read is never taken to be fine."""
    if site.startswith("https://"):
        def read(path):
            req = urllib.request.Request(site.rstrip("/") + "/" + path, headers={"User-Agent": "swimsignal-check"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return r.read().decode("utf-8")
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                raise
        return read

    def read(path):
        p = Path(site) / path
        return p.read_text(encoding="utf-8") if p.exists() else None
    return read


def check(read) -> tuple[list[str], int]:
    """(problems, how many spots have a notice)."""
    spots_text = read("data/spots.json")
    if spots_text is None:
        raise SystemExit("data/spots.json is missing: nothing can be checked")
    advised = {s["id"]: s for s in json.loads(spots_text)["spots"] if cards.official_brief(s)}
    problems: list[str] = []
    if not advised:
        return problems, 0

    def need(path):
        text = read(path)
        if text is None:
            problems.append(f"{path}: missing")
        return text

    alerts, lite = need("data/alerts.json"), need("data/spots-lite.json")
    alerts = json.loads(alerts)["spots"] if alerts else {}
    lite = {s["id"]: s for s in json.loads(lite)["spots"]} if lite else {}
    for sid, s in advised.items():
        a, restricts = alerts.get(sid) or {}, cards.official_restricts(s)
        if not a.get("official") and not a.get("local_advice"):
            problems.append(f"data/alerts.json: {sid} has no official notice (alerts would read as a clean level)")
        if bool(a.get("official_restricts")) != restricts:
            problems.append(f"data/alerts.json: {sid} official_restricts is {a.get('official_restricts')}, not {restricts}")
        if cards.official_brief(lite.get(sid) or {}) != cards.official_brief(s):
            problems.append(f"data/spots-lite.json: {sid} does not give the same notice as spots.json")
        page = read(f"spot/{sid}/index.html")
        if page is not None and 'aria-labelledby="official-h"' not in page:   # both layouts of the spot page
            problems.append(f"spot/{sid}/index.html: no notice on the page")
        for path in ("feed.xml", f"spot/{sid}/feed.xml"):
            text = read(path)
            if text is None:
                continue
            for entry in ET.fromstring(text).iter(f"{ATOM}entry"):
                if f"spot/{sid}/" in entry.findtext(f"{ATOM}id", "") or f":spot/{sid}/" in entry.findtext(f"{ATOM}id", ""):
                    if not any(f"{x}: " in entry.findtext(f"{ATOM}title", "") for x in ("Official", *cards.LOCAL_LEAD.values())):
                        problems.append(f"{path}: {sid}'s entry has no notice in its title")
    index = read("river/index.json")
    for sid, (slug, *_) in (json.loads(index)["places"] if index else {}).items():
        if sid not in advised:
            continue
        page = need(f"river/{slug}/index.html")
        row = re.search(rf'<li><a href="spot/{re.escape(sid)}/">.*?</li>', page or "", re.S)
        if page and row and "o-tag" not in row[0]:
            problems.append(f"river/{slug}/index.html: {sid} is listed with a level and no notice")
    return problems, len(advised)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    problems, n = check(reader(argv[0]))
    for p in problems:
        print(p)
    print(f"{n} spot(s) with an official notice; {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
