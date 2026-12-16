"""One issue of the forecast engine: every due model at every place, with fallback, logged to its own tables.

For each snapshot (one place, target day and lead at one issue time):
  1. check every input (inputs.check): missing, inconsistent, not yet available at issue, stale
  2. make the features from the inputs that passed (features.features)
  3. for each active model in the registry that is due (schedule.due): if its registry entry is at its hash and every
     feature it requires exists, its own forecast; otherwise production's forecast for the same line, `used` =
     "production" and `fallback_reason` naming each failed input and its state. If production failed too, no
     forecast (`used` = "none"). A fallback row is still logged: how often each model falls back is a result.

Tables, in the state database beside the other shadow logs (TABLE, INPUTS_TABLE):
  shadow_engine_v1         one row per model per snapshot: the forecast, its interval, what the model would have said
                           (p_model, NULL on fallback), production's figure, the input states, and every version stamp
  shadow_engine_inputs_v1  the snapshot itself as JSON, keyed by its sha256, so replay.py can re-run the issue exactly

Rows are only appended. A (snapshot, model) pair already logged is skipped, so a rerun adds nothing.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pandas as pd

from dipcast.engine import ENGINE_VERSION
from dipcast.engine import features as feat
from dipcast.engine import models as reg
from dipcast.engine.inputs import SPECS, Snapshot
from dipcast.engine.schedule import Last, due

log = logging.getLogger(__name__)

TABLE = "shadow_engine_v1"
INPUTS_TABLE = "shadow_engine_inputs_v1"
TZ = "Europe/London"
COLUMNS = (
    ("issued_at", "TIMESTAMPTZ"), ("issue_day", "DATE"), ("location", "VARCHAR"), ("lat", "DOUBLE"), ("lon", "DOUBLE"),
    ("water_type", "VARCHAR"), ("target_day", "DATE"), ("lead", "INTEGER"), ("model", "VARCHAR"),
    ("model_version", "VARCHAR"), ("model_sha", "VARCHAR"), ("role", "VARCHAR"), ("cadence", "VARCHAR"),
    ("features_version", "VARCHAR"), ("features_sha", "VARCHAR"), ("p", "DOUBLE"), ("q10", "DOUBLE"),
    ("q50", "DOUBLE"), ("q90", "DOUBLE"), ("p_model", "DOUBLE"), ("p_production", "DOUBLE"), ("used", "VARCHAR"),
    ("fallback_reason", "VARCHAR"), ("input_states", "VARCHAR"), ("snapshot_sha", "VARCHAR"), ("inputs_fp", "VARCHAR"),
    ("due_reason", "VARCHAR"), ("issue_gap_min", "DOUBLE"), ("engine_version", "VARCHAR"),
)
NAMES = tuple(c for c, _ in COLUMNS)


def _line(snap: Snapshot) -> tuple:
    return (snap.location, str(snap.target_day), int(snap.lead))


def issue(snapshots: list[Snapshot], registry: list[reg.ModelSpec] | None = None,
          last: dict | None = None) -> tuple[pd.DataFrame, dict[str, dict], dict]:
    """(rows, {snapshot sha: snapshot JSON}, summary). `last` maps (location, target_day, lead, model key) to the
    schedule.Last of its previous issue; models that are not due give no row and are counted in the summary."""
    registry = reg.load() if registry is None else registry
    last = last or {}
    active = [m for m in registry if m.status == "active"]
    verified = {m.key: m.verified() for m in active}
    ref = next(m for m in active if m.role == "reference")
    fsha = feat.features_sha()
    rows, snaps = [], {}
    summary = {"snapshots": len(snapshots), "rows": 0, "not_due": {}, "fallback": {}, "model_off": {}}
    for snap in snapshots:
        checks = snap.checks(SPECS)
        f = feat.features(snap, checks)
        states = {n: c.state if c.state == "ok" else f"{c.state}: {c.reason}" for n, c in checks.items()
                  if n in snap.values or c.state != "missing"}
        sha, ifp = snap.fingerprint(), snap.inputs_fingerprint()
        t = pd.Timestamp(snap.issued_at)
        prod_ok = verified[ref.key][0] and all(r in f for r in ref.required)
        p_prod = ref.predict(f).p if prod_ok else None
        for m in active:
            prev = last.get((*_line(snap), m.key))
            go, why = due(m.cadence, t, prev, ifp)
            if not go:
                summary["not_due"][why] = summary["not_due"].get(why, 0) + 1
                continue
            ok, off_why = verified[m.key]
            need = [r for r in m.required if r not in f]
            if ok and not need:
                pred, p_model, used, reason = m.predict(f), None, m.name, None
                p_model = pred.p
            else:
                if not ok:
                    reason = f"model off: {off_why}"
                    summary["model_off"][m.key] = off_why
                else:
                    failed = sorted({i for r in need for i in feat.RULES.get(r, ((r,), None))[0]})
                    reason = "; ".join(f"{i} {checks[i].state}" + (f" ({checks[i].reason})" if checks[i].reason else "")
                                       for i in failed if i in checks) or "feature missing"
                pred = reg.Prediction(p_prod) if p_prod is not None else None
                p_model, used = None, ("production" if p_prod is not None else "none")
                summary["fallback"][m.key] = summary["fallback"].get(m.key, 0) + 1
            gap = None if prev is None else round((t - prev.issued_at).total_seconds() / 60, 1)
            rows.append((t, t.tz_convert(TZ).date(), snap.location, float(snap.lat), float(snap.lon), snap.water_type,
                         pd.Timestamp(snap.target_day).date(), int(snap.lead), m.name, m.version, m.sha()[:12], m.role,
                         m.cadence, feat.FEATURES_VERSION, fsha,
                         None if pred is None else pred.p, None if pred is None else pred.q10,
                         None if pred is None else pred.q50, None if pred is None else pred.q90,
                         p_model, p_prod, used, reason, json.dumps(states, sort_keys=True), sha, ifp, why, gap,
                         ENGINE_VERSION))
        snaps[sha] = snap.to_json()
    df = pd.DataFrame(rows, columns=list(NAMES))
    summary["rows"] = len(df)
    return df, snaps, summary


# ------------------------------------------------------------------ the log
def _ensure(con) -> None:
    con.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} ({', '.join(f'{c} {t}' for c, t in COLUMNS)})")
    con.execute(f"CREATE TABLE IF NOT EXISTS {INPUTS_TABLE} (snapshot_sha VARCHAR, issued_at TIMESTAMPTZ, "
                "snapshot VARCHAR)")


def write(rows: pd.DataFrame, snaps: dict[str, dict], path: Path | None = None) -> int:
    """Append rows and their snapshots to the state database (forecast_log's connection and lock, as every shadow
    log). Returns rows written; pairs already logged are skipped."""
    from dipcast.forecast_log import _LOCK, _conn, append_rows
    if rows.empty:
        return 0
    with _LOCK:
        con = _conn(path)
        try:
            _ensure(con)
            have = {(a, b) for a, b in con.execute(
                f"SELECT snapshot_sha, model_sha FROM {TABLE} WHERE snapshot_sha IN (SELECT unnest(?::VARCHAR[]))",
                [list(rows["snapshot_sha"].unique())]).fetchall()}
            new = rows[[(a, b) not in have for a, b in zip(rows["snapshot_sha"], rows["model_sha"], strict=True)]]
            append_rows(con, TABLE, NAMES, [tuple(None if (isinstance(v, float) and v != v) else v for v in r)
                                            for r in new.itertuples(index=False, name=None)])
            have_s = {r[0] for r in con.execute(f"SELECT DISTINCT snapshot_sha FROM {INPUTS_TABLE}").fetchall()}
            srows = [(k, pd.Timestamp(v["issued_at"]), json.dumps(v, sort_keys=True)) for k, v in snaps.items()
                     if k not in have_s and k in set(new["snapshot_sha"])]
            append_rows(con, INPUTS_TABLE, ("snapshot_sha", "issued_at", "snapshot"), srows)
        finally:
            con.close()
    return len(new)


def last_issues(path: Path | None = None, since_h: float = 36.0, now=None) -> dict:
    """{(location, target_day, lead, model key): schedule.Last} for the latest issue of each line in the last since_h
    hours, from the log."""
    from dipcast.forecast_log import _LOCK, _conn
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    with _LOCK:
        con = _conn(path)
        try:
            _ensure(con)
            r = con.execute(f"""
                SELECT location, CAST(target_day AS VARCHAR), lead, model || '@' || model_version,
                       epoch_ms(max(issued_at)), arg_max(inputs_fp, issued_at)
                FROM {TABLE} WHERE issued_at >= ? GROUP BY ALL""",
                            [(now - pd.Timedelta(hours=since_h)).to_pydatetime()]).fetchall()
        finally:
            con.close()
    return {(a, b, int(c), d): Last(pd.Timestamp(e, unit="ms", tz="UTC"), f) for a, b, c, d, e, f in r}
