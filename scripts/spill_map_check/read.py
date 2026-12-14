"""docs/SPILL-MAP-CHECK-2026-12.md, sections 4 to 9: the read, once.

    read.py <listings dir> <readings dir> <out dir>

Rebuilds each fetched sonde's upstream spills from the same sources and rules as inventory.py (and checks that its
Tier A events match docs/spill-map-check/events.csv), runs the arrival check's interval-aware rise rule on turbidity,
applies the dry rule from gauged flow, times each rise against the speeds of section 7, and writes read.json and
events-read.csv to <out dir>. Refuses to run if read.json is there. Run with the scratch DIPCAST_ROOT and
DIPCAST_STATE of the inventory.
"""

from __future__ import annotations

import json
import math
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE)]

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from inventory import _min, ea_spills, poll_spills, upstream_tables  # noqa: E402  (sets sys.path)

import core  # noqa: E402  (scripts/arrival_sonde_check/core.py)
from dipcast import config  # noqa: E402
from dipcast.model import transport as tr  # noqa: E402
from dipcast.network.rivers import RiverNetwork  # noqa: E402

# Section 4: core's interval-aware rule with turbidity's range and thresholds, set on core by main() only (so an
# import, as the tests make, leaves the ammonium check's values alone).
TURB_MAX = 4000.0
TURB_RULES = {"main": (2.0, 0.5, 3.0), "looser": (1.0, 0.25, 2.0), "stricter": (5.0, 1.0, 5.0)}
DRY_K, DRY_K_SENS = 1.2, (1.1, 1.5)
Q_AT_T0_H = 2.0
Q50_MIN_DAYS = 200
SEED, DRAWS = 20261214, 2000
MIN_RISES, MIN_SONDES, MIN_RIVERS = 20, 5, 3
LN2 = math.log(2.0)
DOCS = REPO / "docs" / "spill-map-check"


def read_series(path: Path, value_max: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(minutes, values) of the valid readings in a compact readings file, time order, a duplicate keeping the last."""
    if not path.exists():
        return np.array([]), np.array([])
    d = pd.read_csv(path, dtype={"quality": str})
    if d.empty:
        return np.array([]), np.array([])
    t = pd.to_datetime(d["dateTime"], utc=True, errors="coerce")
    ok = t.notna()
    m = ((t[ok] - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(minutes=1)).to_numpy(dtype=np.int64)
    v = pd.to_numeric(d.loc[ok, "value"], errors="coerce").to_numpy(dtype=float)
    q = d.loc[ok, "quality"].fillna("").to_numpy()
    if value_max is not None:
        return core.valid_readings(m, v, q)
    order = np.argsort(m, kind="stable")
    m, v, q = m[order], v[order], np.array([str(x).strip().lower() for x in q[order]])
    last = np.r_[m[1:] != m[:-1], True]
    keep = last & np.isfinite(v) & (v >= 0) & ~np.isin(q, core.BAD_QUALITY)
    return m[keep].astype(float), v[keep]


def interval_min(tm: np.ndarray) -> float:
    return float(np.median(np.diff(tm))) if len(tm) > 2 else float("nan")


def dry(gt, gv, gc, t0: float, h_h: float, k: float) -> bool | None:
    """Section 5: True when the gauge's highest flow in [t0 - 6 h, t0 + H] is at most k x its median in
    [t0 - 30 h, t0 - 6 h); None when either window has under half its expected readings."""
    if not len(gt) or not np.isfinite(gc):
        return None
    a, b = np.searchsorted(gt, [t0 - 30 * 60, t0 - 6 * 60], side="left")
    c = int(np.searchsorted(gt, t0 + h_h * 60, side="right"))
    if b - a < 0.5 * 24 * 60 / gc or c - b < 0.5 * (h_h + 6) * 60 / gc:
        return None
    return bool(gv[b:c].max() <= k * float(np.median(gv[a:b])))


def q_at(gt, gv, t0: float) -> float | None:
    i = int(np.searchsorted(gt, t0, side="right")) - 1
    return float(gv[i]) if i >= 0 and t0 - gt[i] <= Q_AT_T0_H * 60 else None


def jobson_v(area_km2: float, ratio: float) -> float:
    """Section 7: Jobson eq. 14 as transport.reach_velocity codes it, at Q = Q50_PER_KM2 x A x ratio."""
    a, b, c, d = tr.JOBSON
    da = max(area_km2, 1e-3) * 1e6
    qa = tr.QMEAN_PER_KM2 * da / 1e6
    q = tr.Q50_PER_KM2 * da / 1e6 * ratio
    v = a + b * (da ** 1.25 * math.sqrt(9.81) / qa) ** c * (q / qa) ** d * q / da
    return float(np.clip(v, tr.VEL_MIN, tr.VEL_MAX))


def busy(spills: pd.DataFrame, lo: float, hi: float) -> bool:
    """Any of these spills overlaps [lo, hi]."""
    return bool(((spills["start"] <= hi) & (spills["end"] >= lo)).any())


def cluster_key(station_id: str) -> str:
    """Two probes at one place (ids differing only in a last letter) count as one sonde."""
    return station_id[:-1] if station_id[-1:].isalpha() and station_id[:-1][-1:].isdigit() else station_id


def boot(groups: dict, stat, draws: int = DRAWS, seed: int = SEED) -> tuple[float, float, float]:
    """(estimate, lo, hi): stat over all groups, and a 95% percentile interval resampling whole groups."""
    keys = sorted(groups)
    est = stat([groups[k] for k in keys])
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(draws):
        pick = rng.integers(0, len(keys), len(keys))
        v = stat([groups[keys[i]] for i in pick])
        if v is not None and np.isfinite(v):
            vals.append(v)
    if est is None or not vals:
        return (float("nan"),) * 3
    return float(est), float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))


def share_diff(parts):
    """Pooled rise share of events minus pooled rise share of pseudo-starts; parts are (ev_rise, ev_n, bg_rise, bg_n)."""
    er, en, br, bn = (sum(p[i] for p in parts) for i in range(4))
    return None if en == 0 or bn == 0 else er / en - br / bn


def median_of(parts):
    v = [x for p in parts for x in p]
    return float(np.median(v)) if v else None


def mean_of(parts):
    v = [x for p in parts for x in p]
    return float(np.mean(v)) if v else None


def band_diff(parts):
    h = [x for p in parts for x in p[0]]
    c = [x for p in parts for x in p[1]]
    return float(np.mean(h) - np.mean(c)) if h else None


def main(listings: str, readings: str, out_dir: str) -> None:
    from scipy.stats import theilslopes   # with scikit-learn

    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    core.VALUE_MAX, core.RULES = TURB_MAX, TURB_RULES
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    if (out / "read.json").exists():
        raise SystemExit("read.json exists: the read runs once")
    rdir = Path(readings)
    st = pd.read_csv(DOCS / "stations.csv", dtype=str).set_index("station_id")
    ev_stated = pd.read_csv(DOCS / "events.csv")
    pairs = pd.read_csv(DOCS / "pairs.csv")
    plan = pd.read_csv(DOCS / "plan.csv")
    fetched = {r.file for r in plan.itertuples()}
    up_len = {(r.station_id, r.site_id): (r.overflow_upstream_m, r.sonde_upstream_m) for r in pairs.itertuples()}

    # Spill sources and windows, rebuilt as inventory.py builds them.
    poll, poll_first, poll_now, _ = poll_spills()
    src = {"ea": ea_spills(), "poll": poll}
    win = {"ea": (_min(pd.Timestamp("2024-01-01", tz="UTC")) + 48 * 60, _min(pd.Timestamp("2025-12-31", tz="UTC")) + 1440),
           "poll": (_min(poll_first) + 48 * 60, _min(poll_now))}
    monitored = {k: set(v["site_id"]) for k, v in src.items()}
    net = RiverNetwork.load()
    overflows = pd.read_parquet(config.PROCESSED / "overflows.parquet")

    a = ev_stated[(ev_stated["tier"] == "A")].copy()
    a = a[a.apply(lambda r: f"turb_{r.source}_{st.loc[r.station_id, 'measure']}" in fetched, axis=1)]
    rows, pseudo_rows = [], []
    flows: dict[str, tuple] = {}
    for sid, evs in a.groupby("station_id"):
        s = st.loc[sid]
        up, timing, why_out, _ = upstream_tables(net, overflows, monitored["ea"] | monitored["poll"],
                                                 float(s["lon"]), float(s["lat"]), s["river"] if isinstance(s["river"], str) else None)
        assert why_out is None, (sid, why_out)
        fm = s["flow_measure"]
        if fm not in flows:
            parts = [read_series(rdir / f"flow_{k}_{fm}.csv") for k in ("ea", "poll")]
            gt = np.concatenate([p[0] for p in parts]); gv = np.concatenate([p[1] for p in parts])
            o = np.argsort(gt, kind="stable"); gt, gv = gt[o], gv[o]
            e24 = (gt >= _min(pd.Timestamp("2024-01-01", tz="UTC"))) & (gt < _min(pd.Timestamp("2026-01-01", tz="UTC")))
            days = len(np.unique((gt[e24] // 1440).astype(int)))
            q50 = float(np.median(gv[e24])) if days >= Q50_MIN_DAYS else None
            flows[fm] = (gt, gv, interval_min(gt[e24]) if e24.sum() > 2 else interval_min(gt), q50, days)
        gt, gv, gc, q50, _ = flows[fm]
        for k, evk in evs.groupby("source"):
            tm, tv = read_series(rdir / f"turb_{k}_{s['measure']}.csv", value_max=4000.0)
            spk = src[k][src[k]["site_id"].isin(set(up["site_id"]))]
            # The events again, by the same rule, to check the inventory (no reading involved).
            sp_d = spk.merge(up[["site_id", "d_m"]], on="site_id")
            again = core.find_events(sp_d)
            assert set(evk["t0"]).issubset(set(again["t0"].astype(int))), (sid, k)
            for e in evk.itertuples():
                det = {r: core.detect_c(tm, tv, float(e.t0), e.h_h, r) for r in core.RULES}
                m = det["main"]
                c = m.get("c")
                too_near = c is not None and e.d_m < core.D_MIN_BY_CADENCE[c]
                ou, su = up_len[(sid, e.site_id)]
                area = (tr.catchment_km2(ou) + tr.catchment_km2(max(su, ou))) / 2.0
                q0 = q_at(gt, gv, float(e.t0)) if len(gt) else None
                v_q = jobson_v(area, q0 / q50) if (q0 is not None and q50) else None
                row = {"source": k, "station_id": sid, "sonde": cluster_key(sid), "river": str(s["river"]).lower(),
                       "site_id": e.site_id, "t0_utc": e.t0_utc, "d_km": round(e.d_m / 1000, 2), "h_h": round(e.h_h, 2),
                       "spill_h": round((e.end - e.t0) / 60, 3), "c_min": c,
                       "status": "too near" if too_near else m["status"],
                       "lag_h": m.get("lag_h"), "peak_lag_h": m.get("peak_lag_h"),
                       "status_looser": det["looser"]["status"], "lag_looser_h": det["looser"].get("lag_h"),
                       "status_stricter": det["stricter"]["status"], "lag_stricter_h": det["stricter"].get("lag_h"),
                       "b_ntu": m.get("b"), "theta_ntu": m.get("theta"),
                       "t_02_h": e.d_m / 0.2 / 3600, "v_q": v_q, "t_q_h": None if v_q is None else e.d_m / v_q / 3600,
                       "v_j50": jobson_v(area, 1.0), "t0": int(e.t0)}
                row["t_j50_h"] = e.d_m / row["v_j50"] / 3600
                for kk in (DRY_K, *DRY_K_SENS):
                    row[f"dry_{kk}"] = dry(gt, gv, gc, float(e.t0), e.h_h, kk)
                rows.append(row)
            # Section 6: pseudo-starts at this sonde and source, dry with H_s.
            mine = [r for r in rows if r["station_id"] == sid and r["source"] == k and r["dry_1.2"]]
            if not mine:
                continue
            h_s = float(np.median([r["h_h"] for r in mine]))
            lo = max(win[k][0], _min(pd.Timestamp(s[f"{k}_from"], tz="UTC")) + 30 * 60)
            hi = min(win[k][1], _min(pd.Timestamp(s[f"{k}_to"], tz="UTC")) + 1440)
            t = math.ceil(lo / 360) * 360
            while t + 72 * 60 <= hi:
                if not busy(spk, t - 48 * 60, t + 72 * 60):
                    dd = {kk: dry(gt, gv, gc, float(t), h_s, kk) for kk in (DRY_K, *DRY_K_SENS)}
                    p_s = {r: core.detect_c(tm, tv, float(t), h_s, r) for r in core.RULES}
                    p72 = core.detect_c(tm, tv, float(t), 72.0, "main")
                    pseudo_rows.append({"source": k, "station_id": sid, "sonde": cluster_key(sid), "t0": t, "h_s": h_s,
                                        **{f"dry_{kk}": v for kk, v in dd.items()},
                                        **{f"status_{r}": p_s[r]["status"] for r in core.RULES},
                                        "lag_h": p_s["main"].get("lag_h"),
                                        "status_72": p72["status"], "lag_72_h": p72.get("lag_h")})
                t += 360
    ev = pd.DataFrame(rows)
    ps = pd.DataFrame(pseudo_rows, columns=["source", "station_id", "sonde", "t0", "h_s",
                                            *[f"dry_{kk}" for kk in (DRY_K, *DRY_K_SENS)],
                                            *[f"status_{r}" for r in core.RULES], "lag_h", "status_72", "lag_72_h"])
    ev.drop(columns=["t0"]).to_csv(out / "events-read.csv", index=False)
    res = {"run_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "tier_a_events_fetched": len(ev),
           "pseudo_starts": len(ps)}

    def figures(evs: pd.DataFrame, pss: pd.DataFrame, status_col="status", lag_col="lag_h", pstatus="status_main") -> dict:
        verd = evs[evs[status_col].isin(["rise", "no rise"])]
        rises = verd[verd[status_col] == "rise"]
        f = {"events_by_outcome": evs[status_col].value_counts().to_dict(),
             "with_verdict": len(verd), "rises": len(rises), "sondes_with_rise": rises["sonde"].nunique(),
             "rivers_with_rise": rises["river"].nunique(), "sondes_with_verdict": verd["sonde"].nunique()}
        sondes = sorted(set(verd["sonde"]))
        pv = pss[pss["sonde"].isin(sondes) & pss[pstatus].isin(["rise", "no rise"])]
        f["pseudo_with_verdict"] = len(pv); f["pseudo_rises"] = int((pv[pstatus] == "rise").sum())
        g1 = {s: (int((verd[verd.sonde == s][status_col] == "rise").sum()), int((verd.sonde == s).sum()),
                  int((pv[pv.sonde == s][pstatus] == "rise").sum()), int((pv.sonde == s).sum())) for s in sondes}
        f["share_events"] = len(rises) / len(verd) if len(verd) else None
        f["share_pseudo"] = len(pv[pv[pstatus] == "rise"]) / len(pv) if len(pv) else None
        f["D1_diff"] = boot(g1, share_diff) if sondes else None
        f["D1_seen"] = bool(f["D1_diff"] and f["D1_diff"][1] > 0)
        f["enough"] = bool(f["D1_seen"] and len(rises) >= MIN_RISES and rises["sonde"].nunique() >= MIN_SONDES
                           and rises["river"].nunique() >= MIN_RIVERS)
        if len(rises):
            lag = np.maximum(rises[lag_col].to_numpy(float), rises["c_min"].to_numpy(float) / 120.0)
            x = np.log(lag / rises["t_02_h"].to_numpy(float))
            g2 = {s: list(x[rises["sonde"].to_numpy() == s]) for s in sorted(set(rises["sonde"]))}
            f["D2_median_ln_ratio"] = boot(g2, median_of)
            f["D2_median_ratio"] = [math.exp(v) for v in f["D2_median_ln_ratio"]]
            lo, hi = f["D2_median_ln_ratio"][1:]
            f["D2"] = ("within a factor of two" if lo >= -LN2 and hi <= LN2 else
                       "wrong by more than two" if lo > LN2 or hi < -LN2 else "not settled")
            rq = rises[rises["t_q_h"].notna()]
            if len(rq):
                lq = np.maximum(rq[lag_col].to_numpy(float), rq["c_min"].to_numpy(float) / 120.0)
                dlt = np.abs(np.log(lq / rq["t_q_h"].to_numpy(float))) - np.abs(np.log(lq / rq["t_02_h"].to_numpy(float)))
                g3 = {s: list(dlt[rq["sonde"].to_numpy() == s]) for s in sorted(set(rq["sonde"]))}
                f["D3_rises_with_tq"] = len(rq)
                f["D3_mean_abs_log_err_diff"] = boot(g3, mean_of)
                lo, hi = f["D3_mean_abs_log_err_diff"][1:]
                f["D3"] = "better" if hi < 0 else "worse" if lo > 0 else "no difference shown"
                f["abs_log_err_mean"] = {"r02": float(np.mean(np.abs(np.log(lq / rq["t_02_h"].to_numpy(float))))),
                                         "rq": float(np.mean(np.abs(np.log(lq / rq["t_q_h"].to_numpy(float))))),
                                         "rj50": float(np.mean(np.abs(np.log(lq / rq["t_j50_h"].to_numpy(float)))))}
                f["v_q_median_ms"] = float(rq["v_q"].median())
            f["lag_h_quartiles"] = [float(v) for v in np.quantile(rises[lag_col], [0.25, 0.5, 0.75])]
            f["t02_h_quartiles"] = [float(v) for v in np.quantile(rises["t_02_h"], [0.25, 0.5, 0.75])]
            if len(rises) >= 3:
                sl = theilslopes(rises[lag_col].to_numpy(float), rises["d_km"].to_numpy(float))
                f["lag_on_distance_h_per_km"] = [float(sl[0]), float(sl[2]), float(sl[3])]
            if "peak_lag_h" in rises:
                f["peak_lag_h_median"] = float(rises["peak_lag_h"].median())
        # Chance's own D2 figure: pseudo-start rises against the sonde's median T_0.2.
        t02 = verd.groupby("sonde")["t_02_h"].median()
        pr = pv[pv[pstatus] == "rise"]
        if len(pr):
            xp = np.log(np.maximum(pr["lag_h"].to_numpy(float), 0.25) / pr["sonde"].map(t02).to_numpy(float))
            f["D2_on_pseudo_rises_median_ratio"] = math.exp(float(np.median(xp)))
        return f

    def bands(evs: pd.DataFrame, pss: pd.DataFrame, rule_col: str) -> dict:
        """Section 9: share of events whose onset lies in the drawn band, minus chance at the same sonde."""
        verd = evs[evs["status"].isin(["rise", "no rise"]) & evs[rule_col].notna()]
        g = {}
        for r in verd.itertuples():
            c_h = r.c_min / 60.0
            t_r = getattr(r, rule_col)
            lo, hi = t_r - c_h, min(t_r + r.spill_h + c_h, r.h_h)
            hit = float(r.status == "rise" and lo <= r.lag_h <= hi)
            p = pss[(pss.station_id == r.station_id) & (pss.source == r.source)
                    & pss["status_72"].isin(["rise", "no rise"])]
            if not len(p):
                continue
            lp = p["lag_72_h"].to_numpy(float)
            ch = float(np.mean((p["status_72"].to_numpy() == "rise") & (lp >= lo) & (lp <= hi)))
            g.setdefault(r.sonde, ([], []))
            g[r.sonde][0].append(hit); g[r.sonde][1].append(ch)
        hits = [x for v in g.values() for x in v[0]]
        chance = [x for v in g.values() for x in v[1]]
        return {"events": len(hits), "hit_share": float(np.mean(hits)) if hits else None,
                "chance_share": float(np.mean(chance)) if chance else None, "difference": boot(g, band_diff) if g else None}

    dry_ev = ev[ev["dry_1.2"] == True]  # noqa: E712
    dry_ps = ps[ps["dry_1.2"] == True] if len(ps) else ps  # noqa: E712
    res["dry_rule_counts"] = {str(k): int(v) for k, v in ev["dry_1.2"].value_counts(dropna=False).items()}
    res["deciding"] = figures(dry_ev, dry_ps)
    res["by_source"] = {k: figures(dry_ev[dry_ev.source == k], dry_ps[dry_ps.source == k]) for k in ("ea", "poll")}
    res["bands"] = {rc: bands(dry_ev, dry_ps, rc) for rc in ("t_02_h", "t_q_h", "t_j50_h")}
    res["sensitivity"] = {
        **{f"dry_{kk}": figures(ev[ev[f"dry_{kk}"] == True], ps[ps[f"dry_{kk}"] == True]) for kk in DRY_K_SENS},  # noqa: E712
        "looser": figures(dry_ev, dry_ps, "status_looser", "lag_looser_h", "status_looser"),
        "stricter": figures(dry_ev, dry_ps, "status_stricter", "lag_stricter_h", "status_stricter"),
    }
    # All events, wet or dry, against all pseudo-starts (no dry filter on either).
    res["all_weather"] = figures(ev, ps)
    dv = dry_ev[dry_ev.status.isin(["rise", "no rise"])]
    cut = pd.cut(dv["spill_h"], [-1, 1, 6, 1e9], labels=["under 1 h", "1 to 6 h", "6 h or more"])
    res["by_spill_length"] = {str(k): {"rises": int((g.status == "rise").sum()), "with_verdict": len(g)}
                              for k, g in dv.groupby(cut, observed=False)}
    per = []
    for s, g in ev.groupby("sonde"):
        d = g[g["dry_1.2"] == True]  # noqa: E712
        per.append({"sonde": s, "river": g["river"].iloc[0], "events": len(g), "dry": len(d),
                    "dry_rises": int((d.status == "rise").sum()),
                    "dry_verdicts": int(d.status.isin(["rise", "no rise"]).sum()),
                    "interval_min": None if g["c_min"].dropna().empty else float(g["c_min"].dropna().median())})
    res["per_sonde"] = per
    res["flow_gauges"] = {fm: {"q50": v[3], "days_2024_25": v[4], "interval_min": v[2]} for fm, v in flows.items()}
    (out / "read.json").write_text(json.dumps(res, indent=1, default=lambda o: None if o is None else str(o)) + "\n")
    print(json.dumps({k: res[k] for k in ("tier_a_events_fetched", "pseudo_starts", "dry_rule_counts", "deciding")},
                     indent=1, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:])
