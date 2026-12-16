"""The overflow half of the engine's end-to-end weather pipelines: production's own spill model, lead calibration and
transport, run again on another provider's rain, at each spot the build forecasts. Shadow only.

Production's exposure (forecast_points.risk) comes from Open-Meteo rain at every upstream overflow. A candidate that
swaps only the rain at the bathing water still inherits it (Ethan, 16 Dec 2026). Here, inside forecast_point, the same
upstream overflows, weights and travel times are run through the same functions with:

  om    production's single-forecast exposure (its own p_prod, before any ensemble headline), and a rerun of these
        steps on production's own rain at the first REPLICA_SPOTS spots, which must give it back (replica())
  gfs   NOAA GFS rain for every overflow cell from the build's one whole-box fetch (gfs.for_build), past month
        included, so no Open-Meteo value enters

Each spot's result waits in RESULTS until the engine's build adapter reads it (build.snapshots). Nothing here
writes a file or changes a figure production returns; it runs only with the engine switch on and inside the trial's
dates, and stops for the rest of the build once its spill-model runs have used BUDGET_S seconds (the one GFS fetch
has its own limit, gfs.MAX_SECONDS: about 146 s from an empty cache, measured 16 Dec, then about 20 s a new cycle).
"""

from __future__ import annotations

import logging
import threading
import time

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

RESULTS: dict = {}
_LOCK = threading.Lock()
BUDGET_S = 180.0
REPLICA_SPOTS = 10
_EMPTY = {"s": 0.0, "spots": 0, "skipped": 0, "replica_spots": 0, "replica_n": 0, "replica_max": 0.0, "replica_over": 0}
_SPENT = dict(_EMPTY)


def enabled(now=None) -> bool:
    from dipcast.engine import build
    if not build.enabled():
        return False
    end = build.trial_end()
    return end is None or pd.Timestamp(now if now is not None else pd.Timestamp.now(tz="UTC")).tz_convert("UTC") < end


def key(lat: float, lon: float) -> tuple[float, float]:
    return round(float(lat), 5), round(float(lon), 5)


def reset() -> None:
    with _LOCK:
        RESULTS.clear()
        _SPENT.clear()
        _SPENT.update(_EMPTY)


def spent() -> dict:
    return dict(_SPENT)


def exposure(ov, days, model, hist, weights, travel, rain) -> tuple[np.ndarray, np.ndarray]:
    """(risk by day, rain-available mask by overflow and day) from `rain` in fetch_forecast's shape, by production's
    own steps (model/forecast.py): spill_probabilities, calibrate_by_lead, scotland_trial.calibrate, combine_daily,
    and no figure where more than MAX_MISSING_SHARE of the transport weight has no rain."""
    from dipcast import scotland_trial
    from dipcast.model import forecast as fc
    p_raw, avail = fc.spill_probabilities(ov, days, model, rain=rain)
    p = scotland_trial.calibrate(fc.calibrate_by_lead(p_raw, first_lead=-hist), p_raw, ov)
    r = fc.combine_daily(p, weights, travel)
    return np.where(fc.missing_share(avail, weights, travel) > fc.MAX_MISSING_SHARE, np.nan, r), avail


def capture(now, lat, lon, ov, days, model, hist, weights, travel, rain, p_prod, avail_single, gfs_fetch=None) -> None:
    """Called by forecast_point (log_to_store only). Never raises into it."""
    if not enabled(now):
        return
    if _SPENT["s"] > BUDGET_S:
        _SPENT["skipped"] += 1
        return
    t0 = time.monotonic()
    try:
        from dipcast.engine import gfs
        from dipcast.ingest.rainfall import cells_for_sites
        from dipcast.model import forecast as fc
        day_list = [pd.Timestamp(d) for d in days]
        out = {"issued_at": pd.Timestamp(now).tz_convert("UTC"), "days": [d.date().isoformat() for d in day_list]}
        if ov.empty:   # no overflow upstream: the exposure does not depend on the weather
            zero = fc.combine_daily(np.zeros((0, len(days))), weights, travel)
            out.update(single=zero, om=zero, gfs=zero, gfs_state="no overflow upstream", cycle=None, published=None,
                       om_stamp=None)
        else:
            single = np.where(fc.missing_share(avail_single, weights, travel) > fc.MAX_MISSING_SHARE, np.nan,
                              fc.combine_daily(p_prod, weights, travel))
            # The single-forecast exposure is production's own arrays (p_prod), so it is used as the om pipeline's
            # exposure directly; the rerun through exposure() is the check that this module's steps are
            # production's, made at the first REPLICA_SPOTS spots of each build to keep the build time down.
            om = single
            if rain is not None and _SPENT["replica_spots"] < REPLICA_SPOTS:
                rerun = exposure(ov, days, model, hist, weights, travel, rain)[0]
                _SPENT["replica_spots"] += 1
                both = np.isfinite(rerun) & np.isfinite(single)
                _SPENT["replica_n"] += int(both.sum())
                _SPENT["replica_max"] = max(_SPENT["replica_max"], float(np.abs(rerun - single)[both].max(initial=0)))
                _SPENT["replica_over"] += int((np.abs(rerun - single)[both] > 1e-9).sum())
            # the whole last local day: the spill model sums each local day's hours
            until = (pd.Timestamp(day_list[-1].date()) + pd.Timedelta(days=1)).tz_localize("Europe/London")
            tf = time.monotonic()
            res = gfs.for_build(now, until, fetch=gfs_fetch)   # once per build; its own time box (gfs.MAX_SECONDS)
            t0 += time.monotonic() - tf                         # so the fetch does not count against BUDGET_S
            if res.get("grid") is None:
                g, state = np.full(len(days), np.nan), res.get("state")
            else:
                frame = gfs.rain_frame(res, cells_for_sites(ov["lat"], ov["lon"]))
                g, state = exposure(ov, days, model, hist, weights, travel, frame)[0], "ok"
            om_stamp = (pd.Timestamp(pd.to_datetime(rain["issued_at"], utc=True).min())
                        if rain is not None and "issued_at" in rain and len(rain) else None)
            out.update(single=single, om=om, gfs=g, gfs_state=state, cycle=res.get("cycle"),
                       published=res.get("published"), om_stamp=om_stamp)
        out["seconds"] = round(time.monotonic() - t0, 3)
        with _LOCK:
            RESULTS[key(lat, lon)] = out
    except Exception as e:  # noqa: BLE001 - a shadow must never fail the forecast
        log.warning("engine exposure skipped at %.4f,%.4f: %s", lat, lon, e)
    finally:
        _SPENT["s"] += time.monotonic() - t0
        _SPENT["spots"] += 1


def lookup(lat: float, lon: float, target_day) -> dict | None:
    """One spot's exposures for one target day: {"single", "om", "gfs", "issued_at", "cycle", "published",
    "gfs_state"}, or None when the spot was not captured."""
    r = RESULTS.get(key(lat, lon))
    if r is None:
        return None
    d = pd.Timestamp(target_day).date().isoformat()
    if d not in r["days"]:
        return None
    j = r["days"].index(d)
    return {"single": float(r["single"][j]), "om": float(r["om"][j]), "gfs": float(r["gfs"][j]),
            "issued_at": r["issued_at"], "cycle": r["cycle"], "published": r["published"], "gfs_state": r["gfs_state"],
            "om_stamp": r.get("om_stamp")}


def replica() -> dict:
    """This module's rerun of production's exposure steps on production's own rain against production's own arrays,
    at the first REPLICA_SPOTS spots of the build: any difference means the GFS run is not production's pipeline."""
    x = spent()
    return {"n": x["replica_n"], "spots_checked": x["replica_spots"], "max_abs_diff": x["replica_max"],
            "n_over_tol": x["replica_over"], "tol": 1e-9, "spots": len(RESULTS), "seconds": round(x["s"], 1),
            "skipped_over_budget": x["skipped"]}
