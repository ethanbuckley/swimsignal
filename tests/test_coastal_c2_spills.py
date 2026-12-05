"""docs/COASTAL-C2-SPILLS-STATEMENT-2026-12.md: the spill hours near a beach, the frozen file and the one read."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "coastal_c1"))
import spills  # noqa: E402


def test_spill_hours_count_the_72_hours_before_the_sample_by_distance():
    ev = pd.DataFrame({"id": ["a", "a", "b", "far"], "lat": [50.0, 50.0, 50.03, 50.2], "lon": [-1.0] * 4,
                       "start": pd.to_datetime(["2023-07-01T00:00Z", "2023-07-02T00:00Z", "2023-07-02T06:00Z", "2023-07-02T00:00Z"]),
                       "end": pd.to_datetime(["2023-07-01T02:00Z", "2023-07-02T12:00Z", "2023-07-02T07:00Z", "2023-07-02T05:00Z"])})
    sites = pd.DataFrame({"site_id": ["s"], "lat": [50.001], "lon": [-1.0]})
    df = pd.DataFrame({"site_id": ["s", "s"], "time": pd.to_datetime(["2023-07-02T10:00+01:00", "2023-07-10T10:00+01:00"])})
    near, ring, info = spills.spill_hours(df, ev, sites)
    assert near.tolist() == [11.0, 0.0], "2 h on the 1st, then 00:00 to the 09:00 UTC sample; the event's later hours are not counted"
    assert ring.tolist() == [1.0, 0.0] and info["overflows"] == 3
    assert spills.design(np.array([0.5]), np.array([0.0]), np.array([np.e - 1])).tolist() == [[0.0, 0.0, 1.0]]


def test_the_frozen_file_and_the_read_are_the_ones_the_statement_names():
    text = (ROOT / "docs" / "COASTAL-C2-SPILLS-STATEMENT-2026-12.md").read_text()
    sha = hashlib.sha256(spills.FROZEN.read_bytes()).hexdigest()
    assert sha in text
    res = json.loads((spills.OUT / "result.json").read_text())
    assert res["frozen_sha256"] == sha and res["verdict"] == "not shown"
    assert len((spills.OUT / "reads.jsonl").read_text().strip().splitlines()) == 1
    main = res["enterococci"]["all"]
    assert main["exceedances"] >= spills.MIN_EVENTS and main["auc_interval"][0] < 0 < main["auc_interval"][1]
    assert "−0.0014 (−0.0111 to 0.0087)" in text
