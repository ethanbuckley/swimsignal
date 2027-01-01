"""River pages (src/dipcast/river_pages.py): the parts that need no river network, and one small made-up network."""
import re

import networkx as nx
import pandas as pd
import pytest

from dipcast import river_pages as rp

NOW = pd.Timestamp("2026-12-13T23:00:00Z")


def stem(length_km=50.0, **kw):
    return rp.Stem(name="River Test", links=[], node_km={}, length_km=length_km, comp=set(), into=kw.pop("into", None), **kw)


def join(km=10.0, to_stem_m=0.0, via=None, **row):
    base = dict(has_live=True, data_state="live", status=0, latest_event_start=None, latest_event_end=None,
                site_name="TEST/CSO", company="Test Water")
    base.update(row)
    return rp.Join("T1", km, to_stem_m, via, base)


@pytest.mark.parametrize("row,state", [
    (dict(status=1), "discharging"),
    (dict(status=0), "quiet"),
    (dict(data_state="offline"), "offline"),
    (dict(data_state="no_feed", has_live=False), "none"),
    (dict(data_state="stale", status=1), "stale"),        # a stale feed's "discharging" is not shown as discharging
    (dict(status=0, _recent=True), "recent"),
])
def test_live_state(row, state):
    assert rp.live_state(join(**row)) == state


def test_recent_is_48_hours_from_the_end_of_the_spill():
    h = lambda n: NOW - pd.Timedelta(hours=n)
    js = [join(latest_event_start=h(50), latest_event_end=h(47)), join(latest_event_start=h(50), latest_event_end=h(49))]
    rp.mark_recent(js, NOW)
    assert [rp.live_state(j) for j in js] == ["recent", "quiet"]


def test_running_spill_water_runs_from_the_overflow_to_where_its_first_water_has_got():
    j = join(km=10.0, status=1, latest_event_start=NOW - pd.Timedelta(hours=10))
    [w] = rp.spill_water([j], stem(), NOW, v_ms=0.2)
    assert w["from_km"] == pytest.approx(10.0)
    assert w["to_km"] == pytest.approx(10.0 + 0.2 * 36000 / 1000)    # 7.2 km in 10 hours at 0.2 m/s
    assert w["strength"] == pytest.approx(1.0)


def test_finished_spill_water_is_a_band_that_has_moved_on_and_faded():
    j = join(km=10.0, latest_event_start=NOW - pd.Timedelta(hours=7), latest_event_end=NOW - pd.Timedelta(hours=5))
    rp.mark_recent([j], NOW)
    [w] = rp.spill_water([j], stem(), NOW, v_ms=0.2, t90_h=72)
    assert (w["from_km"], w["to_km"]) == pytest.approx((10.0 + 3.6, 10.0 + 5.04))
    assert w["strength"] == pytest.approx(10 ** (-5 / 72))


def test_water_still_on_its_stream_has_not_reached_the_river():
    j = join(km=10.0, to_stem_m=10_000, via="Test Beck", status=1, latest_event_start=NOW - pd.Timedelta(hours=2))
    [w] = rp.spill_water([j], stem(), NOW, v_ms=0.2)
    assert w["from_km"] is None
    assert w["eta_h"] == pytest.approx((10_000 - 0.2 * 7200) / 0.2 / 3600)


def test_water_past_the_mouth_is_not_drawn_but_said():
    j = join(km=48.0, latest_event_start=NOW - pd.Timedelta(hours=40), latest_event_end=NOW - pd.Timedelta(hours=30))
    rp.mark_recent([j], NOW)
    [w] = rp.spill_water([j], stem(length_km=50.0), NOW, v_ms=0.2)
    assert w["from_km"] is None and w["eta_h"] is None and w["past"]
    assert rp.water_said([w], stem()) == "Its water is modelled to have run past the end of the river (model estimate)."


def test_the_rivers_list_can_be_searched_and_is_whole_without_the_script():
    rows = [dict(region="Yorkshire", slug="river-wharfe", title="River Wharfe", km=122.0, overflows=75, places=[]),
            dict(region="North West", slug="river-lune", title="River Lune", km=93.0, overflows=54, places=[])]
    page = rp.index_page(rows, NOW)
    assert '<div class="rfind" id="rfind" hidden><label for="rq">Find a river</label>' in page   # shown by the script
    assert page.count('<section class="rg">') == 2 and "River Wharfe" in page and "River Lune" in page
    assert "[\\u0300-\\u036f]" in rp.INDEX_JS and "\\\\s" not in rp.INDEX_JS   # the patterns reach the page as written


def test_times_never_say_today_or_yesterday():
    said = rp.when(NOW - pd.Timedelta(hours=1), NOW)
    assert said == "22:00 on Sunday"
    assert rp.when(NOW - pd.Timedelta(days=8), NOW) == "23:00 on Saturday 5 December"


def test_overflow_sentence_says_where_the_water_reaches_the_river():
    _, said = rp.overflow_said(join(km=16.0, to_stem_m=3700, via="Holy Brook", status=1,
                                    latest_event_start=NOW - pd.Timedelta(hours=2)), NOW)
    assert "On the Holy Brook, 3.7 km upstream of the river at 16 km from the top." in said
    assert said.startswith("Discharging when the page was updated, since 21:00 on Sunday.")
    _, said = rp.overflow_said(join(km=0.1, to_stem_m=14000, via="Blackbrook River", status=1), NOW)
    assert "upstream of the top of the river." in said


def test_end_of_river():
    assert rp.end_said(stem(into="River Ouse", end_kind="meets")) == "Meets the River Ouse"
    assert rp.end_said(stem(into="Woolwich Reach", end_kind="runs")) == "Then Woolwich Reach"
    assert rp.end_said(stem(end_kind="sea")) == "Reaches the sea"
    assert rp.end_said(stem(end_kind="runs", tidal_from_km=40.0)) == "Reaches the sea"
    # No channel below in the map data and not at the coast: said as not known, never the sea, even with a tidal reach.
    assert rp.end_said(stem(end_kind="unknown")) == "Where it flows next is not in the map data"
    assert rp.end_said(stem(end_kind="unknown", tidal_from_km=40.0)) == "Where it flows next is not in the map data"


def test_short_label_cuts_at_a_word():
    assert rp.short_label("Burley in Wharfedale sewage works overflow", 30) == "Burley in Wharfedale sewage…"
    assert rp.short_label("Kettlewell sewage works overflow") == "Kettlewell sewage works overflow"


def test_column_puts_a_label_near_its_point_or_drops_it():
    c = rp._Column()
    assert c.place(100, 15) == 100
    assert c.place(100, 15) == 117          # the next free slot below, 2 px apart
    assert c.place(100, 15) == 83           # then above
    assert c.place(100, 15) == 134
    assert c.place(100, 15) == 66
    assert c.place(100, 15) is None         # no room within two slots: no label


# --------------------------------------------------------------------------- every spill in the window (the poll history)

def H(n):
    return NOW - pd.Timedelta(hours=n)


def spill(start, end=None, running=False, **kw):
    return dict(start=H(start), end=None if end is None else H(end), running=running, end_known=end is not None and not running,
                **{k: H(v) for k, v in kw.items()})


def test_every_spill_in_the_window_is_drawn_and_older_ones_are_not():
    j = join(km=10.0)
    j.spills = [spill(60, 50), spill(30, 28), spill(12, 9)]   # the first ended 50 h ago: outside the window
    rp.mark_recent([j], NOW)
    assert rp.live_state(j) == "recent"
    ws = rp.spill_water([j], stem(), NOW, v_ms=0.2, t90_h=72)
    assert [(round(w["from_km"], 2), round(w["to_km"], 2)) for w in ws] == [(10 + 20.16, 10 + 21.6), (10 + 6.48, 10 + 8.64)]
    assert all(w["sure"] for w in ws)
    assert rp.water_said(ws, stem()) == "Water from these spills may now be between 16 km and 32 km down the river (model estimate)."
    _, said = rp.overflow_said(j, NOW)
    assert said.startswith("Spilled twice in the last 48 hours. The last stopped at 14:00 on Sunday after 3 hours. ")


def test_a_spill_with_no_reported_end_is_sure_until_last_seen_then_dashed_to_the_feeds_stop():
    j = join(km=10.0)
    j.spills = rp.close_spills([spill(10, end_after=8, end_by=6)], [])
    rp.mark_recent([j], NOW)
    ws = rp.spill_water([j], stem(), NOW, v_ms=0.2, t90_h=72)
    assert [(w["sure"], round(w["from_km"], 2), round(w["to_km"], 2)) for w in ws] == [(True, 15.76, 17.2), (False, 14.32, 15.76)]
    assert rp.water_said(ws, stem()) == "Its water may now be between 14 km and 17 km down the river (model estimate)."
    _, said = rp.overflow_said(j, NOW)
    assert said.startswith("Started at 13:00 on Sunday and had stopped by 17:00 on Sunday; the feed did not give the exact time. ")


def test_an_unclosed_spill_last_seen_before_the_window_does_not_count():
    # a feed that never gave the stop (Southern Water's SWS00699, seen discharging on 21 September): the replay keeps it
    j = join(km=10.0)
    j.spills = rp.close_spills([spill(2000, end_after=1980)], [])
    rp.mark_recent([j], NOW)
    assert rp.live_state(j) == "quiet"
    assert rp.spill_water([j], stem(), NOW) == []


def test_an_unclosed_spill_is_dashed_to_the_first_poll_that_found_it_stopped():
    rows = [dict(status=1, fetched_at=H(10)), dict(status=0, first_fetched_at=H(9.5), fetched_at=H(1))]
    j = join(km=10.0)
    j.spills = rp.close_spills([spill(12, end_after=10)], rows)
    assert j.spills[0]["stop_by"] == H(9.5)
    rp.mark_recent([j], NOW)
    [_, dashed] = rp.spill_water([j], stem(), NOW, v_ms=0.2)
    assert (round(dashed["from_km"], 2), round(dashed["to_km"], 2)) == (10 + 6.84, 10 + 7.2)


def test_an_unclosed_spill_ends_by_the_next_spills_start():
    # United Utilities' UUP00160 on 12 December: seen discharging at 15:31, then a new spill from 17:10 to now
    j = join(km=10.0, status=1)
    j.spills = rp.close_spills([spill(18, end_after=17), spill(15, running=True)], [dict(status=1, fetched_at=NOW)])
    assert j.spills[0]["stop_by"] == H(15)
    rp.mark_recent([j], NOW)
    ws = rp.spill_water([j], stem(), NOW, v_ms=0.2)
    assert [w["sure"] for w in ws] == [True, False, True]
    _, said = rp.overflow_said(j, NOW)
    assert "It also spilled once before that in the last 48 hours." in said


def test_an_unclosed_spill_seen_lately_with_nothing_after_is_dashed_to_now():
    j = join(km=10.0)
    j.spills = rp.close_spills([spill(6, end_after=5)], [dict(status=1, fetched_at=H(5))])
    assert j.spills[0]["stop_by"] is None
    rp.mark_recent([j], NOW)
    ws = rp.spill_water([j], stem(), NOW, v_ms=0.2)
    assert ws[-1]["sure"] is False and ws[-1]["from_km"] == pytest.approx(10.0)
    _, said = rp.overflow_said(j, NOW)
    assert said.startswith("Started at 17:00 on Sunday; the feed did not say when it stopped. ")


def test_a_running_spill_says_how_often_it_spilled_before():
    j = join(km=10.0, status=1, latest_event_start=H(3))
    j.spills = [spill(20, 18), spill(3, running=True)]
    _, said = rp.overflow_said(j, NOW)
    assert said.startswith("Discharging when the page was updated, since 20:00 on Sunday. It also spilled once before that in the last 48 hours. ")
    ws = rp.spill_water([j], stem(), NOW, v_ms=0.2)
    assert len(ws) == 2 and ws[-1]["from_km"] == pytest.approx(10.0)   # the running spill's newest water is at the overflow


def test_without_the_poll_history_only_the_latest_event_is_drawn():
    j = join(km=10.0, latest_event_start=H(7), latest_event_end=H(5))
    assert j.spills is None
    rp.mark_recent([j], NOW)
    assert len(rp.spill_water([j], stem(), NOW, v_ms=0.2)) == 1


def test_a_new_spill_still_on_its_stream_is_said_after_the_older_water():
    j = join(km=10.0, to_stem_m=6000, via="Test Beck", status=1, latest_event_start=H(2))
    j.spills = [spill(20, 18), spill(2, running=True)]
    ws = rp.spill_water([j], stem(), NOW, v_ms=0.2)
    assert rp.water_said(ws, stem()) == ("Its water may now be 17 km to 18 km down the river (model estimate). "
                                         "Water from its latest spill may reach the river in about 6 hours.")

# --------------------------------------------------------------------------- a listed place's days, said as the app says them

def test_a_place_day_says_its_level_with_its_noun():
    assert [rp.day_word(lv) for lv in ("low", "moderate", "high", "very high")] == \
        ["Low risk", "Moderate risk", "High risk", "Very high risk"]


def test_a_place_with_no_overflow_upstream_is_said_in_teal_never_no_level():
    assert rp.day_word("no overflows") == "No overflow upstream"
    assert rp.day_bar("no overflows") == rp.NO_OVERFLOW_COLOUR
    assert rp.word_colour("no overflows") == rp.NO_OVERFLOW_WORD
    assert rp.day_word(None) == "No level" and rp.day_bar(None) == "#c9d2d6"   # no forecast at all stays grey


def test_places_on_the_river_carry_risk_and_the_teal_words():
    s = stem(into="River Ouse", end_kind="meets")
    places = [dict(id="a", name="Here", km=10.0, level="high", days=[dict(day="Tue", level="high"), dict(day="Wed", level="very high")]),
              dict(id="b", name="There", km=20.0, level="no overflows", days=[dict(day="Tue", level="no overflows")])]
    h = rp.page(s, [], [], places, [], NOW, set())
    cells = re.findall(r'<span class="dw"[^>]*>([^<]*)</span>', h)
    assert cells == ["High risk", "Very high risk", "No overflow upstream"]
    assert ">No level" not in h
    assert "No monitored overflow found upstream" in h   # the drawing's label for There

def _boxes(svg):
    """Each text's (y top, y bottom, x start) on a narrow drawing, every text there being anchored at its start."""
    import re as _re
    return [(float(y) - 12, float(y) + 3, float(x), t) for x, y, t in _re.findall(r'<text x="([\d.]+)" y="([\d.]+)"[^>]*>([^<]*)</text>', svg)]


def test_no_label_is_put_over_the_end_of_the_river():
    # The Wharfe's foot on 15 Dec 2026: two overflows that spilled, 0.2 km and 0 km above where it meets the Ouse.
    s = stem(length_km=122.0, into="River Ouse", end_kind="meets")
    h = lambda n: NOW - pd.Timedelta(hours=n)
    js = [rp.Join(f"T{i}", km, 0.0, None, dict(has_live=True, data_state="live", status=0, latest_event_start=h(20),
                                                latest_event_end=h(19), site_name=nm, company="Yorkshire Water"))
          for i, (km, nm) in enumerate([(121.8, "TRAFALGAR STREET/CSO"), (122.0, "KIRK HAMMERTON/STW")])]
    rp.mark_recent(js, NOW)
    for narrow in (True, False):
        svg = rp.river_line_svg(s, js, [], [], [], NOW, narrow=narrow)
        end = next(b for b in _boxes(svg) if b[3].startswith("Meets the River Ouse"))
        others = [b for b in _boxes(svg) if b[3] != end[3] and b[2] >= end[2] - 1]   # texts on the end's side of the line
        assert all(b[1] + 1 <= end[0] or b[0] - 1 >= end[1] for b in others), (narrow, end, others)



def test_the_mouth_keeps_its_overflow_names_and_the_end_words_come_last():
    # Live on 15 Dec 2026 after #989: on the phone drawing the two overflows at the Wharfe's mouth lost their names. The
    # Foss and The Fleet held the slots above, the end's reserved slot the ones below, so the column gave up. The test
    # above had no streams. These are the Wharfe's, as the live page placed them.
    s = stem(length_km=122.0, into="River Ouse", end_kind="meets")
    h = lambda n: NOW - pd.Timedelta(hours=n)
    js = [rp.Join(f"T{i}", km, 0.0, None, dict(has_live=True, data_state="live", status=0, latest_event_start=h(20),
                                                latest_event_end=h(19), site_name=nm, company="Yorkshire Water"))
          for i, (km, nm) in enumerate([(121.8, "TRAFALGAR STREET/CSO"), (122.0, "KIRK HAMMERTON/STW")])]
    rp.mark_recent(js, NOW)
    tribs = [(115.67, "The Foss"), (118.33, "The Fleet"), (122.0, "River Ouse")]
    for narrow in (True, False):
        svg = rp.river_line_svg(s, js, [], [], tribs, NOW, narrow=narrow)
        boxes = _boxes(svg)
        texts = [b[3] for b in boxes]
        for want in ("Trafalgar Street", "Kirk Hammerton", "The Foss", "The Fleet"):
            assert any(t.startswith(want) for t in texts), (narrow, want, texts)
        assert "River Ouse" not in texts, (narrow, texts)   # the end's own words name the river it meets
        end = next(b for b in boxes if b[3].startswith("Meets the River Ouse"))
        same_side = [b for b in boxes if b[3] != end[3] and b[2] >= end[2] - 1]
        assert all(b[1] + 1 <= end[0] or b[0] - 1 >= end[1] for b in same_side), (narrow, end, same_side)
        assert end[1] <= float(re.search(r'viewBox="0 0 \d+ ([\d.]+)"', svg)[1]), (narrow, end)
        col = sorted(b for b in boxes if abs(b[2] - end[2]) < 1)   # the labels in the end's column, top down
        assert all(a[1] <= b[0] + 0.5 for a, b in zip(col, col[1:])), (narrow, col)
        if narrow:   # the end's words come after every label at the mouth
            assert end == col[-1], col

def _tap_places():
    days = [dict(date=f"2026-12-{15 + i}", day=d, level=lv)
            for i, (d, lv) in enumerate(zip(["Tue", "Wed", "Thu", "Fri", "Sat"], ["high", "very high", "moderate", "high", "low"]))]
    return [dict(id=f"p{i}", name=n, km=km, level="high", days=days)
            for i, (n, km) in enumerate([("Linton Falls, Grassington", 26.0), ("Burnsall", 31.0), ("Appletreewick", 34.0)])]


def test_every_place_link_on_the_drawings_has_a_tap_sized_hit_area():
    # The names alone were 14-16 px tall at 320-375 px. Each link now holds an unpainted rect the size of the label's slot;
    # a narrow drawing is shown at about 0.77 at 320 px, so 32 units is about 25 px.
    s = stem(length_km=122.0, into="River Ouse", end_kind="meets")
    places = _tap_places()
    for narrow in (True, False):
        svg = rp.river_line_svg(s, [], [], places, [], NOW, narrow=narrow)
        links = re.findall(r'<a href="spot/[^"]+/">(.*?)</a>', svg)
        assert len(links) == 3
        spans = []
        for inner in links:
            m = re.match(r'<rect x="[\d.]+" y="([\d.-]+)" width="[\d.]+" height="([\d.]+)" class="hit"/><text', inner)
            assert m, inner
            y0, h = float(m[1]), float(m[2])
            assert h >= 32
            spans.append((y0, y0 + h))
        spans.sort()
        assert all(a[1] <= b[0] + 1e-9 for a, b in zip(spans, spans[1:])), spans   # no hit area covers another label
    dates = [d["date"] for d in places[0]["days"]]
    rows = [dict(from_km=k, to_km=k + 20, days=["low", "moderate", "high", "high", "low"], dates=dates) for k in range(0, 122, 20)]
    for narrow in (True, False):
        svg = rp.along_svg(s, rows, places, narrow=narrow)
        H = float(re.search(r'viewBox="0 0 [\d.]+ ([\d.]+)"', svg)[1])
        hits = re.findall(r'<a href="spot/[^"]+/"><rect x="[\d.-]+" y="([\d.]+)" width="[\d.]+" height="([\d.]+)" class="hit"/>', svg)
        assert hits and len(hits) == svg.count('<a href="spot/')
        assert all(float(h) >= 32 and float(y) + float(h) <= H for y, h in hits), (hits, H)
    assert ".rl .hit, .fa .hit { fill:none; pointer-events:all; }" in rp.RIVER_CSS


def test_day_words_keep_risk_and_fit_their_cells_under_360_px():
    # At 320 px five columns were 50 px and "Moderate" is 57 px at 13 px, so "Moderate risk" ran into the next day.
    # Under 360 px the days go in rows of three; the word itself is never shortened.
    css = rp.RIVER_CSS
    m = re.search(r"@media \(max-width: (\d+)px\) \{ \.days \{ grid-template-columns:repeat\((\d), minmax\(0, 1fr\)\);", css)
    assert m and int(m[1]) >= 359 and int(m[2]) == 3
    html = rp.page(stem(length_km=122.0, into="River Ouse", end_kind="meets"), [], [], _tap_places(), [], NOW, set())
    assert "Moderate risk</span>" in html
    assert ">Moderate</span>" not in html


def test_a_long_place_name_wraps_inside_the_drawing_and_keeps_every_word():
    # "River Wharfe, Bolton Abbey (Cavendish Pavilion)" ran about 40 px past a phone drawing's right edge (15 Dec 2026).
    assert rp.name_lines("River Wharfe, Bolton Abbey (Cavendish Pavilion)", 280) == ["River Wharfe, Bolton Abbey", "(Cavendish Pavilion)"]
    assert rp.name_lines("Burnsall", 280) == ["Burnsall"]
    s = stem(length_km=122.0, into="River Ouse", end_kind="meets")
    places = _tap_places()
    places[1] = dict(places[1], name="River Wharfe, Bolton Abbey (Cavendish Pavilion)")
    for narrow in (True, False):
        svg = rp.river_line_svg(s, [], [], places, [], NOW, narrow=narrow)
        W = float(re.search(r'viewBox="0 0 ([\d.]+) ', svg)[1])
        for inner in re.findall(r'<a href="spot/[^"]+/">(.*?)</a>', svg):
            x = float(re.search(r'<text x="([\d.]+)"', inner)[1])
            lines = re.findall(r"<tspan[^>]*>([^<]*)</tspan>", inner)
            assert all(x + len(t) * rp.PLACE_CHAR_W <= W for t in lines), lines
            h = float(re.search(r'height="([\d.]+)" class="hit"', inner)[1])
            assert h >= 32 + 17 * (len(lines) - 1)
        assert "River Wharfe, Bolton Abbey</tspan>" in svg and ">(Cavendish Pavilion)</tspan>" in svg


def _wharfe_and_ouse():
    """A small made-up network shaped like the Wharfe's end: the Wharfe (w1, w2) meets the Ouse at Cawood (node "cawood"),
    which comes down through York (o1, o2) and runs on (o3). Burn Beck joins the Wharfe above its mouth, a Foss-like
    stream joins the Ouse above York, and Cawood Dike meets both at the mouth node itself. A second arm of the Wharfe
    (w3), off the stem, ends at the mouth too, as one of the Medlock's does, with Arm Beck running into it. Metres."""
    g = nx.DiGraph()
    for u, v, lid, m in [("top", "mid", "w1", 60_000), ("mid", "cawood", "w2", 62_000),
                         ("york", "naburn", "o1", 8_000), ("naburn", "cawood", "o2", 8_000), ("cawood", "selby", "o3", 9_000),
                         ("foss", "york", "f1", 3_000), ("beck", "mid", "b1", 4_000), ("dike", "cawood", "d1", 20_000),
                         ("fork", "cawood", "w3", 5_000), ("armbeck", "fork", "a1", 1_000)]:
        g.add_edge(u, v, link=lid, length=float(m))
    names = dict(w1="River Wharfe", w2="River Wharfe", o1="River Ouse", o2="River Ouse", o3="River Ouse",
                 f1="River Foss", b1="Burn Beck", d1="Cawood Dike", w3="River Wharfe", a1="Arm Beck")
    eidx = {d["link"]: (u, v, d["length"]) for u, v, d in g.edges(data=True)}
    net = type("Net", (), {"graph": g, "upstream_m": {"dike": 20_000.0, "beck": 20_000.0}})()
    s = rp.Stem(name="River Wharfe", links=["w1", "w2"], node_km={"top": 0.0, "mid": 60.0, "cawood": 122.0},
                length_km=122.0, comp={"w1", "w2", "w3"}, into="River Ouse")
    return net, eidx, names, s


def test_water_that_only_reaches_the_mouth_down_another_river_is_not_counted():
    # The York overflows on the Ouse were listed on the Wharfe's page, "16 km upstream of the river at 122 km from the
    # top" (20 Dec 2026): their water reaches the node where the Wharfe ends, but in the Ouse, below the Wharfe.
    net, eidx, names, s = _wharfe_and_ouse()
    ov = pd.DataFrame(dict(site_id=["york", "foss", "dike", "beck", "otley", "mouth", "arm", "armbeck"],
                           link_id=["o1", "f1", "d1", "b1", "w1", "w2", "w3", "a1"], frac=[0.5, 0.5, 0.5, 0.5, 0.5, 1.0, 0.4, 0.5]))
    joins = {j.site_id: j for j in rp.overflow_joins(net, eidx, names, s, ov, max_km=50)}
    assert set(joins) == {"beck", "otley", "mouth", "arm", "armbeck"}
    assert (joins["beck"].km, joins["beck"].to_stem_m, joins["beck"].via) == (60.0, 2_000.0, "Burn Beck")
    assert (joins["otley"].km, joins["otley"].to_stem_m) == (30.0, 0.0)
    assert joins["mouth"].km == 122.0     # an overflow on the stem's last link is still on the river
    # the river's own arm that ends at the mouth is the river's water there, and so is a beck running into it
    assert (joins["arm"].km, joins["arm"].to_stem_m, joins["arm"].via) == (122.0, 3_000.0, None)
    assert (joins["armbeck"].km, joins["armbeck"].to_stem_m, joins["armbeck"].via) == (122.0, 5_500.0, "Arm Beck")
    assert "cawood" not in rp.up_to_stem(net, s, 50_000)
    assert rp.tributaries(net, eidx, names, s, min_km=15) == [(60.0, "Burn Beck")]   # not Cawood Dike, nor the Ouse


def test_the_drawing_names_the_day_and_never_says_today():
    # A page made on Tuesday is still the page at 00:30 on Wednesday. Its links are reachable too: the drawing is a
    # group, as an image's contents are hidden from a screen reader.
    s = stem(length_km=122.0, into="River Ouse", end_kind="meets")
    for narrow in (True, False):
        svg = rp.river_line_svg(s, [], [], _tap_places(), [], NOW, narrow=narrow)
        assert "High risk on Tuesday" in svg and "today" not in svg
        assert 'role="group"' in svg and 'role="img"' not in svg


def test_an_overflow_with_no_name_is_said_to_be_one():
    assert rp.said_name(None, "YWS02298") == "Overflow YWS02298"
    assert rp.said_name("BURNSALL/CSO", "YWS00001") == rp.overflow_names("BURNSALL/CSO", "YWS00001")[0]
    assert rp.said_name(None, None) == ""


def test_a_feed_that_stopped_mid_spill_is_not_said_to_have_stopped():
    # South West Water, 30 December 2026: the Dart's page said 0 spilling and "stopped since", while its places said
    # three were discharging on an old reading.
    old = join(data_state="stale", status=1, latest_event_start=NOW - pd.Timedelta(hours=40))
    old.row["_recent"] = True
    h = rp.page(stem(), [old], [], [], [], NOW, set())
    assert "1 more was discharging when the company&#x27;s feed stopped updating" in h or "1 more was discharging when the company's feed stopped updating" in h
    assert "1 of them may not have stopped, because the feed has." in h
    assert "stopped since, by the companies" not in h
    assert "so it may still be." in rp.overflow_said(old, NOW)[1]


def test_a_link_near_the_top_goes_to_the_places_and_only_where_there_are_some():
    s = stem(length_km=122.0, into="River Ouse", end_kind="meets")
    html = rp.page(s, [], [], _tap_places(), [], NOW, set())
    top = html[:html.index('<div class="wt-grid">')]
    assert f"{len(_tap_places())} swim places on this river" in top and f'href="river/{s.slug}/#places"' in top
    assert 'id="places"' in html
    one = rp.page(s, [], [], _tap_places()[:1], [], NOW, set())
    assert "1 swim place on this river" in one
    assert "on this river <span" not in rp.page(s, [], [], [], [], NOW, set())
