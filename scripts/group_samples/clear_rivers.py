"""A river group's volunteer results on Clear Rivers (clearrivers.now) in the common group-samples format
(docs/GROUP-SAMPLES-CONTRACT-v1.md), from the site pages saved one file each, named by the site's id.

    python scripts/group_samples/clear_rivers.py <folder of saved pages> <river slug> "<group>" <out.csv>

Clear Rivers publishes no bulk file: each site page lists its results (date, test, count per 100 ml, conditions) and
its position. The volunteer page says the results are offered under CC BY 4.0, crediting the group and Clear Rivers
(read 14 Dec 2026), and that they are not accredited laboratory results, so every row is `kit`: the group's own test.
Kept: E. coli and intestinal enterococci by culture, the tests the group's own bathing-water class uses. Left out:
Petrifilm counts (reported in steps of 100) and any other test, and a site page with no position, which cannot be
placed. A site's river is the one its page names only where the site's name does not point to a side stream (a brook,
a stream, a leat, a tributary, or a stream the group names on its own); otherwise blank, so it is kept but never
matched to a place on the main river. Counts are kept as published, a 0 included. No time of day is given.

Reads the saved pages only; writes the one output. Prints each input's count and the output's SHA-256.
"""

from __future__ import annotations

import csv
import hashlib
import html
import re
import sys
from datetime import datetime
from pathlib import Path

COLUMNS = ("group", "group_url", "licence", "attribution", "site_name", "site_id", "river", "lat", "lon", "sampled_at",
           "determinand", "value", "unit", "method_kind", "method", "lab", "link")
TESTS = {"E. coli (culture)": "ecoli", "Intestinal enterococci (culture)": "enterococci"}
SIDE = re.compile(r"\b(brook|brk|stream|leat|tributary|creek|wash|harbourne|hems|ambrook|am brook|bidwell|yalberton|"
                  r"torbryan|torbyran|gatcombe|beaston|mardle|ashburn|penn|halsworthy|swl|surface water|mml|oml|mp |"
                  r"mill pool|old road|stw|wwtw|ps )", re.IGNORECASE)
TEXT = lambda s: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def parse(page: str) -> dict:
    t = re.sub(r"<script[\s\S]*?</script>", "", page)
    flat = TEXT(t)
    name = re.search(r"Volunteer sampling site (.+?) Tested by (.+?) on the (.+?) ,", flat)
    loc = re.search(r"Location (-?\d+\.\d+) , (-?\d+\.\d+)", flat)
    water = re.search(r"Water (Freshwater|Coastal or estuary)", flat)
    rows = []
    for tr in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t):
        cells = [TEXT(c) for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", tr)]
        if len(cells) >= 3:
            rows.append(cells)
    return {"name": name[1] if name else None, "by": name[2] if name else None, "river": name[3] if name else None,
            "lat": loc[1] if loc else None, "lon": loc[2] if loc else None, "water": water[1] if water else None,
            "rows": rows}


def main(folder: str, slug: str, group: str, dst: str) -> None:
    url = f"https://clearrivers.now/r/{slug}/explore/health/volunteer"
    out, left = [], []
    for p in sorted(Path(folder).glob("*.html")):
        site = parse(p.read_text(encoding="utf-8"))
        if not site["name"] or site["by"] != group:
            left.append(f"{p.stem}: not a {group} site page")
            continue
        if not site["lat"]:
            left.append(f"{site['name']}: no position on its page")
            continue
        side = site["water"] != "Freshwater" or bool(SIDE.search(site["name"] + " "))
        for cells in site["rows"]:
            det = TESTS.get(cells[1])
            if not det:
                continue
            m = re.fullmatch(r"([<>])?\s*([\d,]+(?:\.\d+)?)\s*CFU/100mL", cells[2])
            if not m:
                left.append(f"{site['name']} {cells[0]}: count {cells[2]!r} not read")
                continue
            day = datetime.strptime(cells[0].replace("Sept", "Sep"), "%d %b %Y").date()
            out.append({"group": group, "group_url": url, "licence": "CC-BY-4.0",
                        "attribution": f"{group} and Clear Rivers, CC BY 4.0", "site_name": site["name"], "site_id": p.stem,
                        "river": "" if side else site["river"], "lat": site["lat"], "lon": site["lon"],
                        "sampled_at": day.isoformat(), "determinand": det, "value": (m[1] or "") + m[2].replace(",", ""),
                        "unit": "cfu/100ml", "method_kind": "kit", "method": "culture, by the group's volunteers", "lab": "",
                        "link": f"{url}/{p.stem}"})
    # The same site, day and test twice (two bottles) is kept once, the first listed: the format holds one a day.
    seen, rows = set(), []
    for x in out:
        k = (x["site_id"], x["sampled_at"], x["determinand"])
        if k in seen:
            left.append(f"{x['site_name']} {x['sampled_at']} {x['determinand']}: a second result that day, left out")
            continue
        seen.add(k)
        rows.append(x)
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} results at {len({x['site_id'] for x in rows})} sites, "
          f"{min(x['sampled_at'] for x in rows)} to {max(x['sampled_at'] for x in rows)}; "
          f"SHA-256 {hashlib.sha256(Path(dst).read_bytes()).hexdigest()}")
    print(f"{len(left)} left out:")
    print("\n".join(left))


if __name__ == "__main__":
    main(*sys.argv[1:5])
