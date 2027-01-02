"""Windermere's measured water temperature: the Environment Agency sensor at Newby Bridge, where the lake flows out.

A river sensor is not a lake's water, so lakes get no reading as a rule. This one was checked: its daily average against
UK Centre for Ecology & Hydrology samples from each basin on the same day, April 2017 to November 2023. The page says how
close it came. docs/DESIGN.md, "Windermere's reading". An observation beside the forecast: never an input to it or to
the water temperature estimate."""

from __future__ import annotations

STATION = "E08160A"   # River Leven at Newby Bridge
WHERE = "at Newby Bridge, where the lake flows out"
NORTH = {"of": "north of the lake", "within_c": 1.5, "days": 118}   # 1.45 on 9 days in 10; mean difference +0.25
SOUTH = {"of": "south of the lake", "within_c": 1.2, "days": 123}   # 1.19 on 9 days in 10; mean difference +0.34
PLACES = {
    "bw-ukd1203-45625": SOUTH,         # Lakeside YMCA
    "bw-ukd1203-45700": SOUTH,         # Fellfoot
    "windermere-beech-hill": SOUTH,
    "bw-ukd1203-45650": NORTH,         # Millerground Landing
    "bw-ukd1203-45675": NORTH,         # Rayrigg Meadow
    "osm-windermere-waterhead": NORTH,
}


def attach(results: list[dict], sensors) -> int:
    """Give each Windermere place the sensor's reading, if the build read it. Returns how many."""
    s = next((s for s in sensors if s.station_id == STATION), None)
    if s is None:
        return 0
    n = 0
    for r in results:
        if r.get("id") in PLACES:
            r["water_temp"] = {"temp_c": s.temp_c, "observed_at": s.observed_at, "age_hours": s.age_hours,
                               "quality": s.quality, "station": s.place, "where": WHERE, "river": s.river,
                               "station_id": s.station_id, "url": s.url, "close": PLACES[r["id"]]}
            n += 1
    return n
