"""C4's steps that read samples, spill files and models (docs/COASTAL-C4-PLUME-STATEMENT-2026-12.md). The model itself
is sea_plume.py; run the steps through it. No request anywhere."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score as auc

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "scripts" / "coastal_baselines"))
import backtest as bt  # noqa: E402
import c1  # noqa: E402
import fit as c1fit  # noqa: E402
import sea_plume as sp  # noqa: E402
import spills  # noqa: E402

HELD_2026 = ("South West", "Wessex", "Yorkshire")
PRIMARY = "enterococci"
DOSE = f"dose_t{sp.T90_H:g}"
VARIANTS = {"C4": DOSE, "S": "straight", **{f"C4_t{t:g}": f"dose_t{t:g}" for t in sp.T90_SENSITIVITY}}


def key(site_id: pd.Series, time: pd.Series) -> pd.Series:
    """A sample's key for joining doses: site and UTC minute."""
    t = pd.DatetimeIndex(time).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M")
    return site_id.astype(str).to_numpy() + "|" + np.asarray(t)


def english_sites() -> pd.DataFrame:
    st = pd.read_csv(c1fit.SITES)
    return st[st["lat"].notna() & st["lon"].notna()].reset_index(drop=True)


# ------------------------------------------------------------------ non-outcome checks
def do_check(a) -> int:
    """How well the tide alone stands in for the sea model's own current, read from currents and positions only:
    (1) the tide fitted before 1 August 2025 against the model's current in August and September 2025, at each counted
    outfall's square; (2) water followed for 48 hours on the tide and on the model's hourly current, from the same
    outfalls and hours in July and September 2025: how far apart, and whether both say it came near the same beaches."""
    field = sp.Field.load(a.out / "field.npz")
    before, _ = sp.build_field(a.currents, np.datetime64("2025-08-01"))
    st = english_sites()
    pos = ea_positions(a.main)
    outf = sp.counted_outfalls(field, pos, st[["site_id", "lat", "lon"]])
    res = {"outfalls": int(len(outf))}
    # (1) skill on held-back hours
    r2 = []
    for stem in sorted({f.name.rsplit("_", 1)[0] for f in a.currents.glob("cur_*_2025.npz")}):
        d = np.load(a.currents / f"{stem}_2025.npz")
        t = d["time"].astype("datetime64[s]")
        late = t >= np.datetime64("2025-08-01")
        la, lo = d["latitude"], d["longitude"]
        inside = outf[(outf["rel_lat"] >= la[0]) & (outf["rel_lat"] <= la[-1]) & (outf["rel_lon"] >= lo[0]) & (outf["rel_lon"] <= lo[-1])]
        for o in inside.itertuples():
            i, j = int(np.argmin(np.abs(la - o.rel_lat))), int(np.argmin(np.abs(lo - o.rel_lon)))
            u, v = d["uo"][late, i, j], d["vo"][late, i, j]
            ok = np.isfinite(u) & np.isfinite(v)
            if ok.sum() < 500:
                continue
            gi, gj = (np.rint(before.index(o.rel_lat, o.rel_lon))).astype(int)
            b = sp.basis(sp.hours_since_t0(t[late][ok]))
            pu, pv = b @ before.cu[gi, gj], b @ before.cv[gi, gj]
            ss = ((u[ok] - pu) ** 2 + (v[ok] - pv) ** 2).sum()
            tot = ((u[ok] - u[ok].mean()) ** 2 + (v[ok] - v[ok].mean()) ** 2).sum()
            r2.append(1 - ss / tot)
    r2 = np.array(sorted(set(np.round(r2, 6))))
    res["skill_held_back"] = {"squares": int(len(r2)), "median_r2": float(np.median(r2)),
                              "share_r2_over_0.7": float((r2 >= 0.7).mean()), "share_r2_under_0.5": float((r2 < 0.5).mean())}
    # (2) paths on the tide against paths on the model's hourly current
    res["paths"] = compare_paths(a.currents, field, outf, st)
    (a.out / "check.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return 0


def compare_paths(currents: Path, field: sp.Field, outf: pd.DataFrame, st: pd.DataFrame, n: int = 600) -> dict:
    rng = np.random.default_rng(sp.SEED)
    windows = [(np.datetime64("2025-07-01"), np.datetime64("2025-07-13")), (np.datetime64("2025-09-01"), np.datetime64("2025-09-13"))]
    sea = {}
    for b in st.itertuples():
        sea[b.site_id] = field.nearest_wet(b.lat, b.lon, sp.BEACH_KM)
    sep = {h: [] for h in (6, 12, 24, 48)}
    both = tide_only = model_only = neither = 0
    left = 0
    for stem in sorted({f.name.rsplit("_", 1)[0] for f in currents.glob("cur_*_2025.npz")}):
        d = np.load(currents / f"{stem}_2025.npz")
        la, lo = d["latitude"], d["longitude"]
        box = sp.Field(np.zeros((len(la), len(lo), sp.NB), np.float32), np.zeros((len(la), len(lo), sp.NB), np.float32),
                       np.isfinite(d["uo"]).mean(0) > sp.WET_SHARE, float(la[0]), float(lo[0]),
                       float(np.diff(la).mean()), float(np.diff(lo).mean()))
        inside = outf[(outf["rel_lat"] > la[2]) & (outf["rel_lat"] < la[-3]) & (outf["rel_lon"] > lo[2]) & (outf["rel_lon"] < lo[-3])]
        if not len(inside):
            continue
        t = d["time"].astype("datetime64[s]")
        th = sp.hours_since_t0(t)
        U, V = np.nan_to_num(d["uo"]).astype(np.float32), np.nan_to_num(d["vo"]).astype(np.float32)

        def model_uv(h, th=th, U=U, V=V):
            k = int(np.clip(np.searchsorted(th, h, "right") - 1, 0, len(th) - 2))
            f = float(np.clip(h - th[k], 0, 1))
            return (1 - f) * U[k] + f * U[k + 1], (1 - f) * V[k] + f * V[k + 1]

        picks = max(1, round(n * len(inside) / len(outf)))
        for _ in range(picks):
            o = inside.iloc[rng.integers(len(inside))]
            w0, w1 = windows[rng.integers(2)]
            h0 = float(sp.hours_since_t0([w0 + np.timedelta64(int(rng.integers(0, (w1 - w0).astype(int) * 24)), "h")])[0])
            pa = np.array([o.rel_lat]), np.array([o.rel_lon])
            pb = np.array([o.rel_lat]), np.array([o.rel_lon])
            near_a, near_b = set(), set()
            for k in range(1, 49):
                for s in range(4):
                    tt = h0 + k - 1 + s * 0.25
                    pa = sp.step(field, *pa, tt, 900.0, 0.0, rng)
                    pb = sp.step(box, *pb, tt, 900.0, 0.0, rng, uv=model_uv)
                for b in o.beaches:
                    q = sea.get(b)
                    if q is None:
                        continue
                    if sp.km(q[0], q[1], pa[0], pa[1])[0] <= sp.ARRIVE_KM:
                        near_a.add(b)
                    if sp.km(q[0], q[1], pb[0], pb[1])[0] <= sp.ARRIVE_KM:
                        near_b.add(b)
                if k in sep:
                    sep[k].append(float(sp.km(pa[0][0], pa[1][0], pb[0], pb[1])[0]))
            edge = not (la[1] < pb[0][0] < la[-2] and lo[1] < pb[1][0] < lo[-2])
            left += edge
            for b in o.beaches:
                if sea.get(b) is None:
                    continue
                x, y = b in near_a, b in near_b
                both += x and y
                tide_only += x and not y
                model_only += y and not x
                neither += not x and not y
    q = lambda v: {"median_km": float(np.median(v)), "p75_km": float(np.percentile(v, 75)), "n": len(v)}  # noqa: E731
    return {"separation": {f"{h}h": q(v) for h, v in sep.items()}, "ended_near_box_edge": int(left),
            "outfall_beach_pairs": {"both_near": both, "tide_only_near": tide_only, "model_only_near": model_only,
                                    "neither": neither},
            "of_model_near_tide_also": both / max(both + model_only, 1), "of_tide_near_model_also": both / max(both + tide_only, 1)}


# ------------------------------------------------------------------ doses (no count is read)
def ea_positions(main: Path) -> pd.DataFrame:
    files = sorted((main / "processed").glob("ea_events_*.parquet"))
    p = pd.concat([pd.read_parquet(f, columns=["site_id", "lat", "lon"]) for f in files]).dropna()
    p = p.groupby("site_id")[["lat", "lon"]].median().reset_index().rename(columns={"site_id": "id"})
    return p


def ea_events(main: Path) -> pd.DataFrame:
    files = sorted((main / "processed").glob("ea_events_*.parquet"))
    ev = pd.concat([pd.read_parquet(f, columns=["site_id", "event_start", "event_end"]) for f in files], ignore_index=True)
    ev = ev.dropna().rename(columns={"site_id": "id", "event_start": "start", "event_end": "end"})
    return ev[ev["end"] > ev["start"]]


def company_positions(ev: pd.DataFrame) -> pd.DataFrame:
    return ev.groupby("id")[["lat", "lon"]].median().reset_index()


def sample_times(a) -> dict[str, pd.DataFrame]:
    """The samples each part needs doses for: site, time and key, no count. Both determinands' rows."""
    st = english_sites()
    company = st.set_index("site_id")["company"].fillna("")
    raw = pd.read_parquet(c1fit.SAMPLES, columns=["site_id", "time", "year", "month"])
    raw = raw[raw["month"].isin(c1.MONTHS)]
    old = bt.backtest_rows(a.fetch)[0][["site_id", "time", "year", "month"]]
    old = old[old["year"].isin((2020, 2021))]
    out = {"fit": raw[raw["year"].isin(sp.FIT_YEARS)]}
    both = pd.concat([old, raw[raw["year"].isin((2022, 2023))]], ignore_index=True)
    both["company"] = both["site_id"].map(company).fillna("")
    for name, spec in spills.HELD.items():
        out[name] = both[both["company"].str.contains(name) & both["year"].isin(spec["years"])]
    r26 = raw[raw["year"] == 2026].copy()
    r26["company"] = r26["site_id"].map(company).fillna("")
    for name in HELD_2026:
        out[f"{name} 2026"] = r26[r26["company"].str.contains(name)]
    for k, df in out.items():
        df = df.drop_duplicates(["site_id", "time"]).reset_index(drop=True)
        df["sample_key"] = key(df["site_id"], df["time"])
        out[k] = df.drop_duplicates("sample_key").reset_index(drop=True)
    return out


def do_features(a) -> int:
    field = sp.Field.load(a.out / "field.npz")
    st = english_sites()
    parts = sample_times(a)
    inputs = {}
    frames, info = [], {}
    for name, sm in parts.items():
        if name == "fit":
            ev, pos = ea_events(a.main), ea_positions(a.main)
            inputs["ea_events"] = {f.name: sp.sha256(f) for f in sorted((a.main / "processed").glob("ea_events_*.parquet"))}
        elif name.endswith(" 2026"):
            f = a.edm2026 / f"{name[:-5].replace(' ', '_')}_2026.parquet"
            ev = pd.read_parquet(f).dropna()
            ev = ev[ev["end"] > ev["start"]]
            pos = company_positions(ev)
            inputs[f.name] = sp.sha256(f)
        else:
            spec = spills.HELD[name]
            ev = spills.events(a.edm, spec)
            pos = company_positions(ev)
            inputs[spec["file"]] = sp.sha256(a.edm / spec["file"])
        t0 = datetime.now(UTC)
        res, i = sp.doses(field, ev[["id", "start", "end"]], pos, sm[["sample_key", "site_id", "time"]], st)
        i["seconds"] = round((datetime.now(UTC) - t0).total_seconds(), 1)
        res["part"] = name
        frames.append(res)
        info[name] = i
        print(name, json.dumps(i), flush=True)
    df = pd.concat(frames, ignore_index=True)
    f = a.out / "features.parquet"
    df.to_parquet(f, index=False)
    info["inputs_sha256"] = {**inputs, "field.npz": sp.sha256(a.out / "field.npz"), "samples.parquet": sp.sha256(c1fit.SAMPLES)}
    info["features_sha256"] = sp.sha256(f)
    (a.out / "features.json").write_text(json.dumps(info, indent=1))
    return 0


# ------------------------------------------------------------------ fit and the one read
def design(p_base: np.ndarray, x: np.ndarray) -> np.ndarray:
    p = np.clip(p_base, 1e-6, 1 - 1e-6)
    return np.c_[np.log(p / (1 - p)), np.log1p(x)]


def joined(df: pd.DataFrame, feats: pd.DataFrame, parts) -> pd.DataFrame:
    f = feats[feats["part"].isin(parts)].drop_duplicates("sample_key").set_index("sample_key")
    df = df.copy()
    df["sample_key"] = key(df["site_id"], df["time"])
    missing = ~df["sample_key"].isin(f.index)
    if missing.any():
        raise SystemExit(f"{int(missing.sum())} rows have no dose; first {df.loc[missing, 'sample_key'].iloc[0]}")
    for col in [*{v for v in VARIANTS.values()}, "sea_square", "outfalls_in_range"]:
        df[col] = df["sample_key"].map(f[col]).to_numpy()
    return df


def do_fit(a) -> int:
    if FROZEN().exists():
        print(f"{FROZEN()} exists. The fit is frozen once.", file=sys.stderr)
        return 2
    feats = pd.read_parquet(a.out / "features.parquet")
    raw = pd.read_parquet(c1fit.SAMPLES)
    raw = raw[raw["year"].isin(sp.FIT_YEARS) & raw["month"].isin(c1.MONTHS)]
    models, fit_info = {}, {}
    for which, b in spills.BASES.items():
        df = spills.with_features(spills.rows_for(raw, which), a.rain, sp.FIT_YEARS, which)
        df = joined(df[spills.covered(df)].reset_index(drop=True), feats, ("fit",))
        p = bt.predictions(df, spills.base(which), b["target"])["C1"]
        y = df[b["target"]].to_numpy()
        models[which] = {name: c1fit.fit(design(p, df[col].to_numpy()), y) for name, col in VARIANTS.items()}
        fit_info[which] = {"rows": int(len(df)), "sites": int(df["site_id"].nunique()), "exceedances": int(y.sum()),
                           "rows_with_dose": int((df[DOSE] > 0).sum()), "rows_with_straight": int((df["straight"] > 0).sum()),
                           "rows_without_sea_square": int((~df["sea_square"].astype(bool)).sum())}
    frozen = {"schema": "coastal-c4-frozen", "version": 1, "statement": "docs/COASTAL-C4-PLUME-STATEMENT-2026-12.md",
              "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"), "code_commit": sp.commit(),
              "fit_years": list(sp.FIT_YEARS), "features": ["logit(base chance)", "log1p(feature)"], "variants": VARIANTS,
              "model": {"t90_h": sp.T90_H, "window_h": sp.WINDOW_H, "arrive_km": sp.ARRIVE_KM, "range_km": sp.RANGE_KM,
                        "outfall_km": sp.OUTFALL_KM, "beach_km": sp.BEACH_KM, "particles": sp.PARTICLES,
                        "step_min": sp.STEP_MIN, "diffusion_m2s": sp.DIFFUSION_M2S, "straight_km": sp.S_KM},
              "bases": {k: {"file": v["file"].name, "sha256": v["sha"], "target": v["target"]} for k, v in spills.BASES.items()},
              "models": models, "fit": fit_info,
              "features_file": {"sha256": sp.sha256(a.out / "features.parquet")},
              "samples": {"file": "data/research/coastal/samples.parquet", "sha256": c1.sha256(c1fit.SAMPLES)}}
    FROZEN().write_bytes(c1.canonical(frozen))
    print(json.dumps({"frozen": str(FROZEN()), "sha256": c1.sha256(FROZEN()), "fit": fit_info,
                      "models": {k: {n: [round(x, 3) for x in c] for n, c in v.items()} for k, v in models.items()}}, indent=1))
    return 0


def FROZEN() -> Path:  # noqa: N802
    return sp.FROZEN


def weeks(df: pd.DataFrame) -> list[np.ndarray]:
    iso = pd.DatetimeIndex(df["time"]).tz_convert("UTC").isocalendar()
    w, _ = pd.factorize(iso["year"].astype(str).to_numpy() + "-" + iso["week"].astype(str).to_numpy())
    return [np.flatnonzero(w == k) for k in range(w.max() + 1)]


def compare(df: pd.DataFrame, y: np.ndarray, p1: np.ndarray, p2: np.ndarray, seed: int) -> dict:
    """p2 against p1: AUC and Brier differences, 95% percentile intervals over whole ISO weeks."""
    out = {"rows": int(len(df)), "exceedances": int(y.sum()), "sites": int(df["site_id"].nunique())}
    if y.sum() < 5 or y.sum() == len(y):
        return out
    members = weeks(df)
    rng = np.random.default_rng(seed)
    da, db = [], []
    for _ in range(sp.BOOT):
        idx = np.concatenate([members[w] for w in rng.integers(0, len(members), len(members))])
        yy = y[idx]
        if yy.sum() == 0 or yy.sum() == len(yy):
            continue
        da.append(auc(yy, p2[idx]) - auc(yy, p1[idx]))
        db.append(c1.brier(p2[idx], yy) - c1.brier(p1[idx], yy))
    q = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]  # noqa: E731
    out.update(weeks=len(members), auc_1=float(auc(y, p1)), auc_2=float(auc(y, p2)),
               auc_difference=float(auc(y, p2) - auc(y, p1)), auc_interval=q(da),
               brier_difference=float(c1.brier(p2, y) - c1.brier(p1, y)), brier_interval=q(db))
    return out


def gap(df: pd.DataFrame, y: np.ndarray, p: np.ndarray, seed: int) -> dict:
    """Mean (seen minus base chance) over rows the plume reached, minus the same over the rest; week bootstrap."""
    hit = (df[DOSE] > 0).to_numpy()
    res = y - p
    members = weeks(df)
    rng, out = np.random.default_rng(seed), []
    for _ in range(sp.BOOT):
        idx = np.concatenate([members[w] for w in rng.integers(0, len(members), len(members))])
        s = hit[idx]
        if s.any() and not s.all():
            out.append(res[idx][s].mean() - res[idx][~s].mean())
    tab = {n: {"rows": int(m.sum()), "expected": float(p[m].mean()) if m.any() else None, "seen": float(y[m].mean()) if m.any() else None}
           for n, m in (("not_reached", ~hit), ("reached", hit))}
    return {"gap": float(res[hit].mean() - res[~hit].mean()) if hit.any() else None,
            "interval": [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))] if out else None, "table": tab}


def held_rows(a, which: str) -> pd.DataFrame:
    st = english_sites()
    company = st.set_index("site_id")["company"].fillna("")
    old = spills.held_rows(a, which)
    old = spills.with_features(old, a.rain, (2020, 2021, 2022, 2023), which)
    old = old[spills.covered(old)].reset_index(drop=True)
    old["part"] = [next(n for n in spills.HELD if n in c) for c in old["company"]]
    raw = pd.read_parquet(c1fit.SAMPLES)
    raw = raw[(raw["year"] == 2026) & raw["month"].isin(c1.MONTHS)]
    raw = raw[raw["site_id"].map(company).fillna("").str.contains("|".join(HELD_2026))]
    new = spills.with_features(spills.rows_for(raw, which), a.rain, (2026,), which)
    new = new[spills.covered(new)].reset_index(drop=True)
    new["company"] = new["site_id"].map(company)
    new["part"] = [next(f"{n} 2026" for n in HELD_2026 if n in c) for c in new["company"]]
    cols = [c for c in old.columns if c in new.columns]
    return pd.concat([old[cols], new[cols]], ignore_index=True)


def do_read(a) -> int:
    OUT = sp.OUT
    reads = OUT / "reads.jsonl"
    if reads.exists() and reads.read_text().strip():
        print("A read is already logged. C4 is scored once.", file=sys.stderr)
        return 2
    got = c1.sha256(FROZEN())
    if got != a.sha:
        print(f"Frozen file hash {got} is not {a.sha}. Stopped.", file=sys.stderr)
        return 3
    frozen = json.loads(FROZEN().read_text())
    if sp.sha256(a.out / "features.parquet") != frozen["features_file"]["sha256"]:
        print("features.parquet is not the file the fit was frozen with. Stopped.", file=sys.stderr)
        return 3
    feats = pd.read_parquet(a.out / "features.parquet")
    OUT.mkdir(parents=True, exist_ok=True)
    with reads.open("a") as f:
        f.write(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": sp.commit(), "frozen_sha256": got}) + "\n")
    res = {"read_at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": sp.commit(), "frozen_sha256": got,
           "models": frozen["models"]}
    for k, which in enumerate((PRIMARY, "ecoli")):
        b = spills.BASES[which]
        df = held_rows(a, which)
        df = joined(df, feats, tuple(df["part"].unique()))
        p1 = bt.predictions(df, spills.base(which), b["target"])["C1"]
        y = df[b["target"]].to_numpy()
        pr = {n: c1.predict(frozen["models"][which][n], design(p1, df[col].to_numpy())) for n, col in VARIANTS.items()}
        seed = sp.SEED + 100 * k
        part = {"all": compare(df, y, p1, pr["C4"], seed), "C4_minus_S": compare(df, y, pr["S"], pr["C4"], seed + 1),
                "S": compare(df, y, p1, pr["S"], seed + 2), "gap": gap(df, y, p1, seed + 3),
                "rows_with_dose": int((df[DOSE] > 0).sum()), "rows_with_straight": int((df["straight"] > 0).sum()),
                "rows_without_sea_square": int((~df["sea_square"].astype(bool)).sum())}
        for j, t in enumerate(sp.T90_SENSITIVITY):
            part[f"C4_t{t:g}"] = compare(df, y, p1, pr[f"C4_t{t:g}"], seed + 4 + j)
        for j, name in enumerate(sorted(df["part"].unique())):
            m = (df["part"] == name).to_numpy()
            part[name] = compare(df[m].reset_index(drop=True), y[m], p1[m], pr["C4"][m], seed + 10 + j)
        res[which] = part
    main = res[PRIMARY]["all"]
    res["verdict"] = ("could not judge" if main["exceedances"] < sp.MIN_EVENTS
                      else "pass" if main["auc_interval"][0] > 0 else "not shown")
    (OUT / "result.json").write_bytes(c1.canonical(res))
    print(json.dumps({"verdict": res["verdict"], "primary": main, "C4_minus_S": res[PRIMARY]["C4_minus_S"],
                      "gap": res[PRIMARY]["gap"], "ecoli": res["ecoli"]["all"]}, indent=1))
    return 0


def do_diagnose(a) -> int:
    """After the read: where the plume reached samples, and what those samples showed against C1e. Writes
    docs/coastal-c4/diagnosis.json. Refuses to run before the read is logged."""
    reads = sp.OUT / "reads.jsonl"
    if not (reads.exists() and reads.read_text().strip()):
        print("No read is logged. The diagnosis follows the read.", file=sys.stderr)
        return 2
    frozen = json.loads(FROZEN().read_text())
    feats = pd.read_parquet(a.out / "features.parquet")
    b = spills.BASES[PRIMARY]
    df = held_rows(a, PRIMARY)
    df = joined(df, feats, tuple(df["part"].unique()))
    p1 = bt.predictions(df, spills.base(PRIMARY), b["target"])["C1"]
    df["c1e"], df["y"] = p1, df[b["target"]].to_numpy()
    df["c4e"] = c1.predict(frozen["models"][PRIMARY]["C4"], design(p1, df[DOSE].to_numpy()))
    hit = df[df[DOSE] > 0]
    names = english_sites().set_index("site_id")["name"]
    by_beach = (hit.groupby("site_id").agg(rows=("y", "size"), over=("y", "sum"), expected=("c1e", "sum"),
                                           mean_dose=(DOSE, "mean"))
                .sort_values("rows", ascending=False).reset_index())
    by_beach["name"] = by_beach["site_id"].map(names)
    bands = pd.cut(df[DOSE], [-1, 0, 0.1, 0.5, 2, np.inf], labels=["0", "0-0.1", "0.1-0.5", "0.5-2", "over 2"])
    tab = df.groupby(bands, observed=True).agg(rows=("y", "size"), over=("y", "sum"), expected=("c1e", "sum")).reset_index()
    top = df.sort_values(DOSE, ascending=False).head(25)
    out = {"rows": int(len(df)), "rows_reached": int(len(hit)), "over_185_reached": int(hit["y"].sum()),
           "expected_by_c1e_reached": float(hit["c1e"].sum()),
           "by_dose_band": tab.astype({"rows": int, "over": int}).to_dict("records"),
           "beaches_reached": by_beach.head(30).to_dict("records"),
           "highest_doses": [{"site": names.get(r.site_id, r.site_id), "time": str(r.time), "part": r.part,
                              "dose": round(float(r[DOSE]), 3),
                              "enterococci": r.ecoli, "over_185": int(r.y), "c1e": round(float(r.c1e), 4)}
                             for _, r in top.iterrows()]}
    (sp.OUT / "diagnosis.json").write_bytes(c1.canonical(out))
    print(json.dumps({k: v for k, v in out.items() if k != "beaches_reached"}, indent=1, default=str))
    return 0
