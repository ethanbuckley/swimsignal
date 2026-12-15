"""The build's last good file (15 Dec 2026): when the `sea-temp` release has no usable file, the sea temperature and
the wave forecast come from the newest file the build kept in its state folder, under the same 48-hour rule, with the
file's day said and no day shown at a lead the page does not already use (sea_temp.fresh_or_kept)."""

import json
from datetime import UTC, datetime, timedelta

from dipcast import sea_temp, water_tiles, waves_ahead

NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)                 # Tue 8 Dec, before nothing in particular
CHECKED = next(iter(sea_temp.waters()))
URL = "https://example.invalid/sea_temp.json"


def sea_doc(fetched, days=None):
    days = days or {f"2026-12-{d:02d}": 10.0 + d / 10 for d in range(7, 14)}
    return {"fetched_at": fetched.isoformat(), "sites": {CHECKED: days}}


def empty_release(u):
    raise OSError("404: the release has no file")


def attach_sea(keep, fetch, now=NOW):
    s = [{"id": CHECKED}]
    return sea_temp.attach(s, now, source=URL, fetch=fetch, keep=keep), s


def test_a_good_file_is_kept_and_used_when_the_release_is_empty(monkeypatch, tmp_path):
    monkeypatch.delenv(sea_temp.AHEAD_ENV, raising=False)
    keep = tmp_path / "state" / sea_temp.KEPT_NAME
    yesterday = sea_doc(datetime(2026, 12, 7, 6, 30, tzinfo=UTC))
    h, s = attach_sea(keep, lambda u: json.dumps(yesterday), now=datetime(2026, 12, 7, 9, 0, tzinfo=UTC))
    assert h["from"] == "release" and json.loads(keep.read_text()) == yesterday
    h, s = attach_sea(keep, empty_release)
    assert h["state"] == "shown" and h["from"] == "kept" and h["issued"] == "2026-12-07"
    st = s[0]["sea_temp"]
    assert st["issued"] == "2026-12-07" and st["days"][0][0] == "2026-12-08"
    # Up to five days counted from the file's own day (7 Dec): 8 to 11 Dec, never 12 Dec.
    assert [d for d, _ in st["days"]] == ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]
    line = sea_temp.line(st)
    assert "off this beach, as its forecast stood on Mon 7 Dec; not measured at the beach" in line
    assert "as its forecast stood on Mon 7 Dec" in json.loads(sea_temp.day_data(st))["what"]


def test_the_tile_face_names_the_files_day(monkeypatch, tmp_path):
    monkeypatch.delenv(sea_temp.AHEAD_ENV, raising=False)
    # The sheet's line comes from the coverage record, which needs a whole site; the face is what is checked here.
    monkeypatch.setattr(water_tiles, "coastal_sea_line", lambda site, snapshot: sea_temp.line(site["sea_temp"]))
    keep = tmp_path / sea_temp.KEPT_NAME
    keep.write_text(json.dumps(sea_doc(datetime(2026, 12, 7, 6, 30, tzinfo=UTC))))
    _, s = attach_sea(keep, empty_release)
    s[0]["sea_temp"]["km"] = 0.5
    face = water_tiles.sea_tile(s[0], {}, NOW)
    assert "From its forecast of Mon 7 Dec." in face
    _, s = attach_sea(None, lambda u: json.dumps(sea_doc(NOW - timedelta(hours=2))))
    s[0]["sea_temp"]["km"] = 0.5
    assert "From its forecast" not in water_tiles.sea_tile(s[0], {}, NOW)
    assert "as its forecast stood" not in sea_temp.line(s[0]["sea_temp"])


def test_a_kept_file_over_48_hours_old_shows_nothing(monkeypatch, tmp_path):
    keep = tmp_path / sea_temp.KEPT_NAME
    keep.write_text(json.dumps(sea_doc(NOW - timedelta(hours=49))))
    h, s = attach_sea(keep, empty_release)
    assert h["state"] == "unavailable" and "sea_temp" not in s[0]
    h, s = attach_sea(keep, lambda u: json.dumps(sea_doc(NOW - timedelta(hours=50))))
    assert h["state"] == "stale" and "sea_temp" not in s[0]


def test_the_newer_file_wins_and_the_kept_one_is_not_overwritten_by_an_older(monkeypatch, tmp_path):
    monkeypatch.delenv(sea_temp.AHEAD_ENV, raising=False)
    keep = tmp_path / sea_temp.KEPT_NAME
    newer = sea_doc(NOW - timedelta(hours=2))
    keep.write_text(json.dumps(newer))
    # The release holds the day before's file (an old one put back after a failed swap).
    h, s = attach_sea(keep, lambda u: json.dumps(sea_doc(NOW - timedelta(hours=26))))
    assert h["from"] == "kept" and "issued" not in s[0]["sea_temp"]
    assert json.loads(keep.read_text()) == newer


def test_checked_days_from_an_older_file_stop_at_the_checked_lead(monkeypatch, tmp_path):
    """With DIPCAST_SEA_TEMP_AHEAD on, SEA-LEADS passed days 1 and 2. From the day before's file today is day 1, so
    only tomorrow (day 2) follows it."""
    monkeypatch.setenv(sea_temp.AHEAD_ENV, "1")
    keep = tmp_path / sea_temp.KEPT_NAME
    keep.write_text(json.dumps(sea_doc(datetime(2026, 12, 7, 6, 30, tzinfo=UTC))))
    _, s = attach_sea(keep, empty_release)
    assert [d for d, _ in s[0]["sea_temp"]["days"]] == ["2026-12-08", "2026-12-09"]


def test_an_unwritable_state_folder_never_stops_the_figure(monkeypatch, tmp_path):
    monkeypatch.delenv(sea_temp.AHEAD_ENV, raising=False)
    blocker = tmp_path / "file"
    blocker.write_text("")
    h, s = attach_sea(blocker / sea_temp.KEPT_NAME, lambda u: json.dumps(sea_doc(NOW - timedelta(hours=2))))
    assert h["state"] == "shown" and "sea_temp" in s[0]


# Waves: today from the day before's file is a day-1 forecast, which the check has not passed.

WNOW = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)


def wave_doc(fetched):
    days = {"2026-12-14": 0.4, "2026-12-15": 0.8, "2026-12-16": 1.2, "2026-12-17": 1.5}
    return {"fetched_at": fetched.isoformat(), "beaches": {"b1": days}, "beaches_km": {"b1": 0.9}}


def attach_waves(monkeypatch, tmp_path, days_ahead, fetch, keep):
    monkeypatch.setenv(waves_ahead.ENV, "1")
    p = tmp_path / "passed.json"
    p.write_text(json.dumps({"today": True, "days_ahead": days_ahead}))
    s = [{"id": "b1"}]
    return waves_ahead.attach(s, WNOW, source="https://example.invalid/w.json", fetch=fetch, passed_path=p,
                              keep=keep), s


def test_waves_from_the_day_befores_file_wait_for_day_1_to_pass(monkeypatch, tmp_path):
    keep = tmp_path / waves_ahead.KEPT_NAME
    keep.write_text(json.dumps(wave_doc(datetime(2026, 12, 14, 6, 30, tzinfo=UTC))))
    h, s = attach_waves(monkeypatch, tmp_path, 0, empty_release, keep)
    assert h["from"] == "kept" and h["shown"] == 0 and "waves_ahead" not in s[0]
    # The same holds for the release's own file before the morning's run (an overnight build).
    h, s = attach_waves(monkeypatch, tmp_path, 0,
                        lambda u: json.dumps(wave_doc(datetime(2026, 12, 14, 6, 30, tzinfo=UTC))), None)
    assert h["shown"] == 0 and "waves_ahead" not in s[0]


def test_waves_from_a_kept_file_once_day_1_passes(monkeypatch, tmp_path):
    keep = tmp_path / waves_ahead.KEPT_NAME
    keep.write_text(json.dumps(wave_doc(datetime(2026, 12, 14, 6, 30, tzinfo=UTC))))
    h, s = attach_waves(monkeypatch, tmp_path, 1, empty_release, keep)
    assert s[0]["waves_ahead"]["days"] == [["2026-12-15", 0.8]]
    assert waves_ahead.line(s[0]["waves_ahead"]).endswith("As the forecast stood on Mon 14 Dec.")


def test_waves_keep_the_release_file(monkeypatch, tmp_path):
    keep = tmp_path / waves_ahead.KEPT_NAME
    doc = wave_doc(WNOW - timedelta(hours=2))
    h, s = attach_waves(monkeypatch, tmp_path, 0, lambda u: json.dumps(doc), keep)
    assert h["from"] == "release" and json.loads(keep.read_text()) == doc
    assert s[0]["waves_ahead"]["days"] == [["2026-12-15", 0.8]] and "issued" not in s[0]["waves_ahead"]
