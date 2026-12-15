"""Missing sewage data never lowers a risk rating (dipcast.fivenation.safety)."""

import random

import pytest

from dipcast.fivenation import safety
from dipcast.fivenation.safety import LEVELS, LIVE, MISSING_STATES, UpstreamOverflow, floored_level


def level_of(pairs):
    """A toy level map: weighted chance of discharge, cut into the four levels."""
    x = sum(w * p for w, p in pairs)
    return LEVELS[0 if x < 0.1 else 1 if x < 0.3 else 2 if x < 0.6 else 3]


def test_missing_reading_never_counts_as_quiet_in_the_estimate():
    ov = [UpstreamOverflow("a", 1.0, safety.NO_FEED, estimate=0.5)]
    assert safety.as_inputs(ov, missing_as="estimate") == [(1.0, 0.5)]
    assert safety.as_inputs(ov, missing_as="quiet") == [(1.0, 0.0)]


def test_a_missing_reading_cannot_say_it_is_discharging_or_not():
    with pytest.raises(ValueError):
        UpstreamOverflow("a", 1.0, safety.OFFLINE, discharging=False)
    with pytest.raises(ValueError):
        UpstreamOverflow("a", 1.0, LIVE)


@pytest.mark.parametrize("seed", range(200))
def test_property_missing_never_lower_than_reported_quiet(seed):
    rng = random.Random(seed)
    n = rng.randint(1, 8)
    ovs = []
    for i in range(n):
        w = rng.random()
        if rng.random() < 0.5:
            ovs.append(UpstreamOverflow(f"o{i}", w, LIVE, discharging=rng.random() < 0.3))
        else:
            est = rng.choice([None, rng.random()])
            ovs.append(UpstreamOverflow(f"o{i}", w, rng.choice(sorted(MISSING_STATES)), estimate=est))
    # The same overflows, with every missing reading instead reported quiet.
    quiet = [o if o.state == LIVE else UpstreamOverflow(o.overflow_id, o.weight, LIVE, discharging=False) for o in ovs]
    got = floored_level(ovs, level_of)
    known_quiet = floored_level(quiet, level_of)
    assert safety.rank(got.level) >= safety.rank(known_quiet.level)
    assert safety.rank(got.level) >= safety.rank(got.computed)


def test_estimate_lower_than_quiet_is_floored():
    # A broken estimator (a negative weight is not allowed, so fake a model that lowers risk when a chance is given).
    def odd(pairs):
        return "low" if any(0 < p < 1 for _, p in pairs) else "high"
    ov = [UpstreamOverflow("a", 1.0, safety.NO_FEED, estimate=0.5)]
    got = floored_level(ov, odd)
    assert got.computed == "low" and got.level == "high"
    assert got.reasons == ("as if missing readings were quiet",)


def test_last_complete_and_sewage_blind_floors():
    ov = [UpstreamOverflow("a", 1.0, safety.OFFLINE, estimate=0.0)]
    got = floored_level(ov, level_of, sewage_blind="moderate", last_complete="high")
    assert got.level == "high"
    assert set(got.reasons) == {"sewage-blind reference", "last level from complete sewage data"}


def test_last_complete_is_ignored_when_coverage_is_complete():
    ov = [UpstreamOverflow("a", 1.0, LIVE, discharging=False)]
    assert floored_level(ov, level_of, last_complete="very high").level == "low"


def test_nothing_upstream_nothing_missing_is_the_model_level():
    got = floored_level([], level_of)
    assert got.level == "low" and got.flag is None and got.coverage.live_weight_share is None


def test_low_with_poor_coverage_is_flagged():
    ov = [UpstreamOverflow("a", 0.1, LIVE, discharging=False),
          UpstreamOverflow("b", 0.9, safety.NO_FEED, estimate=0.0)]
    got = floored_level(ov, level_of)
    assert got.level == "low" and got.coverage.poor and got.flag == "sewage data incomplete"


def test_bridge_from_england_forecast_counts():
    now = {"monitored_upstream": 1, "no_feed_upstream": 12, "stale_upstream": 0, "feed_down_upstream": 0,
           "monitored_weight": 0.003, "upstream_weight": 1.0}
    got = safety.coverage_from_forecast_now(now)
    assert got["live"] == 1 and got["missing_by_state"] == {"no_feed": 12} and got["poor"]


def test_unlisted_overflows_across_a_border_make_coverage_incomplete():
    # Nothing listed upstream, but 62% of the traced river lies where no overflow list exists (Wales today).
    got = floored_level([], level_of, uncovered_share=0.62, sewage_blind="moderate")
    assert not got.coverage.complete and got.coverage.poor
    assert got.level == "moderate" and got.reasons == ("sewage-blind reference",)
    low = floored_level([], level_of, uncovered_share=0.62)
    assert low.level == "low" and low.flag == "sewage data incomplete"
