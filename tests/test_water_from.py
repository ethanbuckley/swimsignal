import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_site  # noqa: E402
import water_from  # noqa: E402


def test_off_by_default_leaves_no_folder(tmp_path):
    (tmp_path / "water-from").mkdir()
    assert build_site.write_water_from(tmp_path, on=False) == 0
    assert not (tmp_path / "water-from").exists()


def test_on_copies_the_page_and_each_place(tmp_path):
    n = build_site.write_water_from(tmp_path, on=True)
    assert n >= 1
    out = tmp_path / "water-from"
    assert (out / "index.html").is_file() and (out / "water.js").is_file()
    assert (out / "data" / "bw-uke4100-08901.v1.json").is_file() and (out / "data" / "bw-uke4100-08901.webp").is_file()


def test_the_data_carries_the_advice_the_place_page_has(tmp_path):
    rating = {"class": "poor", "year": 2026}
    build_site.write_water_from(tmp_path, on=True, results=[{"id": "bw-uke4100-08901", "classification": rating}])
    doc = json.loads((tmp_path / "water-from" / "data" / "bw-uke4100-08901.v1.json").read_text())
    assert doc["spot"] == {"classification": rating, "official": None, "local_advice": None}


def test_a_place_with_a_page_is_marked_so_its_own_page_links_there():
    results = [{"id": "bw-uke4100-08901"}, {"id": "avon-warleigh-weir"}]
    assert build_site.attach_water_from(results, on=True) == 1
    assert results[0]["water_from"] is True and "water_from" not in results[1]
    assert build_site.attach_water_from([{"id": "bw-uke4100-08901"}], on=False) == 0


def series(peak_at, peak, hours=200, base=0.4):
    """Hourly levels from 20 December: flat, then a two-day rise and fall round the peak."""
    t0 = datetime(2026, 12, 20, tzinfo=UTC)
    return {t0 + timedelta(hours=h): base + (peak - base) * max(0, 1 - abs(h - peak_at) / 24) for h in range(hours)}


def test_a_big_rise_is_found_once_its_three_days_are_over():
    vals = series(peak_at=98, peak=2.1)   # peak at 02:00 on 24 December
    later = datetime(2026, 12, 30, tzinfo=UTC)
    assert water_from.find_rise(vals, 0.3, 1.8, None, later) == datetime(2026, 12, 22, tzinfo=UTC)
    assert water_from.find_rise(vals, 0.3, 1.8, None, datetime(2026, 12, 24, 12, tzinfo=UTC)) is None   # not over yet
    assert water_from.find_rise(series(98, 1.7), 0.3, 1.8, None, later) is None   # stayed inside its usual range
    assert water_from.find_rise(vals, None, None, None, later) is None


def test_the_fall_of_a_storm_already_recorded_is_not_a_new_one():
    vals = series(peak_at=98, peak=3.0)
    after = datetime(2026, 12, 24, 4, tzinfo=UTC)   # the river is still above its usual range, falling
    assert water_from.find_rise(vals, 0.3, 1.8, after, datetime(2026, 12, 30, tzinfo=UTC)) is None


def test_a_river_is_looked_at_once_a_day_and_a_failure_keeps_the_old_storm(tmp_path):
    class Broken:
        calls = 0

        def json(self, *a, **k):
            Broken.calls += 1
            raise OSError("no answer")

    doc = json.loads((build_site.WATER_FROM_DATA / "bw-uke4100-08901.v1.json").read_text())
    now = datetime(2027, 1, 2, 9, tzinfo=UTC)
    assert water_from.refresh([doc], tmp_path, now=now, src=Broken()) == 0
    assert water_from.refresh([doc], tmp_path, now=now, src=Broken()) == 0
    assert Broken.calls == 1
    assert water_from.newest(doc, tmp_path)["from"] == doc["storm"]["from"]


def test_a_place_with_no_storm_yet_has_no_page_and_no_link(tmp_path, monkeypatch):
    doc = json.loads((build_site.WATER_FROM_DATA / "bw-uke4100-08901.v1.json").read_text())
    del doc["storm"]
    data = tmp_path / "data"
    data.mkdir()
    (data / "bw-uke4100-08901.v1.json").write_text(json.dumps(doc))
    monkeypatch.setattr(build_site, "WATER_FROM_DATA", data)
    monkeypatch.setattr(build_site.config, "STATE", tmp_path / "state")
    assert build_site.write_water_from(tmp_path / "site", on=True) == 0
    assert build_site.attach_water_from([{"id": "bw-uke4100-08901"}], on=True) == 0
