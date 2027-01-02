"""A native crash in a weather read must not end the site build, and must be said (src/dipcast/apart.py)."""
import ctypes
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest

from dipcast import apart, coast_hours, hourly


def double(x):
    return 2 * x


def segfault(*_):
    ctypes.string_at(0)   # reads address 0: a real segmentation fault


def segfault_once(mark):
    if not os.path.exists(mark):
        Path(mark).touch()
        segfault()
    return "second try"


def fails(mark):
    Path(mark).open("a").write("x")
    raise ValueError("no")


@pytest.fixture(autouse=True)
def child_can_import_these(monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).parent))


def test_answer_comes_back():
    notes = []
    assert apart.call(double, 21, timeout=60, notes=notes) == 42 and notes == []


def test_a_crash_is_tried_again_and_noted(tmp_path):
    notes = []
    assert apart.call(segfault_once, str(tmp_path / "m"), timeout=60, notes=notes) == "second try"
    assert len(notes) == 1 and "signal 11" in notes[0]


def test_two_crashes_raise():
    notes = []
    with pytest.raises(apart.Crashed):
        apart.call(segfault, timeout=60, notes=notes)
    assert len(notes) == 2


def test_an_ordinary_error_is_not_tried_again(tmp_path):
    with pytest.raises(RuntimeError, match="ValueError: no"):
        apart.call(fails, str(tmp_path / "m"), timeout=60, notes=[])
    assert (tmp_path / "m").read_text() == "x"


def test_hourly_weather_that_crashes_twice_is_said_and_does_not_end_the_build(tmp_path, monkeypatch):
    monkeypatch.setattr(hourly, "fetch", segfault)
    health = hourly.write(tmp_path / "out", [{"id": "a", "lat": 51.5, "lon": -1.0}], tmp_path / "cache.json",
                          datetime(2027, 1, 1, tzinfo=UTC))
    assert health["files"] == 0 and "try 2 of 2" in health["note"]


def test_sea_and_wind_that_crash_leave_a_note_not_a_dead_build(tmp_path):
    doc = coast_hours.read_apart(tmp_path / "c.json", datetime(2027, 1, 1, tzinfo=UTC), read=segfault)
    assert "try 2 of 2" in doc["note"] and "Crashed" in doc["note"]
