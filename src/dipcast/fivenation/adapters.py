"""National provider adapters: one interface, one registry.

Design: docs/FIVE-NATION-PLATFORM-2026-12.md, section 3. Nothing in the build calls this yet.

Each source gets one adapter. An adapter does three things and nothing else:

- `fetch(since)`: get raw data from the provider, politely (one request per build where possible, cached), and
  return it untouched so it can be kept and replayed.
- `normalise(raw)`: turn it into schema.Site and schema.Observation rows: canonical units, UTC times, sample
  purposes, lab-limit qualifiers. A row it cannot read is dropped and counted, never guessed.
- `health()`: whether the feed answered, how old its newest reading is, and how many rows were dropped.

Adapters never decide risk, never fill a gap and never write the site. That keeps each nation's quirks (Scottish
Water's string-valued JSON, the EPA's paged API, DAERA's ArcGIS layer) in one file each, behind one shape.

REGISTRY lists every adapter the platform plans, by nation, with its row in data/research/source_inventory.v1.json
and the module that already reads it, if any. tests/test_fivenation_adapters.py checks the inventory ids exist and
that a source whose terms do not allow public derived use is never marked as feeding a public forecast.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from dipcast.fivenation.schema import Nation, Observation, Site, SourceDescriptor


@dataclass(frozen=True)
class FeedHealth:
    answered: bool
    checked_at: datetime
    newest_reading: datetime | None
    rows_read: int
    rows_dropped: int
    note: str = ""


@runtime_checkable
class ProviderAdapter(Protocol):
    descriptor: SourceDescriptor

    def fetch(self, since: datetime | None) -> Any: ...

    def normalise(self, raw: Any) -> tuple[list[Site], list[Observation]]: ...

    def health(self) -> FeedHealth: ...


class StaticAdapter:
    """An adapter over rows already in hand: for tests, fixtures and replaying a kept raw file."""

    def __init__(self, descriptor: SourceDescriptor, sites: Iterable[Site], observations: Iterable[Observation],
                 checked_at: datetime):
        self.descriptor = descriptor
        self._sites, self._obs = list(sites), list(observations)
        self._checked_at = checked_at
        for s in self._sites:
            if s.source_id != descriptor.source_id or s.nation != descriptor.nation:
                raise ValueError(f"site {s.site_id} is not from {descriptor.source_id} in {descriptor.nation.value}")
        for o in self._obs:
            if o.source_id != descriptor.source_id or o.variable not in descriptor.variables:
                raise ValueError(f"row {o.site_id} {o.variable.value} does not belong to {descriptor.source_id}")

    def fetch(self, since):
        return [o for o in self._obs if since is None or o.observed_at >= since]

    def normalise(self, raw):
        return self._sites, list(raw)

    def health(self):
        newest = max((o.observed_at for o in self._obs), default=None)
        return FeedHealth(True, self._checked_at, newest, len(self._obs), 0)


# Roles a source plays. "public" feeds a forecast or page that a swimmer sees; "shadow" is logged, not shown;
# "research" is for model development and evaluation only; "blocked" is waiting on terms or access.
ROLES = ("public", "shadow", "research", "blocked")


@dataclass(frozen=True)
class AdapterSpec:
    source_id: str
    nation: Nation
    inventory_id: str | None
    role: str
    module: str | None          # the dipcast module that reads it today, if any
    gives: str                  # what it adds, in words
    blocker: str = ""           # for "blocked" (and "shadow" waiting on terms): what is needed and from whom


E, W, S, NI, IE = Nation.ENGLAND, Nation.WALES, Nation.SCOTLAND, Nation.NORTHERN_IRELAND, Nation.IRELAND

REGISTRY: tuple[AdapterSpec, ...] = (
    # England: the working base. Modules exist; the adapter is a thin wrapper over them.
    AdapterSpec("ea-edm-live", E, None, "public", "dipcast.ingest.live",
                "Live overflow status from the English companies' feeds (in use before the inventory began)"),
    AdapterSpec("ea-edm-events", E, "ea-edm-start-stop", "research", "dipcast.ingest.edm_events",
                "Historical spill start and stop times for training and backtests"),
    AdapterSpec("company-event-layers", E, "stream-company-layers-2025-26", "research", None,
                "Company event layers for 2025-26 (CC BY 4.0)"),
    AdapterSpec("ea-bathing-inland", E, "ea-bathing-water-inland", "public", "dipcast.ingest.bwq",
                "E. coli and enterococci samples at designated bathing waters"),
    AdapterSpec("ea-flow", E, "ea-flow-gauges", "public", "dipcast.ingest.flows", "River level and flow"),
    AdapterSpec("met-office-radar", E, "met-office-radar", "public", "dipcast.ingest.met_office_radar",
                "Radar rainfall across the UK (used for all four UK nations)"),
    # Wales
    AdapterSpec("nrw-bathing", W, "nrw-bathing-waters", "public", "dipcast.wales",
                "Welsh bathing water ratings and samples"),
    AdapterSpec("nrw-wqa", W, "nrw-water-quality-archive", "research", "dipcast.ingest.wqa",
                "River E. coli history; mostly 2012-19 and 58% reactive (PR #1010)"),
    AdapterSpec("hafren-dyfrdwy", W, "hafren-dyfrdwy-2025", "research", "dipcast.ingest.edm_events",
                "Hafren Dyfrdwy's 2025 spill events (CC BY 4.0 confirmed for 2025 only; 2024 and 2026 files unconfirmed)"),
    AdapterSpec("dwr-cymru-live", W, "dwr-cymru-live-layer", "blocked", "dipcast.ingest.dwr_cymru",
                "Live status for Dŵr Cymru's overflows, most of Wales",
                "No reuse licence stated. Needs written permission from Dŵr Cymru (Ethan)."),
    AdapterSpec("dwr-cymru-history", W, "dwr-cymru-history", "blocked", None,
                "Historical spill records for model development in Wales",
                "Terms allow personal download only. Needs written permission from Dŵr Cymru (Ethan)."),
    AdapterSpec("nrw-levels", W, "nrw-river-levels", "blocked", None, "Welsh river levels",
                "Terms allow reuse with attribution, but the API needs a free subscription key. Ethan to register."),
    # Scotland
    AdapterSpec("scottish-water-live", S, "scottish-water-live-api", "shadow", "dipcast.ingest.scottish_water",
                "Live overflow status; polled in shadow only",
                "Licence named only as 'an open licence for reuse'. Confirm in writing before public use."),
    AdapterSpec("scottish-water-events", S, "scottish-water-event-files", "research", "dipcast.ingest.sw_history",
                "Historical overflow events 2021-25 (OGL v3); Stage A hindcast passed"),
    AdapterSpec("sepa-levels", S, "sepa-river-levels", "public", None, "Scottish river levels (OGL)"),
    AdapterSpec("sepa-bathing", S, "sepa-bathing-waters", "blocked", "dipcast.scotland",
                "Scottish bathing water samples and daily predictions",
                "Results are under SEPA's own terms. Needs SEPA's confirmation for derived public use."),
    # Northern Ireland
    AdapterSpec("daera-bathing", NI, "daera-bathing-waters", "public", "dipcast.northern_ireland",
                "Bathing water list and quality indicator (OGL v3)"),
    AdapterSpec("ni-water-edm", NI, "ni-water-edm", "blocked", None, "NI Water overflow monitoring",
                "Needs NI Water's written approval; about 20% of overflows are monitored (PR #1016)."),
    AdapterSpec("niea-algae", NI, None, "shadow", None,
                "Confirmed algae blooms (OGL): 768 points since 2024, 218 at Lough Neagh (PR #1016)",
                "Add to the source inventory before public use."),
    AdapterSpec("daera-predictions", NI, None, "blocked", None,
                "DAERA's own daily pollution predictions at 6 beaches, to log against ours in 2027",
                "No licence statement on the map server. Ask DAERA before logging or showing (Ethan)."),
    # Ireland
    AdapterSpec("epa-bathing", IE, "epa-ireland-bathing", "public", "dipcast.ireland",
                "Bathing water samples, ratings and restrictions (CC BY 4.0)"),
    AdapterSpec("opw-levels", IE, "opw-water-levels", "blocked", None, "River levels across Ireland",
                "OPW asks for an email before automated use (PR #1014); republishing covers stations 00001 to 41000 only."),
    AdapterSpec("uisce-eireann-overflows", IE, "uisce-eireann-overflows", "blocked", None,
                "Overflow monitoring in Ireland", "Not published as open data (inventory: unavailable)."),
    AdapterSpec("glofas", IE, "glofas-flow", "research", None,
                "Modelled river flow anywhere, as a stand-in where gauges are blocked",
                "Free API is non-commercial; fine for research, not for a paid product."),
)


def by_nation(nation: Nation) -> list[AdapterSpec]:
    return [a for a in REGISTRY if a.nation == nation]


def public_sewage_feed(nation: Nation) -> bool:
    """Whether the nation has a live overflow feed cleared for public use. Where it has none, every overflow there
    is NO_FEED or NOT_LICENSED (safety.py), so the floor applies to every river forecast in that nation."""
    sewage = {"ea-edm-live", "dwr-cymru-live", "scottish-water-live", "ni-water-edm", "uisce-eireann-overflows"}
    return any(a.role == "public" and a.source_id in sewage for a in by_nation(nation))
