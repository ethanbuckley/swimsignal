"""docs/COASTAL-C3-CURRENTS-STATEMENT-2026-12.md: spilling hours split by where the current carried them."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "coastal_c1"))
import currents  # noqa: E402


def test_a_parcel_arrives_only_when_the_current_carries_it_to_the_beach():
    n = 200
    frac = np.zeros(n)
    frac[150:154] = [1, 1, 0.5, 0]                       # 2.5 spilling hours, 10 to 7 hours before the sample at 160
    east = (np.full(n, 1.0), np.zeros(n))                # 1 km an hour eastward
    assert currents.arrive_miss(160, 6.0, 0.0, east, frac) == (2.5, 0.0), "the beach is 6 km east: every parcel passes it"
    assert currents.arrive_miss(160, -6.0, 0.0, east, frac) == (0.0, 2.5), "6 km west: the water went the other way"
    assert currents.arrive_miss(160, 1.5, 0.0, (np.zeros(n), np.zeros(n)), frac) == (2.5, 0.0), "within 2 km with no flow"
    assert currents.arrive_miss(160, 13.0, 0.0, east, frac) == (0.0, 2.5), "10 hours at 1 km an hour stays over 2 km short of 13 km"
    assert np.isnan(currents.arrive_miss(400, 1.0, 0.0, east, frac)[0]), "outside the season: no figure"
    assert currents.arrive_miss(100, 6.0, 0.0, east, frac) == (0.0, 0.0), "no spill in the 72 hours"


def test_spilling_shares_each_hour_from_the_events():
    hours = pd.date_range("2024-07-01", periods=6, freq="h", tz="UTC")
    ev = pd.DataFrame({"site_id": ["o", "o"], "event_start": pd.to_datetime(["2024-07-01T00:30Z", "2024-07-01T03:00Z"]),
                       "event_end": pd.to_datetime(["2024-07-01T02:15Z", "2024-07-01T03:10Z"])})
    got = currents.spilling(ev, hours)["o"]
    assert np.allclose(got, [0.5, 1.0, 0.25, 10 / 60, 0, 0])


def test_the_frozen_file_and_the_read_are_the_ones_the_statement_names():
    import hashlib
    import json
    text = (ROOT / "docs" / "COASTAL-C3-CURRENTS-STATEMENT-2026-12.md").read_text()
    sha = hashlib.sha256(currents.FROZEN.read_bytes()).hexdigest()
    res = json.loads((currents.OUT / "result.json").read_text())
    assert sha in text and res["frozen_sha256"] == sha and res["verdict"] == "not shown"
    assert len((currents.OUT / "reads.jsonl").read_text().strip().splitlines()) == 1
    main = res["enterococci"]["c3_against_base"]
    assert main["exceedances"] >= 150 and main["auc_interval"][0] < 0 < main["auc_interval"][1]
    assert "−0.0002 (−0.0017 to 0.0014)" in text
