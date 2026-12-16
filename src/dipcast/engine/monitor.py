"""Prospective monitoring: scores per model on unsealed outcomes, input health, and drift alarms.

pair(): each engine row paired with the EA sample that verifies it, by the verification archive's own rule (the
latest issue before the sample time on the sample's local day, per lead and model), and with every row a seal covers
removed before any outcome is looked at. The seals are the archive's (verification_archive.load_seals); with none, or
unresolvable ones, nothing is paired (fail closed, as the archive).

scores(): per model, on the rows it shares with production (a paired comparison):
  brier          mean (p - outcome)^2, outcome = sample over 900
  brier_prod     production's Brier on the same rows; skill = 1 - brier / brier_prod
  diff_ci        95% interval of brier - brier_prod from a bootstrap over places (a place's samples move together,
                 so rows are not independent)
  coverage80     share of samples whose log10 E. coli falls inside q10 to q90 (should be near 0.80)
  fallback_share share of the model's rows that fell back to production
Two blocks per model, never pooled: "own" scores only the rows where the model made its own forecast (row_kind own);
"served" scores what the engine would have served, production's figure on fallback rows included. A candidate is
judged on "own"; "served" says what running it with fallback would have given.

summary() and write_report(): per model, rows by kind (own, fallback, none), the fallback reasons, and every input's
age at issue with whether its time is exact or only a fetch stamp, in state/engine_report.json each build.

health(): per input, the share of each check state in the latest issue and over the window; an alarm when a model's
required input is not "ok" in more than HEALTH_ALARM of the latest issue's lines.

drift(): PSI of each model's forecast distribution, recent window against a reference window; and a one-sided CUSUM of
the per-sample Brier difference against production, which alarms once the model has been worse by more than
CUSUM_K per sample for long enough to sum past CUSUM_H. Both thresholds are development settings, not tests.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

HEALTH_ALARM = 0.2
PSI_ALARM = 0.25
CUSUM_K = 0.01
CUSUM_H = 0.5
BOOT = 1000
TZ = "Europe/London"


def pair(rows: pd.DataFrame, samples: pd.DataFrame, seals, location_ids: pd.Series | None = None) -> pd.DataFrame:
    """Rows with the sample that verifies them, sealed rows removed. `location_ids`: the archive's place id for each
    row (verification_archive._point_locations); by default the row's own location."""
    from dipcast import verification_archive as va
    if not seals:
        raise va.SealsUnresolved("no seals given: pairing needs them")
    if rows.empty or samples is None or samples.empty:
        return pd.DataFrame()
    r = rows.copy()
    r["location_id"] = (location_ids if location_ids is not None else r["location"]).astype(str).map(va._bare)
    r["forecast"] = "ecoli_gt900_engine"
    r["valid_day"] = pd.to_datetime(r["target_day"]).dt.date
    r["seal"] = va.seal_ids(r, seals)
    r = r[r["seal"].isna()]
    s = samples.dropna(subset=["bw_id", "sample_time", "ecoli"]).copy()
    s["sample_time"] = pd.to_datetime(s["sample_time"], utc=True)
    s["valid_day"] = s["sample_time"].dt.tz_convert(TZ).dt.date
    s["location_id"] = s["bw_id"].astype(str).map(va._bare)
    m = r.merge(s[["location_id", "valid_day", "sample_time", "ecoli"]], on=["location_id", "valid_day"])
    m = m[pd.to_datetime(m["issued_at"], utc=True) < m["sample_time"]]
    if m.empty:
        return m
    m = m.sort_values("issued_at").groupby(["model", "model_version", "location_id", "sample_time", "lead"],
                                           as_index=False).last()
    m["y"] = (m["ecoli"].astype(float) > 900).astype(float)
    m["log10_obs"] = np.log10(np.clip(m["ecoli"].astype(float), 1, None))
    return m


def _boot_diff(d: pd.DataFrame, seed: int = 20261216) -> list[float]:
    """95% interval of mean(model loss - production loss), resampling places."""
    by = d.groupby("location_id")["diff"].agg(["sum", "count"])
    if len(by) < 3:
        return [float("nan"), float("nan")]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(by), size=(BOOT, len(by)))
    s, n = by["sum"].to_numpy()[idx].sum(1), by["count"].to_numpy()[idx].sum(1)
    return [float(np.quantile(s / n, 0.025)), float(np.quantile(s / n, 0.975))]


def scores(paired: pd.DataFrame) -> dict:
    out = {}
    if paired.empty:
        return out
    for (name, version), g in paired.groupby(["model", "model_version"]):
        e: dict = {"n": int(len(g)), "fallback_share": round(float((g["used"] != name).mean()), 4),
                   "rows_by_kind": {k: int(v) for k, v in g["row_kind"].value_counts().items()}
                   if "row_kind" in g else {}}
        for label, sub in (("served", g[g["p"].notna() & g["p_production"].notna()]),
                           ("own", g[g["p_model"].notna() & g["p_production"].notna()])):
            col = "p" if label == "served" else "p_model"
            if sub.empty:
                e[label] = {"n": 0}
                continue
            b = (sub[col] - sub["y"]) ** 2
            bp = (sub["p_production"] - sub["y"]) ** 2
            pc = np.clip(sub[col].to_numpy(float), 1e-4, 1 - 1e-4)
            ll = -np.mean(sub["y"] * np.log(pc) + (1 - sub["y"]) * np.log(1 - pc))
            x = {"n": int(len(sub)), "places": int(sub["location_id"].nunique()), "brier": float(b.mean()),
                 "brier_prod": float(bp.mean()), "log_loss": float(ll), "observed_share": float(sub["y"].mean())}
            x["skill"] = float(1 - x["brier"] / x["brier_prod"]) if x["brier_prod"] > 0 else None
            x["diff_ci"] = _boot_diff(sub.assign(diff=b - bp))
            iv = sub[sub["q10"].notna() & sub["q90"].notna()]
            if len(iv):
                x["coverage80"] = float(((iv["log10_obs"] >= iv["q10"]) & (iv["log10_obs"] <= iv["q90"])).mean())
                x["width80_log10"] = float((iv["q90"] - iv["q10"]).mean())
            e[label] = x
        out[f"{name}@{version}"] = e
    return out


def health(rows: pd.DataFrame, registry=None) -> dict:
    """Input states: the latest issue's shares and the whole window's, with alarms."""
    if rows.empty:
        return {"rows": 0}
    st = rows.drop_duplicates("snapshot_sha")[["issued_at", "snapshot_sha", "input_states"]].copy()
    parsed = st["input_states"].map(json.loads)
    long = pd.DataFrame([(t, n, s.split(":")[0]) for t, d in zip(st["issued_at"], parsed, strict=True)
                         for n, s in d.items()], columns=["issued_at", "input", "state"])
    latest_t = long["issued_at"].max()
    latest = long[long["issued_at"] == latest_t]
    share = lambda d: {i: {k: round(float(v), 4) for k, v in g["state"].value_counts(normalize=True).items()}  # noqa: E731
                       for i, g in d.groupby("input")}
    out = {"latest_issue": str(latest_t), "latest": share(latest), "window": share(long), "alarms": []}
    from dipcast.engine import features as feat
    for m in (registry or []):
        if m.status != "active":
            continue
        needs = sorted({i for r in m.required if r not in feat.STRUCTURAL for i in feat.RULES.get(r, ((r,), None))[0]})
        for i in needs:
            bad = 1 - out["latest"].get(i, {}).get("ok", 0.0)
            if bad > HEALTH_ALARM:
                out["alarms"].append({"model": m.key, "input": i, "not_ok_share": round(bad, 4)})
    return out


def psi(ref: np.ndarray, new: np.ndarray, bins: int = 10) -> float:
    """Population stability index of `new` against `ref`, on ref's deciles."""
    ref, new = ref[np.isfinite(ref)], new[np.isfinite(new)]
    if len(ref) < 20 or len(new) < 20:
        return float("nan")
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return float("nan")
    edges[0], edges[-1] = -np.inf, np.inf
    a = np.histogram(ref, edges)[0] / len(ref)
    b = np.histogram(new, edges)[0] / len(new)
    a, b = np.clip(a, 1e-4, None), np.clip(b, 1e-4, None)
    return float(np.sum((b - a) * np.log(b / a)))


def cusum(diff: np.ndarray, k: float = CUSUM_K, h: float = CUSUM_H) -> dict:
    """One-sided CUSUM on loss differences (model minus production), in time order: S_t = max(0, S_{t-1} + d_t - k)."""
    s, peak, first = 0.0, 0.0, None
    for i, d in enumerate(diff):
        s = max(0.0, s + float(d) - k)
        peak = max(peak, s)
        if first is None and s > h:
            first = i
    return {"n": int(len(diff)), "statistic": round(s, 4), "peak": round(peak, 4), "alarm": first is not None,
            "first_alarm_at": first}


def drift(rows: pd.DataFrame, paired: pd.DataFrame, now, ref_days: int = 28, recent_days: int = 7) -> dict:
    now = pd.Timestamp(now)
    t = pd.to_datetime(rows["issued_at"], utc=True)
    out = {}
    for name, g in rows.groupby("model"):
        tg = t[g.index]
        ref = g.loc[(tg < now - pd.Timedelta(days=recent_days)) &
                    (tg >= now - pd.Timedelta(days=recent_days + ref_days)), "p"].to_numpy(float)
        new = g.loc[tg >= now - pd.Timedelta(days=recent_days), "p"].to_numpy(float)
        v = psi(ref, new)
        out[name] = {"psi": None if math.isnan(v) else round(v, 4), "psi_alarm": bool(v > PSI_ALARM)}
    if not paired.empty:
        for name, g in paired.groupby("model"):
            g = g[g["p_model"].notna() & g["p_production"].notna()].sort_values("sample_time")
            d = ((g["p_model"] - g["y"]) ** 2 - (g["p_production"] - g["y"]) ** 2).to_numpy(float)
            out.setdefault(name, {})["cusum"] = cusum(d)
    return out


# ------------------------------------------------------------------ the engine's own report
REPORT_FILE = "engine_report.json"
REPORT_DAYS = 7


def summary(rows: pd.DataFrame) -> dict:
    """Per model: how many rows were its own forecast, production's served in its place, or nothing; why it fell
    back; and how old its inputs were at issue. Candidate rows and fallback rows are counted apart, never pooled."""
    out = {}
    if rows.empty:
        return out
    for (name, version), g in rows.groupby(["model", "model_version"]):
        kinds = g["row_kind"].value_counts().to_dict()
        n = int(len(g))
        reasons = (g.loc[g["fallback_reason"].notna(), "fallback_reason"]
                   .map(lambda r: "; ".join(x.split(" (")[0] for x in str(r).split("; ")))
                   .value_counts().head(5).to_dict())
        out[f"{name}@{version}"] = {
            "rows": n, "own": int(kinds.get("own", 0)), "fallback": int(kinds.get("fallback", 0)),
            "none": int(kinds.get("none", 0)), "own_share": round(kinds.get("own", 0) / n, 4),
            "fallback_reasons": {k: int(v) for k, v in reasons.items()}}
    ages: dict[str, list] = {}
    basis: dict[str, set] = {}
    for js in rows.drop_duplicates("snapshot_sha")["input_times"].dropna():
        for k, (va, av, b) in json.loads(js).items():
            if va is not None:
                ages.setdefault(k, []).append(va)
            basis.setdefault(k, set()).add(b)
    out["_input_age_min"] = {k: {"median": float(np.median(v)), "p90": float(np.quantile(v, 0.9)), "n": len(v),
                                 "time_basis": sorted(basis[k])} for k, v in sorted(ages.items())}
    return out


def write_report(now, registry=None, state_dir=None, path=None, extra: dict | None = None) -> dict:
    """The last REPORT_DAYS days of the log: row kinds per model, input health, input ages and forecast drift, in
    state/engine_report.json. No outcome is read here: scores per model come from the verification archive, which
    pairs the engine's records model by model and keeps sealed outcomes out."""
    from dipcast import config
    from dipcast.engine import storage
    now = pd.Timestamp(now)
    rows = storage.read(state_dir, since=now - pd.Timedelta(days=REPORT_DAYS + 28))
    recent = rows[rows["issued_at"] >= now - pd.Timedelta(days=REPORT_DAYS)] if len(rows) else rows
    out = {"generated_at": now.tz_convert("UTC").isoformat(), "kind": "development report, not a test",
           "days": REPORT_DAYS, "rows": int(len(recent)), "models": summary(recent),
           "health": health(recent, registry) if len(recent) else {"rows": 0},
           "drift": drift(rows, pd.DataFrame(), now) if len(rows) else {}, "this_build": extra or {}}
    p = Path(path) if path else config.state_write(REPORT_FILE)
    p.write_text(json.dumps(out, indent=1, default=str))
    return {"rows": out["rows"], "alarms": len(out["health"].get("alarms", []))}
