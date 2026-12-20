"""SAT-SKY (docs/SAT-SKY-LAKE-TEMP-2026-12.md): does MODIS Terra's clear-sky record improve the lake temperature model?

    python scripts/sat_sky_lake/sky.py plan     --out "$OUT"    # offline: points, tiles and blocks (counts only)
    python scripts/sat_sky_lake/sky.py search   --out "$OUT"    # MOD11A2 catalogue, h17v03 and h18v03, 2000-2025
    python scripts/sat_sky_lake/sky.py read     --out "$OUT"    # Clear_sky_days blocks that hold a box
    python scripts/sat_sky_lake/sky.py features --out "$OUT"    # offline: sky8, sky16, sky_age for arms S, P and X
    python scripts/sat_sky_lake/sky.py score    --out "$OUT"    # offline: the one scoring run

Rows are private (swimsignal-private); per-row files stay in $OUT. Only aggregates reach data/research.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
for p in (HERE, REPO / "scripts" / "lake_algae_sat_eval", REPO / "scripts" / "lake_temperature_eval",
          REPO / "scripts" / "water_temperature_model_eval", REPO / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

WORK = Path.home() / "Documents" / "GitHub" / "swimsignal-private" / "water-temperature" / "lake-test" / "work"
FEATURES = WORK / "features.parquet"
POINTS = WORK / "points.parquet"
SHA = {"features.parquet": "fe42bd203ed50251909bab23220547843224177eccd6f03171cfd1befb436dc3",
       "points.parquet": "1c0f829813e5ef1a54297e73f6928c22fb7360f37d3657dcf5c0ccee70a83918"}

# --- frozen in the statement ---------------------------------------------------------------------------------------
TRAIN_YEARS = range(2000, 2013)
TEST_YEARS = range(2013, 2026)
BOX = 7                     # 7 x 7 cells around the point's cell
WAIT_DAYS = 8               # a composite is usable when its last day + 8 <= the reading day
LOOKBACK_DAYS = 40
PLACEBO_SHIFT = 13          # years, wrapping within 2000-2025
N_BOOT, SEED = 2000, 20261222
FOLLOW_UP_GAIN = -0.05
SKY = ["sky8", "sky16", "sky_age"]

# --- MODIS sinusoidal grid -----------------------------------------------------------------------------------------
R = 6371007.181
TILE_M = 1111950.5197665
CELL_M = TILE_M / 1200
X0, Y0 = -20015109.354, 10007554.677
BLOCK = 512
TILES = {"h17v03": (-3.0, 54.0), "h18v03": (0.8, 52.5)}     # a point inside each tile, for the catalogue search
PC_SEARCH = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
PC_TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token/modiseuwest/modis-061-cogs"
FIRST_DOY, LAST_DOY = 81, 273


# --- pure pieces (tested) ------------------------------------------------------------------------------------------

def global_cell(lat: float, lon: float) -> tuple[int, int]:
    """(row, col) of the 1 km cell on the global MODIS sinusoidal grid."""
    x = R * math.radians(lon) * math.cos(math.radians(lat))
    y = R * math.radians(lat)
    return int(math.floor((Y0 - y) / CELL_M)), int(math.floor((x - X0) / CELL_M))


def tile_of(grow: int, gcol: int) -> tuple[str, int, int]:
    return f"h{gcol // 1200:02d}v{grow // 1200:02d}", grow % 1200, gcol % 1200


def box_cells(grow: int, gcol: int, n: int = BOX) -> list[tuple[int, int]]:
    h = n // 2
    return [(grow + i, gcol + j) for i in range(-h, h + 1) for j in range(-h, h + 1)]


def clear_share(v: np.ndarray) -> np.ndarray:
    """Clear_sky_days byte -> share of the composite's 8 days that were clear (0 counts as none clear)."""
    return np.unpackbits(np.asarray(v, np.uint8)[..., None], axis=-1).sum(-1) / 8.0


def composite_days(start: date) -> tuple[date, date]:
    """First and last day of an 8-day composite (the last composite of a year stops on 31 December)."""
    return start, min(start + timedelta(days=7), date(start.year, 12, 31))


def usable(starts: list[date], d: date, wait: int = WAIT_DAYS, lookback: int = LOOKBACK_DAYS) -> list[date]:
    """Composite starts usable on day d, newest first: last day + wait <= d, last day within lookback of d."""
    ok = [s for s in starts if composite_days(s)[1] + timedelta(days=wait) <= d
          and (d - composite_days(s)[1]).days <= lookback]
    return sorted(ok, reverse=True)


def holding(starts: list[date], d: date) -> list[date]:
    """Arm X (no wait): the composite holding d, then the one before it."""
    now = [s for s in starts if composite_days(s)[0] <= d <= composite_days(s)[1]]
    if not now:
        return []
    before = [s for s in starts if s < now[0]]
    return [now[0]] + ([max(before)] if before else [])


def sky_features(chosen: list[date], d: date, value) -> dict:
    """sky8, sky16, sky_age from the chosen composites (newest first); value(start) -> box mean or None."""
    out = {"sky8": np.nan, "sky16": np.nan, "sky_age": np.nan}
    if not chosen:
        return out
    v0 = value(chosen[0])
    if v0 is None:
        return out
    out["sky8"] = v0
    out["sky_age"] = float((d - composite_days(chosen[0])[1]).days)
    if len(chosen) > 1:
        v1 = value(chosen[1])
        if v1 is not None:
            out["sky16"] = (v0 + v1) / 2.0
    return out


def placebo_year(y: int, shift: int = PLACEBO_SHIFT, lo: int = 2000, hi: int = 2025) -> int:
    return lo + (y - lo + shift) % (hi - lo + 1)


def boot_diff(err_a: np.ndarray, err_b: np.ndarray, groups: np.ndarray, draws: int = N_BOOT,
              seed: int = SEED) -> dict:
    """RMSE(a) - RMSE(b) on the same rows, 95% interval from resampling groups (waters) with replacement."""
    g, inv = np.unique(groups, return_inverse=True)
    sa = np.bincount(inv, err_a ** 2, len(g))
    sb = np.bincount(inv, err_b ** 2, len(g))
    n = np.bincount(inv, None, len(g)).astype(float)
    rng = np.random.default_rng(seed)
    w = rng.multinomial(len(g), np.full(len(g), 1 / len(g)), size=draws).astype(float)
    d = np.sqrt(w @ sa / (w @ n)) - np.sqrt(w @ sb / (w @ n))
    point = math.sqrt(sa.sum() / n.sum()) - math.sqrt(sb.sum() / n.sum())
    return {"diff": round(point, 4), "lo": round(float(np.percentile(d, 2.5)), 4),
            "hi": round(float(np.percentile(d, 97.5)), 4)}


def decide(s_b: dict, s_p: dict) -> str:
    adds = s_b["hi"] < 0 and s_p["hi"] < 0
    if adds and s_b["diff"] <= FOLLOW_UP_GAIN:
        return "adds information; worth a product follow-up"
    if adds:
        return "adds information; too small for a follow-up"
    return "null for this form: archived"


# --- data ----------------------------------------------------------------------------------------------------------

def sha256(f: Path) -> str:
    return hashlib.sha256(f.read_bytes()).hexdigest()


def check_inputs() -> None:
    for name, want in SHA.items():
        got = sha256(WORK / name)
        if got != want:
            raise SystemExit(f"{name} SHA-256 {got} is not the statement's {want}")


def load_rows() -> pd.DataFrame:
    check_inputs()
    d = pd.read_parquet(FEATURES)
    d = d[d.hk_ok].copy()
    pts = pd.read_parquet(POINTS)[["point", "lat", "lon"]]
    d = d.merge(pts, on="point", how="left", validate="many_to_one")
    for c in [c for c in d.columns if c.endswith("_hk")]:
        d[c[:-3]] = d[c]
    d["day"] = pd.to_datetime(d["date"]).dt.date
    return d.reset_index(drop=True)


def needed_blocks(points: pd.DataFrame) -> dict[str, set[tuple[int, int]]]:
    need: dict[str, set] = {}
    for lat, lon in points[["lat", "lon"]].drop_duplicates().itertuples(index=False):
        for gr, gc in box_cells(*global_cell(lat, lon)):
            t, r, c = tile_of(gr, gc)
            need.setdefault(t, set()).add((r // BLOCK, c // BLOCK))
    return need


def cmd_plan(out: Path) -> None:
    d = load_rows()
    need = needed_blocks(d)
    plan = {"rows": len(d), "points": int(d.point.nunique()), "points_missing_coords": int(d.lat.isna().sum()),
            "tiles": {t: sorted(b) for t, b in need.items()}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "plan.json").write_text(json.dumps(plan, indent=1) + "\n")
    print(json.dumps({k: v for k, v in plan.items() if k != "tiles"} | {"blocks": {t: len(b) for t, b in need.items()}}))


def cmd_search(out: Path) -> None:
    from satnet import Capped
    plan = json.loads((out / "plan.json").read_text())
    net = Capped(out / "ledger.jsonl", max_requests=200, max_bytes=30 * 1024**2)
    items = {}
    for tile in plan["tiles"]:
        lon, lat = TILES[tile]
        for y in range(2000, 2026):
            body = {"collections": ["modis-11A2-061"], "bbox": [lon - 0.01, lat - 0.01, lon + 0.01, lat + 0.01],
                    "datetime": f"{y}-03-15T00:00:00Z/{y}-10-05T23:59:59Z", "limit": 200,
                    "fields": {"include": ["id", "assets.Clear_sky_days.href"]}}
            for f in net.post_json(PC_SEARCH, body).get("features", []):
                i = f["id"]
                if not i.startswith("MOD11A2.") or f".{tile}." not in i:
                    continue
                start = datetime.strptime(i.split(".")[1][1:], "%Y%j").date()
                doy = start.timetuple().tm_yday
                if not (FIRST_DOY <= doy <= LAST_DOY):
                    continue
                k = (tile, start.isoformat())
                if k not in items or i > items[k]["id"]:      # keep the newest production
                    items[k] = {"tile": tile, "start": start.isoformat(), "id": i,
                                "href": f["assets"]["Clear_sky_days"]["href"]}
    rows = sorted(items.values(), key=lambda r: (r["tile"], r["start"]))
    (out / "items.json").write_text(json.dumps(rows) + "\n")
    print(json.dumps({"composites": len(rows), "requests": net.requests, "MB": round(net.bytes / 1e6, 2)}))


def cmd_read(out: Path) -> None:
    import cog
    from satnet import CapReached, Capped, Stop
    plan = json.loads((out / "plan.json").read_text())
    items = json.loads((out / "items.json").read_text())
    blocks_dir = out / "blocks"
    blocks_dir.mkdir(exist_ok=True)
    net = Capped(out / "ledger.jsonl", max_requests=3600, max_bytes=100 * 1024**2)
    lock, state = threading.Lock(), {"tok": None, "stop": None, "errors": 0}

    def token() -> str:
        with lock:
            if state["tok"] is None:
                state["tok"] = net.get_json(PC_TOKEN)["token"]
            return state["tok"]

    def one(it):
        f = blocks_dir / f"{it['tile']}_{it['start']}.npz"
        if f.exists() or state["stop"]:
            return
        url = f"{it['href']}?{token()}"
        fetch = lambda a, b: net.get_range(url, a, b)  # noqa: E731
        try:
            c = cog.open_cog(fetch)      # A1: the reader's 16 KB header, one request
            arrs = {}
            for br, bc in plan["tiles"][it["tile"]]:
                r0, c0 = br * BLOCK, bc * BLOCK
                arrs[f"{br}_{bc}"] = cog.read_window(c, fetch, r0, min(r0 + BLOCK, c.height), c0,
                                                     min(c0 + BLOCK, c.width)).astype(np.uint8)
            np.savez_compressed(f, **arrs)
        except (CapReached, Stop) as e:
            state["stop"] = str(e)
        except Exception as e:  # noqa: BLE001  an unreadable composite is recorded and stays missing
            with lock:
                state["errors"] += 1
                (out / "read_errors.jsonl").open("a").write(json.dumps({"id": it["id"], "error": f"{type(e).__name__}: {e}"}) + "\n")

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, items))
    print(json.dumps({"composites": len(items), "files": len(list(blocks_dir.glob("*.npz"))),
                      "requests": net.requests, "MB": round(net.bytes / 1e6, 1), "errors": state["errors"],
                      "stop": state["stop"]}))


class Sky:
    """Box means of the clear share, from the saved blocks; None where a composite or a block is missing."""

    def __init__(self, out: Path):
        self.dir = out / "blocks"
        self.starts: dict[str, list[date]] = {}
        for f in self.dir.glob("*.npz"):
            t, s = f.stem.split("_")
            self.starts.setdefault(t, []).append(date.fromisoformat(s))
        self.cache: dict[tuple[str, date], dict] = {}
        self.memo: dict = {}

    def blocks(self, tile: str, start: date):
        k = (tile, start)
        if k not in self.cache:
            f = self.dir / f"{tile}_{start.isoformat()}.npz"
            self.cache[k] = {n: clear_share(a) for n, a in np.load(f).items()} if f.exists() else None
        return self.cache[k]

    def value(self, cells: list[tuple[str, int, int]], start: date):
        vals = []
        for t, r, c in cells:
            b = self.blocks(t, start)
            if b is None:
                return None
            a = b.get(f"{r // BLOCK}_{c // BLOCK}")
            if a is None:
                return None
            vals.append(float(a[r % BLOCK, c % BLOCK]))
        return float(np.mean(vals)) if vals else None


def row_features(sky: Sky, lat: float, lon: float, d: date, arm: str) -> dict:
    cells = [tile_of(gr, gc) for gr, gc in box_cells(*global_cell(lat, lon))]
    tile = cells[len(cells) // 2][0]
    starts = sorted(sky.starts.get(tile, []))
    if arm == "P":
        d = d.replace(year=placebo_year(d.year))
    chosen = holding(starts, d) if arm == "X" else usable(starts, d)

    def value(s):
        k = (lat, lon, s)
        if k not in sky.memo:
            sky.memo[k] = sky.value(cells, s)
        return sky.memo[k]
    return sky_features(chosen, d, value)


def cmd_features(out: Path) -> None:
    d = load_rows()
    d = d[d.year.isin(list(TRAIN_YEARS) + list(TEST_YEARS))]
    sky = Sky(out)
    recs = []
    for i, r in enumerate(d[["lat", "lon", "day"]].itertuples(index=False)):
        rec = {}
        for arm in ("S", "P", "X"):
            f = row_features(sky, r.lat, r.lon, r.day, arm) if np.isfinite(r.lat) else dict.fromkeys(SKY, np.nan)
            rec |= {f"{k}_{arm}": v for k, v in f.items()}
        recs.append(rec)
    f = pd.DataFrame(recs, index=d.index)
    f.to_parquet(out / "sky_features.parquet")
    print(json.dumps({"rows": len(f), "sky8_present": {a: int(f[f"sky8_{a}"].notna().sum()) for a in "SPX"},
                      "sky16_present": {a: int(f[f"sky16_{a}"].notna().sum()) for a in "SPX"},
                      "sky_age_median": {a: float(f[f"sky_age_{a}"].median()) for a in "SPX"}}))


# --- the arms ------------------------------------------------------------------------------------------------------

def fit_arm(train: pd.DataFrame, extra: list[str]) -> dict:
    """lt_protocol.fit_fold with `extra` columns added to the boosted model's inputs; nothing else changes."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    import lt_protocol as lp
    train = train.reset_index(drop=True)
    sc = lp.inner_scores(train, lp.THIRD_CHOICES)
    w3 = lp.choose(sc, lp.THIRD_CHOICES)
    we = lp.choose({w: sc[w] for w in lp.E_WINDOWS}, lp.E_WINDOWS)
    a3, b3 = lp.fit_line(train[w3], train["temp"])
    resid = train["temp"].to_numpy(float) - (a3 + b3 * train[w3].to_numpy(float))
    feats = [c for c in lp.gbm_inputs(we) + extra if np.isfinite(train[c].to_numpy(float)).any()]
    gbm = HistGradientBoostingRegressor(**lp.GBM_PARAMS)
    gbm.fit(train[feats].to_numpy(float), resid)
    return {"w3": w3, "line": (a3, b3), "gbm": gbm, "features": feats}


def predict_arm(m: dict, df: pd.DataFrame) -> np.ndarray:
    a3, b3 = m["line"]
    return a3 + b3 * df[m["w3"]].to_numpy(float) + m["gbm"].predict(df[m["features"]].to_numpy(float))


def arm_frame(d: pd.DataFrame, f: pd.DataFrame, arm: str) -> pd.DataFrame:
    x = d.copy()
    for k in SKY:
        x[k] = f[f"{k}_{arm}"] if arm != "B" else np.nan
    return x


def rmse(e) -> float:
    e = np.asarray(e, float)
    return round(float(np.sqrt(np.mean(e ** 2))), 4) if len(e) else float("nan")


def cmd_score(out: Path) -> None:
    d = load_rows()
    d = d[d.year.isin(list(TRAIN_YEARS) + list(TEST_YEARS))]
    f = pd.read_parquet(out / "sky_features.parquet").loc[d.index]
    preds = {a: pd.Series(np.nan, index=d.index) for a in "BSPX"}
    fits = {}
    for k in sorted(d.fold.unique()):
        tr = d[(d.fold != k) & d.year.isin(TRAIN_YEARS)]
        te = d[(d.fold == k) & d.year.isin(TEST_YEARS)]
        fits[int(k)] = {"train_rows": len(tr), "train_waters": int(tr.group.nunique()), "test_rows": len(te),
                        "test_waters": int(te.group.nunique())}
        for a in "BSPX":
            extra = [] if a == "B" else SKY
            m = fit_arm(arm_frame(tr, f.loc[tr.index], a), extra)
            preds[a].loc[te.index] = predict_arm(m, arm_frame(te, f.loc[te.index], a))
            fits[int(k)][f"w3_{a}"] = m["w3"]
    test = d[d.year.isin(TEST_YEARS)].copy()
    for a in "BSPX":
        test[f"err_{a}"] = preds[a].loc[test.index] - test["temp"]
    g = test.group.to_numpy()
    e = {a: test[f"err_{a}"].to_numpy(float) for a in "BSPX"}
    s_b, s_p, x_s = boot_diff(e["S"], e["B"], g), boot_diff(e["S"], e["P"], g), boot_diff(e["X"], e["S"], g)

    def table(mask):
        sub = test[mask]
        return {"rows": int(len(sub)), "waters": int(sub.group.nunique()),
                **{f"rmse_{a}": rmse(sub[f"err_{a}"]) for a in "BSPX"},
                "s_minus_b": rmse(sub["err_S"]) - rmse(sub["err_B"]) if len(sub) else None}

    month = pd.to_datetime(test["date"]).dt.month
    present = f.loc[test.index, ["sky8_S", "sky16_S", "sky_age_S"]].notna().all(axis=1)
    res = {
        "schema": "sat-sky-lake/1", "statement": "docs/SAT-SKY-LAKE-TEMP-2026-12.md",
        "inputs_sha256": SHA, "split": {"train_years": [2000, 2012], "test_years": [2013, 2025], "folds": fits},
        "test": {"rows": int(len(test)), "waters": int(test.group.nunique())},
        "rmse": {a: rmse(e[a]) for a in "BSPX"},
        "p90_abs": {a: round(float(np.percentile(np.abs(e[a]), 90)), 3) for a in "BSPX"},
        "bias": {a: round(float(np.mean(e[a])), 3) for a in "BSPX"},
        "s_minus_b": s_b, "s_minus_p": s_p, "x_minus_s_exploratory": x_s,
        "verdict": decide(s_b, s_p),
        "reported_apart": {
            "by_month": {int(m): table(month == m) for m in sorted(month.unique())},
            "by_size_band": {str(b): table(test["size_band"] == b) for b in sorted(test["size_band"].dropna().unique())},
            "north_of_53_5": table(test["lat"] > 53.5), "south_of_53_5": table(test["lat"] <= 53.5),
            "reservoirs": table(test["reservoir"].fillna(False).astype(bool)),
            "every_sky_feature_present": table(present),
        },
        "sky_coverage_test": {"sky8": int(f.loc[test.index, "sky8_S"].notna().sum()),
                              "sky16": int(f.loc[test.index, "sky16_S"].notna().sum()),
                              "sky_age_median_days": float(f.loc[test.index, "sky_age_S"].median())},
    }
    ledger = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines() if x.strip()]
    res["network"] = {"requests": len(ledger), "MB": round(sum(r["bytes"] for r in ledger) / 1e6, 1)}
    res["credit"] = "MODIS MOD11A2 v6.1 (Wan, Hook, Hulley), NASA LP DAAC, via Microsoft Planetary Computer; EA lake temperature readings (OGL); HadUK-Grid air temperature, Met Office (OGL)"
    (REPO / "data" / "research" / "sat_sky_lake.v1.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print(json.dumps({k: res[k] for k in ("test", "rmse", "s_minus_b", "s_minus_p", "x_minus_s_exploratory", "verdict")}))


def main(argv: list[str]) -> None:
    a = argparse.ArgumentParser()
    a.add_argument("stage", choices=["plan", "search", "read", "features", "score"])
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args(argv)
    {"plan": cmd_plan, "search": cmd_search, "read": cmd_read, "features": cmd_features, "score": cmd_score}[ns.stage](ns.out)


if __name__ == "__main__":
    main(sys.argv[1:])
