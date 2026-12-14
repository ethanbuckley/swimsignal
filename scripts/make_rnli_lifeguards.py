"""The RNLI's lifeguard units, for beach pages: data/raw/rnli_lifeguard_units.json.

One request to the RNLI's open data service (the "RNLI Lifeguard Units" layer, 254 units on 11 Dec 2026, about 60 KB).
Each unit's attributes are kept exactly as the RNLI gives them: its licence, the GIS Open Data Licence, says not to
change the content of the data. The page picks from them (src/dipcast/lifeguards.py); nothing here edits a row.

Licence, read 11 Dec 2026 from the dataset's own page: copy, publish, distribute and transmit, commercial and
non-commercial, with the statement "Contains Open Data licensed under the GIS Open Data Licence" and a link to the
licence. It is revocable and may not be sub-licensed, so the file says whose terms apply.

    python scripts/make_rnli_lifeguards.py
"""

from __future__ import annotations

import json
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "raw" / "rnli_lifeguard_units.json"
LAYER = "https://services1.arcgis.com/evM5NkxAYjTi6XPw/arcgis/rest/services/RNLI_Lifeguard_Units/FeatureServer/0"
PAGE = "https://data-rnli.opendata.arcgis.com/datasets/5575e661eb8d40e9aff0f93f4e8d4c79"
QUERY = LAYER + "/query?where=1%3D1&outFields=*&returnGeometry=false&f=json&resultRecordCount=2000"


def fetch() -> list[dict]:
    req = urllib.request.Request(QUERY, headers={"User-Agent": "swimsignal-build"})
    with urllib.request.urlopen(req, timeout=60) as r:
        doc = json.load(r)
    if doc.get("exceededTransferLimit"):
        raise SystemExit("more units than one page holds: page the query before writing")
    return [f["attributes"] for f in doc["features"]]


def main() -> None:
    units = fetch()
    if len(units) < 200:
        raise SystemExit(f"only {len(units)} units: not written")
    OUT.write_text(json.dumps({
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": LAYER,
        "page": PAGE,
        "licence": "GIS Open Data Licence (RNLI), not this repository's licence. Its terms are on the dataset's page.",
        "credit": "Contains Open Data licensed under the GIS Open Data Licence",
        "units": sorted(units, key=lambda u: u.get("OBJECTID") or 0),
    }, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(units)} units -> {OUT.relative_to(REPO)}")


if __name__ == "__main__":
    main()
