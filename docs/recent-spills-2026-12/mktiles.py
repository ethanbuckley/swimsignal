"""Tiles and index for failclosed.cjs, from a scratch overflow table and the live overflows.geojson.
Run from the worktree with scratch DIPCAST_ROOT and DIPCAST_STATE: python mktiles.py <overflows.parquet> <overflows.geojson> <out dir>"""
import json
import pathlib
import sys

import pandas as pd

sys.path.insert(0, "scripts")
import build_site as bs  # noqa: E402
t = pd.read_parquet(sys.argv[1]); geo = json.load(open(sys.argv[2])); out = pathlib.Path(sys.argv[3])
built = pd.Timestamp("2026-12-20T12:10:07Z")
recent = bs.recent_spills(t, built)
bs.write_overflow_tiles(out, geo, None, recent, bs.feed_times(t, built))
print(len(recent.get("recent", [])), recent.get("polled_at"))
