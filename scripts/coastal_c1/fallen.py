"""C1 on rain already fallen by the build, stage A (docs/COASTAL-C1F-STATEMENT-2026-12.md). Two steps, in this order:

    uv run python scripts/coastal_c1/fallen.py fit --rain "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain"
    uv run python scripts/coastal_c1/fallen.py score --fetch "$HOME/dipcast-scratch/coastal-c1-backtest" \\
        --rain "$HOME/dipcast-scratch/coastal-c1-era5land/cache/rain" --sha <the hash in the statement>

`fit` fits C1's form on the committed 2022 to 2026 samples with ERA5-Land rain over the 24 and 72 hours ending 06:00
Europe/London on the sample's day, and writes data/research/coastal/c1f_frozen.v1.json. It reads no 2012 to 2021
row. `score` checks that file's hash, refuses if a stage A read is already logged, and scores 2012 to 2021 once
against C0 as frozen in c1_frozen.v1.json. Neither makes a request.

Stage B, the nearest Environment Agency rain gauge within 10 km, in this order:

    fallen.py table --stations <the station list saved on 7 Dec 2026>      # data/research/coastal/c1f_gauges.v1.csv
    fallen.py fetch --out "$HOME/dipcast-scratch/coastal-c1f-gauges" --years 2022 2023 2024 2025 2026
    fallen.py fit-b --gauges "$HOME/dipcast-scratch/coastal-c1f-gauges"
    fallen.py fetch --out "$HOME/dipcast-scratch/coastal-c1f-gauges" --years 2012 ... 2021   # only after the freeze is pushed
    fallen.py score-b --fetch ... --rain ... --gauges ... --sha <the hash in the statement>

`fetch` is the only step that makes requests: the Hydrology API's 15-minute rainfall totals, one gauge-season a
request, 2 seconds apart, every request in a ledger, stopped by three refusals or server errors in a row.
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
GAUGES = COASTAL / "c1f_gauges.v1.csv"
GAUGE_FROZEN = COASTAL / "c1f_gauge_frozen.v1.json"
API = "https://environment.data.gov.uk/hydrology"
MAX_KM = 10.0
PAUSE_S = 2.0
DROP_QUALITY = {"Suspect", "Missing"}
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
def compare(df: pd.DataFrame, p: dict, target: str, keep: np.ndarray, seed: int, cand: str = "C1F") -> dict:
    rng = np.random.default_rng(seed)
    d = df[keep]
    y = d[target].to_numpy()
    s, t, ns, nt = bt.cells_of(d)
    sq = {k: (v[keep] - y) ** 2 for k, v in p.items()}
    diff = sq[cand] - sq["C0"]
    out = {"rows": int(keep.sum()), "exceedances": int(y.sum()), "sites": ns, "seasons": nt,
           "brier": {k: float(v.mean()) for k, v in sq.items()},
           f"difference_{cand.lower()}_minus_c0": float(diff.mean()), "difference": float(diff.mean()),
           "interval_two_way": bt.ci(bt.two_way_mean(diff, s, t, ns, nt, rng)),
           "interval_sites_only": bt.ci(bt.two_way_mean(diff, s, t, ns, nt, rng, sites_only=True))}
    by = {}
    for yr in sorted(d["year"].unique()):
        k = (d["year"] == yr).to_numpy()
        by[str(int(yr))] = {"rows": int(k.sum()), "exceedances": int(y[k].sum()), "difference": float(diff[k].mean())}
    out["by_season"] = by
    out["seasons_below_zero"] = sum(v["difference"] < 0 for v in by.values())
    cost = sq[cand] - sq["C1"]                                    # what stopping at 06:00 costs; decides nothing
    out[f"{cand.lower()}_minus_c1"] = {"difference": float(cost.mean()),
                                       "interval_two_way": bt.ci(bt.two_way_mean(cost, s, t, ns, nt, rng))}
    c1c0 = sq["C1"] - sq["C0"]
    out["c1_minus_c0_same_rows"] = {"difference": float(c1c0.mean()),
                                    "interval_two_way": bt.ci(bt.two_way_mean(c1c0, s, t, ns, nt, rng))}
    out["auc"] = {k: {"value": float(roc_auc_score(y, v[keep])),
                      "interval": bt.auc_interval(y, v[keep], s, t, ns, nt, rng)} for k, v in p.items()}
    out[f"calibration_{cand.lower()}"] = bt.calibration(y, p[cand][keep])
    if cand != "C1F" and "C1F" in sq:                             # the gauge against A's model: the source alone
        src = sq[cand] - sq["C1F"]
        out[f"{cand.lower()}_minus_c1f"] = {"difference": float(src.mean()),
                                            "interval_two_way": bt.ci(bt.two_way_mean(src, s, t, ns, nt, rng))}
        a0 = sq["C1F"] - sq["C0"]
        out["c1f_minus_c0_same_rows"] = {"difference": float(a0.mean()),
                                         "interval_two_way": bt.ci(bt.two_way_mean(a0, s, t, ns, nt, rng))}
    return out


def verdict(main: dict) -> str:
    if main["exceedances"] < bt.MIN_EXCEEDANCES:
        return "too few"
    if main.get("difference", main.get("difference_c1f_minus_c0")) >= 0:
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


# ------------------------------------------------------------------ stage B: the nearest rain gauge
def table(a) -> int:
    """Each beach's nearest station in the saved list, if within MAX_KM. One gauge a beach, never swapped."""
    st = [x for x in json.loads(a.stations.read_text())["items"] if isinstance(x.get("lat"), int | float)]
    lat, lon = np.array([x["lat"] for x in st], float), np.array([x["long"] for x in st], float)
    sites = pd.read_csv(c1fit.SITES)
    sites = sites[sites["wqa_point"].notna()]
    rows = []
    for r in sites.itertuples():
        km = np.hypot((lat - r.lat) * 111.2, (lon - r.lon) * 111.2 * np.cos(np.deg2rad(r.lat)))
        i = int(km.argmin())
        if km[i] <= MAX_KM:
            m = [x["@id"] for x in st[i]["measures"] if x.get("period") == 900]
            rows.append({"site_id": r.site_id, "station": st[i]["notation"], "label": st[i].get("label"),
                         "km": round(float(km[i]), 2), "opened": st[i].get("dateOpened"),
                         "measure": m[0].rsplit("/", 1)[-1] if m else ""})
    out = pd.DataFrame(rows).sort_values("site_id")
    out.to_csv(GAUGES, index=False)
    print(f"{len(out)} of {len(sites)} mapped beaches have a gauge within {MAX_KM:g} km; {out['station'].nunique()} gauges; "
          f"{c1.sha256(GAUGES)}")
    return 0


def fetch(a) -> int:
    import gzip
    import time

    import httpx

    from dipcast import config

    raw = a.out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    ledger = a.out / "ledger.jsonl"
    measures = sorted(set(pd.read_csv(GAUGES)["measure"].dropna()) - {""})
    todo = [(m, y) for y in a.years for m in measures if not (raw / f"{m}_{y}.json.gz").exists()]
    print(f"{len(measures)} gauges, {len(a.years)} seasons, {len(todo)} requests to make", flush=True)
    client = httpx.Client(headers=config.EA_HEADERS, timeout=180.0, follow_redirects=True)
    bad = 0
    for n, (m, y) in enumerate(todo, 1):
        entry = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "measure": m, "year": y}
        try:
            r = client.get(f"{API}/id/measures/{m}/readings.json",
                           params={"mineq-date": f"{y}-04-28", "max-date": f"{y}-09-30", "_limit": 20000})
            entry["status"] = r.status_code
            if r.status_code == 200:
                items = r.json().get("items", [])
                entry["readings"] = len(items)
                (raw / f"{m}_{y}.json.gz").write_bytes(gzip.compress(r.content))
                bad = 0
            else:
                bad += 1
        except httpx.HTTPError as e:
            entry["error"] = str(e)[:200]
            bad += 1
        with ledger.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        if bad >= 3:
            print("Three refusals or errors in a row. Stopped.", file=sys.stderr)
            return 4
        if n % 25 == 0:
            print(f"{n}/{len(todo)}", flush=True)
        time.sleep(PAUSE_S)
    print("done", flush=True)
    return 0


def gauge_hours(gauges: Path, measure: str, years) -> pd.Series | None:
    """The gauge's hourly rain over `years` (hour-ending, UTC): an hour counts only with all four quarter-hours,
    readings flagged Suspect or Missing dropped. None when no season of it is on disk."""
    import gzip

    parts = []
    for y in years:
        f = gauges / "raw" / f"{measure}_{y}.json.gz"
        if f.exists():
            parts += json.loads(gzip.decompress(f.read_bytes())).get("items", [])
    if not parts:
        return None
    d = pd.DataFrame(parts)
    if "quality" not in d:
        d["quality"] = None
    d = d[~d["quality"].isin(DROP_QUALITY) & d["value"].notna()]
    if d.empty:
        return None
    start = pd.to_datetime(d["dateTime"]).dt.tz_localize("UTC")
    d = pd.DataFrame({"start": start, "v": d["value"].astype(float)}).drop_duplicates("start", keep="last")
    g = d.groupby(d["start"].dt.floor("h") + pd.Timedelta(hours=1))["v"].agg(["sum", "count"])
    g = g[g["count"] == 4]
    return g["sum"] if len(g) else None


def gauge_rain(df: pd.DataFrame, gauges: Path, years) -> pd.DataFrame:
    """g24 and g72: the beach's gauge over the hours ending at or before 06:00 local on the sample's day."""
    df = df.copy()
    measure = pd.read_csv(GAUGES).set_index("site_id")["measure"].to_dict()
    df["measure"] = df["site_id"].map(measure)
    if "t_issue" not in df:
        df["t_issue"] = issue_time_utc(df["time"])
    for h in HOURS:
        df[f"g{h}"] = np.nan
    for m, g in df.dropna(subset=["measure"]).groupby("measure", sort=True):
        rain = gauge_hours(gauges, m, years)
        if rain is None:
            continue
        for h in HOURS:
            df.loc[g.index, f"g{h}"] = c1.window_sums(g["t_issue"], rain, h)[0]
    return df


def fit_b(a) -> int:
    old = json.loads(C1_FROZEN.read_text())
    df, info = c1fit.rows(c1fit.SAMPLES, c1fit.SITES, a.rain, c1fit.FIT_YEARS)
    df = gauge_rain(df, a.gauges, c1fit.FIT_YEARS)
    cov = covered(df, "g")
    site, year, month = df["site_id"].to_numpy(), df["year"].to_numpy(), df["month"].to_numpy()
    last = df[["x_last1", "x_last2"]].to_numpy()
    rain = np.nan_to_num(df[[f"g{h}" for h in HOURS]].to_numpy())
    models = {}
    for target in c1.LINES:
        y = df[target].to_numpy()
        tab = c1.site_table(site, year, y)
        rate = c1.site_rate(tab, site, year, leave_own_year=True)
        models[target] = {"C1G": c1fit.fit(c1.design(rate, month, last, rain)[cov], y[cov])}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    frozen = {"schema": "coastal-c1f-gauge-frozen", "version": 1, "stage": "B", "statement": STATEMENT,
              "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"), "code_commit": commit,
              "fit_years": list(c1fit.FIT_YEARS), "months": list(c1.MONTHS),
              "window": {"hours": list(HOURS), "ends": f"{ISSUE_HOUR:02d}:00 {TZ} on the sample's day"},
              "features": old["features"], "models": models,
              "comparator": {"file": "data/research/coastal/c1_frozen.v1.json", "sha256": c1.sha256(C1_FROZEN),
                             "use": "C0, C1 and the site tables, unchanged"},
              "stage_a": {"file": "data/research/coastal/c1f_frozen.v1.json", "sha256": c1.sha256(FROZEN)},
              "gauges": {"file": "data/research/coastal/c1f_gauges.v1.csv", "sha256": c1.sha256(GAUGES),
                         "max_km": MAX_KM, "min_cover": c1.MIN_COVER,
                         "source": "Environment Agency Hydrology API, 15-minute rainfall totals (qualified)"},
              "samples": {"file": "data/research/coastal/samples.parquet", "sha256": c1.sha256(c1fit.SAMPLES)},
              "fit_rows": {"rows": int(len(df)), "rows_at_a_beach_with_a_gauge": int(df["measure"].notna().sum()),
                           "covered": int(cov.sum()), "sites_covered": int(df.loc[cov, "site_id"].nunique()),
                           "over_500_covered": int(df.loc[cov, "over_500"].sum())}}
    GAUGE_FROZEN.write_bytes(c1.canonical(frozen))
    print(json.dumps({**frozen["fit_rows"], "sha256": c1.sha256(GAUGE_FROZEN)}, indent=1))
    return 0


def score_b(a) -> int:
    reads = OUT / "reads.jsonl"
    if reads.exists() and any(json.loads(x).get("stage") == "B" for x in reads.read_text().splitlines() if x.strip()):
        print("A stage B read is already logged. It is scored once.", file=sys.stderr)
        return 2
    got = c1.sha256(GAUGE_FROZEN)
    if got != a.sha:
        print(f"Frozen file hash {got} is not {a.sha}. Stopped.", file=sys.stderr)
        return 3
    new, old, stage_a = (json.loads(f.read_text()) for f in (GAUGE_FROZEN, C1_FROZEN, FROZEN))
    for name, f in (("comparator", C1_FROZEN), ("stage_a", FROZEN), ("gauges", GAUGES)):
        if c1.sha256(f) != new[name]["sha256"]:
            print(f"{f.name} is not the file the freeze named. Stopped.", file=sys.stderr)
            return 3

    rows, info = bt.backtest_rows(a.fetch)
    df = gauge_rain(fallen_rain(bt.features(rows, old, a.rain), a.rain, bt.YEARS), a.gauges, bt.YEARS)
    cov = covered(df, "g") & covered(df, "f") & covered(df, "r")
    info.update(rows=len(df), sites=int(df["site_id"].nunique()),
                rows_at_a_beach_with_a_gauge=int(df["measure"].notna().sum()),
                covered_rows=int(cov.sum()), covered_sites=int(df.loc[cov, "site_id"].nunique()),
                covered_by_year={str(k): int(v) for k, v in df[cov].groupby("year").size().items()})

    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    OUT.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    with reads.open("a") as f:
        f.write(json.dumps({"stage": "B", "at": now, "commit": commit, "frozen_sha256": got}) + "\n")

    def preds(target: str) -> dict:
        p = bt.predictions(df, old, target)
        rate = frozen_rate(old["site_tables"][target], df["site_id"])
        month, last = df["month"].to_numpy(), df[["x_last1", "x_last2"]].to_numpy()

        def with_rain(prefix: str, coef: list[float]) -> np.ndarray:
            return c1.predict(coef, c1.design(rate, month, last, np.nan_to_num(df[[f"{prefix}{h}" for h in HOURS]].to_numpy())))
        return {"C0": p["C0"], "C1": p["C1"], "C1F": with_rain("f", stage_a["models"][target]["C1F"]),
                "C1G": with_rain("g", new["models"][target]["C1G"])}

    res = {"stage": "B", "read_at": now, "commit": commit, "frozen_sha256": got, "window": new["window"], "rows": info}
    res["main"] = compare(df, preds("over_500"), "over_500", cov, SEED + 10, cand="C1G")
    res["verdict"] = verdict(res["main"])
    late = cov & df["year"].isin(bt.LATE).to_numpy()
    res["reported"] = {"seasons_2015_to_2021": compare(df, preds("over_500"), "over_500", late, SEED + 11, cand="C1G"),
                       "over_250": compare(df, preds("over_250"), "over_250", cov, SEED + 12, cand="C1G")}
    d = df[cov]
    res["reported"]["gauge_against_era5land"] = {
        str(h): {"log1p_r": float(np.corrcoef(np.log1p(d[f"g{h}"]), np.log1p(d[f"f{h}"]))[0, 1]),
                 "gauge_over_era5land_total": float(d[f"g{h}"].sum() / d[f"f{h}"].sum())} for h in HOURS}
    (OUT / "result_b.json").write_bytes(c1.canonical(res))
    m = res["main"]
    print(json.dumps({"verdict": res["verdict"], "difference": m["difference"], "interval": m["interval_two_way"],
                      "seasons_below_zero": m["seasons_below_zero"], "exceedances": m["exceedances"], "rows": m["rows"],
                      "sites": m["sites"]}, indent=1))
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
    t = sub.add_parser("table")
    t.add_argument("--stations", type=Path, required=True)
    g = sub.add_parser("fetch")
    g.add_argument("--out", type=Path, required=True)
    g.add_argument("--years", type=int, nargs="+", required=True)
    fb = sub.add_parser("fit-b")
    fb.add_argument("--rain", type=Path, required=True)
    fb.add_argument("--gauges", type=Path, required=True)
    sb = sub.add_parser("score-b")
    sb.add_argument("--fetch", type=Path, required=True)
    sb.add_argument("--rain", type=Path, required=True)
    sb.add_argument("--gauges", type=Path, required=True)
    sb.add_argument("--sha", required=True, help="the stage B frozen file's SHA-256 as committed in the statement")
    a = ap.parse_args(argv)
    return {"fit": fit, "score": score, "table": table, "fetch": fetch, "fit-b": fit_b, "score-b": score_b}[a.step](a)


if __name__ == "__main__":
    sys.exit(main())
