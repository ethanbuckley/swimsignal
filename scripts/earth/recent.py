"""Bring readings.py's folder up to the present in a few requests: every new reading in England, newest first, a page at a
time, until the page reaches what the folder already has. Only the three regions' gauges are kept.

    python scripts/earth/recent.py <cache folder>

The Agency's "all latest readings" answer is one request, but it holds one 15-minute reading a gauge. A build that asks
every 30 minutes would miss half of them, and an hour's rain needs all four. Gauges also send late, some by seven hours, so
each run reads OVERLAP_H back over what it has. The temperature sensors are on another service and are asked one by one."""

from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from readings import API, HYDROLOGY, ask
from regions import REGIONS

PAGE = 10000                              # the most the Agency gives in one answer
OVERLAP_H = {"rainfall": 8, "level": 2}   # how far back over known readings, for gauges that send late
MOST_PAGES = 12                           # a day of rain, or eight hours of levels. A longer absence is left as a gap
KEEP_DAYS = 4
iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")


def merge(old: list, new: list, since: str) -> list:
    """One reading a time, in order, none older than `since`. A corrected reading replaces the one it corrects."""
    got = {r[0]: r for r in [*old, *new]}
    return [got[t] for t in sorted(got) if t >= since]


def pages(kind: str, back_to: str, now: datetime, get=ask) -> tuple[dict[str, list], str, int]:
    """({measure: readings}, how far back they reach, requests made), from now to `back_to` or until MOST_PAGES."""
    out, reached, n, day = {}, iso(now), 0, now.date()
    while n < MOST_PAGES and iso(datetime(day.year, day.month, day.day, tzinfo=UTC) + timedelta(days=1)) > back_to:
        offset = 0
        while n < MOST_PAGES:
            items = get(f"{API}/data/readings", parameter=kind, date=day.isoformat(), _sorted="", _limit=PAGE, _offset=offset)["items"]
            n += 1
            for i in items:
                if isinstance(i.get("value"), int | float) and isinstance(i.get("dateTime"), str):   # a few come as two values or none: not used
                    out.setdefault(i["measure"].rsplit("/", 1)[1], []).append([i["dateTime"], i["value"]])
            times = [i["dateTime"] for i in items if isinstance(i.get("dateTime"), str)]
            if times:
                reached = min(times)
            if len(items) < PAGE * .9 or reached <= back_to:   # a full page can be a few short
                break
            offset += PAGE
        if reached <= back_to:
            break
        day -= timedelta(days=1)
    return out, reached, n


def main(folder: Path) -> None:
    now, asked = datetime.now(UTC), 0
    oldest, mark = iso(now - timedelta(days=KEEP_DAYS)), folder / "kept.json"
    kept = json.loads(mark.read_text()) if mark.exists() else {}
    file = lambda m: folder / (m.replace(":", "_").replace("/", "_") + ".csv.json")
    for kind, back in OVERLAP_H.items():
        ours = {m for key in REGIONS for s in json.loads((folder / f"{key}-{kind}.json").read_text()) for m in s["measures"]}
        had = kept.get(kind) or max((r[-1][0] for m in ours if file(m).exists() and (r := sorted(json.loads(file(m).read_text())))), default=oldest)
        want = iso(datetime.fromisoformat(had) - timedelta(hours=back))
        got, reached, n = pages(kind, want, now)
        asked += n
        for m in ours & got.keys():
            old = json.loads(file(m).read_text()) if file(m).exists() else []
            file(m).write_text(json.dumps(merge(old, got[m], oldest)))
        kept[kind] = max((r[0] for m in ours & got.keys() for r in got[m]), default=had)
        print(f"{kind}: {n} requests, {len(ours & got.keys())} of our measures heard from, back to {reached}" + ("" if reached <= had else f". GAP from {had}"))
    for key in REGIONS:
        for s in json.loads((folder / f"{key}-temperature.json").read_text()):
            for m in s["measures"]:
                if m.get("parameter", "").lower() == "temperature" and m.get("period") == 900:
                    name = m["@id"].rsplit("/", 1)[1]
                    try:
                        items = ask(f"{HYDROLOGY}/id/measures/{name}/readings", **{"min-date": oldest[:10], "_limit": 2000})["items"]
                    except (RuntimeError, httpx.HTTPError) as e:
                        print("not read:", name, e)
                        continue
                    asked += 1
                    time.sleep(.5)
                    file("T:" + name).write_text(json.dumps([[i["dateTime"], i.get("value"), i.get("quality")] for i in items]))
    mark.write_text(json.dumps(kept))
    print(asked, "requests in all")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    main(ap.parse_args().folder)
