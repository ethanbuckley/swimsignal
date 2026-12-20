"""Every request SAT-OBSERVATORY makes goes through Capped (docs/SAT-OBSERVATORY-2026-12.md, section "Caps").

* Allowed hosts only; https only; never an Authorization header, cookie or API key. Planetary Computer's anonymous
  SAS token goes in the query string and is cut from the ledger.
* Caps per run and over all runs (a JSON-lines ledger: one line per request, URL without query secrets, bytes,
  status, UTC time). The all-runs byte cap is the session's 500 MB budget for every track together.
* Stop at once on HTTP 429, any 5xx or any status other than 200/206. Nothing is retried.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

HOSTS = frozenset({
    "earth-search.aws.element84.com",                      # Sentinel-2 C1 L2A STAC (metadata)
    "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com",  # its COGs
    "planetarycomputer.microsoft.com",                     # PC STAC + anonymous SAS token
    "landsateuwest.blob.core.windows.net",                 # Landsat C2 COGs
    "modiseuwest.blob.core.windows.net",                   # MODIS 6.1 COGs
    "sentinel3euwest.blob.core.windows.net",               # Sentinel-3 netCDF (headers only, if read)
    "sentinel1euwest.blob.core.windows.net",               # Sentinel-1 RTC (not read: metadata only)
    "stac.dataspace.copernicus.eu",                        # CDSE STAC, anonymous search only, never download
    "landsatlook.usgs.gov",                                # USGS STAC server, anonymous search only
})
PAUSED = {"earth-search.aws.element84.com", "planetarycomputer.microsoft.com", "stac.dataspace.copernicus.eu",
          "landsatlook.usgs.gov"}
PAUSE_S = 0.5
TIMEOUT_S = 60
MAX_RESPONSE = 32 * 1024**2
TOTAL_BYTES = 500 * 1024**2    # session budget, every track
TOTAL_REQUESTS = 20000
UA = "swimsignal-sat-observatory/1"


class CapReached(RuntimeError):
    pass


class Stop(RuntimeError):
    pass


def _clean(url: str) -> str:
    u = urlsplit(url)
    q = "&".join(p for p in u.query.split("&") if p and p.split("=")[0] not in {"sig", "se", "st", "sp", "sv", "sr",
                                                                                  "skoid", "sktid", "skt", "ske", "sks",
                                                                                  "skv", "spr", "sip", "sdd"})
    return urlunsplit((u.scheme, u.netloc, u.path, q, ""))


class Capped:
    def __init__(self, ledger: Path, max_requests: int = 3000, max_bytes: int = 200 * 1024**2, opener=None):
        self.ledger, self.max_requests, self.max_bytes = ledger, max_requests, max_bytes
        self.requests = self.bytes = 0
        self.opener = opener or urllib.request.urlopen
        self._lock = threading.Lock()
        self._last: dict[str, float] = {}
        rows = [json.loads(x) for x in ledger.read_text().splitlines() if x.strip()] if ledger.exists() else []
        self.prior_requests, self.prior_bytes = len(rows), sum(r["bytes"] for r in rows)

    def request(self, url: str, *, method: str = "GET", body: bytes | None = None,
                headers: dict | None = None) -> bytes:
        u = urlsplit(url)
        if u.scheme != "https" or u.hostname not in HOSTS:
            raise CapReached(f"host not allowed: {u.hostname}")
        if {k.lower() for k in (headers or {})} & {"authorization", "cookie", "x-api-key"}:
            raise CapReached("credential header refused")
        with self._lock:
            if self.requests + 1 > self.max_requests or self.prior_requests + self.requests + 1 > TOTAL_REQUESTS:
                raise CapReached("request cap")
            if self.bytes >= self.max_bytes or self.prior_bytes + self.bytes >= TOTAL_BYTES:
                raise CapReached("byte cap")
            if u.hostname in PAUSED:
                wait = PAUSE_S - (time.monotonic() - self._last.get(u.hostname, 0))
                if wait > 0:
                    time.sleep(wait)
                self._last[u.hostname] = time.monotonic()
            self.requests += 1
        h = {"User-Agent": UA, **(headers or {})}
        req = urllib.request.Request(url, data=body, method=method, headers=h)
        status, data = None, b""
        try:
            with self.opener(req, timeout=TIMEOUT_S) as r:
                status = r.status
                data = r.read(MAX_RESPONSE + 1)
        except urllib.error.HTTPError as e:
            status = e.code
        finally:
            with self._lock:
                self.bytes += len(data)
                with self.ledger.open("a") as f:
                    f.write(json.dumps({"t": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                        "url": _clean(url), "method": method, "status": status,
                                        "bytes": len(data)}) + "\n")
        if status == 429 or (status or 0) >= 500:
            raise Stop(f"HTTP {status} {_clean(url)}")
        if status not in (200, 206):
            raise Stop(f"HTTP {status} {_clean(url)}")
        if len(data) > MAX_RESPONSE:
            raise CapReached("response too large")
        return data

    def get_json(self, url: str) -> dict:
        return json.loads(self.request(url))

    def post_json(self, url: str, payload: dict) -> dict:
        return json.loads(self.request(url, method="POST", body=json.dumps(payload).encode(),
                                       headers={"Content-Type": "application/json"}))

    def get_range(self, url: str, start: int, end: int) -> bytes:
        return self.request(url, headers={"Range": f"bytes={start}-{end}"})
