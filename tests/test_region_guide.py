"""guide/<slug>/: sourced shores, live ratings, dated levels, off by default (docs/DESIGN.md, "A guide to one region's waters")."""

import re
import sys
from datetime import date
from pathlib import Path

import pytest

from dipcast import region_guide as rg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_site as bs  # noqa: E402

DAY = "2026-12-25"
SITE = "https://example.org/"
RAW = [rg.read(s) for s in rg.slugs()]
SHORES = [h for g in RAW for lake in g["lake"] for h in lake["shore"]]
SEASON = {"years": [2023, 2024, 2025], "days": [90] * 12, "spill": list(range(0, 36, 3)), "overflows": 1}
SPOTS = {h["id"]: {"id": h["id"], "name": h["name"], "seasonal": SEASON} for h in SHORES}
LEVELS = {i: {"level": "low", "days": [{"date": DAY, "level": "low"}, {"date": "2026-12-26", "level": "very high"}]} for i in SPOTS}


def made(tmp_path, spots=SPOTS, levels=LEVELS):
    gs = rg.write(tmp_path, list(spots.values()), levels, "<svg></svg>", SITE)
    return gs[0], (tmp_path / "guide" / gs[0]["slug"] / "index.html").read_text()


@pytest.mark.parametrize("g", RAW, ids=lambda g: g["slug"])
def test_each_file_is_whole(g):
    ids = [lake["id"] for lake in g["lake"]]
    assert len(ids) == len(set(ids)) and g["hero"] in ids and isinstance(g["read"], date)
    folder, keys = rg.SOURCE / g["slug"], {c["key"] for c in g["choice"]}
    for lake in g["lake"]:
        assert lake["id"] in g["map"]["lakes"] and lake["id"] in g["labels"]
        assert set(lake["has"]) <= keys - {"rated", "clear"}, "ratings and overflows come from the build, not the file"
        p = lake["photo"]
        assert p["licence"] in rg.LICENCES and p["credit"] and p["source"].startswith("https://")
        assert (folder / p["file"]).is_file() and (folder / p["file"].replace(".webp", "-sm.webp")).is_file()
        for h in lake["shore"]:
            assert all(h.get(k) for k in ("name", "say", "there", "loos")) and h["source"][1].startswith("https://"), h["id"]
    assert all(n["key"] in g["map"]["lakes"] and n["key"] not in ids for n in g["no"])
    text = (rg.SOURCE / f'{g["slug"]}.toml').read_text()
    assert not re.search(r"[\u2013\u2014£]", text)
    assert not re.search(r"\bsafe\b|shelter", re.sub(r"^#.*$|https://\S+", "", text, flags=re.M), re.I)
    assert "months" not in g or all(len(g["months"][k]) == 12 for k in ("mid", "lo", "hi", "rain", "light"))
    assert all(r["title"] and r["say"] and r["source"][1].startswith("https://") for r in g.get("rule", []))


def test_the_page_holds_every_lake_and_its_links_stay_on_the_page(tmp_path):
    g, html = made(tmp_path)
    assert not g["left"] and "{n}" not in html and "@PATH@" not in html
    ids = set(re.findall(r'id="([\w-]+)"', html))
    links = re.findall(r'href="([^"]*)#([\w-]+)"', html.split("<main")[1].split("</main>")[0])
    assert links and all(at == f'guide/{g["slug"]}/' and to in ids for at, to in links if not at.startswith("http"))
    for src in re.findall(r'(?:src="|, |srcset=")(guide/[\w/.-]+)', html):
        assert (tmp_path / src).is_file(), src


def test_levels_are_dated_and_hidden_until_the_script_finds_the_day(tmp_path):
    _, html = made(tmp_path)
    days = re.findall(r'<(?:p|span) class="rg-day[^>]*>', html)
    assert days and all("data-day=" in d and d.endswith("hidden>") for d in days)


def test_a_folded_lake_gives_the_range_of_its_shores():
    def shore(level, official=""):
        return {"official": official, "days": [{"date": DAY, "level": level}]}
    assert "Low to high risk" in rg._range([shore("high"), shore("low")])
    assert "No overflow found" in rg._range([shore("no overflows")])
    assert "No forecast" in rg._range([shore("unknown"), shore("low")])
    assert rg._range([shore("low", "Do not swim"), shore("low")]) == ""   # a notice is read on its shore, not summed up


def test_ratings_and_overflows_decide_their_choices(tmp_path):
    def rate(c):
        return {"class": c, "year": 2026, "history": [[2026, c], [2025, c], [2024, "good"]], "url": ""}
    windermere = next(lake for lake in RAW[0]["lake"] if lake["id"] == "windermere")
    a, b = windermere["shore"][:2]
    spots = SPOTS | {a["id"]: SPOTS[a["id"]] | {"classification": rate("excellent")}, b["id"]: SPOTS[b["id"]] | {"classification": rate("poor")},
                     "bw-ukd1101-45800": {"id": "bw-ukd1101-45800", "name": "Derwent Water at Crow Park", "classification": rate("poor")}}
    levels = LEVELS | {"buttermere": {"level": "no overflows", "days": [{"date": DAY, "level": "no overflows"}]}}
    g, html = made(tmp_path, spots, levels)
    has = {lake["id"]: lake["has"] for lake in g["lake"]}
    assert "rated" in has["windermere"] and "rated" not in has["coniston"]
    assert [i for i, h in has.items() if "clear" in h] == ["buttermere"]
    assert (b["id"], "rated poor") in g["left"] and f'spot/{b["id"]}/' not in html
    assert "Crow Park, on the same lake, has been rated poor every year since 2025." in html


def test_a_water_page_is_linked_with_its_rating_and_no_level(tmp_path):
    g = next(g for g in RAW if g["slug"] == "wales")
    waters = {h["id"]: {"id": h["id"]} for lake in g["lake"] for h in lake["shore"]}
    waters["ukl1200-39975"]["classification"] = {"class": "excellent", "year": 2026, "history": [[2026, "excellent"]]}
    made = next(m for m in rg.write(tmp_path, [], {}, "<svg></svg>", SITE, waters=waters) if m["slug"] == "wales")
    html = (tmp_path / "guide" / "wales" / "index.html").read_text()
    assert 'href="water/ukl1200-39975/"' in html and "spot/" not in html.split("<main")[1].split("</main>")[0]
    main = html.split("<main")[1].split("</main>")[0].split("<script")[0]
    assert "rated excellent in 2026" in main and 'data-day="' not in main and "today’s risk" not in main
    assert "rated" in next(lake for lake in made["lake"] if lake["id"] == "padarn")["has"]
    assert not rg.write(tmp_path / "none", [], {}, "<svg></svg>", SITE)   # with no page written, no guide links to one


def test_a_scottish_rating_counts_and_a_region_can_do_without_months():
    assert rg.rating({"sepa": {"rating": {"value": "Good", "year": 2026}}}) == {"class": "good", "year": 2026}
    assert rg.rating({"sepa": {"page": "https://example.org"}}) == {} == rg.rating({})
    g = {"rules_title": "The rules", "rule": [{"title": "Byelaws", "say": "Text.", "source": ["A", "https://example.org/a"]}]}
    assert rg._months(g) == "" and "Byelaws" in rg._rules(g) and rg._rules({}) == ""


def test_the_guide_mentions_no_death():
    """The site mentions no deaths (Ethan, 26 December 2026)."""
    for path in (Path(__file__).resolve().parents[1] / "guides" / "regions").glob("*.toml"):
        found = re.findall(r"\b(died|dies|dead|deaths?|drown\w*|fatal\w*)\b", path.read_text(), flags=re.I)
        assert not found, f"{path.name}: {found}"

def test_advice_or_a_notice_takes_a_shore_out_and_an_empty_lake_goes(tmp_path, monkeypatch):
    monkeypatch.setitem(rg.LOCAL_ADVICE, "wastwater", {"kind": "advice"})
    spots = SPOTS | {"loweswater": SPOTS["loweswater"] | {"official": [{"restricts": True, "state": "checked"}]}}
    g, html = made(tmp_path, spots)
    assert {i for i, _ in g["left"]} == {"wastwater", "loweswater"} and 'id="wastwater"' not in html
    assert "Ten lakes" in html and "All ten lakes" in html


def test_off_by_default_and_on_with_its_switch(tmp_path, monkeypatch):
    import tomllib
    assert tomllib.loads((Path(__file__).resolve().parents[1] / "switches.toml").read_text())["DIPCAST_REGION_GUIDES"] in ("", "1")
    monkeypatch.delenv("DIPCAST_REGION_GUIDES", raising=False)
    (tmp_path / "guide").mkdir()
    assert bs.write_region_guides(tmp_path, list(SPOTS.values()), root=SITE) == [] and not (tmp_path / "guide").exists()
    assert "guide/" not in bs.every_spot_body([], None)
    assert 'href="guide/lake-district/"' in bs.every_spot_body([], None, guides=[("lake-district", "The Lake District")])
    monkeypatch.setenv("DIPCAST_REGION_GUIDES", "1")
    for h in SHORES:
        if h.get("page") == "water":
            (tmp_path / "water" / h["id"]).mkdir(parents=True)
            (tmp_path / "water" / h["id"] / "index.html").write_text("")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "spots-lite.json").write_text('{"spots": []}')
    assert bs.write_region_guides(tmp_path, list(SPOTS.values()), root=SITE, day=DAY) == [(g["slug"], g["title"]) for g in RAW]
    assert 'class="phone-nav"' in (tmp_path / "guide" / "lake-district" / "index.html").read_text()
