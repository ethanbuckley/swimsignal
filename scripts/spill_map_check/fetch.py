"""docs/SPILL-MAP-CHECK-2026-12.md: every EA request, through one capped ledger.

    fetch.py listings <out dir>              turbidity and flow station listings (2 requests)
    fetch.py readings <plan.csv> <out dir>   one request per plan row: file, measure, date_from, date_to

Uses the ledger class of the arrival check (scripts/arrival_sonde_check/ledger.py: one request in flight, 1.5 s
apart, one retry after 10 s on 403/429/5xx that counts twice) with this study's own ledger file and cap. Readings
are saved outside git as <out dir>/<file>.csv with three columns (dateTime, value, quality) and never printed. A file already there is not fetched again.
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO / "scripts" / "arrival_sonde_check")]

from ledger import BASE, Ledger  # noqa: E402

CAP = 300                      # all requests, retries included (statement, section 8)
LEDGER = REPO / "docs" / "spill-map-check" / "ledger.jsonl"
LIMIT = 200_000                # rows a request may return; 3 years at 15 minutes is about 105,000
BYTES_MAX = 2_000_000_000      # the fetch stops once the saved readings pass this


def compact(text: str) -> str:
    """The readings CSV cut to dateTime, value and quality (the API repeats the measure's URL on every row)."""
    rows = csv.DictReader(io.StringIO(text))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["dateTime", "value", "quality"])
    for r in rows:
        w.writerow([r.get("dateTime"), r.get("value"), r.get("quality")])
    return buf.getvalue()


def ledger() -> Ledger:
    return Ledger(path=LEDGER, cap=CAP)


def main(mode: str, *args: str) -> None:
    led = ledger()
    out = Path(args[-1]); out.mkdir(parents=True, exist_ok=True)
    if mode == "listings":
        for prop in ("turbidity", "waterFlow"):
            r = led.request(f"{BASE}/id/stations.json", {"observedProperty": prop, "_limit": 10000})
            (out / f"stations_{prop}.json").write_bytes(r.content)
    elif mode == "readings":
        plan = list(csv.DictReader(open(args[0])))
        todo = [p for p in plan if not (out / f"{p['file']}.csv").exists()]
        if len(todo) > led.left():
            raise SystemExit(f"{len(todo)} to fetch, {led.left()} requests left: nothing fetched")
        for i, p in enumerate(todo):
            if sum(f.stat().st_size for f in out.glob("*.csv")) > BYTES_MAX:
                raise SystemExit("saved readings passed the byte cap; stopped")
            r = led.request(f"{BASE}/id/measures/{p['measure']}/readings.csv",
                            {"mineq-date": p["date_from"], "maxeq-date": p["date_to"], "_limit": LIMIT})
            (out / f"{p['file']}.csv").write_text(compact(r.text))
            if (i + 1) % 10 == 0:
                print(f"{i + 1} of {len(todo)}", flush=True)
    else:
        raise SystemExit(__doc__)
    print(f"{led.n} requests in the ledger")


if __name__ == "__main__":
    main(*sys.argv[1:])
