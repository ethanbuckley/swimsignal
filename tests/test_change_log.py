"""The log of what the sources changed (src/dipcast/change_log.py): the first value and the day it was first seen are
kept, a correction is a new row beside it, and nothing in it can stop a build or ask a source for anything."""

import json
import shutil
import socket
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from dipcast import change_log as C

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 7, 10, 12, tzinfo=UTC)
RAIN, LOW = "abc-rainfall-t-86400-mm-qualified", "abc-level-min-86400-m-qualified"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("the change log asked for something")
    monkeypatch.setattr(socket.socket, "connect", refuse)


def put(state, samples=None, days=None, asked=T0):
    if samples is not None:
        d = pd.DataFrame(samples, columns=["bw_id", "sample_time", "ecoli", "ecoli_qual"])
        d["sample_time"] = pd.to_datetime(d["sample_time"], utc=True).dt.tz_convert("Europe/London")
        d.assign(name="n", kind="river", source="archive").to_parquet(state / "ecoli_samples.parquet", index=False)
        (state / "ecoli_samples_status.json").write_text(json.dumps({"checked_at": asked.isoformat(), "all_failed": False}))
    if days is not None:
        (state / "store.json").write_text(json.dumps({"asked_at": asked.timestamp(), "days": days}))


def run(state, now=T0):
    return C.run("abc1234", now, state, state / "store.json")


def what(name, state):
    d = C.read(name, state)
    d = d[d["what"] != "check"]
    return [(r.what, r.id, r.at, None if pd.isna(r.was) else r.was, None if pd.isna(r.now) else r.now) for r in d.itertuples()]


def test_first_changed_and_gone_samples(tmp_path):
    a, b, c = ("p1", "2026-07-01T10:00Z", 100.0, "="), ("p1", "2026-07-08T10:00Z", 40.0, "<"), ("p2", "2026-07-08T09:00Z", 7.0, "=")
    put(tmp_path, [a])
    run(tmp_path)
    assert what("samples", tmp_path) == [("held", "p1", "2026-07-01T10:00:00Z", None, 100.0)]
    put(tmp_path, [a, b, c])
    run(tmp_path, T0 + timedelta(days=1))
    run(tmp_path, T0 + timedelta(days=1, hours=3))       # nothing new: no row
    put(tmp_path, [(*a[:2], 130.0, "="), c])
    run(tmp_path, T0 + timedelta(days=2))
    assert what("samples", tmp_path)[1:] == [
        ("first", "p1", "2026-07-08T10:00:00Z", None, 40.0), ("first", "p2", "2026-07-08T09:00:00Z", None, 7.0),
        ("changed", "p1", "2026-07-01T10:00:00Z", 100.0, 130.0), ("gone", "p1", "2026-07-08T10:00:00Z", 40.0, None)]
    d = C.read("samples", tmp_path)
    assert d.loc[d["now"] == 40, "note"].tolist() == ["<"] and d["seen_at"].is_monotonic_increasing


def test_a_less_than_sign_that_changes_is_a_change(tmp_path):
    put(tmp_path, [("p1", "2026-07-01T10:00Z", 10.0, "<")])
    run(tmp_path)
    put(tmp_path, [("p1", "2026-07-01T10:00Z", 10.0, "=")])
    run(tmp_path, T0 + timedelta(days=1))
    assert what("samples", tmp_path)[-1] == ("changed", "p1", "2026-07-01T10:00:00Z", 10.0, 10.0)


def test_a_new_season_does_not_call_last_years_samples_gone(tmp_path):
    put(tmp_path, [("p1", "2026-07-01T10:00Z", 10.0, "=")])
    run(tmp_path)
    put(tmp_path, [("p1", "2027-05-20T10:00Z", 20.0, "=")])
    run(tmp_path, datetime(2027, 5, 25, tzinfo=UTC))
    assert [w[0] for w in what("samples", tmp_path)] == ["held", "first"]


def test_gauge_days_and_levels_are_kept_apart_and_checks_once(tmp_path):
    put(tmp_path, days={RAIN: {"2026-07-08": 3.2}, LOW: {"2026-07-08": 0.41}})
    run(tmp_path)
    later = T0 + timedelta(hours=13)
    put(tmp_path, days={RAIN: {"2026-07-08": 4.0, "2026-07-09": 0.0}, LOW: {"2026-07-08": 0.41}}, asked=later)
    run(tmp_path, later)
    run(tmp_path, later + timedelta(hours=3))
    assert what("gauges", tmp_path) == [("held", RAIN, "2026-07-08", None, 3.2), ("changed", RAIN, "2026-07-08", 3.2, 4.0), ("first", RAIN, "2026-07-09", None, 0.0)]
    assert what("levels", tmp_path) == [("held", LOW, "2026-07-08", None, 0.41)]
    for name in ("gauges", "levels"):
        d = C.read(name, tmp_path)
        assert d.loc[d["what"] == "check", "at"].tolist() == ["2026-07-10T12:00:00Z", "2026-07-11T01:00:00Z"]


def test_a_gauge_new_to_the_log_brings_its_past_as_held(tmp_path):
    put(tmp_path, days={RAIN: {"2026-07-08": 3.2}})
    run(tmp_path)
    put(tmp_path, days={RAIN: {"2026-07-08": 3.2}, "new-rainfall": {"2026-05-01": 1.0, "2026-07-09": 2.0}})
    run(tmp_path, T0 + timedelta(days=1))
    assert what("gauges", tmp_path)[1:] == [("held", "new-rainfall", "2026-05-01", None, 1.0), ("first", "new-rainfall", "2026-07-09", None, 2.0)]


def test_the_log_carries_on_across_months(tmp_path):
    put(tmp_path, days={RAIN: {"2026-07-08": 3.2}})
    run(tmp_path)
    put(tmp_path, days={RAIN: {"2026-07-08": 3.3}})
    run(tmp_path, T0 + timedelta(days=30))
    assert sorted(p.name for p in tmp_path.glob("changes-gauges-*")) == ["changes-gauges-2026-07.parquet", "changes-gauges-2026-08.parquet"]
    assert what("gauges", tmp_path)[-1] == ("changed", RAIN, "2026-07-08", 3.2, 3.3)


def test_nothing_stops_a_build_and_a_broken_file_is_left_alone(tmp_path):
    assert run(tmp_path)["samples"] == {"rows": 0, "why": "no samples kept"}
    put(tmp_path, [("p1", "2026-07-01T10:00Z", 10.0, "=")], {RAIN: {"2026-07-08": 3.2}})
    bad = tmp_path / "changes-samples-2026-06.parquet"
    bad.write_bytes(b"not parquet")
    out = run(tmp_path)
    assert "warning" in out["samples"] and out["gauges"]["gauges"]["rows"] == 2
    assert bad.read_bytes() == b"not parquet" and len(list(tmp_path.glob("changes-samples-*"))) == 1
    (tmp_path / "store.json").write_text("{")
    assert "warning" in run(tmp_path)["gauges"]
    assert "warning" in C.log_spills(pd.DataFrame({"x": [1]}), pd.DataFrame({"x": [1]}), T0, tmp_path)


def test_a_log_far_over_its_usual_size_stops_growing(tmp_path, monkeypatch):
    put(tmp_path, days={RAIN: {"2026-07-08": 3.2}})
    run(tmp_path)
    monkeypatch.setattr(C, "MAX_BYTES", 10)
    put(tmp_path, days={RAIN: {"2026-07-08": 9.9}})
    assert "warning" in run(tmp_path, T0 + timedelta(days=1))["gauges"]
    assert len(what("gauges", tmp_path)) == 1


def poll(rows):
    d = pd.DataFrame(rows, columns=["site_id", "status", "latest_event_start", "latest_event_end"])
    for c in d.columns[2:]:
        d[c] = pd.to_datetime(d[c], utc=True, format="ISO8601")
    return d.assign(company="Water Co", fetched_at=pd.Timestamp(T0))


def test_a_spill_time_given_again_as_another_time(tmp_path):
    d = "2026-07-09T"
    old = poll([("end", 0, d + "01:00Z", d + "02:00Z"), ("start", 0, d + "01:00Z", d + "02:00Z"), ("digits", 0, d + "01:00Z", d + "02:00:10.500Z"),
                ("next", 0, d + "01:00Z", d + "02:00Z"), ("stops", 1, d + "01:00Z", None), ("down", 0, d + "01:00Z", d + "02:00Z")])
    new = poll([("end", 0, d + "01:00Z", d + "02:30Z"), ("start", 0, d + "00:30Z", d + "02:00Z"), ("digits", 0, d + "01:00Z", d + "02:00:10Z"),
                ("next", 0, d + "05:00Z", d + "06:00Z"), ("stops", 0, d + "01:00Z", d + "03:00Z"), ("down", -3, d + "01:00Z", d + "09:00Z")])
    assert C.log_spills(new, old, T0, tmp_path)["changed"] == 2
    got = C.read("spills", tmp_path)
    sec = lambda t: pd.Timestamp(d + t).timestamp()
    assert [(r.id, r.kind, r.at, r.was, r.now) for r in got.itertuples()] == [
        ("start", "spill_start", d + "02:00:00Z", sec("01:00Z"), sec("00:30Z")), ("end", "spill_stop", d + "01:00:00Z", sec("02:00Z"), sec("02:30Z"))]
    assert C.log_spills(new, None, T0, tmp_path)["rows"] == 0


def test_the_workflow_keeps_every_month_in_the_release():
    text = (ROOT / ".github" / "workflows" / "site.yml").read_text()
    assert "for f in state/changes-*.parquet" in text


def test_a_lost_cache_restored_from_the_release_goes_on_from_there(tmp_path):
    put(tmp_path, days={RAIN: {"2026-07-08": 3.2}})
    run(tmp_path)
    back = tmp_path / "restored"
    back.mkdir()
    shutil.copy(next(tmp_path.glob("changes-gauges-*")), back)
    put(back, days={RAIN: {"2026-07-08": 3.2, "2026-07-09": 1.0}})
    run(back, T0 + timedelta(days=1))
    assert [w[0] for w in what("gauges", back)] == ["held", "first"]
