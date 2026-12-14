"""Research Lab exhibit 9, warm weeks and algae (docs/LAKE-ALGAE-WEATHER-2026-12.md): its reads.json matches the frozen
model's committed results, its per-check chances give read.json's Brier scores, it carries no NaN, and the page types no
result figure of its own and keeps the algae wording rules."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lab_algae_weather  # noqa: E402

PAGE = ROOT / "prototypes" / "research-lab" / "algae-weather"


def test_the_committed_file_matches_its_sources():
    raw = lab_algae_weather.OUT.read_text()
    assert "NaN" not in raw, "browsers refuse NaN in JSON"
    doc = json.loads(raw)
    assert lab_algae_weather.check(doc) == []
    c = doc["checks"]
    assert len(doc["lakes"]) == 18 and len(c["date"]) == 1846
    assert all(len(v) == len(c["date"]) for v in c.values())
    assert set(c["level"]) <= {0, 1, 2, 3} and all(0 < p < 1 for p in c["with_weather"] + c["without_weather"])
    assert doc["read"]["verdict"] == "passes" and doc["outcomes_to"] <= "2026-09-30"


def test_a_changed_chance_is_caught():
    doc = json.loads(lab_algae_weather.OUT.read_text())
    i = next(i for i, d in enumerate(doc["checks"]["date"]) if d.startswith("2025"))
    doc["checks"]["with_weather"][i] = 0.999 if doc["checks"]["level"][i] == 0 else 0.001
    assert "with_weather brier" in lab_algae_weather.check(doc)


def test_the_page_reads_every_figure_from_the_file():
    js, html = (PAGE / "algae.js").read_text(), (PAGE / "index.html").read_text()
    for figure in ("0.0057", "0.1257", "0.1314", "0.0037", "26%", "0.0008", "1,846", "672"):
        assert figure not in js and figure not in html, figure
    assert "fetch('reads.json')" in js and "LAB.failed" in js


def test_the_words_keep_the_algae_rules():
    # A weather index is not a toxin measurement and not a clearance; fitted summers are said to be fitted.
    said = (PAGE / "index.html").read_text() + (PAGE / "algae.js").read_text()
    assert "Not a toxin measurement" in said and "Not blue-green algae, and not toxins" in said
    assert "a summer the model was fitted on" in said and "a summer the model never saw" in said
    assert not re.search(r"\bsafe\b|\bclear to swim\b|\bno algae\b", said.replace('Not "clear"', ""), re.I)
