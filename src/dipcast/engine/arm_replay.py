"""Offline replay of the engine's weather arms at production's past issue times (Ethan, 16 Dec 2026: "a reproducible
offline four-arm replay with issue-time, fallback and calibration diagnostics"). Research only: it reads a copy of
the forecast log and the public archives, and writes files under its own output folder. It never touches the live
state, the published forecasts or the engine switch.

The four arms (WX-CANDIDATES v1, docs/ENGINE-SHADOW-TRIAL-2026-12.md section 11):

  ref   production as published: the logged decision forecast (forecast_overflows.p_cal), the latest issued by
        08:00 local (forecast_log.select_decision_forecasts). Open-Meteo's past forecasts cannot be fetched from
        here, so this arm is the log, not a rerun
  gfs   B0, aifs C1, mm4 C2: production's spill model, lead calibration and Scottish map (forecast.spill_probabilities,
        calibrate_by_lead, scotland_trial.calibrate) on each arm's rain (wx.arms_at), at the same issue time as the
        logged forecast, for the same overflows

Issue time: one per issue day, the latest issued_at among that day's decision rows (they all come from one build,
within about two minutes). Each provider's run is the newest whose archived records were all published (object
Last-Modified) by then, the live rule; the archives keep the original upload times (checked 16 Dec 2026 on GFS,
GEFS, IFS and AIFS objects from Sep and Oct 2026). So a candidate never sees a run that production could not have had.

Unit of scoring: one overflow, one target day, one lead, scored by the same rules as the Accuracy page
(forecast_log.verify_live): the overflow-day must have enough feed coverage to support a "no spill" verdict, and a
recorded discharge that day is a spill. Arms are compared only on rows where every arm has a figure (paired), and
intervals come from resampling whole issue days, because one day's weather moves every overflow together.

Window: issue days from 29 Sep 2026, when the logged spill model and calibration hashes (spill=808da63d, cal=9b3cc24c)
first match the files in this repository, so the arms run the model production ran.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

TZ = "Europe/London"
LEADS = (0, 1, 2, 3)
ARMS = ("ref", "gfs", "aifs", "mm4")
FIRST_DAY = pd.Timestamp("2026-09-29").date()   # first issue day whose logged model hashes match this repository
SPILL_HASH, CAL_HASH = "808da63d", "9b3cc24c"
PROVIDERS = ("gfs", "gefs", "ifs", "aifs")


# --- issue times --------------------------------------------------------------------------------------------------

def issue_times(ref: pd.DataFrame) -> pd.DataFrame:
    """One row per issue day: the replay's issue time (latest decision issue that day), the spread of the day's
    decision issues in seconds, and how many overflows were forecast."""
    r = ref[ref["before_cutoff"]] if "before_cutoff" in ref else ref
    t = pd.to_datetime(r["issued_at"], utc=True)
    g = r.assign(_t=t).groupby("issue_day")
    out = g.agg(issued_at=("_t", "max"), first=("_t", "min"), n_overflows=("site_id", "nunique")).reset_index()
    out["spread_s"] = (out["issued_at"] - out["first"]).dt.total_seconds()
    return out.drop(columns="first").sort_values("issue_day").reset_index(drop=True)


def provider_times(issued_at, arms: dict) -> list[dict]:
    """For each provider and arm: the run used, when it was published, and the run's age at the issue (hours)."""
    t = pd.Timestamp(issued_at).tz_convert("UTC")
    rows = []
    for name, v in arms.get("_providers", {}).items():
        cyc = pd.Timestamp(v["cycle"]) if v.get("cycle") not in (None, "None") else None
        pub = pd.Timestamp(v["published"]) if v.get("published") not in (None, "None") else None
        rows.append({"kind": "provider", "name": name, "state": v.get("state"),
                     "cycle": None if cyc is None else cyc.isoformat(),
                     "published": None if pub is None else pub.isoformat(),
                     "run_age_h": None if cyc is None else round((t - cyc).total_seconds() / 3600, 2),
                     "publish_lag_h": None if cyc is None or pub is None else round((pub - cyc).total_seconds() / 3600, 2),
                     "margin_h": None if pub is None else round((t - pub).total_seconds() / 3600, 2)})
    for arm in ("gfs", "aifs", "mm4"):
        a = arms.get(arm) or {}
        rows.append({"kind": "arm", "name": arm, "state": a.get("state"),
                     "cycle": None if a.get("cycle") is None else pd.Timestamp(a["cycle"]).isoformat(),
                     "published": None if a.get("published") is None else pd.Timestamp(a["published"]).isoformat()})
    return rows


# --- the arms' spill probabilities --------------------------------------------------------------------------------

def overflow_table(site_ids) -> pd.DataFrame:
    """The overflows (forecast._overflows: the table the build reads) for these ids, one row each."""
    from dipcast.model import forecast as fc
    ov = fc._overflows()
    ov = ov[ov["site_id"].isin(set(site_ids))]
    return ov.drop_duplicates("site_id").reset_index(drop=True)


def arm_probabilities(ov: pd.DataFrame, issued_at, arms: dict, model) -> pd.DataFrame:
    """Long frame: site_id, target_day, lead, arm, p_raw, p_cal (NaN where the arm had no rain for the cell or
    day), from production's own steps on each arm's rain. Day 0 is the issue's local day, as in day_grid."""
    from dipcast import scotland_trial
    from dipcast.engine import gfs
    from dipcast.ingest.rainfall import cells_for_sites
    from dipcast.model import forecast as fc
    local = pd.Timestamp(issued_at).tz_convert(TZ)
    days = fc.day_grid(local, 0, len(LEADS) - 1)
    cells = cells_for_sites(ov["lat"], ov["lon"])
    parts = []
    for arm in ("gfs", "aifs", "mm4"):
        res = arms.get(arm) or {}
        shape = (len(ov), len(days))
        if res.get("grid") is None:
            p_raw, p = np.full(shape, np.nan), np.full(shape, np.nan)
        else:
            p_raw, avail = fc.spill_probabilities(ov, days, model, rain=gfs.rain_frame(res, cells))
            p = scotland_trial.calibrate(fc.calibrate_by_lead(p_raw, first_lead=0), p_raw, ov)
            p_raw, p = np.where(avail, p_raw, np.nan), np.where(avail, p, np.nan)
        for j, d in enumerate(days):
            parts.append(pd.DataFrame({"site_id": ov["site_id"].to_numpy(), "target_day": d.date(), "lead": j,
                                       "arm": arm, "p_raw": p_raw[:, j], "p_cal": p[:, j]}))
    return pd.concat(parts, ignore_index=True)


def run_day(row: pd.Series, ref: pd.DataFrame, out: Path, model, fetch: dict | None = None,
            max_seconds: float = 900.0) -> dict:
    """Replay one issue day: fetch the arms as of its issue time, run the spill model, write ov/<day>.parquet and
    issue/<day>.json. Skips a day already written (the run is resumable)."""
    from dipcast.engine import gfs, wx
    day = pd.Timestamp(row["issue_day"]).date()
    f_ov, f_is = out / "ov" / f"{day}.parquet", out / "issue" / f"{day}.json"
    if f_ov.exists() and f_is.exists():
        return {"day": str(day), "skipped": True}
    f_ov.parent.mkdir(parents=True, exist_ok=True)
    f_is.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    gfs.reset_ledger()
    t = pd.Timestamp(row["issued_at"]).tz_convert("UTC")
    until = (pd.Timestamp(day) + pd.Timedelta(days=len(LEADS))).tz_localize(TZ)   # the whole last local day
    arms = wx.arms_at(t, until, fetch=fetch, max_seconds=max_seconds)
    t_fetch = time.monotonic() - t0
    sites = ref.loc[ref["issue_day"] == row["issue_day"], "site_id"].unique()
    ov = overflow_table(sites)
    p = arm_probabilities(ov, t, arms, model)
    p.to_parquet(f_ov, index=False)
    info = {"issue_day": str(day), "issued_at": t.isoformat(), "n_overflows_logged": int(len(sites)),
            "n_overflows_found": int(len(ov)), "spread_s": float(row.get("spread_s", 0.0)),
            "times": provider_times(t, arms), "ledger": dict(gfs.LEDGER),
            "seconds": {"fetch": round(t_fetch, 1), "total": round(time.monotonic() - t0, 1)}}
    f_is.write_text(json.dumps(info, indent=1, default=str))
    return info


# --- scoring ------------------------------------------------------------------------------------------------------

def load_arms(out: Path) -> pd.DataFrame:
    """Every replayed day's arm probabilities, wide: site_id, issue_day, target_day, lead, p_gfs, p_aifs, p_mm4."""
    files = sorted((out / "ov").glob("*.parquet"))
    if not files:
        return pd.DataFrame()
    parts = []
    for f in files:
        d = pd.read_parquet(f)
        d["issue_day"] = pd.Timestamp(f.stem).date()
        parts.append(d)
    a = pd.concat(parts, ignore_index=True)
    w = a.pivot_table(index=["site_id", "issue_day", "target_day", "lead"], columns="arm", values="p_cal",
                      dropna=False).reset_index()
    w.columns = [c if c in ("site_id", "issue_day", "target_day", "lead") else f"p_{c}" for c in w.columns]
    return w


def scored_frame(fc: pd.DataFrame, hist: pd.DataFrame, cov_all: pd.DataFrame, poll_log: pd.DataFrame | None,
                 ov_path: Path | None = None) -> tuple[pd.DataFrame, dict]:
    """The rows the Accuracy page would score (forecast_log.verify_live's rules, in its order): decision rows by the
    deadline, overflow-days with coverage, a current feed and observations; y = a recorded discharge that day;
    p_clim = the overflow's long-run daily rate. Returns the rows and the counts dropped at each rule."""
    from dipcast import forecast_log as fl
    fc = fc[fc["before_cutoff"]].copy() if "before_cutoff" in fc else fc.copy()
    n0 = len(fc)
    obs_from = fl.observations_from(cov_all)
    not_current = fl.not_current_days(hist, poll_log)
    keys = fc[["site_id", "target_day"]].rename(columns={"target_day": "day"})
    fc["reason"] = fl.uncovered_reasons(keys, fl.coverage_checks(cov_all), not_current, obs_from).to_numpy()
    dropped = {r: int((fc["reason"] == r).sum()) for r in fl.UNCOVERED_REASONS}
    fc = fc[fc["reason"].isna()].drop(columns="reason")
    obs = fl.observed_spill_days(hist).assign(y=1)
    fc = fc.merge(obs, left_on=["site_id", "target_day"], right_on=["site_id", "day"], how="left").drop(columns="day")
    fc["y"] = fc["y"].fillna(0).astype(int)
    fc["p_clim"] = fl._site_climatology(fc["site_id"], ov_path)
    return fc.reset_index(drop=True), {"candidates": n0, "uncovered": dropped, "scored": len(fc)}


def auc(y: np.ndarray, p: np.ndarray) -> float | None:
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, p)) if 0 < y.mean() < 1 else None


def reliability(y: np.ndarray, p: np.ndarray, edges=(0, .02, .05, .1, .2, .3, .5, .7, 1.0001)) -> list[dict]:
    """Mean forecast against observed rate in fixed probability bins (fixed so arms share them)."""
    b = np.digitize(p, edges[1:-1])
    out = []
    for k in range(len(edges) - 1):
        m = b == k
        if m.any():
            out.append({"bin": f"{edges[k]:.2f}-{min(edges[k + 1], 1):.2f}", "n": int(m.sum()),
                        "mean_forecast": float(p[m].mean()), "observed": float(y[m].mean())})
    return out


def _day_boot(days: np.ndarray, d: np.ndarray, reps: int = 2000, seed: int = 0) -> tuple[float, float]:
    """95% interval for the mean of d, resampling whole issue days."""
    rng = np.random.default_rng(seed)
    u, inv = np.unique(days, return_inverse=True)
    s = np.bincount(inv, weights=d)
    n = np.bincount(inv)
    draws = rng.integers(0, len(u), size=(reps, len(u)))
    m = s[draws].sum(1) / n[draws].sum(1)
    return float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def lead_group(lead: int) -> str:
    return {0: "lead 0", 1: "lead 1"}.get(int(lead), "leads 2-3")


def compare(scored: pd.DataFrame, reps: int = 2000) -> dict:
    """Per lead group and arm, on rows where all four arms have a figure: Brier, skill against climatology, AUC,
    mean forecast, reliability; and each candidate's Brier minus production's with a day-resampled interval
    (negative = the candidate is better)."""
    cols = {a: ("p_cal" if a == "ref" else f"p_{a}") for a in ARMS}
    s = scored.dropna(subset=list(cols.values())).copy()
    s["group"] = s["lead"].map(lead_group)
    out = {"n_paired": len(s), "n_unpaired": int(len(scored) - len(s)), "groups": {}}
    for gname in ("lead 0", "lead 1", "leads 2-3", "all"):
        g = s if gname == "all" else s[s["group"] == gname]
        if g.empty:
            continue
        y = g["y"].to_numpy()
        clim = float(np.mean((g["p_clim"].to_numpy() - y) ** 2))
        days = pd.to_datetime(g["issue_day"]).to_numpy().astype("datetime64[D]").astype(int)
        block = {"n": len(g), "issue_days": int(len(np.unique(days))), "base_rate": float(y.mean()),
                 "climatology_brier": clim, "arms": {}}
        ref_err = (g[cols["ref"]].to_numpy() - y) ** 2
        for a, c in cols.items():
            p = g[c].to_numpy()
            err = (p - y) ** 2
            r = {"brier": float(err.mean()), "skill_vs_climatology": float(1 - err.mean() / clim) if clim else None,
                 "auc": auc(y, p), "mean_forecast": float(p.mean()), "reliability": reliability(y, p)}
            if a != "ref":
                d = err - ref_err
                lo, hi = _day_boot(days, d, reps)
                r["brier_minus_ref"] = float(d.mean())
                r["brier_minus_ref_ci95"] = [lo, hi]
                r["brier_change_pct"] = float(100 * d.mean() / ref_err.mean()) if ref_err.mean() else None
            block["arms"][a] = r
        out["groups"][gname] = block
    return out


def fallback_table(arms_long: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    """Per arm and lead group, over the logged decision rows: own (the candidate has a figure), fallback (the
    candidate ran but had no rain for the cell or day, or no run published in time, so production's figure would
    stand) and not_replayed (the overflow is not in the replay's overflow table, which is today's, so it was never
    run: a limit of the replay, not of the candidate)."""
    w = ref[["site_id", "issue_day", "target_day", "lead"]].merge(arms_long.assign(_in=True), how="left",
                                                                  on=["site_id", "issue_day", "target_day", "lead"])
    w["group"] = w["lead"].map(lead_group)
    ran = w["_in"].fillna(False).astype(bool)
    rows = []
    for a in ("gfs", "aifs", "mm4"):
        c = f"p_{a}"
        if c not in w:
            continue
        for gname, g in w.groupby("group"):
            r = ran[g.index]
            own = int(g[c].notna().sum())
            rows.append({"arm": a, "group": gname, "rows": len(g), "own": own, "fallback": int(r.sum()) - own,
                         "not_replayed": int((~r).sum()), "own_share_of_replayed": own / r.sum() if r.sum() else None})
    return pd.DataFrame(rows)


def issue_table(out: Path) -> pd.DataFrame:
    """One row per replayed day and provider: run, publication, run age and the margin before the issue."""
    rows = []
    for f in sorted((out / "issue").glob("*.json")):
        d = json.loads(f.read_text())
        for r in d["times"]:
            rows.append({"issue_day": d["issue_day"], "issued_at": d["issued_at"], **r})
    return pd.DataFrame(rows)


# --- intention-to-publish scoring, storm periods and missing inputs (prospective plan, docs/ENGINE-WX-PROSPECTIVE-2026-12.md)

def composite(scored: pd.DataFrame, arm: str) -> pd.Series:
    """What would have been published had the candidate replaced production: the candidate's figure where it has
    one, production's where it has none (no run in time, no rain for the cell, or the row was never replayed)."""
    return scored[f"p_{arm}"].where(scored[f"p_{arm}"].notna(), scored["p_cal"])


def compare_published(scored: pd.DataFrame, arms=("gfs", "aifs", "mm4"), reps: int = 2000, mask=None) -> dict:
    """Every scored decision row, none dropped: each candidate as published (composite) against production. A row
    where the candidate fell back scores the same for both, so missing inputs and unreplayed rows count against the
    candidate's gain instead of leaving the comparison. `mask` restricts to a subset (storm days, say)."""
    s = scored if mask is None else scored[mask]
    s = s.assign(group=s["lead"].map(lead_group))
    out = {"n": len(s), "groups": {}}
    for gname in ("lead 0", "lead 1", "leads 2-3", "all"):
        g = s if gname == "all" else s[s["group"] == gname]
        if g.empty:
            continue
        y = g["y"].to_numpy()
        days = pd.to_datetime(g["issue_day"]).to_numpy().astype("datetime64[D]").astype(int)
        ref_err = (g["p_cal"].to_numpy() - y) ** 2
        block = {"n": len(g), "issue_days": int(len(np.unique(days))), "base_rate": float(y.mean()),
                 "ref_brier": float(ref_err.mean()), "arms": {}}
        for a in arms:
            own = g[f"p_{a}"].notna()
            p = composite(g, a).to_numpy()
            d = (p - y) ** 2 - ref_err
            lo, hi = _day_boot(days, d, reps)
            block["arms"][a] = {"own_share": float(own.mean()), "brier": float(((p - y) ** 2).mean()),
                                "brier_change_pct": float(100 * d.mean() / ref_err.mean()) if ref_err.mean() else None,
                                "brier_minus_ref": float(d.mean()), "brier_minus_ref_ci95": [lo, hi],
                                "auc": auc(y, p), "mean_forecast": float(p.mean())}
        out["groups"][gname] = block
    return out


def chain_daily_rain(days, cells: list[tuple[float, float]]) -> pd.Series:
    """Mean rain (mm) over `cells` on each UTC day, from the GFS 6-hour chain in the engine cache (f006 of the 00,
    06, 12 and 18z cycles: the first six hours of each run, the nearest GFS gives to observed rain). NaN for a day
    with any of its four records missing. Reads the cache only, never the network."""
    from dipcast.engine import gfs
    lat = np.array([c[0] for c in cells], dtype=float)
    lon = np.array([c[1] for c in cells], dtype=float)
    out = {}
    for d in pd.to_datetime(list(days)):
        tot = 0.0
        for h in (0, 6, 12, 18):
            c = pd.Timestamp(d.date()).tz_localize("UTC") + pd.Timedelta(hours=h)
            f = gfs.cache_dir() / f"{c:%Y%m%d%H}_f006.npy"
            if not f.exists():
                tot = np.nan
                break
            tot += float(gfs._bilinear(np.load(f), lat, lon).mean())
        out[d.date()] = tot
    return pd.Series(out, name="chain_rain_mm")


def storm_days(rain: pd.Series, threshold: float, min_run: int = 2) -> pd.DataFrame:
    """Each day's rain, whether it is a storm day (rain at or above `threshold`), and whether it sits in a run of at
    least `min_run` consecutive storm days (a storm period)."""
    r = rain.sort_index()
    storm = r >= threshold
    days = pd.to_datetime(pd.Series(r.index))
    run_id = (storm.to_numpy() != np.r_[False, storm.to_numpy()[:-1]]).cumsum()
    gap = days.diff().dt.days.fillna(1).to_numpy() > 1          # a missing day breaks a run
    run_id = (run_id + np.cumsum(gap) * 10_000)
    size = pd.Series(run_id).map(pd.Series(run_id[storm.to_numpy()]).value_counts()).fillna(0).to_numpy()
    return pd.DataFrame({"day": r.index, "rain_mm": r.to_numpy(), "storm": storm.to_numpy(),
                         "storm_period": storm.to_numpy() & (size >= min_run)})
