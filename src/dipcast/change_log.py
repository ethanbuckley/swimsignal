"""What the sources changed, and when we first saw it (docs/CHANGE-LOG-2026-12.md).

A source shows its newest version of a figure. The build's own stores do the same: a corrected rain total replaces the
first one, and a lab result has a sample time but no day it first appeared. This log keeps both facts. Each full build
compares the stores it has just written with the last value logged for each figure, and adds a row where one is new,
changed or gone. It answers "what did we hold on that day?" later.

Four sets of monthly Parquet files in the state folder, by the month a row was added:

* changes-samples-YYYY-MM.parquet: E. coli samples at the inland bathing waters (state/ecoli_samples.parquet).
* changes-gauges-YYYY-MM.parquet: daily rain and water temperature at the "How today compares" gauges.
* changes-levels-YYYY-MM.parquet: the same gauges' daily lowest and highest level, on their own so that other work need not open them.
* changes-spills-YYYY-MM.parquet: a start or stop time a company's feed gave, then gave again as another time.

A row's `what`:

* "held": already in the store when the log began, or an old figure of a gauge or place new to it. When it first appeared is not known.
* "first": not there at the last look. seen_at is the build that found it, so it appeared between the last "check" and then.
* "changed": `was` is the value logged before, `now` the new one.
* "gone": in the store before, and no longer.
* "check": the source was asked (at = when), whether or not anything had changed; the note says if it did not answer.

Rows are only added. It makes no request, publishes nothing on the site and changes no forecast. Nothing in it can stop a build: every
entry point catches its own errors, and a file that cannot be read is left as it is and nothing is written that time.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

COLUMNS = ["seen_at", "what", "kind", "id", "at", "was", "now", "note", "source", "commit"]
OLD = timedelta(days=14)      # a figure this old at a place or gauge new to the log is "held", not "first"
MAX_BYTES = 25_000_000        # one set's files together. Years away at the usual rate, so reaching it means a fault
EA, COMPANY = "Environment Agency", "the company's live feed"


def _utc(t) -> str:
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _files(name: str, state: Path) -> list[Path]:
    return sorted(state.glob(f"changes-{name}-????-??.parquet"))


def read(name: str, state: Path | None = None) -> pd.DataFrame:
    """Every row of one set, oldest first. Raises if a file cannot be read: a log that starts again would call old figures new."""
    parts = [pd.read_parquet(p) for p in _files(name, state or config.STATE)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=COLUMNS)


def append(name: str, rows: list[dict], now: datetime, state: Path | None = None) -> int:
    """Add rows to this month's file, through a temporary file, and return the bytes the set now holds."""
    state = state or config.STATE
    if rows:
        files = _files(name, state)
        if sum(p.stat().st_size for p in files) > MAX_BYTES:
            raise ValueError(f"changes-{name} is over {MAX_BYTES} bytes, so nothing more is kept until someone looks")
        path = state / f"changes-{name}-{now:%Y-%m}.parquet"
        new = pd.DataFrame(rows, columns=COLUMNS).astype({"was": "float64", "now": "float64"})
        new["seen_at"] = pd.to_datetime(new["seen_at"], utc=True).astype("datetime64[us, UTC]")
        text = [c for c in COLUMNS if c not in ("seen_at", "was", "now")]
        new[text] = new[text].astype("string")
        if path.exists():
            new = pd.concat([pd.read_parquet(path).astype({c: "string" for c in text}), new], ignore_index=True)
        tmp = path.with_suffix(".tmp")
        new.to_parquet(tmp, index=False, compression="zstd")
        tmp.replace(path)
    return sum(p.stat().st_size for p in _files(name, state))


def compare(logged: pd.DataFrame, current: list[dict], now: datetime, commit: str | None, may_go=lambda kind, id_, at: False) -> list[dict]:
    """The rows to add for `current` ({kind, id, at, now, note, source}, one a figure) against what is logged. `may_go` says
    whether a logged figure that is absent was taken away by the source, and not merely out of the store's reach."""
    kept = logged[logged["what"].ne("check")].drop_duplicates(["kind", "id", "at"], keep="last")
    last = {(r.kind, r.id, r.at): r for r in kept.itertuples()}
    kinds, ids = set(kept["kind"]), set(zip(kept["kind"], kept["id"], strict=True))
    old = _utc(now - OLD)
    stamp = {"seen_at": now, "commit": commit or "nogit"}
    rows, here = [], set()
    for c in current:
        key = (c["kind"], c["id"], c["at"])
        here.add(key)
        p = last.get(key)
        if p is None:
            held = c["kind"] not in kinds or ((c["kind"], c["id"]) not in ids and c["at"] < old)
            rows.append({**stamp, **c, "what": "held" if held else "first", "was": None})
        elif p.what == "gone" or p.now != c["now"] or (p.note or "") != c["note"]:
            rows.append({**stamp, **c, "what": "first" if p.what == "gone" else "changed", "was": None if p.what == "gone" else p.now})
    for key, p in last.items():
        if key not in here and p.what != "gone" and may_go(*key):
            rows.append({**stamp, "what": "gone", "kind": p.kind, "id": p.id, "at": p.at, "was": p.now, "now": None, "note": p.note, "source": p.source})
    return rows


def _check(logged: pd.DataFrame, kind: str, at: str | None, note: str, now: datetime, commit: str | None) -> list[dict]:
    if not at or ((logged["what"] == "check") & (logged["kind"] == kind) & (logged["at"] == at)).any():
        return []
    return [{"seen_at": now, "what": "check", "kind": kind, "id": "all", "at": at, "was": None, "now": None, "note": note, "source": EA, "commit": commit or "nogit"}]


def samples(state: Path, now: datetime, commit: str | None) -> dict:
    path, status = state / "ecoli_samples.parquet", state / "ecoli_samples_status.json"
    if not path.exists():
        return {"rows": 0, "why": "no samples kept"}
    d = pd.read_parquet(path)
    d = d[d["ecoli"].notna()].drop_duplicates(["bw_id", "sample_time"], keep="last")
    at = [_utc(t) for t in d["sample_time"]]
    current = [{"kind": "ecoli_cfu_100ml", "id": i, "at": t, "now": float(v), "note": "" if q in ("=", None) or q != q else str(q), "source": f"{EA}, {s}"}
               for i, t, v, q, s in zip(d["bw_id"], at, d["ecoli"], d["ecoli_qual"], d["source"], strict=True)]
    # The store holds this season only. A sample is gone where its place still has others of that year, not when a year ends.
    years = {(c["id"], c["at"][:4]) for c in current}
    logged = read("samples", state)
    rows = compare(logged, current, now, commit, may_go=lambda kind, id_, t: (id_, t[:4]) in years)
    if status.exists():
        s = json.loads(status.read_text())
        rows += _check(logged, "ecoli_cfu_100ml", _utc(s["checked_at"]), "no answer" if s.get("all_failed") else "", now, commit)
    return _done("samples", rows, now, state)


def gauges(state: Path, store: Path, now: datetime, commit: str | None) -> dict:
    """Rain and temperature in one set, level in another. The store keeps every day it was ever given, so a day the source has since
    withdrawn stays in it, and is not seen here as gone (place_past.refresh)."""
    if not store.exists():
        return {"rows": 0, "why": "no gauge days kept"}
    doc = json.loads(store.read_text())
    asked = _utc(datetime.fromtimestamp(doc["asked_at"], UTC)) if doc.get("asked_at") else None
    sets: dict[str, list[dict]] = {"gauges": [], "levels": []}
    for m, by in doc["days"].items():
        name, kind = ("levels", "level_m") if "-level-" in m else ("gauges", "rain_mm" if "rainfall" in m else "water_temp_c")
        sets[name] += [{"kind": kind, "id": m, "at": d, "now": float(v), "note": "", "source": EA} for d, v in by.items()]
    out = {}
    for name, current in sets.items():
        logged = read(name, state)
        out[name] = _done(name, compare(logged, current, now, commit) + _check(logged, "gauge_days", asked, "", now, commit), now, state)
    return out


def _done(name: str, rows: list[dict], now: datetime, state: Path) -> dict:
    size = append(name, rows, now, state)
    return {"rows": len(rows), "bytes": size, **{w: n for w in ("first", "changed", "gone") if (n := sum(r["what"] == w for r in rows))}}


def spill_changes(poll: pd.DataFrame, previous: pd.DataFrame | None) -> list[dict]:
    """The latest event's start or stop time, where the last poll gave another time for the same event. The same event means its other
    end agrees to the minute. Times are compared to the minute: some feeds send whole seconds at one poll and thousandths at
    the next (spill_feed_delay). A stop that moves later can be a correction or the same event going on. `was` and `now` are seconds since 1970."""
    if previous is None or previous.empty or poll.empty:
        return []
    cols = ["latest_event_start", "latest_event_end"]
    a = poll[poll["status"].isin([0, 1])].drop_duplicates("site_id", keep="last")[["site_id", "company", "fetched_at", *cols]]   # not a row carried over a feed that is down
    b = previous.drop_duplicates("site_id", keep="last")[["site_id", *cols]]
    d = a.merge(b, on="site_id", suffixes=("", "_was"))
    t = {c: pd.to_datetime(d[c], utc=True).dt.floor("min") for c in (*cols, *(f"{c}_was" for c in cols))}
    rows = []
    for col, other, what in ((cols[0], cols[1], "start"), (cols[1], cols[0], "stop")):
        moved = (t[col] != t[f"{col}_was"]) & t[col].notna() & t[f"{col}_was"].notna() & (t[other] == t[f"{other}_was"])
        for i in d.index[moved]:
            rows.append({"seen_at": d.fetched_at[i], "what": "changed", "kind": f"spill_{what}", "id": d.site_id[i], "at": _utc(t[other][i]),
                         "was": t[f"{col}_was"][i].timestamp(), "now": t[col][i].timestamp(), "note": f"at = its {'stop' if what == 'start' else 'start'}", "source": f"{d.company[i]}, {COMPANY}", "commit": None})
    return rows


def log_spills(poll: pd.DataFrame, previous: pd.DataFrame | None, now: datetime | None = None, state: Path | None = None) -> dict:
    """Called with a poll and the snapshot it is about to replace. Never raises."""
    try:
        return _done("spills", spill_changes(poll, previous), now or datetime.now(UTC), state or config.STATE)
    except Exception as e:  # noqa: BLE001 - a log must never stop the poll
        log.warning("spill time changes not logged: %s", e)
        return {"warning": str(e) or type(e).__name__}


def run(commit: str | None, now: datetime | None = None, state: Path | None = None, store: Path | None = None) -> dict:
    """The build's step, after the site is written: samples, then gauges. Returns counts for the build log. Never raises."""
    from dipcast import place_past
    now, state, t0 = now or datetime.now(UTC), state or config.STATE, time.monotonic()
    out: dict = {}
    for name, step in (("samples", lambda: samples(state, now, commit)), ("gauges", lambda: gauges(state, store or config.CACHE / place_past.STORE_NAME, now, commit))):
        try:
            out[name] = step()
        except Exception as e:  # noqa: BLE001 - a log beside the forecast must never stop it publishing
            log.warning("changes to %s not logged: %s", name, e)
            out[name] = {"warning": str(e) or type(e).__name__}
    return {**out, "seconds": round(time.monotonic() - t0, 2)}
