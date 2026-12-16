"""The versioned feature pipeline: from a snapshot's checked inputs to model features.

A feature exists only when every input it is made from passed its checks (inputs.check state "ok"). A model whose
required features are absent falls back (engine.py); nothing is filled in. FEATURES_VERSION names the rules below and
features_sha() fingerprints this file's code, so a logged row says exactly which pipeline made its features: change the
code and the fingerprint changes, even if nobody bumps the version.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

import pandas as pd

from dipcast.engine.inputs import Check, Snapshot

FEATURES_VERSION = "f2"   # f2 (16 Dec): the E. coli recipe features (rain by source, exposure, season)


def _logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


# feature name: (the inputs it needs, how it is made from their values)
RULES = {
    "p_production": (("production_p",), lambda v: v["production_p"]),
    "base_rate": (("base_rate",), lambda v: v["base_rate"]),
    "lrain48": (("rain_48h",), lambda v: math.log1p(v["rain_48h"])),
    "lrain_obs24": (("rain_obs_24h",), lambda v: math.log1p(v["rain_obs_24h"])),
    "lrain_fcst": (("rain_fcst_day",), lambda v: math.log1p(v["rain_fcst_day"])),
    "lflow": (("flow_ratio",), lambda v: math.log(max(v["flow_ratio"], 1e-3))),
    "logit_base": (("base_rate",), lambda v: _logit(v["base_rate"])),
    # Production's E. coli recipe (model/ecoli.py), its own rain windows, by rain source
    "om_rain_48h": (("om_rain_48h",), lambda v: v["om_rain_48h"]),
    "om_rain_24h": (("om_rain_24h",), lambda v: v["om_rain_24h"]),
    "gfs_rain_48h": (("gfs_rain_48h",), lambda v: v["gfs_rain_48h"]),
    "gfs_rain_24h": (("gfs_rain_24h",), lambda v: v["gfs_rain_24h"]),
    "exposure_risk": (("exposure_risk",), lambda v: v["exposure_risk"]),
    "exposure_om": (("exposure_om",), lambda v: v["exposure_om"]),
    "exposure_gfs": (("exposure_gfs",), lambda v: v["exposure_gfs"]),
    **{f"{a}_rain_{h}": ((f"{a}_rain_{h}",), (lambda n: lambda v: v[n])(f"{a}_rain_{h}"))
       for a in ("aifs", "mm4") for h in ("48h", "24h")},
    **{f"exposure_{a}": ((f"exposure_{a}",), (lambda n: lambda v: v[n])(f"exposure_{a}")) for a in ("aifs", "mm4")},
}


WINDOW_TZ = "Europe/London"
WINDOW_HOUR = 12   # model/ecoli.SAMPLE_HOUR


def window_end(day) -> pd.Timestamp:
    """The E. coli rain window's end for a target day: 12:00 Europe/London wall-clock time, in UTC (11:00 UTC in
    summer time, 12:00 UTC in winter). Built from the calendar date and the wall-clock hour, never as local midnight
    plus a 12-hour Timedelta, which lands at 13:00 on the day the clocks go forward and 11:00 on the day they go back
    (Ethan, 16 Dec 2026; the convention agreed with the Galileo research scripts)."""
    from dipcast.model import ecoli   # production's own rule, so the engine and production cannot drift apart
    return ecoli.window_ends([pd.Timestamp(pd.Timestamp(day).date())], WINDOW_TZ)[0].tz_convert("UTC")


STRUCTURAL = ("river", "lake", "target_day_ord")   # from the snapshot itself (water type, target day), not inputs


def features(snap: Snapshot, checks: dict[str, Check]) -> dict[str, float]:
    ok = {n: float(snap.values[n].value) for n, c in checks.items() if c.state == "ok"}
    out = {}
    for name, (needs, make) in RULES.items():
        if all(n in ok for n in needs):
            out[name] = float(make(ok))
    out["river"] = 1.0 if snap.water_type == "river" else 0.0
    out["lake"] = 1.0 if snap.water_type == "lake" else 0.0
    out["target_day_ord"] = float(pd.Timestamp(snap.target_day).toordinal())   # the recipe's season term
    return out


def features_sha() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
