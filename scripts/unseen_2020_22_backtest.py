"""Live status, combined-v1 and regional-v1 scored on years no model was fitted or chosen on, as stated in
docs/UNSEEN-2020-22-BACKTEST-PROTOCOL.md. Off CI, by hand, offline (no Open-Meteo call, no download):

    DIPCAST_ROOT=<scratch root> DIPCAST_STATE=<scratch state> DIPCAST_CACHE=<rain cache, read-only> PYTHONPATH=src \\
        python scripts/unseen_2020_22_backtest.py fingerprint|inventory|count|run --events <dir> --out <dir> \\
        [--year 2022|2023]

`fingerprint` hashes the shared inputs (event files, annual returns, models, rain-cache listings). `inventory` counts
what the company records, returns and rain caches hold for 2020-23; it builds no row and reads no label. `count`
builds one year's rows and prints rows per company and lead, the unknown-status rows and the rows each simple rule
applies to; it computes no forecast and reads no label. `run` scores every predictor once and writes the tables.

Nothing is fitted. The models are the frozen files #639 and #666 scored (hashes checked by their own loaders). The
pieces are imported unchanged: #254's Status and merged_intervals (scripts/live_status_test.py), #639's two-way
bootstrap and model loader (scripts/live_status_backtest_2026.py), #666's combination and simple rules
(scripts/combined_candidate_backtest_2026.py), and regional-v1 (scripts/regional_routing.py). What is new here is
only the plumbing for earlier years: the company records instead of the EA files, the previous year's annual return
for covariates, and the rain files for those years.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import combined_candidate_backtest_2026 as cch  # noqa: E402  (#666: combine, P, R, trailing fit, warnings)
import live_status_backtest_2026 as lsb  # noqa: E402  (#639: models, bootstrap, week codes; moves lst's dates)
import live_status_test as lst  # noqa: E402  (#254: Status, merged_intervals, covered_years)
import regional_routing as rr  # noqa: E402  (regional-v1, frozen)

from dipcast import config  # noqa: E402
from dipcast.model.features import ALL_FEATURES, build_site_days, daily_rain_features, spill_days  # noqa: E402
from dipcast.model.spill_model import SpillModel  # noqa: E402
from dipcast.model.training import cells_of, ece, site_years  # noqa: E402
from dipcast.model.verify import scores  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
AR = REPO / "data" / "processed" / "annual_returns.parquet"
D2 = REPO / "data" / "processed" / "combined" / "spill_model_nine_2024.pkl"
V2 = REPO / "data" / "processed" / "regional" / "spill_model_v2_offsets.pkl"
step = lsb.step

# ---------------------------------------------------------------- stated settings
DECIDING_YEAR = 2022            # unseen for every model (the statement's "Is 2022 unseen")
COMPANIES = {2022: ["Northumbrian Water", "Wessex Water"],
             2023: ["Northumbrian Water", "Wessex Water", "Thames Water"]}   # 2023: reported apart, not unseen
EVENT_FILES = {"Northumbrian Water": "stream_events_northumbrian_water.parquet",
               "Wessex Water": "stream_events_wessex_water.parquet",
               "Thames Water": "api_events_thames_water.parquet"}
RAIN_DIRS = ("rain", "rain_nine", "rain_multi")   # #259's three folders; same request, same source
LEADS = lsb.LEADS
BAR_LEADS = (1, 2)
BAR_REFS = ("production", "persistence P", "rain rule R")
CANDIDATES = ("regional-v1", "live status", "combined-v1")
REPORTED = ("D2",)
WARN_AT = cch.WARN_AT          # 0.40, the Accuracy page's warning line; also the calibration line
N_BOOT, SEED = 2000, 20261201

# The shared inputs, as hashed on 1 December 2026 before the count stage. The run stops if any differs.
AR_SHA = "9f8604f9bbea29b993deadaf70ca92ae9a08050aaa717a731c58e8269db45065"
EVENT_SHA = {"Northumbrian Water": "5d9ca39aa228bdbe7764e8b5f707fb0dd68ad0f7d9f3ef3805e26807f2643c63",
             "Wessex Water": "bb9a759dd789cc4d8dc1e52669cd613b05a5bd66045fd69ed9bdd17487635bf8",
             "Thames Water": "51910905ff23ce36224b8233bfbee085b0bd507178828758534c02f0cdc26ba2"}
RAIN_LIST_SHA = {2022: "ecd4ce6d86c1e0644568a6cd22ca456040b96b1beb1ef4e976e4747696f5a3bf",
                 2023: "a986b4280430f2f257fad1d65c7df5e0d9c06261c3af554d09fda94e1ebd31f5"}

# The count stage of 1 December 2026; the run stops if a count differs.
EXPECTED_ROWS: dict[int, dict[str, int]] = {
    2022: {"Northumbrian Water": 342_735, "Wessex Water": 300_030},
    2023: {"Northumbrian Water": 352_590, "Wessex Water": 358_795, "Thames Water": 146_730},
}

# The row check before any 2022 score: D2 on the 2023 rows against PR #259's own D2 scores on the same rows
# (docs/MULTI-YEAR-TEST-2026-10-scores.csv): (base rate, Brier). Base rates must agree to 1e-6, Brier to 1e-4.
REPRODUCE_2023 = {"Northumbrian Water": (0.07688249808559516, 0.05288422446784689),
                  "Wessex Water": (0.09239259187000934, 0.05778618955795361),
                  "Thames Water": (0.08799836434267021, 0.060249036068058905)}
BRIER_TOL, RATE_TOL = 1e-4, 1e-6


# ---------------------------------------------------------------- the period
def set_period(year: int) -> None:
    """Point #254's status grid at 1 January of the year before to 31 December of the year."""
    lst.DAY0 = pd.Timestamp(f"{year - 1}-01-01", tz="UTC")
    lst.N_DAYS = int((pd.Timestamp(f"{year + 1}-01-01") - pd.Timestamp(f"{year - 1}-01-01")).days)
    lst.T0 = pd.Timestamp(f"{year - 1}-12-01", tz="UTC")
    lst.T_END = pd.Timestamp(f"{year + 1}-01-01", tz="UTC")


def days_in(year: int) -> int:
    return int((pd.Timestamp(f"{year + 1}-01-01") - pd.Timestamp(f"{year}-01-01")).days)


class StatusY(lst.Status):
    """#254's Status on a grid from 1 January of the year before. Known on a day of year y if the overflow is in
    covered_years(y): an event in the record that year, or 0 spills in that year's return, and EDM operation not
    under 50% (#254's rule, as #639 applied it to 2025)."""

    def __init__(self, events: pd.DataFrame, sites, known_prev: set, known_year: set, days_prev: int):
        super().__init__(events, sites, {})
        self.kp = self.sites.isin(known_prev)
        self.ky = self.sites.isin(known_year)
        self.days_prev = days_prev

    def known(self, i: np.ndarray, d: np.ndarray) -> np.ndarray:
        return (d >= 0) & np.where(d < self.days_prev, self.kp[i], self.ky[i])


# ---------------------------------------------------------------- inputs
def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_events(events_dir: Path, companies) -> pd.DataFrame:
    ev = []
    for c in companies:
        e = pd.read_parquet(Path(events_dir) / EVENT_FILES[c], columns=["site_id", "event_start", "event_end"])
        e["event_start"] = e["event_start"].astype("datetime64[ns, UTC]")
        e["event_end"] = e["event_end"].astype("datetime64[ns, UTC]")
        ev.append(e.assign(company=c))
    ev = pd.concat(ev, ignore_index=True)
    return ev[ev["site_id"].notna()].reset_index(drop=True)


def covariate_sites(ar: pd.DataFrame, ev: pd.DataFrame, companies, year: int) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """training.site_years (the frozen models' own rule: position and covariates from the year before's return; kept
    with an event that year or 0 spills in that year's return; EDM operation not under 50% that year), on return rows
    with an id. Where the year before's return holds no long-term average on any row (2021), its counted spills
    stand in for lta_spills (#259's rule)."""
    ar = ar[ar["site_id"].notna()]
    sites, counts = site_years(ar, ev, companies, year)
    prev = ar[ar["company"].isin(companies) & (ar["year"] == year - 1)].drop_duplicates("site_id", keep="last")
    info = {"covariate_return": year - 1, "lta_held_in_return": int(prev["lta_spills"].notna().sum())}
    if len(prev) and prev["lta_spills"].notna().sum() == 0:
        sites["lta_spills"] = sites["site_id"].map(prev.set_index("site_id")["spills"]).to_numpy()
        info["lta_stand_in"] = "counted spills of the same return"
    else:
        info["lta_stand_in"] = None
    for c in ("lta_spills", "spill_hours", "edm_operational_pct"):
        info[f"{c}_missing"] = {co: int(sites.loc[sites["company"] == co, c].isna().sum()) for co in companies}
    return sites, counts, info


def rain_files(cells: set, year: int) -> list[Path]:
    """December of the year before (its `dec` file or its whole-year file) and the year, from the three folders."""
    tags = {str(year), f"{year - 1}dec", str(year - 1)}
    out = []
    for d in RAIN_DIRS:
        for f in (config.CACHE / d).glob("archive_*.parquet"):
            p = f.stem.split("_")
            if len(p) == 4 and p[3] in tags and (float(p[1]), float(p[2])) in cells:
                out.append(f)
    return sorted(out)


def load_rain(sites: pd.DataFrame, year: int) -> tuple[pd.DataFrame, dict]:
    cells = cells_of(sites)
    files = rain_files(cells, year)
    t0, t1 = pd.Timestamp(f"{year - 1}-12-01", tz="UTC"), pd.Timestamp(f"{year + 1}-01-01", tz="UTC")
    rain = pd.concat((r[(r["time"] >= t0) & (r["time"] < t1)] for r in map(pd.read_parquet, files)), ignore_index=True)
    rain["precip_mm"] = pd.to_numeric(rain["precip_mm"], errors="coerce").astype(np.float32)
    dup = rain.duplicated(["cell_lat", "cell_lon", "time"], keep=False)
    n_dup = n_conf = 0
    if dup.any():
        g = rain[dup].groupby(["cell_lat", "cell_lon", "time"])["precip_mm"]
        n_dup = int(g.ngroups)
        n_conf = int(((g.max() - g.min()).abs() > 1e-6).sum())
    held = set(zip(rain["cell_lat"].round(3), rain["cell_lon"].round(3), strict=True))
    want = {(round(a, 3), round(b, 3)) for a, b in cells}
    u = rain[~rain.duplicated(["cell_lat", "cell_lon", "time"], keep="last")]
    n_hours = int((t1 - t0) / pd.Timedelta(hours=1))
    per_cell = u.groupby(["cell_lat", "cell_lon"])["precip_mm"].apply(lambda s: int(np.isfinite(s).sum()))
    h = hashlib.sha256("\n".join(sorted(f"{f.parent.name}/{f.name} {f.stat().st_size}" for f in files)).encode()).hexdigest()
    info = {"cells": len(want), "cells_with_rain": len(want & held), "cells_missing": sorted(want - held),
            "files": len(files), "files_by_folder": {d: sum(f.parent.name == d for f in files) for d in RAIN_DIRS},
            "hours_wanted_per_cell": n_hours, "cells_with_every_hour": int((per_cell == n_hours).sum()),
            "fewest_finite_hours_in_a_cell": int(per_cell.min()) if len(per_cell) else 0,
            "hours_held_twice": n_dup, "hours_held_twice_that_disagree": n_conf, "file_list_sha256": h}
    return rain, info


def frame(sites: pd.DataFrame, daily: pd.DataFrame, labels: pd.DataFrame, year: int) -> pd.DataFrame:
    """train.py's _frame, as #639's frame: UTC days of the year, rows with a finite day's rain."""
    days = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D", tz="UTC")
    sd = build_site_days(sites, daily, days, labels[labels["day"].dt.year == year])
    sd = sd[sd["rain_d"].notna()].copy()
    sd["company"] = sd["site_id"].map(dict(zip(sites["site_id"], sites["company"], strict=True)))
    return sd.astype({f: np.float32 for f in ALL_FEATURES}).reset_index(drop=True)


def check_inputs(events_dir: Path, companies, year: int | None = None, rain_sha: str | None = None) -> None:
    if sha256(AR) != AR_SHA:
        raise SystemExit("the annual returns are not the stated file")
    for c in companies:
        if sha256(Path(events_dir) / EVENT_FILES[c]) != EVENT_SHA[c]:
            raise SystemExit(f"{EVENT_FILES[c]} is not the stated file")
    if year is not None and rain_sha != RAIN_LIST_SHA[year]:
        raise SystemExit(f"the {year} rain files are not the stated list")


def build(a, check: bool = True) -> dict:
    year = a.year
    companies = COMPANIES[year]
    set_period(year)
    if check:
        check_inputs(a.events, companies)
    ar = pd.read_parquet(AR)
    ev = load_events(a.events, companies)
    ev = ev[(ev["event_start"] < pd.Timestamp(f"{year + 1}-01-01", tz="UTC"))
            & (ev["event_end"].fillna(ev["event_start"]) >= pd.Timestamp(f"{year - 1}-01-01", tz="UTC"))]
    sites, counts, cov_info = covariate_sites(ar, ev, companies, year)
    step(f"{year}: {len(sites)} overflows; covariates from the {year - 1} return")
    rain, rain_info = load_rain(sites, year)
    if check:
        check_inputs(a.events, [], year, rain_info["file_list_sha256"])
    daily = daily_rain_features(rain)
    del rain
    labels = spill_days(ev)
    test = frame(sites, daily, labels, year)
    del daily
    known = lst.covered_years(ar[ar["site_id"].notna() & ar["company"].isin(companies)], ev, [year - 1, year])
    status = StatusY(ev, sites["site_id"], known[year - 1], known[year], days_in(year - 1))
    step(f"rows {len(test)}; status {len(status.sites)} overflows, {status.n_intervals} merged events")
    return {"year": year, "companies": companies, "sites": sites, "site_counts": counts, "covariates": cov_info,
            "rain": rain_info, "test": test, "status": status, "n_intervals": status.n_intervals,
            "events_read": int(len(ev))}


def tday_of(test: pd.DataFrame, year: int) -> np.ndarray:
    return ((test["day"] - pd.Timestamp(f"{year}-01-01", tz="UTC")) // pd.Timedelta(days=1)).to_numpy().astype(np.int64)


# ---------------------------------------------------------------- fingerprint and inventory (no label read)
def stage_fingerprint(a) -> None:
    parts = {"annual_returns": sha256(AR), "d2": sha256(D2), "v2": sha256(V2),
             "production": sha256(lsb.PROD), "lead_map": sha256(lsb.LEADCAL),
             "candidates": {k: sha256(lsb.CANDIDATES / f"candidate_lead{k}.pkl") for k in LEADS},
             "events": {c: sha256(Path(a.events) / f) for c, f in EVENT_FILES.items()}}
    listing = []
    for d in RAIN_DIRS:
        for f in sorted((config.CACHE / d).glob("*")):
            s = f.stat()
            listing.append(f"{d}/{f.name} {s.st_size} {int(s.st_mtime)}")
    parts["rain_listing_files"] = len(listing)
    parts["rain_listing_sha256"] = hashlib.sha256("\n".join(listing).encode()).hexdigest()
    parts["all_sha256"] = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    print(json.dumps(parts, indent=1))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / f"fingerprint-{pd.Timestamp.now('UTC'):%Y%m%dT%H%M%S}.json").write_text(json.dumps(parts, indent=1))


def stage_inventory(a) -> None:
    """Counts only: returns held, events per company-year, who the frozen rule keeps per year, the rain each year's
    overflows would need and what the caches hold. No row is built and no label is read."""
    ar = pd.read_parquet(AR)
    allc = ["Northumbrian Water", "Wessex Water", "Thames Water"]
    out: dict = {"annual_returns_sha256": sha256(AR), "returns_held": sorted(int(y) for y in ar["year"].unique())}
    sub = ar[ar["company"].isin(allc)]
    out["returns"] = {f"{c} {int(y)}": {"rows": len(g), "with_id": int(g["site_id"].notna().sum()),
                                         "lta_spills": int(g["lta_spills"].notna().sum()),
                                         "spills": int(g["spills"].notna().sum()),
                                         "spill_hours": int(g["spill_hours"].notna().sum()),
                                         "edm_operational_pct": int(g["edm_operational_pct"].notna().sum())}
                      for (c, y), g in sub.groupby(["company", "year"])}
    ev = load_events(a.events, allc)
    yr = ev["event_start"].dt.year
    out["events"] = {f"{c} {int(y)}": {"events": len(g), "overflows_with_an_event": int(g["site_id"].nunique())}
                     for (c, y), g in ev.groupby([ev["company"], yr])}
    th = ev[(ev["company"] == "Thames Water") & (ev["event_start"] >= pd.Timestamp("2022-01-01", tz="UTC"))
            & (ev["event_start"] < pd.Timestamp("2023-02-01", tz="UTC"))]
    out["thames_by_month_2022_to_jan_2023"] = {str(k): int(v) for k, v in th.groupby(th["event_start"].dt.strftime("%Y-%m")).size().items()}
    out["population"] = {}
    for year in (2020, 2021, 2022, 2023):
        comps = [c for c in allc if c != "Thames Water" or year >= 2023]
        e = ev[ev["company"].isin(comps)]
        held = (ar["year"] == year - 1).any()
        if not held:
            out["population"][str(year)] = {"covariate_return": year - 1, "held": False, "kept": 0}
            continue
        sites, counts, info = covariate_sites(ar, e, comps, year)
        cells = cells_of(sites)
        files = rain_files(cells, year)
        tags = {}
        for f in files:
            tags.setdefault(f.stem.split("_")[3], set()).add(tuple(map(float, f.stem.split("_")[1:3])))
        out["population"][str(year)] = {
            "covariate_return": year - 1, "held": True, "covariates": info,
            "per_company": counts.reset_index().to_dict(orient="records"),
            "rain_cells": len(cells), "rain_files": len(files),
            "cells_with_year_file": len(tags.get(str(year), set()) & cells),
            "cells_with_december_before": len((tags.get(f"{year - 1}dec", set()) | tags.get(str(year - 1), set())) & cells)}
    leads = sorted(f.name for d in RAIN_DIRS for f in (config.CACHE / d).glob("leads_*_202[0-3].parquet"))
    out["forecast_rain_files_2020_23"] = len(leads)
    print(json.dumps(out, indent=1, default=str))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "inventory.json").write_text(json.dumps(out, indent=1, default=str))


def stage_count(a) -> None:
    b = build(a)
    test, status = b["test"], b["status"]
    out = {"year": b["year"], "covariates": b["covariates"], "rain": b["rain"], "events_read": b["events_read"],
           "merged_events": b["n_intervals"], "site_rule": b["site_counts"].reset_index().to_dict(orient="records"),
           "per_company": {}, "status_unknown_any": {}, "rules": {}}
    comp = test["company"].to_numpy()
    for c in [*b["companies"], "all"]:
        m = np.ones(len(test), bool) if c == "all" else comp == c
        out["per_company"][c] = {"overflows": int(test.loc[m, "site_id"].nunique()), "rows": int(m.sum())}
    r = cch.rain_side(test["rain_d"].to_numpy(), test["rain_d1"].to_numpy())
    for k in LEADS:
        f = status.features(test["site_id"], test["day"], k)
        out["status_unknown_any"][f"lead {k}"] = int(f.isna().any(axis=1).sum())
        p = cch.persistence_side(status, test["site_id"], test["day"], k)
        out["rules"][f"lead {k}"] = {"P_applicable": int(np.isfinite(p).sum()), "R_applicable": int(np.isfinite(r).sum())}
    print(json.dumps(out, indent=1, default=str))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / f"counts-{b['year']}.json").write_text(json.dumps(out, indent=1, default=str))


# ---------------------------------------------------------------- the row check (D2 on 2023 against #259)
def stage_reproduce(a) -> None:
    """Before any 2022 score: build the 2023 rows with this harness and score D2 alone on them. PR #259 scored the same
    model on the same rows from its own harness. A gap means the rows differ; the 2022 run does not start."""
    if a.year != 2023:
        raise SystemExit("the row check runs on 2023")
    _c, d2, _p, _l = lsb.load_models(argparse.Namespace(d2=D2))
    b = build(a)
    test = b["test"]
    y = test["y"].to_numpy().astype(float)
    p = d2.predict(test)
    res, ok = {}, True
    for c, (rate, brier) in REPRODUCE_2023.items():
        m = (test["company"] == c).to_numpy()
        got_rate, got_brier = float(y[m].mean()), float(np.mean((p[m] - y[m]) ** 2))
        good = abs(got_rate - rate) <= RATE_TOL and abs(got_brier - brier) <= BRIER_TOL
        ok &= good
        res[c] = {"rows": int(m.sum()), "base_rate": got_rate, "base_rate_259": rate, "brier_d2": got_brier,
                  "brier_d2_259": brier, "difference": got_brier - brier, "agrees": bool(good)}
    print(json.dumps(res, indent=1))
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "reproduce-2023.json").write_text(json.dumps(res, indent=1))
    if not ok:
        raise SystemExit("D2 on the 2023 rows does not reproduce PR #259")


# ---------------------------------------------------------------- run
def cell_state(difference: float, lo: float, hi: float) -> str:
    """One cell of the bar: the candidate's Brier minus the reference's, with its 95% interval."""
    if difference < 0 and hi < 0:
        return "below"
    if difference > 0 and lo > 0:
        return "above"
    return "spans zero"


def verdict_of(cells: dict[str, str]) -> str:
    """pass: every cell below zero. fail: any cell wholly above zero (clearly worse than a reference).
    inconclusive: neither."""
    if all(v == "below" for v in cells.values()):
        return "pass"
    if any(v == "above" for v in cells.values()):
        return "fail"
    return "inconclusive"


def bar_of(iv: pd.DataFrame, comps) -> dict:
    bar = {}
    for cand in CANDIDATES:
        bar[cand] = {}
        for c in comps:
            I = iv[(iv["company"] == c) & (iv["candidate"] == cand)].set_index(["lead", "reference"])
            cells = {f"lead {k} vs {ref}": cell_state(I.loc[(k, ref), "difference"], I.loc[(k, ref), "ci_low"],
                                                      I.loc[(k, ref), "ci_high"])
                     for k in BAR_LEADS for ref in BAR_REFS}
            bar[cand][c] = {"verdict": verdict_of(cells), **cells}
    return bar


def calibration_rows(name, k, c, subset, y, p) -> dict:
    """Observed over forecast at chances of WARN_AT and above."""
    m = p >= WARN_AT
    n = int(m.sum())
    return {"predictor": name, "lead": k, "company": c, "subset": subset, "rows_at_or_above": n,
            "spill_rows": int(y[m].sum()), "mean_forecast": float(p[m].mean()) if n else None,
            "observed_rate": float(y[m].mean()) if n else None,
            "observed_over_forecast": float(y[m].sum() / p[m].sum()) if n else None}


def stage_run(a) -> None:
    year = a.year
    rep = Path(a.out) / "reproduce-2023.json"
    if not rep.exists() or not all(v["agrees"] for v in json.loads(rep.read_text()).values()):
        raise SystemExit("run the row check (reproduce --year 2023) first; it must agree with PR #259")
    cands, d2, prod, _cal = lsb.load_models(argparse.Namespace(d2=D2))
    rr.check_v2(V2)
    v2 = SpillModel.load(V2)
    b = build(a)
    test, status, companies = b["test"], b["status"], b["companies"]
    want = EXPECTED_ROWS.get(year)
    got = {c: int((test["company"] == c).sum()) for c in companies}
    if want is None or got != want:
        raise SystemExit(f"rows {got} differ from the count stage {want}")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    checks: dict = {"year": year, "unseen": year == DECIDING_YEAR, "rows": got, "covariates": b["covariates"],
                    "rain": b["rain"], "events_read": b["events_read"], "merged_events": b["n_intervals"],
                    "models": {"candidates": lsb.CANDIDATE_SHA, "d2": lsb.D2_SHA, "production": lsb.PROD_SHA,
                               "v2": rr.V2_SHA256},
                    "settings": {"n_boot": N_BOOT, "seed": SEED, "warn_at": WARN_AT, "rain_rule_mm": cch.RAIN_RULE_MM,
                                 "fit_days": cch.FIT_DAYS, "min_fit_rows": cch.MIN_FIT_ROWS, "clip": cch.CLIP},
                    "status_unknown": {}, "rule_rows": {}}
    y = test["y"].to_numpy().astype(float)
    company = test["company"].to_numpy()
    tday = tday_of(test, year)
    month = test["day"].dt.month.to_numpy()
    tw = lsb.TwoWay(test["site_id"].to_numpy(), lsb.week_codes(test["day"]), np.random.default_rng(SEED))
    step("bootstrap draws made")
    COMPS = [*companies, "all"]
    cmask = {c: (np.ones(len(y), bool) if c == "all" else company == c) for c in COMPS}

    p_prod = prod.predict(test)
    p_route, route = rr.predict(test, v2, prod)
    p_d2 = d2.predict(test)
    if not (route == rr.V2).all():
        raise SystemExit("a row of these companies was not routed to v2")
    checks["route_rows"] = {"v2": int((route == rr.V2).sum()), "production": int((route == rr.FALLBACK).sum())}
    r_side = cch.rain_side(test["rain_d"].to_numpy(), test["rain_d1"].to_numpy())

    score_rows, int_rows, warn_rows, cal_rows, month_rows = [], [], [], [], []

    def score(k, c, name, yy, p, rows_label):
        s = scores(yy, p)
        score_rows.append({"year": year, "lead": k, "company": c, "predictor": name, "rows": rows_label, "n": len(yy),
                           "spill_rows": int(yy.sum()), "base_rate": float(yy.mean()), "brier": s["brier"],
                           "auc": s["auc"], "log_loss": s["log_loss"], "ece": ece(yy, p), "mean_forecast": float(p.mean())})
        warn_rows.append({"year": year, "lead": k, "company": c, "predictor": name, "rows": rows_label,
                          **cch.warning_counts(yy, p >= WARN_AT)})

    def compare(k, c, cand, ref, d_full, mask):
        lo, hi = tw.interval(d_full, mask)
        wlo, whi = tw.week_only(d_full, mask)
        int_rows.append({"year": year, "lead": k, "company": c, "candidate": cand, "reference": ref,
                         "rows": int(mask.sum()), "spill_rows": int(y[mask].sum()), "difference": float(d_full[mask].mean()),
                         "ci_low": lo, "ci_high": hi, "week_ci_low": wlo, "week_ci_high": whi})

    for k in LEADS:
        st = status.features(test["site_id"], test["day"], k)
        unknown = st.isna().any(axis=1).to_numpy()
        checks["status_unknown"][f"lead {k}"] = int(unknown.sum())
        x = pd.concat([test.drop(columns=[c for c in lsb.STATUS if c in test]), st], axis=1)
        p_cand = cands[k].predict(x)
        preds = {"regional-v1": p_route,
                 "live status": np.where(unknown, p_prod, p_cand),           # #639's Q2 predictor
                 "combined-v1": cch.combine(p_route, p_cand, p_d2, unknown),  # #666's candidate
                 "production": p_prod,
                 "D2": p_d2}
        for name, p in preds.items():
            if not np.isfinite(p).all():
                raise SystemExit(f"{name} gave a non-finite forecast at lead {k}")
        p_side = cch.persistence_side(status, test["site_id"], test["day"], k)
        p_P = cch.trailing_chance(p_side, y, tday, k)
        p_R = cch.trailing_chance(r_side, y, tday, k)
        common = np.isfinite(p_P) & np.isfinite(p_R)
        checks["rule_rows"][f"lead {k}"] = {"P": int(np.isfinite(p_P).sum()), "R": int(np.isfinite(p_R).sum()),
                                            "common": int(common.sum())}
        se = {n: (p - y) ** 2 for n, p in preds.items()}
        se_P = np.where(common, (np.nan_to_num(p_P) - y) ** 2, 0.0)
        se_R = np.where(common, (np.nan_to_num(p_R) - y) ** 2, 0.0)
        now = st["spilling_at_issue"].to_numpy()
        for c in COMPS:
            m = cmask[c]
            mc = m & common
            for name, p in preds.items():
                score(k, c, name, y[m], p[m], "all")
                score(k, c, name, y[mc], p[mc], "common")
                for label, sm_ in (("all", m), ("spilling at issue", m & (now == 1)), ("not spilling at issue", m & (now == 0))):
                    cal_rows.append(calibration_rows(name, k, c, label, y[sm_], p[sm_]))
            score(k, c, "persistence P", y[mc], p_P[mc], "common")
            score(k, c, "rain rule R", y[mc], p_R[mc], "common")
            cal_rows.append(calibration_rows("persistence P", k, c, "all", y[mc], p_P[mc]))
            cal_rows.append(calibration_rows("rain rule R", k, c, "all", y[mc], p_R[mc]))
            warn_rows.append({"year": year, "lead": k, "company": c, "predictor": "P as a yes/no warning", "rows": "common",
                              **cch.warning_counts(y[mc], p_side[mc] == 1)})
            warn_rows.append({"year": year, "lead": k, "company": c, "predictor": "R as a yes/no warning", "rows": "common",
                              **cch.warning_counts(y[mc], r_side[mc] == 1)})
            for cand in CANDIDATES:
                compare(k, c, cand, "production", se[cand] - se["production"], m)
                compare(k, c, cand, "persistence P", np.where(common, se[cand] - se_P, 0.0), mc)
                compare(k, c, cand, "rain rule R", np.where(common, se[cand] - se_R, 0.0), mc)
            compare(k, c, "combined-v1", "live status", se["combined-v1"] - se["live status"], m)
            compare(k, c, "live status", "regional-v1", se["live status"] - se["regional-v1"], m)
            compare(k, c, "D2", "production", se["D2"] - se["production"], m)
        if k == 1:
            for mo in range(1, 13):
                for c in COMPS:
                    mm = cmask[c] & (month == mo)
                    if mm.any():
                        month_rows.append({"year": year, "lead": k, "company": c, "month": mo, "rows": int(mm.sum()),
                                           "spill_rows": int(y[mm].sum()),
                                           **{f"brier_{n}": float(se[n][mm].mean()) for n in preds}})
        step(f"lead {k}: " + ", ".join(f"{n} {se[n].mean():.5f}" for n in preds))

    sc, iv = pd.DataFrame(score_rows), pd.DataFrame(int_rows)
    checks["bar"] = bar_of(iv, COMPS)
    stem = f"{year}"
    sc.to_csv(out / f"scores-{stem}.csv", index=False)
    iv.to_csv(out / f"intervals-{stem}.csv", index=False)
    pd.DataFrame(warn_rows).to_csv(out / f"warnings-{stem}.csv", index=False)
    pd.DataFrame(cal_rows).to_csv(out / f"calibration-{stem}.csv", index=False)
    pd.DataFrame(month_rows).to_csv(out / f"monthly-{stem}.csv", index=False)
    (out / f"checks-{stem}.json").write_text(json.dumps(checks, indent=1, default=str))
    pd.set_option("display.width", 250)
    show = iv[iv["lead"].isin(BAR_LEADS)]
    print(show.to_string(index=False, float_format=lambda v: f"{v:.5f}"))
    for cand, v in checks["bar"].items():
        for c, vv in v.items():
            print(cand, c, vv)
    step("written")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("stage", choices=["fingerprint", "inventory", "count", "reproduce", "run"])
    ap.add_argument("--events", type=Path, required=True,
                    help="folder with stream_events_northumbrian_water, stream_events_wessex_water, api_events_thames_water")
    ap.add_argument("--year", type=int, default=DECIDING_YEAR, choices=sorted(COMPANIES))
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    {"fingerprint": stage_fingerprint, "inventory": stage_inventory, "count": stage_count,
     "reproduce": stage_reproduce, "run": stage_run}[a.stage](a)


if __name__ == "__main__":
    main()
