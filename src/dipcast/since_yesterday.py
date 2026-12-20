"""What changed since yesterday, for every listed place: data/since-yesterday.json (docs/DESIGN.md, "Since yesterday",
20 December 2026; the page's words are site/yesterday.js).

Two kinds of comparison, never mixed and never explained by each other:

- **Issued records.** This issue's record of a place (issue_history.make_records: the page's own rules at issue time)
  against the record kept from the issue nearest 24 hours before it, only if that issue is 20 to 28 hours older
  (`pick`). Today's level as each issue gave it, overflows upstream discharging and how many feeds were reporting,
  official advice, the EA rating, the latest lab sample and the algae check. Both sides are what was issued; nothing is
  rebuilt after the fact. A record kept by a build that then failed to deploy can be the one compared with: the
  history keeps issues, not deployments (the file says which issue).
- **Measurements and estimates.** The place gauge's reading at the time of the latest reading and the reading 24
  hours before it on the gauge's own time step (from the build's data/levels/ file), and the place's estimated rain on
  yesterday's and the day before's UK days (rain_timeline, a weather model's estimate).

Missing is said, never zero: no issue in the window, a place not in that issue, a feed count not known, a reading
missing at either time, a reading over 6 hours old at the issue, a day with no rain estimate. The file holds facts
only; the words, and the line that a change at the same time as another is no evidence that one caused the other, are
yesterday.js's.
"""

from __future__ import annotations

import json
import logging
from datetime import timedelta
from pathlib import Path

import pandas as pd

from dipcast import river_recovery as rr

log = logging.getLogger(__name__)
SCHEMA, VERSION = "swimsignal.since-yesterday", "1.0"
TARGET = timedelta(hours=24)
WINDOW = (timedelta(hours=20), timedelta(hours=28))
STALE_H = 6.0


def pick(df: pd.DataFrame, at: pd.Timestamp) -> tuple[dict, pd.DataFrame]:
    """The kept issue nearest TARGET before `at`, inside WINDOW, as ({issue_id, issued_at}, rows), or ({why, ...},
    empty). `df` is the history's rows (issue_history._read of the month files)."""
    if df.empty:
        return {"why": "none kept"}, df
    times = pd.Series(sorted(df["issued_at"].unique()))
    times = times[times < at]
    lo, hi = at - WINDOW[1], at - WINDOW[0]
    inside = times[(times >= lo) & (times <= hi)]
    if inside.empty:
        before = times[times <= hi]
        return {"why": "none in window", "nearest_before": before.max().isoformat() if len(before) else None}, df.iloc[0:0]
    t = min(inside, key=lambda x: abs((at - x) - TARGET))
    rows = df[df["issued_at"] == t]
    return {"issue_id": rows["issue_id"].iloc[0], "issued_at": pd.Timestamp(t).isoformat()}, rows


def _uk_date(iso: str) -> str:
    return pd.Timestamp(iso).tz_convert("Europe/London").date().isoformat()


def _day(rec: dict | None, date: str) -> dict | None:
    return next((d for d in (rec or {}).get("days") or [] if d.get("date") == date), None)


def records_diff(prev: dict | None, cur: dict, today: str) -> dict:
    """The issued-record facts for one place. `prev` None: the place was not in yesterday's issue."""
    if prev is None:
        return {"in_previous": False}
    a, b = _day(prev, today), _day(cur, today)
    out = {"in_previous": True,
           "today": {"date": today, "was": (a or {}).get("level"), "now": (b or {}).get("level"), "was_in": a is not None},
           "overflows": {"was": prev.get("discharging"), "now": cur.get("discharging"),
                         "was_gap": bool(prev.get("gap")), "now_gap": bool(cur.get("gap")),
                         "was_reporting": prev.get("reporting"), "now_reporting": cur.get("reporting"),
                         "upstream": cur.get("upstream")}}
    for k in ("official", "rating", "sample", "algae"):
        w, n = prev.get(k), cur.get(k)
        same = (w or {}).get("key") == (n or {}).get("key") if k == "official" else w == n
        if not same:
            out[k] = {"was": (w or {}).get("brief") if k == "official" else w, "now": (n or {}).get("brief") if k == "official" else n}
    return out


def gauge_fact(rs: dict | None, levels_dir: Path, issued_at: pd.Timestamp) -> dict | None:
    """The place gauge's latest reading and the one 24 hours before it, or why there is no comparison."""
    if not isinstance(rs, dict) or not str(rs.get("history") or "").startswith("levels/"):
        return None
    base = {"station": rs.get("station"), "same_river": rs.get("same_river") is not False,
            "source": "SEPA" if rs.get("source") == "SEPA" else "EA"}
    age = rr.age_hours(rs.get("observed_at"), issued_at.to_pydatetime())
    if age is None or age > STALE_H:
        return {**base, "why": "stale", "latest_at": rs.get("observed_at")}
    try:
        doc = json.loads((levels_dir / str(rs["history"])[len("levels/"):]).read_text())
    except (OSError, ValueError):
        return {**base, "why": "no file"}
    pts = [p for p in rr.points(doc)]
    t_now = pd.Timestamp(rs["observed_at"]).timestamp() * 1000
    now = next((p for p in reversed(pts) if p[1] is not None and abs(p[0] - t_now) <= 60000), None)
    if now is None:
        return {**base, "why": "no file"}
    step = float(doc.get("step_min") or 15) * 60000
    want = now[0] - TARGET.total_seconds() * 1000
    then = next((p for p in pts if abs(p[0] - want) <= step / 2), None)
    iso = lambda ms: pd.Timestamp(ms, unit="ms", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    if then is None or then[1] is None:
        return {**base, "why": "missing then", "then_at": iso(want), "now_at": iso(now[0]), "now_mm": now[1]}
    return {**base, "then_at": iso(then[0]), "then_mm": then[1], "now_at": iso(now[0]), "now_mm": now[1]}


def rain_fact(rt: dict | None, today: str) -> dict | None:
    """Estimated rain on yesterday's and the day before's UK days, None where the place has no rain days."""
    if not isinstance(rt, dict) or not rt.get("days"):
        return None
    d1 = (pd.Timestamp(today) - pd.Timedelta(days=1)).date().isoformat()
    d2 = (pd.Timestamp(today) - pd.Timedelta(days=2)).date().isoformat()
    by = {d.get("date"): d for d in rt["days"]}
    f = lambda d: (by.get(d) or {}).get("fallen") if isinstance((by.get(d) or {}).get("fallen"), (int, float)) else None  # noqa: E731
    return {"yesterday": d1, "yesterday_mm": f(d1), "before": d2, "before_mm": f(d2), "fetched_at": rt.get("fetched_at")}


def build(doc: dict, history: pd.DataFrame, site: Path) -> dict:
    """data/since-yesterday.json for this issue. `doc` is issue_history.make_records' {issued_at, records}."""
    at = pd.Timestamp(doc["issued_at"]).tz_convert("UTC")
    meta, rows = pick(history, at)
    prev = {r.spot: json.loads(r.record) for r in rows.itertuples()} if len(rows) else {}
    today = _uk_date(doc["issued_at"])
    lite = {}
    try:
        lite = {s["id"]: s for s in json.loads((site / "data" / "spots-lite.json").read_text()).get("spots", [])}
    except (OSError, ValueError):
        pass
    spots = {}
    for sid, cur in doc["records"].items():
        e = records_diff(prev.get(sid), cur, today) if "issue_id" in meta else {}
        s = lite.get(sid) or {}
        g = gauge_fact(s.get("river_state"), site / "data" / "levels", at)
        if g:
            e["gauge"] = g
        rt = s.get("rain_timeline")
        if rt is None:
            try:
                rt = json.loads((site / "data" / "spot" / f"{sid}.json").read_text()).get("rain_timeline")
            except (OSError, ValueError):
                rt = None
        r = rain_fact(rt, today)
        if r:
            e["rain"] = r
        spots[sid] = e
    prev_meta = {"issue_id": meta["issue_id"], "issued_at": meta["issued_at"]} if "issue_id" in meta else None
    return {"schema": SCHEMA, "version": VERSION, "issued_at": doc["issued_at"], "today": today, "previous": prev_meta,
            **({} if prev_meta else {"why": meta["why"], "nearest_before": meta.get("nearest_before")}),
            "window_hours": [WINDOW[0].total_seconds() / 3600, WINDOW[1].total_seconds() / 3600], "spots": spots}


def publish(doc: dict, site: Path, state: Path | None = None) -> dict:
    """Write site/data/since-yesterday.json from the history kept before this issue; the build's health entry."""
    from dipcast import issue_history as ih
    at = pd.Timestamp(doc["issued_at"]).tz_convert("UTC")
    prev_month = at.replace(day=1) - timedelta(days=1)
    hist = pd.concat([ih._read(ih.month_file(prev_month, state)), ih._read(ih.month_file(at, state))], ignore_index=True)
    out = build(doc, hist, site)
    p = site / "data" / "since-yesterday.json"
    p.write_text(json.dumps(out, separators=(",", ":")))
    return {"yesterday": (out["previous"] or {}).get("issue_id"), **({"yesterday_why": out["why"]} if "why" in out else {}),
            "since_yesterday_bytes": p.stat().st_size}
