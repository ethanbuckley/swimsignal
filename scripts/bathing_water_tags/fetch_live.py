"""Fetch the live site's spots.json and data/upstream/<spot id>.json for every listed spot that is an EA bathing water
(id "bw-..."), for tags.py. About 40 requests to swimsignal.co.uk, one at a time. A spot with no upstream file (the site
answers with its "Page not found" page) is noted in missing.txt and gets no file here.

    python scripts/bathing_water_tags/fetch_live.py --out <empty folder>
"""
import argparse
import time
from pathlib import Path

import httpx

SITE = "https://swimsignal.co.uk"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--also", nargs="*", default=[], help="other spot ids to fetch (e.g. avon-warleigh-weir)")
    a = ap.parse_args()
    (a.out / "upstream").mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=30, follow_redirects=True) as c:
        r = c.get(f"{SITE}/data/spots.json")
        r.raise_for_status()
        (a.out / "spots.json").write_bytes(r.content)
        ids = [s["id"] for s in r.json()["spots"] if s["id"].startswith("bw-")] + list(a.also)
        missing = []
        for sid in ids:
            u = c.get(f"{SITE}/data/upstream/{sid}.json")
            if u.status_code == 200 and u.content.lstrip()[:1] == b"{":
                (a.out / "upstream" / f"{sid}.json").write_bytes(u.content)
            else:
                missing.append(f"{sid} {u.status_code}")
            time.sleep(0.3)
    (a.out / "missing.txt").write_text("\n".join(missing) + "\n")
    print(f"{len(ids)} spots, {len(ids) - len(missing)} upstream files, {len(missing)} without")


if __name__ == "__main__":
    main()
