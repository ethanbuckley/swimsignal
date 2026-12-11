"""WATER-TEMP-SUMMER, offset age check: does a C1 point offset fitted on 2000-12 only (11 or more years old) still help
on May-September 2023-25, against the frozen 2000-22 offsets and the live estimate? Development on seen rows (C1 was
scored on them). Decides whether Armathwaite (last sampled 2017) and Chilbolton (2015) keep their offsets.
Record: docs/WATER-TEMP-SUMMER-2026-12.md, section "Offset age check". Offline: no request.

    python scripts/water_temp_offset_age.py --work <scratch>

Set scratch DIPCAST_ROOT and DIPCAST_STATE before running.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import water_temp_summer_offsets as so  # noqa: E402

OLD_END = 2012                              # O12: rows from 2000-12 only
O12_BANDS = ((11, 13), (14, 16), (17, 25))  # gap in years, scored year less the point's last 2000-12 year
O22_BANDS = ((1, 3), (4, 6), (7, 10), (11, 25))
DECISION_BAND = (11, 13)
BAR_GAIN = so.BAR_GAIN                      # upper end of RMSE(O12) - RMSE(live), as C1's condition 1
MIN_POINT_ROWS = 5
SPOTS = {"NW-88006301": "River Eden, Armathwaite", "SO-G0003926": "River Test, Chilbolton Cow Common"}
PAIRS = (("o12", "live"), ("o22", "live"), ("o12", "o22"), ("recent", "live"), ("o12", "recent"))


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def fit_offsets(tr: pd.DataFrame, k: float, last_year: int) -> dict[str, float]:
    """C1's rule (sum of residuals over n + k) on the rows up to and including `last_year`, k fixed."""
    t = tr[tr["year"] <= last_year]
    return so.point_offsets(t["point"], t["res"], k)


def recent_offsets(tr: pd.DataFrame, n_by_point: pd.Series, k: float) -> dict[str, float]:
    """Each point's offset from its latest n rows (by date), n from `n_by_point`; points not in it are left out."""
    t = tr[tr["point"].isin(n_by_point.index)].sort_values(["point", "date"])
    t = t[t.groupby("point").cumcount(ascending=False) < t["point"].map(n_by_point)]
    return so.point_offsets(t["point"], t["res"], k)


def band_label(gap: pd.Series, bands) -> pd.Series:
    """'lo-hi' for each gap inside a band (both ends inclusive), else None."""
    out = pd.Series([None] * len(gap), index=gap.index, dtype=object)
    for lo, hi in bands:
        out[gap.between(lo, hi)] = f"{lo}-{hi}"
    return out


def boot_rmse(groups, blocks, errs: dict[str, np.ndarray], pairs, draws: int = so.DRAWS, seed: int = so.SEED) -> dict:
    """RMSE of each arm and RMSE differences for each (arm, reference) pair, 95% intervals by #902's two-way cluster
    bootstrap: groups and blocks drawn independently, a row weighted by its group's count times its block's count.
    The draws are the ones water_temp_days.two_way makes with the same seed (same order of calls)."""
    gc, gu = pd.factorize(pd.Series(groups).astype(str))
    bc, bu = pd.factorize(pd.Series(blocks).astype(str))
    rng = np.random.default_rng(seed)
    sq = {k: np.asarray(e, float) ** 2 for k, e in errs.items()}
    R = {k: np.empty(draws) for k in errs}
    for i in range(draws):
        wg = np.bincount(rng.integers(0, len(gu), len(gu)), minlength=len(gu)).astype(float)
        wb = np.bincount(rng.integers(0, len(bu), len(bu)), minlength=len(bu)).astype(float)
        w = wg[gc] * wb[bc]
        sw = w.sum()
        for k in errs:
            R[k][i] = math.sqrt(float(w @ sq[k]) / sw) if sw > 0 else np.nan
    out = {}
    for k, e in errs.items():
        e = np.asarray(e, float)
        out[k] = {"rmse": float(math.sqrt((e * e).mean())), "rmse_lo": float(np.nanpercentile(R[k], 2.5)),
                  "rmse_hi": float(np.nanpercentile(R[k], 97.5)), "bias": float(e.mean()),
                  "g90": float(np.quantile(np.abs(e), 0.9))}
    for a, b in pairs:
        d = R[a] - R[b]
        out[f"{a}-{b}"] = {"rmse_diff": out[a]["rmse"] - out[b]["rmse"],
                           "lo": float(np.nanpercentile(d, 2.5)), "hi": float(np.nanpercentile(d, 97.5))}
    return out


def still_helps(block: dict) -> bool | None:
    """None below the gate; else whether RMSE(O12) - RMSE(live) has its upper end at the margin or below."""
    if "stats" not in block:
        return None
    return bool(block["stats"]["o12-live"]["hi"] <= BAR_GAIN)


def age_limit(helps_by_band: dict[str, bool | None], bands=O12_BANDS) -> int | None:
    """The top of the oldest band that still helps, counting up from the first band and stopping at the first band
    that does not or is too few. None when the first band does not."""
    top = None
    for lo, hi in bands:
        if helps_by_band.get(f"{lo}-{hi}") is not True:
            break
        top = hi
    return top


def per_point(d: pd.DataFrame, errs: dict[str, np.ndarray], min_rows: int = MIN_POINT_ROWS) -> dict:
    """At points with `min_rows` or more rows: the share of points whose mean squared error each arm lowers against
    live, and the median change in the point's RMSE."""
    f = pd.DataFrame({"p": d["point"].to_numpy(), **{k: np.asarray(v, float) ** 2 for k, v in errs.items()}})
    g = f.groupby("p")
    n = g.size()
    m = g.mean()[n >= min_rows]
    out = {"points": int(len(m)), "min_rows": min_rows}
    for k in errs:
        if k == "live":
            continue
        dr = np.sqrt(m[k]) - np.sqrt(m["live"])
        out[k] = {"share_lowered": float((m[k] < m["live"]).mean()), "median_rmse_change": float(dr.median())}
    return out


def gap_curve(gap: pd.Series, e_live: np.ndarray, e_arm: np.ndarray) -> dict:
    """Point estimates by single gap year, no intervals: rows, live RMSE, arm RMSE, difference."""
    f = pd.DataFrame({"g": gap.to_numpy(), "l": np.asarray(e_live, float) ** 2, "a": np.asarray(e_arm, float) ** 2})
    out = {}
    for g, x in f.groupby("g"):
        rl, ra = math.sqrt(x["l"].mean()), math.sqrt(x["a"].mean())
        out[int(g)] = {"rows": int(len(x)), "live": rl, "arm": ra, "diff": ra - rl}
    return out


# ------------------------------------------------------------------ run
def block(d: pd.DataFrame, errs: dict[str, np.ndarray], pairs) -> dict:
    out = {"rows": int(len(d)), "groups": int(d["group"].nunique()), "points": int(d["point"].nunique())}
    if out["groups"] < so.GATE_GROUPS or out["rows"] < so.GATE_ROWS:
        out["verdict"] = "too few to judge"
        return out
    out["stats"] = boot_rmse(d["group"], so.blocks_of(d["date"]), errs, pairs)
    return out


def offsets_hash(offs: dict[str, float]) -> str:
    return hashlib.sha256(json.dumps({p: round(v, 6) for p, v in sorted(offs.items())}).encode()).hexdigest()


def run(work: Path) -> dict:
    before = so.input_hashes() | {"offsets": so.sha256(so.OFFSETS)}
    _, m = so.model()
    frozen = json.loads(so.OFFSETS.read_text())
    k = float(frozen["shrinkage"]["k"])
    o22 = frozen["offsets"]
    tr = so.training_residuals(work)
    assert tr["year"].max() <= 2022, "residuals from 2000-22 only"
    # the frozen file is reproduced from these residuals, so O12 differs from it only by the years kept
    refit = fit_offsets(tr, k, 2022)
    assert set(refit) == set(o22) and max(abs(refit[p] - o22[p]) for p in o22) < 1e-4, "not C1's offsets"
    o12 = fit_offsets(tr, k, OLD_END)
    n12 = tr[tr["year"] <= OLD_END].groupby("point").size()
    recent = recent_offsets(tr, n12, k)
    last12 = tr[tr["year"] <= OLD_END].groupby("point")["year"].max()
    last22 = tr.groupby("point")["year"].max()

    ho = pd.read_parquet(so.HELD_OUT)
    ho = ho[(ho["type"] == "river") & ho["year"].between(2023, 2025)].reset_index(drop=True)
    ho["live"] = m.predict_rows(ho)
    res: dict = {"k": k, "o22_sha256": so.sha256(so.OFFSETS), "o12_points": len(o12), "o12_values_sha256": offsets_hash(o12),
                 "held_out_rows": int(len(ho))}

    # main comparison: rows at points with a 2000-12 row, both offsets on the same rows
    d = ho[ho["point"].isin(list(o12))].reset_index(drop=True)
    live = d["live"].to_numpy(float)
    temp = d["temp"].to_numpy(float)
    errs = {"live": live - temp, "o12": so.apply_offsets(d["point"], live, o12) - temp,
            "o22": so.apply_offsets(d["point"], live, o22) - temp,
            "recent": so.apply_offsets(d["point"], live, recent) - temp}
    gap12 = d["year"] - d["point"].map(last12)
    res["all_with_o12"] = block(d, errs, PAIRS)
    s = res["all_with_o12"]["stats"]
    res["all_with_o12"]["share_of_o22_gain_kept"] = s["o12-live"]["rmse_diff"] / s["o22-live"]["rmse_diff"]
    res["o12_bands"] = {}
    lab = band_label(gap12, O12_BANDS)
    for lo, hi in O12_BANDS:
        mk = (lab == f"{lo}-{hi}").to_numpy()
        b = block(d[mk], {a: e[mk] for a, e in errs.items()}, PAIRS)
        b["still_helps"] = still_helps(b)
        if "stats" in b:
            b["share_of_o22_gain_kept"] = b["stats"]["o12-live"]["rmse_diff"] / b["stats"]["o22-live"]["rmse_diff"]
        res["o12_bands"][f"{lo}-{hi}"] = b
    helps = {band: b["still_helps"] for band, b in res["o12_bands"].items()}
    res["decision"] = {"band": f"{DECISION_BAND[0]}-{DECISION_BAND[1]}", "still_helps": helps[f"{DECISION_BAND[0]}-{DECISION_BAND[1]}"],
                       "age_limit_years": age_limit(helps)}
    res["o12_gap_curve"] = gap_curve(gap12, errs["live"], errs["o12"])
    res["per_point"] = per_point(d, errs)

    # O22 by its own gap, every held-out row whose point has an O22 offset
    d2 = ho[ho["point"].isin(list(o22))].reset_index(drop=True)
    live2, temp2 = d2["live"].to_numpy(float), d2["temp"].to_numpy(float)
    errs2 = {"live": live2 - temp2, "o22": so.apply_offsets(d2["point"], live2, o22) - temp2}
    gap22 = d2["year"] - d2["point"].map(last22)
    lab2 = band_label(gap22, O22_BANDS)
    res["o22_bands"] = {}
    for lo, hi in O22_BANDS:
        mk = (lab2 == f"{lo}-{hi}").to_numpy()
        res["o22_bands"][f"{lo}-{hi}"] = block(d2[mk], {a: e[mk] for a, e in errs2.items()}, (("o22", "live"),))
    res["o22_gap_curve"] = gap_curve(gap22, errs2["live"], errs2["o22"])

    # the two spots' own points (in-sample: the live model saw these rows)
    res["spots"] = {}
    for p, name in SPOTS.items():
        t = tr[tr["point"] == p]
        early, late = t[t["year"] <= OLD_END], t[t["year"] > OLD_END]
        res["spots"][p] = {"name": name, "rows": int(len(t)), "first_year": int(t["year"].min()),
                           "last_year": int(t["year"].max()), "rows_2000_12": int(len(early)),
                           "o22": o22.get(p), "o12": o12.get(p), "recent": recent.get(p),
                           "mean_residual_2000_12": float(early["res"].mean()) if len(early) else None,
                           "mean_residual_after_2012": float(late["res"].mean()) if len(late) else None,
                           "rows_after_2012": int(len(late)), "held_out_rows": int((ho["point"] == p).sum()),
                           "age_in_2027": 2027 - int(t["year"].max())}
    assert so.input_hashes() | {"offsets": so.sha256(so.OFFSETS)} == before, "an input changed"
    res["inputs"] = before
    (work / "age.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    return res


def _line(name: str, b: dict, pairs=PAIRS) -> str:
    s = b.get("stats")
    if not s:
        return f"{name}: {b}"
    parts = [f"{name}: rows {b['rows']} groups {b['groups']} points {b['points']} | live {s['live']['rmse']:.3f}"]
    for a in ("o12", "o22", "recent"):
        if a in s:
            parts.append(f"{a} {s[a]['rmse']:.3f}")
    for a, r in pairs:
        if f"{a}-{r}" in s:
            x = s[f"{a}-{r}"]
            parts.append(f"{a}-{r} {x['rmse_diff']:+.3f} [{x['lo']:+.3f},{x['hi']:+.3f}]")
    return " | ".join(parts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    a.work.mkdir(parents=True, exist_ok=True)
    r = run(a.work)
    print(_line("all with O12", r["all_with_o12"]))
    for band, b in r["o12_bands"].items():
        print(_line(f"O12 gap {band}", b), "| still helps:", b["still_helps"])
    for band, b in r["o22_bands"].items():
        print(_line(f"O22 gap {band}", b, (("o22", "live"),)))
    print(json.dumps({"decision": r["decision"], "per_point": r["per_point"], "spots": r["spots"]}, indent=1, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
