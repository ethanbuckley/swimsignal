"""Waves ahead (docs/WAVES-AHEAD-2026-12.md): the switch, the pass record, the day figure, the check's route."""

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import waves_ahead, water_tiles

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
sys.path.insert(0, str(ROOT / "scripts" / "waves_check"))
import waves as wc  # noqa: E402


def _doc(age_h=2.0):
    days = {"2026-12-14": 0.4, "2026-12-15": 0.8, "2026-12-16": 1.2, "2026-12-17": 1.5, "2026-12-18": 2.0}
    return {"fetched_at": (NOW - timedelta(hours=age_h)).isoformat(), "beaches": {"b1": days},
            "beaches_km": {"b1": 0.9}}


def _attach(monkeypatch, tmp_path, passed, doc=None, on="1"):
    monkeypatch.setenv(waves_ahead.ENV, on)
    p = tmp_path / "passed.json"
    p.write_text(json.dumps(passed))
    s = [{"id": "b1"}, {"id": "b2"}]
    h = waves_ahead.attach(s, NOW, source="https://example.invalid/w.json",
                           fetch=lambda u: json.dumps(doc or _doc()), passed_path=p)
    return h, s


def test_off_by_default_shows_nothing(monkeypatch, tmp_path):
    monkeypatch.delenv(waves_ahead.ENV, raising=False)
    s = [{"id": "b1"}]
    assert waves_ahead.attach(s, NOW, source="/none", passed_path=tmp_path / "x") == {"state": "off", "shown": 0}
    assert "waves_ahead" not in s[0]


def test_nothing_until_a_check_passes(monkeypatch, tmp_path):
    h, s = _attach(monkeypatch, tmp_path, {"today": False, "days_ahead": 3})
    assert h["state"] == "not passed" and "waves_ahead" not in s[0]


def test_the_repository_record_has_passed_nothing_beyond_part_1():
    rec = waves_ahead.passed()
    assert rec["days_ahead"] == 0     # Part 2 is read on or after 16 Feb 2027


def test_only_the_days_that_passed(monkeypatch, tmp_path):
    h, s = _attach(monkeypatch, tmp_path, {"today": True, "days_ahead": 2})
    assert h["shown"] == 1 and s[0]["waves_ahead"]["days"] == [["2026-12-15", 0.8], ["2026-12-16", 1.2],
                                                                ["2026-12-17", 1.5]]
    assert "waves_ahead" not in s[1]
    text = waves_ahead.line(s[0]["waves_ahead"])
    assert text == "Tue 15 Dec: about 0.8 m at its roughest, 7am to 7pm. Wed 1.2 m, Thu 1.5 m."
    tile = water_tiles.waves_ahead_tile(s[0])
    assert "Waves forecast" in tile and "0.8" in tile and "doi.org/10.48670/moi-00055" in tile
    assert "safe" not in (tile + text).lower().replace("whether to swim", "") and "—" not in tile


def test_old_file_shows_nothing(monkeypatch, tmp_path):
    h, s = _attach(monkeypatch, tmp_path, {"today": True, "days_ahead": 0}, doc=_doc(age_h=49))
    assert h["state"] == "stale" and "waves_ahead" not in s[0]
    assert water_tiles.waves_ahead_tile(s[0]) == ""


def test_day_figure_is_the_roughest_daytime_hour():
    t0 = datetime(2026, 7, 1, 0, tzinfo=UTC)          # BST: 07:00 UK is 06:00 UTC
    times = [t0 + timedelta(hours=h) for h in range(24)]
    vals = np.full(24, 0.5)
    vals[5] = 3.0      # 06:00 UK, before the window
    vals[18] = 1.26    # 19:00 UK, the window's last hour
    s = wc.model_day_max(pd.DatetimeIndex(times).tz_localize(None), vals)
    assert list(s.values) == [1.3]
    spec = importlib.util.spec_from_file_location("make_waves_t", ROOT / "scripts" / "make_waves.py")
    mw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mw)
    assert mw.day_figures(times, vals) == {"2026-07-01": 1.3}


def test_measured_day_needs_enough_good_readings():
    t = pd.date_range("2026-01-10 07:00", "2026-01-10 19:00", freq="30min")          # GMT: UK = UTC, 25 readings
    v = np.linspace(0.5, 1.0, len(t))
    qc = np.ones(len(t), int)
    assert wc.measured_day_max(t, v, qc).iloc[0] == 1.0
    qc[:6] = 4                                                                      # 19 good: too few
    assert wc.measured_day_max(t, v, qc).empty


def test_close_enough_is_0_3_m_or_a_quarter():
    assert list(wc.close([1.0, 1.0, 2.5, 2.6], [0.7, 0.65, 2.0, 2.0])) == [True, False, True, False]


def test_frozen_buoys_and_points():
    b = json.loads((ROOT / "data/research/waves/buoys.v1.json").read_text())["buoys"]
    pts = json.loads((ROOT / "data/research/waves/points.v1.json").read_text())
    used = sorted(k for k, v in b.items() if v["used"])
    assert len(b) == 49 and len(used) == 36 and sorted(pts["buoys"]) == used and len(pts["beaches"]) == 368
