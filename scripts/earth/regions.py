"""The three demonstration regions of SwimSignal Earth: a box in degrees (south, west, north, east), the place it opens
on, and the storm it can replay. A replay window is 48 hours, the same ones the upstream explorer's saved places use."""

REGIONS = {
    "lakes": {
        "name": "Lake District", "box": (54.20, -3.50, 54.74, -2.70), "home": (54.46, -3.03, 11),
        "place": "osm-windermere-waterhead", "replay": ("2026-12-18T19:00Z", "2026-12-20T19:00Z")},
    "wharfe": {
        "name": "River Wharfe", "box": (53.85, -2.32, 54.27, -1.25), "home": (54.02, -1.85, 11),
        "place": "wharfe-burnsall", "replay": ("2026-12-14T21:00Z", "2026-12-16T21:00Z")},
    "avon": {
        "name": "River Avon", "box": (51.12, -2.68, 51.64, -1.86), "home": (51.37, -2.28, 11),
        "place": "avon-warleigh-weir", "replay": ("2026-12-18T06:00Z", "2026-12-20T06:00Z")},
}


def inside(box, lat, lon) -> bool:
    return lat is not None and lon is not None and box[0] <= lat <= box[2] and box[1] <= lon <= box[3]
