"""The own-record switch (model/own_record.py): off by default, limited to the companies the read supports, nothing in
the repository sets it, and an untested offsets file is never applied."""

import csv
import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from dipcast import config
from dipcast.model import own_record as o

ROOT = Path(__file__).resolve().parents[1]
FROZEN_SHA = "adee2ce25e464a0213c53e5c52e4c47cf83a9a38103be1d633f6502a91ffd956"   # #948's offsets


@pytest.fixture(autouse=True)
def _fresh():
    o.clear_cache()
    yield
    o.clear_cache()


def test_nothing_in_the_repository_switches_it_on():
    files = [*(ROOT / ".github").rglob("*.yml"), *(ROOT / "scripts").rglob("*.sh"), *ROOT.glob("*/wrangler.toml")]
    assert files
    for f in files:
        assert "DIPCAST_OWN_RECORD" not in f.read_text(), f


def test_off_by_default(monkeypatch):
    monkeypatch.setattr(config, "OWN_RECORD_SETTING", "")
    assert o.switch_companies() == ()
    model = SimpleNamespace(site_offset={"UUP00001": 0.3})
    assert o.apply(model) is model
    assert o.stamp() == ""


@pytest.mark.parametrize("setting, want", [
    ("", ()), ("0", ()), (" ", ()),
    ("1", o.SUPPORTED),
    ("yorkshire, southern", ("Southern Water", "Yorkshire Water")),
    ("Severn Trent Water", ("Severn Trent Water",)),
    ("thames,wessex,United Utilities", ()),          # tested, not supported on their own: left out
    ("Yorkshire Water,Thames Water", ("Yorkshire Water",)),
])
def test_limited_to_the_supported_companies(setting, want):
    assert o.switch_companies(setting) == want


def test_the_build_reads_the_frozen_offsets():
    assert hashlib.sha256(o.OFFSETS.read_bytes()).hexdigest() == o.OFFSETS_SHA
    frozen = ROOT / "docs" / "OWN-RECORD-2026-12-offsets.csv"
    assert hashlib.sha256(frozen.read_bytes()).hexdigest() == FROZEN_SHA
    with frozen.open(newline="") as f:
        want = [[r["site_id"], r["company"], r["off_c1_own"]] for r in csv.DictReader(f)]
    with o.OFFSETS.open(newline="") as f:
        got = list(csv.reader(f))
    assert got[0] == ["site_id", "company", "off_c1_own"] and got[1:] == want


def test_on_adds_c1_for_covered_overflows_only(monkeypatch):
    monkeypatch.setattr(config, "OWN_RECORD_SETTING", "yorkshire")
    off = o.offsets(("Yorkshire Water",))
    assert off and all(k.startswith("YWS") for k in off)
    model = SimpleNamespace(site_offset={"UUP00001": 0.3})
    m = o.apply(model)
    assert m is not model and model.site_offset == {"UUP00001": 0.3}    # production's model is not changed
    assert m.site_offset["UUP00001"] == 0.3 and len(m.site_offset) == len(off) + 1
    assert o.stamp() == ";own=c1-v1:Yorkshire"


def test_production_offset_is_kept_not_stacked(monkeypatch):
    monkeypatch.setattr(config, "OWN_RECORD_SETTING", "1")
    sid = next(iter(o.offsets(o.SUPPORTED)))
    m = o.apply(SimpleNamespace(site_offset={sid: 0.0}))
    assert m.site_offset[sid] == 0.0


def test_an_untested_file_turns_it_off(monkeypatch, tmp_path):
    bad = tmp_path / "offsets.csv"
    bad.write_text("site_id,company,off_c1_own\nYWS00001,Yorkshire Water,5.0\n")
    monkeypatch.setattr(o, "OFFSETS", bad)
    monkeypatch.setattr(config, "OWN_RECORD_SETTING", "1")
    model = SimpleNamespace(site_offset={})
    assert o.apply(model) is model and o.stamp() == ""
