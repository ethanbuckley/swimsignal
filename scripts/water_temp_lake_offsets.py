"""LAKE-TEMP L1: the summer lake estimate less each lake's own shrunken past error (the lake version of #916's C1).
Record: docs/WATER-TEMP-LAKES-OFFSET-2026-12.md. Development evidence on seen years. Offline: no request is sent.
Reads #419's lake features file, the lake observations export and the frozen live model, all read only and hashed
before and after.

    python scripts/water_temp_lake_offsets.py freeze --work <scratch>   # offsets from 2000-22 readings only
    python scripts/water_temp_lake_offsets.py score  --work <scratch>   # once: 2023-26 rows, split halves

Set scratch DIPCAST_ROOT and DIPCAST_STATE before running.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (REPO / "src", HERE, HERE / "lake_temp_local_model", HERE / "lake_temperature_eval",
          HERE / "water_temperature_model_eval", HERE / "coastal_c1"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import water_temp_days as wd  # noqa: E402
import water_temp_summer_offsets as c1  # noqa: E402

FEATURES = wd.PRIVATE / "lake-test" / "work" / "features.parquet"
FEATURES_SHA = "fe42bd203ed50251909bab23220547843224177eccd6f03171cfd1befb436dc3"
OBS = REPO / "data" / "research" / "lake_temperature_obs.v1.json"
OFFSETS = REPO / "docs" / "WATER-TEMP-LAKES-OFFSET-2026-12-offsets.json"
OFFSETS_SHA = "5b2298f3a9d0ec040674511c4cf1b4a7437c489caecc77d9944b5416a198aa36"   # frozen 11 Dec, committed before `score`
SCORE_OUT = REPO / "docs" / "WATER-TEMP-LAKES-OFFSET-2026-12-score.json"

OFFSET_YEARS = (2000, 2022)
RECENT_YEARS = (2012, 2022)
SCORE_YEARS = (2023, 2026)
LARGE_KM2 = 1.0
MIN_N = 10                # lakes used for k and for the split halves
BAR_GAIN = -0.05          # condition 1: upper end of RMSE(L1) - RMSE(live)
BAR_G90 = 3.0             # condition 2: upper end of L1's 9-in-10 error
GATE_GROUPS, GATE_ROWS = 30, 300
SEED, DRAWS = 20261211, 2000
AIR = ("a1", "a7", "a30")


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def shown(x) -> np.ndarray:
    """What the page shows: a whole degree, not below 0."""
    return np.round(np.maximum(np.asarray(x, float), 0.0))


def mask_truth_after(df: pd.DataFrame, last_year: int) -> pd.DataFrame:
    """A copy with every reading after `last_year` removed, so a stage that must not see them cannot."""
    d = df.copy()
    d.loc[d["year"] > last_year, "temp"] = np.nan
    return d


def lake_offsets(lake: pd.Series, res: pd.Series, k: float) -> dict[str, float]:
    """Each lake's offset: the sum of its residuals (estimate minus reading) over (n + k). C1's rule."""
    return c1.point_offsets(lake, res, k)


def lake_point_sums(lake: pd.Series, point: pd.Series, res: pd.Series) -> dict[str, dict[str, list]]:
    """{lake: {point: [sum of residuals, rows]}}, for the other-points variant."""
    g = pd.DataFrame({"l": lake.to_numpy(), "p": point.to_numpy(), "r": res.to_numpy(float)}).groupby(["l", "p"])["r"]
    out: dict[str, dict[str, list]] = {}
    for (lk, pt), s, n in zip(g.sum().index, g.sum().to_numpy(), g.size().to_numpy()):
        out.setdefault(str(lk), {})[str(pt)] = [float(s), int(n)]
    return out


def other_point_offset(sums: dict[str, dict[str, list]], lake: str, point: str, k: float) -> float:
    """The lake's offset from its other points' rows only; NaN when the lake has no other point with rows."""
    pts = sums.get(lake)
    if not pts:
        return float("nan")
    s = sum(v[0] for p, v in pts.items() if p != point)
    n = sum(v[1] for p, v in pts.items() if p != point)
    return float(s / (n + k)) if n > 0 else float("nan")


def apply(lake: pd.Series, raw, offsets: dict[str, float]) -> np.ndarray:
    """The candidate: the live estimate less the lake's offset; unchanged at a lake with no offset."""
    return np.asarray(raw, float) - lake.map(offsets).fillna(0.0).to_numpy(float)


def halves(lake: pd.Series, date: pd.Series, res: pd.Series, how: str, min_n: int = MIN_N) -> dict:
    """Each lake's residuals in date order split in two: 'alternate' (C1's split) or 'chrono' (the first half of its
    rows and the second; an odd row goes to the later half). The covariance of the halves' lake means estimates the
    variance of a lasting lake offset, free of reading noise; `share` is that over the residual variance."""
    d = pd.DataFrame({"l": lake.to_numpy(), "t": pd.to_datetime(date).to_numpy(), "e": res.to_numpy(float)})
    d = d.sort_values(["l", "t"], kind="mergesort")
    n = d.groupby("l")["e"].transform("size")
    d = d[n >= min_n].copy()
    i = d.groupby("l").cumcount()
    if how == "alternate":
        d["h"] = i % 2
    elif how == "chrono":
        d["h"] = (i >= d.groupby("l")["e"].transform("size") // 2).astype(int)
    else:
        raise ValueError(how)
    h = d.groupby(["l", "h"])["e"].mean().unstack()
    if len(h) < 3:
        return {"lakes": int(len(h)), "corr": float("nan"), "offset_var": float("nan"), "share": float("nan"), "means": {}}
    cov = float(np.cov(h[0], h[1])[0, 1])
    return {"lakes": int(len(h)), "corr": float(np.corrcoef(h[0], h[1])[0, 1]), "offset_var": cov,
            "share": cov / float(d["e"].var()),
            "means": {str(k): [float(a), float(b)] for k, a, b in zip(h.index, h[0], h[1])}}


def verdict(all_rows: dict, large: dict | None) -> dict:
    c1_ok = bool(all_rows["cand-live"]["hi"] <= BAR_GAIN)
    c2_all = bool(all_rows["cand"]["g90_hi"] <= BAR_G90)
    c2_large = None if large is None else bool(large["cand"]["g90_hi"] <= BAR_G90)
    c2 = c2_all and (c2_large is not False)
    return {"condition_1": c1_ok, "condition_2_all": c2_all, "condition_2_large": c2_large, "passes": c1_ok and c2}


def size_band(area: pd.Series) -> pd.Series:
    a = area.astype(float)
    return pd.Series(np.where(a.isna(), "unknown", np.where(a >= LARGE_KM2, "1 km2 and over", "under 1 km2")),
                     index=area.index)


# ------------------------------------------------------------------ inputs
def input_hashes() -> dict:
    return {"features": wd.sha256(FEATURES), "lake_obs": wd.sha256(OBS),
            **{p.name: wd.sha256(p) for p in wd.FROZEN}}


def linked_lakes() -> dict[str, str]:
    """{#419 group: lake name} for the lakes with a listed spot in the observations export."""
    d = json.loads(OBS.read_text())
    return {f"lake:{x['wb_id']}": x["name"] for x in d["lakes"] if x.get("spots")}


def load_rows(model, last_truth_year: int) -> pd.DataFrame:
    """#419's lake rows as #698 kept them, the row's air (HadUK to 2025, bridged Open-Meteo in 2026) in a1/a7/a30, and
    the live route's unrounded estimate `live`. Readings after `last_truth_year` are removed before anything else."""
    import llm_run
    if wd.sha256(FEATURES) != FEATURES_SHA:
        raise SystemExit("the lake features file is not the one the record names")
    f = pd.read_parquet(FEATURES)
    f = mask_truth_after(f, last_truth_year)
    keep = (f["hk_ok"] & f["year"].le(2025)) | (f["om_ok"] & f["year"].eq(2026))
    f = f[keep].reset_index(drop=True)
    om = f["year"].eq(2026).to_numpy()
    for c in AIR:
        f[c] = np.where(om, f[f"{c}_om"], f[f"{c}_hk"])
    f["live"] = llm_run.live_deployed(model, f)
    f["date"] = pd.to_datetime(f["date"])
    f["band"] = size_band(f["lake_area_km2"])
    return f


def model():
    from dipcast.model import water_temp as wt
    wd.check_frozen()
    return wt.load(wd.MODEL_FILE, winter_path=None)


# ------------------------------------------------------------------ stages
def fit(tr: pd.DataFrame) -> dict:
    res = tr["live"] - tr["temp"]
    k = c1.shrink_k(tr["group"], res, MIN_N)
    k["lakes"] = k.pop("points")
    return {"k": k, "offsets": lake_offsets(tr["group"], res, k["k"]),
            "rows": {str(g): int(n) for g, n in tr.groupby("group").size().items()}}


def cmd_freeze(work: Path) -> dict:
    before = input_hashes()
    f = load_rows(model(), OFFSET_YEARS[1])
    tr = f[f["year"].between(*OFFSET_YEARS)].reset_index(drop=True)
    assert tr["temp"].notna().all() and f.loc[f["year"] > OFFSET_YEARS[1], "temp"].isna().all()
    main = fit(tr)
    rec = fit(tr[tr["year"].between(*RECENT_YEARS)].reset_index(drop=True))
    out = {"rule": "offset = sum(live - reading) / (n + k) per lake (#419 water group), May-September 2000-22, HadUK "
                   "air; k = within / between lake variance of those residuals (lakes with 10 or more rows)",
           "features_sha256": FEATURES_SHA, "frozen_model": {p.name: h for p, h in wd.FROZEN.items()},
           "L1": main, "recent_2012_22": rec,
           "point_sums": lake_point_sums(tr["group"], tr["point"], tr["live"] - tr["temp"]),
           "linked_lakes": linked_lakes()}
    OFFSETS.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    assert input_hashes() == before, "an input changed"
    print(json.dumps({"k": main["k"], "lakes with an offset": len(main["offsets"]), "rows": len(tr),
                      "recent k": rec["k"], "sha256": wd.sha256(OFFSETS)}, indent=1))
    return out


def block(d: pd.DataFrame, errs: dict[str, np.ndarray], refs: dict[str, str], gate: bool = True,
          draws: int = DRAWS) -> dict:
    out = {"rows": int(len(d)), "groups": int(d["group"].nunique())}
    if gate and (out["groups"] < GATE_GROUPS or out["rows"] < GATE_ROWS):
        out["verdict"] = "too few to judge"
        return out
    if not gate and (out["groups"] < GATE_GROUPS or out["rows"] < GATE_ROWS):
        out["few"] = True
    out["stats"] = wd.two_way(d["group"], c1.blocks_of(d["date"]), errs, refs, draws=draws, seed=SEED)
    return out


def cmd_score(work: Path, draws: int = DRAWS) -> dict:
    if not OFFSETS_SHA or wd.sha256(OFFSETS) != OFFSETS_SHA:
        raise SystemExit("the offsets file is not the one committed in the script")
    before = input_hashes() | {"offsets": wd.sha256(OFFSETS)}
    fz = json.loads(OFFSETS.read_text())
    off, off_r, k = fz["L1"]["offsets"], fz["recent_2012_22"]["offsets"], fz["L1"]["k"]["k"]
    linked = fz["linked_lakes"]
    f = load_rows(model(), SCORE_YEARS[1])
    sc = f[f["year"].between(*SCORE_YEARS)].reset_index(drop=True)
    live = sc["live"].to_numpy(float)
    cand = apply(sc["group"], live, off)
    rec = apply(sc["group"], live, off_r)
    o = np.array([other_point_offset(fz["point_sums"], g, p, k) for g, p in zip(sc["group"], sc["point"])])
    oth = live - np.nan_to_num(o, nan=0.0)
    t = sc["temp"].to_numpy(float)
    errs = {"cand": shown(cand) - t, "live": shown(live) - t, "recent": shown(rec) - t, "other_points": shown(oth) - t}
    refs = {"cand": "live", "recent": "live", "other_points": "live"}

    def sub(mask, gate=True):
        m = np.asarray(mask, bool)
        return block(sc[m], {a: e[m] for a, e in errs.items()}, refs, gate, draws)

    res: dict = {"rows": int(len(sc)), "lakes": int(sc["group"].nunique()),
                 "share_with_offset": float(sc["group"].isin(list(off)).mean()),
                 "share_with_other_point_offset": float(np.isfinite(o).mean())}
    res["all"] = sub(np.ones(len(sc)))
    res["large"] = sub(sc["band"].eq("1 km2 and over"))
    res["verdict"] = verdict(res["all"]["stats"], res["large"].get("stats"))
    res["with_offset"] = sub(sc["group"].isin(list(off)))
    res["linked_15"] = sub(sc["group"].isin(list(linked)), gate=False)
    res["years_2023_25"] = sub(sc["year"].le(2025))
    res["year_2026"] = sub(sc["year"].eq(2026))
    res["by_band"] = {b: sub(sc["band"].eq(b)) for b in ("under 1 km2", "1 km2 and over", "unknown")}
    res["by_year"] = {int(y): {"live": c1.stats(errs["live"][g.index]), "cand": c1.stats(errs["cand"][g.index])}
                      for y, g in sc.groupby("year")}
    res["by_month"] = {int(mo): {"live": c1.stats(errs["live"][g.index]), "cand": c1.stats(errs["cand"][g.index])}
                       for mo, g in sc.groupby(sc["date"].dt.month)}
    res["unrounded"] = {"live": c1.stats(live - t), "cand": c1.stats(cand - t)}
    res["linked_each"] = {}
    for g, name in sorted(linked.items(), key=lambda x: x[1]):
        m = sc["group"].eq(g).to_numpy()
        res["linked_each"][name] = {
            "group": g, "offset_rows_2000_22": fz["L1"]["rows"].get(g, 0), "offset": off.get(g),
            "offset_recent": off_r.get(g), "rows_2023_26": int(m.sum()),
            **({"live": c1.stats(errs["live"][m]), "cand": c1.stats(errs["cand"][m])} if m.any() else {})}
    # split halves on the offset years' residuals (unrounded), and the offset against the later mean error
    tr = f[f["year"].between(*OFFSET_YEARS)].reset_index(drop=True)
    r = tr["live"] - tr["temp"]
    res["split_half"] = {how: halves(tr["group"], tr["date"], r, how) for how in ("alternate", "chrono")}
    for how in ("alternate", "chrono"):
        means = res["split_half"][how].pop("means")
        res["split_half"][how]["linked"] = {linked[g]: {"first": v[0], "second": v[1], "same_sign": bool(v[0] * v[1] > 0)}
                                            for g, v in means.items() if g in linked}
    later = pd.DataFrame({"g": sc["group"], "e": live - t}).groupby("g")["e"].agg(["mean", "size"])
    later = later[later["size"] >= MIN_N]
    both = [g for g in later.index if fz["L1"]["rows"].get(g, 0) >= MIN_N]
    res["offset_vs_later"] = {"lakes": len(both), "corr": float(np.corrcoef([off[g] for g in both],
                                                                           later.loc[both, "mean"])[0, 1])
                              if len(both) >= 3 else float("nan")}
    assert input_hashes() | {"offsets": wd.sha256(OFFSETS)} == before, "an input changed"
    res["inputs"] = before
    (work / "score.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    shutil.copyfile(work / "score.json", SCORE_OUT)
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("freeze", "score"))
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    a.work.mkdir(parents=True, exist_ok=True)
    if a.stage == "freeze":
        cmd_freeze(a.work)
    else:
        r = cmd_score(a.work)
        print(json.dumps(r["verdict"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
