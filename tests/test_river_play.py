"""The river page's time control (river_pages.play_*, site/riverplay.js): the timing maths, the place marks, the words,
the page as the build writes it (with a script, without one, under reduced motion, with nothing to play), and the
script's words against the build's, so a reader with the script and one without see the same at the update."""
import html
import json
import re
import shutil
import subprocess

import pandas as pd
import pytest

from dipcast import config
from dipcast import river_pages as rp

NOW = pd.Timestamp("2026-12-13T23:00:00Z")
V = config.RIVER_VELOCITY_MS
KMH = V * 3.6     # 0.72 km an hour


def H(n):
    return NOW - pd.Timedelta(hours=n)


def stem(length_km=60.0):
    return rp.Stem(name="River Test", links=[], node_km={}, length_km=length_km, comp=set(), into=None)


def join(site_id, km, to_stem_m=0.0, via=None, spills=(), **row):
    base = dict(has_live=True, data_state="live", status=0, latest_event_start=None, latest_event_end=None,
                site_name=f"{site_id}/CSO", company="Test Water")
    base.update(row)
    j = rp.Join(site_id, km, to_stem_m, via, base)
    j.spills = list(spills)
    return j


def spill(start, end=None, running=False):
    return dict(start=H(start), end=None if end is None else H(end), running=running, end_known=end is not None and not running)


def river():
    """A 60 km river: an overflow discharging since 6 hours before the update at 5 km; one 3 km up a beck that joins at
    20 km, which spilled from 30 to 26 hours before; one at 55 km whose spill 40 hours before has run off the end; one
    quiet; one with no reading. Places at 12 km and 40 km, the second with a name the page must escape."""
    joins = [join("A", 5.0, status=1, spills=[spill(6, running=True)]),
             join("B", 20.0, to_stem_m=3000, via="Test Beck", spills=[spill(30, 26)]),
             join("C", 55.0, spills=[spill(44, 40)]),
             join("D", 30.0),
             join("E", 35.0, data_state="offline")]
    rp.mark_recent(joins, NOW)
    places = [dict(id="mill", name="Mill Lane", km=12.0, level="low", days=[]),
              dict(id="weir", name="Weir & 'Pool' <b>", km=40.0, level="low", days=[])]
    return joins, places, stem()


def one(km=10.0, to_m=0.0, rel=((-3600, 0, 1),), places=((14.0, "Here"),), length=60.0):
    """play_data for one overflow by hand: times in seconds from the update."""
    return dict(gen=int(NOW.value // 10**6), v=V, t90=72, len=length, back=48, ahead=48, recent=48,
                o=[[km, to_m, [list(r) for r in rel]]], p=[list(p) for p in places])


# --------------------------------------------------------------------------- the data the page carries

def test_play_data_lists_the_spilled_overflows_down_the_river_with_times_from_the_update():
    joins, places, s = river()
    d = rp.play_data(joins, places, s, NOW)
    assert [o[0] for o in d["o"]] == [5.0, 20.0, 55.0], "spilled overflows only, top first: the river line's data-o order"
    assert d["o"][0][2] == [[-6 * 3600, 0, 1], [0, None, 0]], "a spill running at the update goes on after it, not sure"
    assert d["o"][1] == [20.0, 3000.0, [[-30 * 3600, -26 * 3600, 1]]]
    assert d["p"] == [[12.0, "Mill Lane"], [40.0, "Weir & 'Pool' <b>"]]
    assert (d["gen"], d["v"], d["back"], d["ahead"], d["recent"]) == (NOW.value // 10**6, V, 48, 48, 48)


def test_at_the_update_the_slider_draws_what_the_static_page_draws():
    joins, places, s = river()
    d = rp.play_data(joins, places, s, NOW)
    want = sorted((w["from_km"], w["to_km"]) for w in rp.spill_water(joins, s, NOW) if w["from_km"] is not None)
    got = sorted((w["from_km"], w["to_km"]) for w in rp.play_water(d, 0) if w["from_km"] is not None)
    assert len(got) == len(want)
    assert [x for g in got for x in g] == pytest.approx([x for w in want for x in w], abs=1e-6)


# --------------------------------------------------------------------------- the timing maths

def test_water_moves_down_at_the_forecast_speed():
    d = one(rel=[(-3600, 0, 1)])       # spilled for the hour before the update, at 10 km
    [w] = rp.play_water(d, 5 * 3600)   # five hours after: its last water 5 h down, its first 6 h down
    assert (w["from_km"], w["to_km"]) == pytest.approx((10 + 5 * KMH, 10 + 6 * KMH))
    assert w["age_h"] == pytest.approx(5)
    assert rp.play_water(d, -3600) == [], "nothing before the spill started"
    [w] = rp.play_water(d, -1800)      # half an hour into the spill: from the overflow to 0.36 km down
    assert (w["from_km"], w["to_km"]) == pytest.approx((10, 10 + 0.5 * KMH))


def test_water_on_a_stream_reaches_the_river_after_its_stream_length():
    d = one(to_m=3000, rel=[(0, 3600, 1)])
    lag = 3000 / V                      # about 4.2 hours down 3 km of beck
    [w] = rp.play_water(d, lag - 60)
    assert w["from_km"] is None and w["stream"]
    [w] = rp.play_water(d, lag + 1800)  # half an hour on the river; the spill's last half hour still on the beck
    assert (w["from_km"], w["to_km"]) == pytest.approx((10, 10 + 0.5 * KMH)) and w["stream"]
    [w] = rp.play_water(d, 3600 + lag + 60)
    assert not w["stream"]


def test_water_that_has_run_off_the_end_is_not_drawn():
    d = one(km=58.0, rel=[(-3600, 0, 1)])
    assert rp.play_water(d, 3 * 3600 + 3600) == [], "all of it past 60 km"
    [w] = rp.play_water(d, 2 * 3600)
    assert w["to_km"] == pytest.approx(60.0), "cut at the river's end"


def test_a_spill_running_at_the_update_goes_on_after_it_as_not_sure():
    d = one(rel=[(-3600, 0, 1), (0, None, 0)])
    ws = rp.play_water(d, 2 * 3600)
    assert [(w["sure"], round(w["from_km"], 3), round(w["to_km"], 3)) for w in ws] == [
        (True, round(10 + 2 * KMH, 3), round(10 + 3 * KMH, 3)), (False, 10.0, round(10 + 2 * KMH, 3))]


# --------------------------------------------------------------------------- the places

def test_a_place_is_coming_then_reached_then_passed_for_48_hours_then_unmarked():
    d = one(rel=[(-3600, 0, 1)], places=[(14.0, "Here")])
    lag = 4000 / V                      # 4 km down at 0.2 m/s: 20,000 s, about 5.6 hours
    st = lambda t: rp.play_places(d, t)[0]
    assert st(-7200) == dict(state=None, eta=None), "not yet spilled"
    x = st(-1800)
    assert x["state"] == "coming" and x["eta"] == pytest.approx(-3600 + lag + 1800)
    assert st(-3600 + lag + 1)["state"] == "at"
    assert st(lag - 1)["state"] == "at", "until the last water has passed"
    assert st(lag + 1)["state"] == "past"
    assert st(lag + 48 * 3600)["state"] == "past", "a spill counts until 48 hours after its water has passed"
    assert st(lag + 48 * 3600 + 1)["state"] is None


def test_a_place_above_the_overflow_is_never_marked():
    d = one(km=20.0, places=[(14.0, "Above")])
    assert {rp.play_places(d, t)[0]["state"] for t in range(-48 * 3600, 48 * 3600, 900)} == {None}


def test_a_place_the_water_would_reach_after_the_sliders_end_is_not_coming():
    d = one(km=0.0, rel=[(-3600, 0, 1)], places=[(59.0, "Far")])   # 59 km at 0.72 km/h: 82 hours
    assert rp.play_places(d, 0)[0] == dict(state=None, eta=None)


def test_a_place_water_has_passed_keeps_its_ring_while_more_is_on_its_way():
    d = one(rel=[(-3600, 0, 1), (6 * 3600, 7 * 3600, 1)], places=[(14.0, "Here")])
    lag = 4000 / V                       # 20,000 s: the first spill's last water passes at 5.6 hours after the update
    x = rp.play_places(d, 7 * 3600)      # at 7 hours the second has been spilling an hour and arrives at 11.6 hours
    assert x[0] == dict(state="past", eta=pytest.approx(6 * 3600 + lag - 7 * 3600))
    assert rp.play_place_lines(d, 7 * 3600) == [
        ("Here", "Spill water may have passed it in the last 48 hours, and more may reach it in about 5 hours.")]


def test_the_place_lines_say_when_in_plain_hours():
    d = one(rel=[(-3600, 0, 1)], places=[(14.0, "Here")])
    lag = 4000 / V
    assert rp.play_place_lines(d, -1800) == [("Here", "Spill water may reach it in about 5 hours.")]
    assert rp.play_place_lines(d, -3600 + lag - 600) == [("Here", "Spill water may reach it in less than an hour.")]
    assert rp.play_place_lines(d, lag - 1800) == [("Here", "Spill water may be reaching it.")]
    assert rp.play_place_lines(d, lag + 3600) == [("Here", "Spill water may have passed it in the last 48 hours.")]
    assert rp.play_place_lines(d, lag + 49 * 3600) == [], "a place with none is left out, not called clear"


def test_hours():
    assert [rp.play_hours(s) for s in (1800, 3600, 5400, 47 * 3600, 60 * 3600)] == [
        "less than an hour", "1 hour", "2 hours", "47 hours", "3 days"]


# --------------------------------------------------------------------------- the words

def test_the_sentence_for_a_time():
    joins, places, s = river()
    d = rp.play_data(joins, places, s, NOW)
    assert rp.play_said(d, 0) == ("Sun 23:00 (at the update): Water from 2 overflows may be on the river. Model estimate.")
    assert rp.play_said(d, -28 * 3600) == ("Sat 19:00 (1 day 4 h before the update): No reported spill's water is modelled "
                                           "to be on the river; but water from one overflow may be on its way down the "
                                           "streams that feed it. Model estimate.")
    quiet = one(km=55.0, rel=[(-48 * 3600, -47 * 3600, 1)])
    assert rp.play_said(quiet, 0) == ("Sun 23:00 (at the update): No reported spill's water is modelled to be on the river. "
                                      "That is what the feeds reported, not a measurement of the water.")


def test_the_words_never_say_clean_clear_or_safe_at_any_time():
    joins, places, s = river()
    d = rp.play_data(joins, places, s, NOW)
    r = rp.play_range(d)
    for i in range(r["steps"] + 1):
        words = html.unescape(re.sub("<[^>]+>", " ", rp.play_words(d, r["min"] + i * 900))).lower()
        assert not re.search(r"\b(clean|clear|safe)", words), words


def test_the_range_runs_48_hours_either_side_on_the_quarter_hours():
    d = one()
    d["gen"] = int(pd.Timestamp("2026-12-14T11:46:45Z").value // 10**6)
    r = rp.play_range(d)
    g = d["gen"] / 1000
    assert (g + r["min"]) % 900 == 0 and (g + r["max"]) % 900 == 0
    assert r["min"] == -(48 * 3600 + 1 * 60 + 45) and r["max"] == 48 * 3600 + 13 * 60 + 15
    assert r["steps"] == 385 and r["now"] == 192
    assert rp.play_from_update(0) == "at the update" and rp.play_from_update(-6 * 3600) == "6 h before the update"
    assert rp.play_from_update(26 * 3600 + 1800) == "1 day 3 h after the update"
    assert rp.play_clock(d["gen"], True) == "Mon 14 Dec 11:46"


# --------------------------------------------------------------------------- the page

def page(joins, places, s):
    water = rp.spill_water(joins, s, NOW)
    return rp.page(s, joins, water, places, [], NOW, set())


def test_a_page_with_spills_has_the_control_the_data_and_the_script():
    joins, places, s = river()
    d = rp.play_data(joins, places, s, NOW)
    r = rp.play_range(d)
    p = page(joins, places, s)
    assert '<div class="rl-sec" id="rp"><div class="rp-ctl">' in p, "the control sits above the drawing"
    assert '<button type="button" class="btn rp-play" aria-pressed="false">Play</button>' in p
    assert f'<input type="range" min="0" max="{r["steps"]}" step="1" value="{r["now"]}"' in p, "the slider starts at the update"
    data = re.search(r'<script type="application/json" id="rp-data">(.*?)</script>', p).group(1)
    assert "<" not in data and json.loads(data) == json.loads(json.dumps(d))
    assert re.search(r'<script src="riverplay.js\?v=[0-9a-f]{8}" defer></script>', p)
    assert f'<div class="rp-said" aria-live="polite">{rp.play_words(d, 0)}</div>' in p, "the words at the update, built"
    assert "Weir &amp; &#x27;Pool&#x27; &lt;b&gt;" in p
    assert p.count('data-o="') == 2 * len(d["o"]) and p.count('data-p="') == 2 * len(d["p"]), "wide and narrow drawings"
    assert 'class="plg" data-p="0"' in p and 'class="plg" data-p="1"' in p, "at the update the water has reached neither"
    assert "<b>Mill Lane</b> Spill water may reach it in about 4 hours." in p, "7 km below the spill that began 6 hours before"
    assert "Place it may be reaching" in p and "Place it may have passed, in the last 48 hours" in p
    assert "so its times are approximate" in p and p.count("approximate") == 1, "said once"


def test_without_a_script_the_control_is_hidden_and_the_page_is_as_at_the_update():
    joins, places, s = river()
    p = page(joins, places, s)
    assert "<noscript><style>.rp-ctl{display:none}</style></noscript>" in p
    assert '<g class="rl-w0">' in p and p.count('class="water') > 0, "the water at the update is drawn without the script"


def test_under_reduced_motion_there_is_no_play_and_nothing_fades():
    joins, places, s = river()
    p = page(joins, places, s)
    css = re.search(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\}\n", p).group(1)
    assert ".rp-play { display:none; }" in css and "transition:none" in css
    assert "<input type=\"range\"" in p, "the slider stays: the reader moves it"


def test_a_river_with_no_spill_says_so_in_place_of_the_control():
    joins = [join("D", 30.0), join("E", 35.0, data_state="offline")]
    rp.mark_recent(joins, NOW)
    p = page(joins, [], stem())
    assert ('<p class="rp-none">Nothing to play: no monitored overflow on the river or the streams that feed it reported '
            "a spill in the last 48 hours. 1 of its 2 overflows has no current reading, so a spill there would not show.</p>") in p
    for absent in ('id="rp"', "rp-ctl", "rp-data", "riverplay.js", "rp-said", "<noscript>", "Place it may"):
        assert absent not in p
    assert ".rp-none {" in p and ".rp-ctl {" not in p, "only the line's style"
    p = page([], [], stem())
    assert "Nothing to play: no monitored storm overflow on this river or the streams that feed it." in p


def test_the_key_names_only_place_marks_the_slider_can_show():
    d = one(km=0.0, rel=[(-3600, 0, 1)], places=[(59.0, "Far")])
    assert rp.play_keys(d) == set()
    d = one(rel=[(-3600, 0, 1)], places=[(14.0, "Here")])
    assert rp.play_keys(d) == {"at", "past"}


# --------------------------------------------------------------------------- the script agrees with the build

JS = """
const rp = require(process.argv[1]);
const [d, ts] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = ts.map(t => ({words: rp.rpWords(d, t), water: rp.rpWater(d, t), places: rp.rpPlaces(d, t)}));
process.stdout.write(JSON.stringify({range: rp.rpRange(d), clock: rp.rpClock(d.gen, true), out}));
"""


def test_the_script_says_and_draws_what_the_build_does_at_every_step():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    joins, places, s = river()
    d = rp.play_data(joins, places, s, NOW)
    r = rp.play_range(d)
    ts = [r["min"] + i * 900 for i in range(r["steps"] + 1)] + [0, 1, 1234.5, -3599]
    got = json.loads(subprocess.run([node, "-e", JS, str(rp.PLAY_JS)], input=json.dumps([d, ts]),
                                    capture_output=True, text=True, check=True).stdout)
    assert {k: got["range"][k] for k in r} == r and got["range"]["step"] == 900 and got["clock"] == rp.play_clock(d["gen"], True)
    for t, g in zip(ts, got["out"]):
        assert g["words"] == rp.play_words(d, t), t
        want = rp.play_places(d, t)
        assert [x["state"] for x in g["places"]] == [x["state"] for x in want], t
        assert [x["eta"] for x in g["places"]] == [pytest.approx(x["eta"]) if x["eta"] is not None else None for x in want], t
        want = rp.play_water(d, t)
        assert len(g["water"]) == len(want), t
        for a, b in zip(g["water"], want):   # pytest.approx takes no nested or non-numeric values: compare key by key
            assert {k: a[k] for k in ("o", "sure", "stream")} == {k: b[k] for k in ("o", "sure", "stream")}, t
            for k in ("age_h", "from_km", "to_km"):
                assert (a[k] is None) == (b[k] is None) and (a[k] is None or a[k] == pytest.approx(b[k], abs=1e-9)), (t, k)


def test_each_overflow_s_mark_says_its_name_place_and_state_at_the_update():
    joins, places, s = river()
    p = html.unescape(page(joins, places, s))
    assert "5.0 km from the top: discharging at the update" in p and "20 km from the top: spilled in the 48 hours before the update" in p
    assert "30 km from the top: no spill in the 48 hours before the update" in p and "35 km from the top: no current reading" in p
    assert 'data-say="Mill Lane, 12 km from the top"' in p and '<script src="preview/marks.js" defer></script>' in p
