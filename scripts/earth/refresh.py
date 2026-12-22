"""Make the prototype's data again, for the last whole hour, in one command.

    python scripts/earth/refresh.py <work folder> [--out prototypes/swimsignal-earth-2026-12/data]

It reads the site's own published files, the poll record's public copy, the Agency's new readings and the public weather
files, packs the three regions, and checks each (check.py). If any fails, nothing is replaced. The storm replays are stored
records and are taken over as they are. The first run on an empty folder asks the Agency for each gauge; later ones do not.

Run by hand. No build or timer runs this. It changes files in this folder only and publishes nothing."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
from check import problems
from regions import REGIONS

HERE = Path(__file__).resolve().parent
STATE = "https://github.com/ethanbuckley/swimsignal/releases/download/state/"
OUT = HERE.parents[1] / "prototypes" / "swimsignal-earth-2026-12" / "data"


def run(script: str, *args) -> None:
    t = time.monotonic()
    subprocess.run([sys.executable, str(HERE / script), *map(str, args)], check=True)
    print(f"  {script}: {time.monotonic() - t:.0f} s", flush=True)


def main(work: Path, out: Path) -> int:
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    hour = now.strftime("%Y-%m-%dT%H:%MZ")
    for d in ("state", "live", "ea", "field", "new"):
        (work / d).mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120, follow_redirects=True, transport=httpx.HTTPTransport(retries=2)) as http:
        for f in ("live_history", "live_latest", "poll_log"):
            r = http.get(f"{STATE}{f}.parquet")
            r.raise_for_status()
            (work / "state" / f"{f}.parquet").write_bytes(r.content)
    run("live_files.py", work / "live")
    if not (work / "ea" / "lakes-level.json").exists():
        run("readings.py", work / "ea", "--since", (now - timedelta(hours=50)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    run("recent.py", work / "ea")
    run("field.py", work / "field", hour)
    run("pack.py", "--live", work / "live", "--state", work / "state", "--ea", work / "ea", "--field", work / "field", "--now", hour, "--out", work / "new", "--old", out)
    new = {k: (work / "new" / f"{k}.json").read_text() for k in REGIONS}
    bad = [f"{k}: {p}" for k, text in new.items() for p in problems(json.loads(text), json.loads((out / f"{k}.json").read_text()))]
    if bad:
        print("NOT REPLACED. The last reading stays.\n  " + "\n  ".join(bad))
        return 1
    for k, text in new.items():
        (out / f"{k}.json").write_text(text)
    print("replaced, reading of", hour)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    raise SystemExit(main(a.work, a.out))
