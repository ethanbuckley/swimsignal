"""TANK-SPOTS: does the dry-summer over-expectation at storm tanks push river spots to levels that are too high?
Statement, pushed before any sample was joined: docs/TANK-SPOT-LEVELS-2026-12.md (commit 7c8fb87b).

Three arms share one set of rebuilt chances (production's spill model and lead calibration, lead 0 on archive rain, by
CATCH-SIM's Hindcast through the season script's Season class, called and not copied):
  production  the risk as rebuilt;
  H           each storm tank's chance times its recorded / expected spill days in the same season (a hindsight bound);
  C1          each storm tank's chance times (recorded + 5) / (expected + 5) in the season before (could be issued).
Weights and travel times are the overflow ledger's. Levels are the page's (transport.risk_label).

Stages, offline, in scratch (AGENTS.md):

    DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state PYTHONPATH=src:scripts \\
        python scripts/tank_spot_levels.py prepare --cache <main checkout> --work <scratch>/work
    ... levels --bench <swimsignal-private>/bench/ecoli-v1/seen.parquet --work <scratch>/work
    ... read   --bench <swimsignal-private>/bench/ecoli-v1/seen.parquet --work <scratch>/work

`levels` reads only the bench's identity, day and risk_model columns. Only `read` opens its E. coli results.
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
SEASON_FILE = REPO / "data" / "research" / "overflow_ledger_season.v1.json"
STATEMENT, STATEMENT_COMMIT = "docs/TANK-SPOT-LEVELS-2026-12.md", "7c8fb87b"
BENCH_SHA = "417648aa938c7bb74e8eb85e8128a4227499a24474330f704f05ca14e3a91e13"
TZ = "Europe/London"
GRID_FROM, LAST = "04-15", "09-30"
SEASON_FIRST = "05-15"
RAIN_END_2026 = "2026-08-31"
SHRINK = 5.0
TW = ("Thames Water", "Wessex Water")
# the bench's river bathing waters whose undertaker is Thames or Wessex (statement, Parts 2 and 3)
TW_BENCH = ("uki2203-11942", "ukj1102-11941", "ukj1402-11946", "ukj1403-11947", "ukj3308-19001", "ukk1500-19002",
            "ukk2301-36051", "ukk2304-35201")
YEARS = (2025, 2026)
SEED, DRAWS = 20261211, 2000
RAIN_CACHES = ("rain", "rain_nine", "rain_multi")
LEVELS = ("low", "moderate", "high", "very high")
OUTCOMES = ("ecoli", "ecoli_qual", "ie", "ie_qual", "over", "log_ecoli", "classification", "prev_over_3d")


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


def tank_factors(tank, company, recorded, expected, shrink: float = 0.0) -> np.ndarray:
    """k per overflow: 1 for non-tanks; (recorded + shrink) / (expected + shrink) for a tank with a usable record
    (recorded finite) and expected + shrink above 0; else its company's pooled ratio over usable tanks, else 1."""
    tank = np.asarray(tank, bool)
    comp = np.asarray(company, dtype=object)
    rec, exp = np.asarray(recorded, float), np.asarray(expected, float)
    usable = tank & np.isfinite(rec) & np.isfinite(exp)
    k = np.ones(len(tank))
    own = usable & (exp + shrink > 0)
    k[own] = (rec[own] + shrink) / (exp[own] + shrink)
    for c in set(comp[tank & ~own]):
        m = usable & (comp == c)
        pooled = rec[m].sum() / exp[m].sum() if m.any() and exp[m].sum() > 0 else 1.0
        k[tank & ~own & (comp == c)] = pooled
    return k


def scale(P: np.ndarray, k: np.ndarray) -> np.ndarray:
    return np.minimum(np.asarray(P, float) * np.asarray(k, float)[:, None], 1.0)


def level_index(risk) -> np.ndarray:
    """The page's level (0 low to 3 very high) for each risk, -1 where unknown."""
    from dipcast.model.transport import risk_label
    return np.array([-1 if not np.isfinite(v) else LEVELS.index(risk_label(float(v))) for v in np.asarray(risk, float)])


def transitions(base, new) -> dict:
    """Counts of (from level, to level) where the level changed, and totals."""
    base, new = np.asarray(base), np.asarray(new)
    ok = (base >= 0) & (new >= 0)
    out = {"days": int(ok.sum()), "changed": int((ok & (base != new)).sum()),
           "up": int((ok & (new > base)).sum()), "down": int((ok & (new < base)).sum())}
    hi = ok & (base >= 2)
    out["high_or_above"] = int(hi.sum())
    out["high_or_above_to_below_high"] = int((hi & (new < 2)).sum())
    out["below_high_to_high_or_above"] = int((ok & (base < 2) & (new >= 2)).sum())
    moves = {}
    for a, b in zip(base[ok & (base != new)], new[ok & (base != new)], strict=True):
        key = f"{LEVELS[a]} -> {LEVELS[b]}"
        moves[key] = moves.get(key, 0) + 1
    out["moves"] = dict(sorted(moves.items()))
    return out


def _ranks(x: np.ndarray) -> np.ndarray:
    from scipy.stats import rankdata
    return rankdata(x, axis=-1)


def spearman(x, y) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or x.std() == 0 or y.std() == 0:
        return float("nan")
    rx, ry = _ranks(x), _ranks(y)
    return float(np.corrcoef(rx, ry)[0, 1])


def auc(score, y) -> float:
    """P(score of a sample over the line > one under it), ties counted half; nan without both classes."""
    s, y = np.asarray(score, float), np.asarray(y, int)
    pos, neg = s[y == 1], s[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    gt = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
    return float(gt / (len(pos) * len(neg)))


def site_means(df: pd.DataFrame, arms: list[str], fn, target: str) -> dict[str, float]:
    """Mean over sites of fn(arm, target) within each site; sites where it is nan are left out."""
    out = {}
    for a in arms:
        vals = [fn(g[a].to_numpy(), g[target].to_numpy()) for _, g in df.groupby("site")]
        vals = [v for v in vals if np.isfinite(v)]
        out[a] = float(np.mean(vals)) if vals else float("nan")
    return out


def boot_within_site(df: pd.DataFrame, arm: str, base: str, target: str, draws: int = DRAWS,
                     seed: int = SEED) -> dict:
    """Mean within-site Spearman of arm minus base, with a 95% interval from resampling samples within each site."""
    rng = np.random.default_rng(seed)
    groups = [(g[arm].to_numpy(float), g[base].to_numpy(float), g[target].to_numpy(float))
              for _, g in df.groupby("site")]
    diffs = np.empty(draws)
    for i in range(draws):
        dv = []
        for a, b, y in groups:
            j = rng.integers(0, len(y), len(y))
            ra, rb = spearman(a[j], y[j]), spearman(b[j], y[j])
            if np.isfinite(ra) and np.isfinite(rb):
                dv.append(ra - rb)
        diffs[i] = np.mean(dv) if dv else np.nan
    point = site_means(df, [arm, base], spearman, target)
    return {"arm": point[arm], "base": point[base], "diff": point[arm] - point[base],
            "lo": float(np.nanpercentile(diffs, 2.5)), "hi": float(np.nanpercentile(diffs, 97.5)),
            "sites": int(df["site"].nunique()), "rows": int(len(df))}


def leave_one_site_out(df: pd.DataFrame, arm: str, base: str, target: str) -> dict[str, float]:
    out = {}
    for s in sorted(df["site"].unique()):
        m = site_means(df[df["site"] != s], [arm, base], spearman, target)
        out[s] = m[arm] - m[base]
    return out


# ------------------------------------------------------------------ the run (scratch only)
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


def _ledger():
    led = json.loads(LEDGER.read_text())
    o = led["overflows"]
    company = [led["companies"][c] for c in o["company"]]
    return led, o, company


def bench_sites(led: dict) -> dict[str, int]:
    """Bench bathing-water id -> ledger spot index (spot ids are 'bw-' + the EA id)."""
    return {s["id"][3:]: i for i, s in enumerate(led["spots"]) if s["id"].startswith("bw-")}


def tw_river_spots(led: dict, o: dict, company: list[str]) -> list[int]:
    """River spots where Thames's and Wessex's overflows carry at least half the summed link weight."""
    tot = np.zeros(len(led["spots"]))
    tw = np.zeros(len(led["spots"]))
    for i, links in enumerate(o["links"]):
        for si, w, _ in links:
            tot[si] += w
            tw[si] += w if company[i] in TW else 0.0
    return [si for si, s in enumerate(led["spots"]) if s["kind"] == "river" and tot[si] > 0 and tw[si] >= 0.5 * tot[si]]


def prepare(cache: Path, work: Path) -> dict:
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    root = Path(os.environ["DIPCAST_ROOT"]).resolve()
    assert not root.is_relative_to(REPO.resolve()) and not root.is_relative_to(cache.resolve()), "scratch root only"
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
    from dipcast.model.spill_model import SpillModel

    led, o, company = _ledger()
    ids = list(o["site_id"])
    cl, cn = grid_cell(np.array(o["lat"], float), np.array(o["lon"], float))
    keys = [cell_key(a, b) for a, b in zip(cl, cn, strict=True)]
    assert max(ln[2] for L in o["links"] for ln in L) < 24 * 16, "a travel time reaches before the grid"
    bw = bench_sites(led)
    # 2026: overflows linked to the bench's Thames and Wessex river bathing waters (Part 3's sites)
    sites26 = {bw[s] for s in TW_BENCH}
    need26 = sorted({i for i, links in enumerate(o["links"]) for si, _, _ in links if si in sites26})
    cells26 = sorted({keys[i] for i in need26})
    rain_by_year = {2025: _rain_files(cache, sorted(set(keys)), ("2024", "2024dec", "2025")),
                    2026: _rain_files(cache, cells26, ("2025", "2026", "2026a"))}
    ar_path = REPO / "data" / "processed" / "annual_returns.parquet"
    shared = {"annual_returns": ar_path, "ledger": LEDGER, "season": SEASON_FILE,
              **{f"model/{n}": REPO / "data" / "processed" / n for n in els.COMMITTED},
              **{f"rain/{p.parent.name}/{k}": p for d in rain_by_year.values() for k, p in d.items()}}
    before = _hash_all(shared)
    model = SpillModel.load()
    ar_all = pd.read_parquet(ar_path).dropna(subset=["site_id"])
    ar = ar_all.drop_duplicates(["site_id", "year"], keep="last").set_index(["site_id", "year"])
    base = els._season_class(lcs)

    class Early(base):
        def days(self, year: int):
            grid = pd.date_range(f"{year}-{GRID_FROM}", f"{year}-{LAST}", freq="D").tz_localize(TZ)
            return grid, np.ones(len(grid), bool)

    up_all = pd.DataFrame({"site_id": ids, "company": company, "cell_lat": cl, "cell_lon": cn, "cell": keys,
                           "weight": 0.0, "travel_h": 0.0})
    out, notes = {}, {}
    for year, files in rain_by_year.items():
        rows = list(range(len(ids))) if year == 2025 else need26
        up = up_all.iloc[rows].reset_index(drop=True)
        rain = pd.concat([pd.read_parquet(p) for p in files.values()], ignore_index=True)
        rain = rain.assign(time=rain["time"].dt.tz_convert(TZ))
        h = Early(up, rain, model, ar)
        P, _ = h.chances(year, h.daily(1.0))
        grid, _ = h.days(year)
        prev = ar_all[ar_all["year"] == year - 1].drop_duplicates("site_id", keep="last").set_index("site_id")
        out[f"P_{year}"] = P
        out[f"rows_{year}"] = np.array(rows)
        out[f"tank_{year}"] = is_tank(prev["asset_type"].reindex(up["site_id"]).to_numpy())
        out[f"grid_{year}"] = np.array([d.date().isoformat() for d in grid])
        notes[str(year)] = {"overflows": len(rows), "tanks": int(out[f"tank_{year}"].sum()), "days": len(grid),
                            "rain_files": len(files), "nan_share": round(float(np.isnan(P).mean()), 4)}
        print(year, notes[str(year)])
    work.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(work / "chances.npz", **out)
    after = _hash_all(shared)
    assert after == before, "a shared input changed"
    meta = {"inputs": before, "inputs_unchanged": True, "fetches": 0, "years": notes,
            "rain_digest": hashlib.sha256("".join(f"{k}{v}" for k, v in before.items() if k.startswith("rain/"))
                                          .encode()).hexdigest(),
            "chances_sha256": sha256(work / "chances.npz")}
    (work / "prepare.json").write_text(json.dumps(meta, indent=1) + "\n")
    return meta


def _factors(year: int, tank: np.ndarray, rows: np.ndarray, company: list[str]) -> dict[str, np.ndarray]:
    """k per overflow row for H (same season, 2025 only) and C1 (season before, shrunk)."""
    doc = json.loads(SEASON_FILE.read_text())
    comp = np.array(company, dtype=object)[rows]

    def rec_exp(y: int):
        s = doc["seasons"][str(y)]
        rec = np.array([np.nan if (src != "recorded" or v is None) else float(v)
                        for src, v in zip(s["source"], s["spill_days"], strict=True)])[rows]
        return rec, np.array(s["expected_days"], float)[rows]

    out = {"C1": tank_factors(tank, comp, *rec_exp(year - 1), shrink=SHRINK)}
    if str(year) in doc["seasons"]:
        out["H"] = tank_factors(tank, comp, *rec_exp(year), shrink=0.0)
    return out


def _risks(P: np.ndarray, rows: np.ndarray, led: dict, o: dict, spots: list[int]) -> dict[int, np.ndarray]:
    from dipcast.model.transport import combine_daily
    pos = {int(r): j for j, r in enumerate(rows)}
    out = {}
    for si in spots:
        mine = [(pos[i], w, t) for i in range(len(o["links"])) if i in pos for s, w, t in o["links"][i] if s == si]
        if not mine:
            continue
        j = [m[0] for m in mine]
        out[si] = combine_daily(np.nan_to_num(P[j]), np.array([m[1] for m in mine]), np.array([m[2] for m in mine]))
    return out


def _arm_risks(work: Path, year: int, spots: list[int]) -> tuple[dict, list[str], dict]:
    led, o, company = _ledger()
    z = np.load(work / "chances.npz")
    P, rows, tank = z[f"P_{year}"], z[f"rows_{year}"], z[f"tank_{year}"]
    ks = _factors(year, tank, rows, company)
    arms = {"production": _risks(P, rows, led, o, spots)}
    for name, k in ks.items():
        arms[name] = _risks(scale(P, k), rows, led, o, spots)
    info = {name: {"tanks": int(tank.sum()), "k_median_tanks": float(np.median(k[tank])) if tank.any() else None,
                   "k_tw_tanks": {c: float(np.median(k[tank & (np.array(company, dtype=object)[rows] == c)]))
                                  for c in TW if (tank & (np.array(company, dtype=object)[rows] == c)).any()}}
            for name, k in ks.items()}
    return arms, list(z[f"grid_{year}"]), info


def _bench(path: Path, columns: list[str] | None) -> pd.DataFrame:
    assert sha256(path) == BENCH_SHA, "bench rows differ from the manifest"
    return pd.read_parquet(path, columns=columns)


def levels(work: Path, bench: Path) -> dict:
    sys.path.insert(0, str(REPO / "src"))
    led, o, company = _ledger()
    spots = tw_river_spots(led, o, company)
    bw = bench_sites(led)
    arms, grid, info = _arm_risks(work, 2025, sorted(set(spots) | set(bw.values())))
    gd = pd.to_datetime(pd.Series(grid))
    season = ((gd >= pd.Timestamp(f"2025-{SEASON_FIRST}")) & (gd <= pd.Timestamp(f"2025-{LAST}"))).to_numpy()
    base = np.concatenate([level_index(arms["production"][si][season]) for si in spots])
    part1 = {"spots": len(spots), "spot_ids": [led["spots"][si]["id"] for si in spots], "factors": info}
    for name in ("H", "C1"):
        new = np.concatenate([level_index(arms[name][si][season]) for si in spots])
        part1[name] = transitions(base, new)
    part1["production_levels"] = {LEVELS[i]: int((base == i).sum()) for i in range(4)}
    # agreement with the bench's own risk_model on the 2025 river sample days (no outcome column read)
    b = _bench(bench, ["bw_id", "kind", "season", "day", "risk_model"])
    b = b[(b["season"] == 2025) & (b["kind"] == "river") & b["bw_id"].isin(bw)]
    col = {d: j for j, d in enumerate(grid)}
    rebuilt = np.array([arms["production"][bw[s]][col[d.date().isoformat()]] if bw[s] in arms["production"] else np.nan
                        for s, d in zip(b["bw_id"], b["day"], strict=True)])
    diff = np.abs(rebuilt - b["risk_model"].to_numpy(float))
    agree = {"rows": int(len(b)), "sites": int(b["bw_id"].nunique()),
             "max_abs_diff": float(np.nanmax(diff)), "median_abs_diff": float(np.nanmedian(diff)),
             "level_equal_share": float(np.mean(level_index(rebuilt) == level_index(b["risk_model"].to_numpy(float))))}
    out = {"statement_commit": STATEMENT_COMMIT, "part1": part1, "agreement_with_bench_risk_model": agree}
    (work / "levels.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps({k: part1[k] for k in ("spots", "production_levels")}), json.dumps(part1["H"]), json.dumps(part1["C1"]))
    print("agreement", json.dumps(agree))
    return out


def _sample_rows(work: Path, bench: Path, year: int, sites: set[str] | None) -> pd.DataFrame:
    led, o, company = _ledger()
    bw = bench_sites(led)
    b = _bench(bench, None)
    b = b[(b["season"] == year) & (b["kind"] == "river") & b["bw_id"].isin(bw)]
    if sites is not None:
        b = b[b["bw_id"].isin(sites)]
    if year == 2026:
        b = b[b["day"].dt.date <= pd.Timestamp(RAIN_END_2026).date()]
    arms, grid, _ = _arm_risks(work, year, sorted({bw[s] for s in b["bw_id"].unique()}))
    col = {d: j for j, d in enumerate(grid)}
    b = b.assign(site=b["bw_id"])
    for name, r in arms.items():
        b[name] = [r[bw[s]][col[d.date().isoformat()]] if bw[s] in r else np.nan
                   for s, d in zip(b["bw_id"], b["day"], strict=True)]
    return b.dropna(subset=["log_ecoli", *arms])


def _read_block(df: pd.DataFrame, arms: list[str]) -> dict:
    out = {"rows": int(len(df)), "sites": int(df["site"].nunique()), "over_900": int(df["over"].sum()),
           "spearman": site_means(df, ["production", *arms], spearman, "log_ecoli"),
           "auc_900": site_means(df, ["production", *arms], auc, "over")}
    for a in arms:
        out[f"{a}_vs_production"] = boot_within_site(df, a, "production", "log_ecoli")
        out[f"{a}_leave_one_site_out"] = leave_one_site_out(df, a, "production", "log_ecoli")
        out[f"{a}_level_changed_share"] = float(np.mean(level_index(df[a]) != level_index(df["production"])))
    return out


def read(work: Path, bench: Path) -> dict:
    sys.path.insert(0, str(REPO / "src"))
    tw = set(TW_BENCH)
    before ={"bench": sha256(bench), "season": sha256(SEASON_FILE), "chances": sha256(work / "chances.npz")}
    out = {"statement_commit": STATEMENT_COMMIT, "inputs": before}
    d25 = _sample_rows(work, bench, 2025, tw)
    out["part2_tw_2025"] = _read_block(d25, ["H", "C1"])
    out["part2_all_rivers_2025"] = _read_block(_sample_rows(work, bench, 2025, None), ["H", "C1"])
    d26 = _sample_rows(work, bench, 2026, tw)
    out["part3_tw_2026"] = _read_block(d26, ["C1"])
    after = {"bench": sha256(bench), "season": sha256(SEASON_FILE), "chances": sha256(work / "chances.npz")}
    assert after == before, "an input changed"
    out["inputs_unchanged"], out["fetches"] = True, 0
    (work / "read.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    for k in ("part2_tw_2025", "part2_all_rivers_2025", "part3_tw_2026"):
        r = out[k]
        print(k, r["rows"], r["sites"], r["over_900"], json.dumps(r["spearman"]),
              *(json.dumps({a: {x: round(v, 4) if isinstance(v, float) else v for x, v in r[f"{a}_vs_production"].items()}})
                for a in ("H", "C1") if f"{a}_vs_production" in r))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("prepare", "levels", "read"))
    ap.add_argument("--cache", type=Path, help="the checkout whose rain caches are read")
    ap.add_argument("--bench", type=Path, help="the bench's seen.parquet")
    ap.add_argument("--work", type=Path, required=True, help="scratch folder")
    a = ap.parse_args()
    assert not a.work.resolve().is_relative_to(REPO.resolve()), "write to scratch"
    if a.stage == "prepare":
        prepare(a.cache.resolve(), a.work)
    elif a.stage == "levels":
        levels(a.work, a.bench)
    else:
        read(a.work, a.bench)


if __name__ == "__main__":
    main()
