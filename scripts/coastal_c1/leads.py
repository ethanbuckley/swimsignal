"""C1 on forecast rain, by lead time (docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md). Two steps, in this order:

    uv run python scripts/coastal_c1/leads.py refit --fetch "$HOME/dipcast-scratch/coastal-c1-backtest" \\
        --era5 "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain"
    uv run python scripts/coastal_c1/leads.py score --leads "$HOME/dipcast-scratch/coastal-c1-leads" \\
        --era5 "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain" --sha <the hash in the statement>

`refit` fits C0, C1 and R on 2012 to 2023 with ERA5-Land rain to the sample's hour, as C1 was fitted, and writes
data/research/coastal/c1_leads_refit.v1.json. It reads no forecast rain. `score` checks that file's hash, refuses if a
read is already logged, and scores 2024 to 2026 once with the rain a build at 06:00 on day D - k would have held.
No request is made by either.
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
import c1  # noqa: E402
import fit as c1fit  # noqa: E402

SAMPLES = REPO / "data" / "research" / "coastal" / "samples.parquet"
SITES = REPO / "data" / "research" / "coastal" / "sites.csv"
REFIT = REPO / "data" / "research" / "coastal" / "c1_leads_refit.v1.json"
OUT = REPO / "docs" / "coastal-c1"
FIT_OLD, FIT_NEW, SCORE_YEARS = tuple(range(2012, 2022)), (2022, 2023), (2024, 2025, 2026)
HOURS = (24, 72)
LEADS = (0, 1, 2, 3, 4)
TZ = "Europe/London"
ISSUE_HOUR, END_HOUR = 6, 12
SEED, RESAMPLES = 20261204, 2000
MIN_EXCEEDANCES, MIN_SEASONS = 150, 2
KEEP = ["site_id", "time", "year", "month", "ecoli", "ecoli_qual"]


# ------------------------------------------------------------------ rows and the refit
def with_features(df: pd.DataFrame, era5: Path, years) -> pd.DataFrame:
    """Targets, the last sample, and ERA5-Land rain to the sample's hour over HOURS: C1's own features."""
    df = df.sort_values(["site_id", "time"]).reset_index(drop=True)
    cells = c1.site_cells(pd.read_csv(SITES))
    df["cell"] = df["site_id"].map(lambda s: cells.get(s))
    df["t_utc"] = pd.DatetimeIndex(df["time"]).tz_convert("UTC")
    for name, line in c1.LINES.items():
        df[name] = c1.over(df["ecoli"], df["ecoli_qual"], line).astype(int)
    last = c1.last_sample(df)
    df["x_last1"], df["x_last2"] = last[:, 0], last[:, 1]
    for h in HOURS:
        df[f"r{h}"] = np.nan
    for cell, g in df.groupby("cell", sort=True):
        rain = c1.load_cell(era5, cell, years)
        for h in HOURS:
            df.loc[g.index, f"r{h}"] = c1.window_sums(g["t_utc"], rain, h)[0]
    return df


def table_rows(years) -> pd.DataFrame:
    df = pd.read_parquet(SAMPLES)
    return df[df["year"].isin(years) & df["month"].isin(c1.MONTHS) & df["ecoli"].notna()][KEEP].copy()


def fit_rows(fetch: Path, era5: Path) -> pd.DataFrame:
    import backtest  # the 2012-21 rows, parsed and mapped as the C1 backtest read them
    old, _ = backtest.backtest_rows(fetch)
    df = pd.concat([old[KEEP], table_rows(FIT_NEW)], ignore_index=True)
    return with_features(df, era5, (*FIT_OLD, *FIT_NEW))


def refit(df: pd.DataFrame) -> dict:
    """C0, C1 and R for each line, on the rows whose rain windows are covered, with each row's site rate leaving its
    own year out (as C1's fit), and the site table over every fit year for scoring."""
    cov = df[[f"r{h}" for h in HOURS]].notna().all(axis=1).to_numpy()
    d = df[cov]
    site, year, month = d["site_id"].to_numpy(), d["year"].to_numpy(), d["month"].to_numpy()
    last, rain = d[["x_last1", "x_last2"]].to_numpy(), d[[f"r{h}" for h in HOURS]].to_numpy()
    out = {"form": "C1 (docs/COASTAL-C1-PROTOCOL-2026-11.md), window W1", "fit_years": [*FIT_OLD, *FIT_NEW],
           "window": {"hours": list(HOURS)}, "rows": int(len(d)), "rows_not_covered": int((~cov).sum()),
           "models": {}, "site_tables": {}}
    for target in c1.LINES:
        y = d[target].to_numpy()
        tab = c1.site_table(site, year, y)
        rate = c1.site_rate(tab, site, year, leave_own_year=True)
        out["models"][target] = {"R": c1fit.fit(c1.design(rate, month, None, None), y),
                                 "C0": c1fit.fit(c1.design(rate, month, last, None), y),
                                 "C1": c1fit.fit(c1.design(rate, month, last, rain), y)}
        out["site_tables"][target] = {"p0": tab["p0"], "m": tab["m"], "exceedances": int(y.sum()),
                                      "sites": {s: {"k": tab["k"][s], "n": tab["n"][s]} for s in sorted(tab["k"])}}
    return out


# ------------------------------------------------------------------ the rain at issue time
def issue_window(target_day: pd.Timestamp, lead: int, hours: int) -> tuple[pd.DatetimeIndex, np.ndarray]:
    """The hour-ending labels (UTC) of the `hours` hours to 12:00 Europe/London on `target_day`, and for each the
    archive column a build at 06:00 Europe/London on target_day - lead would have had: 0 for an hour ending at or
    before the issue time, else the hours from the issue time to that hour, over 24, rounded up."""
    day = pd.Timestamp(target_day).tz_localize(None).normalize()
    end = (day + pd.Timedelta(hours=END_HOUR)).tz_localize(TZ).tz_convert("UTC")
    issue = (day - pd.Timedelta(days=lead) + pd.Timedelta(hours=ISSUE_HOUR)).tz_localize(TZ).tz_convert("UTC")
    labels = pd.date_range(end=end, periods=hours, freq="h")
    ahead = (labels - issue) / pd.Timedelta(hours=1)
    return labels, np.where(ahead <= 0, 0, np.ceil(ahead / 24)).astype(int)


def window_rain(table: pd.DataFrame | None, labels: pd.DatetimeIndex, cols: np.ndarray, source: str = "lead") -> float:
    """The window's rain from a cell's table (indexed by hour-ending UTC label; columns lead0.. or precip_mm), each
    hour from its own column. NaN when under 90% of the hours have a value, or a column is not in the archive."""
    if table is None:
        return np.nan
    if source != "lead":
        v = table["precip_mm"].reindex(labels).to_numpy(float)
    else:
        if cols.max() > 5:
            return np.nan
        block = table.reindex(labels)[[f"lead{k}" for k in range(6)]].to_numpy(float)
        v = block[np.arange(len(labels)), cols]
    have = np.isfinite(v)
    return float(v[have].sum()) if have.mean() >= c1.MIN_COVER else np.nan


def load_leads(folder: Path, cell: tuple[float, float]) -> pd.DataFrame | None:
    parts = [pd.read_parquet(f) for y in SCORE_YEARS if (f := folder / "rain" / str(y) / f"{c1.cell_key(cell)}.parquet").exists()]
    if not parts:
        return None
    df = pd.concat(parts).drop_duplicates("time").sort_values("time")
    return df.set_index(pd.DatetimeIndex(df["time"]).tz_convert("UTC"))


def issue_features(df: pd.DataFrame, leads_dir: Path, era5: Path) -> pd.DataFrame:
    """For each row and lead: f{lead}_{hours} from forecast rain and e{lead}_{hours} from ERA5-Land in the same
    windows (the lead does not change ERA5-Land's value; it is kept per lead so coverage is compared like for like)."""
    df = df.copy()
    day = pd.DatetimeIndex(df["time"]).tz_convert(TZ).tz_localize(None).normalize()
    for cell, g in df.groupby("cell", sort=True):
        lt = load_leads(leads_dir, cell)
        er = c1.load_cell(era5, cell, SCORE_YEARS)
        et = None if er is None else er.to_frame("precip_mm")
        for i in g.index:
            for h in HOURS:
                for k in LEADS:
                    labels, cols = issue_window(day[df.index.get_loc(i)], k, h)
                    df.loc[i, f"f{k}_{h}"] = window_rain(lt, labels, cols)
                    df.loc[i, f"e{k}_{h}"] = window_rain(et, labels, cols, source="era5")
    return df


# ------------------------------------------------------------------ scoring
def predictions(df: pd.DataFrame, frozen: dict, target: str, rain: np.ndarray | None) -> dict[str, np.ndarray]:
    tab = frozen["site_tables"][target]
    p0, m = tab["p0"], tab["m"]
    rate = np.array([(tab["sites"].get(s, {"k": 0})["k"] + m * p0) / (tab["sites"].get(s, {"n": 0})["n"] + m)
                     for s in df["site_id"]])
    month, last, mod = df["month"].to_numpy(), df[["x_last1", "x_last2"]].to_numpy(), frozen["models"][target]
    out = {"R": c1.predict(mod["R"], c1.design(rate, month, None, None)),
           "C0": c1.predict(mod["C0"], c1.design(rate, month, last, None))}
    if rain is not None:
        out["C1"] = c1.predict(mod["C1"], c1.design(rate, month, last, rain))
    return out


def week_interval(diff: np.ndarray, weeks: np.ndarray, seed: int = SEED, n: int = RESAMPLES) -> list[float]:
    """95% percentile interval of the mean of `diff`, resampling whole ISO weeks (year and week together)."""
    ids, inv = np.unique(weeks, return_inverse=True)
    sums, counts = np.bincount(inv, weights=diff), np.bincount(inv)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(ids), size=(n, len(ids)))
    means = sums[pick].sum(axis=1) / counts[pick].sum(axis=1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def within_site_rank(p: np.ndarray, value: np.ndarray, site: np.ndarray) -> float:
    """Spearman correlation of the chance with the count after ranking both within each site (sites of 5 rows up)."""
    d = pd.DataFrame({"p": p, "v": value, "s": site})
    d = d[d.groupby("s")["s"].transform("size") >= 5]
    if d.empty:
        return float("nan")
    r = d.groupby("s")[["p", "v"]].rank(pct=True)
    return float(np.corrcoef(r["p"], r["v"])[0, 1])


def score_lead(df: pd.DataFrame, frozen: dict, target: str, k: int, prefix: str = "f") -> dict:
    cols = [f"{prefix}{k}_{h}" for h in HOURS]
    keep = df[cols].notna().all(axis=1).to_numpy()
    d = df[keep]
    y = d[target].to_numpy()
    out = {"rows": int(len(d)), "rows_all": int(len(df)), "exceedances": int(y.sum())}
    if len(d) == 0 or y.sum() == 0:
        return out
    p = predictions(d, frozen, target, d[cols].to_numpy())
    diff = (p["C1"] - y) ** 2 - (p["C0"] - y) ** 2
    iso = pd.DatetimeIndex(d["time"]).tz_convert("UTC").isocalendar()
    weeks = (iso["year"].to_numpy() * 100 + iso["week"].to_numpy()).astype(int)
    by_year = {int(yr): float(diff[d["year"].to_numpy() == yr].mean()) for yr in sorted(d["year"].unique())}
    import backtest  # its calibration: in the large, and the slope of a logistic fit on the logit
    out.update({"brier": {m: c1.brier(v, y) for m, v in p.items()}, "c1_minus_c0": float(diff.mean()),
                "interval": week_interval(diff, weeks), "by_season": by_year,
                "seasons_below_zero": int(sum(v < 0 for v in by_year.values())),
                "auc": {m: float(roc_auc_score(y, v)) for m, v in p.items()},
                "within_site_rank_c1": within_site_rank(p["C1"], d["ecoli"].to_numpy(float), d["site_id"].to_numpy()),
                "calibration_c1": backtest.calibration(y, p["C1"])})
    out["pass"] = bool(out["interval"][1] < 0 and out["seasons_below_zero"] >= MIN_SEASONS
                       and out["exceedances"] >= MIN_EXCEEDANCES)
    return out


def score(df: pd.DataFrame, frozen: dict) -> dict:
    res = {"leads": {}, "era5_same_windows": {}, "over_250": {}, "rain_agreement": {}}
    for k in LEADS:
        res["leads"][str(k)] = score_lead(df, frozen, "over_500", k)
        res["era5_same_windows"][str(k)] = score_lead(df, frozen, "over_500", k, prefix="e")
        res["over_250"][str(k)] = score_lead(df, frozen, "over_250", k)
        for h in HOURS:
            both = df[[f"f{k}_{h}", f"e{k}_{h}"]].dropna()
            if len(both) > 2:
                res["rain_agreement"][f"{k}_{h}"] = {
                    "rows": int(len(both)), "r": float(np.corrcoef(both.iloc[:, 0], both.iloc[:, 1])[0, 1]),
                    "forecast_over_era5_total": float(both.iloc[:, 0].sum() / max(both.iloc[:, 1].sum(), 1e-9))}
    return res


# ------------------------------------------------------------------ the two commands
def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("refit")
    a.add_argument("--fetch", type=Path, required=True)
    a.add_argument("--era5", type=Path, required=True)
    a.add_argument("--out", type=Path, default=REFIT)
    b = sub.add_parser("score")
    b.add_argument("--leads", type=Path, required=True)
    b.add_argument("--era5", type=Path, required=True)
    b.add_argument("--sha", required=True)
    b.add_argument("--frozen", type=Path, default=REFIT)
    b.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    if args.cmd == "refit":
        if args.out.exists():
            print(f"{args.out} exists. The refit is frozen; it is not written twice.")
            return 2
        frozen = refit(fit_rows(args.fetch, args.era5))
        frozen.update(frozen_at=datetime.now(UTC).isoformat(timespec="seconds"), code_commit=_commit())
        args.out.write_bytes(c1.canonical(frozen))
        print(f"rows {frozen['rows']}, not covered {frozen['rows_not_covered']}, sha256 {c1.sha256(args.out)}")
        return 0
    if c1.sha256(args.frozen) != args.sha:
        print("The refit file's hash is not the one given. Nothing scored.")
        return 2
    reads = args.out / "leads_reads.jsonl"
    if reads.exists() and reads.read_text().strip():
        print("A read is already logged. The test is scored once.")
        return 2
    if not (args.leads / "complete.json").exists():
        print("The forecast rain is not all on disk (no complete.json). Nothing scored.")
        return 2
    frozen = json.loads(args.frozen.read_text())
    df = issue_features(with_features(table_rows(SCORE_YEARS), args.era5, SCORE_YEARS), args.leads, args.era5)
    with reads.open("a") as f:
        f.write(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "sha": args.sha, "rows": len(df),
                            "code_commit": _commit()}) + "\n")
    res = score(df, frozen)
    res.update(refit_sha256=args.sha, seed=SEED, resamples=RESAMPLES, score_years=list(SCORE_YEARS))
    (args.out / "leads_result.json").write_bytes(c1.canonical(res))
    for k in LEADS:
        r = res["leads"][str(k)]
        print(k, r.get("rows"), r.get("exceedances"), r.get("c1_minus_c0"), r.get("interval"), r.get("pass"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
