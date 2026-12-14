"""TANK: a storm-tank term for the spill model (register row LEDGER). Statement, pushed before any chance or held-out
label: docs/TANK-SPILL-VARIANT-2026-12.md (commit d67f8cc2).

tank-v1: logit(q) = logit(p) + T * (a + b * z). p is production's lead-0 calibrated chance (CATCH-SIM's Hindcast through
the season script's own Season class, called and not copied). T is 1 for a storm tank at a treatment works in the
return of the year before. z is log(1 + rain_30d) standardised on the training tank rows. Non-tank overflows keep p.

Stages, each offline, in scratch (AGENTS.md):

    DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state PYTHONPATH=src:scripts \\
        python scripts/tank_spill_variant.py prepare --cache <main checkout> --work <scratch>/work
    ... develop --work <scratch>/work
    ... freeze  --work <scratch>/work            # writes data/research/tank_spill_frozen.v1.json
    ... read    --cache <main checkout> --work <scratch>/work

Only `read` opens Thames Water's alert stream events. Every shared input is hashed before and after each stage.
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
LEDGER = REPO / "data" / "research" / "overflow_ledger.v1.json"
FROZEN = REPO / "data" / "research" / "tank_spill_frozen.v1.json"
STATEMENT, STATEMENT_COMMIT = "docs/TANK-SPILL-VARIANT-2026-12.md", "d67f8cc2"
TZ = "Europe/London"
UU, THAMES = "United Utilities", "Thames Water"
TRAIN_YEARS = (2024, 2025)
HELD = {2026: ("05-15", "08-31"), 2023: ("05-15", "09-30")}   # primary first
FIRST, LAST = "05-15", "09-30"
EDM_MIN = 90.0
P_CLIP, Z_CLIP, RIDGE = 1e-4, 3.0, 1e-3
SEED, DRAWS = 20261211, 2000
MIN_TANKS, MIN_TANK_DAYS, MIN_GAIN = 50, 30, 0.05
RAIN_CACHES = ("rain", "rain_nine", "rain_multi")
# stage 2 (statement section "Stage 2", pushed at b36cd0ff): tank-v0 on two companies' own streams, 2022-23
STAGE2_YEARS = (2022, 2023)
STAGE2_STREAMS = {"Wessex Water": "stream_events_wessex_water.parquet",
                  "Northumbrian Water": "stream_events_northumbrian_water.parquet"}
MIN2_TANKS, MIN2_TANK_DAYS, MIN2_GAIN, MIN2_CS_TANKS = 30, 50, 0.01, 10


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def is_tank(asset_type) -> np.ndarray:
    """A storm tank at a treatment works, with or without treatment, in the return's own wording, any case."""
    s = pd.Series(asset_type, dtype="object").fillna("").astype(str).str.strip().str.lower()
    return s.str.startswith("storm tank at wwtw").to_numpy()


def logit(p) -> np.ndarray:
    p = np.clip(np.asarray(p, float), P_CLIP, 1 - P_CLIP)
    return np.log(p / (1 - p))


def zscore(rain_30d, m: float, s: float) -> np.ndarray:
    return np.clip((np.log1p(np.asarray(rain_30d, float)) - m) / s, -Z_CLIP, Z_CLIP)


def adjust(p, tank, z, a: float, b: float) -> np.ndarray:
    """tank-v1's chance: production's where tank is False, else logit shifted by a + b z."""
    t = np.asarray(tank, bool)
    out = np.asarray(p, float).copy()
    x = logit(out[t]) + a + b * np.asarray(z, float)[t]
    out[t] = 1.0 / (1.0 + np.exp(-x))
    return out


def fit_offset(y, offset, X, ridge: float = RIDGE, iters: int = 50) -> np.ndarray:
    """Logistic regression with a fixed offset and a small ridge, by Newton's method. y 0/1, X (rows, k)."""
    y, off, X = np.asarray(y, float), np.asarray(offset, float), np.asarray(X, float)
    beta = np.zeros(X.shape[1])
    for _ in range(iters):
        eta = off + X @ beta
        mu = 1.0 / (1.0 + np.exp(-eta))
        g = X.T @ (y - mu) - ridge * beta
        H = (X * (mu * (1 - mu))[:, None]).T @ X + ridge * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        beta = beta + step
        if np.abs(step).max() < 1e-10:
            break
    return beta


def fit_tank(y, p, z) -> tuple[float, float]:
    """a and b on tank rows only (non-tank rows carry no information on them)."""
    a, b = fit_offset(y, logit(p), np.column_stack([np.ones(len(z)), z]))
    return float(a), float(b)


def fit_flat(y, p) -> float:
    return float(fit_offset(y, logit(p), np.ones((len(p), 1)))[0])


def brier(y, p) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def log_loss(y, p) -> float:
    p, y = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6), np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def boot_diff(cluster, y, p_new, p_old, draws: int = DRAWS, seed: int = SEED) -> dict:
    """Brier(new) - Brier(old) with a 95% percentile interval, resampling clusters (overflows or weeks). Also the
    relative gain (old - new) / old."""
    df = pd.DataFrame({"c": np.asarray(cluster), "dn": (np.asarray(p_new, float) - np.asarray(y, float)) ** 2,
                       "do": (np.asarray(p_old, float) - np.asarray(y, float)) ** 2})
    g = df.groupby("c").agg(dn=("dn", "sum"), do=("do", "sum"), n=("dn", "size"))
    dn, do, n = g["dn"].to_numpy(), g["do"].to_numpy(), g["n"].to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(draws, len(g)))
    d = (dn[idx].sum(1) - do[idx].sum(1)) / n[idx].sum(1)
    point = float((dn.sum() - do.sum()) / n.sum())
    return {"diff": point, "lo": float(np.percentile(d, 2.5)), "hi": float(np.percentile(d, 97.5)),
            "old": float(do.sum() / n.sum()), "new": float(dn.sum() / n.sum()),
            "gain_share": float((do.sum() - dn.sum()) / do.sum()) if do.sum() else None, "clusters": int(len(g))}


def offline_days(alerts: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> set[tuple[str, object]]:
    """(location, UTC date) pairs whose day overlaps an "offline start" to "offline stop" interval inside [start, end).
    alerts: columns location, kind ('offline start' / 'offline stop'), time (UTC). A start with no stop runs to end; a
    stop with no start in view counts from start."""
    a = alerts[alerts["kind"].isin(["offline start", "offline stop"])].sort_values(["location", "time"], kind="stable")
    out: set = set()

    def mark(loc, lo, hi):
        lo, hi = max(lo, start), min(hi, end)
        if hi <= lo:
            return
        for d in pd.date_range(lo.floor("D"), (hi - pd.Timedelta(seconds=1)).floor("D"), freq="D"):
            out.add((loc, d.date()))

    for loc, g in a.groupby("location", sort=False):
        opened = None
        for kind, t in zip(g["kind"], g["time"], strict=True):
            if kind == "offline start":
                opened = t if opened is None else opened
            else:
                mark(loc, start if opened is None else opened, t)
                opened = None
        if opened is not None:
            mark(loc, opened, end)
    return out


def label_days(events: pd.DataFrame, spill_days) -> set[tuple[str, object]]:
    """(site_id, date) with a spill: features.spill_days' UTC days, read as the local day of the same date."""
    d = spill_days(events[["site_id", "event_start", "event_end"]])
    return set(zip(d["site_id"], [x.date() for x in d["day"]], strict=True))


def ratio(y, p) -> float | None:
    e = float(np.sum(p))
    return float(np.sum(y)) / e if e else None


# ------------------------------------------------------------------ the run (scratch only)
def _scratch() -> Path:
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    root = Path(os.environ["DIPCAST_ROOT"]).resolve()
    assert not root.is_relative_to(REPO.resolve()), "DIPCAST_ROOT must be scratch"
    return root


def _rain_files(cache: Path, cells: list[str], tags: tuple[str, ...]) -> dict[str, Path]:
    out = {}
    for key in cells:
        for tag in tags:
            name = f"archive_{key}_{tag}.parquet"
            hit = next((cache / "data" / "cache" / c / name for c in RAIN_CACHES
                        if (cache / "data" / "cache" / c / name).is_file()), None)
            if hit is not None:
                out[name] = hit
    return out


def _hash_all(files: dict[str, Path]) -> dict[str, str]:
    return {k: sha256(p) for k, p in sorted(files.items())}


def prepare(cache: Path, work: Path, stage: int = 1) -> dict:
    root = _scratch()
    assert not root.is_relative_to(cache.resolve()), "DIPCAST_ROOT must be scratch"
    sys.path.insert(0, str(REPO / "src"))
    sys.path.insert(0, str(HERE))
    import export_overflow_ledger_season as els
    from dipcast import config
    assert config.ROOT.resolve() == root, "config is not the scratch root"
    config.PROCESSED.mkdir(parents=True, exist_ok=True)
    for n in els.COMMITTED:
        assert hashlib.md5((REPO / "data" / "processed" / n).read_bytes()).hexdigest().startswith(els.MODEL_MD5[n])
        shutil.copyfile(REPO / "data" / "processed" / n, config.PROCESSED / n)
    import lab_catch_sim as lcs
    from dipcast.ingest.rainfall import cell_key, grid_cell
    from dipcast.model.features import build_site_days, spill_days
    from dipcast.model.spill_model import SpillModel

    ledger = json.loads(LEDGER.read_text())
    o = ledger["overflows"]
    ids = list(o["site_id"])
    company = [ledger["companies"][c] for c in o["company"]]
    cl, cn = grid_cell(np.array(o["lat"], float), np.array(o["lon"], float))
    keys = [cell_key(a, b) for a, b in zip(cl, cn, strict=True)]
    events_f, _ = els._inputs(cache, ledger)
    ar_path = REPO / "data" / "processed" / "annual_returns.parquet"
    th_cells = sorted({k for k, c in zip(keys, company, strict=True) if c == THAMES})
    held_companies = {THAMES} if stage == 1 else set(STAGE2_STREAMS)
    if stage == 1:
        rain_by_year = {
            2024: _rain_files(cache, sorted(set(keys)), ("2023", "2023dec", "2024")),
            2025: _rain_files(cache, sorted(set(keys)), ("2024", "2025")),
            2023: _rain_files(cache, th_cells, ("2022", "2022dec", "2023")),
            2026: _rain_files(cache, th_cells, ("2025", "2026", "2026a")),
        }
    else:
        s2_cells = sorted({k for k, c in zip(keys, company, strict=True) if c in held_companies})
        rain_by_year = {y: _rain_files(cache, s2_cells, (str(y - 1), f"{y - 1}dec", str(y))) for y in STAGE2_YEARS}
    shared = {**{f"events/{k}": v for k, v in events_f.items()}, "annual_returns": ar_path, "ledger": LEDGER,
              **{f"model/{n}": REPO / "data" / "processed" / n for n in els.COMMITTED},
              **{f"rain/{p.parent.name}/{k}": p for d in rain_by_year.values() for k, p in d.items()}}
    before = _hash_all(shared)

    model = SpillModel.load()
    ar_all = pd.read_parquet(ar_path).dropna(subset=["site_id"])
    ar = ar_all.drop_duplicates(["site_id", "year"], keep="last").set_index(["site_id", "year"])
    Season = els._season_class(lcs)
    up_all = pd.DataFrame({"site_id": ids, "company": company, "cell_lat": cl, "cell_lon": cn, "cell": keys,
                           "weight": 0.0, "travel_h": 0.0})
    ev = pd.concat([pd.read_parquet(f, columns=["site_id", "event_start", "event_end"]).assign(company=k)
                    for k, f in events_f.items()], ignore_index=True)
    ev["event_end"] = ev["event_end"].fillna(ev["event_start"])

    frames, notes = [], {}
    for year, files in rain_by_year.items():
        up = up_all if year in TRAIN_YEARS else up_all[up_all["company"].isin(held_companies)]
        have = {k.split("_")[1] + "_" + k.split("_")[2] for k in files if k.endswith(f"_{year}.parquet")
                or (year == 2026 and k.endswith("_2026a.parquet"))}
        up = up[up["cell"].isin(have)].reset_index(drop=True)
        rain = pd.concat([pd.read_parquet(p) for p in files.values()], ignore_index=True)
        rain = rain.assign(time=rain["time"].dt.tz_convert(TZ))
        nat = Season(up, rain, model, ar)
        daily = nat.daily(1.0)
        P, _ = nat.chances(year, daily)
        grid, keep = els.season_grid(year)
        sd = build_site_days(nat.sites(year), daily, grid)
        r30 = sd.pivot(index="site_id", columns="day", values="rain_30d").reindex(index=up["site_id"], columns=grid)
        prev = ar_all[ar_all["year"] == year - 1].drop_duplicates("site_id", keep="last").set_index("site_id")
        tank = is_tank(prev["asset_type"].reindex(up["site_id"]).to_numpy())
        edm_prev = prev["edm_operational_pct"].reindex(up["site_id"]).to_numpy(float)
        n_o, n_d = len(up), int(keep.sum())
        df = pd.DataFrame({
            "year": year, "site_id": np.repeat(up["site_id"].to_numpy(), n_d),
            "company": np.repeat(up["company"].to_numpy(), n_d),
            "day": np.tile([d.date() for d in grid[keep]], n_o),
            "p": P[:, keep].ravel(), "rain_30d": r30.to_numpy(float)[:, keep].ravel(),
            "tank": np.repeat(tank, n_d), "edm_prev": np.repeat(edm_prev, n_d)})
        if year in TRAIN_YEARS:   # EA labels and the season statement's usable rule (seen seasons only)
            y0, y1 = pd.Timestamp(f"{year}-01-01", tz="UTC"), pd.Timestamp(f"{year + 1}-01-01", tz="UTC")
            s0, s1 = pd.Timestamp(f"{year}-{FIRST}", tz="UTC"), pd.Timestamp(f"{year}-{LAST}", tz="UTC")
            in_year = ev[(ev["event_start"] < y1) & (ev["event_end"] >= y0)]
            covered = set()
            for k in events_f:
                mine = in_year[in_year["company"] == k]
                if len(mine) and mine["event_start"].min() <= s0 and mine["event_end"].max() >= s1:
                    covered.add(k)
            in_year = in_year[in_year["site_id"].isin(set(up["site_id"]))]
            ret = ar_all[ar_all["year"] == year].drop_duplicates("site_id", keep="last").set_index("site_id")
            use = els.usable_records(list(up["site_id"]), list(up["company"]), covered, ret, set(in_year["site_id"]))
            lab = label_days(in_year, spill_days)
            df["usable"] = np.repeat(use, n_d)
            df["y"] = [int((s, d) in lab) for s, d in zip(df["site_id"], df["day"], strict=True)]
        frames.append(df)
        notes[str(year)] = {"overflows": n_o, "tanks": int(tank.sum()), "days": n_d,
                            "rows_with_chance": int(np.isfinite(df["p"]).sum()),
                            "cells": int(up["cell"].nunique()), "rain_files": len(files)}
        print(f"{year}: {n_o} overflows, {int(tank.sum())} tanks, {len(df)} rows")
    rows = pd.concat(frames, ignore_index=True)
    rows["day"] = rows["day"].astype(str)
    work.mkdir(parents=True, exist_ok=True)
    rows.to_parquet(work / ("rows.parquet" if stage == 1 else "rows2.parquet"), index=False)
    after = _hash_all(shared)
    assert after == before, "a shared input changed"
    meta = {"inputs": before, "inputs_unchanged": True, "fetches": 0, "seasons": notes,
            "rain_digest": hashlib.sha256("".join(f"{k}{v}" for k, v in before.items() if k.startswith("rain/"))
                                          .encode()).hexdigest()}
    (work / ("prepare.json" if stage == 1 else "prepare2.json")).write_text(json.dumps(meta, indent=1) + "\n")
    return meta


def _train(rows: pd.DataFrame) -> pd.DataFrame:
    t = rows[rows["year"].isin(TRAIN_YEARS) & (rows["company"] != UU) & rows["usable"].fillna(False).astype(bool)]
    return t[np.isfinite(t["p"]) & np.isfinite(t["rain_30d"])].copy()


def _fit(tr: pd.DataFrame) -> dict:
    tk = tr[tr["tank"]]
    lr = np.log1p(tk["rain_30d"].to_numpy(float))
    m, s = float(lr.mean()), float(lr.std())
    z = zscore(tk["rain_30d"], m, s)
    a, b = fit_tank(tk["y"], tk["p"], z)
    a0 = fit_flat(tk["y"], tk["p"])
    return {"a": a, "b": b, "m": m, "s": s, "a_flat": a0, "rows": int(len(tr)), "tank_rows": int(len(tk)),
            "tank_overflows": int(tk["site_id"].nunique()), "tank_spill_days": int(tk["y"].sum())}


def _score(df: pd.DataFrame, fz: dict) -> pd.DataFrame:
    z = zscore(df["rain_30d"], fz["m"], fz["s"])
    df = df.assign(q=adjust(df["p"], df["tank"], z, fz["a"], fz["b"]),
                   q0=adjust(df["p"], df["tank"], np.zeros(len(df)), fz["a_flat"], 0.0),
                   placebo=adjust(df["p"], ~df["tank"].to_numpy(bool), z, fz["a"], fz["b"]))
    return df


def _summary(df: pd.DataFrame) -> dict:
    out = {}
    for name, g in (("tanks", df[df["tank"]]), ("others", df[~df["tank"]]), ("all", df)):
        if not len(g):
            continue
        out[name] = {"rows": int(len(g)), "overflows": int(g["site_id"].nunique()), "spill_days": int(g["y"].sum()),
                     **{f"brier_{k}": brier(g["y"], g[c]) for k, c in (("production", "p"), ("tank_v1", "q"),
                                                                       ("tank_v0", "q0"))},
                     **{f"log_{k}": log_loss(g["y"], g[c]) for k, c in (("production", "p"), ("tank_v1", "q"))},
                     **{f"ratio_{k}": ratio(g["y"], g[c]) for k, c in (("production", "p"), ("tank_v1", "q"),
                                                                       ("tank_v0", "q0"))}}
    return out


def develop(work: Path) -> dict:
    rows = pd.read_parquet(work / "rows.parquet")
    tr = _train(rows)
    out = {}
    for fit_y, score_y in ((2024, 2025), (2025, 2024)):
        scored = []
        fits = {}
        for c in sorted(tr["company"].unique()):
            fz = _fit(tr[(tr["year"] == fit_y) & (tr["company"] != c)])
            fits[c] = {k: round(v, 4) if isinstance(v, float) else v for k, v in fz.items()}
            scored.append(_score(tr[(tr["year"] == score_y) & (tr["company"] == c)], fz))
        sc = pd.concat(scored, ignore_index=True)
        tk = sc[sc["tank"]]
        res = {"fits": fits, "pooled": _summary(sc),
               "tank_diff_overflows": boot_diff(tk["site_id"], tk["y"], tk["q"], tk["p"], draws=500),
               "by_company": {c: _summary(g).get("tanks") for c, g in sc.groupby("company")}}
        out[f"fit_{fit_y}_score_{score_y}"] = res
        t = res["pooled"]["tanks"]
        print(f"fit {fit_y} -> {score_y}: tanks Brier production {t['brier_production']:.5f} tank-v1 "
              f"{t['brier_tank_v1']:.5f} tank-v0 {t['brier_tank_v0']:.5f}; ratio {t['ratio_production']:.2f} -> "
              f"{t['ratio_tank_v1']:.2f}")
    (work / "develop.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    return out


def freeze(work: Path) -> dict:
    rows = pd.read_parquet(work / "rows.parquet")
    meta = json.loads((work / "prepare.json").read_text())
    fz = _fit(_train(rows))
    doc = {"schema": "swimsignal.tank-spill-frozen", "version": "1.0.0", "model": "tank-v1",
           "statement": STATEMENT, "statement_commit": STATEMENT_COMMIT,
           "form": "logit(q) = logit(clip(p, 1e-4, 1-1e-4)) + T * (a + b * z); z = clip((log1p(rain_30d) - m) / s, -3, 3)",
           "tank_rule": "asset_type in the return of the year before starts 'storm tank at wwtw' (any case)",
           "comparator": "production spill_model.pkl md5 808da63d + lead_calibration.json md5 9b3cc24c, lead 0",
           "params": {k: fz[k] for k in ("a", "b", "m", "s")}, "reference_tank_v0": {"a": fz["a_flat"]},
           "training": {"years": list(TRAIN_YEARS), "companies": "nine, not United Utilities",
                        **{k: fz[k] for k in ("rows", "tank_rows", "tank_overflows", "tank_spill_days")}},
           "code_sha256": sha256(Path(__file__)), "rows_sha256": sha256(work / "rows.parquet"),
           "inputs_sha256": meta["inputs"].get("annual_returns"), "rain_digest": meta["rain_digest"]}
    FROZEN.write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps(doc["params"]), doc["training"])
    return doc


def read(cache: Path, work: Path) -> dict:
    sys.path.insert(0, str(REPO / "src"))
    from dipcast.model.features import spill_days
    fz_doc = json.loads(FROZEN.read_text())
    fz = {**fz_doc["params"], "a_flat": fz_doc["reference_tank_v0"]["a"]}
    assert fz_doc["rows_sha256"] == sha256(work / "rows.parquet"), "rows differ from the frozen run"
    proc = cache / "data" / "processed"
    shared = {"api": proc / "api_events_thames_water.parquet", "alerts": proc / "thames_alerts.parquet",
              "annual_returns": REPO / "data" / "processed" / "annual_returns.parquet", "frozen": FROZEN}
    before = _hash_all(shared)
    rows = pd.read_parquet(work / "rows.parquet")
    api = pd.read_parquet(shared["api"])
    api["event_end"] = api["event_end"].fillna(api["event_start"])
    api = api.dropna(subset=["site_id"])
    al = pd.read_parquet(shared["alerts"])
    al["time"] = pd.to_datetime(al["datetime"], format="ISO8601").dt.tz_localize("UTC")
    al["kind"] = al["alertType"].str.lower().str.strip()
    al["location"] = al["permitNumber"].astype(str) + "|" + al["locationName"].astype(str)
    loc_site = api.drop_duplicates("location").set_index("location")["site_id"]
    in_stream = set(api["site_id"])
    ar = pd.read_parquet(shared["annual_returns"]).dropna(subset=["site_id"])
    out = {"statement_commit": STATEMENT_COMMIT, "frozen": fz_doc["params"], "inputs": before}
    for year, (f, l) in HELD.items():
        s0, s1 = pd.Timestamp(f"{year}-{f}", tz="UTC"), pd.Timestamp(f"{year}-{l}", tz="UTC") + pd.Timedelta(days=1)
        df = rows[(rows["year"] == year) & (rows["company"] == THAMES)].copy()
        df["date"] = pd.to_datetime(df["day"]).dt.date
        df = df[(df["date"] >= s0.date()) & (df["date"] < s1.date())]
        df = df[np.isfinite(df["p"]) & np.isfinite(df["rain_30d"])]
        df = df[df["site_id"].isin(in_stream) & (df["edm_prev"] >= EDM_MIN)]
        if year == 2023:
            own = ar[ar["year"] == 2023].drop_duplicates("site_id", keep="last").set_index("site_id")
            df = df[own["edm_operational_pct"].reindex(df["site_id"]).to_numpy(float) >= EDM_MIN]
        off = offline_days(al[(al["time"] >= s0 - pd.Timedelta(days=60)) & (al["time"] < s1)], s0, s1)
        off_site = {(loc_site.get(loc), d) for loc, d in off if loc in loc_site.index}
        n0 = len(df)
        df = df[[(s, d) not in off_site for s, d in zip(df["site_id"], df["date"], strict=True)]]
        a = api[(api["event_start"] < s1) & (api["event_end"] >= s0)]
        lab = label_days(a, spill_days)
        df["y"] = [int((s, d) in lab) for s, d in zip(df["site_id"], df["date"], strict=True)]
        df = _score(df, fz)
        tk, ot = df[df["tank"]], df[~df["tank"]]
        week = pd.to_datetime(df["day"]).dt.isocalendar().week.to_numpy()
        wk = week[df["tank"].to_numpy(bool)]
        res = {
            "window": [str(s0.date()), str((s1 - pd.Timedelta(days=1)).date())],
            "offline_rows_dropped": int(n0 - len(df)), "summary": _summary(df),
            "tank_v1_vs_production_overflows": boot_diff(tk["site_id"], tk["y"], tk["q"], tk["p"]),
            "tank_v1_vs_production_weeks": boot_diff(wk, tk["y"], tk["q"], tk["p"]),
            "tank_v0_vs_production_overflows": boot_diff(tk["site_id"], tk["y"], tk["q0"], tk["p"]),
            "placebo_others_overflows": boot_diff(ot["site_id"], ot["y"], ot["placebo"], ot["p"]),
        }
        ov, wkr, pl = res["tank_v1_vs_production_overflows"], res["tank_v1_vs_production_weeks"], res["placebo_others_overflows"]
        rp, rq = res["summary"]["tanks"]["ratio_production"], res["summary"]["tanks"]["ratio_tank_v1"]
        res["minimum_data"] = bool(tk["site_id"].nunique() >= MIN_TANKS and tk["y"].sum() >= MIN_TANK_DAYS)
        res["conditions"] = {
            "1_better_at_tanks": bool(ov["hi"] < 0 and (ov["gain_share"] or 0) >= MIN_GAIN),
            "2_weeks": bool(wkr["hi"] < 0),
            "3_tank_specific": bool((ov["gain_share"] or 0) > (pl["gain_share"] or 0)),
            "4_calibration": bool(rp and rq and abs(np.log(rq)) < abs(np.log(rp))),
        }
        out[str(year)] = res
        print(year, json.dumps(res["conditions"]), "minimum", res["minimum_data"], json.dumps(ov))
    p26, p23 = out["2026"], out["2023"]
    if not p26["minimum_data"]:
        verdict = "inconclusive"
    elif all(p26["conditions"].values()):
        verdict = "inconclusive" if p23["tank_v1_vs_production_overflows"]["lo"] > 0 else "pass"
    else:
        verdict = "fail"
    out["verdict"] = verdict
    after = _hash_all(shared)
    assert after == before, "a shared input changed"
    out["inputs_unchanged"], out["fetches"] = True, 0
    (work / "read.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print("verdict:", verdict)
    return out


def read2(cache: Path, work: Path) -> dict:
    """Stage 2: the frozen tank-v0 (and tank-v1, reported beside) on Wessex and Northumbrian 2022-23, labelled by each
    company's own event stream. Only this stage opens those streams."""
    sys.path.insert(0, str(REPO / "src"))
    from dipcast.model.features import spill_days
    fz_doc = json.loads(FROZEN.read_text())
    fz = {**fz_doc["params"], "a_flat": fz_doc["reference_tank_v0"]["a"]}
    proc = cache / "data" / "processed"
    shared = {**{c: proc / f for c, f in STAGE2_STREAMS.items()},
              "annual_returns": REPO / "data" / "processed" / "annual_returns.parquet", "frozen": FROZEN}
    before = _hash_all(shared)
    rows = pd.read_parquet(work / "rows2.parquet")
    ar = pd.read_parquet(shared["annual_returns"]).dropna(subset=["site_id"])
    parts = []
    for c in STAGE2_STREAMS:
        ev = pd.read_parquet(shared[c], columns=["site_id", "event_start", "event_end"]).dropna(subset=["site_id"])
        ev["event_end"] = ev["event_end"].fillna(ev["event_start"])
        in_stream = set(ev["site_id"])
        for year in STAGE2_YEARS:
            s0 = pd.Timestamp(f"{year}-{FIRST}", tz="UTC")
            s1 = pd.Timestamp(f"{year}-{LAST}", tz="UTC") + pd.Timedelta(days=1)
            df = rows[(rows["year"] == year) & (rows["company"] == c)].copy()
            df = df[np.isfinite(df["p"]) & np.isfinite(df["rain_30d"])]
            own = ar[ar["year"] == year].drop_duplicates("site_id", keep="last").set_index("site_id")
            df = df[df["site_id"].isin(in_stream) & (df["edm_prev"] >= EDM_MIN)
                    & (own["edm_operational_pct"].reindex(df["site_id"]).to_numpy(float) >= EDM_MIN)]
            lab = label_days(ev[(ev["event_start"] < s1) & (ev["event_end"] >= s0)], spill_days)
            dates = pd.to_datetime(df["day"]).dt.date
            df["y"] = [int((s, d) in lab) for s, d in zip(df["site_id"], dates, strict=True)]
            parts.append(df)
    df = _score(pd.concat(parts, ignore_index=True), fz)
    tk = df[df["tank"]]
    wk = tk["year"].astype(str).to_numpy() + "-" + pd.to_datetime(tk["day"]).dt.isocalendar().week.astype(str).to_numpy()
    out = {"statement_commit": "b36cd0ff", "frozen": {"a_flat": fz["a_flat"]}, "inputs": before,
           "summary": _summary(df),
           "tank_v0_vs_production_overflows": boot_diff(tk["site_id"], tk["y"], tk["q0"], tk["p"]),
           "tank_v0_vs_production_weeks": boot_diff(wk, tk["y"], tk["q0"], tk["p"]),
           "tank_v1_vs_production_overflows": boot_diff(tk["site_id"], tk["y"], tk["q"], tk["p"]),
           "by_company_season": {}}
    against = False
    for (c, y), g in df.groupby(["company", "year"]):
        gt = g[g["tank"]]
        cs = {"summary": _summary(g)}
        if gt["site_id"].nunique() >= MIN2_CS_TANKS:
            cs["tank_v0_vs_production_overflows"] = boot_diff(gt["site_id"], gt["y"], gt["q0"], gt["p"])
            against |= cs["tank_v0_vs_production_overflows"]["lo"] > 0
        out["by_company_season"][f"{c}|{y}"] = cs
    ov, wkr = out["tank_v0_vs_production_overflows"], out["tank_v0_vs_production_weeks"]
    t = out["summary"]["tanks"]
    out["minimum_data"] = bool(tk["site_id"].nunique() >= MIN2_TANKS and tk["y"].sum() >= MIN2_TANK_DAYS)
    out["conditions"] = {
        "1_better_at_tanks": bool(ov["hi"] < 0 and (ov["gain_share"] or 0) >= MIN2_GAIN),
        "2_weeks": bool(wkr["hi"] < 0),
        "3_no_company_season_against": not against,
        "4_calibration": bool(t["ratio_production"] and t["ratio_tank_v0"]
                              and abs(np.log(t["ratio_tank_v0"])) < abs(np.log(t["ratio_production"]))),
    }
    out["verdict"] = ("inconclusive" if not out["minimum_data"]
                      else "pass" if all(out["conditions"].values()) else "fail")
    after = _hash_all(shared)
    assert after == before, "a shared input changed"
    out["inputs_unchanged"], out["fetches"] = True, 0
    (work / "read2.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps(out["conditions"]), "minimum", out["minimum_data"], json.dumps(ov))
    print("verdict:", out["verdict"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("prepare", "develop", "freeze", "read", "prepare2", "read2"))
    ap.add_argument("--cache", type=Path, help="the checkout whose rain caches and event files are read")
    ap.add_argument("--work", type=Path, required=True, help="scratch folder for rows and outputs")
    a = ap.parse_args()
    assert not a.work.resolve().is_relative_to(REPO.resolve()), "write to scratch"
    if a.stage == "prepare":
        prepare(a.cache.resolve(), a.work)
    elif a.stage == "develop":
        develop(a.work)
    elif a.stage == "freeze":
        freeze(a.work)
    elif a.stage == "read":
        read(a.cache.resolve(), a.work)
    elif a.stage == "prepare2":
        prepare(a.cache.resolve(), a.work, stage=2)
    else:
        read2(a.cache.resolve(), a.work)


if __name__ == "__main__":
    main()
