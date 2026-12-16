"""One issue of the forecast engine: every due model at every place, with fallback, logged to its own tables.

For each snapshot (one place, target day and lead at one issue time):
  1. check every input (inputs.check): missing, inconsistent, not yet available at issue, stale
  2. make the features from the inputs that passed (features.features)
  3. for each active model in the registry that is due (schedule.due): if its registry entry is at its hash and every
     feature it requires exists, its own forecast; otherwise production's forecast for the same line, `used` =
     "production" and `fallback_reason` naming each failed input and its state. If production failed too, no
     forecast (`used` = "none"). A fallback row is still logged: how often each model falls back is a result.

The log (storage.py): monthly Parquet files in the state folder. One row per model per snapshot: the forecast, its
interval, what the model would have said (p_model, NULL on fallback), production's figure and its own issue time, the
input states, every input's times relative to the issue (input_times), and every version stamp; plus the build that
ran it (build_id, commit) and the wall-clock time the engine ran (ran_at). The inputs are kept once per distinct set,
so replay.py can re-run any issue exactly. TABLE is the name the verification archive knows the log by.

Rows are only appended. A (snapshot, model) pair already logged is skipped, so a rerun adds nothing.

Kinds of row (`row_kind`), so candidate forecasts and production fallbacks are never mixed up in a report:
  own         the model's own forecast
  fallback    production's figure served in the model's place (the model is a candidate or baseline)
  none        nothing to serve: the model and production both failed
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import pandas as pd

from dipcast.engine import ENGINE_VERSION
from dipcast.engine import features as feat
from dipcast.engine import models as reg
from dipcast.engine.inputs import SPECS, Snapshot
from dipcast.engine.schedule import due

log = logging.getLogger(__name__)

TABLE = "shadow_engine_v1"   # the verification archive's name for the log (storage.py keeps the files)
TZ = "Europe/London"
COLUMNS = (
    ("issued_at", "TIMESTAMPTZ"), ("issue_day", "DATE"), ("location", "VARCHAR"), ("lat", "DOUBLE"), ("lon", "DOUBLE"),
    ("water_type", "VARCHAR"), ("target_day", "DATE"), ("lead", "INTEGER"), ("model", "VARCHAR"),
    ("model_version", "VARCHAR"), ("model_sha", "VARCHAR"), ("role", "VARCHAR"), ("cadence", "VARCHAR"),
    ("features_version", "VARCHAR"), ("features_sha", "VARCHAR"), ("p", "DOUBLE"), ("q10", "DOUBLE"),
    ("q50", "DOUBLE"), ("q90", "DOUBLE"), ("p_model", "DOUBLE"), ("p_production", "DOUBLE"), ("used", "VARCHAR"),
    ("fallback_reason", "VARCHAR"), ("input_states", "VARCHAR"), ("snapshot_sha", "VARCHAR"), ("inputs_fp", "VARCHAR"),
    ("due_reason", "VARCHAR"), ("issue_gap_min", "DOUBLE"), ("engine_version", "VARCHAR"),
    ("row_kind", "VARCHAR"), ("production_issued_at", "TIMESTAMPTZ"), ("input_times", "VARCHAR"),
    ("fetch_stamp_inputs", "VARCHAR"), ("ran_at", "TIMESTAMPTZ"), ("build_id", "VARCHAR"), ("commit", "VARCHAR"),
    ("window_end", "TIMESTAMPTZ"),   # the rain window's end for the target day, UTC (features.window_end)
    # The weather behind the row's own rain (recipe models): the provider's run time (null when the provider does not
    # give one, as Open-Meteo), its publication, and SwimSignal's ingestion. generated_at is ran_at. published_at stays
    # null: engine rows are never published.
    ("weather_run_at", "TIMESTAMPTZ"), ("weather_published_at", "TIMESTAMPTZ"), ("weather_ingested_at", "TIMESTAMPTZ"),
    ("published_at", "TIMESTAMPTZ"),
)
NAMES = tuple(c for c, _ in COLUMNS)


def _line(snap: Snapshot) -> tuple:
    return (snap.location, str(snap.target_day), int(snap.lead))


def build_info() -> tuple[str, str]:
    """(build id, commit): the Actions run and the commit, or "local" outside Actions."""
    run = os.environ.get("GITHUB_RUN_ID")
    att = os.environ.get("GITHUB_RUN_ATTEMPT")
    return (f"{run}.{att}" if run and att else run or "local"), (os.environ.get("GITHUB_SHA") or "")[:12]


def input_times(snap: Snapshot) -> tuple[str, str | None]:
    """({input: [minutes from valid_at to the issue, minutes from available_at to the issue, time basis]}, the inputs
    whose valid_at is only a fetch stamp)."""
    t = pd.Timestamp(snap.issued_at)
    out, approx = {}, []
    for n, v in sorted(snap.values.items()):
        def mins(x):
            return None if x is None else round((t - pd.Timestamp(x)).total_seconds() / 60, 1)
        out[n] = [mins(v.valid_at), mins(v.available_at), v.time_basis]
        if v.time_basis != "exact":
            approx.append(n)
    return json.dumps(out, sort_keys=True), (",".join(approx) or None)


def issue(snapshots: list[Snapshot], registry: list[reg.ModelSpec] | None = None,
          last: dict | None = None, ran_at=None) -> tuple[pd.DataFrame, dict[str, dict], dict]:
    """(rows, {snapshot sha: snapshot JSON}, summary). `last` maps (location, target_day, lead, model key) to the
    schedule.Last of its previous issue; models that are not due give no row and are counted in the summary.
    `ran_at`: the wall-clock time of this run (default now); the build id and commit come from the environment."""
    registry = reg.load() if registry is None else registry
    ran = pd.Timestamp.now(tz="UTC") if ran_at is None else pd.Timestamp(ran_at).tz_convert("UTC")
    build_id, commit = build_info()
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
        times, approx = input_times(snap)
        pv = snap.values.get("production_p")
        prod_t = None if pv is None or pv.valid_at is None else pd.Timestamp(pv.valid_at)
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
                pred, used, reason = m.predict(f), m.name, None
                p_model, kind = pred.p, "own"
            else:
                if not ok:
                    reason = f"model off: {off_why}"
                    summary["model_off"][m.key] = off_why
                else:
                    failed = sorted({i for r in need for i in feat.RULES.get(r, ((r,), None))[0]})
                    reason = "; ".join(f"{i} {checks[i].state}" + (f" ({checks[i].reason})" if checks[i].reason else "")
                                       for i in failed if i in checks) or "feature missing"
                pred = reg.Prediction(p_prod) if p_prod is not None and m.role != "reference" else None
                p_model, used = None, ("production" if pred is not None else "none")
                kind = "fallback" if pred is not None else "none"
                summary["fallback"][m.key] = summary["fallback"].get(m.key, 0) + 1
            gap = None if prev is None else round((t - prev.issued_at).total_seconds() / 60, 1)
            rows.append((t, t.tz_convert(TZ).date(), snap.location, float(snap.lat), float(snap.lon), snap.water_type,
                         pd.Timestamp(snap.target_day).date(), int(snap.lead), m.name, m.version, m.sha()[:12], m.role,
                         m.cadence, feat.FEATURES_VERSION, fsha,
                         None if pred is None else pred.p, None if pred is None else pred.q10,
                         None if pred is None else pred.q50, None if pred is None else pred.q90,
                         p_model, p_prod, used, reason, json.dumps(states, sort_keys=True), sha, ifp, why, gap,
                         ENGINE_VERSION, kind, prod_t, times, approx, ran, build_id, commit, feat.window_end(snap.target_day),
                         *_weather_times(m, snap), None))
        snaps[sha] = snap.to_json()
    df = pd.DataFrame(rows, columns=list(NAMES))
    summary["rows"] = len(df)
    return df, snaps, summary


def _weather_times(m, snap) -> tuple:
    w = snap.values.get(f"{(m.params or {}).get('rain', '')}_rain_48h")
    if w is None:
        return None, None, None
    run = w.valid_at if w.time_basis == "exact" else None
    pub = w.available_at if w.time_basis == "exact" else None
    return run, pub, w.ingested_at


# ------------------------------------------------------------------ the log
def write(rows: pd.DataFrame, snaps: dict[str, dict], state_dir: Path | None = None) -> int:
    """Append to the monthly files (storage.write). Returns rows written; pairs already logged are skipped."""
    from dipcast.engine import storage
    return storage.write(rows, snaps, state_dir)


def last_issues(state_dir: Path | None = None, since_h: float = 36.0, now=None) -> dict:
    """{(location, target_day, lead, model key): schedule.Last} for the latest issue of each line in the last since_h
    hours."""
    from dipcast.engine import storage
    return storage.last_issues(state_dir, since_h, now)
