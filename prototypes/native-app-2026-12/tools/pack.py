"""Copy the prototype into one folder that needs nothing else: python tools/pack.py <folder> [folder of satellite images]

The app in this repository reads the site's own photos. A packed copy carries the ones it uses, and joins the 142 place files
and the map's river cells into a few files, because a host may limit how many files one page has."""

import json
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP, PHOTOS = ROOT / "app", ROOT.parents[1] / "guides/photos"
out, sat = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
out.mkdir(parents=True)
for f in APP.iterdir():
    if f.is_file() and f.name != "config.js":
        shutil.copy(f, out)
shutil.copytree(APP / "fonts", out / "fonts")
(out / "data").mkdir()
(out / "map").mkdir()
(out / "p").mkdir()
for n in ("index", "hours", "find"):
    shutil.copy(APP / f"data/{n}.json", out / "data")
places = {p.stem: json.loads(p.read_text()) for p in sorted((APP / "data/place").glob("*.json"))}
for f in APP.glob("map/*.webp"):
    shutil.copy(f, out / "map")
cells = {f.name: json.loads(f.read_text()) for f in sorted((APP / "map").glob("*.json"))}
(out / "map/all.json").write_text(json.dumps(cells, separators=(",", ":"), ensure_ascii=False))
# One photo a place, numbered, and one satellite image a lake: short names, few files.
photos = json.loads(re.sub(r"^const PHOTOS = |;\s*$", "", (APP / "photos.js").read_text()))
short = {}
for k, (pid, x) in enumerate(sorted(photos.items())):
    src = PHOTOS / x["lg"]
    name = f"{k}{src.suffix}"
    shutil.copy(src, out / "p" / name)
    short[pid] = {"lg": name, "sm": name}
(out / "photos.js").write_text("const PHOTOS = " + json.dumps(short, separators=(",", ":")) + ";\n")
if sat:
    (out / "s").mkdir()
    seen = {}
    for p in places.values():
        v = p.get("satview")
        src = v and sat / pathlib.Path(v["img"]).name
        if src and src.exists():
            if src.name not in seen:
                seen[src.name] = f"s/{len(seen)}.webp"
                shutil.copy(src, out / seen[src.name])
            v["img"] = seen[src.name]
(out / "data/places.json").write_text(json.dumps(places, separators=(",", ":"), ensure_ascii=False))
(out / "config.js").write_text("""// A packed copy: joined files, and its own photos.
const CONFIG = { data: 'data/', map: 'map/', photos: 'p/', sat: '', joined: true };
""")
if "--with-private" in sys.argv:  # for a copy only its owner can open
    shutil.copytree(APP / "private", out / "private", ignore=shutil.ignore_patterns(".gitignore"))
files = [f for f in out.rglob("*") if f.is_file()]
print(len(files), "files", round(sum(f.stat().st_size for f in files) / 1e6, 1), "MB")
