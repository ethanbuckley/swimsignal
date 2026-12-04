"""Refresh the dated copy of the Environment Agency's bathing-water catalogue that the build falls back on
(data/raw/coastal_catalogue.json), and write every English beach's yearly ratings
(data/raw/coastal_rating_history.json) and every Welsh bathing water's (data/raw/wales_rating_history.json, from
NRW's service at the same address under /wales/bathing-waters; run scripts/fetch_wales.py for the Welsh list itself).

Run it by hand after each year's classifications are published (late November), then commit both files:

    uv run python scripts/refresh_coastal_catalogue.py

Files in the repository rather than a fetch in the build, because the EA's bathing-water service refuses GitHub's
runners (HTTP 403 since 28 Sep 2026): the build then reads this copy, so its ratings are as new as the last run of
this script. One request for the catalogue and one for each water's assessments, at a polite pace.

The catalogue copy keeps the four fields dipcast.coastal.parse reads. The rating history keeps the statutory
classification of each year from 2015, the first season rated under the Bathing Water Regulations 2013 (the EA
marks earlier years "projected-assessment": what the rating would have been, and they are left out). A year with no
assessment (2020, when sampling was cut short) is absent.
Data: Environment Agency, Open Government Licence v3.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import httpx
import pandas as pd

from dipcast import coastal, config, wales

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "coastal_catalogue.json"
HISTORY_OUT = ROOT / "data" / "raw" / "coastal_rating_history.json"
WALES_OUT = ROOT / "data" / "raw" / "wales_rating_history.json"
HISTORY = "https://environment.data.gov.uk/doc/bathing-water-quality/compliance-rBWD/bathing-water/{id}.json"
WALES_HISTORY = "https://environment.data.gov.uk/wales/bathing-waters/doc/bathing-water-quality/compliance-rBWD/bathing-water/{id}.json"
CLASSES = ("Excellent", "Good", "Sufficient", "Poor")
KEEP = ("eubwidNotation", "name", "type", "latestComplianceAssessment")


def trim(item: dict) -> dict:
    """The fields coastal.parse reads, and nothing else."""
    out = {"eubwidNotation": item.get("eubwidNotation"), "name": {"_value": coastal.value(item.get("name"))},
           "type": [t for t in item.get("type", []) if t.rsplit("/", 1)[-1] in coastal.KINDS]}
    a = item.get("latestComplianceAssessment")
    if isinstance(a, dict) and a.get("_about"):
        out["latestComplianceAssessment"] = {
            "_about": a["_about"],
            "complianceClassification": {"name": {"_value": coastal.value((a.get("complianceClassification") or {}).get("name"))}}}
    return out


def ratings(items: list[dict]) -> list[list]:
    """[[year, class]], newest first: the actual assessments among one water's rBWD rows."""
    out = set()
    for x in items:
        year = str(x.get("_about", "")).rsplit("/year/", 1)[-1]
        name = coastal.value((x.get("complianceClassification") or {}).get("name"))
        actual = coastal.value((x.get("assessmentQualifier") or {}).get("name")) == "actual assessment"
        if actual and year.isdigit() and name in CLASSES:
            out.add((int(year), name))
    return [list(r) for r in sorted(out, reverse=True)]


def main() -> None:
    now = pd.Timestamp.now(tz="Europe/London")
    with httpx.Client(timeout=60, headers=config.EA_HEADERS) as c:
        r = c.get(coastal.CATALOGUE, params={"_pageSize": 500, "_page": 0})
        r.raise_for_status()
        rows = r.json()["result"]["items"]
        if len(rows) >= 500:
            sys.exit("not written: the catalogue no longer fits one page")
        items = sorted((trim(x) for x in rows if any(t.rsplit("/", 1)[-1] in coastal.KINDS for t in x.get("type", []))),
                       key=lambda x: x["eubwidNotation"])
        if len(coastal.parse(items, [], now.to_pydatetime())) != len(items) or len(items) < 300:
            sys.exit(f"not written: {len(items)} catalogue rows did not all parse")
        history, welsh, missing = {}, {}, []
        listed = wales.parse_sites(json.loads(wales.SNAPSHOT.read_text())["site_items"])
        for out, url, ids in ((history, HISTORY, [x["eubwidNotation"] for x in items]),
                              (welsh, WALES_HISTORY, [s["id"] for s in listed])):
            for key in ids:
                try:
                    h = c.get(url.format(id=key), params={"_pageSize": 50})
                    h.raise_for_status()
                    out[key] = ratings(h.json()["result"]["items"])
                except Exception as e:  # noqa: BLE001 - report every failure, then stop without writing
                    missing.append(f"{key}: {e}")
                time.sleep(0.3)   # a polite pace for a public service
    if missing:
        sys.exit("not written: no answer for " + "; ".join(missing))
    head = {"fetched_at": now.isoformat(), "licence": coastal.LICENCE, "credit": coastal.CREDIT}
    OUT.write_text(json.dumps({**head, "source": coastal.CATALOGUE, "items": items}, indent=2) + "\n")
    HISTORY_OUT.write_text(json.dumps({**head, "source": HISTORY.format(id="<id>"),
                                       "note": "Actual assessments only, newest first; a year with none is absent.",
                                       "sites": history}, separators=(",", ":")) + "\n")
    WALES_OUT.write_text(json.dumps({"fetched_at": now.isoformat(), "licence": wales.LICENCE, "credit": wales.CREDIT,
                                     "source": WALES_HISTORY.format(id="<id>"),
                                     "note": "Actual assessments only, newest first; a year with none is absent.",
                                     "sites": welsh}, separators=(",", ":")) + "\n")
    years = [x["latestComplianceAssessment"]["_about"][-4:] for x in items if "latestComplianceAssessment" in x]
    print(f"{len(items)} waters; latest rating years: { {y: years.count(y) for y in sorted(set(years))} }; "
          f"{sum(1 for v in history.values() if v)} with a rating history; Wales: {sum(1 for v in welsh.values() if v)} of {len(welsh)}")


if __name__ == "__main__":
    main()
