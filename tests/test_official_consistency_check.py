"""scripts/check_official_consistency.py on small built sites, and the two surfaces it was written after: the river
pages' list of places and the organiser briefing."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import briefing as B
import check_official_consistency as C

from dipcast import river_pages as rp

ITEM = {"line": "Environment Agency: advice against bathing (harmful algae) since 19 Jun 2026", "publisher": "Environment Agency",
        "link": "https://example.org/x", "since": "2026-06-19", "checked": "2026-10-26", "state": "stale", "restricts": True}
BRIEF = "EA advice against bathing (harmful algae) · since 19 Jun · not re-checked since 26 Oct"


def site(tmp_path, **alerts_change):
    files = {
        "data/spots.json": {"spots": [{"id": "a", "official": [ITEM]}]},
        "data/spots-lite.json": {"spots": [{"id": "a", "official": [ITEM]}]},
        "data/alerts.json": {"spots": {"a": {"official": BRIEF, "official_restricts": True, **alerts_change}}},
        "river/index.json": {"places": {"a": ["river-x", "River X"]}},
    }
    for path, body in files.items():
        p = tmp_path / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(body))
    page = tmp_path / "river" / "river-x" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(f'<ul><li><a href="spot/a/">A</a><span class="o-tag">Official: {BRIEF}.</span></li></ul>')
    return page


def test_a_consistent_build_passes_and_each_gap_is_named(tmp_path):
    page = site(tmp_path)
    assert C.check(C.reader(str(tmp_path))) == ([], 1)
    page.write_text('<ul><li><a href="spot/a/">A</a><div>Low risk</div></li></ul>')
    (tmp_path / "data" / "alerts.json").write_text(json.dumps({"spots": {"a": {}}}))
    problems, _ = C.check(C.reader(str(tmp_path)))
    assert any("river/river-x" in p for p in problems) and any("no official notice" in p for p in problems)


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node")
def test_river_page_levels_carry_the_notice(tmp_path):
    f = tmp_path / "lite.json"
    f.write_text(json.dumps({"spots": [{"id": "a", "name": "A", "official": [ITEM], "days": []}, {"id": "b", "name": "B", "days": []}]}))
    out = json.loads(subprocess.run(["node", str(rp.LEVELS_JS), str(f), "2026-12-21"], check=True, capture_output=True, text=True).stdout)
    assert out["a"]["official"] == f"Official: {BRIEF}. Follow it first." and "official" not in out["b"]


def snap(alerts, at):
    return B.Snapshot({"generated_at": at, "spots": [{"id": "a", "name": "A"}]},
                      {"dates": ["2026-12-22"], "words": ["Low risk"], "spots": {"a": {"days": [["low", 0]], **alerts}}})


def test_the_briefing_gives_the_notice_above_the_level_and_says_when_it_goes():
    with_notice = snap({"official": BRIEF, "official_restricts": True}, "2026-12-21T06:00:00Z")
    lines = B.spot_lines(with_notice, "a", "2026-12-22", "main")
    assert lines[1].startswith("Official: ") and "Follow it first" in lines[1] and "Low risk" in lines[2]
    without = snap({}, "2026-12-21T09:00:00Z")
    session = type("S", (), {"day": B.date(2026, 12, 22), "spots": [("main", "a")]})()
    said = [c.say for c in B.compare(with_notice, without, session) if c.kind == "official"]
    assert said and "does not mean it has been lifted" in said[0]
    assert not [c for c in B.compare(snap({}, "2026-12-21T06:00:00Z"), without, session) if c.kind == "official"]
