"""Which rows can ml-combined-v2-live still be scored on honestly? Inventory only
(docs/ML-COMBINED-V2-LIVE-UNSEEN-2026-12.md).

    export DIPCAST_ROOT=<scratch root> DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache
    python scripts/ml_combined/v2_live_unseen.py place    # positions only: rules 2 to 5, distances, systems, cells
    python scripts/ml_combined/v2_live_unseen.py count    # counts only
    python scripts/ml_combined/v2_live_unseen.py cells    # the rain a read would need, against what is cached
    python scripts/ml_combined/v2_live_unseen.py split    # amendment 1: two halves by river system, from counts
    export ML_COMBINED_BEST_MATCH=$DIPCAST_CACHE/rain
    python scripts/ml_combined/v2_live_unseen.py fetch    # the sized best_match fetch, scratch cache only
    python scripts/ml_combined/v2_live_unseen.py build    # build_rows.py on the set; prints counts, never a result
    python scripts/ml_combined/v2_live_unseen.py read     # once

The candidates are the Environment Agency archive points RIVER-UNSEEN fetched on 15 November 2026 and left out at
its rule 1 (fewer than 30 kept rows in 2012-22, or fewer than three seasons). None was placed, and no row at them
has been built, joined or scored (every row builder starts from rule 1).

This script never reads the sealed table's `result` or `unit` column: `count` opens only the point, time, material,
purpose and span columns. Data: Environment Agency, Open Government Licence v3.0.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(HERE))

OUT = REPO / "docs" / "ml-combined" / "v2-live-unseen"
POINTS = REPO / "docs" / "river-unseen" / "points.csv"
SYSTEMS = REPO / "docs" / "river-unseen" / "systems.csv"
SEEN_M = 500.0    # a candidate closer than this to a seen place is out (RIVER-UNSEEN's rule 5 distance)
SPOT_M = 500.0    # a candidate this close to a listed river swim spot counts as a swimming place
STATEMENT = REPO / "docs" / "ML-COMBINED-V2-LIVE-UNSEEN-2026-12.md"
MODEL = REPO / "data" / "processed" / "ml_combined_v2_live.model.json"
MODEL_SHA = "9e343339a88e26e8ca3939a9a6a785e463f0cbded78a862d7458eb49addfd86f"
ECOLI_MODEL = ("ecoli_model.json", "7daf7c8e407a82ba1344ab1b925092953791c138d690d5dc18093221d49ca09c")
BUILT = {"held_out": "unseen_set_heldout_best_match.parquet", "development": "unseen_set_dev_best_match.parquet"}
READ_NAME = "ml-combined-v2-live, unseen river points"
PACE_S, CAP_REQUESTS = 3.0, 80
MIN_ROWS, MIN_POINTS, MIN_C3_POINTS = 300, 10, 10
SAFE_COLS = ["id", "point", "time", "year", "month", "material", "purpose_code", "kept", "span"]


def private() -> Path:
    import fingerprint as fp
    return fp.main_checkout().parent / "swimsignal-private" / "river-unseen"


def load(name: str):
    """A RIVER-UNSEEN module by path (other folders on sys.path hold modules of the same name)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"river_unseen_{name}", REPO / "scripts" / "river_unseen" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def scratch_env() -> None:
    import fingerprint as fp
    main = str(fp.main_checkout().resolve())
    for k in ("DIPCAST_ROOT", "DIPCAST_STATE", "DIPCAST_CACHE"):
        v = os.environ.get(k, "")
        if not v or str(Path(v).resolve()).startswith(main):
            raise SystemExit(f"set {k} to a scratch folder outside the main checkout")


def seen_places() -> pd.DataFrame:
    """Every place whose rows a model was fitted on or scored on: RIVER-UNSEEN's 115 points that passed rule 1 (the
    59 kept points and the read sensitivity sets; the 20 that failed rule 2 are included to be safe) and the 20
    designated river bathing waters."""
    from pyproj import Transformer
    to_lonlat = Transformer.from_crs(27700, 4326, always_xy=True)
    p = pd.read_csv(POINTS)
    p = p[p["rule1_count"]]
    lon, lat = to_lonlat.transform(p["easting"].to_numpy(float), p["northing"].to_numpy(float))
    a = pd.DataFrame({"place": p["point"], "lat": lat, "lon": lon, "kind": "archive point"})
    s = pd.read_csv(REPO / "spots.csv")
    b = s[(s["kind"] == "river") & (s["source"] == "designated")]
    b = pd.DataFrame({"place": b["id"], "lat": b["lat"], "lon": b["lon"], "kind": "river bathing water"})
    return pd.concat([a, b], ignore_index=True)


def metres(lat, lon, lats, lons):
    from dipcast.model.transport import lonlat_to_bng
    x, y = lonlat_to_bng(lon, lat)
    best = float("inf")
    for la, lo in zip(lats, lons, strict=True):
        bx, by = lonlat_to_bng(lo, la)
        best = min(best, ((x - bx) ** 2 + (y - by) ** 2) ** 0.5)
    return round(best)


def place() -> None:
    scratch_env()
    stage = load("stage")
    sy = load("systems")
    from dipcast import config
    from dipcast.ingest.rainfall import grid_cell
    from dipcast.model.forecast import _net, _overflows
    from dipcast.model.transport import locate_pin, upstream_overflows

    t = pd.read_csv(POINTS)
    cand = t[~t["rule1_count"] & ((t["kept_held_out"] + t["kept_development"]) > 0)].copy()
    placed = stage.place(cand)          # rules 2 to 5 exactly as RIVER-UNSEEN placed its points
    seen = seen_places()
    spots = pd.read_csv(REPO / "spots.csv")
    spots = spots[(spots["kind"] == "river") & (spots["source"] != "designated")]
    net, ov = _net(), _overflows()

    # outlets of the seen places, for "does a seen place share this river system?"
    sys_seen = set(pd.read_csv(SYSTEMS)["outlet"].astype(str))
    for r in seen[seen["kind"] == "river bathing water"].itertuples():
        pin = locate_pin(net, r.lon, r.lat, kind_hint="river")
        if pin.mode == "river":
            sys_seen.add(str(sy.outlet(net.graph, pin.trace_node)))

    extra = []
    for r in placed.itertuples():
        row = {"point": r.point, "seen_place_m": metres(r.lat, r.lon, seen["lat"], seen["lon"]),
               "spot_m": metres(r.lat, r.lon, spots["lat"], spots["lon"]),
               "outlet": None, "system_has_seen_place": None, "cells": ""}
        if r.mode == "river":
            pin = locate_pin(net, r.lon, r.lat, kind_hint="river")
            o = str(sy.outlet(net.graph, pin.trace_node))
            up = upstream_overflows(net, pin, ov, velocity_ms=config.RIVER_VELOCITY_MS, max_km=config.MAX_UPSTREAM_KM)
            cells = {tuple(round(float(v), 3) for v in grid_cell(r.lat, r.lon))}
            if len(up):
                cells.update((round(float(a), 3), round(float(b), 3))
                             for a, b in zip(*grid_cell(up["lat"].to_numpy(), up["lon"].to_numpy()), strict=True))
            row.update(outlet=o, system_has_seen_place=o in sys_seen,
                       cells=";".join(f"{a:.3f},{b:.3f}" for a, b in sorted(cells)))
        extra.append(row)
    out = cand[["point", "label", "region", "kept_held_out", "seasons_held_out", "kept_development"]].merge(
        placed, on="point").merge(pd.DataFrame(extra), on="point")
    out["eligible"] = (out["rule2_on_river"] & out["rule3_right_river"] & out["rule4_overflow_upstream"]
                       & (out["seen_place_m"] > SEEN_M))
    out["swimming_place"] = out["eligible"] & (out["spot_m"] <= SPOT_M)
    OUT.mkdir(parents=True, exist_ok=True)
    out.sort_values(["eligible", "kept_development", "kept_held_out"], ascending=False).to_csv(
        OUT / "candidates.csv", index=False)
    print("candidates", len(out), "| on river", int(out["rule2_on_river"].sum()), "| eligible", int(out["eligible"].sum()),
          "| swimming places", int(out["swimming_place"].sum()))


def kept_rows() -> pd.DataFrame:
    """Kept rows (no result column), one per point and time, with each row's count of earlier kept results at its
    point at least 7 days before."""
    s = pd.read_parquet(private() / "samples.parquet", columns=SAFE_COLS)
    assert "result" not in s.columns
    s = s[s["kept"]].copy()
    s["t"] = pd.to_datetime(s["time"].str.slice(0, 19), errors="coerce")
    s = s.drop_duplicates(["point", "t"])            # one per point and time, as build_rows
    # earlier kept results at the same point at least 7 days before (the own record's lag); times only
    s = s.sort_values(["point", "t"])
    s["earlier"] = 0
    for _, g in s.groupby("point"):
        ts = g["t"].to_numpy()
        s.loc[g.index, "earlier"] = [int((ts <= x - pd.Timedelta(days=7).to_timedelta64()).sum()) for x in ts]
    return s


def block(x: pd.DataFrame) -> dict:
    per = x.groupby("point").size()
    return {"rows": int(len(x)), "places": int(x["point"].nunique()),
            "places_15_or_more": int((per >= 15).sum()), "rows_at_places_15_or_more": int(per[per >= 15].sum()),
            "systems": int(x["outlet"].nunique()),
            "rows_by_year": {int(k): int(v) for k, v in x.groupby("year").size().items()},
            "rows_by_span": {k: int(v) for k, v in x.groupby("span").size().items()},
            "rows_by_purpose": {k: int(v) for k, v in x.groupby("purpose_code").size().items()},
            "rows_by_region": {k: int(v) for k, v in x.groupby("region").size().items()},
            "earlier_results": {"none": int((x["earlier"] == 0).sum()), "1_to_9": int(x["earlier"].between(1, 9).sum()),
                                "10_to_29": int(x["earlier"].between(10, 29).sum()),
                                "30_or_more": int((x["earlier"] >= 30).sum())},
            "in_a_system_with_a_seen_place": int(x["system_has_seen_place"].fillna(False).astype(bool).sum())}


def count() -> None:
    c = pd.read_csv(OUT / "candidates.csv")
    d = kept_rows().merge(c, on="point")
    out: dict = {"note": "counts only; the result column was not opened", "candidate_points": int(len(c))}
    out["all_kept_rows_at_candidates"] = block(d)
    for name, mask in [("not_on_river", ~d["rule2_on_river"]), ("wrong_river", d["rule2_on_river"] & ~d["rule3_right_river"]),
                       ("no_overflow_upstream", d["rule2_on_river"] & d["rule3_right_river"] & ~d["rule4_overflow_upstream"]),
                       ("near_a_seen_place", d["rule2_on_river"] & d["rule3_right_river"] & d["rule4_overflow_upstream"]
                        & (d["seen_place_m"] <= SEEN_M))]:
        out[f"dropped_{name}"] = {"rows": int(mask.sum()), "places": int(d.loc[mask, "point"].nunique())}
    e = d[d["eligible"]]
    out["eligible"] = block(e)
    out["eligible_swimming_places"] = block(e[e["swimming_place"]])
    out["eligible_swimming_places_list"] = (e[e["swimming_place"]].groupby(["point", "label"]).size()
                                            .rename("rows").reset_index().to_dict("records"))
    # partly seen: 2023-26 rows at the placed points whose 2012-22 rows other reads scored
    p = pd.read_csv(POINTS)
    partly = p[p["rule1_count"] & ~p["kept_point"]]
    out["partly_seen_2023_26"] = {"places": int((partly["kept_development"] > 0).sum()),
                                  "rows": int(partly["kept_development"].sum())}
    (OUT / "counts.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("eligible", "eligible_swimming_places")}, indent=1)[:3000])


SPLIT_SALT = "ml-combined-v2-live unseen split, 15 December 2026"


def split() -> None:
    """Amendment 1: the set's river systems in two halves, fixed from counts before any row is built. Systems are taken
    in the order of SHA-256(salt + outlet id) and each goes to the half with fewer rows so far (a tie to v2-live).
    `v2-live` is built and read now; `held back` stays unread for a later candidate under its own statement."""
    c = pd.read_csv(OUT / "candidates.csv")
    c = c[c["eligible"]].copy()
    d = kept_rows().merge(c, on="point")
    per_system = d.groupby("outlet").size()
    order = sorted(per_system.index, key=lambda o: hashlib.sha256((SPLIT_SALT + str(o)).encode()).hexdigest())
    rows = {"v2-live": 0, "held back": 0}
    half = {}
    for o in order:
        h = "v2-live" if rows["v2-live"] <= rows["held back"] else "held back"
        half[o] = h
        rows[h] += int(per_system[o])
    t = pd.DataFrame({"outlet": order, "rows": [int(per_system[o]) for o in order], "half": [half[o] for o in order]})
    t.to_csv(OUT / "split.csv", index=False)
    d["half"] = d["outlet"].map(half)
    out = {"rule": split.__doc__.split(". ", 1)[1].strip(), "salt": SPLIT_SALT,
           "halves": {h: block(g) for h, g in d.groupby("half")},
           "points": {h: sorted(g["point"].unique().tolist()) for h, g in d.groupby("half")}}
    for h, b in out["halves"].items():
        b["meets_gate"] = bool(b["rows"] >= MIN_ROWS and b["places"] >= MIN_POINTS and b["places_15_or_more"] >= MIN_C3_POINTS)
        b["swimming_place_rows"] = int(d[(d["half"] == h) & d["swimming_place"]].shape[0])
    (OUT / "split.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({h: {k: v[k] for k in ("rows", "places", "places_15_or_more", "systems", "meets_gate",
                                             "swimming_place_rows", "rows_by_span")} for h, v in out["halves"].items()},
                     indent=1))


def v2_live_half(c: pd.DataFrame) -> pd.DataFrame:
    """The candidates in the v2-live half; the held-back half is never built here."""
    t = pd.read_csv(OUT / "split.csv")
    keep = set(t.loc[t["half"] == "v2-live", "outlet"].astype(str))
    return c[c["outlet"].astype(str).isin(keep)]


def wanted() -> list[tuple[float, float, int]]:
    """(cell lat, cell lon, year) for every set point's cell and its upstream overflows' cells, each year it has rows."""
    c = pd.read_csv(OUT / "candidates.csv")
    c = c[c["eligible"]]
    s = pd.read_parquet(private() / "samples.parquet", columns=SAFE_COLS)
    s = s[s["kept"] & s["point"].isin(c["point"])]
    years = s.groupby("point")["year"].unique()
    out = set()
    for r in c.itertuples():
        for cell in str(r.cells).split(";"):
            if cell and cell != "nan":
                la, lo = (float(v) for v in cell.split(","))
                out.update((la, lo, int(y)) for y in years.get(r.point, []))
    return sorted(out)


def cells() -> None:
    from dipcast.ingest.rainfall import call_weight, cell_key
    import fingerprint as fp
    c = pd.read_csv(OUT / "candidates.csv")
    c = c[c["eligible"]]
    s = pd.read_parquet(private() / "samples.parquet", columns=SAFE_COLS)
    s = s[s["kept"] & s["point"].isin(c["point"])]
    years = s.groupby("point")["year"].unique()
    want: set[tuple[str, int]] = set()
    for r in c.itertuples():
        for cell in str(r.cells).split(";"):
            if not cell or cell == "nan":
                continue
            la, lo = (float(v) for v in cell.split(","))
            for y in years.get(r.point, []):
                want.add((cell_key(la, lo), int(y)))
    have = set()
    for d in [Path(os.environ.get("DIPCAST_CACHE", "/nonexistent")) / "rain", fp.main_checkout() / "data" / "cache" / "rain"]:
        if d.exists():
            have |= {f.name for f in d.glob("archive_*.parquet")}
    missing = sorted(k for k in want if f"archive_{k[0]}_{k[1]}.parquet" not in have)
    by_year = pd.Series([y for _, y in missing]).value_counts().sort_index() if missing else pd.Series(dtype=int)
    requests = int(sum(-(-n // 10) for n in by_year))
    weighted = round(sum(call_weight(1, 366 if y % 4 == 0 else 365) for _, y in missing), 1)
    out = {"cell_years_wanted": len(want), "cached": len(want) - len(missing), "missing": len(missing),
           "missing_by_year": {int(k): int(v) for k, v in by_year.items()}, "requests_at_10_cells": requests,
           "weighted_calls": weighted}
    (OUT / "rain_size.json").write_text(json.dumps(out, indent=1) + "\n")
    print(out)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_committed(paths: list[Path]) -> str:
    for p in paths:
        rel = str(p.relative_to(REPO))
        if subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO, capture_output=True).returncode:
            raise SystemExit(f"{rel} is not committed")
        if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=REPO).returncode:
            raise SystemExit(f"{rel} differs from HEAD")
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()


# ------------------------------------------------------------------ fetch
def fetch() -> None:
    """Clone what the scratch cache lacks from v2-live's scratch cache or the main checkout's (copy-on-write, both
    read-only), then fetch the rest from Open-Meteo's archive, best_match, as the statement sized it."""
    scratch_env()
    from dipcast.ingest import rainfall
    import fingerprint as fp
    rain = Path(os.environ["DIPCAST_CACHE"]) / "rain"
    rain.mkdir(parents=True, exist_ok=True)
    sources = [Path(v) for v in os.environ.get("V2_LIVE_UNSEEN_CLONE_FROM", "").split(":") if v]
    sources.append(fp.main_checkout() / "data" / "cache" / "rain")
    cloned, todo = 0, {}
    for la, lo, y in wanted():
        name = f"archive_{rainfall.cell_key(la, lo)}_{y}.parquet"
        if (rain / name).exists():
            continue
        src = next((d / name for d in sources if (d / name).exists()), None)
        if src is not None:
            subprocess.run(["cp", "-c", str(src), str(rain / name)], check=True)
            cloned += 1
        else:
            todo.setdefault(y, []).append((la, lo))
    n = sum(len(v) for v in todo.values())
    requests = sum(-(-len(v) // rainfall.BATCH) for v in todo.values())
    print(json.dumps({"cloned": cloned, "cell_years_to_fetch": n, "requests": requests,
                      "weighted_calls_about": round(rainfall.call_weight(1, 365) * n)}), flush=True)
    if requests > CAP_REQUESTS:
        raise SystemExit("more than the statement sized")
    done, t0 = 0, time.time()
    log = (OUT / "fetch_log.jsonl").open("a")
    for y in sorted(todo):
        for i in range(0, len(todo[y]), rainfall.BATCH):
            chunk = todo[y][i:i + rainfall.BATCH]
            rainfall.fetch_archive(chunk, y, strict=True)
            done += len(chunk)
            log.write(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "year": y,
                                  "cells": len(chunk)}) + "\n")
            log.flush()
            time.sleep(PACE_S)
        print(json.dumps({"year": y, "cell_years_done": done, "seconds": round(time.time() - t0)}), flush=True)
    missing = [w for w in wanted() if not (rain / f"archive_{rainfall.cell_key(w[0], w[1])}_{w[2]}.parquet").exists()]
    print(json.dumps({"fetched": done, "missing_after": len(missing)}))


# ------------------------------------------------------------------ build
def build() -> None:
    """build_rows.py's `points` code on the set, both spans; counts and drops only."""
    scratch_env()
    check_committed([STATEMENT, Path(__file__).resolve(), OUT / "candidates.csv", OUT / "split.csv"])
    st = private()
    c = pd.read_csv(OUT / "candidates.csv")
    c = v2_live_half(c[c["eligible"]]).copy()
    print(json.dumps({"points_built": int(len(c)), "half": "v2-live"}), flush=True)
    work = Path(os.environ["DIPCAST_STATE"]).parent / "build_inputs"
    work.mkdir(exist_ok=True)
    c["kept_point"] = True
    c.to_csv(work / "points.csv", index=False)
    order = {o: i + 1 for i, o in enumerate(sorted(c["outlet"].astype(str).unique()))}
    pd.DataFrame({"point": c["point"], "system": c["outlet"].astype(str).map(lambda o: f"U{order[o]:02d}"),
                  "band": np.where(c["system_has_seen_place"].astype(bool), "shares a system with a seen place",
                                   "own system")}).to_csv(work / "systems.csv", index=False)
    for span, name in BUILT.items():
        out = st / name
        if out.exists():
            raise SystemExit(f"{out} exists: built once")
        cmd = [sys.executable, str(REPO / "scripts" / "river_unseen" / "build_rows.py"), "points",
               str(st / "samples.parquet"), str(work / "points.csv"), str(work / "systems.csv"), str(out), span, "kept"]
        t0 = time.time()
        subprocess.run(cmd, check=True, env={**os.environ, "PYTHONPATH": str(REPO / "src")})
        print(json.dumps({"built": name, "sha256": sha(out), "seconds": round(time.time() - t0, 1)}), flush=True)


# ------------------------------------------------------------------ read
def relevel(p: np.ndarray, target: float) -> np.ndarray:
    from scipy.optimize import brentq
    from scipy.special import expit, logit
    z = logit(np.clip(p, 1e-6, 1 - 1e-6))
    k = brentq(lambda k: expit(z + k).mean() - target, -20, 20)
    return expit(z + k)


def rho_interval(d: pd.DataFrame, a: str, b: str) -> list[float]:
    """As v2's read: mean within-point Spearman of `a` minus `b`, over resamples of river-system seasons."""
    import river_read as rr
    key = (d["system"].astype(str) + "|" + d["season"].astype(str)).to_numpy()
    blocks, inv = np.unique(key, return_inverse=True)
    members = [np.flatnonzero(inv == i) for i in range(len(blocks))]
    rng = np.random.default_rng(rr.SEED)
    v = []
    for _ in range(rr.DRAWS):
        idx = np.concatenate([members[i] for i in rng.integers(0, len(blocks), len(blocks))])
        x = d.iloc[idx]
        v.append(rr.rho_points(x, a) - rr.rho_points(x, b))
    return [round(float(q), 4) for q in np.nanpercentile(v, [2.5, 97.5])]


MODELS = ["v2_live", "production_deployed"]


def summarise(d: pd.DataFrame, intervals: bool) -> dict:
    import river_read as rr
    share = float(d["y"].mean())
    for m in MODELS:
        d[m + "_lev"] = relevel(d[m].to_numpy(), share)
    per = d.groupby("bw_id").size()
    out = {"rows": int(len(d)), "points": int(d["bw_id"].nunique()), "points_15_or_more": int((per >= 15).sum()),
           "systems": int(d["system"].nunique()),
           "system_seasons": int((d["system"].astype(str) + "|" + d["season"].astype(str)).nunique()),
           "over_900": int(d["y"].sum()), "share_over": round(share, 4),
           "mean_chance": {m: round(float(d[m].mean()), 4) for m in MODELS},
           "brier900": {m: round(float(((d[m] - d["y"]) ** 2).mean()), 5) for m in MODELS},
           "brier900_level_matched": {m: round(float(((d[m + "_lev"] - d["y"]) ** 2).mean()), 5) for m in MODELS},
           "rho_points": {m: rr.rho_points(d, m) for m in MODELS}}
    k = {"brier": {"mean": round(out["brier900"]["v2_live"] - out["brier900"]["production_deployed"], 5)},
         "level_matched": {"mean": round(out["brier900_level_matched"]["v2_live"]
                                         - out["brier900_level_matched"]["production_deployed"], 5)},
         "rho": {"mean": round(out["rho_points"]["v2_live"] - out["rho_points"]["production_deployed"], 4)}}
    if intervals:
        k["brier"]["ci95"] = rr.block_draws(d, "v2_live", "production_deployed")
        k["level_matched"]["ci95"] = rr.block_draws(d, "v2_live_lev", "production_deployed_lev")
        k["rho"]["ci95"] = rho_interval(d, "v2_live", "production_deployed")
    out["v2_live_minus_production"] = k
    return out


def conditions(s: dict) -> dict:
    k = s["v2_live_minus_production"]
    c = {"C1_brier": bool(k["brier"]["ci95"][1] < 0), "C2_level_matched": bool(k["level_matched"]["ci95"][1] < 0),
         "C3_within_point_order": bool(k["rho"]["ci95"][0] > 0)}
    c["outcome"] = ("C1 and C2 pass: better beyond the average level" if c["C1_brier"] and c["C2_level_matched"]
                    else "C1 passes, C2 fails: the gain is the average level" if c["C1_brier"] else "C1 fails")
    return c


def scored_frame() -> tuple[pd.DataFrame, dict]:
    """Both models' chances on the built rows. Outcomes enter only as y, log_ecoli and the lagged own record."""
    import ml_combined_v2_live as live
    sys.path.insert(0, str(REPO / "scripts" / "river_unseen"))
    import read as ru   # production as deployed, unchanged
    m = json.loads(MODEL.read_text())
    st = private()
    rows = pd.concat([pd.read_parquet(st / n) for n in BUILT.values()], ignore_index=True)
    rows["sample_time"] = pd.to_datetime(rows["sample_time"], utc=True)
    v = live.v2()
    target = rows.drop(columns=sorted(v.OUTCOMES & set(rows.columns))).reset_index(drop=True)
    own = v.own_record(target, rows[["bw_id", "sample_time", "ecoli"]], tuple(m["pooled"]), m["lag_days"])
    X = live.design(target, own, live.best_match_root())[m["columns"]].to_numpy(dtype=float)
    p = live.chance_X(m, X)
    q = ru.production_deployed(json.loads((REPO / "data" / "processed" / ECOLI_MODEL[0]).read_text()), rows)
    c = pd.read_csv(OUT / "candidates.csv").set_index("point")
    d = pd.DataFrame({"bw_id": rows["bw_id"], "system": rows["system"], "season": rows["season"],
                      "sample_time": rows["sample_time"],
                      "y": (rows["ecoli"].to_numpy(dtype=float) > 900).astype(float),
                      "log_ecoli": np.log10(rows["ecoli"].astype(float).clip(lower=1)),
                      "v2_live": p, "production_deployed": q, "own_n": np.expm1(own["own_n"].to_numpy())})
    d["seen_system"] = rows["bw_id"].map(c["system_has_seen_place"]).astype(bool).to_numpy()
    d["swimming_place"] = rows["bw_id"].map(c["swimming_place"]).astype(bool).to_numpy()
    d["region"] = rows["bw_id"].map(c["region"]).to_numpy()
    drops = {"built_rows": int(len(d)), "no_v2_live_chance": int(np.isnan(p).sum()),
             "no_production_chance": int(np.isnan(q).sum())}
    held = set(pd.read_csv(OUT / "split.csv").query("half == 'held back'")["outlet"].astype(str))
    assert not rows["bw_id"].map(c["outlet"].astype(str)).isin(held).any(), "a held-back row was built"
    d = d[np.isfinite(d["v2_live"]) & np.isfinite(d["production_deployed"])].reset_index(drop=True)
    return d, drops


def read() -> None:
    scratch_env()
    reads = OUT / "reads.jsonl"
    if reads.exists() and reads.read_text().strip():
        raise SystemExit("already read: it runs once")
    commit = check_committed([STATEMENT, Path(__file__).resolve(), OUT / "candidates.csv", OUT / "split.csv", MODEL])
    if sha(MODEL) != MODEL_SHA:
        raise SystemExit("the model file is not the frozen one")
    if sha(REPO / "data" / "processed" / ECOLI_MODEL[0]) != ECOLI_MODEL[1]:
        raise SystemExit("ecoli_model.json is not the deployed model")
    d, drops = scored_frame()
    per = d.groupby("bw_id").size()
    res = {"read": READ_NAME, "at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit,
           "frozen": {"model": MODEL_SHA, ECOLI_MODEL[0]: ECOLI_MODEL[1],
                      **{n: sha(private() / n) for n in BUILT.values()}}, "drops": drops,
           "gate": {"rows": int(len(d)), "points": int(d["bw_id"].nunique()), "points_15_or_more": int((per >= 15).sum())}}
    res["gate"]["met"] = bool(len(d) >= MIN_ROWS and d["bw_id"].nunique() >= MIN_POINTS
                              and (per >= 15).sum() >= MIN_C3_POINTS)
    if res["gate"]["met"]:
        res["all"] = summarise(d.copy(), intervals=True)
        res["conditions"] = conditions(res["all"])
        bands = pd.cut(d["own_n"], [-1, 0, 9, 29, 10 ** 6], labels=["none", "1 to 9", "10 to 29", "30 or more"])
        res["reported"] = {
            "by_span": {k: summarise(g.copy(), False) for k, g in d.groupby(np.where(d["season"] <= 2022, "2012-22", "2023-26"))},
            "by_system": {("shares a system with a seen place" if k else "own system"): summarise(g.copy(), False)
                          for k, g in d.groupby("seen_system")},
            "by_earlier_results": {str(k): summarise(g.copy(), False) for k, g in d.groupby(bands, observed=True)},
            "swimming_places": summarise(d[d["swimming_place"]].copy(), False) if d["swimming_place"].any() else None,
            "by_region": {k: summarise(g.copy(), False) for k, g in d.groupby("region")}}
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    with reads.open("a") as f:
        f.write(json.dumps({"at": res["at"], "read": READ_NAME, "commit": commit, "gate": res["gate"],
                            "v2_live_minus_production": res.get("all", {}).get("v2_live_minus_production"),
                            "conditions": res.get("conditions")}) + "\n")
    print(json.dumps({k: res.get(k) for k in ("drops", "gate", "conditions")}, indent=1))
    if "all" in res:
        print(json.dumps(res["all"], indent=1))


if __name__ == "__main__":
    steps = {"place": place, "count": count, "cells": cells, "split": split, "fetch": fetch, "build": build,
             "read": read}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        raise SystemExit(__doc__)
    steps[sys.argv[1]]()
