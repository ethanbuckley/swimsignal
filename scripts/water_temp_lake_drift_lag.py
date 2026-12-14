"""LAKE-TEMP L2 and L3: a pooled drift term and a per-lake lag model (air2water's linear form) for the summer lake
estimate, forward-chained on seen seasons 2013-26: each season scored by arms fitted only on earlier seasons.
Record: docs/WATER-TEMP-LAKES-DRIFT-LAG-2026-12.md (rules pushed as de473ae2 before this script existed).
Development evidence on seen data. Offline: no request is sent. Reads #419's lake features file, the cached daily air
(HadUK 2000-25, ERA5-Land 2026), #902's issued-forecast air at 50 lake cells, the lake observations export and the
frozen live model, all read only and hashed before and after.

    python scripts/water_temp_lake_drift_lag.py score --work <scratch>                 # once
    python scripts/water_temp_lake_drift_lag.py freeze2027 --arm <arm> --work <scratch>  # only for an arm that passed

Set scratch DIPCAST_ROOT and DIPCAST_STATE before running.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (REPO / "src", HERE, HERE / "lake_temp_local_model", HERE / "lake_temperature_eval",
          HERE / "water_temperature_model_eval", HERE / "coastal_c1"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import water_temp_days as wd  # noqa: E402
import water_temp_summer_offsets as c1  # noqa: E402

STATEMENT_COMMIT = "de473ae2"
FEATURES = wd.PRIVATE / "lake-test" / "work" / "features.parquet"
FEATURES_SHA = "fe42bd203ed50251909bab23220547843224177eccd6f03171cfd1befb436dc3"
HADUK = wd.PRIVATE / "work" / "haduk_series.npz"
OM_2026 = wd.PRIVATE / "open-meteo-2026"
DAYS_OUT = Path.home() / "dipcast-scratch" / "water-temp-days"
OBS = REPO / "data" / "research" / "lake_temperature_obs.v1.json"
SCORE_OUT = REPO / "docs" / "WATER-TEMP-LAKES-DRIFT-LAG-2026-12-score.json"
FROZEN_2027 = REPO / "docs" / "WATER-TEMP-LAKES-DRIFT-LAG-2026-12-frozen-2027.json"

FIRST_YEAR = 2000
SCORE_YEARS = (2013, 2026)
LIVE_TRAINED_TO = 2022          # the live model's last training season: 2023-26 is out of sample for it
AIR = ("a1", "a7", "a30")
SEASON_DAYS = 183               # 1 April to 30 September
SOLSTICE_DOY = 172
TAUS = (1, 2, 3, 5, 7, 10, 14, 20, 30, 45, 60, 90)
M_PRIOR = 10.0                  # the class model is worth this many of a lake's own rows
MIN_LAKE_ROWS = 10              # L3 applies at a lake with this many rows in earlier seasons
OWN_TAU_ROWS, OWN_TAU_SEASONS = 30, 3   # a lake with these chooses its own lag
RECENT_SEASONS = 10             # L2b's window
MIN_N = 10                      # lakes used for k
MIN_K_LAKES = 10                # fewer lakes than this in the window: k from all earlier seasons
LARGE_KM2 = 1.0
BAR_GAIN = -0.05                # condition 1: upper end of RMSE(arm) - RMSE(live)
BAR_G90 = 3.0                   # condition 2: upper end of the arm's 9-in-10 error
GATE_GROUPS, GATE_ROWS = 30, 300
SEED, DRAWS = 20261214, 2000
JUDGED = ("L2a", "L2b", "L3")
VARIANTS = ("L3class", "L3mean")
ARMS = (*JUDGED, *VARIANTS)
LEADS = (0, 1, 2, 3, 4)
DEPTH_CLASSES = ("10 m and over", "3 to 10 m", "under 3 m", "no depth")


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def shown(x) -> np.ndarray:
    """What the page shows: a whole degree, not below 0."""
    return np.round(np.maximum(np.asarray(x, float), 0.0))


def kappa(tau: float) -> float:
    return 1.0 - math.exp(-1.0 / float(tau))


def sun(doy) -> np.ndarray:
    """The sun term: a cosine peaking at the June solstice."""
    return np.cos(2 * np.pi * (np.asarray(doy, float) - SOLSTICE_DOY) / 365.25)


def lag_columns(air: np.ndarray, sun_term: np.ndarray, tau: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For series of daily air (rows) from 1 April, the three running columns at each day i (0 = 1 April), n = i + 1
    days after 31 March: D = (1 - k)^n; F_A and F_S, the recursion F(i) = (1 - k) F(i - 1) + k x(i) from F = 0. A gap
    makes F NaN from that day on, so a row after a gap has no L3 value."""
    air = np.atleast_2d(np.asarray(air, float))
    sun_term = np.broadcast_to(np.atleast_2d(np.asarray(sun_term, float)), air.shape)
    k = kappa(tau)
    n = air.shape[1]
    D = np.broadcast_to((1.0 - k) ** np.arange(1, n + 1), air.shape).copy()
    FA = np.empty_like(air)
    FS = np.empty_like(air)
    fa = np.zeros(air.shape[0])
    fs = np.zeros(air.shape[0])
    for i in range(n):
        fa = (1.0 - k) * fa + k * air[:, i]
        fs = (1.0 - k) * fs + k * sun_term[:, i]
        FA[:, i], FS[:, i] = fa, fs
    return D, FA, FS


def design(D, FA, FS) -> np.ndarray:
    """The four columns of L3's linear form: W = W0 D + c (1 - D) + b F_A + s F_S."""
    D = np.asarray(D, float)
    return np.column_stack([D, 1.0 - D, np.asarray(FA, float), np.asarray(FS, float)])


def simulate(air, sun_term, tau: float, beta) -> np.ndarray:
    """The lake model run day by day from W0 on 31 March: W(d) = (1 - k) W(d - 1) + k (c + b A(d) + s S(d))."""
    w0, c, b, s = (float(x) for x in beta)
    k = kappa(tau)
    w, out = w0, []
    for a, x in zip(np.asarray(air, float), np.asarray(sun_term, float)):
        w = (1.0 - k) * w + k * (c + b * a + s * x)
        out.append(w)
    return np.array(out)


def ols(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(np.asarray(X, float), np.asarray(y, float), rcond=None)[0]


def shrunk(X: np.ndarray, y: np.ndarray, beta0: np.ndarray, M: np.ndarray, m: float = M_PRIOR) -> np.ndarray:
    """Least squares pulled towards beta0, as if beta0 were worth m rows like the class's: (X'X + m M)^-1 (X'y + m M b0)."""
    X, y = np.asarray(X, float), np.asarray(y, float)
    return np.linalg.solve(X.T @ X + m * M, X.T @ y + m * M @ np.asarray(beta0, float))


def rmse(e) -> float:
    e = np.asarray(e, float)
    return float(math.sqrt(np.mean(e * e))) if len(e) else float("nan")


def depth_class(depth) -> np.ndarray:
    d = np.asarray(depth, float)
    return np.where(np.isnan(d), "no depth", np.where(d >= 10, "10 m and over", np.where(d >= 3, "3 to 10 m",
                                                                                          "under 3 m")))


def size_band(area) -> np.ndarray:
    a = np.asarray(area, float)
    return np.where(np.isnan(a), "unknown", np.where(a >= LARGE_KM2, "1 km2 and over", "under 1 km2"))


def drift_line(year, res, Y: int) -> tuple[float, float]:
    """L2's line: residual = alpha + beta (year - Y), ordinary least squares, each row weight 1. alpha is the line at Y."""
    x = np.asarray(year, float) - Y
    X = np.column_stack([np.ones_like(x), x])
    a, b = ols(X, np.asarray(res, float))
    return float(a), float(b)


def recent_offsets(group: pd.Series, year: pd.Series, det: pd.Series, Y: int, det_all: pd.Series,
                   group_all: pd.Series) -> dict:
    """L2b's lake offsets: sum / (n + k) of the detrended residuals in seasons Y - 10 to Y - 1; k by C1's rule on that
    window, or on all earlier seasons when fewer than MIN_K_LAKES lakes have MIN_N rows in the window."""
    w = np.asarray(year) >= Y - RECENT_SEASONS
    g, r = group[w], det[w]
    n = g.value_counts()
    if int((n >= MIN_N).sum()) >= MIN_K_LAKES:
        k, source = c1.shrink_k(g, r, MIN_N), "window"
    else:
        k, source = c1.shrink_k(group_all, det_all, MIN_N), "all earlier seasons"
    if not k["between"] > 0:      # no lasting lake offset left to estimate: every offset is zero (k infinite)
        return {"k": float("inf"), "k_source": source, "k_lakes": k["points"], "offsets": {}}
    return {"k": k["k"], "k_source": source, "k_lakes": k["points"], "offsets": c1.point_offsets(g, r, k["k"])}


def fit_l3(group: np.ndarray, cls: np.ndarray, season: np.ndarray, y: np.ndarray, X: dict[float, np.ndarray]) -> dict:
    """L3 fitted on earlier seasons' rows. X maps each tau to that row set's (n, 4) design. Rows with a NaN column are
    left out. Class models by least squares per depth class and tau (class tau: lowest training RMSE, a tie to the
    shorter); a lake with MIN_LAKE_ROWS rows gets its four coefficients shrunk towards its class model at the same tau;
    one with OWN_TAU_ROWS rows in OWN_TAU_SEASONS seasons chooses its own tau the same way, any other its class tau."""
    group, cls, season, y = (np.asarray(a) for a in (group, cls, season, y))
    ok = np.all([np.isfinite(X[t]).all(axis=1) for t in TAUS], axis=0) & np.isfinite(y.astype(float))
    classes: dict = {}
    for c in sorted(set(cls[ok])):
        m = ok & (cls == c)
        best, entry = None, {"rows": int(m.sum()), "beta": {}, "M": {}, "rmse": {}}
        for t in TAUS:
            Xc = X[t][m]
            b = ols(Xc, y[m].astype(float))
            entry["beta"][t], entry["M"][t] = b, Xc.T @ Xc / len(Xc)
            entry["rmse"][t] = rmse(Xc @ b - y[m].astype(float))
            if best is None or entry["rmse"][t] < entry["rmse"][best]:
                best = t
        entry["tau"] = best
        classes[c] = entry
    lakes: dict = {}
    for g in sorted(set(group[ok])):
        m = ok & (group == g)
        n = int(m.sum())
        if n < MIN_LAKE_ROWS:
            continue
        c = str(cls[m][0])
        ce = classes[c]
        own = n >= OWN_TAU_ROWS and len(set(season[m])) >= OWN_TAU_SEASONS
        best = None
        for t in (TAUS if own else (ce["tau"],)):
            Xg = X[t][m]
            b = shrunk(Xg, y[m].astype(float), ce["beta"][t], ce["M"][t])
            r = rmse(Xg @ b - y[m].astype(float))
            if best is None or r < best[2]:
                best = (t, b, r)
        lakes[str(g)] = {"class": c, "rows": n, "own_tau": own, "tau": best[0], "beta": best[1], "rmse": best[2]}
    return {"classes": classes, "lakes": lakes}


def predict_l3(fit: dict, group, cls, X: dict[float, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """(L3, L3-class) for rows; NaN where the lake has no lake model or the row's columns are NaN."""
    group, cls = np.asarray(group).astype(str), np.asarray(cls).astype(str)
    n = len(group)
    l3, l3c = np.full(n, np.nan), np.full(n, np.nan)
    for i in range(n):
        lk = fit["lakes"].get(group[i])
        if lk is None:
            continue
        t = lk["tau"]
        x = X[t][i]
        if not np.isfinite(x).all():
            continue
        l3[i] = float(x @ lk["beta"])
        l3c[i] = float(x @ fit["classes"][lk["class"]]["beta"][t])
    return l3, l3c


def floor(group, date, temp) -> dict:
    """The point-to-point floor: on lake-days with readings at 2+ points, the spread of the readings about their
    lake-day mean. Pooled variance sum((x - mean)^2) / sum(m - 1); the 90th percentile of |x - mean| sqrt(m / (m - 1)).
    A lake-level estimate, however good, misses an EA point by at least this. With the shown whole degree, the floor's
    RMS rises to sqrt(var + 1/12)."""
    d = pd.DataFrame({"g": np.asarray(group), "t": pd.to_datetime(date), "x": np.asarray(temp, float)})
    m = d.groupby(["g", "t"])["x"].transform("size")
    d = d[m >= 2].copy()
    if d.empty:
        return {"lake_days": 0, "rows": 0, "lakes": 0, "rms": float("nan"), "g90": float("nan"),
                "rms_shown": float("nan")}
    d["m"] = m[m >= 2]
    d["dev"] = d["x"] - d.groupby(["g", "t"])["x"].transform("mean")
    lake_days = d.groupby(["g", "t"]).ngroups
    var = float((d["dev"] ** 2).sum() / (len(d) - lake_days))
    adj = np.abs(d["dev"].to_numpy()) * np.sqrt(d["m"].to_numpy() / (d["m"].to_numpy() - 1))
    return {"lake_days": int(lake_days), "rows": int(len(d)), "lakes": int(d["g"].nunique()), "rms": math.sqrt(var),
            "g90": float(np.quantile(adj, 0.9)), "rms_shown": math.sqrt(var + 1 / 12)}


def verdict(all_rows: dict, large: dict | None, recent: dict) -> dict:
    """Conditions 1 to 3 for one arm, from the two-way results on all rows, on lakes of 1 km2 and over (None below the
    gate) and on 2023-26."""
    c1_ok = bool(all_rows["diff"]["hi"] <= BAR_GAIN)
    c2_all = bool(all_rows["arm"]["g90_hi"] <= BAR_G90)
    c2_large = None if large is None else bool(large["arm"]["g90_hi"] <= BAR_G90)
    c3 = not bool(recent["diff"]["lo"] > 0)
    c2 = c2_all and (c2_large is not False)
    return {"condition_1": c1_ok, "condition_2_all": c2_all, "condition_2_large": c2_large, "condition_3": c3,
            "passes": c1_ok and c2 and c3}


def linked_verdict(linked: dict) -> dict:
    return {"condition_1": bool(linked["diff"]["hi"] <= BAR_GAIN),
            "condition_2": bool(linked["arm"]["g90_hi"] <= BAR_G90),
            "passes_few": bool(linked["diff"]["hi"] <= BAR_GAIN and linked["arm"]["g90_hi"] <= BAR_G90)}


# ------------------------------------------------------------------ inputs
def folder_sha(paths) -> str:
    h = hashlib.sha256()
    for p in sorted(Path(x) for x in paths):
        h.update(p.name.encode())
        h.update(wd.sha256(p).encode())
    return h.hexdigest()


def input_hashes() -> dict:
    return {"features": wd.sha256(FEATURES), "haduk_series": wd.sha256(HADUK),
            "open_meteo_2026": folder_sha(glob.glob(str(OM_2026 / "2026_*.json"))),
            "days_air": wd._folder_hash(DAYS_OUT / "air"), "days_plan": wd.sha256(DAYS_OUT / "plan.json"),
            "lake_obs": wd.sha256(OBS), **{p.name: wd.sha256(p) for p in wd.FROZEN}}


def linked_lakes() -> dict[str, str]:
    d = json.loads(OBS.read_text())
    return {f"lake:{x['wb_id']}": x["name"] for x in d["lakes"] if x.get("spots")}


def model():
    from dipcast.model import water_temp as wt
    wd.check_frozen()
    m = wt.load(wd.MODEL_FILE, wd.WINTER_FILE)     # the winter curves serve only April issue days in the days ahead
    assert m is not None and m.winter is not None
    return wt, m


def load_rows(m) -> pd.DataFrame:
    """#419's lake rows as #698 and #936 kept them, the row's air (HadUK to 2025, bridged Open-Meteo in 2026) in
    a1/a7/a30, and the live route's unrounded estimate `live`."""
    import llm_run
    if wd.sha256(FEATURES) != FEATURES_SHA:
        raise SystemExit("the lake features file is not the one the record names")
    f = pd.read_parquet(FEATURES)
    keep = (f["hk_ok"] & f["year"].le(2025)) | (f["om_ok"] & f["year"].eq(2026))
    f = f[keep & f["year"].ge(FIRST_YEAR)].reset_index(drop=True)
    om = f["year"].eq(2026).to_numpy()
    for c in AIR:
        f[c] = np.where(om, f[f"{c}_om"], f[f"{c}_hk"])
    f["live"] = llm_run.live_deployed(m, f)
    f["date"] = pd.to_datetime(f["date"])
    f["band"] = size_band(f["lake_area_km2"])
    f["cls"] = depth_class(f["depth_m"])
    f["n_day"] = (f["date"] - pd.to_datetime(f["year"].astype(str) + "-03-31")).dt.days
    assert f["n_day"].between(1, SEASON_DAYS).all()
    return f


def season_air(f: pd.DataFrame, bridge: tuple[float, float]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """One daily air series per (source, cell, year) the rows need, 1 April to 30 September: HadUK for 2000-25 (already
    on the model's scale), bridged ERA5-Land for 2026. Returns (air, sun, key index of each row)."""
    z = np.load(HADUK)
    dates = pd.to_datetime(z["dates"])
    tas = z["tas"]
    cell_ix = {int(c): i for i, c in enumerate(z["cells"])}
    om: dict[str, np.ndarray] = {}
    for fn in sorted(glob.glob(str(OM_2026 / "2026_*.json"))):
        j = json.loads(Path(fn).read_text())
        for c, a in zip(j["cells"], j["answer"], strict=True):
            s = pd.Series(a["daily"]["temperature_2m_mean"], index=pd.to_datetime(a["daily"]["time"]), dtype=float)
            s = s.reindex(pd.date_range("2026-04-01", "2026-09-30", freq="D"))
            om[c] = bridge[0] + bridge[1] * s.to_numpy(float)
    keys = [("om", str(c), 2026) if y == 2026 else ("hk", int(h), int(y))
            for c, h, y in zip(f["cell"], f["hk_cell"], f["year"])]
    uniq = sorted(set(keys), key=str)
    kix = {k: i for i, k in enumerate(uniq)}
    air = np.full((len(uniq), SEASON_DAYS), np.nan)
    sn = np.empty((len(uniq), SEASON_DAYS))
    for i, (src, cell, y) in enumerate(uniq):
        days = pd.date_range(f"{y}-04-01", f"{y}-09-30", freq="D")
        sn[i] = sun(days.day_of_year)
        if src == "om":
            if cell in om:
                air[i] = om[cell]
        elif cell in cell_ix:
            sel = (dates >= days[0]) & (dates <= days[-1])
            v = tas[cell_ix[cell], sel].astype(float)
            if len(v) == SEASON_DAYS:
                air[i] = v
    return air, sn, np.array([kix[k] for k in keys])


def designs(air: np.ndarray, sn: np.ndarray, key: np.ndarray, n_day: np.ndarray) -> dict[float, np.ndarray]:
    out = {}
    for t in TAUS:
        D, FA, FS = lag_columns(air, sn, t)
        i, j = key, np.asarray(n_day) - 1
        out[t] = design(D[i, j], FA[i, j], FS[i, j])
    return out


# ------------------------------------------------------------------ forward chain
def chain(f: pd.DataFrame, X: dict[float, np.ndarray]) -> tuple[pd.DataFrame, dict]:
    """Every scored season Y from arms fitted on seasons before Y only."""
    out, meta = [], {}
    for Y in range(SCORE_YEARS[0], SCORE_YEARS[1] + 1):
        tr_ix = np.flatnonzero(f["year"].lt(Y).to_numpy())
        sc_ix = np.flatnonzero(f["year"].eq(Y).to_numpy())
        if not len(sc_ix):
            continue
        tr, sc = f.iloc[tr_ix], f.iloc[sc_ix]
        assert tr["year"].max() < Y and tr["temp"].notna().all()
        res = tr["live"] - tr["temp"]
        a, b = drift_line(tr["year"], res, Y)
        det = res - (a + b * (tr["year"] - Y))
        ro = recent_offsets(tr["group"], tr["year"], det, Y, det, tr["group"])
        fit = fit_l3(tr["group"].to_numpy(), tr["cls"].to_numpy(), tr["year"].to_numpy(), tr["temp"].to_numpy(float),
                     {t: X[t][tr_ix] for t in TAUS})
        live = sc["live"].to_numpy(float)
        l2a = live - a
        l2b = l2a - sc["group"].map(ro["offsets"]).fillna(0.0).to_numpy(float)
        l3, l3c = predict_l3(fit, sc["group"], sc["cls"], {t: X[t][sc_ix] for t in TAUS})
        applies = np.isfinite(l3)
        d = pd.DataFrame({"row": sc_ix, "live": live, "L2a": l2a, "L2b": l2b,
                          "L3": np.where(applies, l3, live), "L3class": np.where(applies, l3c, live),
                          "L3mean": np.where(applies, (l3 + live) / 2, live), "l3_applies": applies})
        out.append(d)
        taus = [v["tau"] for v in fit["lakes"].values()]
        meta[Y] = {"train_rows": int(len(tr)), "rows": int(len(sc)), "drift": {"alpha": a, "beta": b},
                   "l2b_k": {k: ro[k] for k in ("k", "k_source", "k_lakes")},
                   "l3_class_tau": {c: e["tau"] for c, e in fit["classes"].items()},
                   "l3_class_rows": {c: e["rows"] for c, e in fit["classes"].items()},
                   "l3_lakes": len(fit["lakes"]), "l3_lakes_own_tau": int(sum(v["own_tau"] for v in fit["lakes"].values())),
                   "l3_lake_tau_counts": {str(t): taus.count(t) for t in TAUS if t in taus},
                   "l3_share_rows": float(applies.mean())}
        if Y == SCORE_YEARS[1]:
            meta["fit_2026"] = fit
    return pd.concat(out, ignore_index=True), meta


# ------------------------------------------------------------------ scoring
def block(d: pd.DataFrame, errs: dict[str, np.ndarray], refs: dict[str, str], gate: bool = True,
          draws: int = DRAWS) -> dict:
    out = {"rows": int(len(d)), "groups": int(d["group"].nunique())}
    small = out["groups"] < GATE_GROUPS or out["rows"] < GATE_ROWS
    if gate and small:
        out["verdict"] = "too few to judge"
        return out
    if small:
        out["few"] = True
    out["stats"] = wd.two_way(d["group"], c1.blocks_of(d["date"]), errs, refs, draws=draws, seed=SEED)
    return out


def arm_view(stats: dict, arm: str) -> dict:
    return {"arm": stats[arm], "diff": stats[f"{arm}-live"]}


def score_rows(f: pd.DataFrame, pr: pd.DataFrame, linked: dict[str, str], draws: int = DRAWS) -> dict:
    sc = f.iloc[pr["row"].to_numpy()].reset_index(drop=True)
    t = sc["temp"].to_numpy(float)
    errs = {a: shown(pr[a].to_numpy(float)) - t for a in ("live", *ARMS)}
    refs = {a: "live" for a in ARMS}

    def sub(mask, gate=True):
        m = np.asarray(mask, bool)
        return block(sc[m], {a: e[m] for a, e in errs.items()}, refs, gate, draws)

    res: dict = {"rows": int(len(sc)), "lakes": int(sc["group"].nunique()),
                 "share_l3_applies": float(pr["l3_applies"].mean())}
    res["all"] = sub(np.ones(len(sc)))
    res["large"] = sub(sc["band"].eq("1 km2 and over"))
    res["years_2023_26"] = sub(sc["year"].gt(LIVE_TRAINED_TO))
    res["years_2013_22"] = sub(sc["year"].le(LIVE_TRAINED_TO))
    res["year_2026"] = sub(sc["year"].eq(2026))
    res["linked"] = sub(sc["group"].isin(list(linked)), gate=False)
    res["l3_applies"] = sub(pr["l3_applies"].to_numpy())
    res["by_band"] = {b: sub(sc["band"].eq(b)) for b in ("under 1 km2", "1 km2 and over", "unknown")}
    res["by_depth"] = {c: sub(sc["cls"].eq(c)) for c in DEPTH_CLASSES}
    large = res["large"].get("stats")
    res["verdict"] = {a: verdict(arm_view(res["all"]["stats"], a), None if large is None else arm_view(large, a),
                                 arm_view(res["years_2023_26"]["stats"], a)) for a in JUDGED}
    res["linked_verdict"] = {a: linked_verdict(arm_view(res["linked"]["stats"], a)) for a in JUDGED}
    res["by_year"] = {int(y): {a: c1.stats(errs[a][g.index]) for a in ("live", *ARMS)} for y, g in sc.groupby("year")}
    res["unrounded"] = {a: c1.stats(pr[a].to_numpy(float) - t) for a in ("live", *ARMS)}
    res["floor"] = floor(sc["group"], sc["date"], t)
    res["linked_each"] = {}
    for g, name in sorted(linked.items(), key=lambda x: x[1]):
        m = sc["group"].eq(g).to_numpy()
        res["linked_each"][name] = {"group": g, "rows": int(m.sum()),
                                    "l3_rows": int(pr["l3_applies"].to_numpy()[m].sum()),
                                    **({a: c1.stats(errs[a][m]) for a in ("live", *JUDGED)} if m.any() else {})}
    return res


# ------------------------------------------------------------------ days ahead (L3, issued forecasts, 2026)
def days_ahead(f: pd.DataFrame, fit: dict, wt, m, draws: int = DRAWS) -> tuple[dict, pd.DataFrame]:
    plan = json.loads((DAYS_OUT / "plan.json").read_text())
    bc, bd = m.bridge
    rows = f[f["year"].eq(2026) & f["cell"].isin(plan["lake_cells"])]
    recs = []
    for cell, g in rows.groupby("cell"):
        air = wd.load_air(DAYS_OUT, cell)
        if air is None:
            continue
        air = air.sort_values("time").reset_index(drop=True)
        elev = float(air["elevation_m"].iloc[0])
        perfect = air[["time"]].assign(air_c=air["lead0"].to_numpy(float))
        p_daily = wt.daily_air(perfect)
        season = pd.date_range("2026-04-01", "2026-09-30", freq="D")
        frames: dict = {}

        def frame(D):
            """The hourly air a build at 06:00 on D holds, around D (#902's window), and its daily means."""
            if D not in frames:
                i = wd.issue_time(D)
                sub = air[(air["time"] >= i - pd.Timedelta(days=32)) & (air["time"] < i + pd.Timedelta(days=6))]
                hourly = wd.issued(sub, i)
                daily = wt.daily_air(hourly)
                # days before D are wholly at or before the issue time, so they are the latest run's own means
                full = pd.concat([p_daily[p_daily.index < D], daily[daily.index >= D]])
                frames[D] = (hourly, full)
            return frames[D]

        def l3_at(lk, daily: pd.Series, T) -> float:
            if lk is None:
                return float("nan")
            days = season[season <= T]
            a = daily.reindex(days).to_numpy(float)
            if np.isnan(a).any():
                return float("nan")
            w = simulate(bc + bd * a, sun(days.day_of_year), lk["tau"], lk["beta"])
            return float(w[-1])

        for r in g.itertuples(index=False):
            T = pd.Timestamp(r.date).normalize()
            lk = fit["lakes"].get(str(r.group))
            area = None if pd.isna(r.lake_area_km2) else float(r.lake_area_km2)
            kw = dict(kind="lake", upstream=None, elevation=elev, lake_area_km2=area)
            rec = {"point": r.point, "group": r.group, "date": T,
                   "temp": float(r.temp), "l3_applies": lk is not None}
            for k in LEADS:
                D = T - pd.Timedelta(days=k)
                hourly, daily = frame(D)
                e = wt.estimate_any(m, hourly, T, **kw)
                rec[f"live{k}"] = np.nan if e is None else float(e["temp_c"])
                rec[f"L3_{k}"] = l3_at(lk, daily, T)
                if k:
                    p = wt.estimate_any(m, hourly, D, **kw)
                    rec[f"live_pers{k}"] = np.nan if p is None else float(p["temp_c"])
                    rec[f"L3_pers{k}"] = l3_at(lk, daily, D)
            i = wd.issue_time(T)
            pe = wt.estimate_any(m, perfect[(perfect["time"] >= i - pd.Timedelta(days=32))
                                            & (perfect["time"] < i + pd.Timedelta(days=2))], T, **kw)
            rec["live_perfect"] = np.nan if pe is None else float(pe["temp_c"])
            rec["L3_perfect"] = l3_at(lk, p_daily, T)
            recs.append(rec)
    d = pd.DataFrame(recs)
    # the routing rule: L3 where the lake has a lake model, the live estimate elsewhere (every lead and reference)
    for k in LEADS:
        d[f"L3_{k}"] = np.where(d["l3_applies"], shown(d[f"L3_{k}"]), d[f"live{k}"])
        if k:
            d[f"L3_pers{k}"] = np.where(d["l3_applies"], shown(d[f"L3_pers{k}"]), d[f"live_pers{k}"])
    d["L3_perfect"] = np.where(d["l3_applies"], shown(d["L3_perfect"]), d["live_perfect"])
    need = [f"{a}{k}" for a in ("live", "L3_") for k in LEADS] + [f"{a}{k}" for a in ("live_pers", "L3_pers")
                                                                   for k in LEADS[1:]]
    full = d[need].notna().all(axis=1)
    out = {"rows_in_cells": int(len(d)), "rows_complete": int(full.sum()), "cells": int(rows["cell"].nunique()),
           "l3_rows": int(d.loc[full, "l3_applies"].sum())}
    d = d[full].reset_index(drop=True)
    out["groups"] = int(d["group"].nunique())
    t = d["temp"].to_numpy(float)
    out["leads"] = {}
    for k in LEADS:
        errs = {"L3": d[f"L3_{k}"].to_numpy(float) - t, "live": d[f"live{k}"].to_numpy(float) - t}
        refs = {}
        if k:
            errs |= {"L3_pers": d[f"L3_pers{k}"].to_numpy(float) - t, "live_pers": d[f"live_pers{k}"].to_numpy(float) - t,
                     "L3_vs": d[f"L3_{k}"].to_numpy(float) - t}
            refs = {"L3": "L3_pers", "live": "live_pers", "L3_vs": "live"}
        else:
            errs |= {"L3_vs": d[f"L3_{k}"].to_numpy(float) - t}
            refs = {"L3_vs": "live"}
        b = block(d, errs, refs, gate=True, draws=draws)
        if k and "stats" in b:
            s = b["stats"]
            b["verdict_L3"] = wd.lead_verdict(s["L3"]["g90_hi"], s["L3-L3_pers"]["hi"])
            b["verdict_live"] = wd.lead_verdict(s["live"]["g90_hi"], s["live-live_pers"]["hi"])
        out["leads"][k] = b
    out["perfect"] = {"L3": c1.stats(d["L3_perfect"].to_numpy(float) - t),
                      "live": c1.stats(d["live_perfect"].to_numpy(float) - t)}
    if all("verdict_L3" in out["leads"][k] for k in LEADS[1:]):
        out["leads_shown_L3"] = wd.leads_shown({k: out["leads"][k]["verdict_L3"] for k in LEADS[1:]})
    return out, d


# ------------------------------------------------------------------ stages
def jsonable(x):
    if isinstance(x, dict):
        return {str(k): jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, (np.floating, np.integer, np.bool_)):
        return x.item()
    return x


def cmd_score(work: Path, draws: int = DRAWS, dry: bool = False) -> dict:
    """The one scoring run. With `dry`, every reading is replaced by a made-up one (the live estimate plus noise) before
    anything else, so the whole pipeline can be checked without reading a result; nothing is copied to docs/."""
    before = input_hashes()
    wt, m = model()
    f = load_rows(m)
    if dry:
        f["temp"] = f["live"] + np.random.default_rng(0).normal(0, 1.5, len(f))
        work = work / "dry"
        work.mkdir(parents=True, exist_ok=True)
    air, sn, key = season_air(f, m.bridge)
    X = designs(air, sn, key, f["n_day"].to_numpy())
    pr, meta = chain(f, X)
    linked = linked_lakes()
    res = score_rows(f, pr, linked, draws)
    fit26 = meta.pop("fit_2026")
    res["fits"] = meta
    res["linked_tau_2026"] = {name: (fit26["lakes"][g]["tau"] if g in fit26["lakes"] else None)
                              for g, name in linked.items()}
    res["no_complete_air_rows"] = int((~np.isfinite(X[TAUS[0]]).all(axis=1)).sum())
    ahead, dd = days_ahead(f, fit26, wt, m, draws)
    res["days_ahead"] = ahead
    pr.to_parquet(work / "predictions.parquet", index=False)
    dd.to_parquet(work / "days_ahead.parquet", index=False)
    after = input_hashes()
    assert after == before, "an input changed"
    res["inputs"] = before
    res["statement_commit"] = STATEMENT_COMMIT
    res["script_sha256"] = wd.sha256(Path(__file__))
    res["dipcast_from"] = str(Path(wt.__file__).resolve().relative_to(REPO))
    (work / "score.json").write_text(json.dumps(jsonable(res), indent=1, default=float) + "\n")
    if not dry:
        shutil.copyfile(work / "score.json", SCORE_OUT)
    return res


def cmd_freeze2027(work: Path, arm: str) -> dict:
    """Refit an arm that passed on every season 2000-26 by the same rule, for the May-September 2027 judgement."""
    s = json.loads(SCORE_OUT.read_text())
    if arm not in JUDGED or (not s["verdict"][arm]["passes"] and not s["linked_verdict"][arm]["passes_few"]):
        raise SystemExit(f"{arm} did not pass: nothing to freeze")
    before = input_hashes()
    wt, m = model()
    f = load_rows(m)
    Y = 2027
    res = f["live"] - f["temp"]
    a, b = drift_line(f["year"], res, Y)
    out: dict = {"arm": arm, "fitted_on": "May-September 2000-26", "for_season": Y, "drift": {"alpha": a, "beta": b},
                 "statement_commit": STATEMENT_COMMIT, "features_sha256": FEATURES_SHA,
                 "frozen_model": {p.name: h for p, h in wd.FROZEN.items()}}
    if arm == "L2b":
        det = res - (a + b * (f["year"] - Y))
        out["l2b"] = recent_offsets(f["group"], f["year"], det, Y, det, f["group"])
    if arm == "L3":
        air, sn, key = season_air(f, m.bridge)
        X = designs(air, sn, key, f["n_day"].to_numpy())
        fit = fit_l3(f["group"].to_numpy(), f["cls"].to_numpy(), f["year"].to_numpy(), f["temp"].to_numpy(float), X)
        out["l3"] = {"classes": {c: {"tau": e["tau"], "beta": e["beta"][e["tau"]], "rows": e["rows"]}
                                 for c, e in fit["classes"].items()},
                     "lakes": fit["lakes"], "taus": TAUS, "m_prior": M_PRIOR}
    assert input_hashes() == before, "an input changed"
    FROZEN_2027.write_text(json.dumps(jsonable(out), indent=1, sort_keys=True) + "\n")
    print(json.dumps({"arm": arm, "sha256": wd.sha256(FROZEN_2027)}))
    return out


# ------------------------------------------------------------------ exploratory (chosen after the score; seen rows)
EXPLORE_OUT = REPO / "docs" / "WATER-TEMP-LAKES-DRIFT-LAG-2026-12-explore.json"
GAP_BINS = ((1, 7), (8, 14), (15, 28), (29, 60), (61, 150))


def previous_residual(group, season, date, res, min_gap: int) -> tuple[np.ndarray, np.ndarray]:
    """For each row, the residual of the latest earlier reading day at the same lake in the same season at least
    `min_gap` days before (the mean over that day's points), and the gap in days; NaN where there is none."""
    d = pd.DataFrame({"g": np.asarray(group), "s": np.asarray(season), "t": pd.to_datetime(date),
                      "r": np.asarray(res, float)})
    day = d.groupby(["g", "s", "t"], as_index=False)["r"].mean().sort_values(["g", "s", "t"])
    prev, gap = np.full(len(d), np.nan), np.full(len(d), np.nan)
    by = {k: (v["t"].to_numpy(), v["r"].to_numpy()) for k, v in day.groupby(["g", "s"])}
    for i, (g, s, t) in enumerate(zip(d["g"], d["s"], d["t"])):
        ts, rs = by[(g, s)]
        j = np.searchsorted(ts, np.datetime64(t - pd.Timedelta(days=min_gap)), side="right") - 1
        if j >= 0:
            prev[i] = rs[j]
            gap[i] = (t - pd.Timestamp(ts[j])).days
    return prev, gap


def cmd_explore(work: Path) -> dict:
    """Exploratory diagnostics on the scored rows, chosen after reading the score: by month; the 2026 air source at
    the days-ahead rows; how far a lake's error in one reading carries to its next readings in the same season."""
    before = input_hashes()
    wt, m = model()
    f = load_rows(m)
    pr = pd.read_parquet(work / "predictions.parquet")
    sc = f.iloc[pr["row"].to_numpy()].reset_index(drop=True)
    t = sc["temp"].to_numpy(float)
    e = {a: shown(pr[a].to_numpy(float)) - t for a in ("live", "L2b", "L3")}
    out: dict = {"label": "exploratory: chosen after the score, on seen rows; decides nothing"}
    deep = sc["cls"].eq("10 m and over").to_numpy()
    linked = sc["group"].isin(list(linked_lakes())).to_numpy()
    out["by_month"] = {}
    for mo in range(5, 10):
        mm = sc["date"].dt.month.eq(mo).to_numpy()
        out["by_month"][mo] = {w: {a: c1.stats(e[a][mm & sel]) for a in e} for w, sel in
                               (("all", np.ones(len(sc), bool)), ("depth 10 m and over", deep), ("linked", linked))
                               if (mm & sel).any()}
    # in-season carry-over of the live estimate's own error (unrounded residuals), same lake, same season
    res = pr["live"].to_numpy(float) - t
    prev, gap = previous_residual(sc["group"], sc["year"], sc["date"], res, 1)
    out["carry_over"] = {}
    for lo, hi in GAP_BINS:
        mm = np.isfinite(prev) & (gap >= lo) & (gap <= hi)
        if mm.sum() >= 30:
            out["carry_over"][f"{lo}-{hi} days"] = {"rows": int(mm.sum()),
                                                    "corr": float(np.corrcoef(res[mm], prev[mm])[0, 1])}
    # a lake-season's own error: alternate readings in each lake-season (4+ rows), the covariance of the halves' means
    d = pd.DataFrame({"k": sc["group"] + "|" + sc["year"].astype(str), "t": sc["date"], "r": res}).sort_values(["k", "t"])
    d = d[d.groupby("k")["r"].transform("size") >= 4].copy()
    d["h"] = d.groupby("k").cumcount() % 2
    h = d.groupby(["k", "h"])["r"].mean().unstack().dropna()
    out["lake_season_share"] = {"lake_seasons": int(len(h)), "rows": int(len(d)),
                                "lake_season_var": float(np.cov(h[0], h[1])[0, 1]), "residual_var": float(d["r"].var()),
                                "share": float(np.cov(h[0], h[1])[0, 1] / d["r"].var())}
    # 2026: the same rows scored with ERA5-Land air (the main score) and with the forecast runs' own air (days ahead)
    dd = pd.read_parquet(work / "days_ahead.parquet")
    key = sc.assign(k=sc["point"] + sc["date"].dt.strftime("%Y-%m-%d"))[["k"]].assign(i=np.arange(len(sc)))
    j = dd.assign(k=dd["point"] + pd.to_datetime(dd["date"]).dt.strftime("%Y-%m-%d")).merge(key, on="k")
    ii = j["i"].to_numpy()
    bc, bd = m.bridge
    a7_lead0 = []
    for cell, g in sc.iloc[ii].groupby("cell"):
        air = wd.load_air(DAYS_OUT, cell).sort_values("time")
        daily = bc + bd * wt.daily_air(air[["time"]].assign(air_c=air["lead0"].to_numpy(float)))
        for i, T in zip(g.index, g["date"]):
            a7_lead0.append((i, float(daily.reindex(pd.date_range(T - pd.Timedelta(days=6), T)).mean())))
    a7 = pd.Series(dict(a7_lead0)).reindex(ii).to_numpy()
    out["air_2026"] = {"rows": int(len(ii)),
                       "a7_era5_minus_forecast_run": float(np.nanmean(sc["a7"].to_numpy()[ii] - a7)),
                       "era5_air": {a: c1.stats(e[a][ii]) for a in ("live", "L3")},
                       "forecast_run_air": {"live": c1.stats(j["live0"].to_numpy(float) - t[ii]),
                                            "L3": c1.stats(j["L3_0"].to_numpy(float) - t[ii])}}
    assert input_hashes() == before, "an input changed"
    EXPLORE_OUT.write_text(json.dumps(jsonable(out), indent=1, default=float) + "\n")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("score", "freeze2027", "explore"))
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--arm", choices=JUDGED)
    ap.add_argument("--dry-run", action="store_true", help="made-up readings: checks the pipeline, reads no result")
    ap.add_argument("--draws", type=int, default=DRAWS)
    a = ap.parse_args(argv)
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    a.work.mkdir(parents=True, exist_ok=True)
    if a.stage == "score":
        r = cmd_score(a.work, a.draws, a.dry_run)
        if a.dry_run:
            print(json.dumps({"dry run": "made-up readings", "rows": r["rows"], "share_l3": r["share_l3_applies"],
                              "days_ahead_rows": r["days_ahead"]["rows_complete"], "dipcast": r["dipcast_from"]}))
        else:
            print(json.dumps({"verdict": r["verdict"], "linked": r["linked_verdict"]}))
    elif a.stage == "explore":
        print(json.dumps(cmd_explore(a.work), indent=1, default=float))
    else:
        cmd_freeze2027(a.work, a.arm)
    return 0


if __name__ == "__main__":
    sys.exit(main())
