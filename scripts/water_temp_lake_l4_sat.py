"""docs/WATER-TEMP-LAKES-L4-SAT-2026-12.md: the live lake estimate corrected by the newest Landsat reading available
on the day, carried forward and shrunk with its age, scored forward-chained on #959's rows. Development evidence.

    python -I scripts/water_temp_lake_l4_sat.py read --items ITEMS.json --prior READINGS.parquet --out DIR
    python -I scripts/water_temp_lake_l4_sat.py score --prior READINGS.parquet --out DIR

`read` reads every lake-scene the statement sizes (through #964's Net, Token and reader, with this run's own caps and
ledger); `score` is offline. Inputs are read only and hashed before and after. Run with scratch DIPCAST_ROOT and
DIPCAST_STATE.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (HERE, REPO / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import lake_satellite_temp as sat  # noqa: E402
import water_temp_lake_drift_lag as dl  # noqa: E402

STATEMENT_COMMIT = "7e535bb3"
DELAY = 12                      # a reading is available from a + DELAY (the measured median, rounded up)
DELAY_SLOW = 27                 # sensitivity: the slowest 9 in 10 of #964's measured delays
MAX_AGE = 60
FIRST_MONTH_DAY = (5, 1)        # readings from 1 May: the estimate's 30-day air starts 1 April
TAUS = (10.0, 20.0, 30.0, 45.0, 60.0, 90.0, float("inf"))
WS = tuple(round(0.1 * i, 1) for i in range(11))
MIN_TRAIN = 100
SCORE_FROM = 2015
SHOWN_FIRST, SHOWN_LAST = 2013, 2026
SCORE_OUT = REPO / "docs" / "WATER-TEMP-LAKES-L4-SAT-2026-12-score.json"
EXPLORE_OUT = REPO / "docs" / "WATER-TEMP-LAKES-L4-SAT-2026-12-explore.json"
EXPLORE_DELAYS = (0, 3, 6, 12)
AGE_BINS = ((12, 20), (21, 30), (31, 45), (46, 60))
# caps for this run's reads, written in the statement before any request
MAX_REQUESTS_PER_RUN, MAX_BYTES_PER_RUN = 25_000, 600 * 1024**2
MAX_REQUESTS_TOTAL, MAX_BYTES_TOTAL = 40_000, 1024**3


# --------------------------------------------------------------------------------------------- pure pieces (tested)
def newest_available(read_wb: np.ndarray, read_day: np.ndarray, read_val: np.ndarray, row_wb: np.ndarray,
                     row_day: np.ndarray, delay: int, max_age: int = MAX_AGE) -> tuple[np.ndarray, np.ndarray]:
    """For each row, the newest reading at its lake with a + delay <= d and d - a <= max_age, in the same year and from
    1 May on. Days are numpy datetime64[D]. Returns (reading day, value), NaT/NaN where none."""
    out_day = np.full(len(row_day), np.datetime64("NaT", "D"), dtype="datetime64[D]")
    out_val = np.full(len(row_day), np.nan)
    first = (read_day.astype("datetime64[Y]").astype("datetime64[M]") + np.timedelta64(FIRST_MONTH_DAY[0] - 1, "M"))
    first = first.astype("datetime64[D]") + np.timedelta64(FIRST_MONTH_DAY[1] - 1, "D")
    ok = read_day >= first
    by = {}
    for wb in np.unique(read_wb[ok]):
        m = ok & (read_wb == wb)
        o = np.argsort(read_day[m])
        by[wb] = (read_day[m][o], read_val[m][o])
    for i, (wb, d) in enumerate(zip(row_wb, row_day, strict=True)):
        if wb not in by:
            continue
        days, vals = by[wb]
        k = np.searchsorted(days, d - np.timedelta64(delay, "D"), side="right") - 1
        if k < 0:
            continue
        a = days[k]
        if (d - a).astype(int) <= max_age and a.astype("datetime64[Y]") == d.astype("datetime64[Y]"):
            out_day[i], out_val[i] = a, vals[k]
    return out_day, out_val


def decay(age: np.ndarray, tau: float) -> np.ndarray:
    return np.ones_like(age, dtype=float) if np.isinf(tau) else np.exp(-np.asarray(age, float) / tau)


def fit_correction(r: np.ndarray, x: np.ndarray, age: np.ndarray, taus=TAUS, ws=WS) -> dict:
    """tau and w on the grid, c by least squares given them, minimising sum (r - e(w x + c))^2; r = EA - live(d)."""
    best = None
    for tau in taus:
        e = decay(age, tau)
        ee = float(e @ e)
        for w in ws:
            c = float(e @ (r - w * x * e)) / ee if ee > 0 else 0.0
            sse = float(((r - e * (w * x + c)) ** 2).sum())
            if best is None or sse < best["sse"] - 1e-12:
                best = {"tau": tau, "w": w, "c": c, "sse": sse}
    return best | {"rows": int(len(r))}


def correct(live_d: np.ndarray, x: np.ndarray, age: np.ndarray, fit: dict) -> np.ndarray:
    e = decay(age, fit["tau"])
    return live_d + e * (fit["w"] * x + fit["c"])


def chain(year: np.ndarray, applies: np.ndarray, r: np.ndarray, x: np.ndarray, age: np.ndarray,
          live_d: np.ndarray, ws=WS) -> tuple[np.ndarray, np.ndarray, dict]:
    """Each season from SCORE_FROM from a fit on the applying rows of the seasons before it. Returns (L4, whether a fit
    was applied, the fits)."""
    l4 = live_d.astype(float).copy()
    used = np.zeros(len(year), bool)
    fits = {}
    for Y in range(SCORE_FROM, SHOWN_LAST + 1):
        tr = applies & (year < Y)
        sc = applies & (year == Y)
        if tr.sum() < MIN_TRAIN:
            fits[Y] = {"rows": int(tr.sum()), "fitted": False}
            continue
        fit = fit_correction(r[tr], x[tr], age[tr], ws=ws)
        fits[Y] = fit | {"fitted": True, "train_years": [int(year[tr].min()), int(year[tr].max())]}
        l4[sc] = correct(live_d[sc], x[sc], age[sc], fit)
        used[sc] = True
    return l4, used, fits


# --------------------------------------------------------------------------------------------- inputs
def live_on_day(f: pd.DataFrame, day: np.ndarray, air: np.ndarray, key: np.ndarray, m) -> np.ndarray:
    """The live route's estimate at each row's point on `day` (same year), rebuilt from the row's own daily air series
    exactly as load_rows' a1/a7/a30 are (checked in the statement). NaN where `day` is NaT or before 30 April."""
    import llm_run
    out = np.full(len(f), np.nan)
    has = ~np.isnat(day)
    if not has.any():
        return out
    d = pd.to_datetime(day[has])
    j = (d - pd.to_datetime(d.year.astype(str) + "-03-31")).days.to_numpy() - 1
    k = key[has]
    ok = j >= 29
    a1 = np.full(len(j), np.nan)
    a7, a30 = a1.copy(), a1.copy()
    for i in np.flatnonzero(ok):
        s = air[k[i]]
        a1[i], a7[i], a30[i] = s[j[i]], s[j[i] - 6: j[i] + 1].mean(), s[j[i] - 29: j[i] + 1].mean()
    doy = d.day_of_year.to_numpy()
    sub = f.loc[has, ["lake_area_km2", "elevation"]].reset_index(drop=True).assign(
        a1=a1, a7=a7, a30=a30, doy_sin=np.sin(2 * np.pi * doy / 365.25), doy_cos=np.cos(2 * np.pi * doy / 365.25))
    v = np.full(len(sub), np.nan)
    good = ok & np.isfinite(a30)
    if good.any():
        v[good] = llm_run.live_deployed(m, sub[good].reset_index(drop=True))
    out[has] = v
    return out


def lake_readings(paths: list[Path]) -> pd.DataFrame:
    """#964's rule, one reading per lake-day (most pixels)."""
    r = pd.concat([pd.read_parquet(p) for p in paths if p.exists()], ignore_index=True)
    r = r.drop_duplicates(["scene", "wb_id"])
    return sat.best_per_day(r)[["wb_id", "date", "reading", "n", "scene", "platform"]]


def rows_and_air():
    wt, m = dl.model()
    f = dl.load_rows(m)
    f = f[f["year"].ge(SHOWN_FIRST)].reset_index(drop=True)
    air, _, key = dl.season_air(f, m.bridge)
    return wt, m, f, air, key


def prepare(f: pd.DataFrame, rd: pd.DataFrame, air, key, m, delay: int) -> pd.DataFrame:
    a_day, s = newest_available(rd["wb_id"].to_numpy(), pd.to_datetime(rd["date"]).to_numpy().astype("datetime64[D]"),
                                rd["reading"].to_numpy(float), f["wb_id"].astype(str).to_numpy(),
                                f["date"].to_numpy().astype("datetime64[D]"), delay)
    live_a = live_on_day(f, a_day, air, key, m)
    out = pd.DataFrame({"a": a_day, "s": s, "live_a": live_a})
    out["age"] = (f["date"].to_numpy().astype("datetime64[D]") - a_day).astype("timedelta64[D]").astype(float)
    out["x"] = out["s"] - out["live_a"]
    out["applies"] = np.isfinite(out["x"]) & np.isfinite(out["age"])
    return out


# --------------------------------------------------------------------------------------------- stages
def cmd_read(items_path: Path, prior: Path, out: Path) -> None:
    polys = sat.outlines()
    before = sat.input_hashes() | {"items": sat.sha(items_path), "prior": sat.sha(prior)}
    wt, m, f, _, _ = rows_and_air()
    good = set(polys.index[polys.geometry.buffer(-sat.SHRINK_M).area > 0])
    fr = f[f["wb_id"].isin(good)]
    win = fr.groupby(["wb_id", "year"])["date"].max().reset_index()
    items = {x["id"]: x for x in json.loads(items_path.read_text())}
    ll = polys.to_crs(4326)
    from shapely.geometry import shape
    it = [x for x in items.values() if x["cc"] is not None and float(x["cc"]) < sat.FULL_CLOUD and x.get("epsg")
          and x.get("transform") and 5 <= int(x["date"][5:7]) <= 9]
    by_year: dict[int, list] = {}
    for x in it:
        by_year.setdefault(int(x["date"][:4]), []).append((x["date"], x["id"], shape(x["footprint"])))
    cands = []
    for r in win.itertuples():
        end = (r.date - pd.Timedelta(days=DELAY)).strftime("%Y-%m-%d")
        g = ll.geometry[r.wb_id]
        cands += [(sid, r.wb_id) for day, sid, fp in by_year.get(int(r.year), [])
                  if f"{r.year}-05-01" <= day <= end and fp.contains(g)]
    done = pd.read_parquet(prior)
    seen = set(zip(done["scene"], done["wb_id"]))
    new = [c for c in cands if c not in seen]
    plan = {"lake_seasons": int(len(win)), "candidates": len(cands), "already_read": len(cands) - len(new),
            "new": len(new), "scenes": len({s for s, _ in new})}
    print(json.dumps(plan), flush=True)
    net = sat.Net(out / "ledger.jsonl", max_requests=MAX_REQUESTS_PER_RUN, max_bytes=MAX_BYTES_PER_RUN,
                  max_requests_total=MAX_REQUESTS_TOTAL, max_bytes_total=MAX_BYTES_TOTAL)
    t0 = time.monotonic()
    rows, stopped = sat.run_reads(net, items, new, polys, sorted(good))
    pd.DataFrame(rows).to_parquet(out / "readings_l4.parquet")
    after = sat.input_hashes() | {"items": sat.sha(items_path), "prior": sat.sha(prior)}
    assert after == before, "an input changed during the run"
    summ = plan | {"rows": len(rows), "readings": int(sum(r.get("reading") is not None for r in rows)),
                   "stopped": stopped, "wall_s": round(time.monotonic() - t0, 1), **net.summary(), "inputs": before}
    (out / "read_summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps({k: v for k, v in summ.items() if k != "inputs"}))


def score_block(sc: pd.DataFrame, live: np.ndarray, l4: np.ndarray, mask: np.ndarray, gate: bool, draws: int) -> dict:
    t = sc["temp"].to_numpy(float)
    errs = {"live": dl.shown(live) - t, "L4": dl.shown(l4) - t}
    m = np.asarray(mask, bool)
    return dl.block(sc[m], {k: e[m] for k, e in errs.items()}, {"L4": "live"}, gate, draws)


def run_variant(f, rd, air, key, m, delay: int, draws: int, linked: dict) -> tuple[dict, pd.DataFrame]:
    p = prepare(f, rd, air, key, m, delay)
    year = f["year"].to_numpy()
    r = f["temp"].to_numpy(float) - f["live"].to_numpy(float)
    l4, used, fits = chain(year, p["applies"].to_numpy(), r, p["x"].to_numpy(float), p["age"].to_numpy(float),
                           f["live"].to_numpy(float))
    sc_mask = year >= SCORE_FROM
    sc = f[sc_mask].reset_index(drop=True)
    live, l4s, usedS = f["live"].to_numpy(float)[sc_mask], l4[sc_mask], used[sc_mask]
    res: dict = {"delay_days": delay, "scored_rows": int(len(sc)), "applying_rows": int(usedS.sum()),
                 "applying_lakes": int(sc.loc[usedS, "group"].nunique()),
                 "rows_with_reading_any_year": int(p["applies"].sum()), "fits": fits}
    res["applies"] = score_block(sc, live, l4s, usedS, True, draws)
    res["applies_large"] = score_block(sc, live, l4s, usedS & sc["band"].eq("1 km2 and over").to_numpy(), True, draws)
    res["applies_2023_26"] = score_block(sc, live, l4s, usedS & sc["year"].gt(dl.LIVE_TRAINED_TO).to_numpy(), True, draws)
    res["linked_applies"] = score_block(sc, live, l4s, usedS & sc["group"].isin(list(linked)).to_numpy(), False, draws)
    res["all_rows"] = score_block(sc, live, l4s, np.ones(len(sc), bool), True, draws)
    a = res["applies"].get("stats")
    if a is None:
        res["verdict"] = {"passes": False, "verdict": "too few to judge"}
    else:
        large = res["applies_large"].get("stats")
        res["verdict"] = dl.verdict(dl.arm_view(a, "L4"), None if large is None else dl.arm_view(large, "L4"),
                                    dl.arm_view(res["applies_2023_26"]["stats"], "L4"))
    if res["linked_applies"].get("stats"):
        res["linked_verdict"] = dl.linked_verdict(dl.arm_view(res["linked_applies"]["stats"], "L4"))
    t = sc["temp"].to_numpy(float)
    ps = p[sc_mask].reset_index(drop=True)
    e_l, e_4 = dl.shown(live) - t, dl.shown(l4s) - t
    res["explore"] = {
        "by_age": {f"{lo}-{hi}": {"live": dl.c1.stats(e_l[mm]), "L4": dl.c1.stats(e_4[mm])}
                   for lo, hi in AGE_BINS if (mm := usedS & ps["age"].between(lo, hi).to_numpy()).sum()},
        "by_band": {b: {"live": dl.c1.stats(e_l[mm]), "L4": dl.c1.stats(e_4[mm])}
                    for b in ("under 1 km2", "1 km2 and over", "unknown") if (mm := usedS & sc["band"].eq(b).to_numpy()).sum()},
        "by_year": {int(y): {"rows": int(mm.sum()), "live": dl.c1.stats(e_l[mm]), "L4": dl.c1.stats(e_4[mm])}
                    for y in sorted(set(sc["year"])) if (mm := usedS & sc["year"].eq(y).to_numpy()).sum()},
        "x_corr_with_residual": float(np.corrcoef(ps.loc[usedS, "x"], (t - live)[usedS])[0, 1]) if usedS.sum() > 2 else None,
    }
    res["linked_each"] = {}
    for g, name in sorted(linked.items(), key=lambda kv: kv[1]):
        mm = usedS & sc["group"].eq(g).to_numpy()
        res["linked_each"][name] = {"rows": int(sc["group"].eq(g).sum()), "applying": int(mm.sum()),
                                    **({"live": dl.c1.stats(e_l[mm]), "L4": dl.c1.stats(e_4[mm])} if mm.any() else {})}
    pred = pd.DataFrame({"row": np.flatnonzero(sc_mask), "live": live, "L4": l4s, "applies": usedS,
                         "a": ps["a"], "age": ps["age"], "x": ps["x"]})
    return res, pred


def cmd_score(prior: list[Path], out: Path, draws: int) -> dict:
    before = sat.input_hashes() | {str(p): sat.sha(p) for p in prior if p.exists()}
    wt, m, f, air, key = rows_and_air()
    rd = lake_readings(prior)
    linked = dl.linked_lakes()
    res = {"statement": STATEMENT_COMMIT, "draws": draws, "readings_lake_days": int(len(rd)),
           "readings_lakes": int(rd["wb_id"].nunique()), "inputs_before": before}
    own = live_on_day(f, f["date"].to_numpy().astype("datetime64[D]"), air, key, m)
    res["rebuild_check_max_abs_diff"] = float(np.nanmax(np.abs(own - f["live"].to_numpy(float))))
    res["rebuild_check_missing"] = int(np.isnan(own).sum())
    res["primary"], pred = run_variant(f, rd, air, key, m, DELAY, draws, linked)
    res["slow_delay"], _ = run_variant(f, rd, air, key, m, DELAY_SLOW, draws, linked)
    after = sat.input_hashes() | {str(p): sat.sha(p) for p in prior if p.exists()}
    assert after == before, "an input changed during the run"
    res["inputs_after"] = after
    pred.to_parquet(out / "pred_l4.parquet")
    SCORE_OUT.write_text(json.dumps(dl.jsonable(res), indent=1) + "\n")
    v = res["primary"]
    print(json.dumps(dl.jsonable({"applying_rows": v["applying_rows"], "applying_lakes": v["applying_lakes"],
                                  "verdict": v["verdict"], "stats": v["applies"].get("stats"),
                                  "slow_verdict": res["slow_delay"]["verdict"]})))
    return res


def cmd_explore(prior: list[Path], draws: int) -> dict:
    """Exploratory, chosen after the score was seen: the constant alone (w = 0), the rule with shorter delays than any
    the catalogue gives, and how the satellite gap relates to the estimate's error by the reading's age."""
    wt, m, f, air, key = rows_and_air()
    rd = lake_readings(prior)
    year = f["year"].to_numpy()
    r = f["temp"].to_numpy(float) - f["live"].to_numpy(float)
    live = f["live"].to_numpy(float)
    t = f["temp"].to_numpy(float)
    out: dict = {"label": "exploratory, chosen after the score was seen; development evidence"}

    def summary(l4v, used):
        mm = used & (year >= SCORE_FROM)
        e_l, e_4 = dl.shown(live[mm]) - t[mm], dl.shown(l4v[mm]) - t[mm]
        st = dl.wd.two_way(f.loc[mm, "group"], dl.c1.blocks_of(f.loc[mm, "date"]), {"live": e_l, "L4": e_4},
                           {"L4": "live"}, draws=draws, seed=dl.SEED)
        return {"rows": int(mm.sum()), "lakes": int(f.loc[mm, "group"].nunique()), "diff": st["L4-live"],
                "rmse_live": st["live"]["rmse"], "rmse_L4": st["L4"]["rmse"]}

    for dly in EXPLORE_DELAYS:
        p = prepare(f, rd, air, key, m, dly)
        ap, x, age = p["applies"].to_numpy(), p["x"].to_numpy(float), p["age"].to_numpy(float)
        l4v, used, fits = chain(year, ap, r, x, age, live)
        row = {"rule": summary(l4v, used), "fits_2026": fits.get(SHOWN_LAST)}
        if dly == DELAY:
            l0, u0, _ = chain(year, ap, r, x, age, live, ws=(0.0,))
            row["constant_only"] = summary(l0, u0)
        mm = ap & (year >= SHOWN_FIRST)
        row["corr_x_residual_by_age"] = {
            f"{lo}-{hi}": {"rows": int(k.sum()), "corr": float(np.corrcoef(x[k], r[k])[0, 1])}
            for lo, hi in ((0, 5), (6, 11), (12, 20), (21, 30), (31, 45), (46, 60))
            if (k := mm & (age >= lo) & (age <= hi)).sum() > 20}
        out[f"delay_{dly}"] = row
    EXPLORE_OUT.write_text(json.dumps(dl.jsonable(out), indent=1) + "\n")
    print(json.dumps(dl.jsonable(out))[:3000])
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["read", "score", "explore"])
    ap.add_argument("--items", type=Path)
    ap.add_argument("--prior", type=Path, action="append", default=[])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--draws", type=int, default=dl.DRAWS)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    if a.stage == "read":
        cmd_read(a.items, a.prior[0], a.out)
    elif a.stage == "explore":
        cmd_explore(a.prior, a.draws)
    else:
        cmd_score(a.prior, a.out, a.draws)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
