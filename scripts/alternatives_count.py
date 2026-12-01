"""How often a raised place had nowhere lower-risk nearby (docs/OPPORTUNITIES-2026-12.md, item 10, first step).

For each listed place, on each day's decision issue (the last issue at or before 08:00 UK time), when the place was at
moderate risk or higher: did the page have a lower-risk place to offer? Two reaches: strictly within 20 miles, and the
redesign's own (preview/model.js, elsewhere): within 20 miles, or the nearest 8 at any distance where fewer than 3
listed places lie within 20. "Lower risk" is the site's rule for "Lower risk nearby" (index.html, lowerReach): a level
in the four-level scale, below this place's and below high, at a place not rated poor and with no official notice (any
notice here, where the page excludes only one restricting swimming: slightly stricter). A variant also counts places
with no monitored overflow upstream ("no overflows") as alternatives, which the site's rule does not.

Reads only the issued-forecast history (the state release's issued-YYYY-MM.parquet, src/dipcast/issue_history.py)
and the live spots.json for positions and areas. Makes no network call and writes only the file named by --out.

    python scripts/alternatives_count.py --issued DIR --spots spots.json --out out.json
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

import pandas as pd

RANK = {"low": 0, "moderate": 1, "high": 2, "very high": 3}
MILE_KM = 1.609344
WITHIN_MILES = 20
WIDEN_TO, WIDEN_UNDER = 8, 3   # preview/model.js, elsewhere: fewer than 3 within the reach, the nearest 8 instead
DECISION_HOUR = 8   # UK time: the "08:00 decision forecast" the research windows use


def km_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    r, rad = 6371.0, math.radians
    dlat, dlon = rad(b[0] - a[0]), rad(b[1] - a[1])
    h = math.sin(dlat / 2) ** 2 + math.cos(rad(a[0])) * math.cos(rad(b[0])) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def decision_issues(issued: pd.DataFrame) -> pd.DataFrame:
    """One issue per UK date: the last at or before 08:00 UK time. Dates with no such issue are left out."""
    t = issued[["issue_id", "issued_at"]].drop_duplicates()
    local = t["issued_at"].dt.tz_convert("Europe/London")
    t = t.assign(date=local.dt.strftime("%Y-%m-%d"), early=local.dt.hour < DECISION_HOUR)
    return t[t["early"]].sort_values("issued_at").groupby("date").tail(1)[["date", "issue_id", "issued_at"]]


def is_alternative(rec: dict, mine: int, *, count_clear: bool) -> bool:
    """Whether a place with this record is offered as lower risk to a place at rank `mine` (lowerReach)."""
    if rec.get("official") or str(rec.get("rating") or "").startswith("poor"):
        return False
    lv = rec.get("level")
    if count_clear and lv == "no overflows":
        return True
    return lv in RANK and RANK[lv] < min(mine, RANK["high"])


def count(issued: pd.DataFrame, spots: list[dict]) -> dict:
    pos = {s["id"]: (s["lat"], s["lon"]) for s in spots if isinstance(s.get("lat"), (int, float)) and isinstance(s.get("lon"), (int, float))}
    meta = {s["id"]: {"name": s.get("name"), "area": s.get("area") or "", "kind": s.get("kind"), "source": s.get("source")} for s in spots}
    days = decision_issues(issued)
    near: dict[str, list[tuple[str, float]]] = {}
    ids = sorted(set(issued["spot"]) & set(pos))
    for a in ids:
        near[a] = sorted(((b, km_between(pos[a], pos[b]) / MILE_KM) for b in ids if b != a), key=lambda x: x[1])
    per = defaultdict(lambda: {"raised": 0, "none_within_20": 0, "stranded": 0, "stranded_with_clear": 0, "nearest_lower_miles": []})
    for _, day in days.iterrows():
        recs = {r.spot: json.loads(r.record) for r in issued[issued["issue_id"] == day["issue_id"]].itertuples()}
        for a in ids:
            rec = recs.get(a)
            if not rec or rec.get("level") not in RANK or RANK[rec["level"]] < 1:
                continue
            mine = RANK[rec["level"]]
            p = per[a]
            p["raised"] += 1
            within = [b for b, mi in near[a] if mi <= WITHIN_MILES]
            lower = lambda bs: any(b in recs and is_alternative(recs[b], mine, count_clear=False) for b in bs)
            if not lower(within):
                p["none_within_20"] += 1
            # The page's own reach (preview/model.js, elsewhere): within 20 miles, or the nearest 8 at any distance
            # where fewer than 3 listed places lie within 20.
            shown = within if len(within) >= WIDEN_UNDER else [b for b, _ in near[a][:WIDEN_TO]]
            if not lower(shown):
                p["stranded"] += 1
                further = next((mi for b, mi in near[a] if b in recs and is_alternative(recs[b], mine, count_clear=False)), None)
                p["nearest_lower_miles"].append(None if further is None else round(further, 1))
            if not any(b in recs and is_alternative(recs[b], mine, count_clear=True) for b in within):
                p["stranded_with_clear"] += 1
    places = []
    for a in ids:
        p = per[a]
        found = [m for m in p["nearest_lower_miles"] if m is not None]
        places.append({"id": a, **meta[a], "raised_days": p["raised"], "no_lower_within_20_miles_days": p["none_within_20"], "stranded_days": p["stranded"],
                       "stranded_days_if_no_overflow_places_counted": p["stranded_with_clear"],
                       "neighbours_within_20_miles": sum(1 for _, mi in near[a] if mi <= WITHIN_MILES),
                       "median_miles_to_lower_when_stranded": (sorted(found)[len(found) // 2] if found else None)})
    areas = defaultdict(lambda: {"places": 0, "raised_days": 0, "stranded_days": 0})
    for p in places:
        x = areas[p["area"] or "(none)"]
        x["places"] += 1; x["raised_days"] += p["raised_days"]; x["stranded_days"] += p["stranded_days"]
    total_raised = sum(p["raised_days"] for p in places)
    total_stranded = sum(p["stranded_days"] for p in places)
    return {
        "days": len(days), "first": days["date"].min(), "last": days["date"].max(), "places": len(ids),
        "rule": f"another listed place within {WITHIN_MILES} miles, below this one and below high, not rated poor, no official notice",
        "raised_place_days": total_raised, "no_lower_within_20_miles_place_days": sum(p["no_lower_within_20_miles_days"] for p in places),
        "stranded_place_days": total_stranded,
        "stranded_share": round(total_stranded / total_raised, 3) if total_raised else None,
        "stranded_with_lower_within_40_miles": sum(1 for p in per.values() for m in p["nearest_lower_miles"] if m is not None and m <= 40),
        "stranded_share_if_no_overflow_places_counted": round(sum(p["stranded_days_if_no_overflow_places_counted"] for p in places) / total_raised, 3) if total_raised else None,
        "areas": {k: {**v, "stranded_share": round(v["stranded_days"] / v["raised_days"], 3) if v["raised_days"] else None} for k, v in sorted(areas.items())},
        "place_rows": sorted(places, key=lambda p: (-p["stranded_days"], p["id"])),
        "issues": days.assign(issued_at=days["issued_at"].astype(str)).to_dict("records"),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--issued", type=Path, required=True, help="folder holding issued-YYYY-MM.parquet")
    ap.add_argument("--spots", type=Path, required=True, help="the live data/spots.json")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    issued = pd.concat([pd.read_parquet(f) for f in sorted(a.issued.glob("issued-*.parquet"))], ignore_index=True)
    spots = json.loads(a.spots.read_text())["spots"]
    out = count(issued, spots)
    a.out.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(f"{out['days']} days, {out['places']} places: {out['stranded_place_days']} of {out['raised_place_days']} raised place-days "
          f"had no lower-risk place on the page ({out['stranded_share']:.0%}); "
          f"{out['no_lower_within_20_miles_place_days']} had none within {WITHIN_MILES} miles")


if __name__ == "__main__":
    main()
