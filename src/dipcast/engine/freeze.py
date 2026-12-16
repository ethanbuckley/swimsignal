"""The frozen weather candidate (Ethan, 16 Dec 2026: "freeze the candidate definition before prospective
validation. Keep production unchanged"). The manifest data/research/engine/wx_candidate_frozen.v1.json names the
candidate and holds the SHA-256 of every file and production function that makes its forecasts. check() compares
them with the checkout: tests/test_engine_freeze.py fails on a changed engine or model file, and the replay's score
step records any changed production function as a deviation. A deliberate change is a new manifest version, never
an edit of v1.
"""

from __future__ import annotations

import hashlib
import inspect
import json
from pathlib import Path

from dipcast import config

MANIFEST = config.ROOT / "data" / "research" / "engine" / "wx_candidate_frozen.v1.json"

# Files the engine thread owns: a change to any of them is a change to the frozen candidate.
FILES = ("src/dipcast/engine/wx.py", "src/dipcast/engine/gfs.py", "src/dipcast/engine/arm_replay.py",
         "scripts/engine/replay_arms.py", "data/processed/spill_model.pkl", "data/processed/lead_calibration.json")


def _functions():
    """Production functions the candidate runs, unchanged, on its own rain. Hashed by source, so other changes to
    the same modules do not count."""
    from dipcast import scotland_trial
    from dipcast.ingest import rainfall
    from dipcast.model import features
    from dipcast.model import forecast as fc
    return {"forecast.spill_probabilities": fc.spill_probabilities, "forecast.calibrate_by_lead": fc.calibrate_by_lead,
            "forecast._apply": fc._apply, "forecast.day_grid": fc.day_grid,
            "scotland_trial.calibrate": scotland_trial.calibrate, "features.daily_rain_features": features.daily_rain_features,
            "features.build_site_days": features.build_site_days, "rainfall.cells_for_sites": rainfall.cells_for_sites}


def sha_file(rel: str) -> str:
    return hashlib.sha256((config.ROOT / rel).read_bytes()).hexdigest()


def sha_function(f) -> str:
    return hashlib.sha256(inspect.getsource(f).encode()).hexdigest()


def current() -> dict:
    return {"files": {f: sha_file(f) for f in FILES},
            "functions": {k: sha_function(f) for k, f in _functions().items()}}


def load(path: Path = MANIFEST) -> dict:
    return json.loads(path.read_text())


def check(path: Path = MANIFEST) -> dict:
    """{"files": [changed file paths], "functions": [changed function names]}; both empty when nothing moved."""
    m, now = load(path), current()
    return {k: sorted(x for x, h in m["hashes"][k].items() if now[k].get(x) != h) for k in ("files", "functions")}
