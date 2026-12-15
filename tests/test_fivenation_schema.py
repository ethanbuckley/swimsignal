"""The shared schema's checks (dipcast.fivenation.schema)."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from dipcast.fivenation.schema import (CC_BY_4, NOT_STATED, Nation, Observation, SamplePurpose, Site, SiteKind,
                                       SourceDescriptor, Variable)

T = datetime(2026, 7, 1, 9, tzinfo=UTC)


def obs(**kw):
    base = dict(site_id="epa:IE1", source_id="epa", variable=Variable.ECOLI, observed_at=T, value=120.0,
                unit="per_100ml", purpose=SamplePurpose.ROUTINE)
    return Observation(**{**base, **kw})


def test_good_sample_row():
    assert obs().value == 120.0


@pytest.mark.parametrize("kw", [
    {"purpose": None},                                   # a sample must say its purpose
    {"unit": "per_ml"},                                  # canonical unit only
    {"value": None},                                     # a missing value is a missing row
    {"qualifier": "~"},
    {"observed_at": datetime(2026, 7, 1, 9)},            # naive time
    {"observed_at": datetime(2026, 7, 1, 10, tzinfo=timezone(timedelta(hours=1)))},  # not UTC
])
def test_bad_rows_are_refused(kw):
    with pytest.raises(ValueError):
        obs(**kw)


def test_lab_limit_keeps_its_side():
    assert obs(value=10.0, qualifier="<").qualifier == "<"


def test_overflow_status_is_binary_and_carries_no_purpose():
    ok = obs(variable=Variable.OVERFLOW_STATUS, value=1.0, unit="flag", purpose=None)
    assert ok.value == 1.0
    with pytest.raises(ValueError):
        obs(variable=Variable.OVERFLOW_STATUS, value=0.5, unit="flag", purpose=None)
    with pytest.raises(ValueError):
        obs(variable=Variable.OVERFLOW_STATUS, value=1.0, unit="flag")


def test_forecast_rows_need_issue_time():
    with pytest.raises(ValueError):
        obs(variable=Variable.RAINFALL_FORECAST, value=3.0, unit="mm", purpose=None)
    assert obs(variable=Variable.RAINFALL_FORECAST, value=3.0, unit="mm", purpose=None, issued_at=T).issued_at == T


def test_text_variables():
    assert obs(variable=Variable.OFFICIAL_ADVICE, value=None, value_text="advice against bathing", unit="category",
               purpose=None).value_text
    with pytest.raises(ValueError):
        obs(variable=Variable.OFFICIAL_ADVICE, value=1.0, unit="category", purpose=None)


def test_site_ids_and_bounds():
    Site("epa:IE1", "epa", Nation.IRELAND, SiteKind.COAST, 53.3, -6.2)
    with pytest.raises(ValueError):
        Site("IE1", "epa", Nation.IRELAND, SiteKind.COAST, 53.3, -6.2)
    with pytest.raises(ValueError):
        Site("epa:X", "epa", Nation.IRELAND, SiteKind.COAST, 40.0, -6.2)


def test_unknown_terms_allow_nothing():
    for use in ("display", "derived_public", "retain", "ml_training", "commercial"):
        assert not NOT_STATED.allows(use)
        assert CC_BY_4.allows(use)


def test_source_id_cannot_hold_colon():
    with pytest.raises(ValueError):
        SourceDescriptor("a:b", Nation.WALES, "x", frozenset(), CC_BY_4, timedelta(hours=1))
