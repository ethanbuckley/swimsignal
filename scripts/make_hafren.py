"""data/raw/hafren_dyfrdwy_2025.json: one row per Hafren Dyfrdwy overflow, from the company's 2025 discharge file.

Hafren Dyfrdwy Event Duration Monitoring 2025, Hafren Dyfrdwy, via Stream, CC BY 4.0 (read 2 January 2027).
Spills are counted by the 12/24-hour rule. The file lists discharges only, so an overflow with none in 2025 is not
in it, and it ends on 23 December 2025. It has no monitor uptime.

    PYTHONPATH=src python scripts/make_hafren.py
"""

import json
from pathlib import Path

from dipcast.ingest.edm_events import fetch_hd_events
from dipcast.ingest.sw_history import count_12_24

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "hafren_dyfrdwy_2025.json"


def main() -> None:
    ev = fetch_hd_events(refresh=True)
    rows = []
    for site, x in ev.groupby("site_id"):
        hours = (x.event_end - x.event_start).dt.total_seconds().clip(lower=0).sum() / 3600
        rows.append({"site_id": str(site), "name": str(x.site_name.iloc[0]), "lat": round(float(x.lat.iloc[0]), 6),
                     "lon": round(float(x.lon.iloc[0]), 6), "spills": int(count_12_24(x.event_start, x.event_end)),
                     "hours": round(float(hours), 1)})
    OUT.write_text(json.dumps({"licence": "CC BY 4.0",
                               "credit": "Hafren Dyfrdwy Event Duration Monitoring 2025, Hafren Dyfrdwy, via Stream",
                               "year": 2025, "sites": rows}, indent=0) + "\n")
    print(len(rows), "overflows")


if __name__ == "__main__":
    main()
