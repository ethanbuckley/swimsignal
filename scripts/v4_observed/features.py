"""v4-observed-spills: an upstream observed-discharge timeline per place, and its features
(docs/V4-OBSERVED-SPILLS-2026-12.md).

    export DIPCAST_ROOT=<scratch root> DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache
    export V4_PRIVATE=<scratch copy of swimsignal-private> V4_EVENTS_2026=<2026 events parquet>
    python scripts/v4_observed/features.py <out.parquet> [ea|extension|heldback]

`ea` (the default, the first run): the EA's annual files, 2024 to August 2026, nine companies.
`extension` (added for the extension read): 2020-23, from the company histories already held: Northumbrian Water
2020-23 and Wessex Water 2020-23 (Stream), United Utilities 2023 (Stream), Thames Water's alert stream from 1 April
2022. Other companies are not covered in those years, so a place counts only where these cover its upstream weight.
`heldback` (added for the replication): the held-back half's rows from 2024, with the EA files as in `ea`.

Reads no outcome. For each development row (place, sample time t) it finds the place's upstream overflows with the
production transport step (`upstream_overflows`: weight and travel time), and the start/stop records of those
overflows from the EA's annual "Detailed EDM Start-Stop Data" (2024, 2025, 2026 to August). A discharge at an
overflow at time s is taken to reach the place at s + travel_h. All windows below are on that arrival clock and end
at t. Nothing after t enters a row.

| Column | What it is |
|---|---|
| `obs_active_w` | summed transport weight of overflows whose discharge is arriving at t |
| `obs_n_active` | how many such overflows |
| `obs_h6`, `obs_h6_24`, `obs_h24_48` | weight x discharge hours arriving in the last 0-6, 6-24 and 24-48 hours |
| `obs_lsince` | log(1 + hours since the last discharge arrived), capped at 30 days; 0 while one is arriving |
| `obs_nsrc48` | distinct overflows with any discharge arriving in the last 48 hours |
| `obs_cover` | share of upstream weight whose company's record covers the whole window (48 h + travel) |
| `obs_exposure` | the production `risk_model` formula (combine_daily over local days, the same weights and travel times) with each overflow-day's predicted spill chance replaced by 1 if the overflow discharged that day, else 0 |
| `surprise` | `obs_exposure - risk_model`: observed minus expected exposure on the sample day |

The EA records are annual, corrected returns published months later. They are development evidence about what an
observed history carries, not what a live build could have known at issue time (see the record, "Live-ability").
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "scripts" / "river_unseen"))
sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))

TZ = "Europe/London"
SINCE_CAP_H = 24 * 30.0
WINDOWS = {"obs_h6": (0, 6), "obs_h6_24": (6, 24), "obs_h24_48": (24, 48)}
OBS_COLS = ["obs_active_w", "obs_n_active", "obs_h6", "obs_h6_24", "obs_h24_48", "obs_lsince", "obs_nsrc48",
            "obs_cover", "obs_exposure", "surprise"]
# The EA files' span by company (docs/EVENT-RECORDS-2026-11.md: the 2026 file runs to 31 August, Thames to 31 July).
SPAN_START = pd.Timestamp("2024-01-01", tz="UTC")
SPAN_END = {"Thames Water": pd.Timestamp("2026-08-01", tz="UTC")}
SPAN_END_DEFAULT = pd.Timestamp("2026-09-01", tz="UTC")
COVERED = {"Anglian Water", "Northumbrian Water", "Severn Trent Water", "South West Water", "Southern Water",
           "Thames Water", "United Utilities", "Wessex Water", "Yorkshire Water"}
INPUT_COLS = ["bw_id", "lat", "lon", "sample_time", "day", "risk_model", "upstream", "season", "kind"]


def private() -> Path:
    return Path(os.environ["V4_PRIVATE"])


# The extension's sources: file, source label, company, covered from, covered until (exclusive).
EXTENSION = [("stream_events_northumbrian_water", "Northumbrian Water 2020-2024", "Northumbrian Water",
              "2020-01-01", "2024-01-01"),
             ("stream_events_wessex_water", "Wessex Water 2020-2023", "Wessex Water", "2020-01-01", "2024-01-01"),
             ("edm_events", "United Utilities 2023", "United Utilities", "2023-01-01", "2024-01-01"),
             ("api_events_thames_water", "Thames Water alert stream", "Thames Water", "2022-04-01", "2024-01-01")]


def spans(which: str) -> dict[str, tuple[pd.Timestamp, pd.Timestamp]]:
    """Company -> (covered from, covered until), UTC."""
    if which == "extension":
        return {c: (pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC")) for _, _, c, a, b in EXTENSION}
    return {c: (SPAN_START, SPAN_END.get(c, SPAN_END_DEFAULT)) for c in COVERED}


def events(which: str = "ea") -> pd.DataFrame:
    """The start/stop records of `which`: "ea" (EA, 2024 to August 2026) or "extension" (2020-23 histories)."""
    proc = Path(os.environ["DIPCAST_ROOT"]) / "data" / "processed"
    if which == "extension":
        parts = []
        for f, src, _, a, b in EXTENSION:
            e = pd.read_parquet(proc / f"{f}.parquet", columns=["site_id", "event_start", "event_end", "source"])
            e = e[(e["source"] == src) & (e["event_start"] >= pd.Timestamp(a, tz="UTC"))
                  & (e["event_start"] < pd.Timestamp(b, tz="UTC"))]
            parts.append(e)
        e = pd.concat(parts, ignore_index=True)
        e["event_end"] = e["event_end"].fillna(e["event_start"])
        e = e.drop_duplicates(["site_id", "event_start", "event_end"])
        return e[["site_id", "event_start", "event_end"]].reset_index(drop=True)
    parts = [pd.read_parquet(p) for p in sorted(proc.glob("ea_events_*.parquet"))]
    parts.append(pd.read_parquet(os.environ["V4_EVENTS_2026"]))
    e = pd.concat(parts, ignore_index=True)
    e = e[e["source"].astype(str).str.startswith("EA")]
    e["event_end"] = e["event_end"].fillna(e["event_start"])
    e = e.drop_duplicates(["site_id", "event_start", "event_end"])
    return e[["site_id", "event_start", "event_end"]].reset_index(drop=True)


HELDBACK = {"held-back half 2012-22": "river-unseen/unseen_set_heldback_2012_22_best_match.parquet",
            "held-back half 2023-26": "river-unseen/unseen_set_heldback_2023_26_best_match.parquet"}


def heldback_rows() -> pd.DataFrame:
    """The held-back half of the unseen river points (spent by ml-combined-v3's read, 15 Dec 2026; used here for
    replication with Ethan's yes on 15 Dec 2026), places and times only."""
    st = private()
    out = []
    for name, f in HELDBACK.items():
        d = pd.read_parquet(st / f, columns=INPUT_COLS[:-1] + ["system"])
        d["kind"], d["set"], d["system"] = "river", name, "h:" + d["system"].astype(str)
        out.append(d)
    d = pd.concat(out, ignore_index=True)
    d["sample_time"] = pd.to_datetime(d["sample_time"], utc=True)
    return d


def place_rows(which: str = "ea") -> pd.DataFrame:
    """The development rows' places and times, no outcome (the same files and systems as ml-combined-v3's dev)."""
    if which == "heldback":
        return heldback_rows()
    st = private()
    files = {"fit points 2012-22": ("river-unseen/heldout_rows_best_match.parquet", "ru:"),
             "fit points 2023-26": ("river-unseen/dev_rows_2023_26_best_match.parquet", "ru:"),
             "v2-live half 2012-22": ("river-unseen/unseen_set_heldout_best_match.parquet", "u:"),
             "v2-live half 2023-26": ("river-unseen/unseen_set_dev_best_match.parquet", "u:")}
    out = []
    for name, (f, pre) in files.items():
        d = pd.read_parquet(st / f, columns=INPUT_COLS[:-1] + ["system"])
        d["kind"], d["set"], d["system"] = "river", name, pre + d["system"].astype(str)
        out.append(d)
    os.environ.setdefault("BENCH_STORE", str(st / "bench" / "ecoli-v1"))
    import bench
    keep = INPUT_COLS[:-1] + ["kind", "cluster", "name"]
    b = pd.concat([bench.load("seen")[keep + ["lake"]], bench.load("heldout")[keep + ["lake"]]], ignore_index=True)
    b = b[b["lake"] == 0].drop(columns=["lake"])
    b["set"], b["system"] = "bathing waters", "bw:" + b["cluster"].astype(str)
    out.append(b.drop(columns=["cluster"]))
    d = pd.concat(out, ignore_index=True)
    d["sample_time"] = pd.to_datetime(d["sample_time"], utc=True)
    return d


def upstream_of(rows: pd.DataFrame) -> dict[str, pd.DataFrame]:
    from build_rows import point_up
    from lake_range_hindcast import _site_up

    from dipcast.network.rivers import RiverNetwork
    from dipcast.overflows import load_overflows
    net = RiverNetwork.load()
    ov = load_overflows(net)
    up = {}
    for bw_id, g in rows.groupby("bw_id"):
        s = g.iloc[0]
        f = _site_up if s["set"] == "bathing waters" else point_up
        _, u = f(net, ov, bw_id, float(s["lat"]), float(s["lon"]))
        up[bw_id] = u[["site_id", "company", "weight", "travel_h"]].reset_index(drop=True)
    return up


def hours_in(starts: np.ndarray, ends: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Hours of [starts, ends) inside each [a, b): (n_events,) against (n_rows,), int64 ns -> (n_rows,)."""
    if not len(starts):
        return np.zeros(len(a))
    lo = np.maximum(starts[None, :], a[:, None])
    hi = np.minimum(ends[None, :], b[:, None])
    return np.clip(hi - lo, 0, None).sum(axis=1) / 3600e9


def ns(x) -> np.ndarray:
    return pd.to_datetime(x, utc=True).as_unit("ns").asi8 if isinstance(x, pd.DatetimeIndex) else \
        pd.to_datetime(pd.Series(x), utc=True).dt.as_unit("ns").astype("int64").to_numpy()


def place_features(g: pd.DataFrame, up: pd.DataFrame, ev_by_site: dict, span: dict | None = None) -> pd.DataFrame:
    """Observed features for one place's rows `g` (sorted by time)."""
    from dipcast.model.transport import combine_daily, history_days
    n = len(g)
    out = pd.DataFrame({c: np.zeros(n) for c in OBS_COLS}, index=g.index)
    out["obs_lsince"] = np.log1p(SINCE_CAP_H)
    t = ns(g["sample_time"])
    since = np.full(n, SINCE_CAP_H)
    cover_w = np.zeros(n)
    wsum = float(up["weight"].sum()) if len(up) else 0.0
    srcs48 = np.zeros(n)
    span = span or spans("ea")
    for _, o in up.iterrows():
        w, tr = float(o["weight"]), float(o["travel_h"])
        lag = int(tr * 3600e9)
        # Covered: the company's record spans the whole window that can reach t (48 h before arrival, plus travel).
        a, b = span.get(o["company"], (None, None))
        lo = ns(pd.Series([a]))[0] if a is not None else np.iinfo(np.int64).max
        hi = ns(pd.Series([b]))[0] if b is not None else np.iinfo(np.int64).min
        ok = (t - lag - int(48 * 3600e9) >= lo) & (t - lag <= hi)
        cover_w += w * ok
        st, en = ev_by_site.get(o["site_id"], (np.empty(0, np.int64), np.empty(0, np.int64)))
        if not len(st):
            continue
        arr = t - lag                                   # the source time whose water arrives at t
        active = ((st[None, :] <= arr[:, None]) & (en[None, :] > arr[:, None])).any(axis=1)
        out["obs_active_w"] += w * active
        out["obs_n_active"] += active
        for col, (h0, h1) in WINDOWS.items():
            out[col] += w * hours_in(st, en, arr - int(h1 * 3600e9), arr - int(h0 * 3600e9))
        any48 = hours_in(st, en, arr - int(48 * 3600e9), arr) > 0
        srcs48 += any48
        k = np.searchsorted(st, arr, side="right")      # events started by the arrival clock
        last_end = np.full(n, np.nan)
        for i in np.flatnonzero(k > 0):
            last_end[i] = en[:k[i]].max()
        h = np.where(active, 0.0, (arr - last_end) / 3600e9)
        since = np.fmin(since, np.where(np.isnan(h), SINCE_CAP_H, np.clip(h, 0, SINCE_CAP_H)))
    out["obs_lsince"] = np.log1p(since)
    out["obs_nsrc48"] = srcs48
    out["obs_cover"] = cover_w / wsum if wsum > 0 else 0.0
    # Exposure: the production formula, observed spill-days in place of predicted chances.
    if len(up):
        day = pd.to_datetime(g["sample_time"], utc=True).dt.tz_convert(TZ).dt.floor("D")
        lead = history_days(up["travel_h"])
        ex = pd.Series(np.nan, index=g.index)
        for y in sorted(day.dt.year.unique()):
            sd = day[day.dt.year == y]
            days = pd.date_range(sd.min() - pd.Timedelta(days=lead), sd.max(), freq="D")
            d0, d1 = ns(days), ns(days + pd.Timedelta(days=1))
            pm = np.zeros((len(up), len(days)))
            for i, sid in enumerate(up["site_id"]):
                st, en = ev_by_site.get(sid, (np.empty(0, np.int64), np.empty(0, np.int64)))
                if len(st):
                    pm[i] = hours_in(st, en, d0, d1) > 0
            r = pd.Series(combine_daily(pm, up["weight"].to_numpy(float), up["travel_h"].to_numpy(float)), index=days)
            ex.loc[sd.index] = r.reindex(sd).to_numpy()
        out["obs_exposure"] = ex.to_numpy()
    out["surprise"] = out["obs_exposure"] - g["risk_model"].to_numpy(float)
    return out


def build(which: str = "ea") -> tuple[pd.DataFrame, dict]:
    rows = place_rows(which)
    if which == "extension":
        rows = rows[(rows["sample_time"] >= pd.Timestamp("2020-01-01", tz="UTC"))
                    & (rows["sample_time"] < pd.Timestamp("2024-01-01", tz="UTC"))]
    else:
        rows = rows[rows["sample_time"] >= SPAN_START - pd.Timedelta(days=3)]
    rows = rows.sort_values(["bw_id", "sample_time"])
    ups = upstream_of(rows)
    src = "ea" if which == "heldback" else which
    span = spans(src)
    ev = events(src)
    want = set().union(*[set(u["site_id"]) for u in ups.values()])
    ev = ev[ev["site_id"].isin(want)].sort_values(["site_id", "event_start"])
    ev_by_site = {k: (ns(g["event_start"]), ns(g["event_end"])) for k, g in ev.groupby("site_id")}
    feats, audit = [], {"places": {}, "upstream_count_mismatch": []}
    for bw_id, g in rows.groupby("bw_id"):
        up = ups[bw_id]
        if int(g["upstream"].iloc[0]) != len(up):
            audit["upstream_count_mismatch"].append([bw_id, int(g["upstream"].iloc[0]), len(up)])
        f = place_features(g, up, ev_by_site, span)
        feats.append(pd.concat([g, f], axis=1))
        audit["places"][bw_id] = {"rows": int(len(g)), "upstream": int(len(up)),
                                  "upstream_with_events": int(sum(s in ev_by_site for s in up["site_id"])),
                                  "companies": sorted(set(up["company"]))}
    d = pd.concat(feats, ignore_index=True)
    pl = audit["places"].values()
    audit.update({"rows": int(len(d)), "places_n": int(d["bw_id"].nunique()),
                  "rows_cover_ge_095": int((d["obs_cover"] >= 0.95).sum()),
                  "upstream_overflows": int(sum(p["upstream"] for p in pl)),
                  "upstream_with_events": int(sum(p["upstream_with_events"] for p in pl)),
                  "events_used": int(len(ev)), "event_sites": int(len(ev_by_site))})
    return d, audit


def main(argv: list[str]) -> None:
    for k in ("DIPCAST_ROOT", "DIPCAST_STATE", "DIPCAST_CACHE", "V4_PRIVATE", "V4_EVENTS_2026"):
        assert os.environ.get(k), f"set {k} to a scratch path"
    which = argv[1] if len(argv) > 1 else "ea"
    d, audit = build(which)
    audit["which"] = which
    out = Path(argv[0])
    d.to_parquet(out, index=False)
    audit["places"] = {k: v for k, v in sorted(audit["places"].items())}
    out.with_suffix(".audit.json").write_text(json.dumps(audit, indent=1) + "\n")
    print(json.dumps({k: v for k, v in audit.items() if k != "places"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
