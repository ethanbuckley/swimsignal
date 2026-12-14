"""C1: today's summer river water temperature less the EA sampling point's own past error, at the river spots that are
that EA point (docs/WATER-TEMP-SUMMER-2026-12.md). On since 12 December 2026, Ethan's decision (config.WATER_TEMP_C1);
DIPCAST_WATER_TEMP_C1=0 turns it off. While it is off the build never calls this file, and no estimate, log, file or page
differs.

What was tested (#916): on May to September 2023-25 river rows that played no part in choosing it, the live estimate
less the point's shrunken 2000-22 mean error had a typical error (RMSE) of 1.30 °C against 1.52 for the live estimate
(difference -0.22, interval -0.25 to -0.19), and was within 2.06 °C 9 times in 10. #920 found that the offset does not
carry to another EA point, even one under 250 m away, so it goes only to a spot that is the EA point itself. SPOTS_FILE
lists those spots, each with its point, the point's offset copied unchanged from the frozen file, and why it matches.

Scope: today's figure on the route #916 tested, `river_model` (rivers, May to September). Not lakes, not October to April
(the winter curve was not part of the test), and not the days ahead (October to December, from the winter curve). The
page's words do not change: the figure is still "About N °C", "An estimate, typically within 2 °C", which C1's own test
supports (9 in 10 within 2.06 °C held out; 1.93 at points with an offset).

water_temp.py is frozen by hash for the days ahead (water_temp_ahead.FROZEN), so the unrounded estimate is rebuilt here
from its own functions (`river_raw`), and C1 is applied only when that rebuilt figure rounds to the live one."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

SPOTS_FILE = config.PROCESSED / "water_temp_c1_spots.v1.json"   # scripts/water_temp_c1_spots.py export
OFFSETS_SHA = "464e6fd66e7659397d0bd2ee8d1626b29d2c1d3adce62ab66dc0a0cacd74c146"   # the file #916 froze
ROUTE = "river_model"


def load(path: Path = SPOTS_FILE) -> dict[str, dict]:
    """{spot id: {"point", "offset_c", "why"}} from the spots file, or {} (with a warning) if it cannot be read or was
    not made from the frozen offsets."""
    try:
        d = json.loads(Path(path).read_text())
        if d.get("offsets_sha256") != OFFSETS_SHA:
            log.warning("water temperature C1 off: %s was not made from the frozen offsets", path)
            return {}
        return {str(s): {"point": str(v["point"]), "offset_c": float(v["offset_c"]), "why": v.get("why")}
                for s, v in d["spots"].items()}
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning("water temperature C1 off: %s not read (%s)", path, e)
        return {}


def river_raw(model, hourly: pd.DataFrame, today: pd.Timestamp, upstream: float | None = None,
              elevation: float | None = None) -> float | None:
    """The live river estimate before rounding, as water_temp.estimate_any makes it on its `river_model` route."""
    from dipcast.model import water_temp
    today = pd.Timestamp(pd.Timestamp(today).date())
    air = water_temp.air_features(model, hourly, today)
    if air is None:
        return None
    ang = 2 * np.pi * today.day_of_year / 365.25
    feats = {**air, "doy_sin": np.sin(ang), "doy_cos": np.cos(ang), "type_code": model.type_code["river"],
             "log_lake_area": np.nan, "log_upstream_km": np.log10(upstream) if upstream and upstream > 0 else np.nan,
             "elevation": np.nan if elevation is None else float(elevation)}
    t = float(model.predict_rows(pd.DataFrame([{**feats, "type": "river"}]))[0])
    return t if np.isfinite(t) else None


def shown(t: float) -> int:
    """A figure as the page shows it: whole degrees, never below 0 (water_temp.estimate_any)."""
    return int(round(max(0.0, t)))


def apply(est: dict | None, spot_id: str, spots: dict[str, dict], model, hourly: pd.DataFrame, today: pd.Timestamp,
          upstream: float | None = None, elevation: float | None = None, **_) -> dict | None:
    """`est` with C1 applied if this spot is a matched EA point and the estimate is on the tested route; otherwise `est`
    itself, unchanged. The applied estimate keeps every field and adds `c1`: the point, its offset and the live figure,
    so the log can keep both."""
    s = spots.get(spot_id)
    if not est or s is None or est.get("route") != ROUTE:
        return est
    raw = river_raw(model, hourly, today, upstream, elevation)
    if raw is None or shown(raw) != est.get("temp_c"):
        log.warning("water temperature C1 not applied at %s: the rebuilt estimate is not the live one", spot_id)
        return est
    return {**est, "temp_c": shown(raw - s["offset_c"]),
            "c1": {"point": s["point"], "offset_c": s["offset_c"], "live_temp_c": est["temp_c"]}}
