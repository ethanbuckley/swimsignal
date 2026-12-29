"""data/since-visit.json: the overflows upstream of each listed place that spilled and stopped in the last two weeks.

Home compares what a browser saw at its last look with what it shows now (returning.js). Those are two moments, so a
spill that began and ended between them is in neither. This file is the record between them. It is the same file for
everyone, so fetching it does not say which places someone has saved, and it is written from the poll history the
build already holds, so it asks no provider for anything. docs/RETURNING-2026-12.md, "What came and went"."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from dipcast import replay

DAYS = 14
NEAR = 0.1                           # an overflow counted for a place: at least this weight in its forecast
HOLE = pd.Timedelta(hours=12)        # a company's feed unread for this long is a hole in the record


def _minutes(t) -> int:
    return int(pd.Timestamp(t).timestamp() // 60)


def build(history: pd.DataFrame, latest: pd.DataFrame, poll_log: pd.DataFrame, upstream: dict[str, list[dict]],
          now: pd.Timestamp) -> dict:
    """{from, to, spills: [[[start, end, exact], ...], ...], places: {id: {o: [index into spills], h: [[from, to]]}}}.
    Times are whole minutes since 1970. Only spills that have stopped: one still running is in the page's own live count.
    `exact` 0 means the feed did not give the end, and `end` is the last poll that saw the spill."""
    start = now - pd.Timedelta(days=DAYS)
    near = {sid: sorted({str(o["site_id"]) for o in rows if (o.get("weight") or 0) >= NEAR})
            for sid, rows in upstream.items()}
    wanted = {o for ids in near.values() for o in ids}
    current = {str(r["site_id"]): r for r in latest.to_dict("records")}
    history = history[pd.to_datetime(history["fetched_at"], utc=True) <= now]
    by_site = replay.group_history(history, wanted)
    answered = poll_log[(poll_log["n_rows"].fillna(0) > 0) & (poll_log["fetched_at"] <= now)]
    holes = {}
    for company, rows in answered.groupby("company"):
        polls = [start, *sorted(t for t in rows["fetched_at"].unique() if t > start), now]
        holes[company] = [(a, b) for a, b in zip(polls, polls[1:]) if b - a >= HOLE]
    coverage = replay.poll_coverage(poll_log, set(latest["company"].dropna()), start, now)
    spills: list[list[list[int]]] = []
    index: dict[str, int] = {}
    for oid in sorted(wanted):
        row = current.get(oid)
        if row is None:
            continue
        found = []
        for s in replay.spill_intervals(by_site.get(oid) or [], row, now, replay._gap_spans(coverage.get(row.get("company")))):
            end = s["end"] if s["end_known"] else s.get("end_after")
            if s["running"] or end is None or end <= start:
                continue
            found.append([_minutes(s["start"]), _minutes(end), int(s["end_known"])])
        if found:
            index[oid] = len(spills)
            spills.append(found)
    places = {}
    for sid, ids in near.items():
        companies = {current[o].get("company") for o in ids if o in current}
        lost = sorted({(_minutes(a), _minutes(b)) for c in companies for a, b in holes.get(c, [])})
        row = {"o": [index[o] for o in ids if o in index], "h": [list(x) for x in lost]}
        if row["o"] or row["h"]:
            places[sid] = row
    return {"from": _minutes(start), "to": _minutes(now), "spills": spills, "places": places}


def write(path: Path, upstream: dict[str, list[dict]], now: pd.Timestamp, history: Path, latest: Path,
          poll_log: Path) -> int:
    """Write the file and return the number of spills in it. Without all three state files, write nothing."""
    if not (history.is_file() and latest.is_file() and poll_log.is_file()):
        return 0
    out = build(pd.read_parquet(history), pd.read_parquet(latest), pd.read_parquet(poll_log), upstream, now)
    path.write_text(json.dumps(out, separators=(",", ":")))
    return sum(len(x) for x in out["spills"])
