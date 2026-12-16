"""Keeping held-out river systems out of Galileo pretraining, in all five nations.

Design: docs/FIVE-NATION-PLATFORM-2026-12.md, section 6. Nothing in the build calls this yet.

The leak. Galileo pre-trains an encoder on river data without labels, then SwimSignal fine-tunes it on E. coli and
claims skill at *unseen* river systems. If pretraining saw flow, level or spill data from a held-out system, or from
a river connected to it, the encoder has already learned that system's behaviour, and "unseen" is not true. Nested
gauges are the obvious case (a gauge upstream of a held-out bathing water), but rivers also connect through network
gaps, shared estuaries, canals and national borders (the Wye, Dee and Severn cross England and Wales; the Foyle,
Erne and Blackwater cross Northern Ireland and Ireland; the Tweed and Esk cross England and Scotland).

The rule, which extends Galileo holdout v2 (ProjectGalileo docs/GALILEO-HOLDOUT-V2.md) to five nations:

1. Every site in every nation gets a *connected* river system id before any split: its outlet on the river network,
   joined with any other outlet water may cross to (RiverSystems.join, with the reason kept).
2. Splits deal whole connected systems, never single sites.
3. For any claim about unseen places, pretraining may use no row of any kind (flow, level, spill, sample) located in
   a held-out system, at any date. Inputs that exist for any place at forecast time (gridded rain, temperature,
   soil moisture) are allowed, because a new place would have them too.
4. A site with no system id cannot be used in pretraining or evaluation: it is not known to be outside the holdout.
5. The held-out list is a manifest with a SHA-256 over its sorted system ids. Pretraining records the manifest hash
   it was checked against; check_pretraining() fails on any overlap or unassigned site.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field


class RiverSystems:
    """Union-find over base systems (network outlets). Each join keeps its reason, as Galileo's merges.csv does."""

    def __init__(self):
        self._parent: dict[str, str] = {}
        self.joins: list[dict] = []

    def add(self, base: str) -> None:
        self._parent.setdefault(base, base)

    def find(self, base: str) -> str:
        if base not in self._parent:
            raise KeyError(f"unknown base system {base!r}")
        root = base
        while self._parent[root] != root:
            root = self._parent[root]
        while self._parent[base] != root:
            self._parent[base], base = root, self._parent[base]
        return root

    def join(self, a: str, b: str, reason: str) -> None:
        """Join two base systems that water may cross between. `reason`: break, mouth, snap, unplaced, canal or
        border, with the distance or river name, so every join can be checked by hand."""
        self.add(a)
        self.add(b)
        ra, rb = self.find(a), self.find(b)
        self.joins.append({"a": a, "b": b, "reason": reason, "already_joined": ra == rb})
        if ra != rb:
            self._parent[max(ra, rb)] = min(ra, rb)   # the smaller id names the group, so ids are stable

    def groups(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for b in self._parent:
            out.setdefault(self.find(b), []).append(b)
        return {k: sorted(v) for k, v in sorted(out.items())}


@dataclass(frozen=True)
class HoldoutManifest:
    name: str
    systems: frozenset[str]
    note: str = ""
    sha256: str = field(init=False)

    def __post_init__(self):
        body = json.dumps(sorted(self.systems), separators=(",", ":")).encode()
        object.__setattr__(self, "sha256", hashlib.sha256(body).hexdigest())


class LeakageError(ValueError):
    pass


def check_pretraining(rows_by_site: Mapping[str, int], site_system: Mapping[str, str | None],
                      manifest: HoldoutManifest, *, place_free_sources: Iterable[str] = ()) -> dict:
    """Fail if pretraining would use any row from a held-out connected system, or from a site with no system.

    `rows_by_site`: site id -> number of pretraining rows from it. Site ids carry their source as a prefix
    ("<source_id>:..."), as schema.Site does. `place_free_sources`: sources available for any place at forecast
    time (gridded weather); their rows are allowed anywhere. Returns a record to keep beside the trained encoder."""
    free = set(place_free_sources)
    leaked, unassigned = {}, {}
    used = 0
    for site, n in rows_by_site.items():
        if n <= 0 or site.split(":", 1)[0] in free:
            continue
        system = site_system.get(site)
        if system is None:
            unassigned[site] = n
        elif system in manifest.systems:
            leaked[site] = n
        else:
            used += n
    if leaked or unassigned:
        raise LeakageError(
            f"pretraining against {manifest.name} ({manifest.sha256[:12]}): "
            f"{sum(leaked.values())} rows from {len(leaked)} held-out sites, "
            f"{sum(unassigned.values())} rows from {len(unassigned)} sites with no river system. "
            f"First held-out: {sorted(leaked)[:5]}; first unassigned: {sorted(unassigned)[:5]}")
    return {"manifest": manifest.name, "manifest_sha256": manifest.sha256, "rows_checked": used,
            "place_free_sources": sorted(free)}
