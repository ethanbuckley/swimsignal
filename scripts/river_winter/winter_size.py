"""The test of docs/RIVER-WINTER-SIZE-STATEMENT-2026-12.md: a winter refit of the river E. coli chance, fitted on the
even winters, scored once for its size on the odd winters (the reserve) at river points with overflows upstream.

    export DIPCAST_ROOT=<scratch copy of data/> DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch ERA5-Land cells>
    export PYTHONPATH=src
    python scripts/river_winter/winter_read.py build <samples.parquet> <rows dir>   # the read half, already read
    python scripts/river_winter/winter_size.py fit <rows dir>
    python scripts/river_winter/winter_size.py build-reserve <samples.parquet> <rows dir>
    python scripts/river_winter/winter_size.py read <rows dir>
    python scripts/river_winter/winter_size.py swim <winter hindcast dir> <summer held-out rows>

`fit` refuses unless the rebuilt read-half rows match the winter read's file. `build-reserve` and `read` refuse unless
the statement, the scripts and the refit are committed and the refit's hash is the one the statement names. `read`
writes docs/river-winter-size/result.json and appends to docs/river-winter-size/reads.jsonl whatever it shows; a
second read is refused. `swim` loads no reserve row."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import winter_read as w  # noqa: E402

STATEMENT = REPO / "docs" / "RIVER-WINTER-SIZE-STATEMENT-2026-12.md"
OUT = REPO / "docs" / "river-winter-size"
REFIT = OUT / "winter_refit.json"
WINTER_READ_ROWS_SHA = "6b8e0af34fc5e94f67e7742698edc5c6430a1ef25d62f53a6c6de98519eafae4"   # the winter read's winter_rows_kept
# Amendment 1: the rebuild reproduces every recorded figure to the fourth decimal but not the bytes; fit on this file.
READ_ROWS_SHA = "b2d7614139f871cb202a029d2e3658e3de480e4113eb0d1dbdd0791f6876951e"
REFIT_SHA = "464df783e07e6b375deccd01d66c3d4ba3a62b9a17932edf552d7326feae0c78"   # frozen 14 Dec 2026, before build-reserve
FEATURES = ["lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos"]   # production's river form
CUTS = (0.10, 0.25, 0.50)                         # levels.js ECOLI_CUTS
BANDS = ("low", "moderate", "high", "very high")
WIDEN, MARGIN, MIN_BAND_ROWS = 0.05, 0.075, 100
MIN_RESERVE_ROWS, MIN_SYSTEMS = 1500, 10
SEED, DRAWS = 20261214, 2000
MONTH_GROUPS = w.MONTH_GROUPS


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def band(p: np.ndarray) -> np.ndarray:
    return np.asarray(BANDS)[np.searchsorted(CUTS, np.asarray(p, float), side="right")]


def band_range(name: str) -> tuple[float, float]:
    """The band's range widened by WIDEN each side, held inside 0 to 1."""
    edges = (0.0, *CUTS, 1.0)
    i = BANDS.index(name)
    return max(0.0, edges[i] - WIDEN), min(1.0, edges[i + 1] + WIDEN)


# --- the refit -----------------------------------------------------------------------------------------------------

def fit_refit(d: pd.DataFrame) -> dict:
    """Production's river form refitted on `d` with production's routine and setting, and the usual rates."""
    from dipcast.model import ecoli
    m = ecoli.fit(d, d["over"].to_numpy(int), FEATURES, C=1.0,
                  meta={"target": "E. coli > 900 cfu/100 ml", "rule": "river-winter-refit-v1",
                        "rows": int(len(d)), "points": int(d["bw_id"].nunique()),
                        "winters": sorted(int(s) for s in d["season"].unique()),
                        "statement": STATEMENT.name, "fitted_on_sha256": READ_ROWS_SHA})
    by_month = d.groupby("month")["over"].mean()
    return {"coef": m.coef, "intercept": m.intercept, "mean": m.mean, "scale": m.scale, "meta": m.meta,
            "usual_rate": float(d["over"].mean()),
            "usual_rate_by_month": {str(int(k)): float(v) for k, v in by_month.items()}}


def same_figures(d: pd.DataFrame) -> None:
    """Amendment 1's check: the rows reproduce the winter read's recorded level and correlations to the fourth decimal."""
    rec = json.loads((w.OUT / "result.json").read_text())
    x = w.add_figures(d, json.loads(w.CANDIDATE.read_text()), json.loads(w.PRODUCTION.read_text()))
    if w.level(x) != rec["reported"]["level"] or w.figures(x) != rec["reported"]["rho_by_figure"]:
        raise SystemExit("the rebuilt rows do not reproduce the winter read's recorded figures: nothing is fitted")


def predict(model: dict, d: pd.DataFrame) -> np.ndarray:
    z = np.full(len(d), model["intercept"], dtype=float)
    for f, b in model["coef"].items():
        z = z + b * (d[f].to_numpy(float) - model["mean"][f]) / model["scale"][f]
    return 1.0 / (1.0 + np.exp(-z))


def fit(rows_dir: Path) -> dict:
    f = rows_dir / "winter_rows_kept.parquet"
    got = sha(f)
    if got != READ_ROWS_SHA:
        raise SystemExit(f"the rebuilt read-half rows are {got[:16]}, not {READ_ROWS_SHA[:16]} (amendment 1): "
                         "nothing is fitted; record the difference as an amendment first")
    d = pd.read_parquet(f)
    same_figures(d)
    model = fit_refit(d)
    OUT.mkdir(parents=True, exist_ok=True)
    REFIT.write_text(json.dumps(model, indent=1) + "\n")
    return {"refit": str(REFIT.relative_to(REPO)), "sha256": sha(REFIT), "rows": int(len(d)),
            "usual_rate": round(model["usual_rate"], 4)}


# --- the reserve -----------------------------------------------------------------------------------------------------

def check_committed() -> None:
    paths = [str(STATEMENT.relative_to(REPO)), "scripts/river_winter", "scripts/river_unseen", str(REFIT.relative_to(REPO)),
             "data/processed/ecoli_model.json"]
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", *paths],
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit("the statement, the scripts or the refit has uncommitted changes: commit them first")
    if not REFIT_SHA or not REFIT.exists() or sha(REFIT) != REFIT_SHA:
        raise SystemExit("the refit is missing or is not the file whose hash this script names")
    text = STATEMENT.read_text()
    for h in (REFIT_SHA, w.SEALED_SHA, READ_ROWS_SHA, WINTER_READ_ROWS_SHA, w.PRODUCTION_SHA):
        if h[:8] not in text:
            raise SystemExit(f"{h[:8]} is not named in the statement")
    assert sha(w.PRODUCTION) == w.PRODUCTION_SHA, "production's file has changed"


def load_reserve(sealed: Path) -> pd.DataFrame:
    """The reserve's rows at the kept points (all with overflows upstream), results read for their ids only. Rows at
    points with no overflow upstream are not loaded."""
    assert sha(sealed) == w.SEALED_SHA, "not the sealed table the statement names"
    s = w.without_results(sealed)
    s = s[w.winter_mask(s) & (w.winter_of(s["year"], s["month"]) % 2 == 1)]
    s = s[s["point"].isin(w.br.which_points(pd.read_csv(w.POINTS), "kept")["point"])]
    return w.with_results(sealed, s)


def build_reserve(sealed: Path, rows_dir: Path) -> dict:
    check_committed()
    s = load_reserve(sealed)
    assert not (s["time"].str.slice(0, 10) < w.FIRST_DAY).any()
    s["kept"] = True   # point_samples keeps rows flagged kept in the named span; the winter rule is applied above
    samples, audit = w.br.point_samples(s, pd.read_csv(w.POINTS), pd.read_csv(w.SYSTEMS), "held_out", "kept")
    rows, built = w.build_set(samples, no_overflow=False)
    rows["season"] = w.winter_of(rows["sample_time"].dt.year, rows["sample_time"].dt.month)
    rows.to_parquet(rows_dir / "reserve_rows_kept.parquet", index=False)
    audit.update(built)
    audit["rows_in"], audit["rows_built"] = int(len(s)), int(len(rows))
    audit["rows_by_winter"] = {str(int(k)): int(v) for k, v in rows.groupby("season").size().items()}
    audit["systems"] = int(rows["system"].nunique())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "reserve_rows.audit.json").write_text(json.dumps(audit, indent=1, default=int) + "\n")
    return {k: audit[k] for k in ("rows_in", "rows_built", "systems", "rows_by_winter")}   # counts only, no result


# --- scoring ---------------------------------------------------------------------------------------------------------

def brier(p, y) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def with_figures(d: pd.DataFrame, model: dict, prod: dict) -> pd.DataFrame:
    d = d.reset_index(drop=True).copy()
    d["p_refit"], d["p_prod"] = predict(model, d), w.rd.production_deployed(prod, d)
    d["z_refit"], d["z_prod"] = np.log(d["p_refit"] / (1 - d["p_refit"])), np.log(d["p_prod"] / (1 - d["p_prod"]))
    d["p_usual"] = model["usual_rate"]
    d["p_usual_month"] = d["month"].astype(int).astype(str).map(model["usual_rate_by_month"]).astype(float)
    d["ecoli_band"] = band(d["p_refit"])
    d["prod_band"] = band(d["p_prod"])
    return d


def c1(d: pd.DataFrame, _p: str = "bw_id") -> float:
    return brier(d["p_refit"], d["over"]) - brier(d["p_usual"], d["over"])


def c2(d: pd.DataFrame, _p: str = "bw_id") -> float:
    return brier(d["p_refit"], d["over"]) - brier(d["p_usual_month"], d["over"])


def c3(d: pd.DataFrame, _p: str = "bw_id") -> float:
    return float(d["p_refit"].mean() - d["over"].mean())


def draws(d: pd.DataFrame, fn) -> np.ndarray:
    """`fn` on DRAWS resamples of river-system winters drawn with replacement (the winter read's method, this seed)."""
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


def bands(d: pd.DataFrame, col: str = "ecoli_band", interval: bool = True) -> dict:
    out = {}
    for b in BANDS:
        x = d[d[col] == b]
        lo, hi = band_range(b)
        row = {"rows": int(len(x)), "share_over_900": round(float(x["over"].mean()), 4) if len(x) else None,
               "allowed": [round(lo, 3), round(hi, 3)]}
        if len(x) >= MIN_BAND_ROWS:
            row["judged"] = True
            row["pass"] = bool(lo <= x["over"].mean() <= hi)
            if interval:
                row["share_ci95"] = with_interval(d, lambda y, _p, b=b: float(y.loc[y[col] == b, "over"].mean())
                                                  if (y[col] == b).any() else np.nan)["ci95"]
        else:
            row["judged"] = False
        out[b] = row
    return out


def calibration(d: pd.DataFrame, _p: str = "bw_id") -> tuple[float, float]:
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression(C=1e6, max_iter=5000).fit(d[["z_refit"]].to_numpy(), d["over"].to_numpy(int))
    return float(lr.intercept_[0]), float(lr.coef_[0][0])


def conditions(d: pd.DataFrame, interval: bool = True) -> dict:
    out = {}
    for name, fn in (("condition_1_vs_usual_rate", c1), ("condition_2_vs_usual_rate_for_month", c2),
                     ("condition_3_mean_chance_minus_share", c3)):
        out[name] = with_interval(d, fn) if interval else {"value": round(fn(d), 4)}
    out["condition_1_pass"] = bool(interval and out["condition_1_vs_usual_rate"]["ci95"][1] < 0)
    out["condition_2_pass"] = bool(interval and out["condition_2_vs_usual_rate_for_month"]["ci95"][1] < 0)
    ci = out["condition_3_mean_chance_minus_share"].get("ci95", [np.nan, np.nan])
    out["condition_3_pass"] = bool(interval and -MARGIN <= ci[0] and ci[1] <= MARGIN)
    out["condition_4_bands"] = bands(d, interval=interval)
    judged = [v for v in out["condition_4_bands"].values() if v["judged"]]
    out["condition_4_pass"] = bool(judged) and all(v["pass"] for v in judged)
    return out


def outcome(res: dict) -> str:
    if res["rows"] < MIN_RESERVE_ROWS or res["systems"] < MIN_SYSTEMS:
        return "not run: too few rows or systems"
    c = res["conditions"]
    if all(c[f"condition_{i}_pass"] for i in (1, 2, 3, 4)):
        return "all four pass"
    if c["condition_1_pass"] and c["condition_2_pass"]:
        return "beats the usual rates; size does not hold (condition 3 or 4 fails)"
    return "fails: not better than the usual rate or the usual rate for the month"


def score(d: pd.DataFrame, model: dict, prod: dict) -> dict:
    res = {"rows": int(len(d)), "points": int(d["bw_id"].nunique()), "points_15_or_more": w.n_points(d),
           "systems": int(d["system"].nunique()), "system_winters": int(d.groupby(["system", "season"]).ngroups),
           "winters": sorted(int(s) for s in d["season"].unique()), "over_900": int(d["over"].sum()),
           "share_over_900": round(float(d["over"].mean()), 4)}
    if res["rows"] < MIN_RESERVE_ROWS or res["systems"] < MIN_SYSTEMS:
        res["outcome"] = outcome(res)
        return res
    res["conditions"] = conditions(d)
    res["outcome"] = outcome(res)
    a, b = calibration(d)
    cal = draws(d, lambda x, _p: calibration(x)[1])
    cal_a = draws(d, lambda x, _p: calibration(x)[0])
    rep = {
        "refit": {"mean_chance": round(float(d["p_refit"].mean()), 4), "brier": round(brier(d["p_refit"], d["over"]), 4),
                  "calibration_intercept": {"value": round(a, 4), "ci95": [round(float(x), 4) for x in np.nanpercentile(cal_a, [2.5, 97.5])]},
                  "calibration_slope": {"value": round(b, 4), "ci95": [round(float(x), 4) for x in np.nanpercentile(cal, [2.5, 97.5])]}},
        "production": {"mean_chance": round(float(d["p_prod"].mean()), 4), "brier": round(brier(d["p_prod"], d["over"]), 4),
                       "bands": bands(d, "prod_band", interval=False)},
        "usual_rate": {"value": round(model["usual_rate"], 4), "brier": round(brier(d["p_usual"], d["over"]), 4)},
        "usual_rate_for_month": {"brier": round(brier(d["p_usual_month"], d["over"]), 4)},
        "order": {"refit": {"raw": w.with_interval(d, lambda x, p: w.rho_raw(x, "z_refit", p)),
                            "month_removed": w.with_interval(d, lambda x, p: w.rho_month_removed(x, "z_refit", p))},
                  "production": {"raw": round(w.rho_raw(d, "z_prod"), 4), "month_removed": round(w.rho_month_removed(d, "z_prod"), 4)},
                  "refit_minus_production_month_removed": w.with_interval(
                      d, lambda x, p: w.rho_month_removed(x, "z_refit", p) - w.rho_month_removed(x, "z_prod", p))},
        "coefficients": {"refit": model["coef"], "refit_intercept": model["intercept"],
                         "production": prod["coef"], "production_intercept": prod["intercept"]},
    }
    subsets = {k: d[d["month"].isin(m)] for k, m in MONTH_GROUPS.items()}
    subsets.update({"winters_2013_2015": d[d["season"] <= 2015], "winters_2017_2023": d[d["season"] >= 2017]})
    rep["subsets"] = {k: {"rows": int(len(x)), "share_over_900": round(float(x["over"].mean()), 4),
                          "mean_refit_chance": round(float(x["p_refit"].mean()), 4), **summary(x)}
                      for k, x in subsets.items() if len(x)}
    rep["leave_one_system_out"] = {str(s): {"rows": int((d["system"] != s).sum()), **summary(d[d["system"] != s])}
                                   for s in sorted(d["system"].unique())}
    res["reported"] = rep
    return res


def summary(x: pd.DataFrame) -> dict:
    """The four conditions' values without intervals, for subsets."""
    b = bands(x, interval=False)
    return {"condition_1": round(c1(x), 4), "condition_2": round(c2(x), 4), "condition_3": round(c3(x), 4),
            "condition_4": {k: v["share_over_900"] for k, v in b.items() if v["judged"]}}


def read(rows_dir: Path) -> dict:
    check_committed()
    log = OUT / "reads.jsonl"
    if log.exists() and log.read_text().strip():
        raise SystemExit("this statement has been read once already; a second read is refused")
    f = rows_dir / "reserve_rows_kept.parquet"
    model, prod = json.loads(REFIT.read_text()), json.loads(w.PRODUCTION.read_text())
    d = with_figures(pd.read_parquet(f), model, prod)
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True).stdout.strip()
    res = {"read_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "commit": commit, **score(d, model, prod),
           "inputs": {"reserve_rows_kept": sha(f), "refit": REFIT_SHA, "production": w.PRODUCTION_SHA,
                      "sealed_samples": w.SEALED_SHA, "read_rows": READ_ROWS_SHA}}
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    with log.open("a") as fh:
        fh.write(json.dumps({"read_at": res["read_at"], "commit": commit, "rows": res["rows"], "outcome": res["outcome"]}) + "\n")
    return res


# --- the bathing-water check (no reserve row) ------------------------------------------------------------------------

def swim(hindcast_dir: Path, summer_rows: Path) -> dict:
    """Check 1: the refit's band on every winter day at the river places, from the site's inputs, beside production's.
    Check 2: the summer gap at monitoring points from rows already read, and check 1 again with the refit lowered by
    it. Writes docs/river-winter-size/swim_check.json. Loads no reserve row and no winter result."""
    from dipcast.model import ecoli
    model, prod = json.loads(REFIT.read_text()), json.loads(w.PRODUCTION.read_text())
    days = pd.read_parquet(hindcast_dir / "river_usual_winter_days.parquet")
    places = json.loads((REPO / "data" / "processed" / "river_usual_winter.v1.json").read_text())["spots"]
    days = days[days["p"].notna() & days["key"].isin(places)].copy()   # the 69 places with winter cut-points
    X = ecoli.features(days["rain_48h"], days["rain_24h"], days["risk"], np.zeros(len(days)), days["sample_time"])
    z = np.log(predict(model, X) / (1 - predict(model, X)))
    summer = pd.read_parquet(summer_rows)
    p_summer = w.rd.production_deployed(prod, summer)
    share, mean_p = float(summer["over"].mean()), float(np.mean(p_summer))
    gap = float(np.log(share / (1 - share)) - np.log(mean_p / (1 - mean_p)))
    days["p_refit"], days["p_refit_less_gap"] = 1 / (1 + np.exp(-z)), 1 / (1 + np.exp(-(z - gap)))
    out = {"days": int(len(days)), "places": int(days["id"].nunique()),
           "first_day": str(days["day"].min().date()), "last_day": str(days["day"].max().date()),
           "summer_gap": {"rows": int(len(summer)), "points": int(summer["bw_id"].nunique()),
                          "share_over_900": round(share, 4), "production_mean_chance": round(mean_p, 4),
                          "gap_log_odds": round(gap, 4)}}
    for name, col in (("refit", "p_refit"), ("refit_less_summer_gap", "p_refit_less_gap"), ("production", "p")):
        b = pd.Series(band(days[col]))
        out[name] = {"mean_chance": round(float(days[col].mean()), 4),
                     "share_of_days": {k: round(float((b == k).mean()), 4) for k in BANDS}}
        per = days.assign(b=band(days[col])).groupby("id")["b"].agg(lambda s: s.value_counts(normalize=True).idxmax())
        out[name]["places_by_most_common_band"] = {k: int((per == k).sum()) for k in BANDS}
    a, b2 = band(days["p_refit"]), band(days["p_refit_less_gap"])
    rank = {k: i for i, k in enumerate(BANDS)}
    step = np.abs(np.vectorize(rank.get)(a) - np.vectorize(rank.get)(b2))
    out["share_of_days_moved_by_the_gap"] = round(float((a != b2).mean()), 4)
    out["max_band_steps_moved"] = int(step.max()) if len(step) else 0
    per_place = days.assign(moved=a != b2).groupby("id")["moved"].mean()
    out["places_with_most_days_moved"] = int((per_place > 0.5).sum())
    (OUT / "swim_check.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def main(argv: list[str]) -> None:
    cmd, *rest = argv
    if cmd == "fit":
        print(json.dumps(fit(Path(rest[0])), indent=1))
    elif cmd == "build-reserve":
        print(json.dumps(build_reserve(Path(rest[0]), Path(rest[1])), indent=1))
    elif cmd == "read":
        res = read(Path(rest[0]))
        print(json.dumps({k: res[k] for k in ("rows", "systems", "share_over_900", "outcome")}, indent=1))
    elif cmd == "swim":
        print(json.dumps(swim(Path(rest[0]), Path(rest[1])), indent=1))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
