"""Fetch the Environment Agency's winter E. coli results at lakes and at beaches, with a request ledger, to count what
history holds for October to April (docs/WINTER-SAMPLES-INVENTORY-2026-12.md). Off CI, by hand:

    python scripts/winter_samples/fetch.py <out dir> [first winter] [last winter]

A recount of the winter now running goes to a new out dir, for example `... <new dir> 2027 2027`.

Determinand 2348 (E. coli, confirmed, membrane filtration), as scripts/river_unseen/fetch.py asks for rivers, at three
sampling point types: FA (freshwater lakes, ponds and reservoirs), FL (freshwater bathing waters) and CA (coastal
bathing waters). One winter a query: winter Y is 1 October of Y - 1 to 30 April of Y, for Y = 2012 to 2027 (2027 is
the winter now running, to the day of the run). CSV pages of 2,500 rows, the archive's page limit.

The pages hold lab results. This script counts their rows and reads no value; scripts/winter_samples/count.py reads
every column except `result`. The results stay sealed, so a frozen model can later be scored on them once, as unseen.

Resumable: a saved page is never asked for again. A refusal (HTTP 401, 403 or 429) stops the run and is written to the
ledger; it is not retried. A server error (502, 503, 504) or a dropped connection is tried again after RETRY_S, and
each try counts against the cap. An empty winter answers 204. Data: Environment Agency, Open Government Licence v3.0."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
import time
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

REPO = Path(__file__).resolve().parents[2]
URL = "https://environment.data.gov.uk/water-quality/data/observation"
DETERMINAND, PAGE = "2348", 2500
POINT_TYPES = ("FA", "FL", "CA")
WINTERS = range(2012, 2028)
# Sizing, written before the run (14 Dec 2026). The river fetch of 15 Nov 2026 (scripts/river_unseen/fetch.py) found
# 1,223 river points and 2,059 winter rows in winters 2024 to 2026 across all of them; lakes and beaches are sampled
# far less in winter than rivers, so most of the 48 queries (16 winters x 3 types) should fit one page. At most 3 pages
# a query is 144 requests. Cap 150 requests and 200 MB. At 4 s between requests and about 10 s an answer: at most
# 35 minutes.
CAP_REQUESTS, CAP_BYTES, PACE_S = 150, 200 * 2**20, 4.0
RETRY_S = (30, 90)
REFUSALS = (401, 403, 429)


class Stopped(RuntimeError):
    """A cap reached or a refusal: nothing more is asked in this run."""


def window(winter: int, today: date) -> tuple[str, str]:
    """Winter Y's dates: 1 October of Y - 1 to 30 April of Y, or to today for the winter now running."""
    end = min(date(winter, 4, 30), today)
    return f"{winter - 1}-10-01", end.isoformat()


def rows_in(body: bytes) -> int:
    """Data rows in a CSV page: its records less the header (a quoted field may hold a line break)."""
    return max(sum(1 for _ in csv.reader(io.StringIO(body.decode("utf-8", "replace")))) - 1, 0) if body else 0


def run(out: Path, user_agent: str, today: date, winters=WINTERS) -> None:
    raw, ledger = out / "raw", out / "ledger.jsonl"
    raw.mkdir(parents=True, exist_ok=True)
    past = [json.loads(line) for line in ledger.read_text().splitlines()] if ledger.exists() else []
    sent, got = len(past), sum(r.get("bytes") or 0 for r in past)
    last = 0.0
    with httpx.Client(timeout=180, headers={"User-Agent": user_agent, "Accept": "text/csv"}) as client:
        for kind in POINT_TYPES:
            for winter in winters:
                date_from, date_to = window(winter, today)
                if date_from > date_to:
                    continue
                skip = 0
                while True:
                    page = raw / f"ecoli_{kind}_w{winter}_s{skip:06d}.csv"
                    if page.exists():
                        n = rows_in(page.read_bytes())
                    else:
                        for wait in (*RETRY_S, None):
                            if sent >= CAP_REQUESTS or got >= CAP_BYTES:
                                raise Stopped(f"cap reached after {sent} requests and {got} bytes, at {kind} {winter} skip {skip}")
                            time.sleep(max(0.0, PACE_S - (time.monotonic() - last)))
                            params = {"determinand": DETERMINAND, "samplingPointType": kind,
                                      "dateFrom": date_from, "dateTo": date_to, "limit": PAGE, "skip": skip}
                            t0, sent = time.monotonic(), sent + 1
                            row = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "n": sent, "type": kind,
                                   "winter": winter, "skip": skip, "url": URL, "params": params}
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
                                raise Stopped(f"refused with HTTP {status} at request {sent} ({kind} {winter} skip {skip})")
                            if status not in (None, 502, 503, 504):
                                raise RuntimeError(f"{kind} {winter} skip {skip}: HTTP {status}: {row['body_start']}")
                            if wait is None:
                                raise RuntimeError(f"{kind} {winter} skip {skip}: no answer after {len(RETRY_S)} retries")
                            print(f"{kind} {winter} skip {skip}: {status or row['error']}; again in {wait} s", flush=True)
                            time.sleep(wait)
                        n = row["rows"]
                        print(f"{kind} {winter} skip {skip}: {n} rows ({sent} requests, {got / 2**20:.1f} MiB)", flush=True)
                    if n < PAGE:
                        break
                    skip += PAGE


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "src"))
    from dipcast import config   # only for the User-Agent that names the project to the EA

    try:
        lo, hi = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (WINTERS[0], WINTERS[-1])
        run(Path(sys.argv[1]), config.USER_AGENT, date.today(), range(lo, hi + 1))
    except Stopped as e:
        print(f"stopped: {e}")
        sys.exit(2)
