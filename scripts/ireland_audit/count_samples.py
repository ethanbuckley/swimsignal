"""Counts for the Republic of Ireland audit (docs/IRELAND-AUDIT-2026-12.md), from committed files only.

Reads `data/research/sample_history_ireland.v1.json` and uses each water's metadata and each sample's DATE. It never
reads a sample's E. coli, enterococci or status column: `_dates` takes row[0] and nothing else, and a test checks
that changing every other column leaves the output unchanged. No network request is made.

Usage: PYTHONPATH=scripts python -m ireland_audit.count_samples [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HISTORY = ROOT / "data/research/sample_history_ireland.v1.json"
# The EPA's id for a designated water: IE + river basin district (2 letters) + BW + kind letter + hydrometric area
# digits, as in IESHBWL25_191a_0300 (Shannon district, lake, hydrometric area 25). [inferred from the ids]
EPA_CODE = re.compile(r"IE([A-Z]{2})BW([CTLR])(\d+)_")
DISTRICTS = {"EA": "Eastern", "NB": "Neagh Bann", "NW": "North Western", "SE": "South Eastern",
             "SH": "Shannon", "SW": "South Western", "WE": "Western"}
NEAR_DAYS = 7   # a sample this close to the water's previous one is counted as an extra sample (purpose not given)


def _dates(rows: list) -> list[date]:
    """Only the date column. Nothing else in a row is looked at."""
    return [date.fromisoformat(r[0]) for r in rows]


def code_parts(site_id: str) -> dict:
    m = EPA_CODE.match(site_id)
    if not m:
        return {"district": None, "kind_letter": None, "hydrometric_area": None}
    return {"district": DISTRICTS.get(m.group(1), m.group(1)), "kind_letter": m.group(2),
            "hydrometric_area": int(m.group(3))}


def count(history: dict) -> dict:
    sites = history["sites"]
    by_year = defaultdict(Counter)
    per_water_season = []           # samples at one water in one in-season year
    gaps = []                       # days between consecutive in-season samples at one water, same year
    near = total_in = 0
    kinds = Counter()
    designated = Counter()
    inland = []
    district = Counter()
    county = Counter()
    first_year = Counter()
    for s in sites:
        kinds[s["kind"]] += 1
        designated[s["designated"]] += 1
        county[s["county"]] += 1
        parts = code_parts(s["id"])
        district[parts["district"] or "no EPA district code"] += 1
        d_in, d_out = sorted(_dates(s.get("in", []))), sorted(_dates(s.get("out", [])))
        for d in d_in:
            by_year[d.year]["in"] += 1
        for d in d_out:
            by_year[d.year]["out"] += 1
        if d_in or d_out:
            first_year[min(d_in + d_out).year] += 1
        years = defaultdict(list)
        for d in d_in:
            years[d.year].append(d)
        for ds in years.values():
            per_water_season.append(len(ds))
            for a, b in zip(ds, ds[1:]):
                gaps.append((b - a).days)
                near += (b - a).days < NEAR_DAYS
            total_in += len(ds)
        if s["kind"] in ("lake", "river", "unknown"):
            inland.append({"id": s["id"], "name": s["name"], "county": s["county"], "kind": s["kind"],
                           "designated": s["designated"], "hydrometric_area": parts["hydrometric_area"],
                           "samples": len(d_in) + len(d_out),
                           "first": min(d_in + d_out).isoformat() if d_in or d_out else None,
                           "last": max(d_in + d_out).isoformat() if d_in or d_out else None,
                           "since_2023": sum(d.year >= 2023 for d in d_in + d_out)})
    out_rows = sum(c["out"] for c in by_year.values())
    return {
        "source": "data/research/sample_history_ireland.v1.json",
        "source_fetched_at": history.get("fetched_at"),
        "columns_read": ["date"],
        "waters": len(sites),
        "waters_with_samples": sum(1 for s in sites if s.get("in") or s.get("out")),
        "designated": designated[True], "not_designated": designated[False],
        "kinds": dict(sorted(kinds.items())),
        "river_basin_districts": dict(sorted(district.items())),
        "counties": len(county),
        "samples": {"in_season": total_in, "out_of_season": out_rows},
        "samples_by_year": {str(y): dict(by_year[y]) for y in sorted(by_year)},
        "waters_by_first_sample_year": {str(y): first_year[y] for y in sorted(first_year)},
        "in_season_per_water_year": {"water_years": len(per_water_season),
                                     "median": statistics.median(per_water_season),
                                     "p10": sorted(per_water_season)[len(per_water_season) // 10],
                                     "p90": sorted(per_water_season)[len(per_water_season) * 9 // 10]},
        "in_season_gap_days": {"median": statistics.median(gaps), "pairs": len(gaps),
                               f"under_{NEAR_DAYS}_days": near,
                               f"share_under_{NEAR_DAYS}_days": round(near / len(gaps), 3)},
        "inland": inland,
        "inland_hydrometric_areas": sorted({w["hydrometric_area"] for w in inland if w["hydrometric_area"]}),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--history", type=Path, default=HISTORY)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    result = count(json.loads(a.history.read_text()))
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if a.out:
        a.out.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
