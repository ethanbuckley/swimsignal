"""CATCH-SIM's what-if view (docs/CATCH-SIM-2026-12.md): the export keeps the rules the protocol fixed. From 28 Nov 2026
the site build publishes it in the Research Lab only, linked from the catchment workspace alone, and it names no
overflow (Ethan's decision, docs/WHATIF-LAB-PUBLISH-2026-11.md). The export itself is made offline by
scripts/lab_catch_sim.py; these read its files."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402

WHATIF = ROOT / "prototypes" / "research-lab" / "workspace" / "whatif"
CUTS = (15, 40, 70)   # transport.SCORE_CUTS


def level(score: int) -> int:
    return sum(score >= c for c in CUTS)


@pytest.fixture(scope="module")
def places() -> dict:
    idx = json.loads((WHATIF / "data" / "index.json").read_text())
    return {p["id"]: json.loads((WHATIF / "data" / f"{p['id']}.json").read_text()) for p in idx["places"]}


@pytest.fixture(scope="module")
def index() -> dict:
    return json.loads((WHATIF / "data" / "index.json").read_text())


def test_the_two_places_and_their_overflows(places):
    assert set(places) == {"cromwheel", "waterhead"}
    assert places["cromwheel"]["spot"] == "bw-uke4100-08901" and len(places["cromwheel"]["overflows"]) == 16
    assert places["waterhead"]["spot"] == "osm-windermere-waterhead" and len(places["waterhead"]["overflows"]) == 4


def test_the_stop_rule_follows_the_monotonicity_count(places, index):
    m = index["monotonicity"]
    assert m["overflows"] == 20 and m["stop_share"] == 0.10
    assert m["non_monotone"] == sum(p["monotonicity"]["non_monotone"] for p in places.values())
    assert m["rain_allowed"] == (m["non_monotone"] / m["overflows"] <= 0.10)
    assert all(p["rain_allowed"] == m["rain_allowed"] for p in places.values())


def test_expected_spill_days_never_fall_as_rain_rises(places):
    for p in places.values():
        for o in p["overflows"]:
            for y, e in o["expected"].items():
                assert all(b >= a for a, b in zip(e, e[1:])), (p["place"], o["id"], y)


def test_the_spot_score_never_falls_as_rain_rises(places):
    for p in places.values():
        for y, by_scale in p["series"].items():
            scales = sorted(by_scale, key=float)
            for drop in by_scale[scales[0]]:
                for a, b in zip(scales, scales[1:]):
                    assert all(sb >= sa for sa, sb in zip(by_scale[a][drop], by_scale[b][drop])), (p["place"], y, drop, a)


def test_taking_an_overflow_away_never_raises_a_level(places):
    for p in places.values():
        for y, by_scale in p["series"].items():
            for s, by_drop in by_scale.items():
                base = by_drop["none"]
                assert len(base) == (366 if y == "2024" else 365)
                for drop, arr in by_drop.items():
                    assert all(level(b) <= level(a) for a, b in zip(base, arr)), (p["place"], y, s, drop)


def test_summary_counts_match_the_series(places):
    for p in places.values():
        for row in p["summary"]:
            arr = p["series"][str(row["year"])][f"{row['scale']:.1f}"][row["removed"]]
            counts = [sum(level(v) == k for v in arr) for k in range(4)]
            assert counts == [row["days_low"], row["days_moderate"], row["days_high"], row["days_very_high"]]


def test_the_published_level_was_reproduced(places):
    for p in places.values():
        iss = p["issued"]
        assert iss["passed"] and iss["level_equal"] == iss["days"] > 0 and iss["max_abs_risk_diff"] <= 1e-6
        assert iss["leads"] == [3, 4]


def test_no_scenario_edits_a_covariate():
    """PR #298: lta_spills is not monotone, so no what-if may be made by writing it."""
    code = (ROOT / "scripts" / "lab_catch_sim.py").read_text()
    assert not re.search(r"""\[["']lta_spills["']\]\s*=""", code)
    assert "lta_cap" not in code and "spill_hours_scale" not in code


def test_inputs_were_offline_and_unchanged(index):
    assert index["inputs"]["fetches"] == 0 and index["inputs"]["unchanged_after_run"]
    assert index["inputs"]["committed"]["spill_model.pkl"]["md5"].startswith("808da63d")
    assert "Not a prediction of a real upgrade" in index["label"]


LABEL = "The model's answer to a what-if, on days already past. Not a prediction of a real upgrade."


def test_the_page_says_what_it_is_near_the_top():
    html = (WHATIF / "index.html").read_text()
    front = html[html.index('<div class="front">'):html.index("<main>")]
    assert f"<b>{LABEL}</b>" in front and "It changes nothing in the forecast." in front and "Development evidence" in front
    assert 'data-asof="whatif"' in front
    js = (WHATIF / "whatif.js").read_text()   # what was checked, from the file the page loads: 0 of 20 non-monotone
    assert "$('#front-checked').textContent = `Checked first (CATCH-SIM): ${m.non_monotone} of ${m.overflows} overflows" in js
    assert "prototype" not in html.lower() and "Not published" not in html


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    site = tmp_path_factory.mktemp("site")
    build_site.write_lab(site)
    return site


def test_the_build_publishes_it_in_the_lab(built):
    wi = built / "lab" / "workspace" / "whatif"
    assert "whatif" not in build_site.LAB_UNPUBLISHED and (wi / "index.html").is_file()
    assert all((wi / "data" / f"{p}.json").is_file() for p in ("index", "cromwheel", "waterhead"))
    assert "lab/workspace/whatif/" in build_site.lab_pages()
    page = (wi / "index.html").read_text()
    assert LABEL in page and "noindex" not in page and '<link rel="stylesheet" href="../../../page.css">' in page
    part = json.loads((built / "lab" / "refresh.json").read_text())["parts"]["whatif"]
    assert part["outcomes_to"] == "2025-12-31" and "stale_days" not in part


def test_only_the_catchment_workspace_links_it(built):
    # Lab-only: the workspace exhibit links it; no Lab bar, front page, other exhibit or shared script does.
    lab = built / "lab"
    linking = {f.relative_to(lab).as_posix() for f in lab.rglob("*")
               if f.suffix in (".html", ".js") and (lab / "workspace" / "whatif") not in f.parents and "whatif" in f.read_text()}
    assert linking == {"workspace/index.html"}
    assert '<a href="whatif/">' in (lab / "workspace" / "index.html").read_text()


def test_no_swimmer_page_links_it():
    for f in [*(ROOT / "src" / "dipcast").rglob("*.html"), *(ROOT / "src" / "dipcast").rglob("*.js")]:
        assert "whatif" not in f.read_text(), f
    assert "whatif" not in build_site.site_header("", "") and "whatif" not in build_site.with_phone_nav("<body></body>")


def _source_names() -> tuple[set[str], set[str]]:
    """The company's ids and names of the two places' overflows, from the paths files the export took them from."""
    ids, names = set(), set()
    for spot in ("bw-uke4100-08901", "osm-windermere-waterhead"):
        for o in json.loads((ROOT / "prototypes" / "research-lab" / "assets" / "paths" / f"{spot}.json").read_text())["overflows"]:
            ids.add(o["id"])
            names.add(o["name"])
    return ids, names


@pytest.mark.parametrize("where", ["repo", "built"])
def test_no_overflow_id_or_name_in_the_what_if_view(where, built):
    """Ethan, 28 Nov 2026: overflows unnamed. No company id (YWS00176, UUP00114: three capitals and digits, the
    pattern of every id in the source data), no overflow name, in the page, its script or its data."""
    ids, names = _source_names()
    assert len(ids) == 20 and all(re.fullmatch(r"[A-Z]{3}\d{5}", i) for i in ids)
    folder = WHATIF if where == "repo" else built / "lab" / "workspace" / "whatif"
    files = [f for f in folder.rglob("*") if f.suffix in (".html", ".js", ".css", ".json")]
    assert len(files) >= 6
    for f in files:
        s = f.read_text()
        assert not re.search(r"\b[A-Z]{3}\d{4,6}\b", s), f
        low = s.lower()
        assert not [n for n in names if n.lower() in low], f
        assert not re.search(r"\b(CSO|STW|WwTW|SPS)\b", s), f


def test_overflows_are_lettered_by_weight(places):
    for p in places.values():
        ovs = p["overflows"]
        assert [o["id"] for o in ovs] == [chr(65 + k) for k in range(len(ovs))]
        assert [o["name"] for o in ovs] == [f"overflow {o['id']}" for o in ovs]
        assert [o["weight"] for o in ovs] == sorted((o["weight"] for o in ovs), reverse=True)
        assert set(p["series"]["2024"]["1.0"]) == {"none", *(o["id"] for o in ovs)}
        assert p["unnamed"]["decided"].startswith("Ethan, 28 Nov 2026")


def test_the_unname_check_passes():
    sys.path.insert(0, str(ROOT / "scripts"))
    import lab_whatif_unname as un
    for p in ("cromwheel", "waterhead"):
        doc = json.loads((WHATIF / "data" / f"{p}.json").read_text())
        assert not un.named(doc) and un.unname_place(doc) == doc   # unnamed already, and applying it again changes nothing
    named = {"place": "x", "overflows": [{"id": "YWS00002", "name": "B/CSO", "weight": 0.5}, {"id": "YWS00001", "name": "A/STW", "weight": 0.5}],
             "series": {"2024": {"1.0": {"none": [1], "YWS00001": [1], "YWS00002": [1]}}}, "summary": [{"removed": "YWS00002"}],
             "storm_levels": [{"removed": "none"}], "monotonicity": {"non_monotone_ids": ["YWS00001"]}}
    with pytest.raises(AssertionError):   # the export lists equal weights by id; a file out of that order is refused
        un.unname_place(named)
    named["overflows"].reverse()
    out = un.unname_place(named)
    assert [o["id"] for o in out["overflows"]] == ["A", "B"] and out["summary"][0]["removed"] == "B"
    assert out["monotonicity"]["non_monotone_ids"] == ["A"] and not un.named(out)
