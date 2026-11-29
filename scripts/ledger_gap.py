"""Where the overflow ledger's recorded and modelled spill days differ (LEDGER, the gap diagnosis). Record:
docs/OVERFLOW-LEDGER-GAP-2026-11.md. Exploratory, on seen data: development evidence that decides nothing.

The gap is the season statement's own comparison (docs/OVERFLOW-LEDGER-SEASON-2026-11.md, "Reported beside the
figures"): for each overflow with a usable EA record, recorded spill days in the season minus expected spill days (the
sum of the modelled daily chances). Both columns are read from the committed season file
(data/research/overflow_ledger_season.v1.json). No definition, threshold or rule is changed.

Beside the table it checks candidate causes, each from the inputs the season run read (the EA event files, the
committed annual returns, the archive rain) and two more held in the main checkout: Thames Water's own discharge alert
stream (data/processed/api_events_thames_water.parquet and thames_alerts.parquet), an independent record of the same
monitors. It also reruns the season run's modelled chances with the covariates of other returns, as a sensitivity
check (CATCH-SIM's Hindcast through the season script's own class, called and not copied).

Offline; nothing is fetched. Run in scratch (AGENTS.md):

    DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache \
        uv run python scripts/ledger_gap.py --cache <main checkout> --out <scratch>/gap.json

Every shared input is hashed before and after; the run fails if one changed or if a file other than the two model
copies appears in the scratch root.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SEASON_FILE = REPO / "data" / "research" / "overflow_ledger_season.v1.json"
LEDGER = REPO / "data" / "research" / "overflow_ledger.v1.json"
THAMES = "Thames Water"
LONG_H = 24.0          # an event this long or longer is a "long continuous run" here
WEEK_H = 168.0         # an overflow whose longest 2024 event ran a week or more (a sign of groundwater, inferred)
TOP = (10, 20, 50)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def gap_frame(doc: dict, year: str) -> pd.DataFrame:
    """One row per overflow with a usable record in `year`: site_id, company, recorded, expected, gap."""
    s = doc["seasons"][year]
    df = pd.DataFrame({"site_id": doc["overflows"]["site_id"],
                       "company": [doc["companies"][c] for c in doc["overflows"]["company"]],
                       "source": s["source"], "recorded": s["spill_days"], "expected": s["expected_days"]})
    df = df[df["source"] == "recorded"].drop(columns="source").reset_index(drop=True)
    df["recorded"] = df["recorded"].astype(float)
    df["gap"] = df["recorded"] - df["expected"]
    return df


def company_table(df: pd.DataFrame) -> pd.DataFrame:
    """Per company: usable records, recorded, expected, net gap, its shortfall (sum of negative gaps) and excess (sum
    of positive gaps), recorded / expected, and the company's share of all companies' shortfall and excess."""
    g = df.groupby("company").agg(usable=("gap", "size"), recorded=("recorded", "sum"), expected=("expected", "sum"),
                                  gap=("gap", "sum"), shortfall=("gap", lambda x: x[x < 0].sum()),
                                  excess=("gap", lambda x: x[x > 0].sum()))
    g["ratio"] = g["recorded"] / g["expected"]
    g["share_of_shortfall"] = g["shortfall"] / g["shortfall"].sum()
    g["share_of_excess"] = g["excess"] / g["excess"].sum()
    return g.sort_values("gap")


def top_share(gaps, k: int, sign: int = -1) -> float:
    """The share of the total shortfall (sign -1) or excess (sign +1) carried by the k overflows with the largest."""
    g = np.asarray(gaps, float) * sign
    g = np.sort(g[g > 0])[::-1]
    return float(g[:k].sum() / g.sum()) if g.size else 0.0


def record_class(recorded, events_in_year, return_spills) -> np.ndarray:
    """How a usable record reached its count: "no event, return 0" (counted as zero spill days because the return
    says 0 spills and the file holds no event), "events outside the season only", or "season days"."""
    rec, ev, sp = (np.asarray(a, float) for a in (recorded, events_in_year, return_spills))
    return np.where(rec > 0, "season days", np.where((ev == 0) & (sp == 0), "no event, return 0",
                                                      "events outside the season only"))


def daily_agreement(recorded_daily, expected_daily, top: int = 10) -> dict:
    """How well one company's daily series agree in time: the Pearson correlation of overflows recorded spilling per
    day with the day's summed chances, and recorded / expected on the `top` days with the most expected."""
    r, e = np.asarray(recorded_daily, float), np.asarray(expected_daily, float)
    order = np.argsort(-e, kind="stable")[:top]
    corr = float(np.corrcoef(r, e)[0, 1]) if r.std() > 0 and e.std() > 0 else None
    return {"corr": None if corr is None else round(corr, 3),
            "top_days_recorded": round(float(r[order].sum()), 1), "top_days_expected": round(float(e[order].sum()), 1),
            "rest_recorded": round(float(r.sum() - r[order].sum()), 1),
            "rest_expected": round(float(e.sum() - e[order].sum()), 1)}


def offline_hours(alerts: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """Hours each location's monitor was offline inside [start, end), from "Offline start" and "Offline stop" alerts
    (columns location, kind, time). An offline start with no stop runs to `end`; a stop with no start before it in
    the window counts from `start`."""
    a = alerts[alerts["kind"].isin(["offline start", "offline stop"])].sort_values(["location", "time"], kind="stable")
    out: dict[str, float] = {}
    for loc, g in a.groupby("location", sort=False):
        total, opened = 0.0, None
        for kind, t in zip(g["kind"], g["time"], strict=True):
            if kind == "offline start":
                opened = t if opened is None else opened
            else:
                s0 = start if opened is None else opened
                lo, hi = max(s0, start), min(t, end)
                total += max((hi - lo).total_seconds(), 0.0) / 3600.0
                opened = None
        if opened is not None:
            total += max((end - max(opened, start)).total_seconds(), 0.0) / 3600.0
        out[loc] = total
    return pd.Series(out, dtype=float)


# ------------------------------------------------------------------ the run (scratch only)
def _shared(cache: Path) -> dict[str, Path]:
    proc = cache / "data" / "processed"
    files = {p.name: p for p in sorted(proc.glob("ea_events_*.parquet"))}
    files |= {n: proc / n for n in ("dcww_ea_events.parquet", "api_events_thames_water.parquet",
                                    "thames_alerts.parquet")}
    files |= {f"committed/{n}": REPO / "data" / "processed" / n
              for n in ("annual_returns.parquet", "spill_model.pkl", "lead_calibration.json")}
    files |= {"season": SEASON_FILE, "ledger": LEDGER, "season_script": HERE / "export_overflow_ledger_season.py",
              "catch_sim": HERE / "lab_catch_sim.py"}
    for k, p in files.items():
        assert p.is_file(), f"missing input {k}: {p}"
    return files


def _rerun(cache: Path, doc: dict, root: Path) -> dict:
    """The season run's modelled chances again, with the return of year - 1 (as stated: must give the file's
    expected days), year - 2, and the season's own year (in-sample, a diagnostic only). Returns, per season and
    covariate year, the expected days per overflow and each overflow's season rain (mm, the model's daily rain)."""
    import export_overflow_ledger_season as els
    from dipcast import config
    assert config.ROOT.resolve() == root, "config is not the scratch root"
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    for n in els.COMMITTED:
        shutil.copyfile(REPO / "data" / "processed" / n, config.PROCESSED / n)
    import lab_catch_sim as lcs
    from dipcast.ingest.rainfall import grid_cell
    from dipcast.model.spill_model import SpillModel

    ledger = json.loads(LEDGER.read_text())
    _, rain_f = els._inputs(cache, ledger)
    model = SpillModel.load()
    ar = (pd.read_parquet(REPO / "data" / "processed" / "annual_returns.parquet").dropna(subset=["site_id"])
          .drop_duplicates(["site_id", "year"], keep="last").set_index(["site_id", "year"]))
    o = ledger["overflows"]
    ids = list(o["site_id"])
    company = [ledger["companies"][c] for c in o["company"]]
    cl, cn = grid_cell(np.array(o["lat"], float), np.array(o["lon"], float))
    up = pd.DataFrame({"site_id": ids, "company": company, "cell_lat": cl, "cell_lon": cn, "weight": 0.0,
                       "travel_h": 0.0})
    base = els._season_class(lcs)

    class Shifted(base):
        lag = 1

        def sites(self, year):
            return base.sites(self, year - self.lag + 1)

    out = {}
    for year in els.SEASONS:
        tags = (f"_{year - 1}.parquet", f"_{year - 1}dec.parquet", f"_{year}.parquet")
        rain = pd.concat([pd.read_parquet(p) for k, p in rain_f.items() if k.endswith(tags)], ignore_index=True)
        rain = rain.assign(time=rain["time"].dt.tz_convert(els.TZ))
        _, keep = els.season_grid(year)
        res = {}
        for lag in (1, 2, 0):
            h = Shifted(up, rain, model, ar)
            h.lag = lag
            daily = h.daily(1.0)
            P, R = h.chances(year, daily)
            res[f"cov_{year - lag}"] = [round(float(v), 2) for v in P[:, keep].sum(axis=1)]
            if lag == 1:
                res["_P"] = P[:, keep]
                res["season_rain_mm"] = [round(float(v), 1) for v in np.nansum(R[:, keep], axis=1)]
                stated = np.array(doc["seasons"][str(year)]["expected_days"])
                res["max_diff_from_file"] = float(np.abs(np.array(res[f"cov_{year - 1}"]) - stated).max())
        out[str(year)] = res
        print(f"{year}: rerun done, largest difference from the file {res['max_diff_from_file']}")
    return out


def run(cache: Path) -> dict:
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    root = Path(os.environ["DIPCAST_ROOT"]).resolve()
    assert not root.is_relative_to(REPO.resolve()) and not root.is_relative_to(cache.resolve()), "DIPCAST_ROOT must be scratch"
    sys.path.insert(0, str(REPO / "src"))
    sys.path.insert(0, str(HERE))
    shared = _shared(cache)
    before = {k: sha256(p) for k, p in shared.items()}
    from dipcast.model.features import spill_days

    doc = json.loads(SEASON_FILE.read_text())
    ledger = json.loads(LEDGER.read_text())
    ar = pd.read_parquet(shared["committed/annual_returns.parquet"]).dropna(subset=["site_id"])
    ids = doc["overflows"]["site_id"]
    weight = pd.Series(ledger["overflows"]["weight_sum"], index=ledger["overflows"]["site_id"], dtype=float)

    proc = cache / "data" / "processed"
    names = {c: ("dcww_ea_events.parquet" if c.startswith("Dwr") else f"ea_events_{c.lower().replace(' ', '_')}.parquet")
             for c in doc["companies"]}
    ev = pd.concat([pd.read_parquet(proc / f, columns=["site_id", "event_start", "event_end"]).assign(company=c)
                    for c, f in names.items()], ignore_index=True)
    ev["event_end"] = ev["event_end"].fillna(ev["event_start"])
    ev = ev[ev["site_id"].isin(set(ids))]
    ev["hours"] = (ev["event_end"] - ev["event_start"]).dt.total_seconds() / 3600.0

    rerun = _rerun(cache, doc, root)
    out: dict = {"inputs": {k: before[k] for k in sorted(before)}, "seasons": {}}
    for year in ("2025", "2024"):
        y = int(year)
        df = gap_frame(doc, year)
        y0, y1 = pd.Timestamp(f"{y}-01-01", tz="UTC"), pd.Timestamp(f"{y + 1}-01-01", tz="UTC")
        s0, s1 = pd.Timestamp(f"{y}-05-15", tz="UTC"), pd.Timestamp(f"{y}-09-30", tz="UTC")
        e = ev[(ev["event_start"] < y1) & (ev["event_end"] >= y0)]
        days = spill_days(e)
        days = days[(days["day"] >= y0) & (days["day"] < y1)]
        in_season = (days["day"] >= s0) & (days["day"] <= s1)
        ret = ar[ar["year"] == y].drop_duplicates("site_id", keep="last").set_index("site_id")
        prev = ar[ar["year"] == y - 1].drop_duplicates("site_id", keep="last").set_index("site_id")
        sid = df["site_id"]
        df["events_in_year"] = e.groupby("site_id").size().reindex(sid).fillna(0).to_numpy()
        df["year_days"] = days.groupby("site_id").size().reindex(sid).fillna(0).to_numpy()
        df["return_spills"] = ret["spills"].reindex(sid).to_numpy(float)
        df["prev_spill_hours"] = prev["spill_hours"].reindex(sid).to_numpy(float)
        df["edm_pct"] = ret["edm_operational_pct"].reindex(sid).to_numpy(float)
        df["asset_type"] = ret["asset_type"].reindex(sid).fillna("not given").to_numpy()
        df["storm_tank"] = df["asset_type"].str.startswith("Storm tank at WwTW")
        df["class"] = record_class(df["recorded"], df["events_in_year"], df["return_spills"])
        long_days = spill_days(e[e["hours"] >= LONG_H])
        long_days = long_days[(long_days["day"] >= s0) & (long_days["day"] <= s1)]
        df["long_run_days"] = long_days.groupby("site_id").size().reindex(sid).fillna(0).to_numpy()
        df["weight_sum"] = weight.reindex(sid).to_numpy()
        idx = {s: i for i, s in enumerate(ids)}
        rows = [idx[s] for s in sid]
        rr = rerun[year]
        for k, v in rr.items():
            if isinstance(v, list):
                df[k] = np.array(v)[rows]
        df["season_days_all_ids"] = days[in_season].groupby("site_id").size().reindex(sid).fillna(0).to_numpy()
        assert (df["season_days_all_ids"] == df["recorded"]).all(), "recorded days do not match the event files"
        e24 = ev[(ev["event_start"] >= pd.Timestamp("2024-01-01", tz="UTC"))
                 & (ev["event_start"] < pd.Timestamp("2025-01-01", tz="UTC"))]
        df["longest_2024_h"] = e24.groupby("site_id")["hours"].max().reindex(sid).fillna(0).to_numpy()
        df["week_long_2024"] = df["longest_2024_h"] >= WEEK_H

        # timing: per company, overflows recorded spilling on each season day against the day's summed chances
        grid = pd.date_range(f"{y}-05-15", f"{y}-09-30", freq="D", tz="UTC")
        P = rr["_P"][rows]
        sd = days[in_season & days["site_id"].isin(set(sid))]
        timing = {}
        for c in sorted(df["company"].unique()):
            m = (df["company"] == c).to_numpy()
            rec_d = sd[sd["site_id"].isin(set(sid[m]))].groupby("day").size().reindex(grid).fillna(0).to_numpy()
            timing[c] = daily_agreement(rec_d, P[m].sum(axis=0))

        tab = company_table(df)
        cls = df.groupby(["company", "class"])["gap"].agg(["size", "sum"]).round(1)
        seas_share = df.groupby("company").apply(lambda g: g["recorded"].sum() / g["year_days"].sum(),
                                                 include_groups=False)
        per_1224 = df.groupby("company").apply(lambda g: g["year_days"].sum() / g["return_spills"].sum(),
                                               include_groups=False)
        cov = {k: df.groupby("company")[k].sum().round(1).to_dict() for k in df.columns if k.startswith("cov_")}
        rain = df.groupby("company")["season_rain_mm"].median().round(0).to_dict()
        corr = df.groupby("company").apply(
            lambda g: round(float(g["expected"].corr(np.log1p(g["prev_spill_hours"]), method="spearman")), 2),
            include_groups=False).to_dict()
        long_ = df.groupby("company").apply(lambda g: g["long_run_days"].sum() / max(g["recorded"].sum(), 1),
                                            include_groups=False)
        sea = {
            "company": tab.round(3).reset_index().to_dict("records"),
            "net_gap": round(float(df["gap"].sum()), 1), "shortfall": round(float(df["gap"][df["gap"] < 0].sum()), 1),
            "excess": round(float(df["gap"][df["gap"] > 0].sum()), 1),
            "top_share_shortfall": {k: round(top_share(df["gap"], k), 3) for k in TOP},
            "top_share_excess": {k: round(top_share(df["gap"], k, 1), 3) for k in TOP},
            "class": {f"{c}|{k}": v for (c, k), v in cls.to_dict("index").items()},
            "season_share_of_year_days": seas_share.round(3).to_dict(),
            "year_days_per_return_spill": per_1224.round(3).to_dict(),
            "expected_by_covariate_year": cov, "median_season_rain_mm": rain,
            "spearman_expected_vs_prev_spill_hours": corr,
            "long_run_share_of_recorded": long_.round(3).to_dict(),
            "timing": timing,
            "spearman_recorded_vs_expected": df.groupby("company").apply(
                lambda g: round(float(g["recorded"].corr(g["expected"], method="spearman")), 2),
                include_groups=False).to_dict(),
            "weighted_gap": df.groupby("company").apply(lambda g: round(float((g["gap"] * g["weight_sum"]).sum()), 1),
                                                        include_groups=False).to_dict(),
            "storm_tank": {f"{c}|{k}": v for (c, k), v in df.groupby(["company", "storm_tank"]).agg(
                n=("gap", "size"), recorded=("recorded", "sum"), expected=("expected", "sum"),
                gap=("gap", "sum")).round(1).to_dict("index").items()},
            "asset_type_thames": df[df["company"] == THAMES].groupby("asset_type").agg(
                n=("gap", "size"), recorded=("recorded", "sum"), expected=("expected", "sum"),
                gap=("gap", "sum")).round(1).to_dict("index"),
            "week_long_2024": {f"{c}|{k}": v for (c, k), v in df.groupby(["company", "week_long_2024"]).agg(
                n=("gap", "size"), recorded=("recorded", "sum"), expected=("expected", "sum"),
                gap=("gap", "sum")).round(1).to_dict("index").items()},
        }
        # the overflows left out of the gap (no usable record), by the rule they failed first
        allc = pd.Series([doc["companies"][c] for c in doc["overflows"]["company"]], index=ids)
        left = [s for s, src in zip(ids, doc["seasons"][year]["source"], strict=True) if src == "modelled"]
        r = ret.reindex(left)
        why = np.where(r["spills"].isna() & r["edm_operational_pct"].isna(), "not in the year's return",
                       np.where(r["edm_operational_pct"].fillna(0) < 90, "EDM under 90%",
                                np.where(~pd.Index(left).isin(set(e["site_id"])), "return spills, no event in file",
                                         "other")))
        sea["not_usable"] = pd.DataFrame({"company": allc.reindex(left).to_numpy(), "why": why}) \
            .groupby(["company", "why"]).size().rename("n").reset_index().to_dict("records")
        for c in sorted(df["company"].unique()):
            g = df[df["company"] == c]
            sea.setdefault("top_share_shortfall_by_company", {})[c] = {k: round(top_share(g["gap"], k), 3) for k in TOP}
        t = df[df["company"] == THAMES].sort_values("gap")
        sea["thames_overflows"] = t[["site_id", "recorded", "expected", "gap", "class", "events_in_year",
                                     "year_days", "return_spills", "prev_spill_hours", "edm_pct", "asset_type",
                                     *[k for k in df.columns if k.startswith("cov_")],
                                     "season_rain_mm", "weight_sum"]].round(2).to_dict("records")
        out["seasons"][year] = sea
        df.to_csv(Path(os.environ["DIPCAST_STATE"]) / f"gap_{year}.csv", index=False)

    out["thames_api"] = _thames_api(shared, doc, spill_days)
    after = {k: sha256(p) for k, p in shared.items()}
    assert before == after, "a shared input changed during the run"
    copies = {(root / "data" / "processed" / n).resolve() for n in ("spill_model.pkl", "lead_calibration.json")}
    wrote = [p for p in root.rglob("*") if p.is_file() and p.resolve() not in copies]
    assert not wrote, f"files written into the scratch root: {wrote[:3]}"
    out["inputs_unchanged"] = True
    out["fetches"] = 0
    return out


def _thames_api(shared: dict, doc: dict, spill_days) -> dict:
    """Thames Water's own alert stream at the ledger's Thames overflows with usable records: season spill days, and
    hours each monitor was offline in the season."""
    api = pd.read_parquet(shared["api_events_thames_water.parquet"])
    api["event_end"] = api["event_end"].fillna(api["event_start"])
    al = pd.read_parquet(shared["thames_alerts.parquet"])
    al["time"] = pd.to_datetime(al["datetime"], format="ISO8601").dt.tz_localize("UTC")
    al["kind"] = al["alertType"].str.lower().str.strip()
    al["location"] = al["permitNumber"].astype(str) + "|" + al["locationName"].astype(str)
    loc_site = api.dropna(subset=["site_id"]).drop_duplicates("location").set_index("location")["site_id"]
    out = {}
    for year in ("2025", "2024"):
        y = int(year)
        df = gap_frame(doc, year)
        t = df[df["company"] == THAMES]
        s0, s1 = pd.Timestamp(f"{y}-05-15", tz="UTC"), pd.Timestamp(f"{y}-10-01", tz="UTC")
        a = api[(api["event_start"] < s1) & (api["event_end"] >= s0)].dropna(subset=["site_id"])
        d = spill_days(a[["site_id", "event_start", "event_end"]])
        d = d[(d["day"] >= s0) & (d["day"] < s1)]
        per = d.groupby("site_id").size()
        known = t["site_id"].isin(set(api["site_id"].dropna()))
        off = offline_hours(al[(al["time"] >= s0 - pd.Timedelta(days=60)) & (al["time"] < s1)], s0, s1)
        off_site = off.groupby(loc_site.reindex(off.index).to_numpy()).sum() if len(off) else pd.Series(dtype=float)
        hours = off_site.reindex(t["site_id"]).fillna(0.0)
        season_h = (s1 - s0).total_seconds() / 3600.0
        k = t[known.to_numpy()]
        out[year] = {
            "usable_thames": int(len(t)), "in_api": int(known.sum()),
            "ea_recorded_days_on_api_ids": int(k["recorded"].sum()),
            "api_days_on_api_ids": int(per.reindex(k["site_id"]).fillna(0).sum()),
            "expected_days_on_api_ids": round(float(k["expected"].sum()), 1),
            "api_days_where_ea_recorded_0": int(per.reindex(k[k["recorded"] == 0]["site_id"]).fillna(0).sum()),
            "offline_hours_total": round(float(hours.sum()), 0),
            "overflows_offline_over_10pct": int((hours > 0.1 * season_h).sum()),
            "gap_at_those": round(float(t["gap"][(hours > 0.1 * season_h).to_numpy()].sum()), 1),
        }
    return out


def _clean(x):
    """NaN to null, numpy scalars to Python, recursively."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [_clean(v) for v in x]
    if isinstance(x, float | np.floating):
        return None if np.isnan(x) else float(x)
    if isinstance(x, np.integer):
        return int(x)
    return x


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", type=Path, required=True, help="the checkout whose event files and rain caches are read")
    ap.add_argument("--out", type=Path, required=True, help="where to write the JSON (scratch)")
    a = ap.parse_args()
    assert not a.out.resolve().is_relative_to(a.cache.resolve()), "write the output to scratch"
    res = run(a.cache.resolve())
    a.out.write_text(json.dumps(_clean(res), indent=1, allow_nan=False, default=float) + "\n")
    print(f"{a.out}: written")


if __name__ == "__main__":
    main()
