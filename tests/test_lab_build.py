"""The Research Lab as the build writes it to lab/: every file a page or script reads is there, and nothing points
back into the repository (prototypes/research-lab/ reads data/research/ as committed; the site cannot)."""
import json
import math
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_site  # noqa: E402



@pytest.fixture(scope="module")
def site(tmp_path_factory) -> Path:
    site = tmp_path_factory.mktemp("site")
    assert build_site.write_lab(site) >= 12   # the front page and eleven exhibits, at least
    return site


def _files(site: Path, *suffixes: str) -> list[Path]:
    lab = site / "lab"
    return [f for f in sorted(lab.rglob("*")) if f.suffix in suffixes and (lab / "data") not in f.parents]


def _local(ref: str) -> bool:
    return not re.match(r"[a-z]+:|#|//", ref) and "${" not in ref


def test_nothing_reaches_into_the_repository(site):
    # No path climbs above the site's root: three steps up at most from an exhibit, four from a page inside one
    # (workspace/whatif/, 28 Nov 2026).
    for f in _files(site, ".html", ".js", ".css"):
        s, depth = f.read_text(), len(f.relative_to(site).parts) - 1
        assert "../" * max(3, depth + 1) not in s and "../src/dipcast" not in s, f


# What a Lab page may link outside lab/: the site's own pages and files, which the rest of the build writes.
SITE_FILES = {"", "index.html", "page.css", "icons/icon.svg", "icons/apple-touch-icon.png", "plan/", "saved/", "verification.html",
              "about.html", "clubs.html", "research.html", "feedback.html", "terms.html", "privacy.html", "sampling-planner.html",
              "methods.html", "spots.html", "coverage.html"}   # the foot's links, the same on every page (12 Nov 2026)


def test_every_read_resolves(site):
    missing, outside = [], set()
    for f in _files(site, ".html", ".js"):
        s, base = f.read_text(), f.parent
        consts = dict(re.findall(r"\b(DATA|PATHS) = '([^']*)'", s))
        refs = [consts[k] + x for k, x in re.findall(r"\b(DATA|PATHS) \+ '([^']+)'", s)]
        refs += re.findall(r"fetch\('([^'$]+)'\)", s)
        refs += re.findall(r"'((?:\.\./)+[^'$]+\.json)'", s)
        if f.suffix == ".html":
            refs += [r for r in re.findall(r'(?:src|href)="([^"]+)"', s) if _local(r)]
        for r in refs:
            p = (base / r.split("?")[0].split("#")[0]).resolve()
            if (site / "lab") not in p.parents and p != (site / "lab").resolve():
                rel = "" if p == site.resolve() else p.relative_to(site.resolve()).as_posix()
                outside.add(rel + "/" if rel and r.split("?")[0].split("#")[0].endswith("/") else rel)
                continue
            if not (p.is_file() or (p / "index.html").is_file()):
                missing.append(f"{f.relative_to(site)}: {r}")
    assert not missing, missing
    assert outside <= SITE_FILES, outside - SITE_FILES   # nothing else leaves the Lab


def test_the_sites_shell(site):
    # The site's stylesheet, header and phone bar on every page; the stand-in header a repository preview shows is gone.
    # Since 8 Dec 2026 no bar of every exhibit (nine did not fit the frame): an exhibit has one link back, over its title.
    for f in _files(site, ".html"):
        s, up = f.read_text(), "../" * (len(f.relative_to(site).parts) - 1)
        assert f'<link rel="stylesheet" href="{up}page.css">' in s, f
        assert build_site.site_header(up, "lab/") in s and s.count('<header class="top">') == 1, f
        assert s.count('<nav class="phone-nav" aria-label="Main">') == 1 and f'<a href="{up}clubs.html">For organisations</a>' in s, f   # the phone's More
        assert "labnav" not in s, f
        crumb = re.findall(r'<nav class="crumb" aria-label="Research Lab"><div class="wrap">(.*?)</div></nav>', s, re.S)
        if f == site / "lab" / "index.html":
            assert crumb == [], f
        else:
            assert len(crumb) == 1 and crumb[0].count("<a ") == 1 and '<a href="../">' in crumb[0], f


def test_exhibits_end_with_the_next_and_the_way_back(site):
    for d in ("lake-from-space", "pollution", "forecasts", "workspace", "sampling", "overflow-ledger", "rivers", "lakes", "algae-weather", "beach-rain", "storm"):
        s = (site / "lab" / d / "index.html").read_text()
        assert '<nav class="pager" aria-label="More research">' in s and ">Back to the forecasts</a>" in s, d


def test_the_pager_names_each_exhibit_by_its_own_title(site):
    """11 December 2026: the pager called exhibits 6 to 9 "Overflow ledger", "River tests", "Lake tests" and "Algae
    weather", names no page used, and exhibit 1 led back to "All seven exhibits" of nine."""
    lab = site / "lab"
    front = (lab / "index.html").read_text()
    exhibits = re.findall(r'<a class="ex" href="([a-z-]+/)"', front)
    titles = {d: re.search(r"<h1[^>]*>(.*?)</h1>", (lab / d / "index.html").read_text(), re.S)[1].strip() for d in exhibits}
    assert len(titles) == 11
    for d in titles:
        pager = re.search(r'<nav class="pager".*?</nav>', (lab / d / "index.html").read_text(), re.S)[0]
        for href, small, name in re.findall(r'href="\.\./([a-z-]*/?)"><small>(.*?)</small><b>(.*?)</b>', pager):
            if href:
                assert name == titles[href], (d, href, name)
            else:
                assert "All our research" in small and name == "Research Lab", (d, small)


def test_the_front_page_asks_and_answers(site):
    """22 December 2026: eleven questions in four groups, each a link to the page whose title is the same question, with
    its answer and the kind of evidence it rests on, each kind explained at the foot. No exhibit numbers."""
    lab = site / "lab"
    s = (lab / "index.html").read_text()
    rows = re.findall(r'<li><a class="ex" href="([a-z-]+)/"><h3>(.*?)</h3><p>(.*?)</p>.*?<p class="kind">(.*?)</p></a></li>', s)
    assert len(rows) == 11 and s.count('<section class="grp">') == 4
    said = dict(re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", s))
    for d, q, answer, kind in rows:
        assert re.search(r"<h1[^>]*>(.*?)</h1>", (lab / d / "index.html").read_text(), re.S)[1] == q
        assert answer and kind in said
    assert "Exhibit" not in re.sub(r"<!--.*?-->|<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
    covers = lab / "assets" / "covers"   # still on the Research and Accuracy pages
    assert sorted(f.stem for f in covers.iterdir()) == sorted(d for d, *_ in rows)


def test_the_front_pages_figures_are_the_files_own(site):
    """The answers are written out, so each figure in them is held to the file it came from."""
    lab, data = site / "lab", build_site.ROOT / "data" / "research"
    s = (lab / "index.html").read_text()
    r = json.loads((lab / "forecasts" / "exploration.json").read_text())["ecoli"]["river"]
    m = r["at_line"]["model"]
    assert f"identified {m['hits']} of {r['over_900']} high readings at rivers, and raised {m['false_alarms']} false alarms" in s
    e = json.loads((data / "coastal_rain_history.v1.json").read_text())["nations"]["england"]
    assert f"{100 * e['after_rain']['share_over_500']:.1f}% of samples were high after rain, against {100 * e['dry']['share_over_500']:.1f}% after two dry days" in s
    g = json.loads((lab / "sampling" / "gaps.json").read_text())["spots"]
    assert f"no lab samples for {sum(not x['ea'] and not x['local'] for x in g)} of the {len(g)} spots" in s
    w = json.loads((lab / "algae-weather" / "reads.json").read_text())["weights"]["tmax"]
    assert f"a week {w['sd']:.1f} °C warmer than usual raises the odds of algae being seen by about {round(100 * (math.exp(w['per_sd']) - 1))}%" in s
    led = json.loads((data / "overflow_ledger.v1.json").read_text())
    per: dict = {}
    for links in led["overflows"]["links"]:
        for ln in links or []:
            per.setdefault(ln[0], []).append(ln[1])
    assert f"At {sum(max(v) >= sum(v) / 2 for v in per.values())} of the {len(per)} spots with an overflow upstream" in s


def test_a_page_opened_from_a_place_leads_with_it(site):
    """22 December 2026: from a place's page, the place's name came 1,500 to 3,500 px down a phone's page."""
    lab = site / "lab"
    js = (lab / "lab.js").read_text()
    assert "function atPlace(" in js and 'class="to-spot"' in js
    for f in ("pollution/pollution.js", "sampling/sampling.js", "overflow-ledger/ledger.js", "forecasts/forecasts.js",
              "lake-from-space/exhibit.js", "algae-weather/algae.js", "workspace/workspace.js"):
        assert "LAB.atPlace({" in (lab / f).read_text(), f
    assert "Nearest, by model time" not in (lab / "pollution" / "pollution.js").read_text()   # no headline arrival time


def test_lab_links_name_only_what_an_exhibit_holds(tmp_path):
    spots = [{"id": i} for i in ("bw-uke4100-08901", "osm-windermere-waterhead", "bw-ukd1203-45675", "thames-henley", "nowhere")]
    assert build_site.attach_lab_links(spots) == 4   # exhibits 5 and 6 hold thames-henley (11 December 2026)
    by = {s["id"]: s.get("lab") for s in spots}
    keys = ("lake", "bw", "ws", "lt", "aw")
    assert {k: v for k, v in by["bw-uke4100-08901"].items() if k in keys} == {"bw": "uke4100-08901", "ws": "wharfe-ilkley"}
    assert {k: v for k, v in by["osm-windermere-waterhead"].items() if k in keys} == {"ws": "windermere"}
    assert {k: v for k, v in by["bw-ukd1203-45675"].items() if k in keys} == {"lake": "bw-ukd1203-45675", "bw": "ukd1203-45675", "ws": "windermere", "lt": True, "aw": "ukd1203-45675"}   # exhibits 8 and 9
    assert {k: v for k, v in by["thames-henley"].items() if k in keys} == {} and by["nowhere"] is None
    # Exhibits 5 and 6: the samples held, and the overflows counted with the largest one's share of the summed weight.
    ea, local, y0, y1 = by["thames-henley"]["sg"]
    assert ea >= 0 and local >= 0 and y0 <= y1
    n, top, half = by["thames-henley"]["lg"]
    assert n > 1 and 0 < top <= 1 and 1 <= half <= n
    assert by["bw-uke4100-08901"]["sg"][0] > 0   # Ilkley's EA samples
    assert "lab" in build_site.DETAIL_FIELDS   # a spot's own file, not the list's
    # What each exhibit shows there (11 December 2026), for the place's Research Lab tile: readings, not test scores.
    w = by["bw-ukd1203-45675"]
    assert set(w["sat"]) == {"date", "ndci", "exp"} and len(w["sat"]["date"]) == 10 and -1 <= w["sat"]["ndci"] <= 1
    seen, n, y0, y1 = w["checks"]
    assert 0 <= seen <= n and y0 <= y1
    assert by["bw-uke4100-08901"]["samples"][0] >= by["bw-uke4100-08901"]["samples"][1] > 0
    # Exhibit 3's own counts for the river place's tile (11 December 2026): of those over 900, flagged plus missed.
    n, over, hits, misses, false_alarms = by["bw-uke4100-08901"]["samples"]
    assert hits + misses == over and 0 <= false_alarms <= n - over
    assert "sat" not in by["bw-uke4100-08901"] and "checks" not in by["bw-uke4100-08901"]   # a river: no lake readings


def test_the_labs_overflow_count_is_the_forecasts_own():
    """22 December 2026: at Armathwaite the Lab's tile said the forecast counts 60 overflows, Upstream that it counts 59.
    The ledger traces 60; one weighs too little there to count (forecast.weighted_here)."""
    led = json.loads((build_site.ROOT / "data" / "research" / "overflow_ledger.v1.json").read_text())
    i = next(k for k, s in enumerate(led["spots"]) if s["id"] == "eden-armathwaite")
    w = [ln[1] for links in led["overflows"]["links"] for ln in links or [] if ln[0] == i]
    counted = [x for x in w if round(x, 3) >= build_site.COUNT_WEIGHT]
    assert 0 < len(counted) < len(w)
    bare, live = {"id": "eden-armathwaite"}, {"id": "eden-armathwaite", "upstream_summary": {"overflows": 57}}
    build_site.attach_lab_links([bare, live])
    assert bare["lab"]["lg"][0] == len(counted) and live["lab"]["lg"][0] == 57   # the build's own count wins


def test_exhibit_1_keeps_captured_checked_and_why_apart(site):
    """22 December 2026: the five small pictures were called each lake's newest and were pictures made on 1 November."""
    js = (site / "lab" / "lake-from-space" / "exhibit.js").read_text()
    assert "each on its newest picture" not in js
    assert "const c = newestPicture(id)" in js and "Captured ${fmt(c.datetime)}" in js
    for label in ("Image captured", "Last checked for a newer one", "Newer images"):
        assert f"['{label}'," in js, label


def test_lab_places_lists_each_exhibits_places(tmp_path):
    (tmp_path / "lab").mkdir()
    spots = [{"id": "bw-ukd1203-45675", "name": "Windermere, Rayrigg Meadow", "upstream_summary": {"overflows": 4}},
             {"id": "wharfe-burnsall", "name": "Wharfe at Burnsall", "upstream_summary": {"overflows": 2}},
             {"id": "quiet", "name": "A quiet tarn", "upstream_summary": {"overflows": 0}},
             {"id": "pt", "name": "A point", "source": "unlisted", "upstream_summary": {"overflows": 3}},
             {"id": "scot-lomond-balloch", "name": "Balloch", "upstream_summary": {"overflows": 2}}]
    build_site.attach_lab_links(spots)
    assert spots[-1]["lab"] == {"op": False}   # overflows upstream, but exhibit 2's export never traced them: not linked to it
    counts = build_site.write_lab_places(tmp_path, spots)
    ex = json.loads((tmp_path / "lab" / "places.json").read_text())["exhibits"]
    assert counts["pollution"] == 2 and [r[0] for r in ex["pollution"]] == ["wharfe-burnsall", "bw-ukd1203-45675"]   # by name; no point
    assert ex["lake-from-space"] == [["bw-ukd1203-45675", "Windermere, Rayrigg Meadow", "lake-from-space/#lake=bw-ukd1203-45675"]]
    assert ex["workspace"][0][2] == "workspace/#c=windermere&spot=bw-ukd1203-45675"
    assert ex["lakes"][0][2] == "lakes/" and ex["algae-weather"][0][2] == "algae-weather/#lake=ukd1203-45675"
    assert not any("quiet" == r[0] for rows in ex.values() for r in rows)
    assert ["wharfe-burnsall", "sampling/#spot=wharfe-burnsall"] in [[r[0], r[2]] for r in ex["sampling"]]
    assert ["wharfe-burnsall", "overflow-ledger/#spot=wharfe-burnsall"] in [[r[0], r[2]] for r in ex["overflow-ledger"]]
    assert build_site.write_lab_places(tmp_path / "none", spots) == {}


def test_no_fonts_of_its_own(site):
    # page.css gives the Lab the site's fonts; lab.css declares none, so there is one copy to keep.
    assert "@font-face" not in (site / "lab" / "lab.css").read_text()


def test_pictures_and_paths_are_copied(site):
    lab = site / "lab"
    imagery = json.loads((lab / "data" / "lake_imagery.v1.json").read_text())
    urls = [sc[k] for x in imagery["sites"] for sc in x["scenes"] for k in ("image_url", "mask_url", "index_url") if sc.get(k)]
    assert urls and all((lab / "data" / u).is_file() for u in urls)
    spots = json.loads((lab / "assets" / "paths" / "index.json").read_text())["spots"]
    assert all((lab / "assets" / "paths" / f"{s['id']}.json").is_file() for s in spots if not s.get("note"))


def test_left_out(site):
    lab = site / "lab"
    assert not list(lab.rglob("shots")) and not list(lab.rglob("*.md"))
    for f in _files(site, ".html"):
        s = f.read_text()
        assert "noindex" not in s and 'name="description"' in s and "prototype" not in s.lower(), f


def test_every_page_is_in_the_sitemap(site):
    pages = build_site.lab_pages()
    assert pages[0] == "lab/" and {"lab/lake-from-space/", "lab/pollution/", "lab/forecasts/", "lab/workspace/", "lab/sampling/",
                                   "lab/overflow-ledger/", "lab/rivers/", "lab/lakes/", "lab/algae-weather/", "lab/workspace/whatif/"} <= set(pages)
    assert all((site / p / "index.html").is_file() for p in pages)
    assert all(f"<loc>https://example.org/{p}</loc>" in build_site.sitemap("https://example.org/", [], "2026-11-01", extra=pages) for p in pages)


def test_no_lab_no_folder(tmp_path):
    (tmp_path / "lab").mkdir()
    assert build_site.write_lab(tmp_path, lab=tmp_path / "missing") == 0 and not (tmp_path / "lab").exists()
    assert build_site.lab_pages(tmp_path / "missing") == []


def test_refresh_dates_every_part_a_page_names(site):
    doc = json.loads((site / "lab" / "refresh.json").read_text())
    for p in doc["parts"].values():
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", p["as_of"]) and p["label"] and p["refresh"], p
    named = set()
    for f in _files(site, ".html"):
        for m in re.findall(r'data-asof="([^"]+)"', f.read_text()):
            named |= set(m.split(","))
    assert named and named <= set(doc["parts"]), named - set(doc["parts"])
    # the analyses are dated versions, never called out of date; the copied paths are by hand until a build makes them
    assert "stale_days" not in doc["parts"]["forecast-record"] and doc["parts"]["forecast-record"]["outcomes_to"] == "2026-09-30"
    assert doc["parts"]["paths"]["refresh"] == "by hand"


def test_paths_from_the_build_are_dated_as_such(tmp_path):
    build_site.write_lab(tmp_path)
    assert build_site.write_lab_refresh(tmp_path, paths_from_build=True)["parts"]["paths"]["refresh"] == "at every site build"
    assert build_site.write_lab_paths(tmp_path / "none", None, None) == {"skipped": "no Lab in this build"}


# ------------------------------------------------------------------ exhibit 5, sampling gaps
# docs/SAMPLING-GAPS-EXHIBIT-2026-11.md: the sampling planner's own file beside gaps.json; the failed verdict and "never
# tried in real water" beside the comparison; the population and cutoff it covers said on the page.

def test_sampling_reads_the_planners_file_and_its_own(site):
    lab = site / "lab"
    planner = json.loads((lab / "data" / "sampling_planner.v1.json").read_text())
    assert planner["schema"] == "swimsignal.sampling-planner" and planner["field_validation"] is False
    gaps = json.loads((lab / "sampling" / "gaps.json").read_text())
    import lab_sampling_gaps
    assert lab_sampling_gaps.check(gaps) == []   # the same spots and samples as the planner's file
    js = (lab / "sampling" / "sampling.js").read_text()
    assert "DATA + 'sampling_planner.v1.json'" in js and "fetch('gaps.json')" in js


def test_sampling_says_what_it_covers(site):
    # The site's spot list grows after an export: the page names the export's spot count, its date and the last
    # sample, and says spots added since are not in it. Never complete current coverage.
    page = (site / "lab" / "sampling" / "index.html").read_text()
    js = (site / "lab" / "sampling" / "sampling.js").read_text()
    assert 'id="scope"' in page and 'id="pop"' in page
    assert "This export holds the ${G.spots.length} spots in SwimSignal's list on ${LAB.day(G.made)}" in js
    assert "Spots added to the site since are not in it." in js
    assert "$('#scope').textContent" in js and "$('#pop').textContent" in js
    assert "of SwimSignal's ${sp.total} spots" not in js   # a count of "SwimSignal's spots" would read as current
    gaps = json.loads((site / "lab" / "sampling" / "gaps.json").read_text())
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T.*", gaps["made"]) and gaps["outcomes_to"] <= "2026-09-30"
    part = json.loads((site / "lab" / "refresh.json").read_text())["parts"]["sampling"]
    assert part["as_of"] == gaps["made"][:10] and part["outcomes_to"] == gaps["outcomes_to"] and "stale_days" not in part


def test_sampling_keeps_the_planners_limits_beside_the_figures(site):
    page = (site / "lab" / "sampling" / "index.html").read_text()
    compare = page[page.index('id="s-compare"'):page.index('id="s-sim"')]
    assert "failed its test against equal coverage" in compare and "no rule here has been tried in real water" in compare
    js = (site / "lab" / "sampling" / "sampling.js").read_text()
    assert "The test needed 60%: it failed." in js and "Made-up worlds, not real water." in js
    assert "No rule for choosing them has been shown to help." in js
    assert "That says nothing about whether the water is clean." in js
    assert not re.search(r"\b(more efficient|recommended|best season|optimal)\b", page + js, re.I)


def test_folded_dates_never_pass_an_export_date_off_as_the_datas(site):
    # An export made in November of samples to September: the folded line gives both (2 Nov 2026, a live check read
    # "samples 2 Nov 2026" for samples to 28 Sept).
    js = (site / "lab" / "lab.js").read_text()
    assert "${p.outcomes_to ? `, outcomes to ${day(p.outcomes_to)}` : ''}`).join(' · ')}</summary>" in js
    doc = json.loads((site / "lab" / "refresh.json").read_text())
    if "sampling" in doc["parts"]:
        assert doc["parts"]["sampling"]["short"] == "sampling export" and doc["parts"]["sampling"].get("outcomes_to")


def test_sampling_never_claims_every_spot(site):
    # Its export holds the spots on its date, not every spot the site has now (2 Nov 2026): the labels say so too.
    for f in ("sampling/index.html", "sampling/sampling.js"):
        p = site / "lab" / f
        if p.is_file():
            said = p.read_text().replace(">Every spot</a>", "></a>")   # the foot's link to the list of spots is not a claim about the export
            assert "every SwimSignal spot" not in said and "every spot" not in said.lower().replace("every spot's", ""), f


def test_every_page_gives_its_published_address(site):
    # A canonical link on each, as every other page has (page_meta); the Lab's had none (5 Nov 2026).
    root = build_site.site_url()
    for f in _files(site, ".html"):
        rel = f.relative_to(site).as_posix()
        want = root + (rel[: -len("index.html")] if rel.endswith("index.html") else rel)
        assert re.findall(r'<link rel="canonical" href="([^"]+)">', f.read_text()) == [want], f


def test_the_records_are_dated_by_the_copy_not_the_files_first_day(site):
    # The catalogue is edited with each record and copied at every build: its `written` (31 Oct 2026, the day the file
    # was first written) read as the records' age on exhibit 2 when it held records to 25 Nov 2026.
    doc = json.loads((site / "lab" / "refresh.json").read_text())
    part = doc["parts"]["catalogue"]
    assert part["as_of"] == doc["built"][:10] and "stale_days" not in part and "every build" in part["refresh"]


def test_the_forecast_record_says_its_seasons_were_seen(site):
    # Exhibit 3's river headline is on seasons the model was built on; the later unseen tests are named beside it.
    page = (site / "lab" / "forecasts" / "index.html").read_text()
    assert "These seasons were seen before." in page and "RIVER-UNSEEN-PROTOCOL-2026-11.md" in page and "RIVER-WINTER-READ-2026-11.md" in page
    assert "being tested on autumn data now" not in page   # a line that went stale


def test_an_exhibits_opening_holds_back_what_would_move_until_its_answer_is_written(site):
    """11 December 2026: filling the opening at 1,440 px moved the sections under it 200 to 450 px, a layout shift of
    0.18 to 0.67 on eight exhibits. What sits under the answer is hidden until LAB.answer or LAB.failed marks the page
    ready, with a 4 s fallback if no script runs; the front page, which has no answer, is untouched."""
    lab = site / "lab"
    css, js = (lab / "lab.css").read_text(), (lab / "lab.js").read_text()
    assert "body.lab:has(#front-answer):not(.lab-ready) :is(main, .front .answer ~ *) { visibility: hidden; animation: lab-show 0s 4s forwards; }" in css
    assert "@keyframes lab-show { to { visibility: visible; } }" in css
    assert js.count("ready();") == 2 and "document.body.classList.add('lab-ready')" in js
    assert 'id="front-answer"' not in (lab / "index.html").read_text()
    pages = [lab / d / "index.html" for d in ("lake-from-space", "pollution", "forecasts", "workspace", "sampling",
                                               "overflow-ledger", "rivers", "lakes", "algae-weather", "workspace/whatif")]
    for p in pages:
        s = p.read_text()
        assert 'id="front-answer"' in s, p
        assert "lab.css?v=17" in s and "lab.js?v=10" in s, p   # a cached old lab.js beside the new lab.css would hide for 4 s


def test_exhibit_3_says_why_its_sample_count_is_not_the_models(site):
    """Exhibit 3 counts 1,537 samples at 32 bathing waters; the Accuracy page's model was fitted on 1,502 at 31
    (data/processed/ecoli_model.json). Both are right: the record was rebuilt from the files of 30 October 2026
    (docs/CONCENTRATION-STUDY-2026-11.md). The page says so in one sentence, with the model's own counts."""
    root = Path(build_site.__file__).resolve().parents[1]
    meta = json.loads((root / "data" / "processed" / "ecoli_model.json").read_text())["meta"]
    js = (site / "lab" / "forecasts" / "forecasts.js").read_text()
    assert f"const FIT = {{ samples: {meta['n_samples']}, sites: {meta['n_sites']} }};" in js
    assert "These estimates were rebuilt from the files as they stood on 30 October 2026, which held more samples." in js


def test_exhibit_1_says_how_many_sites_have_no_reading(site):
    # "2,097 clear readings at 49 sites" in the opening, "55 sites on 48 water bodies" over the picker: the six
    # sites too small for 20 m pixels make the difference, and the picker now says so.
    root = Path(build_site.__file__).resolve().parents[1]
    cov = json.loads((root / "data" / "research" / "lake_observations.v1.json").read_text())["coverage"]
    assert cov["lakes"] - cov["with_reading"] == len(cov["too_small"])
    js = (site / "lab" / "lake-from-space" / "exhibit.js").read_text()
    assert "const noReading = OBS.coverage.lakes - OBS.coverage.with_reading;" in js and "'too small for a reading'" in js


def test_exhibit_10_reads_the_beach_pages_own_file_and_is_dated(site):
    """11 December 2026: rain at the beach reads coastal_rain_history.v1.json, the file each beach page's rain lines
    come from, copied whole into lab/data/, and says how old it is."""
    lab = site / "lab"
    assert (lab / "data" / "coastal_rain_history.v1.json").read_bytes() == (build_site.ROOT / "data" / "research" / "coastal_rain_history.v1.json").read_bytes()
    js = (lab / "beach-rain" / "beach.js").read_text()
    assert "fetch('../data/coastal_rain_history.v1.json')" in js and "data/research" not in js
    part = json.loads((lab / "refresh.json").read_text())["parts"]["beach-rain"]
    assert part["as_of"] == "2026-12-04" or part["as_of"] >= "2026-12-04"
    assert 'data-asof="beach-rain"' in (lab / "beach-rain" / "index.html").read_text()


# The pages where a reader has the question an exhibit answers, and the exhibits each links (docs/DESIGN.md, "The
# Research Lab from the pages that ask its questions", 11 December 2026). Place, water and overflow pages are held by
# their own tests.
LAB_LINKS_FROM_PAGES = {
    "src/dipcast/pages/verification.html": ("forecasts", "rivers", "lakes", "beach-rain"),
    "src/dipcast/pages/methods.html": ("pollution", "overflow-ledger", "forecasts", "rivers", "lakes"),
    "src/dipcast/pages/about.html": ("rivers",),
    "src/dipcast/pages/partners.html": ("sampling",),
    "src/dipcast/pages/clubs.html": ("pollution",),
    "src/dipcast/site/organisers.html": ("pollution",),
    "src/dipcast/site/samples.html": ("forecasts", "beach-rain"),
    "src/dipcast/site/lakes.html": ("algae-weather",),
    "src/dipcast/site/sampling-planner.html": ("sampling",),
    "src/dipcast/ratings_page.py": ("beach-rain",),
}


def test_the_pages_that_ask_an_exhibits_question_link_it():
    root = Path(__file__).resolve().parents[1]
    lab = root / "prototypes" / "research-lab"
    for page, exhibits in LAB_LINKS_FROM_PAGES.items():
        s = (root / page).read_text()
        for e in exhibits:
            assert (lab / e / "index.html").is_file(), e
            assert re.search(rf'href="/?lab/{e}/"', s) or f"route('{e}'" in s, (page, e)


def test_an_unnamed_overflow_does_not_stop_a_spots_river_page(tmp_path, monkeypatch):
    """22 December 2026: 11 spots upstream of an overflow with no name (Southern Water, SWS90148, one of them) had a
    paths file with NaN in it, which no browser can read, so the page about their river stayed empty."""
    from types import SimpleNamespace

    import lab_pollution_paths as lpp
    import pandas as pd
    monkeypatch.setattr(lpp, "locate_pin", lambda *a, **k: SimpleNamespace(trace_node=1, mode="river", x=0.0, y=0.0))
    monkeypatch.setattr(lpp, "path_links", lambda *a: set())
    monkeypatch.setattr(lpp, "bng_to_lonlat", lambda x, y: (0.0, 51.0))
    monkeypatch.setattr(lpp, "upstream_overflows", lambda *a, **k: pd.DataFrame([
        {"site_id": "A", "site_name": float("nan"), "company": "W", "receiving_watercourse": float("nan"), "lat": 51.1, "lon": 0.1,
         "lta_spills": float("nan"), "travel_h": 2.0, "weight": 0.5, "decay": 0.6, "dilution": 0.9, "distance_m": 1000.0}]))
    links = pd.DataFrame({"form": [], "geometry": []})
    links.geometry = links["geometry"]
    net = SimpleNamespace(upstream_edges=lambda *a: [], links=links)
    spots = pd.DataFrame([{"id": "s", "name": "S", "lat": 51.0, "lon": 0.0, "kind": "river", "river": "R", "area": "X"}])
    lpp.export(tmp_path, spots, net, None, {}, say=lambda m: None)

    def refuse(x):
        raise AssertionError(f"not JSON: {x}")
    for f in ("s.json", "index.json"):
        json.loads((tmp_path / f).read_text(), parse_constant=refuse)
    assert json.loads((tmp_path / "s.json").read_text())["overflows"][0]["name"] is None


def test_a_lake_with_no_clear_reading_still_opens(site):
    """Its `latest` is there with an empty date (the three Hampstead ponds and Henleaze Lake, 22 December 2026)."""
    lakes = json.loads((build_site.ROOT / "data" / "research" / "lake_observations.v1.json").read_text())["lakes"]
    assert any(x["latest"] and x["latest"]["date"] is None for x in lakes)
    js = (site / "lab" / "lake-from-space" / "exhibit.js").read_text()
    assert "say: at.latest?.date ?" in js and "const latest = l.latest?.date ? l.latest : null;" in js
