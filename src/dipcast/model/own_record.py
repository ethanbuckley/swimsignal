"""Each overflow's own spill record in the published spill chance (docs/OWN-RECORD-2026-12.md): the switch.

Off by default. With config.OWN_RECORD_SETTING set, forecast._model() adds the frozen C1 offsets to production's
layer 2 for the overflows of the companies the switch covers, and only those. C1 moves an overflow's log odds by how far its January to August 2026 spill-days
ran above or below production's expected count, measured against its company's own ratio, so it leaves each
company's overall level where production puts it.

Which companies: Read 1 passed pooled over the eight English companies other than United Utilities, with no company
clearly worse. On their own, three were shown better (interval below zero): Severn Trent (-2.7%), Southern (-1.8%)
and Yorkshire (-2.5%). The other five sat inside the noise, three with the point estimate the wrong way (Anglian
+0.15%, Northumbrian +0.27%, Thames +0.51%). SUPPORTED is the three. Widening it is a code change, with the evidence.

The build reads data/processed/own_record/c1_offsets.csv: site_id, company and off_c1_own copied as text from the
frozen docs/OWN-RECORD-2026-12-offsets.csv (tests/test_own_record_switch.py checks they match), so the forecast reads
no page source (docs/ is one: tests/test_page_only.py).

Fail-safe: a name that is not supported is logged and left out; an offsets file that is not the frozen one turns the
switch off for the build (logged as an error) rather than applying something untested. Production's own offsets
(United Utilities) are never replaced or stacked.
"""

from __future__ import annotations

import copy
import hashlib
import logging
from functools import lru_cache

import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

SUPPORTED = ("Severn Trent Water", "Southern Water", "Yorkshire Water")
OFFSETS = config.PROCESSED / "own_record" / "c1_offsets.csv"
OFFSETS_SHA = "b5983c0737cc738836e5ad9e1fd25013d191404c36fe66a5024604ef28ff12d7"
COLUMN = "off_c1_own"
VERSION = "c1-v1"


def switch_companies(setting: str | None = None) -> tuple[str, ...]:
    """The companies the switch covers: none while it is off (empty, "0" or anything without a letter but "1");
    SUPPORTED for "1"; else the supported ones it names, by full name, first word or name without "Water", in any
    case ("Yorkshire Water,Southern" or "severn, yorkshire")."""
    s = (config.OWN_RECORD_SETTING if setting is None else setting).strip()
    if s == "1":
        return SUPPORTED
    if not any(ch.isalpha() for ch in s):
        return ()
    out = []
    for name in (x.strip() for x in s.split(",") if x.strip()):
        n = name.lower()
        hit = [c for c in SUPPORTED if n in (c.lower(), c.split()[0].lower(), c.lower().removesuffix(" water"))]
        if hit:
            out += [c for c in hit if c not in out]
        else:
            log.warning("DIPCAST_OWN_RECORD names %r, which is not a company the read supports %s: left out",
                        name, SUPPORTED)
    return tuple(c for c in SUPPORTED if c in out)


@lru_cache(maxsize=4)
def offsets(companies: tuple[str, ...]) -> dict[str, float]:
    """C1's offset per overflow id for `companies`; {} (switch off) when the file is missing or not the frozen one."""
    if not companies:
        return {}
    if not OFFSETS.exists() or hashlib.sha256(OFFSETS.read_bytes()).hexdigest() != OFFSETS_SHA:
        log.error("own record: %s is missing or not the frozen file; switch left off for this build", OFFSETS.name)
        return {}
    f = pd.read_csv(OFFSETS, dtype={"site_id": str})
    f = f[f["company"].isin(companies)]
    return dict(zip(f["site_id"], f[COLUMN].astype(float), strict=True))


def apply(model, companies: tuple[str, ...] | None = None):
    """`model` itself while the switch covers no company. Else a copy whose layer 2 also holds C1's offsets for the
    covered companies' overflows; an overflow that already has a production offset keeps that one alone."""
    cos = switch_companies() if companies is None else companies
    off = offsets(cos)
    if not off:
        return model
    m = copy.copy(model)
    m.site_offset = {**off, **model.site_offset}
    log.info("own record: C1 offsets on for %d overflows of %s", len(off), ", ".join(cos))
    return m


def stamp() -> str:
    """The model stamp's part for the switch: nothing while it is off or applies nothing; ";own=c1-v1" with the
    companies' first words after a colon ("...:Severn+Southern+Yorkshire")."""
    cos = switch_companies()
    if not cos or not offsets(cos):
        return ""
    return f";own={VERSION}:" + "+".join(c.split()[0] for c in cos)


def clear_cache() -> None:
    offsets.cache_clear()
