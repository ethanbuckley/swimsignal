"""Missing sewage data never lowers a risk rating.

Design: docs/FIVE-NATION-PLATFORM-2026-12.md, section 5. Nothing in the build calls this yet.

The failure this prevents. A forecast adds up the risk from the overflows upstream of a place. If an overflow has no
reading (its company publishes no live feed, the feed is down, the reading is stale, the overflow lies across a
border where SwimSignal has no licensed data, or the terms do not allow its use), the easy code path counts it as
"not discharging". The place then reads safer *because we know less*. In Wales, Northern Ireland and Ireland most
overflows have no usable feed today, so this is the normal case there, not an edge case.

The rule has two parts:

1. **Unknown is not quiet.** An overflow with no current reading is never given a "not discharging" value. The
   model gets its best estimate for an unread overflow (the rain-driven spill chance, or a last reading carried for a
   limited time), and the page says the reading is missing.
2. **The floor.** The issued level is the highest of:
   - the level computed with unread overflows estimated as in part 1;
   - the level the same model gives if every unread overflow were reported *quiet* (so the estimate can only add);
   - the level of a sewage-blind reference (rain, flow, season, samples), when one exists;
   - the last level issued from complete sewage data for the same place and day, while that data is still missing.

Part 2 makes the rule hold whatever the estimate in part 1 does. The property is tested in
tests/test_fivenation_safety.py: for any inputs, marking an overflow missing never gives a lower level than reporting
it quiet.

What the rule does not do. It does not invent risk: with nothing upstream and nothing missing, the level is what the
model says. It does not claim the place is safe when coverage is poor: `coverage_note` says how much of the upstream
sewage picture is missing, and metadata.py carries it into the forecast's record. A "low" level with poor coverage is
issued as "low, sewage data incomplete", never as plain "low".
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

LEVELS = ("low", "moderate", "high", "very high")   # dipcast.cards.LEVELS, lowest first

# Reading states. "live" is the only one that counts as known. The names match dipcast.ingest.live's data states,
# plus the ones a five-nation platform adds.
LIVE = "live"
STALE = "stale"                    # the feed answers but this overflow's reading is older than its limit
OFFLINE = "offline"                # the company's feed is down
NO_FEED = "no_feed"                # the company publishes no live feed we read
NOT_LICENSED = "not_licensed"      # a feed exists but its terms do not allow this use
OUT_OF_COVERAGE = "out_of_coverage"  # across a border, outside every source SwimSignal reads
MISSING_STATES = frozenset({STALE, OFFLINE, NO_FEED, NOT_LICENSED, OUT_OF_COVERAGE})

# Below this share of upstream overflow weight with a live reading, coverage is "poor" and a low level is flagged.
POOR_COVERAGE = 0.8


def rank(level: str) -> int:
    try:
        return LEVELS.index(level)
    except ValueError:
        raise ValueError(f"unknown level {level!r}; expected one of {LEVELS}") from None


def highest(levels: Iterable[str | None]) -> str:
    got = [lv for lv in levels if lv is not None]
    if not got:
        raise ValueError("no level to choose from")
    return max(got, key=rank)


@dataclass(frozen=True)
class UpstreamOverflow:
    overflow_id: str
    weight: float          # its share of the place's risk if it discharged (distance, travel time, size)
    state: str             # LIVE or one of MISSING_STATES
    discharging: bool | None = None   # the reading, when state is LIVE; None otherwise
    estimate: float | None = None     # chance it is discharging, 0..1, for a missing reading (rain-driven)

    def __post_init__(self):
        if self.state == LIVE:
            if self.discharging is None:
                raise ValueError(f"{self.overflow_id}: a live reading needs discharging=True or False")
        elif self.state in MISSING_STATES:
            if self.discharging is not None:
                raise ValueError(f"{self.overflow_id}: a missing reading cannot say whether it is discharging")
        else:
            raise ValueError(f"{self.overflow_id}: unknown state {self.state!r}")
        if self.weight < 0:
            raise ValueError("weight cannot be negative")


@dataclass(frozen=True)
class SewageCoverage:
    upstream: int
    live: int
    missing_by_state: Mapping[str, int]
    live_weight_share: float | None    # None when nothing is upstream
    uncovered_share: float = 0.0       # share of the traced river upstream lying where no overflow list exists

    @property
    def complete(self) -> bool:
        return self.upstream == self.live and self.uncovered_share == 0.0

    @property
    def poor(self) -> bool:
        return ((self.live_weight_share is not None and self.live_weight_share < POOR_COVERAGE)
                or self.uncovered_share >= 1.0 - POOR_COVERAGE)


def coverage(overflows: Iterable[UpstreamOverflow], uncovered_share: float = 0.0) -> SewageCoverage:
    """`uncovered_share`: where part of the river upstream lies in an area with no overflow list SwimSignal can use
    (Wales today: dipcast.network.nations.traced_wales_share), its overflows are not even known to exist, so they
    cannot be listed as missing one by one. The share is carried instead; any share above 0 makes coverage
    incomplete, so the floor and the page flag apply."""
    if not 0.0 <= uncovered_share <= 1.0:
        raise ValueError("uncovered_share is between 0 and 1")
    ovs = list(overflows)
    missing: dict[str, int] = {}
    for o in ovs:
        if o.state != LIVE:
            missing[o.state] = missing.get(o.state, 0) + 1
    total = sum(o.weight for o in ovs)
    live_w = sum(o.weight for o in ovs if o.state == LIVE)
    return SewageCoverage(len(ovs), sum(o.state == LIVE for o in ovs), missing,
                          None if total == 0 else live_w / total, uncovered_share)


def as_inputs(overflows: Iterable[UpstreamOverflow], *, missing_as: str) -> list[tuple[float, float]]:
    """(weight, chance discharging) for the model. `missing_as`: "estimate" gives a missing reading its estimate
    (and 0 only where there is none, which the floor then covers); "quiet" gives it 0, the comparison the floor
    uses. A live reading is 1 or 0 either way."""
    if missing_as not in ("estimate", "quiet"):
        raise ValueError("missing_as is 'estimate' or 'quiet'")
    out = []
    for o in overflows:
        if o.state == LIVE:
            p = 1.0 if o.discharging else 0.0
        elif missing_as == "estimate" and o.estimate is not None:
            p = min(1.0, max(0.0, float(o.estimate)))
        else:
            p = 0.0
        out.append((o.weight, p))
    return out


@dataclass(frozen=True)
class FlooredLevel:
    level: str
    computed: str               # the model's level with estimates for missing readings
    reasons: tuple[str, ...]    # which floors raised it, empty when none did
    coverage: SewageCoverage

    @property
    def flag(self) -> str | None:
        """The words a page must add to the level, or None."""
        if self.coverage.complete:
            return None
        if self.level == "low" and self.coverage.poor:
            return "sewage data incomplete"
        return "some sewage readings missing"


def floored_level(overflows: Iterable[UpstreamOverflow], level_of: Callable[[list[tuple[float, float]]], str], *,
                  sewage_blind: str | None = None, last_complete: str | None = None,
                  uncovered_share: float = 0.0) -> FlooredLevel:
    """The level to issue. `level_of` is the forecast's own mapping from (weight, chance) pairs to a level; it is
    called twice. `sewage_blind`: the reference level without sewage inputs, if the place has one. `last_complete`:
    the level last issued for this place and day from complete sewage data, if the data has since gone missing.
    `uncovered_share`: as in coverage()."""
    ovs = list(overflows)
    cov = coverage(ovs, uncovered_share)
    computed = level_of(as_inputs(ovs, missing_as="estimate"))
    candidates = {"computed": computed}
    if not cov.complete:
        candidates["as if missing readings were quiet"] = level_of(as_inputs(ovs, missing_as="quiet"))
        if last_complete is not None:
            candidates["last level from complete sewage data"] = last_complete
    if sewage_blind is not None:
        candidates["sewage-blind reference"] = sewage_blind
    level = highest(candidates.values())
    reasons = tuple(k for k, v in candidates.items() if k != "computed" and rank(v) > rank(computed))
    return FlooredLevel(level, computed, reasons, cov)


def coverage_from_forecast_now(now: Mapping) -> dict:
    """Read the counts that dipcast.model.forecast.live_counts already puts in a forecast's `now`, in this module's
    terms. A bridge for the England forecast as it is; it changes nothing there.

    `now` has no total count of upstream overflows: monitors offline for reasons other than a company feed outage
    are in neither `monitored_upstream` nor the missing counts. So the total is not given here, and the weight share
    (which does cover every upstream overflow) is the measure to use."""
    missing = {STALE: int(now.get("stale_upstream", 0) or 0), OFFLINE: int(now.get("feed_down_upstream", 0) or 0),
               NO_FEED: int(now.get("no_feed_upstream", 0) or 0)}
    mw, uw = now.get("monitored_weight"), now.get("upstream_weight")
    share = None if not uw else float(mw or 0.0) / float(uw)
    return {"live": int(now.get("monitored_upstream", 0) or 0),
            "missing_by_state": {k: v for k, v in missing.items() if v},
            "live_weight_share": share,
            "poor": share is not None and share < POOR_COVERAGE}
