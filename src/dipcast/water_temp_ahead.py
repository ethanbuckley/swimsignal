"""The water temperature on the next four days at a river spot, October to December only (PR #902,
docs/WATER-TEMP-DAYS-2026-12.md). The method is the one the page already uses for today (water_temp.estimate_any),
called for day +k on the same hourly air: the spot cell's forecast, which runs to the end of day +4. Nothing here is
fitted or changed; this file decides where the frozen method may be shown and keeps the log it is checked against.

What #902 found, on 1 October to 10 December 2026, which played no part in choosing or fitting the method: at rivers
the error 9 times in 10 (G) was 2.3 to 2.4 °C at leads 1 to 4, the upper end of its interval 2.7 to 2.9, and every
lead beat holding today's figure. So the page may say "give or take 3" for those days. Outside that:

- May to September failed (G 2.9, interval to 3.3, today included), so those months keep today only.
- January to April was not in the test. It stays off until the read of January to April 2027 (about mid-May 2027).
- Lakes were too few to read (120 rows), so a lake keeps today only.
- December had only 49 rows, with the largest errors. It is in because the pooled test covers it; the doc lists it
  as a known weakness. It is not a separate cut.

The gate is on the day the figure is for (the test's rows were dated by the sample, with each lead issued k days
before), so a late-September build may show an October day, and a late-December build stops at 31 December.

The log (TABLE, in the state database, as the radar shadow and the coastal shadows are) keeps every figure a build
issues, today's included, so the monitoring read can score what was shown. The rollback rule is `leads_kept`."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

TZ = "Europe/London"
# The months #902 tested and passed, by the day the figure is for. Not January to April: off until the mid-May 2027
# read (docs/WATER-TEMP-DAYS-2026-12.md, "Next"). Not May to September: condition A failed at every lead.
MONTHS = (10, 11, 12)
LEADS = (1, 2, 3, 4)
KINDS = ("river",)                 # lakes: too few rows in the test to read
GIVE_OR_TAKE_C = 3                 # condition A: the 9-in-10 error's interval stayed under 3 °C at every lead
ROLLBACK_OVER_C = 0.5              # a lead comes off if its 9-in-10 error runs more than this above GIVE_OR_TAKE_C

# The method #902 froze. A change to any of these is a different method, so the days ahead go off until it is tested
# again; the build's health says so. The file paths are the repository's own.
REPO = Path(__file__).resolve().parents[2]
FROZEN = {"src/dipcast/model/water_temp.py": "29306b88330f064e478fd8fda224ef4f53a14d50943d74cbc11acd35133cd139",
          "data/processed/water_temp_model.json": "637674ae2b60631d0589a9eceec1ef4fd7fc9ed21d344c397dff7820e0e2087d",
          "data/processed/water_temp_winter.json": "4444fa139d1d36b7644f462177ada0c187fba12e92c275b8caeb2ff0c1f8764d"}

TABLE = "water_temp_days_v1"
RULE = "water-temp-days-2026-12"
COLUMNS = ("issued_at", "issue_day", "forecast_at", "spot", "kind", "lead", "target_day", "temp_c", "route",
           "air_7d_c", "rule", "models", "version")


def frozen_ok(repo: Path = REPO) -> bool:
    """Whether the code and both model files are the ones #902 tested."""
    for rel, sha in FROZEN.items():
        try:
            if hashlib.sha256((repo / rel).read_bytes()).hexdigest() != sha:
                log.warning("water temperature days ahead off: %s is not the file PR #902 tested", rel)
                return False
        except OSError:
            return False
    return True


def shown_day(target: pd.Timestamp) -> bool:
    """Whether a figure for `target` (a London date) may be shown: a month the test covered."""
    return pd.Timestamp(target).month in MONTHS


def forecast_day(hourly: pd.DataFrame) -> pd.Timestamp | None:
    """The London day the cell's forecast was fetched (its `issued_at`), or None if the frame does not say."""
    if "issued_at" not in hourly or not len(hourly):
        return None
    t = pd.to_datetime(hourly["issued_at"], utc=True).dropna()
    return None if t.empty else t.max().tz_convert(TZ).normalize().tz_localize(None)


def ahead(estimate, model, hourly: pd.DataFrame, today: pd.Timestamp, kind: str, **kw) -> tuple[list[dict], str | None]:
    """The figures for days +1 to +4 that may be shown at this spot, and why there are none if so. `estimate` is
    water_temp.estimate_any (passed in so the tests can count calls). A day is shown only if the test covered its month,
    the route is the winter curve with its test, and the air runs to the end of that day. A forecast fetched on an
    earlier day is not used: its lead would be longer than the one tested."""
    if kind not in KINDS:
        return [], "kind"
    today = pd.Timestamp(pd.Timestamp(today).date())
    days = [today + pd.Timedelta(days=k) for k in LEADS]
    if not any(shown_day(d) for d in days):
        return [], "month"
    got = forecast_day(hourly)
    if got is None or got < today:
        return [], "old forecast"
    out = []
    for k, d in zip(LEADS, days):
        if not shown_day(d):
            continue
        e = estimate(model, hourly, d, kind, **kw)
        if e is None or e.get("route") != f"{kind}_off_season" or e.get("test") != "winter":
            continue   # no air to the end of the day, or not the route #902 tested
        out.append({"date": e["date"], "lead": k, "temp_c": e["temp_c"], "air_7d_c": e.get("air_7d_c"), "route": e["route"]})
    return out, None if out else "air"


def leads_kept(g90: dict[int, float], leads=LEADS) -> tuple[int, ...]:
    """The rollback rule (docs/WATER-TEMP-DAYS-2026-12.md): from a monitoring read's 9-in-10 error by lead, the leads
    that stay. A lead comes off if its error is more than ROLLBACK_OVER_C above GIVE_OR_TAKE_C. A lead the read could
    not measure is not judged here; the read says so. To take a lead off, set LEADS to what this returns."""
    return tuple(k for k in leads if not (g90.get(k) is not None and g90[k] > GIVE_OR_TAKE_C + ROLLBACK_OVER_C))


def log_days(results: list[dict], issued_at: pd.Timestamp, version: str | None = None, path: Path | None = None) -> int:
    """Append every figure this build issued at a river spot, today's (lead 0) and the days ahead, to TABLE in the
    state database: the forecast log's route, which the state release carries (site.yml). Returns the rows written;
    never raises."""
    from dipcast.forecast_log import _LOCK, _conn, append_rows
    issued_at = pd.Timestamp(issued_at).tz_convert("UTC")
    issue_day = issued_at.tz_convert(TZ).date()
    models = ",".join(f"{Path(k).name}:{v[:12]}" for k, v in FROZEN.items())
    rows = []
    for r in results:
        w = r.get("water_temp_days") or {}
        days = w.get("days") or []
        if not days:
            continue
        e, at = r.get("water_temp_est"), w.get("forecast_at")
        at = None if at is None else pd.Timestamp(at)
        first = [{"date": e["date"], "lead": 0, "temp_c": e["temp_c"], "air_7d_c": e.get("air_7d_c"),
                  "route": e.get("route")}] if e else []
        for d in first + days:
            rows.append((issued_at, issue_day, at, str(r["id"]), r.get("kind"), int(d["lead"]),
                         pd.Timestamp(d["date"]).date(), int(d["temp_c"]), d.get("route"),
                         None if d.get("air_7d_c") is None else float(d["air_7d_c"]), RULE, models, version))
    if not rows:
        return 0
    try:
        with _LOCK:
            con = _conn(path)
            try:
                con.execute(f"""
                    CREATE TABLE IF NOT EXISTS {TABLE} (
                        issued_at TIMESTAMPTZ, issue_day DATE, forecast_at TIMESTAMPTZ, spot VARCHAR, kind VARCHAR,
                        lead INTEGER, target_day DATE, temp_c INTEGER, route VARCHAR, air_7d_c DOUBLE, rule VARCHAR,
                        models VARCHAR, version VARCHAR)""")
                append_rows(con, TABLE, COLUMNS, rows)
            finally:
                con.close()
    except Exception as e:  # noqa: BLE001 - the log beside the page must never stop the build
        log.warning("water temperature days log not written: %s", e)
        return 0
    return len(rows)
