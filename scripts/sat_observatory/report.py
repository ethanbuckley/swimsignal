"""SAT-OBSERVATORY: build data/research/sat_observatory.v1.json from a run folder (offline).

    python scripts/sat_observatory/report.py --out "$OUT"

Holds aggregates only: counts, delays, geometry and the diagnostic scores. No EA reading, no image and no private row
is copied. The per-day Sentinel-2/Landsat usable table (public imagery metadata) goes to
data/research/sat_observatory_days.v1.json for the research view.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from catalogue import END, PILOT, RECENT, START  # noqa: E402
import catalogue  # noqa: E402

LICENCES = {
    "sentinel-2": "Copernicus Sentinel data, free, full and open (commercial use allowed); credit 'Contains modified Copernicus Sentinel data [year]'",
    "sentinel-1": "As Sentinel-2; Planetary Computer's RTC product is CC-BY-4.0 (credit Microsoft/Catalyst, from ESA GRD)",
    "sentinel-3": "As Sentinel-2 (Copernicus free, full and open)",
    "landsat": "US public domain; USGS asks for credit 'Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey'",
    "modis": "NASA LP DAAC: no restriction on use, commercial included; cite the MOD11A1/MYD11A1 v6.1 DOIs",
}


def build(out: Path) -> tuple[dict, list, dict, dict]:
    cat = json.loads((out / "catalogue.json").read_text())
    tl = json.loads((out / "timeline.json").read_text())
    geo = json.loads((out / "geometry_pilot.json").read_text())
    fresh = json.loads((out / "freshness_now.json").read_text())
    tc = json.loads((out / "tempcheck.json").read_text())
    ledger = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines() if x.strip()]
    cdse = {}
    for name in ("cdse_olci", "cdse_olci_ntc", "cdse_slstr_nrt", "cdse_slstr_ntc", "cdse_s1_grd"):
        items = json.loads((out / "items" / f"{name}.json").read_text())
        cdse[name] = catalogue.pct([catalogue.delay_hours({"datetime": x["datetime"], "published": x["published"]})
                                    for x in items])
    usgs = json.loads((out / "items" / "usgs_landsat_st.json").read_text())
    pc_ls = {x["id"]: x for x in json.loads((out / "items" / "landsat.json").read_text())}
    pairs = []
    for x in usgs:
        p = x["id"].split("_")
        acq, proc = p[3], p[4]
        days_usgs = (catalogue.parse_t(f"{proc[:4]}-{proc[4:6]}-{proc[6:]}T00:00:00Z")
                     - catalogue.parse_t(f"{acq[:4]}-{acq[4:6]}-{acq[6:]}T00:00:00Z")).days
        pc = pc_ls.get("_".join(p[:4] + p[5:7]))
        d_pc = catalogue.delay_hours(pc) / 24 if pc and pc.get("created") else None
        pairs.append((days_usgs, d_pc))
    import statistics as st
    res = {
        "schema": "sat-observatory/1",
        "record": "docs/SAT-OBSERVATORY-2026-12.md",
        "status": "research observations; not a forecast; no chlorophyll, toxin, E. coli or swimming claim",
        "period": [START, END], "delay_window": list(RECENT),
        "requests": len(ledger), "bytes": sum(r["bytes"] for r in ledger),
        "licences": LICENCES,
        "geometry": {"method": geo["method"], "sensors_m": geo["sensors_m"], "lakes": geo["lakes"]},
        "track_a": {
            "catalogue": cat,
            "delay_at_source_published_h": cdse,
            "landsat_usgs_vs_pc_days": {
                "scenes": len(pairs),
                "usgs_processing_median_days": st.median(a for a, _ in pairs),
                "pc_catalogue_median_days": round(st.median(b for _, b in pairs if b is not None), 1),
                "usgs_download": "needs a USGS login (HTTP 302 to ers.cr.usgs.gov) or a requester-pays bucket: not free and anonymous",
            },
            "freshness_at_search": fresh,
            "lakes": tl["lakes"], "read_errors": tl["errors"],
        },
        "track_c": {
            "geometry_gate": "at least 4 pure + margin pixels at the source's nominal size",
            "freshness_gate": "median delay under 3 days from a free, anonymous copy",
            "modis_windermere_north_diagnostic": tc,
        },
    }
    days = json.loads((out / "timeline_days.json").read_text())
    names = {wb: n for wb, n in PILOT.items()}
    day_rows = [{"lake": names[r["wb_id"]], "date": r["date"], "source": r["source"], "usable": bool(r["usable"]),
                 "scene": r["scene"]} for r in days]
    polys = catalogue.outlines_ll()
    seen, partial = {}, {}
    for src in ("s2", "landsat", "s1"):
        items = json.loads((out / "items" / f"{src}.json").read_text())
        for wb, name in PILOT.items():
            seen.setdefault(name, {})[src] = sorted(catalogue.days_seen(items, polys[wb]))
            partial.setdefault(name, {})[src] = sorted(catalogue.days_partial(items, polys[wb]))
    return res, day_rows, seen, partial


# What each day's state establishes, word for word in the record (docs/SAT-OBSERVATORY-2026-12.md, "What the strips
# measure"). Optical rows only; radar has two states and no pixel is read.
STATES = {
    "date": "acquisition date in UTC from the catalogue item; when the picture became available is the separate delay",
    "clear_by_rule": "the quality layer was read at every cell whose centre lies inside the outline: Sentinel-2 SCL (20 m) "
                     "at least 9 in 10 cells in classes 2, 4, 5, 6 or 7 and 25 cells or more; Landsat QA_PIXEL (30 m, "
                     "outline shrunk 30 m) at least 9 in 10 cells clear water and 25 or more, and SR_QA_AEROSOL not high "
                     "on half or more of those. Up to 1 in 10 cells may be cloud, shadow or missing.",
    "checked_rule_not_met": "a footprint contained the whole outline, the quality layer was read, and the rule was not met",
    "covered_not_checked": "a footprint contained the whole outline but the quality layer was not read: Sentinel-2 tiles at "
                           "98% cloud or more, Landsat scenes at 100%. The lake itself was not examined.",
    "part_only": "footprints that day crossed only part of the outline; nothing was read",
    "no_catalogued_scene": "no item in the searched catalogue crossed the outline that day (Landsat 7 not searched)",
    "radar": "a Sentinel-1 RTC footprint contained the whole outline (short mark: part only); no radar pixel was read",
    "not_inferred": "no state is an algae, toxin or swimming-safety reading; a clear view says only that the quality "
                    "flags marked the water visible",
}


def main(argv: list[str]) -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args(argv)
    res, days, seen, partial = build(ns.out)
    dest = REPO / "data" / "research"
    (dest / "sat_observatory.v1.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (dest / "sat_observatory_days.v1.json").write_text(json.dumps(
        {"schema": "sat-observatory-days/1", "period": [START, END],
         "rule": "usable: Sentinel-2 at least 9 in 10 clear SCL pixels inside the outline (25 or more); Landsat quality-clear water and aerosol not high on half or more",
         "credit": ["Contains modified Copernicus Sentinel data 2025-2026",
                    "Landsat Collection 2 Level-2 courtesy of the U.S. Geological Survey"],
         "states": STATES, "seen": seen, "partial": partial, "days": days}, separators=(",", ":")) + "\n")
    print(len(days), "day rows")


if __name__ == "__main__":
    main(sys.argv[1:])
