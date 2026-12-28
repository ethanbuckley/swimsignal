"""The wave files made from the Met Office's archive (scripts/waves_check/from_archive.py): the run, the hours, the format."""

import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "waves_check"))
import from_archive as fa  # noqa: E402

ISSUE = date(2026, 12, 16)
LAT, LON = np.arange(49.0, 57.0, 0.0135), np.arange(-7.0, 2.5, 0.03)


class Pool:
    def __init__(self, *_):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starmap(self, f, jobs):
        return [f(*j) for j in jobs]


def _run(monkeypatch, out, read, last=ISSUE):
    monkeypatch.setattr(fa, "read_day", read)
    monkeypatch.setattr(fa, "get_context", lambda _: type("C", (), {"Pool": Pool}))
    monkeypatch.setattr(sys, "argv", ["x", "--first", str(ISSUE), "--last", str(last), "--out", str(out)])
    return fa.main()


def _sea(run, day):
    """Each day's height is its days from the run, highest at 13:00."""
    times = [datetime(day.year, day.month, day.day, h, tzinfo=UTC) for h in range(7, 20)]
    peak = np.array([1.0 if t.hour == 13 else 0.0 for t in times])
    return LAT, LON, times, ((day - run).days + peak)[:, None, None] * np.ones((1, len(LAT), len(LON)))


def test_a_days_file_holds_the_run_of_the_day_before_in_make_waves_shape(monkeypatch, tmp_path):
    assert _run(monkeypatch, tmp_path, _sea) == 0
    doc = json.loads((tmp_path / "waves_2026-12-16.json").read_text())
    assert doc["run"].startswith("2026-12-15T00:00") and len(doc["beaches"]) == 368 and len(doc["buoys"]) == 36
    want = {str(ISSUE + timedelta(days=k)): float(k + 2) for k in range(6)}
    assert all(v == want for g in ("beaches", "buoys") for v in doc[g].values())


def test_a_run_the_archive_lacks_gives_no_file_and_the_others_go_on(monkeypatch, tmp_path):
    def read(run, day):
        if run == date(2026, 12, 15):
            raise FileNotFoundError("gone")
        return _sea(run, day)
    assert _run(monkeypatch, tmp_path, read, ISSUE + timedelta(days=1)) == 1
    assert [p.name for p in tmp_path.iterdir()] == ["waves_2026-12-17.json"]


def test_the_address_names_the_run_and_the_day():
    assert fa.url(date(2026, 12, 15), date(2026, 12, 18)).endswith("/2026/12/15/T0000Z/level1_wave_amm15_NWS_WAV_b20261215_hi20261218.nc")
