"""The community notebook (src/dipcast/notebook.py): each group's published results by sampling day, with the EA river
level and rain split into "before" (ended by the start of the UK sampling day) and "around" (descriptive), what the
data does not say, and notes kept only in the browser (src/dipcast/site/notebook.js, tests/site_notebook.test.cjs)."""

import json
import re
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dipcast import group_samples as gs
from dipcast import notebook as nb

UK = ZoneInfo("Europe/London")
ROOT = Path(__file__).resolve().parents[1]


def row(site, day, det, value, q="", **k):
    return {"group": "Test River Group", "group_url": "https://example.org/g", "licence": "CC-BY-4.0", "attribution": "Test River Group, CC BY 4.0",
            "site_name": site, "site_id": "", "river": k.get("river", "River Test"), "lat": 51.0, "lon": -1.0,
            "at": datetime.fromisoformat(day).replace(tzinfo=UK), "time_known": False, "determinand": det, "value": value, "q": q,
            "basis": "cfu", "method_kind": k.get("kind", "kit"), "method": "culture", "lab": k.get("lab", ""), "link": k.get("link", "")}


ROWS = [row("Weir", "2021-01-20", "ecoli", 1200.0, link="https://example.org/r/1"),
        row("Weir", "2021-01-20", "enterococci", 10.0, "<", link="https://example.org/r/1"),
        row("Bridge", "2021-01-20", "ecoli", 24196.0, ">", river=""),
        row("Bridge", "2021-07-12", "ecoli", 50.0, river="")]
CTX = {"from": "2021-01-17", "to": "2021-07-12", "fetched_at": "2026-12-20T14:34:22Z", "credit": "EA",
       "level": {"station": "Gauge", "river": "River Test", "last": "2021-07-01",
                 "days": {"2021-01-18": 1.212, "2021-01-19": 2.542, "2021-01-20": 2.463, "2021-07-10": 0.5}},
       "rain": {"station": "Raingauge", "last": "2021-07-01",
                "days": {"2021-01-17": 1.0, "2021-01-18": 11.8, "2021-01-19": 39.4, "2021-01-20": 26.4}}}


def site_with(tmp: Path, matched=()) -> Path:
    (tmp / "data" / "research").mkdir(parents=True)
    (tmp / "data" / "research" / "group-samples.json").write_text(json.dumps({"matched": list(matched)}))
    (tmp / "data" / "spots-lite.json").write_text(json.dumps({"spots": [{"id": "test-weir", "name": "Test at the Weir", "river": "River Test"}]}))
    return tmp


def test_the_before_window_ends_before_the_uk_sampling_day_and_around_is_labelled(tmp_path):
    html = nb.context_line(CTX, date(2021, 1, 20))
    # Before: the two water days ending 09:00 GMT on the 19th, not the 39.4 mm that fell from then on.
    assert "12.8 mm in the 48 hours from 09:00 GMT Sun 17 Jan to 09:00 GMT Tue 19 Jan" in html
    assert "1.21 m highest in the water day to 09:00 GMT Tue 19 Jan" in html
    # Around: labelled as possibly after the sample, with its own window.
    assert "may include rain and river after the sample" in html and "65.8 mm from 09:00 GMT Tue 19 Jan to 09:00 GMT Thu 21 Jan" in html
    # Summer, after the EA's last published day: said, not zero.
    summer = nb.context_line(CTX, date(2021, 7, 12))
    assert "not published by the EA yet" in summer and "0.0 mm" not in summer


def test_the_page_keeps_counts_as_published_and_says_what_is_missing(tmp_path):
    site = site_with(tmp_path, [{"spot_id": "test-weir", "group": "Test River Group", "site": "Weir"}])
    ctx = tmp_path / "ctx"
    ctx.mkdir()
    (ctx / "test-river-group.json").write_text(json.dumps(CTX))
    h = nb.write(site, "", "<footer></footer>", rows=ROWS, context=ctx)
    assert h == {"notebook_groups": 1, "notebook_rivers": 1}
    page = (site / "notebook" / "test-river-group" / "index.html").read_text()
    assert "&lt;10" in page and "&gt;24,196" in page and "1,200" in page
    assert "not tested" in page                          # Bridge in July: no enterococci, said
    assert 'href="spot/test-weir/"' in page               # the point shown on a place's page links to it
    assert "4 of 4 results give a date but no time of day" in page
    assert "1 of 2 points name no river" in page
    assert "The EA has published checked river level data at Gauge to 2021-07-01 only" in page
    assert "Kept only in this browser on this device" in page and "Sharing notes with a group is not built" in page
    assert re.search(r"\bsafe\b|\bclean", page, re.I) is None
    # Newest year open, the rest folded; days newest first.
    assert page.index("2021-07-12") < page.index("2021-01-20") and '<details class="nb-year" open>' in page
    idx = json.loads((site / "notebook" / "index.json").read_text())
    assert idx["rivers"] == {"test": "notebook/test-river-group/"} and idx["groups"][0]["context"] is True
    assert (site / "notebook.js").read_text().startswith("// Your notes")


def test_no_context_is_said_and_a_removed_group_loses_its_page(tmp_path):
    site = site_with(tmp_path)
    nb.write(site, "", "", rows=ROWS, context=tmp_path / "none")
    assert "No river level or rain fetched for this group" in (site / "notebook" / "test-river-group" / "index.html").read_text()
    nb.write(site, "", "", rows=[], context=tmp_path / "none")
    assert not (site / "notebook" / "test-river-group").exists()


def test_the_committed_context_files_match_the_groups_and_the_water_day_rule():
    rows, _ = gs.load()
    for p in sorted((ROOT / "data" / "group-samples" / "context").glob("*.json")):
        d = json.loads(p.read_text())
        assert d["schema"] == "swimsignal.notebook-context" and d["rule"] == "water-days-09gmt-v1" and d["licence"] == "OGL-3.0"
        mine = [r for r in rows if gs.slug(r["group"]) == p.stem]
        assert mine, f"{p.name}: no group file of that name"
        assert d["to"] == max(r["at"] for r in mine).date().isoformat()
        for k in ("level", "rain"):
            assert d[k]["days"] and all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", x) for x in d[k]["days"])
