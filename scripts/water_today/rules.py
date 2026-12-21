"""The counting rules behind Water Today. No network, no files: tables in, figures out.

docs/WATER-TODAY-2026-12.md says why each rule is as it is. The three that matter most:

* **Count overflows, not events.** Some companies' feeds give one spill's start time as 08:10:05 on one poll and
  08:10:05.170 on the next, so the history holds it twice. `spells` joins those. And a feed shows only each
  overflow's latest event, so short spills between two polls are never seen. A count of distinct overflows is touched
  by neither; a count of events is touched by both.
* **Every count has a denominator:** the overflows whose status was current when the count was made (data_states in
  dipcast.ingest.live, the rule the site already uses).
* **No figure from a list that could not be read in full.** `advice_rows` has no count at all.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

LONDON = "Europe/London"
SAME_START_S = 5.0          # two start times this close at one overflow are one spill, written twice
LONG_RUNNING_DAYS = 7       # "discharging" for longer than this is reported apart: it may be a stuck monitor
COMPARE_SHARE = 0.9         # a region is compared only if this share of its overflows had a current status
LEVEL_MAX_AGE_H = 6.0
LEVEL_ODD = 1.0             # a reading further below the typical range than this many times its width is not used
LEVEL_MATCH_MIN = 20        # the reading "24 hours earlier" is the nearest within this many minutes
MOVE_SHARE = 0.10           # rising or falling: moved by at least this share of the gauge's typical range
RAIN_COMPLETE = 0.9         # a gauge's day counts if it has this share of its 96 quarter hours
RAIN_MAX_15MIN = 40.0       # mm in 15 minutes: above this a reading is taken as a fault and the gauge left out


# ---- storm overflows -----------------------------------------------------------------------------------------------

def spells(hist: pd.DataFrame) -> pd.DataFrame:
    """One row per reported discharge: site_id, start, end (NaT if the feed never gave one), seen (the last poll that
    showed it as discharging, NaT if none did), rows (how many distinct start times it was made from).

    `seen` is not the last poll that carried the start time: a monitor that goes offline keeps its old start in the
    feed for weeks with no end, and is not discharging all that while."""
    h = hist[hist["latest_event_start"].notna()].copy()
    h["start"] = pd.to_datetime(h["latest_event_start"], utc=True)
    h["end"] = pd.to_datetime(h["latest_event_end"], utc=True)
    h.loc[h["end"] < h["start"].dt.floor("s"), "end"] = pd.NaT      # an end before its start is not an end
    h = h.sort_values(["site_id", "start", "fetched_at"], kind="stable")
    h["on"] = h["fetched_at"].where(h["status"].eq(1))
    gap = h.groupby("site_id")["start"].diff().dt.total_seconds()
    h["n"] = (gap.isna() | (gap > SAME_START_S)).cumsum()
    out = h.groupby("n").agg(site_id=("site_id", "first"), start=("start", "min"), end=("end", "max"),
                             seen=("on", "max"), rows=("start", "nunique"))
    return out.reset_index(drop=True)


def running(latest: pd.DataFrame) -> pd.Series:
    """Discharging now, on a current reading. `latest` has the data_state column."""
    return latest["status"].eq(1) & latest["data_state"].eq("live")


def started(sp: pd.DataFrame, a: pd.Timestamp, b: pd.Timestamp) -> set[str]:
    """The overflows with a discharge that began in (a, b]."""
    return set(sp.loc[(sp["start"] > a) & (sp["start"] <= b), "site_id"])


def ended(sp: pd.DataFrame, a: pd.Timestamp, b: pd.Timestamp) -> set[str]:
    """The overflows with a discharge whose reported end is in (a, b]."""
    return set(sp.loc[(sp["end"] > a) & (sp["end"] <= b), "site_id"])


def read_on(cov: pd.DataFrame, days: list) -> set[str]:
    """The overflows with at least one current reading on any of `days`."""
    return set(cov.loc[cov["day"].isin(pd.to_datetime(days)) & (cov["n_known"] > cov["n_stale"]), "site_id"])


def steady_reporters(cov: pd.DataFrame, days: list) -> set[str]:
    """The overflows with at least one current reading on every one of `days`: the like-for-like set."""
    c = cov[cov["day"].isin(pd.to_datetime(days)) & (cov["n_known"] > cov["n_stale"])]
    n = c.groupby("site_id")["day"].nunique()
    return set(n[n == len(set(pd.to_datetime(days)))].index)


def by_day(sp: pd.DataFrame, cov: pd.DataFrame, polls: pd.Series, first: str, last: str) -> list[dict]:
    """Per UK day: overflows with a discharge that began that day, how many had a current reading, and how many times
    the feeds were read."""
    day = sp["start"].dt.tz_convert(LONDON).dt.strftime("%Y-%m-%d")
    n = sp.assign(day=day).groupby("day")["site_id"].nunique()
    cur = cov[cov["n_known"] > cov["n_stale"]].groupby("day")["site_id"].nunique()
    cur.index = pd.to_datetime(cur.index).strftime("%Y-%m-%d")
    p = polls.dt.tz_convert(LONDON).dt.strftime("%Y-%m-%d").value_counts()
    return [{"day": d, "n": int(n.get(d, 0)), "of": int(cur.get(d, 0)), "polls": int(p.get(d, 0))}
            for d in pd.date_range(first, last).strftime("%Y-%m-%d")]


def hourly_running(sp: pd.DataFrame, now_ids: set[str], end: pd.Timestamp, hours: int) -> tuple[list[dict], list[list]]:
    """The discharges that touched the `hours` before `end`, for the replay: [{site_id, a, b, open, ended}], hours from the
    window's start, and how many overflows were discharging at each whole hour. A discharge with no reported end is
    drawn until the last poll that showed it as discharging, and is listed but not drawn (b = a) if
    none did, unless it is running now."""
    t0 = end - pd.Timedelta(hours=hours)
    last = sp.groupby("site_id")["start"].transform("max")
    open_now = sp["site_id"].isin(now_ids) & sp["start"].eq(last)
    stop = sp["end"].where(sp["end"].notna(), sp["seen"]).where(~open_now, end)
    stop = stop.where(stop > sp["start"], sp["start"])
    keep = sp[((stop > t0) & (stop > sp["start"]) | (sp["start"] > t0)) & (sp["start"] <= end)]
    a = ((keep["start"] - t0).dt.total_seconds() / 3600).clip(lower=0).round(2)      # rounded as the page has it, so both count the same
    b = ((stop[keep.index] - t0).dt.total_seconds() / 3600).clip(upper=hours).round(2)
    rows = [{"site_id": s, "a": x, "b": y, "open": bool(o), "ended": bool(z)}
            for s, x, y, o, z in zip(keep["site_id"], a, b, open_now[keep.index], keep["end"].notna())]
    counts = []
    ids = keep["site_id"].to_numpy()
    for k in range(hours + 1):
        on = (a <= k).to_numpy() & ((b > k).to_numpy() | (open_now[keep.index].to_numpy() & (k == hours)))
        counts.append(len(set(ids[on])))
    return rows, counts


def replay_gap(rows: list[dict], hist: pd.DataFrame, polls: pd.Series, end: pd.Timestamp, hours: int) -> dict:
    """How far the replay is from what the feeds showed, at each poll in its window: the middle and the largest
    difference in the number discharging, in per cent. Neither is the truth. The replay knows of discharges reported
    late, and the poll knows of discharges whose start a feed later replaced."""
    t0 = end - pd.Timedelta(hours=hours)
    h = hist[hist["status"].eq(1) & hist["first_fetched_at"].notna() & (hist["fetched_at"] > t0)]
    a, b = np.array([r["a"] for r in rows]), np.array([r["b"] for r in rows])
    ids = np.array([r["site_id"] for r in rows])
    out = []
    for p in polls[(polls > t0) & (polls < end)]:
        shown = h.loc[(h["first_fetched_at"] <= p) & (h["fetched_at"] >= p), "site_id"].nunique()
        k = (p - t0).total_seconds() / 3600
        if shown:
            out.append(100 * (len(set(ids[(a <= k) & (b > k)])) - shown) / shown)
    s = pd.Series(out, dtype=float)
    return {"polls": len(s), "middle_pct": round(float(s.abs().median()), 1), "largest_pct": round(float(s.abs().max()), 1),
            "higher": int((s > 0).sum())} if len(s) else {"polls": 0}


# ---- river levels and rain -----------------------------------------------------------------------------------------

def level_gauges(stations: list[dict]) -> pd.DataFrame:
    """River gauges with a published typical range: one row a measure (a gauge can list two; the caller keeps the one
    with a reading). Tidal, groundwater and downstream measures are left out: the typical range is not theirs."""
    rows = []
    for s in stations:
        sc = s.get("stageScale")
        if not isinstance(sc, dict) or not s.get("riverName") or not isinstance(s.get("lat"), (int, float)):
            continue
        lo, hi = sc.get("typicalRangeLow"), sc.get("typicalRangeHigh")
        if not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)) or hi <= lo:
            continue
        for m in s.get("measures") or []:
            if m.get("parameter") == "level" and m.get("qualifier") == "Stage" and m.get("unitName") in ("m", "mASD"):
                label = s.get("label")
                rows.append({"ref": s["notation"], "measure": m["@id"].rsplit("/", 1)[-1], "lat": s["lat"], "lon": s["long"],
                             "river": s["riverName"], "name": label[0] if isinstance(label, list) else label,
                             "low": float(lo), "high": float(hi)})
    return pd.DataFrame(rows)


def level_states(g: pd.DataFrame, latest: pd.DataFrame, earlier: pd.DataFrame, asof: pd.Timestamp) -> pd.DataFrame:
    """Each gauge's place against its typical range, and its move over 24 hours. `latest` and `earlier` have measure,
    at, value. A gauge with no reading in LEVEL_MAX_AGE_H has state None; one with no reading 24 hours before its
    latest has move None. A reading far below the range (LEVEL_ODD) has state odd: on 21 December 2026 one gauge with a
    range of 0.39 to 0.45 m read -27.61 m, a fault or a different zero, not a low river."""
    x = g.merge(latest, on="measure", how="left").sort_values("at", na_position="first").drop_duplicates("ref", keep="last")
    x = x.sort_values("ref").reset_index(drop=True)
    fresh = x["at"].notna() & ((asof - x["at"]).dt.total_seconds() / 3600 <= LEVEL_MAX_AGE_H) & x["value"].notna()
    odd = fresh & (x["value"] < x["low"] - LEVEL_ODD * (x["high"] - x["low"]))
    fresh &= ~odd
    x["state"] = np.select([odd, ~fresh, x["value"] > x["high"], x["value"] < x["low"]], ["odd", "none", "above", "below"], "within")
    e = earlier[earlier["measure"].isin(x["measure"])].sort_values("at")
    want = x.loc[fresh, ["measure", "at"]].assign(want=lambda d: d["at"] - pd.Timedelta(hours=24)).sort_values("want")
    m = pd.merge_asof(want, e.rename(columns={"at": "was_at", "value": "was"}), left_on="want", right_on="was_at",
                      by="measure", direction="nearest", tolerance=pd.Timedelta(minutes=LEVEL_MATCH_MIN))
    x = x.merge(m[["measure", "was"]], on="measure", how="left")
    d = (x["value"] - x["was"]) / (x["high"] - x["low"])
    x["change_m"] = (x["value"] - x["was"]).round(3)
    x["move"] = np.select([d.isna(), d >= MOVE_SHARE, d <= -MOVE_SHARE], ["none", "rising", "falling"], "steady")
    x["share"] = ((x["value"] - x["low"]) / (x["high"] - x["low"])).round(3)
    return x


def rain_day(r: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Each gauge's total for one UTC day from its 15-minute readings (measure, at, value), and what was left out."""
    r = r.drop_duplicates(["measure", "at"])
    g = r.groupby("measure")["value"].agg(["size", "sum", "max", "min"])
    short, bad = g["size"] < RAIN_COMPLETE * 96, (g["max"] > RAIN_MAX_15MIN) | (g["min"] < 0)
    ok = g[~short & ~bad]
    return (ok["sum"].round(1).rename("mm").reset_index(),
            {"gauges": len(g), "incomplete": int(short.sum()), "implausible": int((bad & ~short).sum())})


# ---- the rest ------------------------------------------------------------------------------------------------------

def comparable(live: int, total: int) -> bool:
    return total > 0 and live / total >= COMPARE_SHARE


def yearly(a: pd.DataFrame) -> list[dict]:
    """The EA annual returns by year: overflows listed, overflows with a count, their counted spills, and the same for
    the overflows with a count in every year."""
    a = a.copy()
    ok = a[a["site_id"].notna() & a["spills"].notna()]
    years = sorted(int(y) for y in a["year"].unique())
    once = ok.groupby(["site_id", "year"])["spills"].agg(["size", "first"]).reset_index()
    clean = once[once["size"] == 1]                      # an id twice in one year cannot be followed between years
    n = clean.groupby("site_id")["year"].nunique()
    same = clean[clean["site_id"].isin(n[n == len(years)].index)]
    out = []
    for y in years:
        x, s = a[a["year"] == y], same[same["year"] == y]["first"]
        rep = int(x["spills"].notna().sum())
        out.append({"year": y, "listed": len(x), "reported": rep, "spills": int(x["spills"].sum()),
                    "per_overflow": round(float(x["spills"].sum()) / rep, 1),
                    "same_n": len(s), "same_per_overflow": round(float(s.mean()), 1)})
    return out


def sample_row(nation: str, waters: int, dates: list, today: pd.Timestamp, why: str | None = None) -> dict:
    """One nation's newest dated samples. `why` says why there are none to show."""
    d = pd.to_datetime(pd.Series([x for x in dates if x], dtype=object), utc=True, format="ISO8601")
    if d.empty:
        return {"nation": nation, "waters": waters, "dated": 0, "newest": None, "within_30d": None, "why": why or "No dated sample in the files SwimSignal can read."}
    return {"nation": nation, "waters": waters, "dated": len(d), "newest": d.max().tz_convert(LONDON).strftime("%Y-%m-%d"),
            "within_30d": int((today - d <= pd.Timedelta(days=30)).sum()), "why": None}


def advice_rows(docs: dict[str, dict]) -> list[dict]:
    """What could be read of each nation's official bathing notices. There is deliberately no count: no full list
    could be read, and a missing list is not an empty one (docs/OFFICIAL-ADVICE-SOURCES-2026-12.md, PR 1103)."""
    eng, wal, irl = docs["coastal"], docs["wales"], docs["ireland"]
    return [
        {"nation": "England", "publisher": "Environment Agency", "read": False,
         "why": "The service refused the site's request.", "answer": eng.get("catalogue_error") or eng.get("status"),
         "link": "https://environment.data.gov.uk/bwq/profiles/"},
        {"nation": "Wales", "publisher": "Natural Resources Wales", "read": False,
         "why": "The service refused the site's request.", "answer": wal.get("error") or wal.get("state"),
         "link": "https://environment.data.gov.uk/wales/bathing-waters/profiles/"},
        {"nation": "Scotland", "publisher": "SEPA", "read": False, "why": "SEPA's data terms do not allow republishing.",
         "link": "https://bathingwaters.sepa.org.uk/"},
        {"nation": "Northern Ireland", "publisher": "DAERA", "read": False,
         "why": "Short-notice advice is published as news items, which the site does not read.",
         "link": "https://www.daera-ni.gov.uk/articles/bathing-water-quality-dashboard"},
        {"nation": "Republic of Ireland", "publisher": "EPA", "read": False,
         "why": "The service refused the site's request.", "answer": irl.get("error") or irl.get("state"),
         "link": "https://www.beaches.ie/"},
    ]


def floods(items: list[dict]) -> dict:
    """Flood alerts and warnings in force. Level 4 is 'no longer in force' and is not counted."""
    n = pd.Series([int(x["severityLevel"]) for x in items], dtype=int).value_counts()
    return {"severe": int(n.get(1, 0)), "warnings": int(n.get(2, 0)), "alerts": int(n.get(3, 0))}
