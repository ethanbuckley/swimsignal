"""src/dipcast/hourly.py: the hourly weather's files (docs/HOURLY-CONDITIONS-2026-12.md). No request is made here."""

import json
import time
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from dipcast import hourly as h

NOW = datetime(2026, 12, 21, 23, 20, tzinfo=UTC)
A, B = {"id": "a", "lat": 54.40, "lon": -2.94}, {"id": "b", "lat": 53.93189, "lon": -1.81618}


class Files:
    """A bucket whose every value names its model and hour: the 2 km files stop 40 hours ahead."""

    def __init__(self, missing=()):
        self.missing, self.start = missing, int(NOW.timestamp()) // 3600

    def meta(self, model):
        return {"chunk_time_length": 70, "last_run_initialisation_time": int(NOW.timestamp()) - 7200}

    def open(self, path):
        _, model, var, name = path.split("/")
        if var in self.missing:
            raise FileNotFoundError(path)
        first = int(name[6:-3]) * 70

        class F:
            def __getitem__(_, at):
                hours = np.arange(first, first + 70)[at[2]].astype(float) - self.start
                if model == h.GLOBAL:
                    return np.full(len(hours), 20.0)
                return np.where(hours < 40, 10.0 if var != "precipitation_probability" else 33.0, np.nan)
        return F()


def test_every_figure_of_an_hour_comes_from_one_model():
    doc = h.fetch([(A["lat"], A["lon"]), (B["lat"], B["lon"])], NOW, Files())
    assert doc["coarse_from"] == 39 and doc["hours"] == 144 and len(doc["cells"]) == 2      # the rain of hour 39 is hour 40's
    c = next(iter(doc["cells"].values()))
    assert set(c["wind"][:39]) == {36} and set(c["wind"][39:]) == {72}      # metres a second to km/h
    assert set(c["rain"][:39]) == {10.0} and set(c["rain"][39:]) == {20.0}
    assert c["uv"][38] == 10.0 and set(c["uv"][39:]) == {None} and c["chance"][60] is None


def test_the_gust_is_the_winds_own_hour_and_the_rain_is_the_hour_after():
    """The files' gust goes with the wind of the same time. Read an hour late, it was below the wind as the wind rose."""
    class Rising(Files):
        def open(self, path):
            first, start = int(path.split("/")[-1][6:-3]) * 70, self.start

            class F:
                def __getitem__(_, at):
                    return np.arange(first, first + 70)[at[2]].astype(float) - start
            return F()
    c = next(iter(h.fetch([(A["lat"], A["lon"])], NOW, Rising())["cells"].values()))
    assert c["gust"] == c["wind"] == [round(3.6 * k) for k in range(h.HOURS)]
    assert c["rain"] == [float(k + 1) for k in range(h.HOURS)]


def test_too_few_hours_is_a_failed_answer():
    with pytest.raises(ValueError, match="fewer than"):
        h.fetch([(A["lat"], A["lon"])], NOW, Files(missing=("wind_speed_10m",)))


def test_a_place_off_the_grid_has_no_file(tmp_path):
    assert h.grid_cell(0, 0) is None and h.grid_cell(54.9, -2.5) is not None
    got = h.write(tmp_path / "o", [A, {"id": "far", "lat": 0.0, "lon": 0.0}], tmp_path / "c.json", NOW, lambda p, n: h.fetch(p, n, Files()))
    assert got["files"] == 1 and [f.name for f in (tmp_path / "o").iterdir()] == ["a.json"]
    d = json.loads((tmp_path / "o" / "a.json").read_text())
    assert d["schema"] == h.SCHEMA and d["id"] == "a" and "CC BY-SA 4.0" in d["credit"] and len(d["light"]) == 7
    assert all(len(v) == d["hours"] for v in d["hourly"].values())


def test_a_kept_answer_is_used_while_fresh_and_stands_when_a_read_fails(tmp_path):
    cache, asked = tmp_path / "c.json", []

    def ask(p, n):
        asked.append(n)
        if len(asked) > 1:
            raise OSError("no answer")
        return h.fetch(p, n, Files())
    go = lambda hours, spots=(A,): h.write(tmp_path / "o", list(spots), cache, NOW + timedelta(hours=hours), ask)
    assert go(0)["files"] == 1 and go(2)["files"] == 1 and len(asked) == 1
    assert go(2, (A, B))["files"] == 1 and len(asked) == 2      # a new place asks again; its failure leaves the others
    assert go(5)["files"] == 1 and len(asked) == 3
    assert go(25) == {"files": 0} and not (tmp_path / "o").exists()      # too old to show, and no old file is left


def test_nothing_that_goes_wrong_reaches_the_build(tmp_path):
    (tmp_path / "c.json").write_text("not json")
    assert h.write(tmp_path / "o", [A], tmp_path / "c.json", NOW, lambda p, n: {"made_at": "x"})["files"] == 0


def test_a_slow_bucket_is_given_up():
    with pytest.raises(TimeoutError):
        h.Bucket(time.monotonic() - 1).size("x")
