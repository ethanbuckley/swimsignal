"""C1 on rain already fallen by the build, stage A (docs/COASTAL-C1F-STATEMENT-2026-12.md). Two steps, in this order:

    uv run python scripts/coastal_c1/fallen.py fit --rain "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain"
    uv run python scripts/coastal_c1/fallen.py score --fetch "$HOME/dipcast-scratch/coastal-c1-backtest" \\
        --rain "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain" --sha <the hash in the statement>

`fit` fits C1's form on the committed 2022 to 2026 samples with ERA5-Land rain over the 24 and 72 hours ending 06:00
Europe/London on the sample's day, and writes data/research/coastal/c1f_frozen.v1.json. It reads no 2012 to 2021
row. `score` checks that file's hash, refuses if a stage A read is already logged, and scores 2012 to 2021 once
against C0 as frozen in c1_frozen.v1.json. Neither makes a request.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "coastal_baselines"))
import backtest as bt  # noqa: E402
import c1  # noqa: E402
import fit as c1fit  # noqa: E402

COASTAL = REPO / "data" / "research" / "coastal"
C1_FROZEN = COASTAL / "c1_frozen.v1.json"
FROZEN = COASTAL / "c1f_frozen.v1.json"
OUT = REPO / "docs" / "coastal-c1f"
STATEMENT = "docs/COASTAL-C1F-STATEMENT-2026-12.md"
HOURS = (24, 72)
TZ, ISSUE_HOUR = "Europe/London", 6
SEED = 20261207


def issue_time_utc(times: pd.Series) -> pd.DatetimeIndex:
    """06:00 Europe/London on each sample's local day, in UTC: the hour a build would run."""
    local = pd.DatetimeIndex(times).tz_convert(TZ)
    return (local.normalize() + pd.Timedelta(hours=ISSUE_HOUR)).tz_convert("UTC")


def fallen_rain(df: pd.DataFrame, rain_dir: Path, years) -> pd.DataFrame:
    """f24 and f72: ERA5-Land rain over the hours ending at or before 06:00 local on the sample's day."""
    df = df.copy()
    df["t_issue"] = issue_time_utc(df["time"])
    for h in HOURS:
        df[f"f{h}"] = np.nan
    for cell, g in df.groupby("cell", sort=True):
        if cell is None:
            continue
        rain = c1.load_cell(rain_dir, cell, years)
        for h in HOURS:
            df.loc[g.index, f"f{h}"] = c1.window_sums(g["t_issue"], rain, h)[0]
    return df


def covered(df: pd.DataFrame, prefix: str) -> np.ndarray:
    return np.all([df[f"{prefix}{h}"].notna().to_numpy() for h in HOURS], axis=0)


def frozen_rate(tab: dict, sites) -> np.ndarray:
    p0, m = tab["p0"], tab["m"]
    return np.array([(tab["sites"].get(s, {"k": 0})["k"] + m * p0) / (tab["sites"].get(s, {"n": 0})["n"] + m)
                     for s in sites])


# ------------------------------------------------------------------ fit
def fit(a) -> int:
    old = json.loads(C1_FROZEN.read_text())
    assert tuple(old["window"]["hours"]) == HOURS
    df, info = c1fit.rows(c1fit.SAMPLES, c1fit.SITES, a.rain, c1fit.FIT_YEARS)
    df = fallen_rain(df, a.rain, c1fit.FIT_YEARS)
    cov = covered(df, "f")
    site, year, month = df["site_id"].to_numpy(), df["year"].to_numpy(), df["month"].to_numpy()
    last = df[["x_last1", "x_last2"]].to_numpy()
    rain = np.nan_to_num(df[[f"f{h}" for h in HOURS]].to_numpy())
    models = {}
    for target in c1.LINES:
        y = df[target].to_numpy()
        tab = c1.site_table(site, year, y)                       # the same table c1_frozen holds
        assert abs(tab["p0"] - old["site_tables"][target]["p0"]) < 1e-12
        rate = c1.site_rate(tab, site, year, leave_own_year=True)
        models[target] = {"C1F": c1fit.fit(c1.design(rate, month, last, rain)[cov], y[cov])}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    frozen = {"schema": "coastal-c1f-frozen", "version": 1, "stage": "A", "statement": STATEMENT,
              "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"), "code_commit": commit,
              "fit_years": list(c1fit.FIT_YEARS), "months": list(c1.MONTHS),
              "window": {"hours": list(HOURS), "ends": f"{ISSUE_HOUR:02d}:00 {TZ} on the sample's day"},
              "features": old["features"], "models": models,
              "comparator": {"file": "data/research/coastal/c1_frozen.v1.json", "sha256": c1.sha256(C1_FROZEN),
                             "use": "C0, C1 and the site tables, unchanged"},
              "rain": {"source": old["rain"]["source"], "min_cover": c1.MIN_COVER},
              "samples": {"file": "data/research/coastal/samples.parquet", "sha256": c1.sha256(c1fit.SAMPLES)},
              "fit_rows": {"rows": int(len(df)), "covered": int(cov.sum()),
                           "over_500_covered": int(df.loc[cov, "over_500"].sum())}}
    FROZEN.write_bytes(c1.canonical(frozen))
    print(json.dumps({**info, **frozen["fit_rows"], "sha256": c1.sha256(FROZEN)}, indent=1))
    return 0


# ------------------------------------------------------------------ score
def compare(df: pd.DataFrame, p: dict, target: str, keep: np.ndarray, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    d = df[keep]
    y = d[target].to_numpy()
    s, t, ns, nt = bt.cells_of(d)
    sq = {k: (v[keep] - y) ** 2 for k, v in p.items()}
    diff = sq["C1F"] - sq["C0"]
    out = {"rows": int(keep.sum()), "exceedances": int(y.sum()), "sites": ns, "seasons": nt,
           "brier": {k: float(v.mean()) for k, v in sq.items()},
           "difference_c1f_minus_c0": float(diff.mean()),
           "interval_two_way": bt.ci(bt.two_way_mean(diff, s, t, ns, nt, rng)),
           "interval_sites_only": bt.ci(bt.two_way_mean(diff, s, t, ns, nt, rng, sites_only=True))}
    by = {}
    for yr in sorted(d["year"].unique()):
        k = (d["year"] == yr).to_numpy()
        by[str(int(yr))] = {"rows": int(k.sum()), "exceedances": int(y[k].sum()), "difference": float(diff[k].mean())}
    out["by_season"] = by
    out["seasons_below_zero"] = sum(v["difference"] < 0 for v in by.values())
    cost = sq["C1F"] - sq["C1"]                                   # what stopping at 06:00 costs; decides nothing
    out["c1f_minus_c1"] = {"difference": float(cost.mean()),
                           "interval_two_way": bt.ci(bt.two_way_mean(cost, s, t, ns, nt, rng))}
    c1c0 = sq["C1"] - sq["C0"]
    out["c1_minus_c0_same_rows"] = {"difference": float(c1c0.mean()),
                                    "interval_two_way": bt.ci(bt.two_way_mean(c1c0, s, t, ns, nt, rng))}
    out["auc"] = {k: {"value": float(roc_auc_score(y, v[keep])),
                      "interval": bt.auc_interval(y, v[keep], s, t, ns, nt, rng)} for k, v in p.items()}
    out["calibration_c1f"] = bt.calibration(y, p["C1F"][keep])
    return out


def verdict(main: dict) -> str:
    if main["exceedances"] < bt.MIN_EXCEEDANCES:
        return "too few"
    if main["difference_c1f_minus_c0"] >= 0:
        return "not supported"
    if main["interval_two_way"][1] < 0 and main["seasons_below_zero"] >= bt.MIN_SEASONS_AGREE:
        return "supported"
    return "mixed"


def score(a) -> int:
    reads = OUT / "reads.jsonl"
    if reads.exists() and any(json.loads(x).get("stage") == "A" for x in reads.read_text().splitlines() if x.strip()):
        print("A stage A read is already logged. It is scored once.", file=sys.stderr)
        return 2
    got = c1.sha256(FROZEN)
    if got != a.sha:
        print(f"Frozen file hash {got} is not {a.sha}. Stopped.", file=sys.stderr)
        return 3
    new, old = json.loads(FROZEN.read_text()), json.loads(C1_FROZEN.read_text())
    if c1.sha256(C1_FROZEN) != new["comparator"]["sha256"]:
        print("c1_frozen.v1.json is not the file the freeze named. Stopped.", file=sys.stderr)
        return 3

    rows, info = bt.backtest_rows(a.fetch)
    df = fallen_rain(bt.features(rows, old, a.rain), a.rain, bt.YEARS)
    cov = covered(df, "f") & covered(df, "r")
    info.update(rows=len(df), sites=int(df["site_id"].nunique()), covered_rows=int(cov.sum()),
                uncovered_by_0600_window=int((~covered(df, "f")).sum()),
                samples_before_0600=int((df["t_utc"] < df["t_issue"]).sum()),
                median_hours_issue_to_sample=float(((df["t_utc"] - df["t_issue"]).dt.total_seconds() / 3600).median()))

    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    OUT.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with reads.open("a") as f:
        f.write(json.dumps({"stage": "A", "at": now, "commit": commit, "frozen_sha256": got}) + "\n")

    def preds(target: str) -> dict:
        p = bt.predictions(df, old, target)
        rate = frozen_rate(old["site_tables"][target], df["site_id"])
        X = c1.design(rate, df["month"].to_numpy(), df[["x_last1", "x_last2"]].to_numpy(),
                      np.nan_to_num(df[[f"f{h}" for h in HOURS]].to_numpy()))
        return {"C0": p["C0"], "C1": p["C1"], "C1F": c1.predict(new["models"][target]["C1F"], X)}

    res = {"stage": "A", "read_at": now, "commit": commit, "frozen_sha256": got, "window": new["window"], "rows": info}
    res["main"] = compare(df, preds("over_500"), "over_500", cov, SEED)
    res["verdict"] = verdict(res["main"])
    late = cov & df["year"].isin(bt.LATE).to_numpy()
    res["reported"] = {"seasons_2015_to_2021": compare(df, preds("over_500"), "over_500", late, SEED + 1),
                       "over_250": compare(df, preds("over_250"), "over_250", cov, SEED + 2)}
    r24 = np.corrcoef(np.log1p(df.loc[cov, "f24"]), np.log1p(df.loc[cov, "r24"]))[0, 1]
    r72 = np.corrcoef(np.log1p(df.loc[cov, "f72"]), np.log1p(df.loc[cov, "r72"]))[0, 1]
    res["reported"]["rain_to_0600_against_rain_to_sample_log1p_r"] = {"24": float(r24), "72": float(r72)}
    (OUT / "result_a.json").write_bytes(c1.canonical(res))
    m = res["main"]
    print(json.dumps({"verdict": res["verdict"], "difference": m["difference_c1f_minus_c0"],
                      "interval": m["interval_two_way"], "seasons_below_zero": m["seasons_below_zero"],
                      "exceedances": m["exceedances"], "rows": m["rows"]}, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="step", required=True)
    f = sub.add_parser("fit")
    f.add_argument("--rain", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--fetch", type=Path, required=True)
    s.add_argument("--rain", type=Path, required=True)
    s.add_argument("--sha", required=True, help="the frozen file's SHA-256 as committed in the statement")
    a = ap.parse_args(argv)
    return fit(a) if a.step == "fit" else score(a)


if __name__ == "__main__":
    sys.exit(main())
