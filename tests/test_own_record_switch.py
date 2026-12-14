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


SITE_YML = ROOT / ".github" / "workflows" / "site.yml"
BUILD_STEP = "      - name: Build forecasts and site"
SWITCH_LINE = "          DIPCAST_OWN_RECORD: ${{ vars.DIPCAST_OWN_RECORD }}"


def _env_of(step: str, text: str) -> list[str]:
    """The lines of `step`'s env block in a workflow: from its "env:" to the next line indented no deeper."""
    lines = text.splitlines()
    i = lines.index(step)
    end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("      - name:")), len(lines))
    k = next(j for j in range(i + 1, end) if lines[j] == "        env:")
    out = []
    for line in lines[k + 1:end]:
        if line.strip() and len(line) - len(line.lstrip()) <= 8:
            break
        out.append(line)
    return out


def test_the_switch_is_named_only_in_the_build_steps_env():
    """Switched on 14 Dec 2026 (Ethan): the repository variable reaches the build through one line of site.yml's
    "Build forecasts and site" env, and nothing else in the repository names or sets it. Deleting the variable
    switches it off; the line can stay."""
    files = [*(ROOT / ".github").rglob("*.yml"), *(ROOT / "scripts").rglob("*.sh"), *ROOT.glob("*/wrangler.toml")]
    assert SITE_YML in files
    for f in files:
        if f != SITE_YML:
            assert "DIPCAST_OWN_RECORD" not in f.read_text(), f
    text = SITE_YML.read_text()
    named = [line for line in text.splitlines() if "DIPCAST_OWN_RECORD" in line]
    assert named == [SWITCH_LINE], named
    assert SWITCH_LINE in _env_of(BUILD_STEP, text)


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


def test_method_page_off_is_as_before_and_on_names_the_companies(monkeypatch):
    import build_site as bs
    page = (ROOT / "src" / "dipcast" / "pages" / "methods.html").read_text()
    assert page.count(bs.OWN_RECORD_MARK) == 1
    monkeypatch.setattr(config, "OWN_RECORD_SETTING", "")
    off = bs.with_own_record(page)
    assert off == page.replace(bs.OWN_RECORD_MARK, bs.OWN_RECORD_UU)
    assert "that refit is the model the site runs. For United Utilities' overflows the forecast is also moved towards " \
           "each one's own record.</p>" in off      # the words before the marker, unchanged
    monkeypatch.setattr(config, "OWN_RECORD_SETTING", "1")
    on = bs.with_own_record(page)
    assert ("For the overflows of United Utilities, Severn Trent Water, Southern Water and Yorkshire Water the forecast "
            "is also moved") in on
    assert "OWN-RECORD-2026-12.md" in on and bs.OWN_RECORD_MARK not in on
    monkeypatch.setattr(config, "OWN_RECORD_SETTING", "yorkshire")
    one = bs.with_own_record(page)
    assert "For the overflows of United Utilities and Yorkshire Water" in one and "For Yorkshire Water, that record" in one
    with pytest.raises(ValueError):
        bs.with_own_record(on)
