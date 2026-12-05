"""C2: recorded spills near a beach, on top of the frozen rain models (docs/COASTAL-C2-SPILLS-STATEMENT-2026-12.md).
Fit the spill terms on 2024 and 2025, freeze them, then score once on Northumbrian and Wessex 2020 to 2023 and United
Utilities 2023. No request.

    uv run python scripts/coastal_c1/spills.py fit --rain "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain"
    uv run python scripts/coastal_c1/spills.py backtest --rain <same> --fetch "$HOME/dipcast-scratch/coastal-c1-backtest" \\
        --fetch-ie "$HOME/dipcast-scratch/coastal-ie-2012-21" --edm <the main checkout's data/cache/edm> --sha <SHA-256>

`fit` reads only the committed 2024-25 samples, their spill hours and the ERA5-Land cells. `backtest` checks the frozen
file's hash, refuses a second read, and writes docs/coastal-c2/result.json.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score as auc

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "coastal_baselines"))
import backtest as bt  # noqa: E402
import c1  # noqa: E402
import enterococci as ce  # noqa: E402
import fit as c1fit  # noqa: E402

FROZEN = REPO / "data" / "research" / "coastal" / "c2_frozen.v1.json"
OUT = REPO / "docs" / "coastal-c2"
BASES = {"enterococci": {"file": ce.FROZEN, "sha": "2a350fab5c789e0504e21355e47460726f8b4b0567bac184209cd0a2ad7a417c",
                         "target": "over_185", "line": 185},
         "ecoli": {"file": c1fit.SAMPLES.with_name("c1_frozen.v1.json"),
                   "sha": "90b390ba251c5ddb48ac9783902dfa1480cf822261f0edfd7e4736c3d99515e6",
                   "target": "over_500", "line": 500}}
PRIMARY = "enterococci"
FIT_YEARS = (2024, 2025)
WINDOW_H, NEAR_KM, RING_KM = 72, 2.0, 5.0
HOURS = (24, 72)
SEED, BOOT, MIN_EVENTS = 20261205, 2000, 150
# Held-out company-years, each with its own event file: (file, id, lat, lon, start, end, how the times are written)
HELD = {"Northumbrian": {"years": (2020, 2021, 2022, 2023), "file": "Northumbrian_Water_2020-2024.parquet",
                         "cols": ("Monitor_Unique_ID", "Outfall_Latitude", "Outfall_Longitude", "Event_start", "Event_end"),
                         "times": "text"},   # dd/mm/yyyy HH:MM, GMT all year (docs/EARLIER-SPILL-HISTORY-2026-10.md)
        "Wessex": {"years": (2020, 2021, 2022, 2023), "file": "Wessex_Water_2020-2023.parquet",
                   "cols": ("SiteId", "OutfallLatitude", "OutfallLongitude", "EventStart", "EventEnd"), "times": "ms"},
        "United Utilities": {"years": (2023,), "file": "United_Utilities_2023.parquet",
                             "cols": ("SiteId", "OutfallLatitude", "OutfallLongitude", "EventStart", "EventEnd"),
                             "times": "ms"}}


def base(which: str) -> dict:
    b = BASES[which]
    got = c1.sha256(b["file"])
    if got != b["sha"]:
        raise SystemExit(f"{b['file'].name} is not the frozen file ({got})")
    return json.loads(b["file"].read_text())


def rows_for(raw: pd.DataFrame, which: str) -> pd.DataFrame:
    """The rows with this determinand's count, under C1's column names."""
    if which == "enterococci":
        return ce.as_ecoli(raw)
    return raw[raw["ecoli"].notna()].sort_values(["site_id", "time"]).reset_index(drop=True)


def with_features(df: pd.DataFrame, rain_dir: Path, years, which: str) -> pd.DataFrame:
    b = BASES[which]
    cells = c1.site_cells(pd.read_csv(c1fit.SITES))
    df = df.copy()
    df["cell"] = df["site_id"].map(lambda s: cells.get(s))
    df["t_utc"] = pd.DatetimeIndex(df["time"]).tz_convert("UTC")
    df[b["target"]] = c1.over(df["ecoli"], df["ecoli_qual"], b["line"]).astype(int)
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


def design(p_base: np.ndarray, near: np.ndarray, ring: np.ndarray) -> np.ndarray:
    p = np.clip(p_base, 1e-6, 1 - 1e-6)
    return np.c_[np.log(p / (1 - p)), np.log1p(near), np.log1p(ring)]


# ------------------------------------------------------------------ spill hours from a company's own file
def events(edm: Path, spec: dict) -> pd.DataFrame:
    i, la, lo, a, b = spec["cols"]
    d = pd.read_parquet(edm / spec["file"], columns=list(spec["cols"])).dropna()
    if spec["times"] == "text":
        start = pd.to_datetime(d[a], format="%d/%m/%Y %H:%M", errors="coerce", utc=True)
        end = pd.to_datetime(d[b], format="%d/%m/%Y %H:%M", errors="coerce", utc=True)
    else:
        start, end = pd.to_datetime(d[a], unit="ms", utc=True), pd.to_datetime(d[b], unit="ms", utc=True)
    out = pd.DataFrame({"id": d[i].astype(str), "lat": d[la].astype(float), "lon": d[lo].astype(float),
                        "start": start, "end": end}).dropna()
    return out[out["end"] > out["start"]]


def km(lat: float, lon: float, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    return np.hypot((lats - lat) * 111.2, (lons - lon) * 111.2 * math.cos(math.radians(lat)))


def spill_hours(df: pd.DataFrame, ev: pd.DataFrame, sites: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, dict]:
    """near and ring hours in the WINDOW_H hours before each row's sample, from one company's events."""
    pos = ev.groupby("id")[["lat", "lon"]].median()
    sec = lambda s: s.dt.tz_convert("UTC").dt.tz_localize(None).to_numpy("datetime64[s]").astype("int64")  # noqa: E731
    order = np.argsort(ev["id"].to_numpy(), kind="stable")
    eid, a, b = ev["id"].to_numpy()[order], sec(ev["start"])[order], sec(ev["end"])[order]
    uniq, idx, n = np.unique(eid, return_index=True, return_counts=True)
    first, last = dict(zip(uniq, idx)), dict(zip(uniq, idx + n))
    at = sites.set_index("site_id")[["lat", "lon"]]
    groups = {}
    for s in df["site_id"].unique():
        d = km(at.at[s, "lat"], at.at[s, "lon"], pos["lat"].to_numpy(), pos["lon"].to_numpy())
        groups[s] = (list(pos.index[d <= NEAR_KM]), list(pos.index[(d > NEAR_KM) & (d <= RING_KM)]))
    t = sec(pd.Series(pd.DatetimeIndex(df["time"])))
    near, ring = np.zeros(len(df)), np.zeros(len(df))
    for k, (s, ts) in enumerate(zip(df["site_id"], t)):
        for out, ids in zip((near, ring), groups[s]):
            total = 0.0
            for o in ids:
                x, y = a[first[o]:last[o]], b[first[o]:last[o]]
                total += np.clip(np.minimum(y, ts) - np.maximum(x, ts - WINDOW_H * 3600), 0, None).sum()
            out[k] = total / 3600
    info = {"overflows": int(len(pos)), "sites": len(groups),
            "sites_with_none_within_5km": sum(not g[0] and not g[1] for g in groups.values())}
    return near, ring, info


# ------------------------------------------------------------------ fit
def do_fit(a) -> int:
    if FROZEN.exists():
        print(f"{FROZEN} exists. The fit is frozen once.", file=sys.stderr)
        return 2
    raw = pd.read_parquet(c1fit.SAMPLES)
    raw = raw[raw["year"].isin(FIT_YEARS) & raw["month"].isin(c1.MONTHS)]
    models, fit_info = {}, {}
    for which, b in BASES.items():
        df = with_features(rows_for(raw, which), a.rain, FIT_YEARS, which)
        keep = covered(df) & df["near_h"].notna().to_numpy() & df["ring_h"].notna().to_numpy()
        df = df[keep].reset_index(drop=True)
        p = bt.predictions(df, base(which), b["target"])["C1"]
        y = df[b["target"]].to_numpy()
        models[which] = c1fit.fit(design(p, df["near_h"].to_numpy(), df["ring_h"].to_numpy()), y)
        fit_info[which] = {"rows": int(len(df)), "sites": int(df["site_id"].nunique()), "exceedances": int(y.sum()),
                           "rows_with_near_spill": int((df["near_h"] > 0).sum()),
                           "rows_with_ring_spill": int((df["ring_h"] > 0).sum())}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    frozen = {"schema": "coastal-c2-frozen", "version": 1, "statement": "docs/COASTAL-C2-SPILLS-STATEMENT-2026-12.md",
              "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"), "code_commit": commit,
              "fit_years": list(FIT_YEARS), "window_h": WINDOW_H, "near_km": NEAR_KM, "ring_km": RING_KM,
              "features": ["logit(base chance)", "log1p(near spill hours)", "log1p(ring spill hours)"],
              "bases": {k: {"file": v["file"].name, "sha256": v["sha"], "target": v["target"]} for k, v in BASES.items()},
              "models": models, "fit": fit_info,
              "samples": {"file": "data/research/coastal/samples.parquet", "sha256": c1.sha256(c1fit.SAMPLES)}}
    FROZEN.write_bytes(c1.canonical(frozen))
    print(json.dumps({"frozen": str(FROZEN), "sha256": c1.sha256(FROZEN), "fit": fit_info,
                      "models": {k: [round(x, 3) for x in v] for k, v in models.items()}}, indent=1))
    return 0


# ------------------------------------------------------------------ the held-out read
def held_rows(a, which: str) -> pd.DataFrame:
    """Held-out samples for one determinand: 2022-23 from the committed table, 2020-21 from C1's backtest fetch."""
    new = pd.read_parquet(c1fit.SAMPLES)
    new = new[new["year"].isin((2022, 2023)) & new["month"].isin(c1.MONTHS)]
    cols = ["site_id", "sample_id", "time", "year", "month", "ecoli", "ecoli_qual"]
    if which == "enterococci":
        old = ce.backtest_rows(a.fetch, a.fetch_ie)[0]
        new = ce.as_ecoli(new)
    else:
        old = bt.backtest_rows(a.fetch)[0]
        new = new[new["ecoli"].notna()]
    old = old[old["year"].isin((2020, 2021))]
    df = pd.concat([old[cols], new[cols]], ignore_index=True)
    st = pd.read_csv(c1fit.SITES)
    df["company"] = df["site_id"].map(st.set_index("site_id")["company"].fillna(""))
    keep = np.zeros(len(df), bool)
    for name, spec in HELD.items():
        keep |= (df["company"].str.contains(name) & df["year"].isin(spec["years"])).to_numpy()
    return df[keep].sort_values(["site_id", "time"]).reset_index(drop=True)


def rank_within(df: pd.DataFrame, p: np.ndarray) -> float:
    """Mean within-beach Spearman correlation of the figure with the count, beaches with 8 or more samples that vary."""
    out = []
    for _, g in df.assign(p=p).groupby("site_id"):
        if len(g) >= 8 and g["ecoli"].nunique() > 1 and g["p"].nunique() > 1:
            out.append(g["p"].rank().corr(g["ecoli"].rank()))
    return float(np.mean(out)) if out else float("nan")


def compare(df: pd.DataFrame, y: np.ndarray, p1: np.ndarray, p2: np.ndarray, seed: int) -> dict:
    """C2 against its base on these rows: AUC and Brier differences with whole-ISO-week bootstrap intervals."""
    out = {"rows": int(len(df)), "exceedances": int(y.sum()), "sites": int(df["site_id"].nunique())}
    if y.sum() < 5 or y.sum() == len(y):
        return out
    iso = pd.DatetimeIndex(df["time"]).tz_convert("UTC").isocalendar()
    week, _ = pd.factorize(iso["year"].astype(str).to_numpy() + "-" + iso["week"].astype(str).to_numpy())
    members = [np.flatnonzero(week == w) for w in range(week.max() + 1)]
    rng = np.random.default_rng(seed)
    d_auc, d_brier = [], []
    for _ in range(BOOT):
        idx = np.concatenate([members[w] for w in rng.integers(0, len(members), len(members))])
        yy = y[idx]
        if yy.sum() == 0 or yy.sum() == len(yy):
            continue
        d_auc.append(auc(yy, p2[idx]) - auc(yy, p1[idx]))
        d_brier.append(c1.brier(p2[idx], yy) - c1.brier(p1[idx], yy))
    q = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]  # noqa: E731
    out.update(auc_base=float(auc(y, p1)), auc_c2=float(auc(y, p2)),
               auc_difference=float(auc(y, p2) - auc(y, p1)), auc_interval=q(d_auc),
               brier_base=float(c1.brier(p1, y)), brier_c2=float(c1.brier(p2, y)),
               brier_difference=float(c1.brier(p2, y) - c1.brier(p1, y)), brier_interval=q(d_brier),
               rank_within_base=rank_within(df, p1), rank_within_c2=rank_within(df, p2), weeks=len(members),
               rows_with_near_spill=int((df["near_h"] > 0).sum()), rows_with_ring_spill=int((df["ring_h"] > 0).sum()))
    return out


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
    st = pd.read_csv(c1fit.SITES)
    evs = {name: events(a.edm, spec) for name, spec in HELD.items()}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    OUT.mkdir(parents=True, exist_ok=True)
    with reads.open("a") as f:
        f.write(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "frozen_sha256": got}) + "\n")
    res = {"read_at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "frozen_sha256": got,
           "models": frozen["models"]}
    for k, which in enumerate((PRIMARY, "ecoli")):
        b = BASES[which]
        df = with_features(held_rows(a, which), a.rain, (2020, 2021, 2022, 2023), which)
        df = df[covered(df)].reset_index(drop=True)
        df["near_h"], df["ring_h"] = 0.0, 0.0
        spill_info = {}
        for name, ev in evs.items():
            m = df["company"].str.contains(name).to_numpy()
            if m.any():
                near, ring, spill_info[name] = spill_hours(df[m], ev, st)
                df.loc[m, "near_h"], df.loc[m, "ring_h"] = near, ring
        p1 = bt.predictions(df, base(which), b["target"])["C1"]
        p2 = c1.predict(frozen["models"][which], design(p1, df["near_h"].to_numpy(), df["ring_h"].to_numpy()))
        y = df[b["target"]].to_numpy()
        part = {"all": compare(df, y, p1, p2, SEED + 10 * k), "spills": spill_info,
                "rows_by_year": {str(yr): int(n) for yr, n in df.groupby("year").size().items()}}
        for j, name in enumerate(HELD, 1):
            m = df["company"].str.contains(name).to_numpy()
            part[name] = compare(df[m].reset_index(drop=True), y[m], p1[m], p2[m], SEED + 10 * k + j)
        res[which] = part
    main = res[PRIMARY]["all"]
    if main["exceedances"] < MIN_EVENTS:
        res["verdict"] = "could not judge"
    elif main["auc_interval"][0] > 0:
        res["verdict"] = "pass"
    else:
        res["verdict"] = "not shown"
    # No outcome involved: Northumbrian 2024 by both position sources (the committed near_h against this file's).
    s24 = pd.read_parquet(c1fit.SAMPLES)
    s24 = s24[(s24["year"] == 2024) & s24["site_id"].isin(st.loc[st["company"].fillna("").str.contains("Northumbrian"), "site_id"])]
    s24 = s24.reset_index(drop=True)
    near, ring, _ = spill_hours(s24, evs["Northumbrian"], st)
    res["position_check_northumbrian_2024"] = {
        "rows": int(len(s24)), "near_corr": float(np.corrcoef(np.log1p(near), np.log1p(s24["near_h"]))[0, 1]),
        "ring_corr": float(np.corrcoef(np.log1p(ring), np.log1p(s24["ring_h"]))[0, 1]),
        "near_rows_over_zero": [int((near > 0).sum()), int((s24["near_h"] > 0).sum())],
        "ring_rows_over_zero": [int((ring > 0).sum()), int((s24["ring_h"] > 0).sum())]}
    (OUT / "result.json").write_bytes(c1.canonical(res))
    print(json.dumps({"verdict": res["verdict"], "primary": main, "ecoli": res["ecoli"]["all"],
                      "position_check": res["position_check_northumbrian_2024"]}, indent=1))
    return 0


# ------------------------------------------------------------------ the second read, on 2026
HELD_2026 = ("South West", "Wessex", "Yorkshire")
SEED_2026 = 20261207


def gap(df: pd.DataFrame, y: np.ndarray, p: np.ndarray, seed: int) -> dict:
    """Mean of (seen minus the base chance) over rows with any spill within 5 km, minus the same over rows with none,
    with a whole-ISO-week bootstrap interval."""
    spill = ((df["near_h"] > 0) | (df["ring_h"] > 0)).to_numpy()
    res = y - p
    iso = pd.DatetimeIndex(df["time"]).tz_convert("UTC").isocalendar()
    week, _ = pd.factorize(iso["year"].astype(str).to_numpy() + "-" + iso["week"].astype(str).to_numpy())
    members = [np.flatnonzero(week == w) for w in range(week.max() + 1)]
    rng, out = np.random.default_rng(seed), []
    for _ in range(BOOT):
        idx = np.concatenate([members[w] for w in rng.integers(0, len(members), len(members))])
        s = spill[idx]
        if s.any() and not s.all():
            out.append(res[idx][s].mean() - res[idx][~s].mean())
    table = {}
    for name, m in (("none", ~spill), ("ring_only", spill & (df["near_h"] == 0).to_numpy()), ("near", (df["near_h"] > 0).to_numpy())):
        table[name] = {"rows": int(m.sum()), "expected": float(p[m].mean()) if m.any() else None,
                       "seen": float(y[m].mean()) if m.any() else None}
    return {"gap": float(res[spill].mean() - res[~spill].mean()),
            "interval": [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))], "table": table}


def do_read2026(a) -> int:
    reads = OUT / "reads_2026.jsonl"
    if reads.exists() and reads.read_text().strip():
        print("A 2026 read is already logged. It is scored once.", file=sys.stderr)
        return 2
    got = c1.sha256(FROZEN)
    if got != a.sha:
        print(f"Frozen file hash {got} is not {a.sha}. Stopped.", file=sys.stderr)
        return 3
    frozen = json.loads(FROZEN.read_text())
    st = pd.read_csv(c1fit.SITES)
    company = st.set_index("site_id")["company"].fillna("")
    evs = {name: pd.read_parquet(a.edm / f"{name.replace(' ', '_')}_2026.parquet").dropna() for name in HELD_2026}
    evs = {k: v[v["end"] > v["start"]] for k, v in evs.items()}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    with reads.open("a") as f:
        f.write(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "frozen_sha256": got}) + "\n")
    res = {"read_at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "frozen_sha256": got,
           "spill_fetch": json.loads((a.edm / "fetch.json").read_text())}
    raw = pd.read_parquet(c1fit.SAMPLES)
    raw = raw[(raw["year"] == 2026) & raw["month"].isin(c1.MONTHS)].drop(columns=["near_h", "ring_h"])
    raw = raw[raw["site_id"].map(company).fillna("").str.contains("|".join(HELD_2026))]
    for k, which in enumerate((PRIMARY, "ecoli")):
        b = BASES[which]
        df = with_features(rows_for(raw, which), a.rain, (2026,), which)
        df = df[covered(df)].reset_index(drop=True)
        df["company"] = df["site_id"].map(company)
        df["near_h"], df["ring_h"] = 0.0, 0.0
        spill_info = {}
        for name, ev in evs.items():
            m = df["company"].str.contains(name).to_numpy()
            if m.any():
                near, ring, spill_info[name] = spill_hours(df[m], ev, st)
                df.loc[m, "near_h"], df.loc[m, "ring_h"] = near, ring
        p1 = bt.predictions(df, base(which), b["target"])["C1"]
        p2 = c1.predict(frozen["models"][which], design(p1, df["near_h"].to_numpy(), df["ring_h"].to_numpy()))
        y = df[b["target"]].to_numpy()
        part = {"all": compare(df, y, p1, p2, SEED_2026 + 10 * k), "gap": gap(df, y, p1, SEED_2026 + 1 + 10 * k),
                "spills": spill_info}
        for j, name in enumerate(HELD_2026, 2):
            m = df["company"].str.contains(name).to_numpy()
            part[name] = compare(df[m].reset_index(drop=True), y[m], p1[m], p2[m], SEED_2026 + 10 * k + j)
        res[which] = part
    main, lead = res[PRIMARY]["all"], res[PRIMARY]["gap"]
    res["order"] = ("could not judge" if main["exceedances"] < MIN_EVENTS else "pass" if main["auc_interval"][0] > 0 else "not shown")
    res["lead"] = "stands" if lead["interval"][0] > 0 else "does not stand"
    (OUT / "result_2026.json").write_bytes(c1.canonical(res))
    print(json.dumps({"order": res["order"], "lead": res["lead"], "primary": main, "gap": lead,
                      "ecoli": res["ecoli"]["all"], "ecoli_gap": res["ecoli"]["gap"]}, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("fit", "backtest", "read2026"))
    ap.add_argument("--rain", type=Path, required=True)
    ap.add_argument("--fetch", type=Path)
    ap.add_argument("--fetch-ie", type=Path)
    ap.add_argument("--edm", type=Path)
    ap.add_argument("--sha")
    a = ap.parse_args(argv)
    return {"fit": do_fit, "backtest": do_backtest, "read2026": do_read2026}[a.step](a)


if __name__ == "__main__":
    sys.exit(main())
