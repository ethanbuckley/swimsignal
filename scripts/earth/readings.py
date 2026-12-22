"""Every river level and rain gauge the Environment Agency lists in the three regions, since the start of the earliest
replay, kept one file a gauge so a second run asks for nothing twice.

    python scripts/earth/readings.py <cache folder>

One request a gauge, a few a second: about 300 in all. It fills an empty folder; after that recent.py keeps it up to date
in about seven requests. This is a hand-run read for a prototype. A site build must not do it
(docs/SWIMSIGNAL-EARTH-2026-12.md, "What each layer needs"): the Agency's limit was met at about 340 files on 21 December."""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from regions import REGIONS, inside

API = "https://environment.data.gov.uk/flood-monitoring"
HYDROLOGY = "https://environment.data.gov.uk/hydrology"
SINCE = "2026-12-14T20:00:00Z"   # the start of the earliest replay
http = httpx.Client(timeout=45, follow_redirects=True, transport=httpx.HTTPTransport(retries=2))


def ask(url: str, **params) -> dict:
    for wait in (0, 5, 20, 60):
        time.sleep(wait)
        try:
            r = http.get(url, params=params)
        except httpx.TimeoutException:
            continue
        if r.status_code != 429:
            r.raise_for_status()
            return r.json()
    raise RuntimeError(f"the Agency did not answer {url}")


def main(folder: Path, since: str = SINCE) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    jobs = []
    for key, reg in REGIONS.items():
        b = reg["box"]
        lat, lon = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        for kind in ("level", "rainfall"):
            got = ask(f"{API}/id/stations", parameter=kind, lat=lat, long=lon, dist=50, _view="full")["items"]
            keep = []
            for s in got:
                if not isinstance(s.get("lat"), float) or not inside(b, s["lat"], s["long"]):
                    continue
                ms = s["measures"] if isinstance(s["measures"], list) else [s["measures"]]
                ms = [m for m in ms if m.get("parameter") == kind and (kind == "rainfall" or m.get("qualifier") == "Stage")]
                # Many gauges list two level measures ("m" and "mASD", the same datum) and one of them is silent. Heights above
                # sea level ("mAOD") come last: the typical range is not in them.
                ms.sort(key=lambda m: ("mAOD" in m["@id"], "mASD" not in m["@id"], m["@id"]))
                scale = s.get("stageScale") if isinstance(s.get("stageScale"), dict) else {}
                if not ms or (kind == "level" and (not s.get("riverName") or scale.get("typicalRangeHigh") is None)):
                    continue
                keep.append({"id": s["stationReference"], "name": s.get("label"), "river": s.get("riverName"), "lat": s["lat"], "lon": s["long"],
                             "low": scale.get("typicalRangeLow"), "high": scale.get("typicalRangeHigh"), "measures": [m["@id"].rsplit("/", 1)[1] for m in ms][:2]})
            (folder / f"{key}-{kind}.json").write_text(json.dumps(keep))
            jobs += [m["measures"] for m in keep]
        temps = [s for s in ask(f"{HYDROLOGY}/id/stations", observedProperty="temperature", lat=lat, long=lon, dist=50)["items"]
                 if inside(b, s.get("lat"), s.get("long")) and any(x.get("label") == "Active" for x in s.get("status", []))]
        (folder / f"{key}-temperature.json").write_text(json.dumps(temps))
        for s in temps:
            for m in s["measures"]:
                if m.get("parameter", "").lower() == "temperature" and m.get("period") == 900:
                    jobs.append(["T:" + m["@id"].rsplit("/", 1)[1]])

    def one(measure: str) -> bool:
        """Keeps a measure's readings; whether it had any."""
        out = folder / (measure.replace(":", "_").replace("/", "_") + ".csv.json")
        if out.exists():
            return len(json.loads(out.read_text())) > 0
        time.sleep(1)
        if measure.startswith("T:"):
            items = ask(f"{HYDROLOGY}/id/measures/{measure[2:]}/readings", **{"min-date": since[:10], "_limit": 2000})["items"]
            out.write_text(json.dumps([[i["dateTime"], i.get("value"), i.get("quality")] for i in items]))
        else:
            items = ask(f"{API}/id/measures/{measure}/readings", since=since, _sorted="", _limit=2000)["items"]
            out.write_text(json.dumps([[i["dateTime"], i["value"]] for i in items]))
        return len(items) > 0

    jobs = [list(t) for t in dict.fromkeys(map(tuple, jobs))]
    print(len(jobs), "gauges")
    failed = []

    def tried(measures: list[str]) -> None:
        for measure in measures:   # the second only where the first is silent
            try:
                if one(measure):
                    return
            except (RuntimeError, httpx.HTTPError) as e:
                failed.append(measure)   # no file: the map draws the gauge as not read, never as calm
                print("not read:", measure, e)

    with ThreadPoolExecutor(5) as pool:
        list(pool.map(tried, jobs))
    print(len(failed), "not read")
    print("read at", time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--since", default=SINCE, help="the first time wanted, e.g. 2026-12-20T10:00:00Z")
    a = ap.parse_args()
    main(a.folder, a.since)
