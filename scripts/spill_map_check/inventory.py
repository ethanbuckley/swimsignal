"""docs/SPILL-MAP-CHECK-2026-12.md, section 3: which turbidity sondes and spill starts can be used.

    inventory.py <listings dir> <out dir>

No sonde or gauge reading is read here. From the station listings, the river network, the overflow table, the EA
start/stop files (2024-25) and the poll history (from 11 Sep 2026): places each turbidity sonde on the network as
the arrival check did (scripts/arrival_sonde_check/relate.py), lists the overflows the model traces upstream with
distance and travel time, picks a flow gauge on the same river, and lists the quiet-rule spill starts by source.
Writes stations.csv, pairs.csv, events.csv, recount.json and plan.csv. Run with scratch DIPCAST_ROOT and
DIPCAST_STATE that link the main checkout's inputs read-only.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO / "src"), str(HERE), str(REPO / "scripts" / "arrival_sonde_check"),
                str(REPO / "scripts" / "sonde_signal_eval")]

import pandas as pd  # noqa: E402
from core import find_events, horizon_h, others_in_window  # noqa: E402
from sondes import km_between, parse_stations  # noqa: E402

from dipcast import config, replay  # noqa: E402
from dipcast.model.transport import locate_pin  # noqa: E402
from dipcast.network.names import river_words  # noqa: E402
from dipcast.network.rivers import RiverNetwork  # noqa: E402

# The two spill sources (section 2). Times in minutes since the epoch, UTC.
P1 = (date(2024, 1, 1), date(2025, 12, 31))          # EA start/stop files
POLL_NOW = None                                       # set from the poll history: its last poll
MIN_DAYS = {"ea": 30, "poll": 14}
GAUGE_KM = 15.0                                       # a flow gauge within this, straight line, on the same river
NO_END_H = 24.0                                       # a poll spill with no end and no bound is taken to last this long


def _min(t) -> int:
    return int(pd.Timestamp(t).tz_convert("UTC").timestamp() // 60) if pd.Timestamp(t).tzinfo else \
        int(pd.Timestamp(t, tz="UTC").timestamp() // 60)


def upstream_tables(*args, **kwargs):
    """relate.upstream_tables of the arrival check, imported when first used (relate checks the scratch env on import)."""
    from relate import upstream_tables as f
    return f(*args, **kwargs)


def ea_spills() -> pd.DataFrame:
    parts = [pd.read_parquet(p, columns=["site_id", "event_start", "event_end"])
             for p in sorted(config.PROCESSED.glob("ea_events_*.parquet"))]
    ev = pd.concat(parts, ignore_index=True).dropna()
    ev["start"] = ev["event_start"].astype("datetime64[s, UTC]").astype("int64") // 60
    ev["end"] = ev["event_end"].astype("datetime64[s, UTC]").astype("int64") // 60
    ev["end_kind"] = "reported"
    return ev[["site_id", "start", "end", "end_kind"]]


def poll_spills() -> tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp, dict]:
    """Every overflow's reported spills from the poll history, by replay.spill_intervals with its company's poll gaps.
    end_kind: reported, bound (no end; the feed's stop, end_by, else the last poll that saw it, end_after), running
    (to the last poll), or assumed (NO_END_H). Returns the spills, the first and last poll, and the counts by kind."""
    hist = pd.read_parquet(config.state_read("live_history.parquet"))
    latest = pd.read_parquet(config.state_read("live_latest.parquet"))
    plog = pd.read_parquet(config.state_read("poll_log.parquet"))
    t_all = pd.to_datetime(hist["fetched_at"], utc=True)
    first, now = t_all.min(), max(t_all.max(), pd.to_datetime(latest["fetched_at"], utc=True).max())
    cov = replay.poll_coverage(plog, set(latest["company"].dropna()) | set(hist["company"].dropna()), first, now)
    by_site = replay.group_history(hist)
    cur = {str(r["site_id"]): r for r in latest.to_dict("records")}
    rows, kinds = [], {}
    for sid in sorted(set(by_site) | set(cur)):
        h = by_site.get(sid, [])
        c = cur.get(sid) or (h[-1] if h else {})
        gaps = replay._gap_spans(cov.get(str(c.get("company"))))
        for sp in replay.spill_intervals(h, c, now, gaps):
            s = sp["start"]
            if sp["end"] is not None:
                e, k = sp["end"], "reported"
            elif sp.get("running"):
                e, k = now, "running"
            elif sp.get("end_by") is not None or sp.get("end_after") is not None:
                e, k = sp.get("end_by") or sp.get("end_after"), "bound"
            else:
                e, k = s + pd.Timedelta(hours=NO_END_H), "assumed"
            kinds[k] = kinds.get(k, 0) + 1
            rows.append({"site_id": sid, "start": _min(s), "end": _min(e), "end_kind": k})
    return pd.DataFrame(rows), first, now, kinds


def gauges(items: list[dict]) -> list[dict]:
    """Flow stations with a 15-minute flow measure (`<guid>-flow-i-900-m3s-qualified`)."""
    out = []
    for s in items:
        ms = [m["@id"].rsplit("/", 1)[-1] for m in (s.get("measures") or []) if isinstance(m, dict)]
        flow = next((m for m in ms if m.endswith("-flow-i-900-m3s-qualified")), None)
        if flow is None or s.get("lat") is None:
            continue
        out.append({"gauge": str(s.get("notation")), "gauge_label": str(s.get("label")), "gauge_river": " ".join(map(str, rn)) if isinstance(rn := s.get("riverName"), list) else rn,
                    "glat": float(s["lat"]), "glon": float(s["long"]), "flow_measure": flow,
                    "gopened": s.get("dateOpened"), "gclosed": s.get("dateClosed")})
    return out


def pick_gauge(gs: list[dict], lat: float, lon: float, river: str | None) -> dict | None:
    """The nearest flow gauge within GAUGE_KM whose river name shares a word with the sonde's river; else None."""
    want = river_words(river)
    if not want:
        return None
    best = None
    for g in gs:
        if not (want & river_words(g["gauge_river"])):
            continue
        d = km_between(lat, lon, g["glat"], g["glon"])
        if d <= GAUGE_KM and (best is None or d < best[0]):
            best = (d, g)
    return None if best is None else {**best[1], "gauge_km": round(best[0], 1)}


def events_for(sp: pd.DataFrame, timing_ids: set, lo: int, hi: int, source: str) -> list[dict]:
    """Quiet-rule events above one sonde from one source's spills (`sp` has d_m), anchored on a timing overflow,
    with t0 in [lo, hi] and the whole horizon before hi. Tier A when no other upstream overflow spills in [t0, t0+H]."""
    out = []
    ev = find_events(sp)
    for e in ev.itertuples():
        h = horizon_h(e.d_m)
        if e.site_id not in timing_ids or e.t0 < lo or e.t0 + h * 60 > hi:
            continue
        others = others_in_window(sp, e.t0, h, e.site_id)
        out.append({"source": source, "t0": int(e.t0), "site_id": e.site_id, "end": int(e.end), "d_m": float(e.d_m),
                    "h_h": h, "tier": "A" if others.empty else "B", "n_others": int(others["site_id"].nunique())})
    return out


def main(listings: str, out_dir: str) -> None:
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    items = json.loads((Path(listings) / "stations_turbidity.json").read_text())["items"]
    active = {str(s.get("notation")) for s in items
              if any(str(x.get("label")) == "Active" for x in (s.get("status") or []) if isinstance(x, dict))}
    sondes = [s for s in parse_stations(items) if "turbidity" in s.measures]
    # As the arrival check's amendment 1: a station that is not Active and has a closing date before its opening date
    # (parse_stations turns that into "open") has no usable deployment dates.
    unusable = [s for s in sondes if s.closed is None and s.station_id not in active]
    sondes = [s for s in sondes if s.closed is not None or s.station_id in active]
    gs = gauges(json.loads((Path(listings) / "stations_waterFlow.json").read_text())["items"])

    poll, poll_first, poll_now, kinds = poll_spills()
    p2 = (poll_first.date(), poll_now.date())
    ea = ea_spills()
    # The quiet rule needs 48 h before a start with every upstream overflow monitored: the poll source starts its
    # events 48 h after the first poll; the EA source on 3 Jan 2024.
    win = {"ea": (_min(pd.Timestamp(P1[0], tz="UTC")) + 48 * 60, _min(pd.Timestamp(P1[1], tz="UTC")) + 1440),
           "poll": (_min(poll_first) + 48 * 60, _min(poll_now))}
    src = {"ea": ea, "poll": poll}
    monitored = {k: set(v["site_id"]) for k, v in src.items()}
    today = poll_now.date()

    def overlap(s, period) -> tuple[date, date] | None:
        if s.opened is None:
            return None
        a, b = max(s.opened, period[0]), min(s.closed or today, period[1])
        return (a, b) if (b - a).days >= 1 else None

    net = RiverNetwork.load()
    overflows = pd.read_parquet(config.PROCESSED / "overflows.parquet")
    known = set(overflows["site_id"])
    end_node = dict(zip(overflows["site_id"], overflows["end_node"], strict=False))
    recount = {"listing_turbidity_stations": len(items), "turbidity_15min_sondes": len(sondes) + len(unusable),
               "closed_with_unusable_dates": len(unusable), "active": sum(s.station_id in active for s in sondes),
               "flow_gauges_15min": len(gs), "poll_first": str(poll_first), "poll_last": str(poll_now),
               "poll_spills": len(poll), "poll_spill_end_kinds": kinds,
               "poll_overflows": len(monitored["poll"]), "poll_overflows_in_overflow_table": len(monitored["poll"] & known),
               "ea_spills_2024_25": len(ea), "ea_overflows": len(monitored["ea"])}
    rows, pairs, events, why = [], [], [], {}
    for s in sorted(sondes, key=lambda s: s.station_id):
        ov = {k: overlap(s, P1 if k == "ea" else p2) for k in ("ea", "poll")}
        ov = {k: v for k, v in ov.items() if v and (v[1] - v[0]).days >= MIN_DAYS[k]}
        if not ov:
            continue
        row = {"station_id": s.station_id, "label": s.label, "river": s.river or "", "lat": s.lat, "lon": s.lon,
               "opened": s.opened, "closed": s.closed or "", "measure": s.measures["turbidity"],
               "ea_from": ov.get("ea", ("", ""))[0], "ea_to": ov.get("ea", ("", ""))[1],
               "poll_from": ov.get("poll", ("", ""))[0], "poll_to": ov.get("poll", ("", ""))[1]}
        g = pick_gauge(gs, s.lat, s.lon, s.river)
        row.update({k: (g or {}).get(k, "") for k in ("gauge", "gauge_label", "gauge_river", "gauge_km", "flow_measure")})
        up, timing, why_out, placed = upstream_tables(net, overflows, monitored["ea"] | monitored["poll"],
                                                      s.lon, s.lat, s.river)
        row.update(placed)
        if why_out:
            row["out"] = why_out
            rows.append(row); continue
        pin = locate_pin(net, s.lon, s.lat, kind_hint="river", river_hint=s.river)
        row["sonde_upstream_m"] = round(float(net.upstream_m.get(pin.trace_node, 0.0)))
        timing_ids = set(timing["site_id"])
        for k, (a, b) in ov.items():
            lo = max(win[k][0], _min(pd.Timestamp(a, tz="UTC")) + 30 * 60)
            hi = min(win[k][1], _min(pd.Timestamp(b, tz="UTC")) + 1440)
            spk = src[k][src[k]["site_id"].isin(set(up["site_id"]))].merge(up[["site_id", "d_m"]], on="site_id")
            ev = events_for(spk, timing_ids, lo, hi, k) if len(spk) else []
            for e in ev:
                e["station_id"] = s.station_id
            events += ev
            row[f"{k}_quiet"] = len(ev)
            row[f"{k}_tier_a"] = sum(e["tier"] == "A" for e in ev)
            row[f"{k}_monitored_upstream"] = int(up["site_id"].isin(monitored[k]).sum())
        for t in timing.itertuples():
            pairs.append({"station_id": s.station_id, "label": s.label, "site_id": t.site_id, "company": t.company,
                          "site_name": t.site_name, "distance_m": round(t.distance_m), "travel_h": round(t.travel_h, 2),
                          "overflow_upstream_m": round(float(net.upstream_m.get(end_node.get(t.site_id), 0.0))),
                          "sonde_upstream_m": row["sonde_upstream_m"]})
        rows.append(row)
    for r in rows:
        why[r.get("out", "eligible")] = why.get(r.get("out", "eligible"), 0) + 1
    recount["sondes_deployed_in_a_window"] = len(rows)
    recount["placement"] = why
    elig = [r for r in rows if "out" not in r]
    for k in ("ea", "poll"):
        recount[f"{k}_sondes_with_tier_a"] = sum((r.get(f"{k}_tier_a") or 0) > 0 for r in elig)
        recount[f"{k}_tier_a_events"] = sum(e["tier"] == "A" for e in events if e["source"] == k)
        recount[f"{k}_tier_b_events"] = sum(e["tier"] == "B" for e in events if e["source"] == k)
        recount[f"{k}_tier_a_events_with_gauge"] = sum(e["tier"] == "A" for e in events if e["source"] == k
                                                         and next(r for r in elig if r["station_id"] == e["station_id"])["gauge"])
    recount["eligible_with_gauge"] = sum(bool(r["gauge"]) for r in elig)
    ev_df = pd.DataFrame(events)
    if len(ev_df):
        ev_df["t0_utc"] = pd.to_datetime(ev_df["t0"] * 60, unit="s", utc=True).dt.strftime("%Y-%m-%dT%H:%MZ")
        ev_df["end_utc"] = pd.to_datetime(ev_df["end"] * 60, unit="s", utc=True).dt.strftime("%Y-%m-%dT%H:%MZ")
        tr = pd.DataFrame(pairs)[["station_id", "site_id", "travel_h"]]
        ev_df = ev_df.merge(tr, on=["station_id", "site_id"], how="left")
    ev_df.to_csv(out / "events.csv", index=False)
    cols = sorted({k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k) if k in rows[0] else 99)
    with open(out / "stations.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    pd.DataFrame(pairs).to_csv(out / "pairs.csv", index=False)
    (out / "recount.json").write_text(json.dumps(recount, indent=1, default=str) + "\n")
    print(json.dumps(recount, indent=1, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:])
