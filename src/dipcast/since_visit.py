"""data/since-visit.json: what happened upstream of each listed place in the last two weeks, and its rain gauge's days.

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


def gauges(results: list[dict]) -> dict[str, dict]:
    """{id: {n, away, d: {date: mm}, part}} from the rain gauge line each place already carries (place_gauges.py).
    `part` names the day whose total runs only to the latest reading. No line for a gauge with no recent reading."""
    out = {}
    for r in results:
        m = ((r.get("rain_timeline") or {}).get("measured")) or {}
        if m.get("state") != "ok" or not m.get("days"):
            continue
        out[str(r.get("id"))] = {"n": m.get("gauge") or "", "away": m.get("away") or "",
                                 "d": {x["date"]: x["mm"] for x in m["days"]},
                                 "part": next((x["date"] for x in m["days"] if x.get("to")), "")}
    return out


def build(history: pd.DataFrame, latest: pd.DataFrame, poll_log: pd.DataFrame, upstream: dict[str, list[dict]],
          now: pd.Timestamp, results: list[dict] | None = None) -> dict:
    """{from, to, spills: [[[start, end, exact], ...], ...], places: {id: {o: [index into spills], h: [[from, to]],
    s: [start], g: rain gauge days}}}. Times are whole minutes since 1970. `spills` holds spills that have stopped. `s`
    holds the start of each one still running upstream of the place, one an overflow. `exact` 0 means the feed did not
    give the end, and `end` is the last poll that saw the spill."""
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
    running: dict[str, int] = {}
    for oid in sorted(wanted):
        row = current.get(oid)
        if row is None:
            continue
        found = []
        for s in replay.spill_intervals(by_site.get(oid) or [], row, now, replay._gap_spans(coverage.get(row.get("company")))):
            end = s["end"] if s["end_known"] else s.get("end_after")
            if s["running"]:
                running[oid] = _minutes(s["start"])
                continue
            if end is None or end <= start:
                continue
            found.append([_minutes(s["start"]), _minutes(end), int(s["end_known"])])
        if found:
            index[oid] = len(spills)
            spills.append(found)
    places = {}
    rain = gauges(results or [])
    for sid, ids in near.items():
        companies = {current[o].get("company") for o in ids if o in current}
        lost = sorted({(_minutes(a), _minutes(b)) for c in companies for a, b in holes.get(c, [])})
        row = {"o": [index[o] for o in ids if o in index], "h": [list(x) for x in lost]}
        if begun := sorted(running[o] for o in ids if o in running):
            row["s"] = begun
        if sid in rain:
            row["g"] = rain[sid]
        if row["o"] or row["h"] or "s" in row or "g" in row:
            places[sid] = row
    return {"from": _minutes(start), "to": _minutes(now), "spills": spills, "places": places}


def write(path: Path, upstream: dict[str, list[dict]], now: pd.Timestamp, history: Path, latest: Path,
          poll_log: Path, results: list[dict] | None = None) -> int:
    """Write the file and return the number of spills in it. Without all three state files, write nothing."""
    if not (history.is_file() and latest.is_file() and poll_log.is_file()):
        return 0
    out = build(pd.read_parquet(history), pd.read_parquet(latest), pd.read_parquet(poll_log), upstream, now, results)
    path.write_text(json.dumps(out, separators=(",", ":")))
    return sum(len(x) for x in out["spills"])
