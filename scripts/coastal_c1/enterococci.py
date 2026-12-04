"""C1 for intestinal enterococci (docs/COASTAL-C1E-STATEMENT-2026-12.md): fit and freeze on 2022 to 2026, then score
once on 2012 to 2021. C1's form, window and code, with the enterococci count where C1 has E. coli. No request.

    uv run python scripts/coastal_c1/enterococci.py fit --rain "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain"
    uv run python scripts/coastal_c1/enterococci.py backtest --rain <same> --fetch "$HOME/dipcast-scratch/coastal-c1-backtest" \\
        --fetch-ie "$HOME/dipcast-scratch/coastal-ie-2012-21" --sha <the frozen file's SHA-256 from the statement>

`fit` reads only the committed 2022-26 samples and the ERA5-Land cells. `backtest` checks the frozen file's hash,
refuses a second read, and writes docs/coastal-c1e/result.json.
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

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "coastal_baselines"))
import backtest as bt  # noqa: E402
import c1  # noqa: E402
import fit as c1fit  # noqa: E402

FROZEN = REPO / "data" / "research" / "coastal" / "c1e_frozen.v1.json"
OUT = REPO / "docs" / "coastal-c1e"
LINES = {"over_185": 185, "over_100": 100}
MAIN = "over_185"
HOURS = (24, 72)            # C1's window, W1: not chosen here
SEED = 20261204


def as_ecoli(df: pd.DataFrame) -> pd.DataFrame:
    """The rows with an enterococci count, the count under C1's column names so its functions read it."""
    df = df[df["ie"].notna()].copy()
    df["ecoli"], df["ecoli_qual"] = df["ie"].astype(float), df["ie_qual"].fillna("=")
    return df.sort_values(["site_id", "time"]).reset_index(drop=True)


def with_features(df: pd.DataFrame, rain_dir: Path, years) -> pd.DataFrame:
    cells = c1.site_cells(pd.read_csv(c1fit.SITES))
    df["cell"] = df["site_id"].map(lambda s: cells.get(s))
    df["t_utc"] = pd.DatetimeIndex(df["time"]).tz_convert("UTC")
    for name, line in LINES.items():
        df[name] = c1.over(df["ecoli"], df["ecoli_qual"], line).astype(int)
    last = c1.last_sample(df)
    df["x_last1"], df["x_last2"] = last[:, 0], last[:, 1]
    for h in HOURS:
        df[f"r{h}"] = np.nan
    for cell, g in df.groupby("cell", sort=True):
        if cell is None:
            continue
        rain = c1.load_cell(rain_dir, cell, years)
        for h in HOURS:
            df.loc[g.index, f"r{h}"] = c1.window_sums(g["t_utc"], rain, h)[0]
    return df


def covered(df: pd.DataFrame) -> np.ndarray:
    return np.all([df[f"r{h}"].notna().to_numpy() for h in HOURS], axis=0)


def do_fit(a) -> int:
    if FROZEN.exists():
        print(f"{FROZEN} exists. The fit is frozen once.", file=sys.stderr)
        return 2
    raw = pd.read_parquet(c1fit.SAMPLES)
    raw = raw[raw["year"].isin(c1fit.FIT_YEARS) & raw["month"].isin(c1.MONTHS) & raw["ecoli"].notna()]
    df = with_features(as_ecoli(raw), a.rain, c1fit.FIT_YEARS)
    cov = covered(df)
    site, year, month = df["site_id"].to_numpy(), df["year"].to_numpy(), df["month"].to_numpy()
    last, rain = df[["x_last1", "x_last2"]].to_numpy(), df[[f"r{h}" for h in HOURS]].to_numpy()
    models, tables = {}, {}
    for target in LINES:
        y = df[target].to_numpy()
        tab = c1.site_table(site, year, y)
        rate = c1.site_rate(tab, site, year, leave_own_year=True)
        models[target] = {"R": c1fit.fit(c1.design(rate, month, None, None), y),
                          "C0": c1fit.fit(c1.design(rate, month, last, None)[cov], y[cov]),
                          "C1": c1fit.fit(c1.design(rate, month, last, np.nan_to_num(rain))[cov], y[cov])}
        tables[target] = {"p0": tab["p0"], "m": tab["m"],
                          "sites": {s: {"k": tab["k"][s], "n": tab["n"][s]} for s in sorted(tab["k"])}}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    frozen = {"schema": "coastal-c1e-frozen", "version": 1, "statement": "docs/COASTAL-C1E-STATEMENT-2026-12.md",
              "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"), "code_commit": commit,
              "fit_years": list(c1fit.FIT_YEARS), "months": list(c1.MONTHS), "window": {"name": "W1", "hours": list(HOURS)},
              "determinand": "intestinal enterococci", "lines": LINES,
              "features": ["logit(site rate)", "month 6", "month 7", "month 8", "month 9", "x_last1", "x_last2",
                           *[f"log1p(rain {h} h)" for h in HOURS]],
              "models": models, "site_tables": tables,
              "fit": {"rows": int(len(df)), "covered_rows": int(cov.sum()), "sites": int(df["site_id"].nunique()),
                      "covered_over_185": int(df.loc[cov, MAIN].sum()),
                      "samples_without_enterococci": int(raw["ie"].isna().sum())},
              "rain": "ERA5-Land cells as C1 (data/research/coastal/c1_frozen.v1.json, `rain`)",
              "samples": {"file": "data/research/coastal/samples.parquet", "sha256": c1.sha256(c1fit.SAMPLES)}}
    FROZEN.write_bytes(c1.canonical(frozen))
    print(json.dumps({"frozen": str(FROZEN), "sha256": c1.sha256(FROZEN), **frozen["fit"],
                      "C1_over_185": [round(x, 3) for x in models[MAIN]["C1"]]}, indent=1))
    return 0


def backtest_rows(fetch: Path, fetch_ie: Path) -> tuple[pd.DataFrame, dict]:
    """C1's backtest rows, each with its enterococci count joined by the archive's sample id (as the sample history's
    exporter does, scripts/export_sample_history_england.py)."""
    import build
    old, info = bt.backtest_rows(fetch)
    ie, ie_info = build.observations(fetch_ie, "enterococci")
    if ie_info["groups_short_of_total"]:
        raise SystemExit(f"the enterococci fetch is short: {ie_info['groups_short_of_total'][:3]}")
    ie = ie.sort_values("value").drop_duplicates("sample_id", keep="last").set_index("sample_id")
    old["ie"], old["ie_qual"] = old["sample_id"].map(ie["value"]), old["sample_id"].map(ie["qual"])
    info = {"ecoli_rows": int(len(old)), "without_enterococci": int(old["ie"].isna().sum())}
    return as_ecoli(old), info


def do_backtest(a) -> int:
    reads = OUT / "reads.jsonl"
    if reads.exists() and reads.read_text().strip():
        print("A read is already logged. The backtest is scored once.", file=sys.stderr)
        return 2
    got = c1.sha256(FROZEN)
    if got != a.sha:
        print(f"Frozen file hash {got} is not {a.sha}. Stopped.", file=sys.stderr)
        return 3
    frozen = json.loads(FROZEN.read_text())
    rows, info = backtest_rows(a.fetch, a.fetch_ie)
    df = with_features(rows, a.rain, bt.YEARS)
    cov = covered(df)
    info.update(rows=int(len(df)), sites=int(df["site_id"].nunique()), covered_rows=int(cov.sum()),
                uncovered_rows=int((~cov).sum()), rows_by_year={str(k): int(v) for k, v in df.groupby("year").size().items()})
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    OUT.mkdir(parents=True, exist_ok=True)
    with reads.open("a") as f:
        f.write(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "frozen_sha256": got}) + "\n")
    res = {"read_at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "frozen_sha256": got,
           "window": frozen["window"], "rows": info}
    p = bt.predictions(df, frozen, MAIN)
    res["main"] = bt.compare(df, p, MAIN, cov, SEED)
    res["verdict"] = bt.verdict(res["main"])
    late = cov & df["year"].isin(bt.LATE).to_numpy()
    res["reported"] = {"seasons_2015_to_2021": bt.compare(df, p, MAIN, late, SEED + 1),
                       "over_100": bt.compare(df, bt.predictions(df, frozen, "over_100"), "over_100", cov, SEED + 2)}
    (OUT / "result.json").write_bytes(c1.canonical(res))
    print(json.dumps({"verdict": res["verdict"], "difference": res["main"]["difference_c1_minus_c0"],
                      "interval": res["main"]["interval_two_way"], "seasons_below_zero": res["main"]["seasons_below_zero"],
                      "exceedances": res["main"]["exceedances"], "rows": res["main"]["rows"]}, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("fit", "backtest"))
    ap.add_argument("--rain", type=Path, required=True)
    ap.add_argument("--fetch", type=Path)
    ap.add_argument("--fetch-ie", type=Path)
    ap.add_argument("--sha")
    a = ap.parse_args(argv)
    return do_fit(a) if a.step == "fit" else do_backtest(a)


if __name__ == "__main__":
    sys.exit(main())
