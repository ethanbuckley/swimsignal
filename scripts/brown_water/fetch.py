"""Brown water after rain, step 2 (docs/BROWN-WATER-2026-12.md): download each kept sonde's turbidity readings for
the years its split uses, and keep only daily figures.

One request in flight, one request per deployment per calendar year, at most 800 requests and 2 GB, stop after 3
failures in a row. Raw readings are reduced to daily figures as they arrive and are not kept. Re-running skips
years already done (the ledger). Nothing imports dipcast; nothing is written outside --out.

    python scripts/brown_water/fetch.py --stations docs/brown-water/stations.csv --out ~/dipcast-scratch/brown-water

Writes, under --out:
  * daily/<notation>_<year>.csv: date, n_all, n_day, median_day, max_day, min_day, unique_day, median_all, max_all
    (the "day" figures use 07:00-18:59 UTC; "all" uses the whole UTC day; values 0 to 4,000 NTU, quality not
    "Suspect" or "Missing").
  * ledger.jsonl: one line per request (url, status, bytes, rows, seconds).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import statistics
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

API = "https://environment.data.gov.uk/hydrology/data/readings.csv"
WINDOWS = {"dev": (date(2013, 1, 1), date(2022, 12, 31)), "test": (date(2023, 1, 1), date(2026, 9, 30))}
MAX_REQUESTS, MAX_BYTES, MAX_FAILS = 800, 2_000_000_000, 3
LIMIT = 200_000          # a year at 15 minutes is 35,136 readings
LO, HI = 0.0, 4000.0
BAD_QUALITY = {"Suspect", "Missing"}
DAY_FROM, DAY_TO = 7, 18  # hours UTC, inclusive


FORWARD = (date(2023, 1, 1), date(2026, 9, 30))   # follow-up 1, BROWN-ORDER: development blocks only


def year_jobs(stations: list[dict], forward: bool = False) -> list[tuple[dict, int, date, date]]:
    jobs = []
    for r in stations:
        if forward and (r["split"] != "dev" or (r["label"].startswith("THAMES_") and float(r["lon"]) > -0.33)):
            continue   # test blocks are not in BROWN-ORDER; tidal Thames is dropped by amendment 1
        lo, hi = FORWARD if forward else WINDOWS[r["split"]]
        a, b = max(date.fromisoformat(r["opened"]), lo), min(date.fromisoformat(r["closed"]), hi)
        for y in range(a.year, b.year + 1):
            jobs.append((r, y, max(a, date(y, 1, 1)), min(b, date(y, 12, 31))))
    return jobs


def daily(text: str) -> list[dict]:
    day_v: dict[str, list[float]] = defaultdict(list)
    all_v: dict[str, list[float]] = defaultdict(list)
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("quality") in BAD_QUALITY:
            continue
        try:
            v = float(row["value"])
        except (TypeError, ValueError):
            continue
        if not (LO <= v <= HI):
            continue
        ts = row["dateTime"]          # e.g. 2022-05-10T11:05:31, UTC
        d, hour = ts[:10], int(ts[11:13])
        all_v[d].append(v)
        if DAY_FROM <= hour <= DAY_TO:
            day_v[d].append(v)
    out = []
    for d in sorted(all_v):
        dv = day_v.get(d, [])
        out.append({
            "date": d, "n_all": len(all_v[d]), "n_day": len(dv),
            "median_day": round(statistics.median(dv), 3) if dv else "",
            "max_day": max(dv) if dv else "", "min_day": min(dv) if dv else "",
            "unique_day": len(set(dv)), "median_all": round(statistics.median(all_v[d]), 3),
            "max_all": max(all_v[d])})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stations", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--pause", type=float, default=0.2, help="seconds between requests")
    ap.add_argument("--forward", action="store_true", help="development blocks, 2023-01-01 to 2026-09-30 (BROWN-ORDER)")
    a = ap.parse_args()
    out = a.out.expanduser()
    (out / "daily").mkdir(parents=True, exist_ok=True)
    ledger = out / "ledger.jsonl"
    done = set()
    total_bytes = 0
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            e = json.loads(line)
            total_bytes += e.get("bytes", 0)
            if e.get("status") == "ok":
                done.add(e["key"])
    stations = list(csv.DictReader(open(a.stations)))
    jobs = year_jobs(stations, a.forward)
    print(f"{len(jobs)} year requests, {len(done)} already done")
    sent = fails = 0
    for r, y, a_d, b_d in jobs:
        key = f"{r['notation']}_{y}"
        if key in done:
            continue
        if len(done) + sent >= MAX_REQUESTS or total_bytes >= MAX_BYTES:   # the cap counts both runs
            print("cap reached; stopping")
            break
        url = (f"{API}?measure={r['measure']}&min-date={a_d.isoformat()}&max-date={b_d.isoformat()}"
               f"&_limit={LIMIT}")
        t0 = time.time()
        entry = {"key": key, "url": url}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "swimsignal-research"})
            with urllib.request.urlopen(req, timeout=180) as resp:
                body = resp.read()
            text = body.decode("utf-8")
            rows = text.count("\n") - 1
            days = daily(text)
            with open(out / "daily" / f"{key}.csv", "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["date", "n_all", "n_day", "median_day", "max_day", "min_day",
                                                  "unique_day", "median_all", "max_all"])
                w.writeheader()
                w.writerows(days)
            entry.update(status="ok", bytes=len(body), rows=rows, days=len(days), truncated=rows >= LIMIT)
            total_bytes += len(body)
            fails = 0
        except (urllib.error.URLError, TimeoutError, UnicodeDecodeError, ConnectionError) as e:
            entry.update(status="fail", error=str(e)[:200], bytes=0)
            fails += 1
        entry["seconds"] = round(time.time() - t0, 2)
        sent += 1
        with open(ledger, "a") as f:
            f.write(json.dumps(entry) + "\n")
        if sent % 25 == 0:
            print(f"{sent} sent, {total_bytes / 1e6:.0f} MB, last {key} {entry['status']}", flush=True)
        if fails >= MAX_FAILS:
            print("3 failures in a row; stopping")
            break
        time.sleep(a.pause)
    print(f"done: {sent} sent this run, {total_bytes / 1e6:.0f} MB in all")


if __name__ == "__main__":
    main()
