"""RIVER-NEIGHBOUR (docs/RIVER-NEIGHBOUR-2026-12.md): fetch the Environment Agency's river E. coli results for
**May to September only**, with a request ledger. A copy of scripts/river_unseen/fetch.py with one change: each
query asks for 1 May to 30 September of its year, so no October-to-April row is ever received. RIVER-WINTER's
reserve (odd winters, still sealed in part) is made of October-to-April rows, so this cannot touch it. Off CI:

    python scripts/river_neighbour/fetch.py <out dir> [first year] [last year]

Determinand 2348 (E. coli, confirmed, membrane filtration) at sampling points of type F6 (freshwater, rivers; not
bathing waters, so not the bench's held-out rows), CSV pages of 2,500 rows. Years 2012 to 2026.

Resumable: a saved page is never asked for again. A refusal (HTTP 401, 403 or 429) stops the run and is written to
the ledger; it is not retried. A server error (502, 503, 504) or a dropped connection is tried again after RETRY_S,
and each try counts against the cap. An empty year answers 204.

<out dir>/ledger.jsonl has one line per request sent: time, year, skip, HTTP status, bytes, rows, the body's SHA-256
and the seconds it took. <out dir>/raw/ keeps each page. The pages hold lab results: this script counts their rows
and reads no value. Data: Environment Agency, Open Government Licence v3.0."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

REPO = Path(__file__).resolve().parents[2]
URL = "https://environment.data.gov.uk/water-quality/data/observation"
DETERMINAND, POINT_TYPE, PAGE = "2348", "F6", 2500
YEARS = range(2026, 2011, -1)
SUMMER = ("05-01", "09-30")
# Sizing, written before the run (20 Dec 2026): RIVER-UNSEEN kept about 30,000 summer rows of 2012-26 after its
# purpose filter, so perhaps 30,000 to 50,000 summer rows in all: 12 to 20 pages of about 1 MB, at least one a year
# (15). Cap 60 requests and 80 MB. At 4 s between requests and about 10 s an answer: under 15 minutes.
CAP_REQUESTS, CAP_BYTES, PACE_S = 60, 80 * 2**20, 4.0
RETRY_S = (30, 90)
REFUSALS = (401, 403, 429)


class Stopped(RuntimeError):
    """A cap reached or a refusal: nothing more is asked in this run."""


def rows_in(body: bytes) -> int:
    """Data rows in a CSV page: its records less the header (a quoted field may hold a line break)."""
    return max(sum(1 for _ in csv.reader(io.StringIO(body.decode("utf-8", "replace")))) - 1, 0) if body else 0


def run(out: Path, years: list[int], user_agent: str) -> None:
    raw, ledger = out / "raw", out / "ledger.jsonl"
    raw.mkdir(parents=True, exist_ok=True)
    past = [json.loads(line) for line in ledger.read_text().splitlines()] if ledger.exists() else []
    sent, got = len(past), sum(r.get("bytes") or 0 for r in past)
    last = 0.0
    with httpx.Client(timeout=180, headers={"User-Agent": user_agent, "Accept": "text/csv"}) as client:
        for year in years:
            skip = 0
            while True:
                page = raw / f"ecoli_F6_{year}_summer_s{skip:06d}.csv"
                if page.exists():
                    n = rows_in(page.read_bytes())
                else:
                    for wait in (*RETRY_S, None):
                        if sent >= CAP_REQUESTS or got >= CAP_BYTES:
                            raise Stopped(f"cap reached after {sent} requests and {got} bytes, at {year} skip {skip}")
                        time.sleep(max(0.0, PACE_S - (time.monotonic() - last)))
                        params = {"determinand": DETERMINAND, "samplingPointType": POINT_TYPE,
                                  "dateFrom": f"{year}-{SUMMER[0]}", "dateTo": f"{year}-{SUMMER[1]}", "limit": PAGE, "skip": skip}
                        t0, sent = time.monotonic(), sent + 1
                        row = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "n": sent, "year": year,
                               "skip": skip, "url": URL, "params": params}
                        try:
                            r = client.post(URL, params=params)
                            body, status = r.content, r.status_code
                        except httpx.TransportError as e:
                            body, status = b"", None
                            row["error"] = type(e).__name__
                        last = time.monotonic()
                        got += len(body)
                        row.update(status=status, bytes=len(body), rows=rows_in(body) if status == 200 else 0,
                                   sha256=hashlib.sha256(body).hexdigest(), seconds=round(last - t0, 2))
                        if status not in (200, 204):
                            row["body_start"] = body[:200].decode("utf-8", "replace")
                        with ledger.open("a") as f:
                            f.write(json.dumps(row, sort_keys=True) + "\n")
                        if status in (200, 204):
                            page.write_bytes(body)
                            break
                        if status in REFUSALS:
                            raise Stopped(f"refused with HTTP {status} at request {sent} ({year} skip {skip})")
                        if status not in (None, 502, 503, 504):
                            raise RuntimeError(f"{year} skip {skip}: HTTP {status}: {row['body_start']}")
                        if wait is None:
                            raise RuntimeError(f"{year} skip {skip}: no answer after {len(RETRY_S)} retries")
                        print(f"{year} skip {skip}: {status or row['error']}; again in {wait} s", flush=True)
                        time.sleep(wait)
                    n = row["rows"]
                    print(f"{year} skip {skip}: {n} rows ({sent} requests, {got / 2**20:.1f} MiB)", flush=True)
                if n < PAGE:
                    break
                skip += PAGE


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "src"))
    from dipcast import config   # only for the User-Agent that names the project to the EA

    lo, hi = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (2012, 2026)
    wanted = [y for y in YEARS if lo <= y <= hi]
    try:
        run(Path(sys.argv[1]), wanted, config.USER_AGENT)
    except Stopped as e:
        print(f"stopped: {e}")
        sys.exit(2)
