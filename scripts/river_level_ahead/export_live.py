"""RIVER-LEVEL-AHEAD: the per-gauge file the build reads (data/research/river_level_ahead.v1.json).

    python scripts/river_level_ahead/export_live.py --ea <scratch>/ea

For each of the 44 gauges the read scored: its usual range, river system, catchment rain cells and the climatology
the frozen models were fitted with (median day mean by day of year, +-15 days, 1 Jan 2021 to 31 Jan 2025), from the
EA Hydrology readings fetched for the backtest (OGL v3). Computed by model.py's own functions, so the build's inputs
are the backtest's. No request.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch  # noqa: E402
import model  # noqa: E402

OUT = model.REPO / "data/research/river_level_ahead.v1.json"


def main(ea: Path) -> None:
    result = json.loads((model.DOCS / "result.json").read_text())
    scored = set(result["leads"]["1"]["by_gauge"])
    frozen = json.loads((model.DOCS / "frozen.json").read_text())
    out = {}
    for g in fetch.gauges().itertuples():
        if g.gauge not in scored:
            continue
        lv = model.load_levels(ea, g.gauge)
        dcount = lv.groupby(lv.index.floor("D")).count()
        daily = lv.groupby(lv.index.floor("D")).mean().where(dcount >= model.MIN_READINGS_DAY)
        daily.index = daily.index.tz_localize(None)
        clim = model.climatology(daily)
        out[g.gauge] = {"label": g.label, "river": g.river, "low": g.low, "high": g.high, "system": g.system,
                        "spots": g.spots.split(";"),
                        "cells": sorted({fetch.cell_of(g.lat, g.lon), *g.radar_cells}),
                        "clim_m": [None if np.isnan(v) else round(float(v), 5) for v in clim.reindex(range(1, 367))]}
    doc = {"schema": "swimsignal.river-level-ahead", "version": 1, "project": "RIVER-LEVEL-AHEAD",
           "record": "docs/RIVER-LEVEL-AHEAD-2026-12.md", "models": "docs/river-level-ahead/frozen_models.pkl",
           "models_sha256": frozen["models_sha256"], "leads_shown": [1, 2, 3],
           "source": "Environment Agency Hydrology API, 15-minute level readings (Open Government Licence v3.0)",
           "clim_years": [model.CLIM_START, model.CLIM_END], "gauges": out}
    OUT.write_text(json.dumps(doc, indent=1) + "\n")
    print(f"{len(out)} gauges, {OUT.stat().st_size / 1e3:.0f} kB, sha256 {hashlib.sha256(OUT.read_bytes()).hexdigest()[:12]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ea", type=Path, required=True)
    main(ap.parse_args().ea)
