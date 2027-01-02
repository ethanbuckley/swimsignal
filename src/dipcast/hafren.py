"""Hafren Dyfrdwy's overflows (mid and north-east Wales), from data/raw/hafren_dyfrdwy_2025.json.

The company is in no live feed SwimSignal reads and in no Environment Agency return, so without this the river
Severn and Teme places leave them out. One year's count (2025) stands for the long-term average. CC BY 4.0.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from dipcast import config

FILE = config.ROOT / "data" / "raw" / "hafren_dyfrdwy_2025.json"
COMPANY = "Hafren Dyfrdwy"


def overflow_rows(net, like: pd.DataFrame) -> pd.DataFrame:
    """The rows to add to the overflow table `like`: snapped to the river network, no live feed (status -2)."""
    if not FILE.exists():
        return like.iloc[0:0]
    sites = pd.DataFrame(json.loads(FILE.read_text())["sites"])
    snap = net.snap_many(sites["lon"].to_numpy(), sites["lat"].to_numpy(), max_m=config.SNAP_MAX_M)
    keep = snap["link_id"].notna().to_numpy()
    sites, snap = sites[keep].reset_index(drop=True), snap[keep].reset_index(drop=True)
    links = net.links.loc[snap["link_id"]]
    n = len(sites)
    out = pd.DataFrame({
        "site_id": "HD-" + sites["site_id"], "company": COMPANY, "site_name": sites["name"],
        "lat": sites["lat"], "lon": sites["lon"], "lta_spills": sites["spills"].astype(float),
        "spill_hours": sites["hours"].astype(float), "edm_operational_pct": np.full(n, 90.0),
        "status": np.full(n, -2), "has_live": np.full(n, False),
        "link_id": snap["link_id"], "frac": snap["frac"], "snap_dist_m": snap["dist_m"], "form": snap["form"],
        "snap_confidence": "high", "start_node": links["start_node"].to_numpy(),
        "end_node": links["end_node"].to_numpy(), "link_length": links["length"].to_numpy(),
    })
    return out
