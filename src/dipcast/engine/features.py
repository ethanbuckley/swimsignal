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

from dipcast.engine.inputs import Check, Snapshot

FEATURES_VERSION = "f1"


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
}


def features(snap: Snapshot, checks: dict[str, Check]) -> dict[str, float]:
    ok = {n: float(snap.values[n].value) for n, c in checks.items() if c.state == "ok"}
    out = {}
    for name, (needs, make) in RULES.items():
        if all(n in ok for n in needs):
            out[name] = float(make(ok))
    out["river"] = 1.0 if snap.water_type == "river" else 0.0
    return out


def features_sha() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
