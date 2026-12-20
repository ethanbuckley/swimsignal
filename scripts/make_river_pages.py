"""Write river pages (src/dipcast/river_pages.py) from a live build's files, outside the site build: for a preview.

    node src/dipcast/river_page_levels.cjs spots-lite.json 2026-12-14 > levels.json
    DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch>/state PYTHONPATH=src python scripts/make_river_pages.py \\
        --overflows overflows.geojson --levels levels.json --generated 2026-12-14T08:11:52Z \\
        --history live_history.parquet --latest live_latest.parquet --poll-log poll_log.parquet \\
        --sitemap sitemap.xml --anypoint <live site folder> --out <dir>

The site build writes the same pages itself (build_site.write_river_pages). Here the river network and the overflow
table (each overflow's link and place along it) are read from DIPCAST_ROOT; the live state of each overflow is the live
build's overflows.geojson; every spill in the window comes from the poll history of the same build (the state
release's live_history.parquet, live_latest.parquet and poll_log.parquet); the listed places' levels are levels.js's,
worked out by river_page_levels.cjs; the forecast along each river is anypoint.js's, from the build's data/anypoint/
(--anypoint, the folder above data/). Without --history only each overflow's latest event is drawn. Nothing is fetched
and nothing under DIPCAST_ROOT is written. Give river names to write only those rivers.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

from dipcast import river_pages as rp
from dipcast.network.rivers import RiverNetwork
from dipcast.overflows import load_overflows
from dipcast.scotland_trial import england_only

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site  # noqa: E402  (the shared header, share tags and phone bar)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("rivers", nargs="*", help="only these rivers' places (default: every river)")
    ap.add_argument("--overflows", type=Path, required=True)
    ap.add_argument("--levels", type=Path, required=True)
    ap.add_argument("--generated", required=True, help="the live build's time, which the page calls now")
    ap.add_argument("--sitemap", type=Path, help="the live sitemap, to link overflows that have a page")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--history", type=Path, help="the build's live_history.parquet: every spill in the window")
    ap.add_argument("--latest", type=Path, help="the build's live_latest.parquet (each overflow's current poll)")
    ap.add_argument("--poll-log", type=Path, help="the build's poll_log.parquet (when each feed was read)")
    ap.add_argument("--root", default="https://swimsignal.co.uk/", help="the site's address, for the share tags")
    ap.add_argument("--anypoint", type=Path, help="a live build's site folder holding data/anypoint/: the forecast along each river")
    ap.add_argument("--site", type=Path, help="a live build's site folder holding data/spots.json and data/levels/: the passport")
    ap.add_argument("--min-overflows", type=int, default=rp.MIN_OVERFLOWS, help="a river with no listed place needs this many")
    a = ap.parse_args(argv)

    now = pd.Timestamp(a.generated).tz_convert("UTC")
    net = RiverNetwork.load()
    live = rp.live_table(json.loads(a.overflows.read_text()))
    table = rp.with_live(england_only(load_overflows(net)), live)
    levels = json.loads(a.levels.read_text())
    if a.rivers:   # only these rivers: their places, and no river from overflows alone
        levels = {k: v for k, v in levels.items() if v.get("river") in set(a.rivers)}
        a.min_overflows = 10**9
    pages = set(re.findall(r"/overflow/([^/<]+)/", a.sitemap.read_text())) if a.sitemap else set()
    spills = None
    if a.history:
        if not (a.latest and a.poll_log):
            ap.error("--history needs --latest and --poll-log from the same build")
        spills = rp.Spills.read(a.history, a.latest, a.poll_log, set(table["site_id"]), now)
    foot = re.search(r'<footer class="site-foot">.*?</footer>', (Path(rp.__file__).parent / "site" / "water.html").read_text(), re.S).group(0)
    rows = rp.build_pages(a.out, net, table, levels, now, pages, foot,
                          wrap=lambda html, path: build_site.with_share_meta(html, path, a.root),
                          spills=spills, anypoint=a.anypoint, root=a.root, min_overflows=a.min_overflows,
                          say=lambda s: print(s, file=sys.stderr),
                          passport=rp.river_passport.Inputs.read(a.site) if a.site else None)
    (a.out / rp.FOLDER / "summary.json").write_text(json.dumps(rows, indent=1, default=str))
    (a.out / rp.FOLDER / "index.json").write_text(json.dumps(rp.index(rows), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
