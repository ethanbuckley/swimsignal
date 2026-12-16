#!/usr/bin/env python3
"""Cut the single OpenStreetMap basemap (stage2/tiles/uk-osm.pmtiles, from fetch_basemap.sh) into
stage2/tiles/region/:

  light.pmtiles      zooms 0 to 8 for the whole map (about 8.5 MB): the map's first view, and the land and water
                     under any region whose detail has not arrived yet;
  Z-X-Y.pmtiles      zooms 9 to 12 for one square of the zoom-7 tile grid, or of the zoom-8 grid where a zoom-7
                     square would be over LIMIT bytes (London, the Midlands, the North West);
  index.json         "Z/X/Y": bytes, for each regional file, read by map.js to pick a tile's file.

Each zoom-9-to-12 tile lies inside exactly one square, so no tile is needed from two files. A square's box is
shrunk by a millionth of a degree so the cut does not pick up the neighbouring squares' edge tiles.

Needs the pmtiles tool (go-pmtiles). Usage: python3 tools/split_basemap.py [SOURCE] [LIMIT_MB]
"""
import json
import math
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TILES = os.path.join(HERE, '..', 'stage2', 'tiles')
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(TILES, 'uk-osm.pmtiles')
LIMIT = float(sys.argv[2]) * 1e6 if len(sys.argv) > 2 else 20e6
OUT = os.path.join(TILES, 'region')
BBOX = (-10.7, 49.8, 1.9, 60.95)   # as fetch_basemap.sh
PM = os.environ.get('PMTILES') or shutil.which('pmtiles') or shutil.which('go-pmtiles') or 'go-pmtiles'


def bounds(z, x, y):
    n = 2 ** z
    lon = lambda v: v / n * 360 - 180
    lat = lambda v: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * v / n))))
    return lon(x), lat(y + 1), lon(x + 1), lat(y)


def tile_range(z):
    n = 2 ** z
    tx = lambda lon: int((lon + 180) / 360 * n)
    ty = lambda la: int((1 - math.log(math.tan(math.radians(la)) + 1 / math.cos(math.radians(la))) / math.pi) / 2 * n)
    return range(tx(BBOX[0]), tx(BBOX[2]) + 1), range(ty(BBOX[3]), ty(BBOX[1]) + 1)


def extract(out, *args):
    subprocess.run([PM, 'extract', '-q', SRC, out, *args], check=True)
    return os.path.getsize(out)


def cut(z, x, y):
    w, s, e, n = bounds(z, x, y)
    d = 1e-6
    return extract(os.path.join(OUT, f'{z}-{x}-{y}.pmtiles'), f'--bbox={w + d},{s + d},{e - d},{n - d}', '--minzoom=9')


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    light = extract(os.path.join(OUT, 'light.pmtiles'), '--maxzoom=8')
    index = {}
    xs, ys = tile_range(7)
    for x in xs:
        for y in ys:
            size = cut(7, x, y)
            if size <= LIMIT:
                index[f'7/{x}/{y}'] = size
                continue
            os.remove(os.path.join(OUT, f'7-{x}-{y}.pmtiles'))
            for dx in (0, 1):
                for dy in (0, 1):
                    index[f'8/{2 * x + dx}/{2 * y + dy}'] = cut(8, 2 * x + dx, 2 * y + dy)
    with open(os.path.join(OUT, 'index.json'), 'w') as f:
        json.dump(index, f, sort_keys=True, separators=(',', ':'))
    sizes = sorted(index.values())
    print(f'light.pmtiles {light / 1e6:.1f} MB; {len(index)} regional files, largest {sizes[-1] / 1e6:.1f} MB, '
          f'median {sizes[len(sizes) // 2] / 1e6:.1f} MB, total {sum(sizes) / 1e6:.0f} MB')


if __name__ == '__main__':
    main()
