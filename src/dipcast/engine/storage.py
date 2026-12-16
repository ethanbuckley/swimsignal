"""The engine's log, in monthly Parquet files in the state folder (as issue_history.py keeps the issued history).

  engine-YYYY-MM.parquet         one row per model per line per issue (engine.COLUMNS), by the issue's UTC month
  engine-inputs-YYYY-MM.parquet  each distinct set of inputs once a month: key inputs_fp (the snapshot's sha256
                                 without its issue time), the snapshot JSON without the issue time, and the first
                                 issue that used it

Why not the state database: at hourly cadence the log adds a few MB a day, and dipcast.duckdb already travels as a
723 MB release asset (15 Dec 2026). Monthly zstd Parquet is about a fifth of the DuckDB size (docs/FORECAST-ENGINE-
2026-12.md, section 6), one file a month goes up with the state like the issued history, and an old month is never
rewritten once the month is over.

Rows are only added. A (snapshot_sha, model_sha) pair already in its month's file is skipped, so a rerun adds nothing.
A snapshot is rebuilt for replay from its inputs and a row's issue time (snapshot()), and must hash to the row's
snapshot_sha, or replay reports it.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

from dipcast import config

ROWS = "engine-{}.parquet"
INPUTS = "engine-inputs-{}.parquet"
INPUT_COLUMNS = ["inputs_fp", "first_issued_at", "inputs"]


def _dir(state_dir: Path | None) -> Path:
    d = Path(state_dir) if state_dir else config.STATE
    d.mkdir(parents=True, exist_ok=True)
    return d


def month(t) -> str:
    t = pd.Timestamp(t)
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    return t.strftime("%Y-%m")


def months(state_dir: Path | None = None) -> list[str]:
    d = _dir(state_dir)
    return sorted(p.name[len("engine-"):-len(".parquet")] for p in d.glob("engine-????-??.parquet"))


def _replace(df: pd.DataFrame, path: Path) -> None:
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False, compression="zstd")
    os.replace(tmp, path)


def _read(path: Path, columns=None) -> pd.DataFrame:
    return pd.read_parquet(path, columns=columns) if path.exists() else pd.DataFrame()


def write(rows: pd.DataFrame, snaps: dict[str, dict], state_dir: Path | None = None) -> int:
    """Append rows and the inputs they used. Returns rows written."""
    if rows.empty:
        return 0
    d = _dir(state_dir)
    written = 0
    by_fp = {}
    for v in snaps.values():
        s = dict(v)
        t = s.pop("issued_at")
        fp = _fp(s)
        by_fp.setdefault(fp, (t, s))
    rows = rows.assign(_m=pd.to_datetime(rows["issued_at"], utc=True).dt.strftime("%Y-%m"))
    for m, g in rows.groupby("_m"):
        g = g.drop(columns="_m")
        p = d / ROWS.format(m)
        old = _read(p)
        if len(old):
            have = set(zip(old["snapshot_sha"], old["model_sha"], strict=True))
            g = g[[(a, b) not in have for a, b in zip(g["snapshot_sha"], g["model_sha"], strict=True)]]
        if g.empty:
            continue
        _replace(pd.concat([old, g], ignore_index=True) if len(old) else g, p)
        written += len(g)
        ip = d / INPUTS.format(m)
        iold = _read(ip)
        have_fp = set(iold["inputs_fp"]) if len(iold) else set()
        new = [(fp, pd.Timestamp(by_fp[fp][0]), json.dumps(by_fp[fp][1], sort_keys=True))
               for fp in dict.fromkeys(g["inputs_fp"]) if fp in by_fp and fp not in have_fp]
        if new:
            add = pd.DataFrame(new, columns=INPUT_COLUMNS)
            _replace(pd.concat([iold, add], ignore_index=True) if len(iold) else add, ip)
    return written


def _fp(snapshot_without_time: dict) -> str:
    import hashlib
    return hashlib.sha256(json.dumps(snapshot_without_time, sort_keys=True).encode()).hexdigest()


def read(state_dir: Path | None = None, since=None, which: list[str] | None = None) -> pd.DataFrame:
    """Rows from the monthly files (all, or `which` months), issued at or after `since` if given."""
    d = _dir(state_dir)
    if since is not None:
        lo = month(since)
        which = [m for m in (which or months(d)) if m >= lo]
    frames = [_read(d / ROWS.format(m)) for m in (which if which is not None else months(d))]
    frames = [f for f in frames if len(f)]
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["issued_at"] = pd.to_datetime(df["issued_at"], utc=True)
    if since is not None:
        df = df[df["issued_at"] >= pd.Timestamp(since)]
    return df.reset_index(drop=True)


def inputs(state_dir: Path | None = None) -> dict[str, dict]:
    d = _dir(state_dir)
    out = {}
    for p in sorted(d.glob("engine-inputs-????-??.parquet")):
        for fp, js in _read(p, ["inputs_fp", "inputs"]).itertuples(index=False):
            out.setdefault(fp, json.loads(js))
    return out


def snapshot(row, stored: dict[str, dict]) -> dict | None:
    """The snapshot JSON a row was issued from: its inputs and its own issue time. None when the inputs are not kept."""
    s = stored.get(row["inputs_fp"])
    if s is None:
        return None
    return {**s, "issued_at": pd.Timestamp(row["issued_at"]).tz_convert("UTC").isoformat()}


def _ms(t: pd.Series) -> pd.Series:
    """Epoch milliseconds, whatever resolution Parquet handed back (astype int64 would give its own unit)."""
    return (pd.to_datetime(t, utc=True) - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)


def read_since(mark_ms: int, per_run: int, state_dir: Path | None = None) -> tuple[pd.DataFrame, int | None]:
    """For the verification archive: rows issued after mark_ms, whole issue times only: every row up to the issue
    time of the per_run-th new row (as archive_tables). Returns (rows, the last issue time copied in ms) or (empty,
    None)."""
    lo = pd.Timestamp(max(mark_ms, 0), unit="ms", tz="UTC")
    df = read(state_dir, since=lo)
    if df.empty:
        return df, None
    ms = _ms(df["issued_at"])
    df, ms = df[ms > mark_ms], ms[ms > mark_ms]
    if df.empty:
        return df, None
    upto = int(ms.sort_values().iloc[min(per_run, len(ms)) - 1])
    return df[ms <= upto].reset_index(drop=True), upto


def last_issues(state_dir: Path | None = None, since_h: float = 36.0, now=None) -> dict:
    from dipcast.engine.schedule import Last
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now)
    df = read(state_dir, since=now - pd.Timedelta(hours=since_h))
    if df.empty:
        return {}
    df = df.sort_values("issued_at").groupby(["location", "target_day", "lead", "model", "model_version"]).last()
    return {(loc, str(pd.Timestamp(day).date()), int(lead), f"{m}@{v}"): Last(r["issued_at"], r["inputs_fp"])
            for (loc, day, lead, m, v), r in df.iterrows()}
