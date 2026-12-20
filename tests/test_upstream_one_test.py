"""UPSTREAM-1's single test read (scripts/upstream_one_test.py): it refuses changed frozen files, changed code and
any request outside the test years. Sends nothing."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import upstream_one_test as t  # noqa: E402


def test_the_committed_frozen_file_and_code_pass_the_check():
    doc = t.check_frozen()
    assert doc["rules"]["rise_window_h"] == 3.0 and doc["d_h"] == 1.5
    assert len(t.eligible(doc)) == 12 and len(t.measures(t.eligible(doc))) == 23


def test_a_changed_frozen_file_is_refused(tmp_path):
    f = tmp_path / "f.json"
    f.write_text(t.FROZEN.read_text().replace('"d_h": 1.5', '"d_h": 1.0'))
    (tmp_path / "f.json.sha256").write_text(t.FROZEN.with_suffix(".json.sha256").read_text())
    with pytest.raises(SystemExit, match="frozen file changed"):
        t.check_frozen(f)


def test_changed_code_is_refused(tmp_path):
    code = tmp_path / "upstream_one.py"
    code.write_text((ROOT / "scripts" / "upstream_one.py").read_text() + "\n# edit\n")
    with pytest.raises(SystemExit, match="changed since the freeze"):
        t.check_frozen(code=code)


@pytest.mark.parametrize("a,b", [("2019-10-01", "2020-10-01"), ("2023-10-01", "2024-10-02"), ("2020-09-30", "2021-10-01")])
def test_requests_outside_the_test_years_are_refused(a, b):
    with pytest.raises(SystemExit, match="outside the test years"):
        t.guard_test_only("https://environment.data.gov.uk/hydrology/id/measures/x/readings.csv",
                          {"mineq-date": a, "max-date": b})


def test_requests_inside_are_allowed_and_only_readings():
    t.guard_test_only("https://x/readings.csv", {"mineq-date": "2020-10-01", "max-date": "2021-10-01"})
    with pytest.raises(SystemExit, match="only for readings"):
        t.guard_test_only("https://x/id/stations", {})
