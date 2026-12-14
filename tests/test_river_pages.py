"""River pages (src/dipcast/river_pages.py): the parts that need no river network."""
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
    js = [join(latest_event_end=NOW - pd.Timedelta(hours=47)), join(latest_event_end=NOW - pd.Timedelta(hours=49))]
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


def test_water_past_the_mouth_is_not_drawn():
    j = join(km=48.0, latest_event_start=NOW - pd.Timedelta(hours=40), latest_event_end=NOW - pd.Timedelta(hours=30))
    rp.mark_recent([j], NOW)
    assert rp.spill_water([j], stem(length_km=50.0), NOW, v_ms=0.2) == []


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
