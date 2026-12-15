"""The read of docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md: the frozen river estimate without soil moisture, with the
rain and upstream spills a 06:00 build would have held k days before, on October to April river samples of 2024-25.

    export DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache PYTHONPATH=src
    python scripts/river_winter/days_read.py counts <sealed samples.parquet>
    python scripts/river_winter/days_read.py cells <sealed samples.parquet>
    python scripts/river_winter/days_fetch.py <scratch>/cache <shared rain cache>
    python scripts/river_winter/days_read.py build <sealed samples.parquet> <ERA5-Land cell dir> <private out dir>
    python scripts/river_winter/days_read.py read <private out dir>

`counts` and `cells` read every column of the sealed table except the result. `build` joins the study's results to
the rain and exposure at each lead and prints coverage only, never a result. `read` refuses unless the statement and
these scripts are committed, the three frozen files match and no read is logged; it writes
docs/river-winter-days/result.json and appends one line to docs/river-winter-days/reads.jsonl whatever it shows.

Lead 0 here is the archive's latest value for every hour (the replay's lead 0). Lead k (1 to 4): the issue time T is
06:00 Europe/London on D - k; an hour ending at or before T takes lead 0, a later hour the forecast issued N days
before it, N = ceil(hours after T / 24) capped at 4. Upstream spills follow replay_ecoli_leads.py's rule."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "river_unseen"))
sys.path.insert(0, str(HERE))
import build_rows as br  # noqa: E402
import read as rd  # noqa: E402
import winter_read as wr  # noqa: E402

STATEMENT = REPO / "docs" / "RIVER-WINTER-DAYS-STATEMENT-2026-12.md"
OUT = REPO / "docs" / "river-winter-days"
POINTS, SYSTEMS = REPO / "docs" / "river-unseen" / "points.csv", REPO / "docs" / "river-unseen" / "systems.csv"
TZ = "Europe/London"
FROZEN = {"data/processed/ecoli_model.json": "7daf7c8e407a82ba1344ab1b925092953791c138d690d5dc18093221d49ca09c",
          "data/processed/spill_model.pkl": "faa7917e2be725a9441b277fc111091c5bdffe45c80ab4fd042682aa9de4210e",
          "data/processed/lead_calibration.json": "734202bc7f22af38fd72d65c4038bb51828b11f5436ed1de40ffa0f381ad0f09"}
SEALED_SHA = wr.SEALED_SHA
FIRST_DAY, LAST_DAY = "2024-02-10", "2026-04-30"
LEADS, CAP, ISSUE_HOUR, SAMPLE_HOUR = (0, 1, 2, 3, 4), 4, 6, 12
RHO_BAR, MIN_ROWS, DRAWS, SEED = 0.15, 15, 2000, 20261214
MIN_POINTS_RUN, MIN_ROWS_RUN = 7, 250
MIN_COVERAGE = 0.9


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def study_mask(s: pd.DataFrame) -> pd.Series:
    """The statement's row rules, from columns other than the result."""
    kept = set(pd.read_csv(POINTS).query("kept_point")["point"])
    day = s["time"].str.slice(0, 10)
    return ((s["material"] == wr.MATERIAL) & s["purpose_code"].isin(wr.PURPOSES) & ~s["month"].between(5, 9)
            & (day >= FIRST_DAY) & (day <= LAST_DAY) & s["point"].isin(kept))


def counts(sealed: Path) -> dict:
    assert sha(sealed) == SEALED_SHA, "not the sealed table the statement names"
    s = wr.without_results(sealed)
    s = s[study_mask(s)].assign(winter=lambda d: wr.winter_of(d["year"], d["month"]))
    c = s.groupby("point").size()
    return {"rows": int(len(s)), "points": int(len(c)), "points_15_or_more": int((c >= MIN_ROWS).sum()),
            "rows_by_winter": {str(int(k)): int(v) for k, v in s.groupby("winter").size().items()},
            "rows_by_point": {k: int(v) for k, v in c.items()}, "first": s["time"].min(), "last": s["time"].max()}


def network():
    from dipcast.network.rivers import RiverNetwork
    from dipcast.overflows import load_overflows
    net = RiverNetwork.load()
    return net, load_overflows(net)


def cells(sealed: Path) -> pd.DataFrame:
    """The rain cells the study's points and their upstream overflows use. No result is read."""
    from dipcast.ingest.rainfall import grid_cell
    s = wr.without_results(sealed)
    pts = pd.read_csv(POINTS).set_index("point").loc[sorted(s[study_mask(s)]["point"].unique())]
    net, ov = network()
    rows = []
    for p, r in pts.iterrows():
        cl, cn = grid_cell(float(r["lat"]), float(r["lon"]))
        rows.append({"cell_lat": float(cl), "cell_lon": float(cn), "for": "point", "point": p})
        _, up = br.point_up(net, ov, p, float(r["lat"]), float(r["lon"]))
        if len(up):
            ul, un = grid_cell(up["lat"].to_numpy(), up["lon"].to_numpy())
            rows += [{"cell_lat": float(a), "cell_lon": float(b), "for": "overflow", "point": p} for a, b in zip(ul, un, strict=True)]
    d = pd.DataFrame(rows).drop_duplicates()
    return (d.groupby(["cell_lat", "cell_lon"]).agg(used_for=("for", lambda x: "+".join(sorted(set(x)))),
                                                    points=("point", lambda x: " ".join(sorted(set(x)))))
            .reset_index())


def load_cells(folder: Path, prefix: str) -> pd.DataFrame:
    files = sorted(folder.glob(f"{prefix}_*.parquet"))
    df = pd.concat((pd.read_parquet(f) for f in files), ignore_index=True)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    key = ["cell_lat", "cell_lon", "time"] + (["lead"] if "lead" in df else [])
    return df.drop_duplicates(key, keep="last")


def window(series: dict[int, pd.Series], end_local: pd.Timestamp, issue_local: pd.Timestamp | None, hours: int) -> float:
    """Rain in the `hours` hours ending at `end_local` as known at `issue_local` (None: every hour at lead 0). NaN
    unless MIN_COVERAGE of the hours are finite; otherwise the sum of the finite hours, as ecoli.rain_windows."""
    end = end_local.tz_convert("UTC").floor("h")
    idx = pd.date_range(end - pd.Timedelta(hours=hours - 1), end, freq="h")
    if issue_local is None:
        lead = np.zeros(len(idx), dtype=int)
    else:
        ahead = (idx - issue_local.tz_convert("UTC")) / pd.Timedelta(hours=1)
        lead = np.where(ahead <= 0, 0, np.minimum(np.ceil(ahead / 24), CAP)).astype(int)
    vals = np.full(len(idx), np.nan)
    for k in np.unique(lead):
        m = lead == k
        vals[m] = series[int(k)].reindex(idx[m]).to_numpy(dtype=float)
    ok = np.isfinite(vals)
    return float(vals[ok].sum()) if ok.mean() >= MIN_COVERAGE else float("nan")


def issue(day: pd.Timestamp, k: int) -> pd.Timestamp:
    d = (day - pd.DateOffset(days=k)).date()
    return pd.Timestamp(datetime.combine(d, time(ISSUE_HOUR)), tz=TZ)


def figure(r48, r24, risk, days) -> np.ndarray:
    """Production's river chance without soil moisture, as log-odds, from the inputs a build had."""
    from dipcast.model.ecoli import features
    prod = json.loads((REPO / "data" / "processed" / "ecoli_model.json").read_text())
    x = features(r48, r24, risk, np.zeros(len(days)), pd.DatetimeIndex(days))
    p = rd.production_deployed(prod, x)
    out = np.log(p / (1 - p))
    bad = ~(np.isfinite(np.asarray(r48, float)) & np.isfinite(np.asarray(r24, float)) & np.isfinite(np.asarray(risk, float)))
    out[bad] = np.nan
    return out


def exposures(up, daily, days, model) -> tuple[dict, dict]:
    """Risk and missing share on `days` at each lead, by replay_ecoli_leads.py's rule."""
    import replay_ecoli_leads as rel

    from dipcast.model.features import ALL_FEATURES
    from dipcast.model.forecast import calibrate_at_lead
    cols = ["site_id", "lat", "lon", "company", "lta_spills", "spill_hours", "edm_operational_pct"]
    P = {}
    for k in LEADS:
        sd = rel.lead_features(up[cols], daily, days, k)
        avail = sd["rain_d"].notna().to_numpy()
        sd = sd.astype({f: np.float32 for f in ALL_FEATURES}).fillna({f: 0.0 for f in ALL_FEATURES})
        sd["p"] = model.predict(sd)
        sd.loc[~avail, "p"] = np.nan
        pm = sd.pivot(index="site_id", columns="day", values="p").reindex(index=up["site_id"], columns=days).to_numpy(dtype=float)
        P[k] = np.where(np.isnan(pm), np.nan, calibrate_at_lead(np.nan_to_num(pm, nan=0.0), lead=k))
    w, tr = up["weight"].to_numpy(dtype=float), up["travel_h"].to_numpy(dtype=float)
    risk, miss = {}, {}
    for k in LEADS:
        risk[k] = pd.Series(rel.combine_daily_leads({m: np.nan_to_num(P[m], nan=0.0) for m in LEADS}, w, tr, k), index=days)
        miss[k] = pd.Series(rel.missing_share_leads({m: np.isnan(P[m]) for m in LEADS}, w, tr, k), index=days)
    return risk, miss


def build(sealed: Path, era5_dir: Path, out: Path) -> dict:
    """One row per sample: the figure at leads 0 to 4, ERA5-Land at lead 0, and today's figure carried forward."""
    from validate_ecoli import hindcast

    from dipcast.ingest.rainfall import grid_cell
    from dipcast.model.ecoli import THRESHOLD
    from dipcast.model.features import daily_rain_features
    from dipcast.model.forecast import MAX_MISSING_SHARE
    from dipcast.model.spill_model import SpillModel
    from dipcast.model.transport import history_days
    assert sha(sealed) == SEALED_SHA, "not the sealed table the statement names"
    s = wr.without_results(sealed)
    s = wr.with_results(sealed, s[study_mask(s)]).assign(kept=True, span="study")
    samples, audit = br.point_samples(s, pd.read_csv(POINTS), pd.read_csv(SYSTEMS), "study", "kept")
    net, ov = network()
    model = SpillModel.load()
    leads = load_cells(Path(os.environ["DIPCAST_CACHE"]) / "rain", "leads")
    by_cell = {key: {int(k): g.set_index("time")["precip_mm"].sort_index() for k, g in grp.groupby("lead")}
               for key, grp in leads.groupby(["cell_lat", "cell_lon"])}
    local = leads.assign(time=leads["time"].dt.tz_convert(TZ))
    daily = {k: daily_rain_features(local[local["lead"] == k].drop(columns="lead")) for k in LEADS}
    era5 = load_cells(era5_dir, "archive")
    era5_cell = {key: g.set_index("time")["precip_mm"].sort_index() for key, g in era5.groupby(["cell_lat", "cell_lon"])}
    era5_daily = daily_rain_features(era5.assign(time=era5["time"].dt.tz_convert(TZ)))
    rows, drops = [], {"no_upstream": 0, "no_point_rain": 0}
    for bw_id, g in samples.groupby("bw_id"):
        s0 = g.iloc[0]
        _, up = br.point_up(net, ov, bw_id, float(s0.lat), float(s0.lon))
        if not len(up):
            drops["no_upstream"] += len(g)
            continue
        cell = tuple(float(v) for v in grid_cell(float(s0.lat), float(s0.lon)))
        if cell not in by_cell:
            drops["no_point_rain"] += len(g)
            continue
        series = by_cell[cell]
        e5 = {0: era5_cell.get(cell, pd.Series(dtype=float))}
        g = g.sort_values("sample_time").reset_index(drop=True)
        g["season"] = wr.winter_of(g["sample_time"].dt.year, g["sample_time"].dt.month)
        g["upstream"] = len(up)
        hist = history_days(up["travel_h"]) + max(LEADS)
        for _, gs in g.groupby("season"):
            first, last = gs["day"].min(), gs["day"].max()
            days = pd.date_range(first - pd.DateOffset(days=hist), last, freq="D")
            risk, miss = exposures(up, daily, days, model)
            risk_e, miss_e = hindcast(up, era5_daily, days, model)
            for i, r in gs.iterrows():
                d = r["day"]
                row = r.to_dict()
                for k in LEADS:
                    t = None if k == 0 else issue(d, k)
                    end = d + pd.Timedelta(hours=SAMPLE_HOUR)
                    row[f"r48_{k}"], row[f"r24_{k}"] = window(series, end, t, 48), window(series, end, t, 24)
                    row[f"risk_{k}"], row[f"miss_{k}"] = float(risk[k].get(d, np.nan)), float(miss[k].get(d, np.nan))
                    if k:
                        dk = d - pd.DateOffset(days=k)    # today's figure on day D - k, carried forward to D
                        endk = dk + pd.Timedelta(hours=SAMPLE_HOUR)
                        row[f"carry_r48_{k}"], row[f"carry_r24_{k}"] = window(series, endk, None, 48), window(series, endk, None, 24)
                        row[f"carry_risk_{k}"], row[f"carry_miss_{k}"] = float(risk[0].get(dk, np.nan)), float(miss[0].get(dk, np.nan))
                        row[f"carry_day_{k}"] = dk
                end = d + pd.Timedelta(hours=SAMPLE_HOUR)
                row["r48_e"], row["r24_e"] = window(e5, end, None, 48), window(e5, end, None, 24)
                row["risk_e"], row["miss_e"] = float(risk_e.get(d, np.nan)), float(miss_e.get(d, np.nan))
                rows.append(row)
    d = pd.DataFrame(rows)
    for k in LEADS:
        ok = d[f"miss_{k}"] <= MAX_MISSING_SHARE
        d[f"z_{k}"] = np.where(ok, figure(d[f"r48_{k}"], d[f"r24_{k}"], d[f"risk_{k}"], d["day"]), np.nan)
        if k:
            okc = d[f"carry_miss_{k}"] <= MAX_MISSING_SHARE
            d[f"z_carry_{k}"] = np.where(okc, figure(d[f"carry_r48_{k}"], d[f"carry_r24_{k}"], d[f"carry_risk_{k}"],
                                                     d[f"carry_day_{k}"]), np.nan)
    d["z_e"] = np.where(d["miss_e"] <= MAX_MISSING_SHARE, figure(d["r48_e"], d["r24_e"], d["risk_e"], d["day"]), np.nan)
    d["month"] = d["sample_time"].dt.month
    d["over"] = (d["ecoli"] > THRESHOLD).astype(int)
    d["log_ecoli"] = np.log10(d["ecoli"].clip(lower=1))
    out.mkdir(parents=True, exist_ok=True)
    d.to_parquet(out / "days_rows.parquet", index=False)
    audit.update({"samples_in": int(len(samples)), "rows_out": int(len(d)), "drops": drops,
                  "covered_by_lead": {str(k): int(d[f"z_{k}"].notna().sum()) for k in LEADS} | {"era5": int(d["z_e"].notna().sum())},
                  "points_15_or_more_by_lead": {str(k): n_points(d[d[f"z_{k}"].notna()]) for k in LEADS},
                  "rows_by_winter": {str(int(k)): int(v) for k, v in d.groupby("season").size().items()},
                  "lead_cache": os.environ["DIPCAST_CACHE"], "era5_dir": str(era5_dir)})
    (out / "days_rows.audit.json").write_text(json.dumps(audit, indent=1, default=str) + "\n")
    return audit


def n_points(d: pd.DataFrame) -> int:
    return int((d.groupby("bw_id").size() >= MIN_ROWS).sum())


def draws(d: pd.DataFrame, fn) -> np.ndarray:
    """`fn` on DRAWS resamples of river-system winters with replacement, seed SEED (winter_read.draws's method)."""
    rng = np.random.default_rng(SEED)
    blocks = [g for _, g in d.groupby(["system", "season"])]
    out = []
    for _ in range(DRAWS):
        pick = rng.integers(0, len(blocks), len(blocks))
        out.append(fn(pd.concat([blocks[b].assign(_p=blocks[b]["bw_id"] + f"#{i}") for i, b in enumerate(pick)]), "_p"))
    return np.asarray(out, dtype=float)


def with_interval(d: pd.DataFrame, fn) -> dict:
    v = draws(d, fn)
    return {"value": round(float(fn(d, "bw_id")), 4), "ci95": [round(float(x), 4) for x in np.nanpercentile(v, [2.5, 97.5])]}


def raw(col):
    return lambda x, p: wr.rho_raw(x, col, p)


def month_removed(col):
    return lambda x, p: wr.rho_month_removed(x, col, p)


def moves(d: pd.DataFrame, a: str, b: str) -> float:
    """Mean within-point Spearman correlation of two figures, over points with MIN_ROWS or more rows."""
    from scipy.stats import spearmanr
    r = [spearmanr(g[a], g[b])[0] for _, g in d.groupby("bw_id") if len(g) >= MIN_ROWS and g[a].nunique() > 1]
    return round(float(np.mean(r)), 4) if r else float("nan")


def score_lead(d: pd.DataFrame, k: int) -> dict:
    """Both conditions at lead k on the rows covered at lead k, and what is reported beside them."""
    x = d[d[f"z_{k}"].notna()].copy()
    x["z"], x["rain"], x["exposure"] = x[f"z_{k}"], np.log1p(x[f"r48_{k}"].clip(lower=0)), x[f"risk_{k}"]
    res = {"rows": int(len(x)), "points_15_or_more": n_points(x), "systems": int(x["system"].nunique()),
           "winters": sorted(int(v) for v in x["season"].unique())}
    if res["points_15_or_more"] < MIN_POINTS_RUN or res["rows"] < MIN_ROWS_RUN:
        return {**res, "not_run": True}
    c1, c2 = with_interval(x, raw("z")), with_interval(x, month_removed("z"))
    res.update({"condition_1_raw": c1, "condition_1_pass": bool(c1["ci95"][0] > RHO_BAR),
                "condition_2_month_removed": c2, "condition_2_pass": bool(c2["ci95"][0] > RHO_BAR)})
    rep = {"rain_48h_alone": {"raw": with_interval(x, raw("rain")), "month_removed": with_interval(x, month_removed("rain"))},
           "exposure_alone": {"raw": with_interval(x, raw("exposure")), "month_removed": with_interval(x, month_removed("exposure"))},
           "leave_one_system_out": {str(sy): {"condition_1": round(wr.rho_raw(x[x["system"] != sy], "z"), 4),
                                              "condition_2": round(wr.rho_month_removed(x[x["system"] != sy], "z"), 4)}
                                    for sy in sorted(x["system"].unique())},
           "share_over_900": round(float(x["over"].mean()), 4),
           "mean_chance": round(float((1 / (1 + np.exp(-x["z"]))).mean()), 4)}
    if k:
        both = x[x["z_0"].notna()]
        rep["figure_against_lead_0"] = {"rows": int(len(both)), "within_point_rank_correlation": moves(both, "z", "z_0")}
        cx = x[x[f"z_carry_{k}"].notna()].copy()
        cx["carry"] = cx[f"z_carry_{k}"]
        rep["today_carried_forward"] = {
            "rows": int(len(cx)), "raw": with_interval(cx, raw("carry")), "month_removed": with_interval(cx, month_removed("carry")),
            "lead_k_minus_carried_month_removed": with_interval(
                cx, lambda y, p: wr.rho_month_removed(y, "z", p) - wr.rho_month_removed(y, "carry", p))}
    res["reported"] = rep
    return res


def score(d: pd.DataFrame) -> dict:
    res = {"rows": int(len(d)), "points": int(d["bw_id"].nunique()), "over_900": int(d["over"].sum()),
           "share_at_a_lab_limit": round(float(d["ecoli_qual"].isin(["<", ">"]).mean()), 4),
           "by_lead": {str(k): score_lead(d, k) for k in LEADS}}
    e = d[d["z_e"].notna()].copy()
    e["z"] = e["z_e"]
    res["era5_land_lead_0"] = {"rows": int(len(e)), "points_15_or_more": n_points(e),
                               "raw": with_interval(e, raw("z")), "month_removed": with_interval(e, month_removed("z"))}
    passed = []
    for k in LEADS[1:]:
        r = res["by_lead"][str(k)]
        if r.get("not_run") or not (r["condition_1_pass"] and r["condition_2_pass"]):
            break
        passed.append(k)
    res["leads_passed"] = passed
    res["outcome"] = (f"leads 1 to {passed[-1]} pass" if passed else
                      "not run at lead 1" if res["by_lead"]["1"].get("not_run") else "lead 1 fails")
    return res


def check_committed() -> None:
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", str(STATEMENT.relative_to(REPO)),
                            "scripts/river_winter", "scripts/river_unseen", "scripts/replay_ecoli_leads.py",
                            "scripts/validate_ecoli.py", *FROZEN], capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit("the statement, the scripts or a frozen file has uncommitted changes: commit them first")
    text = STATEMENT.read_text()
    for path, h in FROZEN.items():
        if h not in text:
            raise SystemExit(f"{path}'s hash is not named in the statement")
        here = Path(os.environ.get("DIPCAST_ROOT", REPO)) / path
        if sha(here) != h or sha(REPO / path) != h:
            raise SystemExit(f"{path} differs from the statement")
    for v in ("DIPCAST_ROOT", "DIPCAST_STATE", "DIPCAST_CACHE"):
        if v not in os.environ or os.environ[v].startswith(str(REPO.parents[2])):
            raise SystemExit(f"set {v} to a scratch folder")


def main(argv: list[str]) -> None:
    if argv[0] == "counts":
        print(json.dumps(counts(Path(argv[1])), indent=1))
        return
    if argv[0] == "cells":
        c = cells(Path(argv[1]))
        OUT.mkdir(parents=True, exist_ok=True)
        c.to_csv(OUT / "cells.csv", index=False)
        print(c.to_string())
        return
    if argv[0] == "build":
        check_committed()
        print(json.dumps(build(Path(argv[1]), Path(argv[2]), Path(argv[3])), indent=1, default=str))
        return
    assert argv[0] == "read", argv[0]
    check_committed()
    log = OUT / "reads.jsonl"
    if log.exists() and log.read_text().strip():
        raise SystemExit("a read is already logged: the statement allows one")
    rows_p = Path(argv[1]) / "days_rows.parquet"
    res = score(pd.read_parquet(rows_p))
    res["inputs"] = {"days_rows": sha(rows_p), "sealed_samples": SEALED_SHA, **FROZEN}
    print(json.dumps(res, indent=1))
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps({"read_at": stamp, "commit": commit, **res}, indent=1) + "\n")
    with log.open("a") as f:
        f.write(json.dumps({"read_at": stamp, "commit": commit, "outcome": res["outcome"], "leads_passed": res["leads_passed"],
                            "rows": res["rows"], "inputs": res["inputs"],
                            "by_lead": {k: {c: v.get(c) for c in ("rows", "condition_1_raw", "condition_2_month_removed")}
                                        for k, v in res["by_lead"].items()}}) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
