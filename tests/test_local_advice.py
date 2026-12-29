"""Standing advice against swimming (src/dipcast/local_advice.py): every place whose guide or access note gives it says so
before the level, and the cards name who says it."""
import csv
import re
import tomllib
from datetime import date
from pathlib import Path

import pytest

from dipcast import autopost, cards
from dipcast.access import attach_access
from dipcast.local_advice import CHECKED, EXEMPT, KINDS, LOCAL_ADVICE, attach_local_advice

ROOT = Path(__file__).resolve().parents[1]
# Words that advise against, forbid or ask people not to swim: "swimming is not advised", "not suitable for bathing",
# "asked people not to swim", "should not swim", "does not recommend swimming".
SWIM = r"(?:swim(?:ming)?|bath(?:e|ing))"
NOT = r"(?:not|isn't|never) (?:currently )?(?:be )?(?:advised|recommended|permitted|allowed|suitable|encouraged)"
AGAINST = re.compile(rf"\b{SWIM}\b(?:(?!\ballowed)[^.:;])*?\b{NOT}\b|\bnot suitable for {SWIM}\b|\b(?:should|must|asked people|do) not (?:to )?swim\b(?! from| to)"
                     rf"|\b(?:does|do) not (?:recommend|permit|allow|encourage) {SWIM}\b|\badvises? against {SWIM}\b", re.I)


def says_no() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for f in sorted((ROOT / "guides").glob("*.toml")):
        for fact in tomllib.loads(f.read_text()).get("fact", []):
            if fact.get("topic") == "rules" and AGAINST.search(fact.get("text", "")):
                out.setdefault(f.stem, []).append(fact["text"])
    spots = [{**s, "source": "openstreetmap"} for s in csv.DictReader((ROOT / "spots-osm.csv").open())]
    attach_access(spots)
    for s in spots:
        if s["access"]["status"] == "restricted_guidance" or AGAINST.search(s["access"]["text"]):
            out.setdefault(s["id"], []).append(s["access"]["text"])
    return out


def test_every_place_that_says_no_has_a_notice_or_a_reason():
    found = says_no()
    assert len(found) >= 13   # the pattern still finds them
    missing = {i: t for i, t in found.items() if i not in LOCAL_ADVICE and i not in EXEMPT}
    assert not missing, "add these to LOCAL_ADVICE or, with a reason, to EXEMPT"
    assert not set(EXEMPT) - set(found) and not set(EXEMPT) & set(LOCAL_ADVICE)
    assert all(len(r) > 20 for r in EXEMPT.values())


@pytest.mark.parametrize("sid", sorted(LOCAL_ADVICE))
def test_an_entry_is_whole_and_says_what_kind_it_is(sid):
    a = LOCAL_ADVICE[sid]
    assert a["kind"] in KINDS and a["by"] and a["link"].startswith("https://")
    assert len(a["brief"]) <= 90 and not a["brief"].endswith(".") and a["line"].endswith(".")
    # Advice and a request are never told as a ban, and a rule never as advice.
    assert ("not a ban" in a["line"] or "does not mention a ban" in a["line"]) == (a["kind"] != "restricted")
    if a["kind"] == "request":   # an old report: its date in the short form too, and today's position left open
        assert re.search(r"20\d\d", a["brief"]) and re.search(r"not confirmed|have not checked", a["line"])
    date.fromisoformat(CHECKED)


def test_attached_beside_the_level_and_never_to_an_unlisted_point():
    spots = [{"id": "thames-port-meadow"}, {"id": "bw-ukj1403-11947"}, {"id": "thames-port-meadow", "unlisted": True}]
    assert attach_local_advice(spots) == 1
    assert spots[0]["local_advice"]["checked"] == CHECKED and "local_advice" not in spots[1] and "local_advice" not in spots[2]


def test_hatchmere_carries_its_own_day_and_heading():
    s = {"id": "hatchmere"}
    attach_local_advice([s])
    a = s["local_advice"]
    assert a["kind"] == "restricted" and a["checked"] == "2026-12-23" and a["title"] == "Swimming is not allowed here"
    assert cards.official_restricts(s) and autopost.held({"days": []}, "hatchmere")


def test_the_thames_advice_leaves_out_official_bathing_waters():
    thames = {i for i, a in LOCAL_ADVICE.items() if a["by"] == "Environment Agency" and "Thames" in a["line"]}
    assert len(thames) == 5 and not any(i.startswith("bw-") for i in thames)
    assert autopost.held({"days": []}, "thames-henley")


def test_warleigh_weir_carries_the_warning_of_those_who_manage_it():
    a = LOCAL_ADVICE["avon-warleigh-weir"]
    assert a["kind"] == "advice" and "dangerous" in a["brief"] and "no right of access" in a["line"]
    assert autopost.held({"days": []}, "avon-warleigh-weir")


def test_about_does_not_open_on_a_place_with_advice_against_swimming():
    place = re.search(r'^ABOUT_PLACE = "([^"]+)"', (ROOT / "scripts" / "build_site.py").read_text(), re.M)[1]
    assert place not in LOCAL_ADVICE


def test_cards_and_posts():
    s = {"id": "dove-dovedale"}
    attach_local_advice([s])
    assert cards.official_restricts(s)
    words = cards.official_words(cards.official_card(s), True)
    assert words.startswith("Local rule: The park authority does not permit river swimming") and "Official" not in words
    ea = {"line": "EA advice: advice against bathing", "publisher": "Environment Agency", "state": "checked",
          "checked": "2026-12-20", "restricts": False}
    both = {**s, "official": [ea]}
    assert cards.official_lead(both) == "Official" and cards.official_brief(both).endswith("1 more") and cards.official_restricts(both)
    assert autopost.held({"days": []}, "dove-dovedale") and not autopost.held({"days": []}, "bw-ukj1403-11947")
