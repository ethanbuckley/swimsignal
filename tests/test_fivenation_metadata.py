"""Per-forecast metadata and the public / shadow / withheld decision (dipcast.fivenation.metadata)."""

from datetime import UTC, date, datetime, timedelta

from dipcast.fivenation import metadata as md
from dipcast.fivenation.schema import CC_BY_4, NOT_STATED, OGL_V3, Nation, Variable

T = datetime(2027, 7, 1, 6, tzinfo=UTC)


def stamp(src="radar", var=Variable.RAINFALL_FORECAST, age_h=1.0, lic=OGL_V3, required=True, max_h=6):
    newest = None if age_h is None else T - timedelta(hours=age_h)
    return md.InputStamp(src, var, newest, timedelta(hours=max_h), lic, required)


def record(nation=Nation.ENGLAND, lead=0, inputs=None, system="sys:1", product="river_spill"):
    return md.ForecastMetadata(
        product, T, lead, md.Geography(nation, "x:1", "c1", system),
        md.season_for(nation, T.date()), md.horizon_status(product, nation, lead),
        tuple(inputs if inputs is not None else [stamp()]))


def test_seasons():
    assert md.season_for(Nation.ENGLAND, date(2027, 5, 20)).in_season
    assert not md.season_for(Nation.SCOTLAND, date(2027, 5, 20)).in_season
    assert not md.season_for(Nation.IRELAND, date(2027, 9, 20)).in_season
    extended = (date(2027, 1, 1), date(2027, 12, 31))
    assert md.season_for(Nation.IRELAND, date(2027, 9, 20), override=extended).in_season


def test_evidence_does_not_cross_borders():
    assert md.horizon_status("river_spill", Nation.ENGLAND, 0).status == md.HELD_OUT
    assert md.horizon_status("river_spill", Nation.WALES, 0).status == md.TRANSFERRED
    assert md.horizon_status("river_spill", Nation.WALES, 4).status == md.NOT_VALIDATED
    assert md.horizon_status("river_spill", Nation.SCOTLAND, 3).status == md.HELD_OUT


def test_public_in_england_at_a_tested_lead():
    assert record().decide() == {"outcome": "public", "reasons": []}


def test_shadow_where_the_lead_is_untested_there():
    d = record(nation=Nation.WALES).decide()
    assert d["outcome"] == "shadow" and "transferred" in d["reasons"][0]


def test_shadow_when_terms_are_unknown():
    d = record(inputs=[stamp(), stamp("dwr", Variable.OVERFLOW_STATUS, lic=NOT_STATED, required=False)]).decide()
    assert d["outcome"] == "shadow" and "dwr" in d["reasons"][0]


def test_withheld_without_a_current_rain_forecast():
    assert record(inputs=[stamp(age_h=12)]).decide()["outcome"] == "withheld"
    assert record(inputs=[stamp(age_h=None)]).decide()["outcome"] == "withheld"


def test_missing_sewage_never_withholds_and_points_to_the_floor():
    r = record(inputs=[stamp(), stamp("live", Variable.OVERFLOW_STATUS, age_h=None, required=False)])
    assert r.decide()["outcome"] == "public"
    (m,) = r.missing()
    assert m["state"] == "missing" and m["effect"].startswith("floor")


def test_unassigned_river_system_is_shadow():
    assert record(system=None).decide()["outcome"] == "shadow"


def test_to_dict_is_plain_json():
    import json
    r = record(inputs=[stamp(lic=CC_BY_4)])
    json.dumps(r.to_dict())
