"""Gather what the iPhone project bundles: python ios/prepare.py  (run after feed/build-feed.cjs)

Writes ios/Resources and ios/WidgetResources, which are not committed: the feed, one photo a place, the dark map and Figtree."""

import json
import pathlib
import re
import shutil

IOS = pathlib.Path(__file__).resolve().parent
APP, PHOTOS = IOS.parent / "app", IOS.parents[2] / "guides/photos"
photos = json.loads(re.sub(r"^const PHOTOS = |;\s*$", "", (APP / "photos.js").read_text()))
places = [p.stem for p in (APP / "data/place").glob("*.json")]
WIDGET = ["wharfe-burnsall", "bw-ukd1203-45650", "grasmere"]


def gather(name, ids, land):
    out = IOS / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    for n in ("index", "hours"):
        shutil.copy(APP / f"data/{n}.json", out)
    for i in ids:
        shutil.copy(APP / f"data/place/{i}.json", out)
        if i in photos:
            src = PHOTOS / photos[i]["lg"]
            shutil.copy(src, out / f"photo-{i}{src.suffix}")
    if land:
        for f in [APP / "map/map.json", APP / "map/water.json", *(APP / "map").glob("dark-*.webp")]:
            shutil.copy(f, out)
    for f in (IOS / "Fonts").glob("*.ttf"):
        shutil.copy(f, out)
    print(name, len(list(out.iterdir())), "files")


gather("Resources", places, True)
gather("WidgetResources", WIDGET, False)
