"""The 2026 season's recorded spills for three companies' open layers, for C2's second read
(docs/COASTAL-C2-SPILLS-STATEMENT-2026-12.md, "A second read, on 2026"). One parquet a company: id, lat, lon, start, end.

    uv run python scripts/coastal_c1/fetch_spills_2026.py --out "$HOME/dipcast-scratch/coastal-c2-2026"

Open data, CC BY 4.0, no key. Events that end on or after 27 April 2026 and start before 1 October 2026.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

STREAM = "https://services-eu1.arcgis.com/XxS6FebPX29TRGDJ/arcgis/rest/services"
LAYERS = {
    "South West": (f"{STREAM}/South_West_Water_Storm_Overflow_EDM_Monthly/FeatureServer/0", "SiteID"),
    "Wessex": ("https://services.arcgis.com/3SZ6e0uCvPROr4mS/arcgis/rest/services/"
               "Wessex_Water_Event_Duration_Monitoring_2026_view2/FeatureServer/0", "SiteId"),
    "Yorkshire": ("https://services-eu1.arcgis.com/1WqkK5cDKUbF0CkH/arcgis/rest/services/"
                  "Event%20Duration%20Monitoring%20History/FeatureServer/0", "SiteId"),
}
WHERE = "EventEnd >= TIMESTAMP '2026-04-27 00:00:00' AND EventStart < TIMESTAMP '2026-10-01 00:00:00'"
PAGE = 2000


def get(url: str, **q) -> dict:
    q["f"] = "json"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(q), timeout=120) as r:
                d = json.load(r)
            if "error" not in d:
                return d
            err = d["error"]
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(2 + 3 * attempt)
    raise SystemExit(f"{url}: {err}")


def layer(url: str, id_field: str) -> tuple[pd.DataFrame, dict]:
    meta = get(url)
    names = {f["name"].lower(): f["name"] for f in meta["fields"]}
    lat = names["outfalllatitude"]
    lon = names.get("outfalllongitude") or names.get("outfalllongtitude")
    oid = meta.get("objectIdField") or next(f["name"] for f in meta["fields"] if f["type"] == "esriFieldTypeOID")
    want = get(url + "/query", where=WHERE, returnCountOnly="true")["count"]
    rows, offset = [], 0
    while True:
        d = get(url + "/query", where=WHERE, outFields=",".join([names[id_field.lower()], lat, lon, "EventStart", "EventEnd"]),
                orderByFields=oid, resultOffset=offset, resultRecordCount=PAGE, returnGeometry="false")
        feats = d.get("features", [])
        rows += [f["attributes"] for f in feats]
        offset += len(feats)
        if not feats or (len(feats) < PAGE and not d.get("exceededTransferLimit")):
            break
    df = pd.DataFrame(rows).rename(columns={names[id_field.lower()]: "id", lat: "lat", lon: "lon",
                                            "EventStart": "start", "EventEnd": "end"})
    df["start"], df["end"] = pd.to_datetime(df["start"], unit="ms", utc=True), pd.to_datetime(df["end"], unit="ms", utc=True)
    df["id"] = df["id"].astype(str)
    return df, {"layer": url, "count_asked": int(want), "rows_read": int(len(df)), "ids": int(df["id"].nunique()),
                "first_start": str(df["start"].min()), "last_end": str(df["end"].max()),
                "modified": meta.get("editingInfo", {}).get("lastEditDate")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    info = {}
    for name, (url, id_field) in LAYERS.items():
        df, info[name] = layer(url, id_field)
        if info[name]["rows_read"] != info[name]["count_asked"]:
            raise SystemExit(f"{name}: read {info[name]['rows_read']} of {info[name]['count_asked']}")
        df.to_parquet(a.out / f"{name.replace(' ', '_')}_2026.parquet", index=False)
    (a.out / "fetch.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
