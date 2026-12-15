"""Wave height today and on the next days at an English beach, from the Copernicus wave model (docs/WAVES-AHEAD-2026-12.md).

Off unless DIPCAST_WAVES_AHEAD=1. Even then a page shows only what the WAVES check passed, as recorded in
data/research/waves/passed.json: today's figure if Part 1 passed, and the next `days_ahead` days if Part 2 did. Before
any pass, nothing shows.

The figures come from the daily wave file (scripts/make_waves.py), which the Mac job uploads to the repository's
`sea-temp` release beside the sea temperature. DIPCAST_WAVES_FILE may name a path or an https URL to read instead.
Missing, unreadable, older than MAX_AGE_H or without today: nothing shows. Each figure is the day's highest hourly
significant wave height from 07:00 to 19:00 UK time, at the nearest model square within 3 km of the sampling point.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ENV = "DIPCAST_WAVES_AHEAD"
FILE_ENV = "DIPCAST_WAVES_FILE"
DEFAULT_URL = "https://github.com/ethanbuckley/swimsignal/releases/download/sea-temp/waves.json"
PASSED = Path(__file__).resolve().parents[2] / "data" / "research" / "waves" / "passed.json"
UK = ZoneInfo("Europe/London")
MAX_AGE_H = 48.0
DOI = "https://doi.org/10.48670/moi-00055"
NOTE_HTML = ('<p class="small">The wave height is the Copernicus Marine wave model\'s highest hourly significant wave '
             'height between 7am and 7pm, for one sea square of about 1.5&nbsp;km near this beach. Significant wave '
             'height is roughly the average of the bigger waves; single waves can be up to twice that. It is not '
             'measured at the beach: a bay, pier or harbour can be much calmer. SwimSignal checked it on 15 Dec 2026 '
             'against 36 inshore wave buoys around England from August 2024 to November 2026: within 0.3&nbsp;m, '
             'or a quarter of the measured height, on 93% of days. In seas over 2&nbsp;m it was often lower than '
             'the buoy. It says nothing about whether to '
             'swim. Generated using E.U. Copernicus Marine Service Information; '
             f'<a href="{DOI}">doi.org/10.48670/moi-00055</a>.</p>')


def on() -> bool:
    return os.environ.get(ENV, "").strip().lower() in ("1", "on", "true")


def passed(path: Path = PASSED) -> dict:
    """{"today": bool, "days_ahead": int}: what the check has passed so far. Missing: nothing passed."""
    try:
        doc = json.loads(path.read_text())
        return {"today": bool(doc.get("today")), "days_ahead": max(0, min(5, int(doc.get("days_ahead") or 0)))}
    except (OSError, ValueError, TypeError):
        return {"today": False, "days_ahead": 0}


def load(source: str | None = None, fetch=None) -> dict | None:
    source = (source if source is not None else os.environ.get(FILE_ENV, "").strip() or DEFAULT_URL).strip()
    try:
        if source.startswith("https://"):
            if fetch is None:
                import httpx

                def fetch(u):
                    r = httpx.get(u, timeout=30, follow_redirects=True)
                    r.raise_for_status()
                    return r.text
            doc = json.loads(fetch(source))
        else:
            doc = json.loads(Path(source).expanduser().read_text())
    except Exception:  # noqa: BLE001 - no file means no tile, never a failed build
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get("beaches"), dict) else None


def attach(sites: list[dict], now: datetime | None = None, source: str | None = None, fetch=None,
           passed_path: Path = PASSED) -> dict:
    """Give each covered beach in `sites` its `waves_ahead`: {"days": [[date, m], ...] from today, "km"}. Returns the
    build's health entry."""
    if not on():
        return {"state": "off", "shown": 0}
    ok = passed(passed_path)
    if not ok["today"]:
        return {"state": "not passed", "shown": 0}
    now = now or datetime.now(UTC)
    doc = load(source, fetch)
    if doc is None:
        return {"state": "unavailable", "shown": 0}
    try:
        t = datetime.fromisoformat(doc["fetched_at"])
        age = (now - (t if t.tzinfo else t.replace(tzinfo=UTC))).total_seconds() / 3600
    except (KeyError, TypeError, ValueError):
        age = None
    if age is None or age > MAX_AGE_H or age < -1:
        return {"state": "stale", "shown": 0}
    today = now.astimezone(UK).date().isoformat()
    shown = 0
    for s in sites:
        vals = doc["beaches"].get(s.get("id")) or {}
        days = [[d, v] for d, v in sorted(vals.items()) if d >= today and isinstance(v, int | float)][:1 + ok["days_ahead"]]
        if not days or days[0][0] != today:
            continue
        s["waves_ahead"] = {"days": days, "km": (doc.get("beaches_km") or {}).get(s["id"])}
        shown += 1
    return {"state": "shown", "shown": shown, "days_ahead": ok["days_ahead"], "age_h": round(age, 1)}


def line(st: dict) -> str:
    """"Tue 15 Dec: about 0.8 m at its roughest, 7am to 7pm. Wed 1.2 m, Thu 1.5 m." in plain text."""
    (d0, v0), rest = st["days"][0], st["days"][1:]
    d = date.fromisoformat(d0)
    out = f"{d:%a} {d.day} {d:%b}: about {v0:.1f} m at its roughest, 7am to 7pm."
    if rest:
        out += " " + ", ".join(f"{date.fromisoformat(d):%a} {v:.1f} m" for d, v in rest) + "."
    return out
