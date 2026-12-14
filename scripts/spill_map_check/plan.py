"""docs/SPILL-MAP-CHECK-2026-12.md, section 8: the readings plan, from the inventory alone.

    plan.py <inventory dir>

One turbidity request per sonde and source window it has a Tier A event in, for sondes with a flow gauge. One flow
request per gauge for 2024-25 (its Q50 comes from these two years, and the EA events), and one for the poll window
when it serves a poll event. Writes plan.csv: file, measure, date_from, date_to.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

WINDOWS = {"ea": ("2023-12-30", "2026-01-04"), "poll": ("2026-09-09", "2026-12-14")}


def main(inv: str) -> None:
    d = Path(inv)
    st = pd.read_csv(d / "stations.csv")
    ev = pd.read_csv(d / "events.csv")
    st = st[st["out"].isna() & st["gauge"].notna()].set_index("station_id")
    a = ev[(ev["tier"] == "A") & ev["station_id"].isin(st.index)]
    rows = []
    for (sid, src), _ in a.groupby(["station_id", "source"]):
        m = st.loc[sid, "measure"]
        rows.append({"file": f"turb_{src}_{m}", "measure": m, "date_from": WINDOWS[src][0], "date_to": WINDOWS[src][1]})
    flows = a.assign(fm=a["station_id"].map(st["flow_measure"]))
    for fm, g in flows.groupby("fm"):
        for src in ["ea", *(["poll"] if (g["source"] == "poll").any() else [])]:
            rows.append({"file": f"flow_{src}_{fm}", "measure": fm, "date_from": WINDOWS[src][0],
                         "date_to": WINDOWS[src][1]})
    p = pd.DataFrame(rows)
    p.to_csv(d / "plan.csv", index=False)
    print(len(p), "requests:", (p["file"].str.startswith("turb")).sum(), "turbidity,",
          (p["file"].str.startswith("flow")).sum(), "flow")


if __name__ == "__main__":
    main(*sys.argv[1:])
