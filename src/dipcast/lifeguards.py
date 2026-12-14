"""RNLI lifeguards on a beach's water page: whether the RNLI lists a lifeguard unit at the beach, or the nearest one.

The list is the RNLI's own (data/raw/rnli_lifeguard_units.json, scripts/make_rnli_lifeguards.py): one point per unit,
its name and a link to the RNLI's page for it, which gives the season's dates and hours. The list has no dates of its
own, so the page says "in season" and links the RNLI's page rather than giving a date.

Which unit: the nearest to the water's position (the sampling point in England and Wales). Within HERE_KM it is this
beach's: of the 578 English and Welsh sampling points, 191 have a unit within 0.5 km, and the pairs checked by name at
0.25 to 0.5 km are the same beach (Swanage, Sennen, Exmouth, Formby, Fistral South). Past 0.5 km the pairs turn into
neighbouring coves (Porthgwidden and Porthmeor at 0.52 km, Swanpool and Gyllyngvase at 0.68 km), so from there up to
NEAR_KM the page names the nearest unit as another beach, with its distance. Further than that, nothing is said.

The RNLI runs no lifeguards in the Republic of Ireland (councils do), so an Irish water gets no section. A council's
or a club's lifeguards are not on the RNLI's list, which the page says. The licence (GIS Open Data Licence) asks for
its statement and a link, and for the data to be shown unchanged: the unit's name is the RNLI's, trimmed of spaces.
DESIGN.md, "RNLI lifeguards on a beach's page".
"""

from __future__ import annotations

import json
import math
from html import escape
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "rnli_lifeguard_units.json"
HERE_KM = 0.5
NEAR_KM = 8.0            # 5 miles
NO_SECTION = {"ireland"}
LICENCE = "https://data-rnli.opendata.arcgis.com/datasets/5575e661eb8d40e9aff0f93f4e8d4c79"
ALL_BEACHES = "https://rnli.org/find-my-nearest/lifeguarded-beaches"

_doc: dict | None = None


def read() -> dict:
    """The file, or an empty one when it is missing or unreadable: the pages then have no section."""
    global _doc
    if _doc is None:
        try:
            _doc = json.loads(FILE.read_text())
        except (OSError, ValueError):
            _doc = {"units": []}
    return _doc


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    r = math.pi / 180
    h = (math.sin((b[0] - a[0]) * r / 2) ** 2
         + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def _placed(u: dict) -> bool:
    return all(isinstance(u.get(k), (int, float)) and not isinstance(u.get(k), bool) for k in ("Latitude", "Longitude"))


def pick(at: tuple[float, float] | None, nation: str = "england", doc: dict | None = None) -> dict | None:
    """{"unit", "km", "here"} for the nearest unit within NEAR_KM of `at`, here when within HERE_KM. None when there
    is no position, the nation has no RNLI lifeguards, or no unit is within NEAR_KM."""
    if not at or nation in NO_SECTION:
        return None
    units = [u for u in (doc or read()).get("units") or [] if _placed(u) and (u.get("Name") or "").strip()]
    best = min(((km(at, (u["Latitude"], u["Longitude"])), i) for i, u in enumerate(units)), default=None)
    if best is None or best[0] > NEAR_KM:
        return None
    return {"unit": units[best[1]], "km": best[0], "here": best[0] <= HERE_KM}


def unit_place(chosen: dict) -> tuple[float, float]:
    return chosen["unit"]["Latitude"], chosen["unit"]["Longitude"]


def section(chosen: dict | None, distance: str = "", fetched: str | None = None) -> list[str]:
    """The section's HTML lines, or none. distance: from the beach to the unit in words, "2 miles west"
    (water_pages.miles_said), used when the unit is not this beach's. fetched: the list's date, from the file."""
    if not chosen:
        return []
    u = chosen["unit"]
    name = escape(" ".join(u["Name"].split()))
    url = u.get("Beach_URL") or ""
    link = (f'<a href="{escape(url, quote=True)}">The RNLI\'s page for {name}</a> gives'
            if url.startswith("https://") else
            f'<a href="{ALL_BEACHES}">The RNLI\'s list of lifeguarded beaches</a> gives')
    if chosen["here"]:
        lead = f"<p><strong>RNLI lifeguards in season.</strong> The RNLI lists a lifeguard unit at this beach: {name}.</p>"
    else:
        lead = (f"<p><strong>No RNLI lifeguards listed here.</strong> The nearest RNLI lifeguarded beach is {name}, "
                f"{escape(distance)}.</p>")
    when = f" It was read on {escape(fetched)}." if fetched else ""
    return ['<h2 id="lifeguards">Lifeguards</h2>',
            lead,
            f"<p>Lifeguards are not on duty all year. {link} the dates and hours. When they are on duty, swim between "
            "the red and yellow flags.</p>",
            f'<p class="small">From the RNLI\'s list of its lifeguard units.{when} Lifeguards run by a council or a club '
            "are not on it. A lifeguard is not a water test. Contains Open Data licensed under the "
            f'<a href="{LICENCE}">GIS Open Data Licence</a>.</p>']
