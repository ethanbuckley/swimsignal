"""Per-forecast metadata: where, when in the season, how far ahead it has been tested, under what terms, how fresh
its inputs are, and what is missing.

Design: docs/FIVE-NATION-PLATFORM-2026-12.md, section 4. Nothing in the build calls this yet.

Every forecast the five-nation platform issues carries one ForecastMetadata record. Its purpose is that no forecast
claims more than its evidence: a forecast in a nation where the model was never tested says so; a forecast whose
inputs' terms do not allow public use is not shown; a forecast built on stale inputs says how stale.

`decide()` turns the record into one of three outcomes: "public", "shadow" (logged, not shown) or "withheld" (not
issued), with the reasons. The rules are in RULES below, in words, and tested in tests/test_fivenation_metadata.py.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta

from dipcast.fivenation.schema import Licence, Nation, Variable

# ---------------------------------------------------------------------------------------------------- season
# Official bathing seasons. Sources, checked 15 Dec 2026:
#   England and Wales: the Bathing Water Regulations 2013 (15 May to 30 September; in Wales from 1 May since 2026,
#     15 May before); dipcast.coastal.poor_line.
#   Scotland: SEPA bathing waters FAQ: set per water by Scottish Ministers, traditionally 1 June to 15 September,
#     with sampling from 15 May.
#   Northern Ireland: DAERA bathing water FAQs: 1 June to 15 September, sampling from mid-May.
#   Ireland: S.I. 322/2024 and the beaches.ie advice note (July 2025): 1 June to 15 September by default; a local
#     authority may extend a water's season (even to all year) by 24 March, never shorten it. Use SEASON_OVERRIDES.
SEASONS: dict[Nation, tuple[tuple[int, int], tuple[int, int]]] = {
    Nation.ENGLAND: ((5, 15), (9, 30)),
    Nation.WALES: ((5, 1), (9, 30)),
    Nation.SCOTLAND: ((6, 1), (9, 15)),
    Nation.NORTHERN_IRELAND: ((6, 1), (9, 15)),
    Nation.IRELAND: ((6, 1), (9, 15)),
}


@dataclass(frozen=True)
class Season:
    in_season: bool
    start: date
    end: date
    note: str


def season_for(nation: Nation, day: date, override: tuple[date, date] | None = None) -> Season:
    """The official bathing season that `day` falls in or near. `override`: a water's own season for that year,
    where its authority set one (Ireland's extensions; a Scottish water with its own dates)."""
    if override is not None:
        start, end = override
    else:
        (sm, sd), (em, ed) = SEASONS[nation]
        start, end = date(day.year, sm, sd), date(day.year, em, ed)
    inside = start <= day <= end
    note = ("Official bathing season: regulators sample and give advice." if inside else
            "Outside the official bathing season: official samples are rare and ratings are not updated, so the "
            "forecast rests on rain, flow and overflow data alone.")
    return Season(inside, start, end, note)


# --------------------------------------------------------------------------------------- horizon validation
# A horizon's status for one product in one nation. Evidence does not cross a border by default: a model tested on
# English overflows is "transferred" in Scotland until a Scottish test passes.
HELD_OUT = "held_out"            # scored on data that played no part in fitting or choosing it, and passed
LIVE_MONITORED = "live_monitored"  # scored live since release, with no held-out test at this lead
TRANSFERRED = "transferred"      # tested in another nation only
NOT_VALIDATED = "not_validated"
HORIZON_STATUSES = (HELD_OUT, LIVE_MONITORED, TRANSFERRED, NOT_VALIDATED)


@dataclass(frozen=True)
class HorizonEvidence:
    product: str
    nation: Nation
    lead_days: int
    status: str
    doc: str
    note: str = ""


EVIDENCE: tuple[HorizonEvidence, ...] = (
    HorizonEvidence("river_spill", Nation.ENGLAND, 0, HELD_OUT, "data/research/model_scorecard.v1.json#production",
                    "United Utilities 2025, 826,725 overflow-days, Brier skill 0.33 against the long-run rate"),
    *(HorizonEvidence("river_spill", Nation.ENGLAND, lead, LIVE_MONITORED,
                      "data/research/model_scorecard.v1.json#production",
                      "Every live forecast scored against what overflows did since 28 Sep 2026")
      for lead in (1, 2, 3, 4)),
    *(HorizonEvidence("river_spill", Nation.SCOTLAND, lead, HELD_OUT, "docs/SCOTLAND-HINDCAST-2026-11.md",
                      "Stage A (Gate A) only; Stage B live shadow and Stage C review still to come")
      for lead in (0, 1, 2, 3)),
)


def horizon_status(product: str, nation: Nation, lead_days: int,
                   evidence: Iterable[HorizonEvidence] = EVIDENCE) -> HorizonEvidence:
    ev = list(evidence)
    for e in ev:
        if (e.product, e.nation, e.lead_days) == (product, nation, lead_days):
            return e
    for e in ev:
        if e.product == product and e.lead_days == lead_days and e.status == HELD_OUT:
            return HorizonEvidence(product, nation, lead_days, TRANSFERRED, e.doc,
                                   f"Tested in {e.nation.value} only")
    return HorizonEvidence(product, nation, lead_days, NOT_VALIDATED, "", "No test at this lead")


# ------------------------------------------------------------------------------------------------ freshness
FRESH, STALE, MISSING = "fresh", "stale", "missing"


@dataclass(frozen=True)
class InputStamp:
    source_id: str
    variable: Variable
    newest: datetime | None
    max_age: timedelta
    licence: Licence
    required: bool = True       # the forecast cannot be made without it (rain forecast, for example)

    def state(self, issued_at: datetime) -> str:
        if self.newest is None:
            return MISSING
        return FRESH if issued_at - self.newest <= self.max_age else STALE

    def age_hours(self, issued_at: datetime) -> float | None:
        return None if self.newest is None else round((issued_at - self.newest).total_seconds() / 3600, 1)


# What a missing or stale input does. Sewage can never lower risk (safety.py). A required input withholds.
MISSING_POLICY: dict[Variable, str] = {
    Variable.OVERFLOW_STATUS: "floor: level held at or above the sewage-safe floor (safety.floored_level)",
    Variable.OVERFLOW_EVENT: "floor: level held at or above the sewage-safe floor (safety.floored_level)",
    Variable.RAINFALL_FORECAST: "withhold: no forecast without a current rain forecast",
    Variable.RAINFALL: "estimate: radar gap filled from the rain forecast's analysis, and said",
    Variable.RIVER_LEVEL: "drop: model runs without the level feature, and says so",
    Variable.RIVER_FLOW: "drop: model runs without the flow feature, and says so",
    Variable.ECOLI: "typical: show the water's typical values with their dates, never as today's",
    Variable.INTESTINAL_ENTEROCOCCI: "typical: show the water's typical values with their dates, never as today's",
    Variable.OFFICIAL_ADVICE: "say: 'official advice could not be checked', never 'no advice in force'",
}


# --------------------------------------------------------------------------------------------- the record
@dataclass(frozen=True)
class Geography:
    nation: Nation
    site_id: str
    catchment: str | None
    river_system: str | None
    upstream_nation_shares: Mapping[str, float] = field(default_factory=dict)  # e.g. {"wales": 0.62, "england": 0.38}


@dataclass(frozen=True)
class ForecastMetadata:
    product: str
    issued_at: datetime
    lead_days: int
    geography: Geography
    season: Season
    horizon: HorizonEvidence
    inputs: tuple[InputStamp, ...]
    sewage_coverage: Mapping | None = None   # safety.coverage(...) as a dict, for river and lake products

    def freshness(self) -> list[dict]:
        return [{"source_id": i.source_id, "variable": i.variable.value, "state": i.state(self.issued_at),
                 "age_hours": i.age_hours(self.issued_at)} for i in self.inputs]

    def missing(self) -> list[dict]:
        out = []
        for i in self.inputs:
            st = i.state(self.issued_at)
            if st != FRESH:
                out.append({"source_id": i.source_id, "variable": i.variable.value, "state": st,
                            "effect": MISSING_POLICY.get(i.variable, "say: name the missing input on the page")})
        return out

    def licensing(self) -> dict:
        blocked = sorted({i.source_id for i in self.inputs if not i.licence.allows("derived_public")})
        conditions = sorted({f"{i.source_id}: {i.licence.conditions}" for i in self.inputs if i.licence.conditions})
        credits = sorted({i.licence.attribution for i in self.inputs if i.licence.attribution})
        return {"public_ok": not blocked, "blocked_by": blocked, "conditions": conditions, "credits": credits}

    def decide(self) -> dict:
        """public, shadow or withheld, with reasons (RULES)."""
        reasons: list[str] = []
        withheld = [m for m in self.missing() if m["effect"].startswith("withhold")
                    and any(i.required and i.source_id == m["source_id"] for i in self.inputs)]
        if withheld:
            return {"outcome": "withheld", "reasons": [f"required input {m['source_id']} is {m['state']}"
                                                       for m in withheld]}
        lic = self.licensing()
        if not lic["public_ok"]:
            reasons.append("terms do not allow a public forecast from: " + ", ".join(lic["blocked_by"]))
        if self.horizon.status in (TRANSFERRED, NOT_VALIDATED):
            reasons.append(f"lead {self.lead_days} in {self.geography.nation.value}: {self.horizon.status}")
        if self.geography.river_system is None and self.product.startswith("river"):
            reasons.append("site has no river system assigned")
        return {"outcome": "shadow" if reasons else "public", "reasons": reasons}

    def to_dict(self) -> dict:
        return {
            "product": self.product, "issued_at": self.issued_at.isoformat(), "lead_days": self.lead_days,
            "geography": {**asdict(self.geography), "nation": self.geography.nation.value,
                          "upstream_nation_shares": dict(self.geography.upstream_nation_shares)},
            "season": {**asdict(self.season), "start": self.season.start.isoformat(),
                       "end": self.season.end.isoformat()},
            "horizon": {**asdict(self.horizon), "nation": self.horizon.nation.value},
            "freshness": self.freshness(), "missing": self.missing(), "licensing": self.licensing(),
            "sewage_coverage": None if self.sewage_coverage is None else dict(self.sewage_coverage),
            "decision": self.decide(),
        }


RULES = """
1. Withheld: a required input (the rain forecast) is missing or stale.
2. Shadow, not public: any input's terms do not allow a public forecast made from it (unknown terms count as no).
3. Shadow, not public: the lead has no held-out test or live monitoring in this nation (transferred or not validated).
4. Shadow, not public: a river product at a site with no river system assigned (leakage.py cannot check it).
5. Otherwise public. A missing sewage reading never withholds and never lowers the level: safety.floored_level.
"""
