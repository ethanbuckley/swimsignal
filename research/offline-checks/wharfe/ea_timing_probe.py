#!/usr/bin/env python3
"""Time ten EA readings requests and check the last complete UTC hour.

Run with python3 ea_timing_probe.py. Exit 1 if any gauge has a failed request
or fewer than two readings in the reference hour.
"""

import argparse
import json
import math
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from datetime import datetime, timedelta, timezone
from statistics import median
from time import perf_counter
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# Order and measure suffix from SwimSignal's frozen river_twin_models.v3.json.
GAUGES = ("L1907", "F1906", "F1903", "F1902", "L2009", "L2008", "L2007",
          "L2005", "F2004", "F2002")
EA_MEASURES = "https://environment.data.gov.uk/flood-monitoring/id/measures"
READINGS = 200
TIMEOUT_SECONDS = 15
DEFAULT_WORKERS = 5
MIN_READINGS_HOUR = 2
HOUR = timedelta(hours=1)


def recent_levels(gauge, *, opener=urlopen):
    measure = f"{gauge}-level-stage-i-15_min-m"
    query = urlencode({"_sorted": "", "_limit": READINGS})
    request = Request(
        f"{EA_MEASURES}/{measure}/readings?{query}",
        headers={"User-Agent": "SwimSignal Wharfe EA timing probe"},
    )
    with opener(request, timeout=TIMEOUT_SECONDS) as response:
        payload = json.load(response)
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise ValueError("EA response has no readings list")
    return payload["items"]


def reading_times(items):
    for item in items:
        try:
            stamp = datetime.fromisoformat(item["dateTime"])
            level = float(item["value"])
        except (KeyError, OverflowError, TypeError, ValueError):
            continue
        if math.isfinite(level):
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            yield stamp.astimezone(timezone.utc)


def timed_request(gauge, fetch, timer):
    started = timer()
    try:
        items = fetch(gauge)
    except (OSError, ValueError) as error:
        return timer() - started, [], str(error) or type(error).__name__
    return timer() - started, items, None


def run_probe(now, fetch=recent_levels, timer=perf_counter, report=print,
              workers=DEFAULT_WORKERS):
    hour_end = now.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    hour_start = hour_end - HOUR
    report(f"UTC reference hour {hour_start.isoformat()} to {hour_end.isoformat()} (end excluded)")
    report(f"{READINGS} readings requested per gauge, {TIMEOUT_SECONDS}s timeout, "
           f"{workers} worker(s)")
    read_gauge = partial(timed_request, fetch=fetch, timer=timer)
    started = timer()
    if workers == 1:
        results = list(map(read_gauge, GAUGES))
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(read_gauge, GAUGES))
    total_elapsed = timer() - started
    latencies = []
    covered = 0
    failed = 0
    for gauge, (elapsed, items, error) in zip(GAUGES, results):
        latencies.append(elapsed)
        if error is not None:
            failed += 1
            report(f"{gauge}  {elapsed:7.3f}s  ERROR {error}")
            continue
        times = list(reading_times(items))
        in_hour = [stamp for stamp in times if hour_start <= stamp < hour_end]
        has_coverage = len(in_hour) >= MIN_READINGS_HOUR
        covered += has_coverage
        latest = max(in_hour).isoformat() if in_hour else "none"
        status = "covered" if has_coverage else "insufficient"
        report(f"{gauge}  {elapsed:7.3f}s  {len(times)}/{len(items)} usable  "
               f"{len(in_hour)} in hour ({status}), latest in hour {latest}")

    report(f"Coverage {covered}/{len(GAUGES)} (minimum {MIN_READINGS_HOUR} in hour), "
           f"{failed} failed, {len(GAUGES) - covered - failed} insufficient")
    report(f"Request latency min/median/max {min(latencies):.3f}/"
           f"{median(latencies):.3f}/{max(latencies):.3f}s (includes failed attempts), "
           f"elapsed {total_elapsed:.3f}s")
    return int(covered != len(GAUGES))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sequential", action="store_true", help="use one worker instead of five")
    args = parser.parse_args()
    return run_probe(datetime.now(timezone.utc), workers=1 if args.sequential else DEFAULT_WORKERS)


if __name__ == "__main__":
    raise SystemExit(main())
