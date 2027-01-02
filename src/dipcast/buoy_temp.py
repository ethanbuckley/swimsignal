"""The sea temperature measured at the nearest regional wave buoy, on a beach's page. OFF unless DIPCAST_BUOY_TEMPERATURE
is set: "on" reads the buoys at the build; a folder reads the station files in it instead (tests, pictures).

The source is the National Network of Regional Coastal Monitoring Programmes of England (NNRCMP): 38 wave buoys. They are
read from Copernicus Marine's open store (product INSITU_NWS_PHYBGCWAV_DISCRETE_MYNRT_013_036), one file a buoy and day,
no account.

Licence. Every file says "Data provided to the Copernicus Marine Service by the National Network of Regional Coastal
Monitoring Programmes of England (NNRCMP) under the terms of the Open Government Licence". That licence's own text
allows use "commercially and non-commercially", and asks for the source to be named and the licence linked. The files
also point to Copernicus Marine's licence: the public must be told the source, and the user must "maintain such records
to document and trace use" (clause 2.6). So load() returns what it read, for the build's log.

Which buoy: the nearest by water within 25 km by water, worked out beforehand (scripts/coast_measured/make_buoys.py,
data/raw/regional_buoys.json), because in a straight line St Ives's nearest buoy is on the other side of Cornwall.

How old: nothing over MAX_AGE_H hours (Ethan, 28 December 2026). The store runs hours behind some buoys, and the sea's
temperature moves slowly: at 37 of these buoys, 14 to 27 December 2026, it moved by 0.45 °C or less over 6 hours 9 times
in 10, and by 1.65 °C at most. Winter only. The wave height, which changes faster, is not shown from these buoys.

The build never waits on it: load() stops asking after GIVE_UP failures and returns after COLLECT_S seconds whatever
the store does, a slow drip included, because the readers are daemon threads.

A flagged value is left out: only the store's "good" and "probably good" marks are used. They are automatic checks.
"""

from __future__ import annotations

import io
import json
import math
import os
import threading
import time
from datetime import UTC, date, datetime, timedelta
from html import escape
from pathlib import Path

ENV = "DIPCAST_BUOY_TEMPERATURE"
FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "regional_buoys.json"
STORE = ("https://s3.waw3-1.cloudferro.com/mdl-native-03/native/INSITU_NWS_PHYBGCWAV_DISCRETE_MYNRT_013_036/"
         "cmems_obs-ins_nws_phybgcwav_mynrt_na_irr_202311/latest")
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
DOI = "https://doi.org/10.48670/moi-00045"
MAX_AGE_H = 6.0
CACHE_MIN = 25
AT_ONCE = 4       # requests at a time
COLLECT_S = 30    # the build waits this long in all, then goes on with the buoys it has
GIVE_UP = 3       # failed reads after which no more are asked for: the store is down or refusing
GOOD = (1, 2)     # good, probably good
CREDIT = ('Buoy sea temperature: <a href="https://coastalmonitoring.org/">National Network of Regional Coastal Monitoring '
          'Programmes of England</a>. Contains public sector information licensed under the '
          f'<a href="{OGL}">Open Government Licence v3.0</a>. Generated using E.U. Copernicus Marine Service Information; '
          f'<a href="{DOI}">doi.org/10.48670/moi-00045</a>.')
# Takes the tile away once its reading is too old on the reader's clock, and until then says how old it is, each minute:
# the page can wait hours for its next build.
SCRIPT = ("<script>(function(){function a(){var s=document.getElementById('sea-buoy');if(!s)return;"
          "if(Date.now()>Date.parse(s.getAttribute('data-until'))){s.remove();return}"
          "s.querySelectorAll('[data-aged]').forEach(function(e){"
          "var m=Math.max(0,Math.round((Date.now()-Date.parse(e.getAttribute('data-aged')))/6e4)),h=Math.floor(m/60),"
          "n=function(k,w){return k+' '+w+(k===1?'':'s')};m%=60;"
          "e.textContent='That was '+[h?n(h,'hour'):'',m||!h?n(m,'minute'):''].filter(Boolean).join(' ')+' ago.'})}"
          "a();setInterval(a,6e4)})();</script>")

_doc: dict | None = None
_latest: dict = {}


def on() -> bool:
    return os.environ.get(ENV, "").strip().lower() not in ("", "off", "0")


def read() -> dict:
    global _doc
    if _doc is None:
        try:
            _doc = json.loads(FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _doc = {"buoys": {}, "beaches": {}}
    return _doc


def parse(raw: bytes) -> dict | None:
    """The newest sea temperature that passed the store's checks: {"lat", "lon", "t", "temp"}. None when there is
    none."""
    import h5py
    with h5py.File(io.BytesIO(raw)) as d:
        if "TEMP" not in d:
            return None
        times = d["TIME"][()]
        for i in sorted(range(len(times)), key=lambda i: -times[i]):
            if d["TIME_QC"][i] not in GOOD:
                continue
            for v, q in zip(d["TEMP"][i], d["TEMP_QC"][i], strict=True):
                if q in GOOD and math.isfinite(v) and -2 < v < 35:
                    t = datetime(1950, 1, 1, tzinfo=UTC) + timedelta(minutes=round(float(times[i]) * 1440))
                    return {"lat": float(d["LATITUDE"][()]), "lon": float(d["LONGITUDE"][()]), "t": t, "temp": float(v)}
    return None


def _get(url: str) -> bytes | None:
    """The file, or None when the store has none for that buoy and day."""
    import httpx
    r = httpx.get(url, timeout=10, headers={"User-Agent": "swimsignal-build"})
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.content


def _cached(name: str, day: date, fetch, now: datetime) -> bytes | None:
    from dipcast import config
    f = config.CACHE / "regional_buoys" / name
    if f.exists() and now.timestamp() - f.stat().st_mtime < CACHE_MIN * 60:
        return f.read_bytes()
    raw = fetch(f"{STORE}/{day:%Y%m%d}/{name}")
    if raw is not None:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(raw)
    return raw


def load(fetch=None, now: datetime | None = None, collect_s: float = COLLECT_S) -> dict:
    """Read every buoy once for this build. Returns the health entry, which is also the record of use the licence asks
    for. A buoy that cannot be read is left out; the build never stops here."""
    global _latest
    _latest = {}
    if not on():
        return {"state": "off", "buoys": 0}
    now, source = now or datetime.now(UTC), os.environ[ENV].strip()

    def one(code: str) -> tuple[str, dict | None, bool]:
        try:
            # Early in the day the day's file may not be there yet: then yesterday's.
            for day in (now.date(), now.date() - timedelta(days=1)):
                name = f"NO_TS_MO_{code}_{day:%Y%m%d}.nc"
                if source.lower() in ("on", "1"):
                    raw = _cached(name, day, fetch or _get, now)
                else:
                    f = Path(source).expanduser() / name
                    raw = f.read_bytes() if f.exists() else None
                if raw and (got := parse(raw)):
                    return code, got, False
            return code, None, False
        except Exception:  # noqa: BLE001 - one buoy's file must never stop the build
            return code, None, True
    todo, rows, stop = list(read()["buoys"])[::-1], [], time.monotonic() + collect_s

    def work() -> None:
        while todo and time.monotonic() < stop and sum(bad for *_, bad in list(rows)) < GIVE_UP:
            try:
                code = todo.pop()
            except IndexError:      # another reader took the last one
                return
            rows.append(one(code))
    readers = [threading.Thread(target=work, daemon=True) for _ in range(AT_ONCE)]
    for t in readers:
        t.start()
    for t in readers:
        t.join(max(0.0, stop - time.monotonic()))
    rows = list(rows)               # a reader still waiting adds nothing to this build
    _latest = {code: r for code, r, _ in rows if r}
    return {"state": "shown" if _latest else "unavailable", "buoys": len(_latest), "failed": sum(bad for *_, bad in rows),
            "unread": len(read()["buoys"]) - len(rows),
            "product": "INSITU_NWS_PHYBGCWAV_DISCRETE_MYNRT_013_036", "read_at": now.isoformat(timespec="seconds")}


def use(latest: dict | None) -> None:
    """Set the readings directly (tests)."""
    global _latest
    _latest = latest or {}


def pick(water: str | None, now: datetime) -> dict | None:
    """{"name", "reading"} for the beach's regional buoy, when its reading is no older than MAX_AGE_H."""
    if not on() or not water or water not in read()["beaches"]:
        return None
    code = read()["beaches"][water][0]
    r = _latest.get(code)
    if not r or not -1 <= (now - r["t"]).total_seconds() / 3600 <= MAX_AGE_H:
        return None
    return {"name": escape(read()["buoys"][code]["name"]), "reading": r}
