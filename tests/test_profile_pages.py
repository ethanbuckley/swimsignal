"""The site's overflow history pages, spot/<id>/profile/ (docs/MARKETS-2026-10.md, T6), and the page for
clubs, centres and leaders, clubs.html (T7). The profile pages are written from data/upstream/<id>.json and
the annual returns, so these tests give both on disk, made up; the real Ilkley page was checked by hand
against the returns (PR body)."""
import csv
import io
import json
import re
import sys
from html import unescape
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as bs

from dipcast import profile as pf

SPOTS = [
    {"id": "wharfe-ilkley", "name": "Wharfe & Ilkley", "kind": "river", "upstream_summary": {"overflows": 2}, "days": []},
    {"id": "tarn", "name": "A Tarn", "kind": "lake", "days": [],
     "error": "An isolated lake with no river connection in the network: storm overflows cannot reach it by water."},
    {"id": "beck", "name": "A Beck", "kind": "river", "upstream_summary": {"overflows": 0}, "days": []},
    {"id": "gone", "name": "Lost list", "kind": "river", "upstream_summary": {"overflows": 4}, "days": []},
    {"id": "failed", "name": "No forecast", "kind": "river", "days": [], "error": "forecast failed: open-meteo request failed"},
]


def upstream_file(site: Path) -> None:
    (site / "data" / "upstream").mkdir(parents=True, exist_ok=True)
    rows = [{"site_id": "B2", "site_name": "Bridge Lane/CSO", "company": "Yorkshire Water", "distance_km": 21.8,
             "lake_distance_km": 0.0, "travel_h": 12.1, "weight": 0.003, "has_live": False},
            {"site_id": "A1", "site_name": "GRASSINGTON/STW", "company": "Yorkshire Water", "distance_km": 0.4,
             "lake_distance_km": 0.1, "travel_h": 0.3, "weight": 0.98, "has_live": True}]
    (site / "data" / "upstream" / "wharfe-ilkley.json").write_text(json.dumps({"id": "wharfe-ilkley", "overflows": rows}))


def returns(path: Path) -> Path:
    rows = []
    for y in pf.YEARS:
        rows.append({"site_id": "A1", "year": y, "spills": 10, "spill_hours": 20.0, "edm_operational_pct": 100.0})
        if y >= 2023:
            rows.append({"site_id": "B2", "year": y, "spills": 2, "spill_hours": 5.0, "edm_operational_pct": 67.0})
    pd.DataFrame(rows).to_parquet(path)
    return path


def text(page: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", page.split("<main", 1)[1].split("</main>")[0])))


def test_a_profile_page_joins_the_spots_overflows_to_their_returns(tmp_path):
    upstream_file(tmp_path)
    for s in SPOTS:
        (tmp_path / "spot" / s["id"]).mkdir(parents=True)
    assert bs.write_profiles(tmp_path, SPOTS, token="abcdefghij0123456789", returns=returns(tmp_path / "r.parquet")) == 1
    page = (tmp_path / "spot" / "wharfe-ilkley" / "profile" / "index.html").read_text()
    assert "<title>Overflow history: Wharfe &amp; Ilkley · SwimSignal</title>" in page and '<base href="../../../">' in page
    assert "cloudflareinsights" in page and '<header class="top">' in page and 'class="site-foot"' in page
    words = text(page)
    # The caveat first, before any figure; the credits last; never "safe".
    assert words.index("It is not a water test") < words.index("In short") < words.index("Sources and credits")
    assert pf.CREDITS in words and "safe" not in words.lower()
    assert "2 monitored storm overflows drain into the water within 60 km upstream; 1 of them within 10 km." in words
    assert "1 of them are in the water companies' live feeds. The spot's page says how many report right now." in words and "The nearest is 0.5 km upstream." in words   # river and lake together
    # Each year: 2021 has A1 alone; 2025 both, with hours weighted by reach.
    assert re.search(r"<tr><td>2021</td><td class=\"num\">1</td><td class=\"num\">10</td><td class=\"num\">20</td>", page)
    assert re.search(r"<tr><td>2025</td><td class=\"num\">2</td><td class=\"num\">12</td><td class=\"num\">25</td><td class=\"num\">20</td>", page)
    # The overflows, most reach first: the plain name, then the company's own and the id (levels.js's
    # overflowNames), with the phone layout's labels.
    a1, b2 = page.index("Grassington sewage works overflow"), page.index("Bridge Lane storm overflow")
    assert a1 < b2 and '<span class="muted">Grassington/STW · A1</span>' in page
    assert '<td class="num" data-l="Weight">&lt;1%</td>' in page and '<td class="num" data-l="Monitor uptime 2025">67%</td>' in page
    assert '<td class="num" data-l="Hours away">under 1</td>' in page and '<td class="num" data-l="Spills 2023">2</td>' in page
    # The short pages say why there is no list.
    short = {s["id"]: text((tmp_path / "spot" / s["id"] / "profile" / "index.html").read_text()) for s in SPOTS[1:]}
    assert "The river network links no monitored storm overflow to this lake" in short["tarn"] and pf.OTHER_RISKS in short["tarn"]
    assert "No monitored storm overflow was found within 60 km upstream" in short["beck"] and pf.OTHER_RISKS in short["beck"]
    assert "not in this update" in short["gone"] and "has no forecast in this update" in short["failed"]
    assert all("It is not a water test" in t and "In short" not in t for t in short.values())


def test_without_the_annual_returns_the_pages_still_list_the_overflows(tmp_path):
    upstream_file(tmp_path)
    (tmp_path / "spot" / "wharfe-ilkley").mkdir(parents=True)
    assert bs.write_profiles(tmp_path, SPOTS[:1], returns=tmp_path / "missing.parquet") == 1
    words = text((tmp_path / "spot" / "wharfe-ilkley" / "profile" / "index.html").read_text())
    assert "Grassington/STW" in words and "2021 0 0 0 0" in words


def test_full_list_download_keeps_small_weights_missing_returns_and_scope(tmp_path):
    upstream_file(tmp_path)
    spot = {**SPOTS[0], "name": "Wharfe, Ilkley", "upstream_summary": {"overflows": 1, "too_far": 1}}
    bs.write_profiles(tmp_path, [spot], returns=returns(tmp_path / "r.parquet"))
    folder = tmp_path / "spot" / spot["id"] / "profile"
    page = (folder / "index.html").read_text()
    assert "The forecast counts 1 of these overflows; 1 has a model weight too small to count. This history includes all 2." in text(page)
    assert 'href="spot/wharfe-ilkley/profile/monitored-storm-overflows.csv" download' in page
    rows = list(csv.DictReader(io.StringIO((folder / "monitored-storm-overflows.csv").read_text(encoding="utf-8-sig"))))
    assert [r["site_id"] for r in rows] == ["A1", "B2"]
    assert rows[0]["spot_name"] == "Wharfe, Ilkley" and rows[1]["weight"] == "0.003"
    assert rows[1]["spills_2021"] == "" and float(rows[1]["spills_2025"]) == 2
    assert rows[0]["record_type"] == "monitored storm overflow; not a treated-effluent outlet inventory"
    assert rows[0]["credits"] == pf.CREDITS and "status" not in rows[0]
    assert not (tmp_path / "spot" / "tarn" / "profile" / "monitored-storm-overflows.csv").exists()


def test_csv_preserves_unicode_and_quotes_external_formula_text():
    t = pf.with_returns(pd.DataFrame([{"site_id": "X", "site_name": '=HYPERLINK("url")', "company": "Dŵr Cymru",
                                      "distance_km": 1, "travel_h": 2, "weight": 0.5}]), wide=pf.yearly(pd.DataFrame(columns=pf.RETURN_FIELDS)))
    data = pf.upstream_csv({"id": "x", "name": "A river"}, t)
    assert data.startswith("\ufeff")
    row = next(csv.DictReader(io.StringIO(data.lstrip("\ufeff"))))
    assert row["site_name"] == '\'=HYPERLINK("url")' and row["company"] == "Dŵr Cymru"


def test_write_pages_writes_a_profile_for_every_spot_page_and_lists_them(tmp_path):
    (tmp_path / "data").mkdir()
    upstream_file(tmp_path)
    bs.write_pages(tmp_path, SPOTS[:3] + [{"id": "Bad Id", "name": "Odd", "kind": "river", "days": []}],
                   root="https://example.org/", day="2026-10-06")
    for i in ("wharfe-ilkley", "tarn", "beck"):
        assert (tmp_path / "spot" / i / "profile" / "index.html").exists(), i
    sm = (tmp_path / "sitemap.xml").read_text()
    assert "<loc>https://example.org/spot/tarn/profile/</loc>" in sm and "<loc>https://example.org/clubs.html</loc>" in sm
    # Linked from the spot's page (its overflows tile) and the organisers' table, for a spot with a page.
    app = (bs.TEMPLATE.parent / "index.html").read_text()
    assert "<a href=\"spot/${d.id}/profile/\">Overflow history, 2021 to 2025</a>" in app
    assert "spot/${esc(s.id)}/profile/\">Overflow history, 2021 to 2025</a>" in (bs.TEMPLATE.parent / "organisers.js").read_text()
    # Not on the data page, which lists data files, and not stored for offline use.
    assert "/profile/" not in (tmp_path / "data.html").read_text() and "profile" not in (bs.TEMPLATE.parent / "sw.js").read_text()



def share(page: str) -> dict:
    return {m.group(1): unescape(m.group(2)) for m in re.finditer(r'<meta (?:property|name)="((?:og|twitter):[^"]+)" content="([^"]*)">', page)}


def test_a_profile_page_has_the_same_link_preview_tags_as_the_other_pages(tmp_path):
    """A link to a spot's overflow history (shared, or found by a search) had a canonical link but no
    preview: no og: or twitter: tags (26 Oct 2026). It now has build_site.page_meta's set, from the page's
    own title, description and address, with the site's shared picture: not the spot's card, which shows
    today's level."""
    (tmp_path / "data").mkdir()
    upstream_file(tmp_path)
    bs.write_pages(tmp_path, SPOTS[:3], root="https://example.org/", day="2026-10-06")
    page = (tmp_path / "spot" / "wharfe-ilkley" / "profile" / "index.html").read_text()
    tags = share(page)
    other = share(bs.page_meta("T", "D", "https://example.org/x", "https://example.org/"))
    assert set(tags) == set(other)   # the same tags as every other page
    title = unescape(re.search(r"<title>([^<]+)</title>", page).group(1))
    description = unescape(re.search(r'<meta name="description" content="([^"]+)">', page).group(1))
    canonical = re.search(r'<link rel="canonical" href="([^"]+)">', page).group(1)
    assert tags["og:title"] == title == "Overflow history: Wharfe & Ilkley · SwimSignal"   # escaped once in the HTML
    assert tags["og:description"] == description and "2021 to 2025" in description
    assert tags["og:url"] == canonical == "https://example.org/spot/wharfe-ilkley/profile/"
    assert tags["og:image"] == "https://example.org/icons/share.jpg" and tags["og:image"] == other["og:image"]
    assert (bs.TEMPLATE.parent / "icons" / "share.jpg").exists()
    assert "cards/spot/" not in page   # never the spot's card with today's level
    for words in (tags["og:title"], tags["og:description"]):
        assert not re.search(r"\b(risk|safe|today|right now|forecast)\b", words, re.I), words
    assert 'content="Overflow history: Wharfe &amp; Ilkley · SwimSignal"' in page   # escaped in the attribute
    # Every spot's history page has them, the one without overflows too.
    for i in ("tarn", "beck"):
        assert share((tmp_path / "spot" / i / "profile" / "index.html").read_text())["og:url"] == f"https://example.org/spot/{i}/profile/"


def test_a_profile_page_without_its_address_has_no_preview(tmp_path):
    """Without the published address there is no canonical link, and no preview either: an og:url or
    og:image must be absolute."""
    page = pf.site_page(SPOTS[0], None, "", url=None, root="https://example.org/")
    assert "og:" not in page and "twitter:" not in page and "{{share}}" not in page
    assert "og:" not in pf.site_page(SPOTS[0], None, "", url="https://example.org/spot/x/profile/", root=None)


def action_lines() -> dict:
    js = (bs.TEMPLATE.parent / "levels.js").read_text()
    out = {k: re.search(rf"\b{k}: '([^']+)'", js).group(1) for k in ("low", "moderate", "high")}
    out["very high"] = re.search(r"veryHighAction = when => `(Avoid swimming here)\$\{[^}]*\}(: [^`]+)`", js).expand(r"\1\2")
    out["plain"] = re.search(r"PLAIN_ACTION = '([^']+)'", js).group(1)
    out["other"] = re.search(r"OTHER_RISKS = '([^']+)'", js).group(1)
    return out


def test_the_clubs_page_uses_the_sites_own_words_and_says_its_limits_first(tmp_path):
    bs.write_pages(tmp_path, SPOTS[:1], root="https://example.org/", day="2026-10-06")
    page = (tmp_path / "clubs.html").read_text()
    assert "<title>For organisations · SwimSignal</title>" in page and 'href="/' not in page
    words = text(page)
    for k, line in action_lines().items():
        assert line in words, k
    assert words.index("What it cannot do") < words.index("The same level, different exposure")
    # The tools second, straight after the limits (5 Nov 2026: they were ninth).
    heads = re.findall(r"<h2[^>]*>([^<]+)</h2>", page.split("<main", 1)[1])
    assert heads[:2] == ["What it cannot do", "Tools for planning a session"], heads
    assert "It is a forecast, not a water test." in words and "0800 80 70 60" in words
    for name in ("Swimming", "Ghyll scrambling and gorge walking", "Kayaking, canoeing and paddleboarding",
                 "Dinghy sailing and windsurfing", "Rowing"):
        assert f"<dt>{name}</dt>" in page, name
    # Quotes, word for word as their pages had them on 6 Oct 2026, each linked to its source.
    for q in ('"Has there been heavy rainfall or extended dry periods in recent days?"',
              '"Are there CSOs upstream of your paddling location?"',
              '"No water based activity should proceed if there are any concerns around water contamination in the planned location."'):
        assert q in words, q
    for href in ("https://paddleuk.org.uk/water-quality-dont-get-sick-doing-what-you-love/",
                 "https://www.scouts.org.uk/volunteers/running-your-section/programme-guidance/information-for-volunteers/general-activity-guidance-a-z/water-safety-waterborne-diseases-and-immersion",
                 "https://www.rya.org.uk/making-a-difference/water-quality-our-position/"):
        assert f'href="{href}"' in page, href
    for href in ("methods.html#level", "methods.html#actions", "organisers.html", "widget.html", "terms.html",
                 "organisers.html#sites-maker", "record.html", "coverage.html", "verification.html", "spot/bw-uke4100-08901/profile/"):
        assert f'href="{href}"' in page, href
    # Each tool linked once, under one name (review of 5 Dec 2026): the organisers' page is "Brief a session", and the
    # sites view, made on the organisers' page, is "Compare your venues", no longer also "A sites view" at sites.html.
    assert page.count('href="organisers.html"') == 1 and page.count('href="organisers.html#sites-maker"') == 1
    assert 'href="sites.html"' not in page and "The organisers' page" not in page and "A sites view" not in page
    # Level words carry "risk"; short sentences, most under 20 words.
    assert not re.search(r"\b(low|moderate|high|very high)\b(?! risk| and| or|,)", words.split("What the levels mean")[1].split("There are four levels")[0])
    sents = [s for s in re.split(r"(?<=[.?!])\s+", words) if len(s.split()) > 2]
    assert sum(len(s.split()) < 20 for s in sents) / len(sents) > 0.75
    # The one entry for organisations: linked from About, the home page's foot and the header; it links the organisers' page.
    assert 'href="clubs.html">For organisations</a>' in (tmp_path / "about.html").read_text()
    home = (tmp_path / "index.html").read_text()
    assert '<a href="clubs.html">For organisations</a>' in home and '<a href="organisers.html">For event organisers</a>' not in home
    assert 'href="organisers.html"' in page


def test_a_share_is_said_as_the_nearest_simple_fraction():
    said = {p: bs.share_words(p) for p in (0.208, 0.409, 0.5, 0.26, 0.31, 0.34, 0.66, 0.74, 0.12, 0.875, 0.049, 0.951)}
    assert said == {0.208: "about one in five", 0.409: "about two in five", 0.5: "about one in two",
                    0.26: "about one in four", 0.31: "about three in ten", 0.34: "about one in three",
                    0.66: "about two in three", 0.74: "about three in four", 0.12: "about one in ten",
                    0.875: "about nine in ten", 0.049: "fewer than one in twenty", 0.951: "nearly all"}
    # 16.7% of spills warned of (11 Oct 2026) read "about one in five" before sixths were offered.
    assert bs.share_words(223 / 1335) == "about one in six" and bs.share_words(5 / 6) == "about five in six"


def test_the_clubs_page_fills_its_warning_figures_from_the_live_scores(tmp_path):
    (tmp_path / "data").mkdir()
    table = {"level": "high", "hit_rate": 0.31, "warnings_true": 0.52, "first_day": "2026-12-29", "last_day": "2027-01-04"}
    (tmp_path / "data" / "verification.json").write_text(json.dumps({"live": {"warning_table": table}}))
    bs.write_pages(tmp_path, SPOTS[:1], root="https://example.org/", day="2027-01-05")
    words = text((tmp_path / "clubs.html").read_text())
    assert ("It misses most spills. Its live scores ran from 29 December 2026 to 4 January 2027. At the high risk line, "
            "it warned of about three in ten spills. About one in two of its warnings were followed by a spill.") in words
    # With the scorer's count of days and its warnings by company (11 Oct 2026): the days are counted, not spanned,
    # and the hits at the one company the model learned from are set apart.
    oct11 = {"level": "high", "hit_rate": 223 / 1335, "warnings_true": 223 / 560, "first_day": "2026-09-29", "last_day": "2026-10-10",
             "n_days": 10, "hits": 223, "trained_on": "United Utilities",
             "by_company": [{"company": "United Utilities", "hits": 208, "misses": 489}, {"company": "Anglian Water", "hits": 0, "misses": 127},
                            {"company": "Yorkshire Water", "hits": 15, "misses": 496}]}
    (tmp_path / "data" / "verification.json").write_text(json.dumps({"live": {"warning_table": oct11}}))
    bs.write_pages(tmp_path, SPOTS[:1], root="https://example.org/", day="2026-10-11")
    words = text((tmp_path / "clubs.html").read_text())
    assert ("It misses most spills. Its live scores cover 10 days between 29 September and 10 October 2026. At the high risk line, "
            "it warned of about one in six spills. About two in five of its warnings were followed by a spill. 208 of the 223 "
            "warnings that came true were at United Utilities, the one company the spill model learned from. At the other "
            "companies, so far, it warned of fewer than one in twenty spills.") in words
    # The About page's "How good it is" gives the same figures (5 Nov 2026: it gave none), since 5 Dec 2026 as two
    # figures over its words, which then leave the two shares out so each is said once.
    about = (tmp_path / "about.html").read_text()
    assert ('<dl class="figs two"><div style="--share:17%"><dt>17%</dt><dd>of spills warned of, at the high risk line</dd></div>'
            '<div style="--share:40%"><dt>40%</dt><dd>of its warnings followed by a spill</dd></div></dl>') in about
    assert ("It misses most spills. Its live scores cover 10 days between 29 September and 10 October 2026. 208 of the 223 "
            "warnings that came true were at United Utilities") in text(about)
    assert "about one in six" not in text(about) and "WARN_FIGS" not in about
    # With two models in use (warning_table.live_status) no sentence says the model learned from one company only.
    (tmp_path / "data" / "verification.json").write_text(json.dumps({"live": {"warning_table": {**oct11, "live_status": True}}}))
    bs.write_pages(tmp_path, SPOTS[:1], root="https://example.org/", day="2026-10-11")
    for page in ("clubs.html", "about.html"):
        words = text((tmp_path / page).read_text())
        assert "the one company" not in words and bs.TWO_MODELS in words, page
    # Counts over a thousand with commas, as the Accuracy page writes them (5 Nov 2026: "990 of the 2990").
    big = {**oct11, "hits": 2990, "by_company": [{"company": "United Utilities", "hits": 990, "misses": 489}, *oct11["by_company"][1:]]}
    (tmp_path / "data" / "verification.json").write_text(json.dumps({"live": {"warning_table": big}}))
    bs.write_pages(tmp_path, SPOTS[:1], root="https://example.org/", day="2026-10-11")
    for page in ("clubs.html", "about.html"):
        assert "990 of the 2,990 warnings that came true" in text((tmp_path / page).read_text()), page
    # Without the table, or with a field missing, the page's own words stay.
    fallback = "it warned of about one in five spills. About two in five of its warnings were followed by a spill."
    for v in ({}, {"live": {"warning_table": {**table, "hit_rate": None}}}, None):
        f = tmp_path / "data" / "verification.json"
        if v is None:
            f.unlink()
        else:
            f.write_text(json.dumps(v))
        bs.write_pages(tmp_path, SPOTS[:1], root="https://example.org/")
        assert fallback in text((tmp_path / "clubs.html").read_text()), v
        assert fallback in text((tmp_path / "about.html").read_text()), v
        assert 'class="figs two"' not in (tmp_path / "about.html").read_text(), v   # no figures without the table


def test_an_overflow_at_the_spot_is_under_a_tenth_of_a_km_not_zero(tmp_path):
    # Henley, 5 Nov 2026: Friday Street pumping station at distance 0.0 made "The nearest is 0.0 km upstream".
    upstream_file(tmp_path)
    f = tmp_path / "data" / "upstream" / "wharfe-ilkley.json"
    d = json.loads(f.read_text())
    d["overflows"][1].update(distance_km=0.0, lake_distance_km=0.0)
    f.write_text(json.dumps(d))
    (tmp_path / "spot" / "wharfe-ilkley").mkdir(parents=True)
    bs.write_profiles(tmp_path, SPOTS[:1], returns=returns(tmp_path / "r.parquet"))
    words = text((tmp_path / "spot" / "wharfe-ilkley" / "profile" / "index.html").read_text())
    assert "The nearest is under 0.1 km upstream." in words and "0.0 km upstream" not in words


def test_a_long_list_shows_the_ten_with_most_weight_and_folds_the_rest(tmp_path):
    """Readability pass, 5 Nov 2026: past ten overflows the page shows the ten with the most model weight, then
    the rest in a fold that says how many there are in all; the CSV keeps every one. Ten or fewer: no fold."""
    (tmp_path / "data" / "upstream").mkdir(parents=True)
    rows = [{"site_id": f"S{i:02d}", "site_name": f"Site {i}/CSO", "company": "Yorkshire Water", "distance_km": float(i),
             "lake_distance_km": 0.0, "travel_h": float(i), "weight": round(1 - i / 20, 3), "has_live": True} for i in range(12)]
    (tmp_path / "data" / "upstream" / "wharfe-ilkley.json").write_text(json.dumps({"id": "wharfe-ilkley", "overflows": rows}))
    spot = {**SPOTS[0], "upstream_summary": {"overflows": 12}}
    (tmp_path / "spot" / spot["id"]).mkdir(parents=True)
    bs.write_profiles(tmp_path, [spot], returns=tmp_path / "missing.parquet")
    page = (tmp_path / "spot" / spot["id"] / "profile" / "index.html").read_text()
    shown, fold = page.split('<details class="fold"><summary>The other 2 overflows</summary>')
    shown = shown.split("<h2>The overflows, by model weight</h2>")[1]
    assert re.findall(r"· (S\d\d)</span>", shown) == [f"S{i:02d}" for i in range(10)]
    assert re.findall(r"· (S\d\d)</span>", fold.split("</details>")[0]) == ["S10", "S11"]
    assert "The 10 whose spills matter most here, in order; the other 2 are in the fold under them." in text(page)
    assert 'href="spot/wharfe-ilkley/profile/monitored-storm-overflows.csv" download>Download all 12' in page
    listed = (tmp_path / "spot" / spot["id"] / "profile" / "monitored-storm-overflows.csv").read_text(encoding="utf-8-sig")
    assert len(list(csv.DictReader(io.StringIO(listed)))) == 12
    # Two overflows: one table, no fold.
    upstream_file(tmp_path)
    bs.write_profiles(tmp_path, SPOTS[:1], returns=tmp_path / "missing.parquet")
    two = (tmp_path / "spot" / "wharfe-ilkley" / "profile" / "index.html").read_text()
    assert "All 2, the one whose spills matter most here first." in text(two) and "overflows</summary>" not in two
