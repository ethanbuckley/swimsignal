import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_site  # noqa: E402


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
