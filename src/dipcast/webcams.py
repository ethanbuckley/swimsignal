"""Live webcams near a place: a link to the page of whoever runs the camera (docs/WEBCAMS-2026-12.md).

DIPCAST_WEBCAMS=1 shows it. Unset or anything else: off, and no page or file differs.

A link and words only. No picture, player or script of theirs is on our pages, and neither a page nor the build asks
their site for anything: scripts/check_webcams.cjs does, and its answers are the "checks" in data/raw/webcams.json. So a
page never says a camera works now. It says the day one last did.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import date, datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from dipcast import config

log = logging.getLogger(__name__)

ENV = "DIPCAST_WEBCAMS"
FILE = config.RAW / "webcams.json"
UK = ZoneInfo("Europe/London")
AUTO_DAYS = 21    # a camera the script checks weekly: after this we no longer know, so no row
HAND_DAYS = 45    # one a person opens, because its terms or its site refuse scripts
FAILS_GONE = 2    # checks in a row with no picture before the row goes
LIMITS = ("A webcam can show waves, the tide and how busy it is. It cannot show pollution, currents or how cold the water "
          "is, and it may be delayed. It is no reason to skip the signs at the water.")


def on() -> bool:
    return os.environ.get(ENV, "") == "1"


@lru_cache(maxsize=1)
def read() -> dict[str, list[dict]]:
    """The cameras by the id of their place. {} when the file cannot be read: a link must not stop a build."""
    try:
        out: dict[str, list[dict]] = {}
        for c in json.loads(FILE.read_text(encoding="utf-8"))["cameras"]:
            out.setdefault(c["place_id"], []).append(c)
        return out
    except (OSError, ValueError, KeyError) as e:
        log.warning("webcams: %s", e)
        return {}


def state(cam: dict, today: date) -> str:
    """"works", "stopped" or "gone" (no row): retired, never checked, last checked too long ago, or no picture at
    FAILS_GONE checks in a row. One good check brings it back. Checks are oldest first."""
    checks = cam.get("checks") or []
    if cam.get("retired") or not checks:
        return "gone"
    limit = HAND_DAYS if cam.get("check_by") == "hand" else AUTO_DAYS
    if (today - date.fromisoformat(checks[-1]["day"])).days > limit:
        return "gone"
    last = [c["picture"] for c in checks[-FAILS_GONE:]]
    if last[-1]:
        return "works"
    return "gone" if len(last) == FAILS_GONE and not any(last) else "stopped"


def said(place_id: str, now: datetime, cams: dict | None = None) -> dict | None:
    """What the row says for a place, or None for no row: a working camera before a stopped one."""
    if not on():
        return None
    today = now.astimezone(UK).date()
    got = [c for c in (read() if cams is None else cams).get(place_id, []) if state(c, today) != "gone"]
    if not got:
        return None
    cam = min(got, key=lambda c: state(c, today) != "works")
    d = date.fromisoformat(cam["checks"][-1]["day"])
    day = f"{d:%a} {d.day} {d:%b}"
    out = {"page": cam["page"], "site": cam["site"], "host": cam["host"], "shows": cam["shows"]}
    if state(cam, today) == "stopped":
        return out | {"value": "No picture", "line": f"The camera at {cam['host']} showed nothing when we checked on {day}.",
                      "button": "Try the webcam", "checked": f"No picture when we checked on {day}. We check again each week, "
                      "and take the link away if it is still off."}
    return out | {"value": cam["host_short"], "line": f"{cam['shows']} Working when we checked on {day}.",
                  "button": "Open the webcam",
                  "checked": f"Working when we checked on {day}. It can stop at any time, and is dark at night."}


def attach(results: list[dict], now: datetime) -> int:
    """`webcam` on each forecast place with a row, for its page (preview/app.js, pnWebcam). Returns how many."""
    n = 0
    for r in results:
        got = said(r.get("id"), now)
        if got:
            r["webcam"] = {k: got[k] for k in ("page", "site", "value", "line", "button")}
            n += 1
    return n
