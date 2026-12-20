"""A research preview for the Overflow history page (spot/<id>/profile/): the last year's reported spills upstream
beside the count expected from each overflow's own two years before and its company's change that year, behind a
switch that is off (docs/SPILL-CHANGE-2026-12.md, "The history-page preview").

SPILL-CHANGE read its frozen choice once on held-out 2025: the company-wide ratio (R1) is the expectation, and its
ranges failed their coverage check, so the preview gives numbers only, with no range and no word such as "more than
expected". The expectation carries everything the company's overflows shared that year (the weather, and also
company-wide changes such as improvement work, operations or how spills are counted), so it is not called a weather
adjustment and says nothing about why a count changed.

Reads data/research/spill_change.v1.json, frozen here by SHA-256: a changed file shows nothing until this hash is
updated in review. Says nothing for a place with no figure. Sets no level, colour or alert.

DIPCAST_SPILL_CHANGE_LINE=1 shows it. Unset or anything else: off. Not in switches.toml.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from functools import lru_cache
from html import escape
from pathlib import Path

from dipcast import config

log = logging.getLogger(__name__)

ENV = "DIPCAST_SPILL_CHANGE_LINE"
FILE = config.ROOT / "data" / "research" / "spill_change.v1.json"
SHA256 = "b64c7a6a2f287539161e733d38ed3c7c105d7324bd4b8f4455dcd845c4d13426"


def on() -> bool:
    return os.environ.get(ENV, "").strip() == "1"


@lru_cache(maxsize=4)
def _load(path: Path, sha: str) -> dict:
    """The place file, or {} if it is missing, unreadable or not the reviewed copy."""
    try:
        raw = path.read_bytes()
    except OSError:
        log.warning("spill change preview: %s missing, nothing shown", path)
        return {}
    if hashlib.sha256(raw).hexdigest() != sha:
        log.warning("spill change preview: %s differs from the reviewed copy, nothing shown", path)
        return {}
    d = json.loads(raw)
    if d.get("model") != "R1" or d.get("ranges_shown") is not None:
        log.warning("spill change preview: the file's model or ranges are not the ones this wording describes")
        return {}
    return {p["id"]: p for p in d.get("places", [])}


def _n(v: float) -> str:
    return f"{round(v):,}"


def section(spot_id: str, path: Path | None = None, sha: str | None = None) -> str:
    """The preview's HTML for one place, or "" when the switch is off or the place has no figure."""
    if not on():
        return ""
    place = _load(path or FILE, sha or SHA256).get(str(spot_id))
    if not place:
        return ""
    years = place.get("years") or {}
    last = max((y for y, r in years.items() if r.get("observed") is not None), default=None)
    if last is None:
        return ""
    r = years[last]
    b0, b1 = r["base_years"]
    n, total = r["scored"], place.get("overflows_upstream") or r["scored"]
    left = total - n
    left_said = ("" if left <= 0 else
                 f" {left} of the {total} monitored overflows this research traces upstream are not counted: they "
                 "did not meet that rule or had no usable return.")
    return (f'<h2 id="spill-change">{last} beside the company\'s other overflows</h2>'
            '<p class="small muted">Research preview, not yet reviewed for the public site.</p>'
            f"<p>In {last}, the {n} overflow{'' if n == 1 else 's'} upstream with a monitor working at least 90% of the "
            f"time in {b0}, {b1} and {last} reported <b>{_n(r['observed'])}</b> spills. In {b0} and {b1} "
            f"{'it' if n == 1 else 'they'} averaged {_n(r['base_mean'])} a year. If each had changed as much as its "
            f"company's other monitored overflows did from {b0} and {b1} to {last}, about <b>{_n(r['expected'])}</b> would have been "
            f"reported.{escape(left_said)}</p>"
            "<p>That comparison carries everything the company's overflows shared between those years: the weather, and "
            "also company-wide changes such as improvement work, how overflows are run or how spills are counted. It does "
            "not say why a count changed, and a difference from it is not a finding about any overflow. Spill counts "
            "are not a water test and do not say whether the water is fit to swim in.</p>")
