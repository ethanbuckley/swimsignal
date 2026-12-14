"""The Wharfe 2019-21 faecal bacteria dataset (EIDC, DOI 10.5285/a8f553c0-8fff-4b23-9461-fd59d0fd2ed3, OGL v3) in the
common group-samples format (docs/GROUP-SAMPLES-CONTRACT-v1.md).

    python scripts/group_samples/wharfe_eidc.py <master_iwharfe_analysis_database.csv> data/group-samples/iwharfe.csv

The source is wide: one row per site, one column per determinand and day (`E.coli_iW20_24-8-20`,
`IE_P_Ashlands_07.08.19`). Kept: E. coli and intestinal enterococci at main-river and tributary sites. Left out: total
coliforms (not in the format); the two effluent pipes and the CSO (not swim water); duplicate bottles ("D") and the
trample samples ("TS"), which the source marks as such, so a day has its primary result only. Counts are kept as
published, a 0 included (the source gives no lower limit). Volunteers took the samples; ALS Ltd's laboratory in
Coventry counted them, cfu per 100 ml. No time of day is given. Main-river sites are on the River Wharfe; a tributary's
river is not named in the source, so its points are kept but never matched to a place.

Reads the file only; writes the one output. Prints the input's SHA-256 and what it kept.
"""

from __future__ import annotations

import csv
import hashlib
import re
import sys
from datetime import date
from pathlib import Path

COLUMNS = ("group", "group_url", "licence", "attribution", "site_name", "site_id", "river", "lat", "lon", "sampled_at",
           "determinand", "value", "unit", "method_kind", "method", "lab", "link")
GROUP = "iWharfe citizen science"
URL = "https://doi.org/10.5285/a8f553c0-8fff-4b23-9461-fd59d0fd2ed3"
ATTRIBUTION = ("Contains data supplied by UK Centre for Ecology & Hydrology. Secrett and Battarbee (2022), "
               "Faecal bacteria concentration in the River Wharfe from 2019 to 2021, EIDC")
HEAD = re.compile(r"(E\.coli|IE)_(?:(P|D|TS)_)?.*?_?(\d{1,2})[-.](\d{1,2})[-.](\d{2})\s*$")


def convert(src: Path) -> list[dict]:
    rows = []
    with src.open(encoding="cp1252", newline="") as f:
        for r in csv.DictReader(f):
            kind = r["Type"].strip()
            if kind not in ("Main river", "Tributary"):
                continue
            name = " ".join(r["Sample_site"].split())
            for col, v in r.items():
                m = HEAD.match(col.strip()) if col else None
                v = (v or "").strip()
                if not m or not v or m[2] in ("D", "TS"):
                    continue
                day = date(2000 + int(m[5]), int(m[4]), int(m[3]))
                rows.append({"group": GROUP, "group_url": URL, "licence": "OGL-3.0", "attribution": ATTRIBUTION,
                             "site_name": name, "site_id": "", "river": "River Wharfe" if kind == "Main river" else "",
                             "lat": r["Location_X"].strip(), "lon": r["Location_Y"].strip(), "sampled_at": day.isoformat(),
                             "determinand": "ecoli" if m[1] == "E.coli" else "enterococci", "value": v, "unit": "cfu/100ml",
                             "method_kind": "lab", "method": "samples taken by volunteers, colony count", "lab": "ALS Ltd, Coventry",
                             "link": ""})
    # One result per site, day and determinand: where a day has a primary bottle and an unmarked one, the primary.
    seen, out = set(), []
    for x in sorted(rows, key=lambda x: (x["site_name"], x["sampled_at"], x["determinand"])):
        k = (x["site_name"], x["lat"], x["lon"], x["sampled_at"], x["determinand"])
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def main(src: str, dst: str) -> None:
    src_p, dst_p = Path(src), Path(dst)
    print(f"input SHA-256 {hashlib.sha256(src_p.read_bytes()).hexdigest()}")
    rows = convert(src_p)
    with dst_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    sites = {(x["site_name"], x["lat"]) for x in rows}
    print(f"{len(rows)} results at {len(sites)} points, {min(x['sampled_at'] for x in rows)} to "
          f"{max(x['sampled_at'] for x in rows)}, written to {dst_p}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
