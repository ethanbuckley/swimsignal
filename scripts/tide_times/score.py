"""TIDE-TIMES: the one read. Frozen `tide-v1` against the gauges on the twelve held-out blocks
(docs/TIDE-TIMES-2026-12.md, "Matching and errors" and "Conditions").

    uv run python scripts/tide_times/score.py --gauges "$HOME/dipcast-scratch/tide-times/gauges" \
        --model "$HOME/dipcast-scratch/tide-times/model" --meta "$HOME/dipcast-scratch/tide-times/meta"

Refuses to run if docs/tide-times/read.json exists, if the frozen file differs from the committed one, or if
src/dipcast/tide_times.py differs from the hash the frozen file holds. Writes read.json and sites.csv in
docs/tide-times, and every matched tide to the scratch folder (events.csv) for the diagnosis.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from dipcast import tide_times as tt  # noqa: E402
from fetch_gauges import best_measures, blocks  # noqa: E402

DOCS = REPO / "docs" / "tide-times"
FROZEN = REPO / "data" / "research" / "tide_times" / "frozen.v1.json"
H = 3600
MIN_TIDES, SEED, DRAWS = 100, 20261205, 2000
# The gauge's own tide (reported only): fitted on the odd blocks, which span ten and a half months, so every wave
# but Sa and T2 (a year apart from the mean and from S2) can be told apart. Amendment 1.
OWN = [n for n in tt.WAVES if n not in ("Sa", "T2")]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def slug(s: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in s)


def unix_iso(s: str) -> int:
    return int(tt.unix(np.datetime64(s.rstrip("Z"))))


# ------------------------------------------------------------------ readings
def ea_readings(folder: Path, measures: set[str]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    acc: dict[str, dict[int, float]] = {m: {} for m in measures}
    for f in sorted(folder.glob("*.csv")):
        rows = csv.reader(open(f))
        head = next(rows)
        it, im, iv = head.index("dateTime"), head.index("measure"), head.index("value")
        for r in rows:
            if len(r) <= max(it, im, iv):
                continue
            m = r[im].rsplit("/", 1)[-1]
            if m not in acc:
                continue
            try:
                v = float(r[iv].split("|")[0])
            except ValueError:
                continue
            t = unix_iso(r[it])
            if t % 900 == 0 and np.isfinite(v):
                acc[m][t] = v
    return {m: _arr(d) for m, d in acc.items()}


def ie_readings(folder: Path, station: str) -> tuple[np.ndarray, np.ndarray]:
    d: dict[int, float] = {}
    for f in sorted(folder.glob(f"{slug(station)}_*.csv")):
        rows = list(csv.reader(open(f)))
        if len(rows) < 3:
            continue
        head = rows[0]
        it, iv, iq = head.index("time"), head.index("Water_Level_OD_Malin"), head.index("QC_Flag")
        for r in rows[2:]:
            try:
                v, q = float(r[iv]), int(float(r[iq]))
            except ValueError:
                continue
            t = unix_iso(r[it])
            if t % 900 == 0 and q in (0, 1) and np.isfinite(v) and v > -999:
                d[t] = v
    return _arr(d)


def _arr(d: dict[int, float]) -> tuple[np.ndarray, np.ndarray]:
    k = np.array(sorted(d), dtype=np.int64)
    return k, np.array([d[x] for x in k], dtype=float)


def despike(t: np.ndarray, z: np.ndarray) -> tuple[np.ndarray, np.ndarray, int]:
    """Drop a reading more than 0.5 m from the median of the readings within an hour either side."""
    keep = np.ones(len(t), bool)
    lo, hi = np.searchsorted(t, t - H), np.searchsorted(t, t + H, "right")
    for i in range(len(t)):
        if abs(z[i] - np.median(z[lo[i]:hi[i]])) > 0.5:
            keep[i] = False
    return t[keep], z[keep], int((~keep).sum())


# ------------------------------------------------------------------ matching
def estimate(t: np.ndarray, z: np.ndarray, at: float, kind: str):
    """Steps 1 to 3 of "Matching and errors": (time, height) of the series' high or low water near `at`, or a
    reason it was skipped."""
    a, b = np.searchsorted(t, at - 3 * H), np.searchsorted(t, at + 3 * H, "right")
    if b - a < 20:
        return "gap"
    w = slice(a, b)
    k = a + (int(np.argmax(z[w])) if kind == "high" else int(np.argmin(z[w])))
    tk = t[k]
    if tk - (at - 3 * H) < 1800 or (at + 3 * H) - tk < 1800:
        return "edge"
    q0, q1 = np.searchsorted(t, tk - H), np.searchsorted(t, tk + H, "right")
    if q1 - q0 < 7:
        return "gap"
    x = (t[q0:q1] - tk) / H
    c2, c1, c0 = np.polyfit(x, z[q0:q1], 2)
    if (kind == "high" and c2 >= 0) or (kind == "low" and c2 <= 0):
        return "shape"
    xv = -c1 / (2 * c2)
    if abs(xv) > 1:
        return "shape"
    return float(tk + xv * H), float(c0 - c1 * c1 / (4 * c2))


def predicted(coef, b0: date, b1: date) -> tuple[list, int, int]:
    start = tt.unix(np.datetime64(str(b0)))
    end = tt.unix(np.datetime64(str(b1 + timedelta(1))))
    ev = tt.events(coef, start, (end - start) / H)
    return [e for e in ev if e[0] - 3 * H >= start and e[0] + 3 * H <= end], int(start), int(end)


def match(coef, t, z, pred_fn=None) -> list[dict]:
    """Every predicted tide in every block, matched to the series (t, z). pred_fn(block, start, end) may replace the
    frozen fit's turning points (the diagnostics)."""
    out = []
    for k, (b0, b1) in enumerate(blocks(), 1):
        ev, s0, s1 = predicted(coef, b0, b1)
        if pred_fn is not None:
            ev = pred_fn(ev, s0, s1)
        m = (t >= s0) & (t < s1)
        if m.sum() == 0:
            out += [{"block": k, "kind": e[2], "skip": "gap"} for e in ev]
            continue
        g_mean = float(z[m].mean())
        p_mean = float(tt.level(coef, t[m].astype(float)).mean())
        for e in ev:
            g = estimate(t, z, e[0], e[2])
            row = {"block": k, "kind": e[2], "t_pred": e[0], "h_pred": e[1] - p_mean}
            if isinstance(g, str):
                row["skip"] = g
            else:
                row.update(t_gauge=g[0], h_gauge=g[1] - g_mean, err_min=(e[0] - g[0]) / 60,
                           err_h=(e[1] - p_mean) - (g[1] - g_mean))
                a = np.searchsorted(t, e[0] - 3 * H)
                low3 = np.sort(z[a:np.searchsorted(t, e[0] + 3 * H, "right")])[:3]
                row["low3_spread"], row["low1"] = float(low3[-1] - low3[0]), float(low3[0])
            out.append(row)
    for prev, cur in zip(out, out[1:]):      # the rise: a matched low water and the matched high water after it
        if prev["kind"] == "low" and cur["kind"] == "high" and "err_min" in prev and "err_min" in cur \
                and prev["block"] == cur["block"]:
            cur["rise_pred"] = cur["h_pred"] - prev["h_pred"]
            cur["rise_gauge"] = cur["h_gauge"] - prev["h_gauge"]
    return out


def stats(rows: list[dict], z_all: np.ndarray) -> dict:
    hw = [r for r in rows if r["kind"] == "high" and "err_min" in r]
    lw = [r for r in rows if r["kind"] == "low" and "err_min" in r]
    rs = [r for r in hw if "rise_pred" in r]

    def summ(xs):
        a = np.abs([r["err_min"] for r in xs])
        return {"n": len(xs), "median_abs_min": round(float(np.median(a)), 1) if len(a) else None,
                "p90_abs_min": round(float(np.percentile(a, 90)), 1) if len(a) else None,
                "median_signed_min": round(float(np.median([r["err_min"] for r in xs])), 1) if len(a) else None}

    out = {"high": summ(hw), "low": summ(lw),
           "skipped": {k: sum(r.get("skip") == k for r in rows) for k in ("gap", "edge", "shape")}}
    out["high"]["pass"] = bool(len(hw) >= MIN_TIDES and out["high"]["median_abs_min"] <= 15
                               and out["high"]["p90_abs_min"] <= 30)
    p1 = float(np.percentile(z_all, 1)) if len(z_all) else np.nan
    dry = sum(r["low3_spread"] <= 0.01 and r["low1"] - p1 <= 0.02 for r in lw)
    out["low"]["drying"] = bool(lw) and dry / len(lw) > 0.10
    out["low"]["drying_share"] = round(dry / len(lw), 3) if lw else None
    out["low"]["pass"] = bool(len(lw) >= MIN_TIDES and not out["low"]["drying"]
                              and out["low"]["median_abs_min"] <= 15 and out["low"]["p90_abs_min"] <= 30)
    if rs:
        rise = np.median([r["rise_gauge"] for r in rs])
        rel = np.abs([r["rise_pred"] - r["rise_gauge"] for r in rs]) / rise
        out["rise"] = {"n": len(rs), "median_gauge_m": round(float(rise), 2),
                       "median_abs_rel": round(float(np.median(rel)), 3), "p90_abs_rel": round(float(np.percentile(rel, 90)), 3),
                       "median_signed_m": round(float(np.median([r["rise_pred"] - r["rise_gauge"] for r in rs])), 2)}
        out["rise"]["pass"] = bool(len(rs) >= MIN_TIDES and out["rise"]["median_abs_rel"] <= 0.10
                                   and out["rise"]["p90_abs_rel"] <= 0.20)
    else:
        out["rise"] = {"n": 0, "pass": False}
    hh = np.abs([r["err_h"] for r in hw])
    out["high_height"] = {"median_abs_m": round(float(np.median(hh)), 3) if len(hh) else None,
                          "p90_abs_m": round(float(np.percentile(hh, 90)), 3) if len(hh) else None}
    return out


def boot(rows: list[dict], kind: str) -> dict | None:
    xs = [r for r in rows if r["kind"] == kind and "err_min" in r]
    if len(xs) < MIN_TIDES:
        return None
    by = {}
    for r in xs:
        by.setdefault(r["block"], []).append(abs(r["err_min"]))
    keys = sorted(by)
    rng = np.random.default_rng(SEED)
    med, p90 = [], []
    for _ in range(DRAWS):
        a = np.concatenate([by[keys[i]] for i in rng.integers(0, len(keys), len(keys))])
        med.append(np.median(a))
        p90.append(np.percentile(a, 90))
    q = lambda v: [round(float(np.percentile(v, 2.5)), 1), round(float(np.percentile(v, 97.5)), 1)]
    return {"median_abs_min": q(med), "p90_abs_min": q(p90)}


# ------------------------------------------------------------------ the read
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gauges", type=Path, required=True)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--meta", type=Path, required=True)
    a = ap.parse_args()
    if (DOCS / "read.json").exists():
        raise SystemExit("docs/tide-times/read.json exists: the read was made")
    raw = FROZEN.read_bytes()
    committed = subprocess.run(["git", "show", f"HEAD:{FROZEN.relative_to(REPO)}"], cwd=REPO, capture_output=True).stdout
    if sha(raw) != sha(committed):
        raise SystemExit("frozen.v1.json differs from the committed file")
    frozen = json.loads(raw)
    if sha((REPO / "src" / "dipcast" / "tide_times.py").read_bytes()) != frozen["tide_times_py_sha256"]:
        raise SystemExit("src/dipcast/tide_times.py differs from the frozen hash")
    gauges = {r["station"]: r for r in csv.DictReader(open(DOCS / "gauges.csv"))}
    settings = {r["station"]: r["setting"] for r in csv.DictReader(open(DOCS / "settings.csv"))}
    best = best_measures(a.meta)
    want = set()
    for sid in frozen["sites"]:
        g = gauges[sid]
        if g["network"] != "ie":
            want |= {g["measure"]} | {best[r] for r in g["same_place"].split() if r in best}
    ea = ea_readings(a.gauges / "ea", want)
    sites, events = {}, []
    for sid, f in frozen["sites"].items():
        g, coef = gauges[sid], np.array(f["coef"])
        tries = [(sid, g["measure"])] + ([(r, best[r]) for r in g["same_place"].split() if r in best]
                                         if g["network"] != "ie" else [])
        got = None
        for station, measure in tries:     # the first with enough tides; else the one with the most
            t, z = ie_readings(a.gauges / "ie", sid) if g["network"] == "ie" else ea.get(measure, _arr({}))
            t, z, spikes = despike(t, z)
            rows = match(coef, t, z)
            st = stats(rows, z)
            if got is None or st["high"]["n"] > got[4]["high"]["n"]:
                got = (station, measure, t, z, st, rows, spikes)
            if st["high"]["n"] >= MIN_TIDES:
                break
        station, measure, t, z, st, rows, spikes = got
        st.update(station_used=station, measure=measure, readings=int(len(t)), spikes=spikes,
                  boot_high=boot(rows, "high"), boot_low=boot(rows, "low"))
        # diagnostics, reported only
        box = np.load(a.model / f"ssh_{slug(sid)}.npz")
        mt = tt.unix(box["time"]).astype(np.int64)
        mz = box["zos"][:, f["square"]["i"], f["square"]["j"]].astype(float)
        ok = np.isfinite(mz)
        day = stats(match(coef, t, z, _series_rule(mt[ok], mz[ok])), z)
        st["diag_model_on_the_day"] = day["high"] | {"low_median_abs_min": day["low"]["median_abs_min"]}
        st["diag_same_rule"] = stats(match(coef, t, z, _series_rule(t, tt.level(coef, t.astype(float)))), z)["high"]
        st["diag_gauge_own_tide"] = _own_tide(t, z)
        st["kind_of_value"] = g["value"]
        st.update(network=g["network"], label=g["label"], setting=settings.get(sid), lat=f["lat"], lon=f["lon"],
                  square_km=f["square"]["km"], square_depth=f["square"]["depth"], m2=f["m2"])
        sites[sid] = st
        events += [{"site": sid, **r} for r in rows]
        print(f"{sid:12} {g['network']:8} HW n={st['high']['n']:3} med={st['high']['median_abs_min']} "
              f"p90={st['high']['p90_abs_min']} {'PASS' if st['high']['pass'] else 'fail'}", flush=True)
    read = decide(sites, frozen)
    read["sites"] = sites
    (DOCS / "read.json").write_text(json.dumps(read, indent=1) + "\n")
    _table(sites)
    with open(a.gauges / "events.csv", "w", newline="") as fh:
        cols = sorted({k for r in events for k in r})
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(events)
    print(json.dumps({k: v for k, v in read.items() if k != "sites"}, indent=1))
    return 0


def _series_rule(ts, zs):
    """For the diagnostics: each predicted tide replaced by the high or low water that step 3's quadratic finds in
    another series near it (the model's own sea level on the day, or the prediction at the gauge's timestamps)."""
    def fn(ev, s0, s1):
        m = (ts >= s0) & (ts < s1)
        out = []
        for e in ev:
            g = estimate(ts[m], zs[m], e[0], e[2])
            if not isinstance(g, str):
                out.append((g[0], g[1], e[2]))
        return out
    return fn


def _own_tide(t, z):
    """The gauge's own tide: OWN's waves fitted to the odd blocks, its turning points matched in the even ones."""
    if len(t) < 1000:
        return None
    first = np.zeros(len(t), bool)
    for k, (b0, b1) in enumerate(blocks(), 1):
        if k % 2:
            first |= (t >= tt.unix(np.datetime64(str(b0)))) & (t < tt.unix(np.datetime64(str(b1 + timedelta(1)))))
    if first.sum() < 1000:
        return None
    cols = [0] + [c for n in OWN for c in (2 * list(tt.WAVES).index(n) + 1, 2 * list(tt.WAVES).index(n) + 2)]
    x = tt.design(t[first].astype(float))[:, cols]
    c = np.linalg.lstsq(x, z[first], rcond=None)[0]
    full = np.zeros(1 + 2 * len(tt.WAVES))
    full[cols] = c
    rows = [r for r in match(full, t, z) if r["block"] % 2 == 0]
    s = stats(rows, z)
    return {"high": s["high"], "low_median_abs_min": s["low"]["median_abs_min"]}


def decide(sites: dict, frozen: dict) -> dict:
    def share(net, item, extra=lambda s: True):
        scored = [s for s in sites.values() if s["network"] == net and s["high"]["n"] >= MIN_TIDES and extra(s)]
        n_ok = sum(s[item]["pass"] for s in scored)
        return {"scored": len(scored), "pass": n_ok, "share": round(n_ok / len(scored), 3) if scored else None,
                "met": bool(scored) and n_ok / len(scored) >= 0.8}
    c1 = share("national", "high")
    c2 = share("national", "low", lambda s: not s["low"]["drying"] and s["low"]["n"] >= MIN_TIDES)
    c3 = share("national", "rise", lambda s: s["rise"]["n"] >= MIN_TIDES)
    ie = {"high": share("ie", "high"),
          "low": share("ie", "low", lambda s: not s["low"]["drying"] and s["low"]["n"] >= MIN_TIDES),
          "rise": share("ie", "rise", lambda s: s["rise"]["n"] >= MIN_TIDES)}
    c4_ok = ie["high"]["scored"] >= 8
    withhold = {item: sorted(sid for sid, s in sites.items() if s["high"]["n"] >= MIN_TIDES and not s[item]["pass"]
                             and not (item == "low" and (s["low"]["drying"] or s["low"]["n"] < MIN_TIDES))
                             and not (item == "rise" and s["rise"]["n"] < MIN_TIDES))
                for item in ("high", "low", "rise")}
    every = {}
    for net in ("national", "ea", "ie"):
        every[net] = share(net, "high")
    return {"method": frozen["method"], "frozen_sha256": sha(FROZEN.read_bytes()),
            "C1_high_water_GB_NI": c1, "C2_low_water": c2, "C3_rise": c3,
            "C4_ireland": {"enough_sites": c4_ok, **ie,
                           "high": ie["high"] | {"met": c4_ok and ie["high"]["met"] and c1["met"]},
                           "low": ie["low"] | {"met": c4_ok and ie["low"]["met"] and c2["met"]},
                           "rise": ie["rise"] | {"met": c4_ok and ie["rise"]["met"] and c3["met"]}},
            "inconclusive": c1["scored"] < 20, "high_water_by_network": every,
            "withhold_within_15_km_of": withhold, "no_square": frozen["no_square"]}


def _table(sites: dict) -> None:
    cols = ["site", "label", "network", "setting", "square_km", "square_depth", "m2", "kind", "hw_n", "hw_median",
            "hw_p90", "hw_signed", "hw_pass", "lw_n", "lw_median", "lw_p90", "lw_drying", "lw_pass", "rise_m",
            "rise_median_rel", "rise_p90_rel", "rise_pass", "model_day_hw_median", "own_tide_hw_median"]
    with open(DOCS / "sites.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for sid, s in sorted(sites.items(), key=lambda kv: (-kv[1]["lat"], kv[1]["lon"])):
            own = s.get("diag_gauge_own_tide") or {}
            w.writerow([sid, s["label"], s["network"], s["setting"], s["square_km"], s["square_depth"], s["m2"],
                        s["kind_of_value"], s["high"]["n"], s["high"]["median_abs_min"], s["high"]["p90_abs_min"],
                        s["high"]["median_signed_min"], int(s["high"]["pass"]), s["low"]["n"],
                        s["low"]["median_abs_min"], s["low"]["p90_abs_min"], int(s["low"]["drying"]),
                        int(s["low"]["pass"]), s["rise"].get("median_gauge_m"), s["rise"].get("median_abs_rel"),
                        s["rise"].get("p90_abs_rel"), int(s["rise"]["pass"]),
                        s["diag_model_on_the_day"]["median_abs_min"], (own.get("high") or {}).get("median_abs_min")])


if __name__ == "__main__":
    raise SystemExit(main())
