"""The inputs behind each logged spill chance, so that a past forecast can be rebuilt (docs/INPUT-LOG-2027.md).

The forecast log keeps each chance, the model stamp and the target day's rain total. The spill model also reads the
rain of the days before, the busiest 1, 3 and 6 hours and three facts about the overflow, and none of those were kept.
Two sets of monthly Parquet files in the state folder keep them, as the float32 values the model was given:

* inputs-rain-YYYY-MM.parquet: one row a rain cell, local day and member (-1 the single forecast, 0 up the ensemble),
  the ten rain features.
* inputs-sites-YYYY-MM.parquet: one row an overflow, its rain cell and its three features.

A row is added only when its values differ from the row before for the same key, so read the latest row with
`seen_at` at or before the forecast's `issued_at` (`lookup`). A month's first build writes every key again. Logs only:
no request, no page, no change to any forecast. Nothing here can stop a build.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import pandas as pd

from dipcast import config
from dipcast.model.features import RAIN_FEATURES, SITE_FEATURES

log = logging.getLogger(__name__)

SINGLE = -1
MAX_BYTES = 300_000_000   # both sets together: reaching it means a fault, or time to move old months elsewhere
KINDS = {"rain": (["cell_lat", "cell_lon", "day", "member"], RAIN_FEATURES),
         "sites": (["site_id"], ["cell_lat", "cell_lon", *SITE_FEATURES])}

_LOCK = threading.Lock()
_buffer: dict[str, list[pd.DataFrame]] = {"rain": [], "sites": []}
_holding = False   # only a run that will flush holds anything: a long-lived process must not grow without end


def start() -> None:
    """Begin holding inputs. The site build calls this before it forecasts and `flush` after."""
    global _holding
    with _LOCK:
        _holding = True
        for v in _buffer.values():
            v.clear()


def add(issued_at: pd.Timestamp, frame: pd.DataFrame | None, members: dict | None = None) -> None:
    """Hold one forecast's inputs until `flush`. `frame` is spill_probabilities' site-day frame; `members` is
    ensemble_members' result, whose "frames" are the same frame once for each member, kept from the issue day on."""
    if not _holding or frame is None or frame.empty:
        return
    seen = pd.Timestamp(issued_at).tz_convert("UTC")
    today = pd.Timestamp(issued_at).tz_convert("Europe/London").date()
    rain = []
    for member, sd in [(SINGLE, frame), *enumerate((members or {}).get("frames") or [])]:
        r = sd[["cell_lat", "cell_lon", *RAIN_FEATURES]].assign(day=sd["day"].dt.date, member=member)
        if member != SINGLE:
            r = r[r["day"] >= today]
        rain.append(r.drop_duplicates(["cell_lat", "cell_lon", "day"]))
    rain = pd.concat(rain, ignore_index=True).assign(seen_at=seen)
    sites = frame[["site_id", "cell_lat", "cell_lon", *SITE_FEATURES]].drop_duplicates("site_id").assign(seen_at=seen)
    with _LOCK:
        _buffer["rain"].append(rain)
        _buffer["sites"].append(sites)


def _files(kind: str, state: Path) -> list[Path]:
    return sorted(state.glob(f"inputs-{kind}-????-??.parquet"))


def _changed(rows: pd.DataFrame, keys: list[str], values: list[str]) -> pd.DataFrame:
    """The rows whose values differ from the row before them for the same key (rows in time order within a key)."""
    rows = rows.sort_values([*keys, "seen_at"], kind="mergesort")
    before = rows.groupby(keys, sort=False)[values].shift()
    same = ((rows[values] == before) | (rows[values].isna() & before.isna())).all(axis=1)
    first = ~rows.duplicated(keys)
    return rows[first | ~same]


def flush(state: Path | None = None) -> dict:
    """Write what is held into this month's files and stop holding. Returns rows added by set and the bytes held, or a
    warning."""
    global _holding
    state = state or config.STATE
    with _LOCK:
        _holding = False
        held = {k: v[:] for k, v in _buffer.items()}
        for v in _buffer.values():
            v.clear()
    try:
        out = {}
        bytes_held = sum(p.stat().st_size for k in KINDS for p in _files(k, state))
        if bytes_held > MAX_BYTES:
            return {"warning": f"inputs files are over {MAX_BYTES} bytes, so nothing more is kept until someone looks"}
        for kind, (keys, values) in KINDS.items():
            if not held[kind]:
                continue
            new = pd.concat(held[kind], ignore_index=True)
            floats = [c for c in values if c not in ("cell_lat", "cell_lon")]
            new[floats] = new[floats].astype("float32")
            new["seen_at"] = new["seen_at"].astype("datetime64[us, UTC]")
            if kind == "rain":
                new["member"] = new["member"].astype("int8")
            else:
                new["site_id"] = new["site_id"].astype(str)
            path = state / f"inputs-{kind}-{new['seen_at'].max():%Y-%m}.parquet"
            old = pd.read_parquet(path) if path.exists() else None
            if old is not None:
                new = pd.concat([old.assign(_old=True), new.assign(_old=False)], ignore_index=True)
            kept = _changed(new, keys, values)
            if old is not None:
                added = int((~kept["_old"]).sum())
                kept = kept.drop(columns="_old")
            else:
                added = len(kept)
            if added:
                state.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                kept.to_parquet(tmp, index=False, compression="zstd")
                tmp.replace(path)
            out[kind] = added
        out["bytes"] = sum(p.stat().st_size for k in KINDS for p in _files(k, state))
        return out
    except Exception as e:  # noqa: BLE001 - a log beside the forecast must never stop the build
        log.warning("model inputs not kept: %s", e)
        return {"warning": f"{type(e).__name__}: {e}"}


def lookup(kind: str, issued_at: pd.Timestamp, state: Path | None = None) -> pd.DataFrame:
    """The inputs in force at `issued_at`: for each key, the latest row seen at or before it."""
    keys, _ = KINDS[kind]
    parts = [pd.read_parquet(p) for p in _files(kind, state or config.STATE)]
    if not parts:
        return pd.DataFrame()
    rows = pd.concat(parts, ignore_index=True)
    rows = rows[rows["seen_at"] <= pd.Timestamp(issued_at).tz_convert("UTC")]
    return rows.sort_values("seen_at", kind="mergesort").drop_duplicates(keys, keep="last")
