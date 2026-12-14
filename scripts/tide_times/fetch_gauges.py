"""TIDE-TIMES: the gauges' readings for the twelve 15-day blocks (docs/TIDE-TIMES-2026-12.md). Writes, reads nothing.

    uv run python scripts/tide_times/fetch_gauges.py --out "$HOME/dipcast-scratch/tide-times/gauges" \
        --meta "$HOME/dipcast-scratch/tide-times/meta"

England, Wales, Scotland and Northern Ireland: the Environment Agency's daily archive file for each day
(flood-monitoring/archive/readings-<date>.csv, about 59 MB), one at a time, oldest first because the archive drops its
oldest day every day. Only the lines of the listed measures are written (each scored site's measure, then the
measures of the stations listed at the same place, for the statement's fallback). Ireland: ERDDAP, one request a
station a block. Values are copied as they come; nothing here looks at them.
"""

from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GAUGES = REPO / "docs" / "tide-times" / "gauges.csv"
ARCHIVE = "https://environment.data.gov.uk/flood-monitoring/archive/readings-{}.csv"
ERDDAP = "https://erddap.marine.ie/erddap/tabledap/IrishNationalTideGaugeNetwork.csv"
UNITS = ["mAOD", "m", "mACD", "mASD", "mm"]


def blocks() -> list[tuple[date, date]]:
    """(first day, last day) of each block: the 5th to the 19th of each month, December 2025 to November 2026."""
    out = []
    for k in range(12):
        y, m = 2025 + (11 + k) // 12, (11 + k) % 12 + 1
        out.append((date(y, m, 5), date(y, m, 19)))
    return out


def gap_blocks() -> list[tuple[date, date]]:
    """tide-v2's unseen days: (first day, last day) of each gap between the blocks, the 20th of a month to the 4th of
    the next, December 2025 to November 2026. No reading on these days was downloaded for tide-v1."""
    out = []
    for k in range(12):
        y, m = 2025 + (11 + k) // 12, (11 + k) % 12 + 1
        y1, m1 = (y + 1, 1) if m == 12 else (y, m + 1)
        out.append((date(y, m, 20), date(y1, m1, 4)))
    return out


def days(which=blocks) -> list[date]:
    return [a + timedelta(d) for a, b in which() for d in range((b - a).days + 1)]


def best_measures(meta: Path) -> dict[str, str]:
    """Each station's measure by stations.py's rules 1 and 2."""
    best: dict[str, tuple] = {}
    for m in json.loads((meta / "measures.json").read_text())["items"]:
        mid = m["@id"].rsplit("/", 1)[-1]
        if m.get("unitName") not in UNITS or m.get("period") != 900 or "DIFF" in mid:
            continue
        key = (0 if m.get("valueType") == "instantaneous" else 1, UNITS.index(m["unitName"]), mid)
        if m["stationReference"] not in best or key < best[m["stationReference"]]:
            best[m["stationReference"]] = key
    return {r: k[2] for r, k in best.items()}


def get(url: str, tries: int = 3):
    for k in range(tries):
        try:
            return urllib.request.urlopen(url, timeout=300)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
        except (urllib.error.URLError, TimeoutError) as e:
            err = e
        time.sleep(10 * (k + 1))
    raise SystemExit(f"{url}: {err}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--meta", type=Path, required=True)
    ap.add_argument("--gaps", action="store_true", help="tide-v2: the gap days (gap_blocks) instead of the blocks")
    a = ap.parse_args()
    which = gap_blocks if a.gaps else blocks
    sites = [r for r in csv.DictReader(open(GAUGES)) if r["scored"] == "1"]
    best = best_measures(a.meta)
    want = set()
    for s in sites:
        if s["network"] != "ie":
            want.add(s["measure"])
            want |= {best[r] for r in s["same_place"].split() if r in best}
    (a.out / "ea").mkdir(parents=True, exist_ok=True)
    (a.out / "ie").mkdir(parents=True, exist_ok=True)
    log = {"measures": sorted(want), "missing_days": [], "ea_bytes": 0}
    for d in days(which):
        f = a.out / "ea" / f"{d}.csv"
        if f.exists():
            continue
        r = get(ARCHIVE.format(d))
        if r is None:
            log["missing_days"].append(str(d))
            print(f"{d}: not in the archive", flush=True)
            continue
        kept, col = [], None
        for raw in r:
            log["ea_bytes"] += len(raw)
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if col is None:
                col = line.split(",").index("measure")
                kept.append(line)
                continue
            if "tidal_level" in line and line.split(",")[col].rsplit("/", 1)[-1] in want:
                kept.append(line)
        tmp = f.with_suffix(".part")
        tmp.write_text("\n".join(kept) + "\n")
        tmp.rename(f)
        print(f"{d}: {len(kept) - 1} lines", flush=True)
    for s in sites:
        if s["network"] != "ie":
            continue
        slug = "".join(c if c.isalnum() else "_" for c in s["station"])
        for k, (b0, b1) in enumerate(which(), 1):
            f = a.out / "ie" / f"{slug}_{k:02d}.csv"
            if f.exists():
                continue
            q = (f"?time,station_id,Water_Level_OD_Malin,QC_Flag&station_id=\"{s['station']}\""
                 f"&time>={b0}T00:00:00Z&time<{b1 + timedelta(1)}T00:00:00Z")
            r = get(ERDDAP + urllib.parse.quote(q, safe="?&=,:"))
            f.write_bytes(r.read() if r is not None else b"")
            time.sleep(1)
        print(f"{s['station']}: 12 blocks", flush=True)
    (a.out / "fetch_log.json").write_text(json.dumps(log, indent=1) + "\n")
    print(json.dumps({k: v for k, v in log.items() if k != "measures"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
