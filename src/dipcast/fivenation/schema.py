"""The shared environmental data schema for England, Wales, Scotland, Northern Ireland and Ireland.

Design: docs/FIVE-NATION-PLATFORM-2026-12.md, section 2. Nothing in the build reads this module yet. It is the
contract that each national provider adapter (adapters.py) must write to, so that a forecast in any nation reads
rows of one shape and can say where each row came from, under what terms, and how old it is.

One row is one Observation: a value of one Variable, at one Site, at one time, from one source. Values are stored
in the Variable's canonical unit; an adapter converts before it writes. Times are timezone-aware UTC.

Rules that the checks in this module enforce, because each one has caused a wrong reading before:

- A sample keeps its purpose. Reactive samples, taken after a failure or a report, are kept but marked, because
  they over-represent polluted days (docs/WALES-RIVER-DATA-AUDIT-2026-12.md: 58% of usable Welsh river samples).
  A model or a typical value that mixes them with routine samples must say so. An unknown purpose is "unknown",
  never assumed routine.
- A count below or above a lab limit keeps its qualifier ("<", ">"), so "<10" is never read as 10.
- A missing value is a missing row, not a zero. An overflow with no reading has no row; it never gets a
  "not discharging" row by default (safety.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum


class Nation(str, Enum):
    ENGLAND = "england"
    WALES = "wales"
    SCOTLAND = "scotland"
    NORTHERN_IRELAND = "northern_ireland"
    IRELAND = "ireland"          # the Republic of Ireland


class Variable(str, Enum):
    """What a row measures. Canonical units are in UNITS. Add a member rather than reuse one for a new meaning."""
    ECOLI = "ecoli"                                  # E. coli, cfu or MPN per 100 ml
    INTESTINAL_ENTEROCOCCI = "intestinal_enterococci"
    FAECAL_COLIFORMS = "faecal_coliforms"            # kept apart from E. coli: a different test
    RAINFALL = "rainfall"                            # observed, over the row's period
    RAINFALL_FORECAST = "rainfall_forecast"
    RIVER_LEVEL = "river_level"                      # stage, metres above the gauge datum
    RIVER_FLOW = "river_flow"
    OVERFLOW_STATUS = "overflow_status"              # 1 discharging, 0 not discharging; no row when unknown
    OVERFLOW_EVENT = "overflow_event"                # one discharge: value is its duration in hours
    WATER_TEMPERATURE = "water_temperature"
    SEA_TEMPERATURE = "sea_temperature"
    CHLOROPHYLL_INDEX = "chlorophyll_index"          # a satellite index, not a toxin measurement
    BATHING_CLASSIFICATION = "bathing_classification"  # value_text: excellent, good, sufficient, poor
    OFFICIAL_ADVICE = "official_advice"              # value_text: the regulator's advice in force


UNITS: dict[Variable, str] = {
    Variable.ECOLI: "per_100ml",
    Variable.INTESTINAL_ENTEROCOCCI: "per_100ml",
    Variable.FAECAL_COLIFORMS: "per_100ml",
    Variable.RAINFALL: "mm",
    Variable.RAINFALL_FORECAST: "mm",
    Variable.RIVER_LEVEL: "m",
    Variable.RIVER_FLOW: "m3_per_s",
    Variable.OVERFLOW_STATUS: "flag",
    Variable.OVERFLOW_EVENT: "hours",
    Variable.WATER_TEMPERATURE: "degC",
    Variable.SEA_TEMPERATURE: "degC",
    Variable.CHLOROPHYLL_INDEX: "index",
    Variable.BATHING_CLASSIFICATION: "category",
    Variable.OFFICIAL_ADVICE: "category",
}

TEXT_VARIABLES = frozenset({Variable.BATHING_CLASSIFICATION, Variable.OFFICIAL_ADVICE})
SAMPLE_VARIABLES = frozenset({Variable.ECOLI, Variable.INTESTINAL_ENTEROCOCCI, Variable.FAECAL_COLIFORMS})
SEWAGE_VARIABLES = frozenset({Variable.OVERFLOW_STATUS, Variable.OVERFLOW_EVENT})


class SamplePurpose(str, Enum):
    ROUTINE = "routine"            # on a schedule set before the weather was known
    REACTIVE = "reactive"          # after a failure, a pollution report or an incident
    INVESTIGATIVE = "investigative"  # a study or survey with its own design
    UNKNOWN = "unknown"


class SiteKind(str, Enum):
    RIVER = "river"
    LAKE = "lake"
    COAST = "coast"
    ESTUARY = "estuary"
    OVERFLOW = "overflow"
    GAUGE = "gauge"
    GRID_CELL = "grid_cell"


@dataclass(frozen=True)
class Site:
    """A place a source reports on. `river_system` is the connected river system the site drains to
    (leakage.py); None until assigned, and an unassigned site cannot enter a held-out evaluation."""
    site_id: str                   # "<source_id>:<the source's own id>", so ids never collide across sources
    source_id: str
    nation: Nation
    kind: SiteKind
    lat: float
    lon: float
    name: str = ""
    catchment: str | None = None   # the nation's own management catchment or hydrometric area id
    river_system: str | None = None

    def __post_init__(self):
        if not self.site_id.startswith(self.source_id + ":"):
            raise ValueError(f"site_id {self.site_id!r} must start with its source_id {self.source_id!r}")
        if not (49.0 <= self.lat <= 61.5 and -11.0 <= self.lon <= 2.5):
            raise ValueError(f"site {self.site_id}: {self.lat}, {self.lon} is outside the UK and Ireland")


@dataclass(frozen=True)
class Observation:
    site_id: str
    source_id: str
    variable: Variable
    observed_at: datetime          # the moment measured, or the start of the period for a total
    value: float | None = None
    value_text: str | None = None
    unit: str = ""
    period: timedelta | None = None  # for totals and forecasts: the length the value covers
    issued_at: datetime | None = None  # for forecasts: when the forecast was made
    qualifier: str = "="           # "=", "<" or ">": a count at a lab limit keeps its side
    purpose: SamplePurpose | None = None  # samples only
    method: str | None = None
    detection_limit: float | None = None
    retrieved_at: datetime | None = None

    def __post_init__(self):
        for name in ("observed_at", "issued_at", "retrieved_at"):
            t = getattr(self, name)
            if t is not None and (t.tzinfo is None or t.utcoffset() != timedelta(0)):
                raise ValueError(f"{name} must be timezone-aware UTC, got {t!r}")
        want = UNITS[self.variable]
        if self.unit != want:
            raise ValueError(f"{self.variable.value} is stored in {want!r}, got {self.unit!r}")
        if self.variable in TEXT_VARIABLES:
            if not self.value_text or self.value is not None:
                raise ValueError(f"{self.variable.value} carries value_text only")
        elif self.value is None:
            raise ValueError("a missing value is a missing row: do not write a row without a value")
        if self.qualifier not in ("=", "<", ">"):
            raise ValueError(f"qualifier must be '=', '<' or '>', got {self.qualifier!r}")
        if self.variable in SAMPLE_VARIABLES:
            if self.purpose is None:
                raise ValueError("a sample row needs a purpose; use SamplePurpose.UNKNOWN when the source gives none")
        elif self.purpose is not None:
            raise ValueError("only sample rows carry a purpose")
        if self.variable == Variable.OVERFLOW_STATUS and self.value not in (0.0, 1.0):
            raise ValueError("overflow_status is 1 (discharging) or 0 (not discharging)")
        if self.variable == Variable.RAINFALL_FORECAST and self.issued_at is None:
            raise ValueError("a forecast row needs issued_at, so a backtest can use only what was known then")
        if self.issued_at is not None and self.retrieved_at is not None and self.retrieved_at < self.issued_at:
            raise ValueError("retrieved_at is before issued_at")


class Permission(str, Enum):
    YES = "yes"
    NO = "no"
    UNKNOWN = "unknown"    # treated as NO everywhere a decision is made


@dataclass(frozen=True)
class Licence:
    """What a source's terms allow, in the five uses SwimSignal makes of data. UNKNOWN counts as NO: a use is
    allowed only when the terms say so (or written permission does), never because they are silent."""
    name: str
    url: str
    display: Permission           # show the data itself on a public page
    derived_public: Permission    # publish a forecast or rating made from it
    retain: Permission            # keep a history of snapshots
    ml_training: Permission       # fit or pre-train a model on it
    commercial: Permission        # any of the above in a paid product
    attribution: str = ""
    conditions: str = ""          # e.g. share-alike on derived data, non-commercial API tier

    def allows(self, use: str) -> bool:
        return getattr(self, use) is Permission.YES


OGL_V3 = Licence(
    "Open Government Licence v3.0", "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
    display=Permission.YES, derived_public=Permission.YES, retain=Permission.YES, ml_training=Permission.YES,
    commercial=Permission.YES)
CC_BY_4 = Licence(
    "CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/",
    display=Permission.YES, derived_public=Permission.YES, retain=Permission.YES, ml_training=Permission.YES,
    commercial=Permission.YES)
PERSONAL_USE_ONLY = Licence(
    "Personal use only (site terms)", "",
    display=Permission.NO, derived_public=Permission.NO, retain=Permission.NO, ml_training=Permission.NO,
    commercial=Permission.NO)
NOT_STATED = Licence(
    "No licence stated", "",
    display=Permission.UNKNOWN, derived_public=Permission.UNKNOWN, retain=Permission.UNKNOWN,
    ml_training=Permission.UNKNOWN, commercial=Permission.UNKNOWN)


@dataclass(frozen=True)
class SourceDescriptor:
    """One source, as an adapter declares it. `inventory_id` is its row in data/research/source_inventory.v1.json
    (None for a source not yet in the inventory; such a source cannot be marked ready)."""
    source_id: str
    nation: Nation
    publisher: str
    variables: frozenset[Variable]
    licence: Licence
    max_age: timedelta            # older than this, a reading is stale (freshness in metadata.py)
    inventory_id: str | None = None
    notes: str = ""
    extra: dict = field(default_factory=dict, compare=False, hash=False)

    def __post_init__(self):
        if ":" in self.source_id:
            raise ValueError("source_id may not contain ':' (it prefixes site ids)")
