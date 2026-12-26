"""Practical guides (src/dipcast/guides.py): every file in guides/ is valid before a build runs; a
confirmed fact always names its page or the day it was seen, and a swimmer's suggestion always says
who and when; the build publishes only the photos the guides use."""

import csv
import re
import sys
import tomllib
from datetime import date
from pathlib import Path

import pytest

from dipcast import guides as gd

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 10, 3)


def _build_site():
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_site
    return build_site


def spot_ids() -> set[str]:
    return {r["id"] for f in ("spots.csv", "spots-osm.csv", "spots-scotland.csv") for r in csv.DictReader((ROOT / f).open())}   # the Scotland trial's spots have guides too


def parse(text: str, photos: Path = ROOT / "guides" / "photos"):
    return gd.parse_guide(tomllib.loads(text), "x", photos, TODAY)


GOOD = """
checked = 2026-10-03
how = "desk"

[[fact]]
topic = "entry"
text = "Steps into the water by the jetty."
status = "suggested"
from = "Sam"
on = 2026-09-12

[[fact]]
topic = "parking"
text = "Pay and display car park on Denton Road."
status = "confirmed"
source = "https://www.example.gov.uk/parking"
source_name = "Example Council"
lat = 53.93
lon = -1.82

[[fact]]
topic = "entry"
text = "A shingle beach on the south bank."
status = "confirmed"
seen = 2026-08-20
"""


def test_every_guide_in_the_repository_is_valid_and_belongs_to_a_spot():
    guides, warnings = gd.load_guides(spot_ids())
    assert warnings == []
    for sid, g in guides.items():
        assert g["facts"] or g["photos"], sid   # a guide may start with a photo alone (10 Nov 2026)
        if not g["facts"]:   # then it is someone else's published photo, never a fact SwimSignal states
            assert all(p["status"] == "historical" and not p["labels"] for p in g["photos"]), sid
        for f in g["facts"]:
            if f["status"] == "confirmed":
                assert f.get("source") or f.get("seen"), (sid, f)
            else:
                assert f["from"] and f["on"], (sid, f)


def test_facts_come_in_topic_order_confirmed_first():
    g = parse(GOOD)
    assert [(f["topic"], f["status"]) for f in g["facts"]] == [("parking", "confirmed"), ("entry", "confirmed"), ("entry", "suggested")]
    assert g["facts"][0]["lat"] == 53.93 and g["facts"][0]["source_name"] == "Example Council"
    assert g["facts"][2] == {"topic": "entry", "text": "Steps into the water by the jetty.", "status": "suggested", "from": "Sam", "on": "2026-09-12"}
    assert g["checked"] == "2026-10-03" and g["photos"] == []


@pytest.mark.parametrize("change, message", [
    (('status = "confirmed"\nsource', 'status = "confirmed"\nxsource'), "unknown field"),
    (('source = "https://www.example.gov.uk/parking"\nsource_name = "Example Council"\n', ''), "needs a source page or the day it was seen"),
    (('https://www.example', 'http://www.example'), "https address"),
    (('from = "Sam"', 'source = "https://a.example/"\nsource_name = "A"\nfrom = "Sam"'), "once checked it becomes confirmed"),
    (('on = 2026-09-12', 'on = 2026-10-04'), "in the future"),
    (('topic = "parking"', 'topic = "car park"'), "topic must be one of"),
    (('how = "desk"', 'how = "guess"'), "how must be desk"),
    (('lat = 53.93\n', ''), "both lat and lon"),
    (('lat = 53.93', 'lat = 48.0'), "in England"),
    (('checked = 2026-10-03', 'checked = "3 October"'), "must be a date"),
])
def test_a_bad_guide_says_what_is_wrong(change, message):
    with pytest.raises(gd.GuideError, match=message):
        parse(GOOD.replace(*change, 1))


DATED = 'source_name = "Example Council"\n'


def test_a_fact_from_a_dated_record_keeps_its_month():
    g = parse(GOOD.replace(DATED, DATED + 'source_date = "2026-02"\n', 1))
    assert g["facts"][0]["source_date"] == "2026-02" and g["facts"][0]["source"].startswith("https://")
    assert "source_date" not in parse(GOOD)["facts"][0]


@pytest.mark.parametrize("value, message", [
    ('"February 2026"', "must be a month"), ('2026-02-01', "must be a month"), ('"2026-13"', "must be a month"),
    ('"2026-11"', "in the future"),
])
def test_a_bad_source_date_says_what_is_wrong(value, message):
    with pytest.raises(gd.GuideError, match=message):
        parse(GOOD.replace(DATED, DATED + f"source_date = {value}\n", 1))


def test_a_source_date_needs_a_confirmed_fact_with_a_source():
    seen_only = GOOD.replace('seen = 2026-08-20', 'seen = 2026-08-20\nsource_date = "2026-02"', 1)
    with pytest.raises(gd.GuideError, match="needs a confirmed fact with a source"):
        parse(seen_only)
    suggested = GOOD.replace('on = 2026-09-12', 'on = 2026-09-12\nsource_date = "2026-02"', 1)
    with pytest.raises(gd.GuideError, match="needs a confirmed fact with a source"):
        parse(suggested)


def test_every_fact_that_says_it_is_not_a_current_check_has_its_records_month():
    """A fact whose words say it is a dated listing must not be labelled "Verified" on the page."""
    for path in sorted((ROOT / "guides").glob("*.toml")):
        for f in tomllib.loads(path.read_text()).get("fact", []):
            if "not a current check" in f["text"]:
                assert "source_date" in f, (path.name, f["text"])


def test_a_photo_needs_its_file_size_credit_and_labels_on_the_picture(tmp_path):
    (tmp_path / "steps.jpg").write_bytes(b"\xff\xd8\xff")
    photo = """
[[photo]]
file = "steps.jpg"
width = 1600
height = 1200
topic = "entry"
caption = "The steps from the path."
credit = "Ethan Buckley"
taken = 2026-08-20
status = "confirmed"
seen = 2026-08-20
[[photo.label]]
x = 30
y = 72.25
text = "Steps in"
"""
    g = parse(GOOD + photo, tmp_path)
    assert g["photos"] == [{"file": "steps.jpg", "w": 1600, "h": 1200, "topic": "entry", "caption": "The steps from the path.", "credit": "Ethan Buckley",
                            "taken": "2026-08-20", "status": "confirmed", "seen": "2026-08-20", "labels": [{"x": 30.0, "y": 72.2, "text": "Steps in"}]}]
    with pytest.raises(gd.GuideError, match="does not exist"):
        parse(GOOD + photo.replace("steps.jpg", "gone.jpg"), tmp_path)
    with pytest.raises(gd.GuideError, match="percentages"):
        parse(GOOD + photo.replace("x = 30", "x = 130"), tmp_path)
    with pytest.raises(gd.GuideError, match="width and height"):
        parse(GOOD + photo.replace("width = 1600\n", ""), tmp_path)
    with pytest.raises(gd.GuideError, match="lower-case"):
        parse(GOOD + photo.replace('"steps.jpg"', '"../steps.jpg"'), tmp_path)
    # Every photo says which topic it shows, so the arrival guide puts it in that step and no other.
    with pytest.raises(gd.GuideError, match="topic"):
        parse(GOOD + photo.replace('topic = "entry"\n', ""), tmp_path)
    with pytest.raises(gd.GuideError, match="topic"):
        parse(GOOD + photo.replace('topic = "entry"', 'topic = "beach"'), tmp_path)
    assert parse(GOOD + photo.replace('topic = "entry"', 'topic = "overview"'), tmp_path)["photos"][0]["topic"] == "overview"


HISTORICAL = """
[[photo]]
file = "gravel.jpg"
width = 640
height = 480
topic = "entry"
caption = "Gravel by the bridge, May 2023."
credit = "Oliver Dixon"
taken = 2023-05-16
status = "historical"
title = "Foot suspension bridge over the River Wharfe"
source = "https://www.geograph.org.uk/photo/7486475"
source_name = "Geograph"
licence = "https://creativecommons.org/licenses/by-sa/2.0/"
changes = "Re-encoded as a JPEG at the same size, with all metadata removed."
"""


def test_a_historical_photo_carries_its_photographer_page_date_licence_and_changes(tmp_path):
    (tmp_path / "gravel.jpg").write_bytes(b"\xff\xd8\xff")
    g = parse(GOOD + HISTORICAL, tmp_path)
    assert g["photos"] == [{"file": "gravel.jpg", "w": 640, "h": 480, "topic": "entry", "caption": "Gravel by the bridge, May 2023.",
                            "credit": "Oliver Dixon", "taken": "2023-05-16", "status": "historical",
                            "source": "https://www.geograph.org.uk/photo/7486475", "source_name": "Geograph",
                            "title": "Foot suspension bridge over the River Wharfe",
                            "licence": "https://creativecommons.org/licenses/by-sa/2.0/",
                            "changes": "Re-encoded as a JPEG at the same size, with all metadata removed.", "labels": []}]


@pytest.mark.parametrize("change, message", [
    (('licence = "https://creativecommons.org/licenses/by-sa/2.0/"', 'licence = "https://creativecommons.org/licenses/by-sa/4.0/"'), "exact deed link"),
    (('licence = "https://creativecommons.org/licenses/by-sa/2.0/"\n', ""), "exact deed link"),
    (('changes = "Re-encoded as a JPEG at the same size, with all metadata removed."\n', ""), "changes"),
    (('title = "Foot suspension bridge over the River Wharfe"\n', ""), "title"),
    (('source = "https://www.geograph.org.uk/photo/7486475"', 'source = "http://www.geograph.org.uk/photo/7486475"'), "https page"),
    (('status = "historical"', 'status = "historical"\nseen = 2023-05-16'), "neither seen"),
    (('status = "historical"', 'status = "historical"\nfrom = "Sam"\non = 2023-05-16'), "neither seen"),
])
def test_a_historical_photo_says_what_is_wrong(tmp_path, change, message):
    (tmp_path / "gravel.jpg").write_bytes(b"\xff\xd8\xff")
    with pytest.raises(gd.GuideError, match=message):
        parse(GOOD + HISTORICAL.replace(*change, 1), tmp_path)


def test_a_historical_photo_has_no_labels_and_other_photos_no_licence(tmp_path):
    (tmp_path / "gravel.jpg").write_bytes(b"\xff\xd8\xff")
    with pytest.raises(gd.GuideError, match="no labels"):
        parse(GOOD + HISTORICAL + '[[photo.label]]\nx = 30\ny = 70\ntext = "Get in here"\n', tmp_path)
    ours = HISTORICAL.replace('status = "historical"', 'status = "confirmed"\nseen = 2026-08-20')
    with pytest.raises(gd.GuideError, match="for a historical photo"):
        parse(GOOD + ours, tmp_path)


def test_the_build_attaches_guides_warns_on_bad_ones_and_copies_only_used_photos(tmp_path):
    root, site = tmp_path / "guides", tmp_path / "site"
    (root / "photos").mkdir(parents=True)
    (root / "photos" / "used.jpg").write_bytes(b"jpeg")
    (root / "photos" / "spare.jpg").write_bytes(b"jpeg")
    (root / "a.toml").write_text(GOOD + '[[photo]]\nfile = "used.jpg"\nwidth = 4\nheight = 3\ntopic = "entry"\ncaption = "c"\ncredit = "c"\n'
                                 'taken = 2026-08-20\nstatus = "suggested"\nfrom = "Sam"\non = 2026-08-21\n')
    (root / "b.toml").write_text("checked = 2026-10-03\nhow = 'desk'\n")      # no facts
    (root / "nobody.toml").write_text(GOOD)                                     # no such spot
    results = [{"id": "a"}, {"id": "b"}]
    out = gd.attach_guides(results, root, TODAY)
    assert out["guides"] == 1 and len(out["warnings"]) == 2
    assert any("b.toml" in w and "at least one" in w for w in out["warnings"])
    assert any("nobody.toml" in w and "no spot" in w for w in out["warnings"])
    assert results[0]["guide"]["photos"][0]["from"] == "Sam" and "guide" not in results[1]
    (site / "guides" / "photos").mkdir(parents=True)
    (site / "guides" / "photos" / "stale.jpg").write_bytes(b"old")
    assert gd.copy_photos(site, results, root) == 1
    assert sorted(p.name for p in (site / "guides" / "photos").iterdir()) == ["used.jpg"]


def test_the_page_loads_the_guide_script_from_its_build(tmp_path):
    bs = _build_site()
    bs.write_pages(tmp_path, [{"id": "a", "name": "A", "kind": "river", "days": []}], root="https://example.org/")
    stamp = bs.shell_stamp()
    assert f'<script src="guide.js?v={stamp}" defer>' in (tmp_path / "index.html").read_text()
    assert (tmp_path / "guide.js").read_bytes() == (bs.TEMPLATE.parent / "guide.js").read_bytes()
    assert "`guide.js?v=${BUILD}`" in (tmp_path / "sw.js").read_text()


def test_the_page_and_the_build_list_the_same_topics():
    js = (ROOT / "src" / "dipcast" / "site" / "guide.js").read_text()
    for key, label in gd.TOPICS.items():
        assert f"['{key}', '{label}']" in js


def test_a_guide_may_start_with_a_photo_and_still_needs_one_thing():
    photo = """
checked = 2026-10-03
how = "desk"

[[photo]]
file = "cromwheel-upstream-2021.jpg"
width = 640
height = 480
topic = "overview"
caption = "The river looking upstream."
credit = "Malc McDonald"
taken = 2021-06-14
status = "historical"
title = "River Wharfe, Ilkley"
source = "https://www.geograph.org.uk/photo/6979159"
source_name = "Geograph"
licence = "https://creativecommons.org/licenses/by-sa/2.0/"
changes = "Re-encoded as a JPEG at the same size, 640 x 480, with all metadata removed."
"""
    g = parse(photo)
    assert g["facts"] == [] and g["photos"][0]["status"] == "historical"
    with pytest.raises(gd.GuideError, match="at least one"):
        parse('checked = 2026-10-03\nhow = "desk"\n')


def test_a_news_report_is_a_dated_source_for_who_can_swim_only():
    """guides/README.md: a news report may carry an owner's warning, never a current check or a practical fact."""
    for path in sorted((ROOT / "guides").glob("*.toml")):
        for f in tomllib.loads(path.read_text(encoding="utf-8")).get("fact", []):
            if re.search(r"//(www\.)?(itv\.com|bbc\.co\.uk|[a-z]+-today\.co\.uk)/", f.get("source", "")):
                assert f["topic"] == "rules" and "source_date" in f, (path.name, f["text"])


PADDLE = 'checked = 2026-10-03\nhow = "desk"\n[[fact]]\ntopic = "{topic}"\ntext = "{text}"\n{more}\nstatus = "confirmed"\nsource = "https://x.example"\nsource_name = "Owner"\n'


def test_a_fact_that_closes_a_place_to_paddlers_leads_its_boat_note():
    g = parse(PADDLE.format(topic="launch", text="Boats are for hire.", more="") +
              '[[fact]]\ntopic = "paddle"\ntext = "No boards."\nno_paddling = true\nstatus = "confirmed"\nsource = "https://x.example"\nsource_name = "Owner"\n')
    assert gd.boat_note(g) == {"topic": "paddle", "text": "No boards.", "source": "Owner", "more": 1, "no": True}
    assert "no" not in gd.boat_note(parse(PADDLE.format(topic="paddle", text="Boards are allowed.", more="")))
    for topic, more in (("rules", "no_paddling = true"), ("paddle", "no_paddling = false")):
        with pytest.raises(gd.GuideError, match="no_paddling"):
            parse(PADDLE.format(topic=topic, text="No boards.", more=more))


def test_every_guide_that_says_paddlers_may_not_go_is_marked_so():
    # Plan a swim suggested Rydal Water for a paddleboard, where its guide says they are not allowed (25 December 2026).
    guides, _ = gd.load_guides(spot_ids())
    closed = {i for i, g in guides.items() if (gd.boat_note(g) or {}).get("no")}
    assert closed == {"rydal-water", "brothers-water", "bw-ukk2301-36051", "bw-ukf1400-09750", "buttermere", "crummock-water", "loweswater",
                      # Dartmoor and Exmoor rivers where the park authority gives no permission to canoe (26 December 2026)
                      "plym-cadover-bridge", "teign-fingle-bridge", "osm-teign-drogo-weir", "osm-blackaton-shilley-pool", "barle-landacre",
                      # no craft without the owner's consent: Frensham, the Hampstead ponds, the Serpentine, Hatch Mere (26 December 2026)
                      "bw-ukj2310-11945", "bw-uki1101-11910", "bw-uki1101-11920", "bw-uki1101-11930", "bw-uki1106-11940", "hatchmere"}
    craft = re.compile(r"(canoe|kayak|paddle-?board|paddled craft|inflatables)[^.;]*\bnot (allowed|permitted)", re.I)
    # Dovedale is never suggested to anyone (local_advice.py). Whitwell Creek's rule is for Sunday mornings in summer.
    said = {i for i, g in guides.items() if any(craft.search(f["text"]) for f in g["facts"])} - {"dove-dovedale", "bw-ukf2208-09701"}
    assert said <= closed, said - closed


def test_a_season_gives_the_days_a_place_is_closed():
    g = parse(PADDLE.format(topic="hours", text="Open May to September.", more='closed = "10-01 to 04-30"'))
    assert gd.season_note(g) == {"closed": ["10-01", "04-30"], "says": [{"text": "Open May to September.", "source": "Owner"}]}
    g = parse(PADDLE.format(topic="hours", text="Closed for winter.", more='closed = "from 2026-09-28"'))
    assert gd.season_note(g)["closed"] == ["2026-09-28"]
    g = parse(PADDLE.format(topic="rules", text="Members only.", more="terms = true"))
    assert gd.season_note(g) == {"says": [{"text": "Members only.", "source": "Owner"}]}
    for topic, value in (("paddle", "true"), ("rules", "false")):
        with pytest.raises(gd.GuideError, match="terms"):
            parse(PADDLE.format(topic=topic, text="x", more=f"terms = {value}"))
    assert gd.season_note(parse(PADDLE.format(topic="hours", text="Open all year.", more=""))) is None
    for topic, days in (("rules", "10-01 to 04-30"), ("hours", "October to April"), ("hours", "10-01 to 02-30"), ("hours", "10-01"), ("hours", "from May")):
        with pytest.raises(gd.GuideError, match="closed"):
            parse(PADDLE.format(topic=topic, text="x", more=f'closed = "{days}"'))


def test_every_guide_that_says_a_place_closes_for_part_of_the_year_has_its_days():
    # Plan a swim suggested The Serpentine on Christmas Day (25 December 2026).
    guides, _ = gd.load_guides(spot_ids())
    have = {i for i, g in guides.items() if (gd.season_note(g) or {}).get("closed")}
    assert have == {"bw-uki1101-11930", "bw-uki1106-11940", "bw-ukf2208-09701", "bw-ukf2208-09702", "bw-ukk1302-11760", "bw-ukk2301-36051"}
    says = re.compile(r"closed for winter|closed to public swimming|season (ran|runs) from|club is open from", re.I)
    said = {i for i, g in guides.items() if any(f["topic"] == "hours" and says.search(f["text"]) for f in g["facts"])}
    assert said <= have, said - have


DEATH = 'checked = 2026-12-25\nhow = "desk"\n[[fact]]\ntopic = "{topic}"\ntext = "A man died here in July 2020. The council warns of rocks."\ndanger = "A man died here in July 2020."\n{more}status = "confirmed"\nsource = "https://x.example/page"\nsource_name = "Council"\n'


def test_a_death_in_the_water_goes_above_the_forecast_in_one_short_line():
    dated = 'source_date = "2020-08"\n'
    today = date(2026, 12, 26)
    g = gd.parse_guide(tomllib.loads(DEATH.format(topic="entry", more=dated)), "x", ROOT, today)
    assert gd.danger_note(g) == [{"text": "A man died here in July 2020.", "source": "Council", "link": "https://x.example/page"}]
    assert gd.danger_note(None) is None and gd.danger_note({"facts": [{"topic": "entry", "text": "A shingle beach."}]}) is None
    for topic, more in (("rules", dated), ("entry", "")):
        with pytest.raises(gd.GuideError, match="danger"):
            gd.parse_guide(tomllib.loads(DEATH.format(topic=topic, more=more)), "x", ROOT, today)


def test_every_guide_that_gives_a_death_in_the_water_says_so_above_the_forecast():
    # Linn of Tummel's own notice there comes with its council's advice (local_advice.py, PR 1255). Kelso's is from 2009.
    apart = {"scot-tummel-linn", "scot-tweed-kelso-cobby"}
    guides, _ = gd.load_guides(spot_ids())
    said = {i for i, g in guides.items() if any(re.search(r"\b(died|drowned)\b", f["text"]) for f in g["facts"])} - apart
    assert said == {i for i, g in guides.items() if gd.danger_note(g)}
    for i in said:
        for x in gd.danger_note(guides[i]):
            assert re.search(r"\b(died|drowned)\b.*\b20\d\d\b", x["text"]), i   # what happened, and the year
