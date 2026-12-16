"""Reproducible replay: re-run logged issues from their stored inputs, and build past issues from timed series.

Two kinds, kept apart from the issued log:

* verify(): re-issue logged snapshots with the registry as it was (each row names its model sha and features sha) and
  compare with what was logged. A replay that differs means the code or registry changed under a stamp that did not:
  that is a defect, reported as such. Nothing is written.
* backfill(): issue past times from series that carry valid_at and available_at (inputs.as_of), as a frozen-model
  backtest would. Its rows are reconstructions, not issues: they go to REPLAY_TABLE, never to the shadow log, as
  issue_history.py keeps reconstructions out of the issued history.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from dipcast.engine import engine, features
from dipcast.engine import models as reg
from dipcast.engine.inputs import Snapshot, as_of

REPLAY_TABLE = "replay_engine_v1"
TOL = 1e-12


def verify(rows: pd.DataFrame, snaps: dict[str, dict], registry: list[reg.ModelSpec] | None = None) -> dict:
    """Re-issue each logged snapshot and compare model by model. Rows whose model or feature pipeline is no longer the
    one that made them are counted as 'not replayable here' (the registry keeps retired versions for this reason)."""
    registry = reg.load() if registry is None else registry
    by_sha = {m.sha()[:12]: m for m in registry}
    fsha = features.features_sha()
    out = {"rows": int(len(rows)), "same": 0, "differ": [], "not_replayable": 0}
    for sha, g in rows.groupby("snapshot_sha"):
        snap = Snapshot.from_json(snaps[sha])
        if Snapshot.from_json(snaps[sha]).fingerprint() != sha:
            out["differ"].append({"snapshot_sha": sha, "why": "stored snapshot does not hash to its key"})
            continue
        for _, r in g.iterrows():
            m = by_sha.get(r["model_sha"])
            if m is None or r["features_sha"] != fsha:
                out["not_replayable"] += 1
                continue
            again, _, _ = engine.issue([snap], [m] + [x for x in registry if x.role == "reference" and x is not m])
            a = again[again["model_sha"] == r["model_sha"]].iloc[0]
            same = all(_eq(a[c], r[c]) for c in ("p", "q10", "q50", "q90", "p_model", "used", "fallback_reason"))
            if same:
                out["same"] += 1
            else:
                out["differ"].append({"snapshot_sha": sha, "model": r["model"], "logged": r["p"], "replayed": a["p"]})
    return out


def _eq(a, b) -> bool:
    na = a is None or (isinstance(a, float) and math.isnan(a))
    nb = b is None or (isinstance(b, float) and math.isnan(b))
    if na or nb:
        return na and nb
    if isinstance(a, int | float) and isinstance(b, int | float):
        return abs(float(a) - float(b)) <= TOL
    return a == b


def backfill(issue_times, places: list[dict], series: dict[str, dict[str, pd.DataFrame]],
             registry: list[reg.ModelSpec] | None = None) -> tuple[pd.DataFrame, dict]:
    """Issue each time in issue_times for each place, each input taken as of that time. `places`: dicts with location,
    lat, lon, water_type and leads; `series[location][input name]`: a frame of valid_at, available_at, value. Every
    model is issued at every time (no schedule: a backtest scores each issue). Returns rows and snapshots."""
    snaps = []
    for t in issue_times:
        t = pd.Timestamp(t)
        t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
        for p in places:
            for lead in p.get("leads", (0,)):
                day = (t.tz_convert(engine.TZ).normalize() + pd.Timedelta(days=lead)).date().isoformat()
                vals = {}
                for name, s in series.get(p["location"], {}).items():
                    v = as_of(s, name, t, source="backfill")
                    if v is not None:
                        vals[name] = v
                snaps.append(Snapshot(t, p["location"], p["lat"], p["lon"], p["water_type"], day, lead, vals))
    rows, sn, _ = engine.issue(snaps, registry)
    return rows.assign(due_reason="backfill"), sn


def write_backfill(rows: pd.DataFrame, path: Path | None = None) -> int:
    from dipcast.forecast_log import _LOCK, _conn, append_rows
    if rows.empty:
        return 0
    with _LOCK:
        con = _conn(path)
        try:
            con.execute(f"CREATE TABLE IF NOT EXISTS {REPLAY_TABLE} "
                        f"({', '.join(f'{c} {t}' for c, t in engine.COLUMNS)})")
            append_rows(con, REPLAY_TABLE, engine.NAMES, [tuple(None if (isinstance(v, float) and v != v) else v
                                                                for v in r) for r in rows.itertuples(index=False)])
        finally:
            con.close()
    return len(rows)


def read_log(path: Path | None = None) -> tuple[pd.DataFrame, dict[str, dict]]:
    """The shadow log and its snapshots, for verify()."""
    from dipcast.forecast_log import _LOCK, _conn
    with _LOCK:
        con = _conn(path)
        try:
            engine._ensure(con)
            rows = con.execute(f"SELECT * FROM {engine.TABLE}").df()
            snaps = {k: json.loads(v) for k, v in
                     con.execute(f"SELECT snapshot_sha, snapshot FROM {engine.INPUTS_TABLE}").fetchall()}
        finally:
            con.close()
    return rows, snaps
