"""A discharge read from a feed that has stopped is not said to be running now. South West Water's feed stopped on
30 December 2026 and places below it went on saying "3 discharging now"."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from dipcast.model.forecast import live_counts

SITE = Path(__file__).resolve().parents[1] / "src" / "dipcast" / "site"


def _ov(feed_age_h: float) -> pd.DataFrame:
    fetched = pd.Timestamp("2026-12-31 14:00", tz="UTC")
    updated = fetched - pd.Timedelta(hours=feed_age_h)
    return pd.DataFrame({"company": ["South West Water"] * 2, "status": [1, 0], "has_live": True,
                         "fetched_at": fetched, "last_updated": updated, "weight": [0.5, 0.5]})


def test_live_counts_names_discharges_from_a_stopped_feed():
    old = live_counts(_ov(37.0), np.zeros(2))
    assert old["discharging_upstream"] == 1   # still counted
    assert [(f["company"], f["overflows"]) for f in old["old_spills"]] == [("South West Water", 1)]
    assert old["old_spills"][0]["since"].startswith("2026-12-30T01:00")
    assert live_counts(_ov(0.5), np.zeros(2))["old_spills"] == []


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_the_page_does_not_say_an_old_discharge_is_running():
    spot = {"id": "a", "upstream_summary": {"overflows": 3}, "assumptions": {}, "days": [{"date": "2026-12-31", "label": "low", "risk": 0.01}],
            "now": {"label": "high", "risk": 0.45, "discharging_upstream": 3, "monitored_upstream": 3,
                    "old_spills": [{"company": "South West Water", "overflows": 3, "since": "2026-12-30T00:28:00+00:00"}]}}
    js = f"""const R = require({json.dumps(str(SITE / 'levels.js'))}), S = require({json.dumps(str(SITE / 'since.js'))});
const s = {json.dumps(spot)}; R.setToday('2026-12-31');
console.log(JSON.stringify({{ live: R.liveLine(s, 'Thu 14:04'), why: R.dayBecause(s, R.risk(s, s.days[0])), note: S.seenRecord(s, 'f', 'a') }}))"""
    out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert out["live"] == ("South West Water's live feed has not updated since 30 Dec, 00:28: 3 overflows upstream were spilling then, "
                           "and whether they are now is not known")
    assert out["why"] == "sewage spills at the last update"
    assert out["note"]["discharging"] is None and out["note"]["gap"] is True
