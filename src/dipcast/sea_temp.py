"""The sea temperature off an English beach: the Copernicus Marine sea model's day average at the sea square SEA-TEMP
picked for it (docs/SEA-TEMPERATURE-CHECK-2026-12.md), on the beach's row of the coverage page and its own page.

The check failed as stated (typical error 1.60 °C against a bar of 1.5). Ethan chose on 7 Dec 2026 to show the figure
anyway, with its measured error said beside it. Only the 368 coastal waters the check scored get it
(data/raw/sea_temp_waters.json); estuaries and waters outside England keep the provisional air-curve line.

The numbers come from a small daily file (scripts/make_sea_temp.py), which a daily job on Ethan's Mac uploads to the
repository's `sea-temp` release (scripts/sea_temp_upload.sh). The build reads it from DEFAULT_URL, or from the path or
https URL in DIPCAST_SEA_TEMP when that is set; DIPCAST_SEA_TEMP=off reads nothing. Missing, unreadable, older than
MAX_AGE_H or without today: no figure, and the provisional line shows.

The next days. SEA-LEADS (docs/SEA-TEMP-LEADS-2026-12.md, read 14 Dec 2026) checked the days after today: days 1 and
2 passed, days 3 to 5 did not. With DIPCAST_SEA_TEMP_AHEAD=1 the line gives today and the CHECKED_AHEAD checked days,
and says so. Unset (the default), it gives today and up to four more days, as shipped on 7 Dec.

Standard library only, so the fetch script can use daily_means without the build's dependencies.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ENV = "DIPCAST_SEA_TEMP"
DEFAULT_URL = "https://github.com/ethanbuckley/swimsignal/releases/download/sea-temp/sea_temp.json"
WATERS = Path(__file__).resolve().parents[2] / "data" / "raw" / "sea_temp_waters.json"
UK = ZoneInfo("Europe/London")
MAX_AGE_H = 48.0
DAYS = 5
AHEAD_ENV = "DIPCAST_SEA_TEMP_AHEAD"
CHECKED_AHEAD = 2          # SEA-LEADS: days after today that passed (docs/SEA-TEMP-LEADS-2026-12.md)
DATASET = "cmems_mod_nws_phy-sst_anfc_1.5km-2D_PT1H-i"
DOI = "https://doi.org/10.48670/moi-00054"
CREDIT = f"Generated using E.U. Copernicus Marine Service Information; {DOI}"
CREDIT_HTML = ('<p class="small">Sea temperature: generated using E.U. Copernicus Marine Service Information; '
               f'<a href="{DOI}">doi.org/10.48670/moi-00054</a>.</p>')
NOTE_HTML = ('<p class="small">The sea temperature is the Copernicus Marine sea model\'s average over the UK day for one '
             'sea square of about 1.5 by 2&nbsp;km, the nearest to this beach\'s sampling point, worked out by SwimSignal '
             'from the model\'s hourly figures. It is not measured at the beach. SwimSignal checked it once, on 7 Dec 2026, '
             'against 14,576 EA samples at 368 English beaches from August 2024 to November 2026: typically within '
             '1.6&nbsp;°C, and on average 0.7&nbsp;°C colder than the samples, most in May and June (about 1.5&nbsp;°C) '
             'and least in September. That missed the 1.5&nbsp;°C bar set before the check, so the error is given with '
             'the figure. It says nothing about whether to swim. Generated using E.U. Copernicus Marine Service '
             f'Information; <a href="{DOI}">doi.org/10.48670/moi-00054</a>.</p>')
ERROR_NOTE = ("In a check against EA beach samples it was typically within 1.6 °C, and often about 1.5 °C colder "
              "than the shore in May and June.")
AHEAD_NOTE = ("The days after today are the model's forecast; a check found figures read 1 or 2 days early typically within "
              "1.7 to 1.8 °C.")


def ahead_on() -> bool:
    """DIPCAST_SEA_TEMP_AHEAD=1: only the days after today that SEA-LEADS passed, said in the line."""
    return os.environ.get(AHEAD_ENV, "").strip().lower() in ("1", "on", "true")


def note(st: dict) -> str:
    return f"{ERROR_NOTE} {AHEAD_NOTE}" if st.get("checked_ahead") and len(st["days"]) > 1 else ERROR_NOTE


def round_half_up(x: float) -> int:
    return int((x + 0.5) // 1)


def hours_in_day(d: date) -> int:
    a = datetime(d.year, d.month, d.day, tzinfo=UK)
    n = d + timedelta(days=1)
    b = datetime(n.year, n.month, n.day, tzinfo=UK)
    return round((b.astimezone(UTC) - a.astimezone(UTC)).total_seconds() / 3600)   # same-zone subtraction ignores the clock change


def daily_means(times_utc: list[datetime], values: list[float | None]) -> dict[str, float]:
    """Each whole UK day's mean of hourly values, {"YYYY-MM-DD": mean}: the SEA-TEMP route's rule 2 and 3 before
    rounding. A day missing any hour, or holding a missing value, is left out."""
    sums: dict[date, list[float]] = {}
    bad: set[date] = set()
    for t, v in zip(times_utc, values, strict=True):
        d = t.replace(tzinfo=t.tzinfo or UTC).astimezone(UK).date()
        if v is None or v != v:
            bad.add(d)
            continue
        sums.setdefault(d, []).append(float(v))
    return {d.isoformat(): sum(v) / len(v) for d, v in sorted(sums.items())
            if d not in bad and len(v) == hours_in_day(d)}


def waters() -> dict:
    try:
        return json.loads(WATERS.read_text())["waters"]
    except (OSError, ValueError, KeyError):
        return {}


def source_of(source: str | None = None) -> str:
    """Where the daily file is: `source` when given, else DIPCAST_SEA_TEMP, else DEFAULT_URL. "" when off."""
    if source is None:
        source = os.environ.get(ENV, "").strip() or DEFAULT_URL   # empty counts as unset: an unset repo variable is ""
    source = source.strip()
    return "" if source.lower() == "off" else source


def load(source: str | None = None, fetch=None) -> dict | None:
    """The daily file from `source` (an https URL or a path; see source_of when None), or None."""
    source = source_of(source)
    if not source:
        return None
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
    except Exception:  # noqa: BLE001 - a missing file means the provisional line, never a failed build
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get("sites"), dict) else None


def age_hours(doc: dict, now: datetime) -> float | None:
    try:
        t = datetime.fromisoformat(doc["fetched_at"])
    except (KeyError, TypeError, ValueError):
        return None
    return (now - (t if t.tzinfo else t.replace(tzinfo=UTC))).total_seconds() / 3600


def attach(sites: list[dict], now: datetime | None = None, source: str | None = None, fetch=None) -> dict:
    """Give each checked coastal water in `sites` its `sea_temp`: {"days": [[date, °C], ...] from today, at most DAYS,
    "fetched_at", "km"}. Nothing is attached unless the file is fresh and holds today. Returns the build's health entry."""
    now = now or datetime.now(UTC)
    source = source_of(source)
    if not source:
        return {"state": "off", "shown": 0}
    doc = load(source, fetch)
    if doc is None:
        return {"state": "unavailable", "shown": 0}
    age = age_hours(doc, now)
    if age is None or age > MAX_AGE_H or age < -1:
        return {"state": "stale", "age_h": None if age is None else round(age, 1), "shown": 0}
    today = now.astimezone(UK).date().isoformat()
    checked = ahead_on()
    n_days = 1 + CHECKED_AHEAD if checked else DAYS
    ok = waters()
    shown = 0
    for s in sites:
        w = ok.get(s.get("id"))
        vals = (doc["sites"].get(s.get("id")) or {}) if w else {}
        days = [[d, round_half_up(v)] for d, v in sorted(vals.items()) if d >= today and isinstance(v, int | float)][:n_days]
        if not days or days[0][0] != today:
            continue
        s["sea_temp"] = {"days": days, "fetched_at": doc["fetched_at"], "km": w.get("km")}
        if checked:
            s["sea_temp"]["checked_ahead"] = True
        shown += 1
    return {"state": "shown", "age_h": round(age, 1), "shown": shown, "days": n_days, "checked_ahead": checked}


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%a} {d.day} {d:%b}"


def _what(st: dict) -> str:
    km = st.get("km")
    where = "under 1 km" if km is not None and km < 1 else f"about {round(km)} km" if km is not None else "just"
    return f"(Copernicus sea model, its day average {where} off this beach; not measured at the beach)."


def line(st: dict) -> str:
    """"Sea about 11 °C on Tue 8 Dec (...). Next days: Wed 11 °C, ... ERROR_NOTE" in plain text."""
    (d0, t0), rest = st["days"][0], st["days"][1:]
    out = f"Sea about {t0} °C on {_day(d0)} {_what(st)}"
    if rest:
        out += " Next days: " + ", ".join(f"{date.fromisoformat(d):%a} {t} °C" for d, t in rest) + "."
    return f"{out} {note(st)}"


def day_data(st: dict) -> str:
    """The line's parts as JSON, for the water page's script (water_pages.DAY_SCRIPT): after midnight, until the next
    build, it says the line again from the reader's day, so a page never gives a day that has passed as the first."""
    return json.dumps({"days": st["days"], "what": _what(st), "note": note(st)}, ensure_ascii=False,
                      separators=(",", ":"))
