"""RECOVERY-1: when is a high river back inside its usual range? (docs/RIVER-RECOVERY-2026-12.md)

    python scripts/river_recovery/recovery_backtest.py fetch   --cache <dir>
    python scripts/river_recovery/recovery_backtest.py freeze  --cache <dir>    # training years only
    python scripts/river_recovery/recovery_backtest.py heldout --cache <dir>    # once, after the frozen file is committed

`fetch` reads each gauge's EA Hydrology daily-maximum level series (OGL v3) into the cache, one request for the station
and one for the series. `freeze` fits B0 and C1 on the days before 1 October 2021 and writes
data/research/river_recovery_frozen.v1.json with its SHA-256. `heldout` refuses to run if that file, or the code that
scores it (this file's core functions), has changed since the hash, and refuses to run twice; it writes
docs/RIVER-RECOVERY-2026-12-heldout.json.

Implementation details the statement leaves open, fixed here before any scoring: a date with several rows takes the
highest valid value; a row with no value or quality Missing or Rejected is not valid; a date with no valid row is
missing.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import random
import statistics
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAUGES = ROOT / "data" / "research" / "river_level_ahead.v1.json"
FROZEN = ROOT / "data" / "research" / "river_recovery_frozen.v1.json"
OUT = ROOT / "docs" / "RIVER-RECOVERY-2026-12-heldout.json"
HYDRO = "https://environment.data.gov.uk/hydrology"
SPLIT = date(2021, 10, 1)
TEST_END = date(2025, 9, 30)
MAX_K = 14
CENSOR = 15
SEED = 20261220
RESAMPLES = 2000
UA = {"User-Agent": "swimsignal-research/1.0"}


# ----------------------------------------------------------------------------- fetch

def _get(url: str, timeout: float = 120) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch(cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    gauges = json.loads(GAUGES.read_text())["gauges"]
    log = {}
    for ref in sorted(gauges):
        f = cache / f"{ref}.csv"
        if f.exists():
            log[ref] = "cached"
            continue
        try:
            st = json.loads(_get(f"{HYDRO}/id/stations.json?wiskiID={urllib.parse.quote(ref)}"))["items"]
            ms = [m["@id"].split("/")[-1] for s in st for m in s.get("measures", []) if m["@id"].endswith("-level-max-86400-m-qualified")]
            if not ms:
                log[ref] = "no daily-max level series"
                continue
            time.sleep(1)
            body = _get(f"{HYDRO}/id/measures/{ms[0]}/readings.csv?_limit=2000000")
            f.write_bytes(body)
            log[ref] = f"{ms[0]} {len(body)} bytes"
        except Exception as e:  # noqa: BLE001 - reported, the gauge is out of scope
            log[ref] = f"error: {e}"
        time.sleep(1)
        print(ref, log[ref], file=sys.stderr)
    (cache / "fetch_log.json").write_text(json.dumps(log, indent=1))


# ----------------------------------------------------------------------------- core (hashed into the frozen file)

def read_series(text: str) -> dict[date, float]:
    """Daily max per date: the highest valid value of the date's rows; invalid rows dropped."""
    out: dict[date, float] = {}
    for row in csv.DictReader(io.StringIO(text)):
        v, q = row.get("value", ""), (row.get("quality") or "").strip()
        if v in ("", None) or q in ("Missing", "Rejected"):
            continue
        try:
            d, x = date.fromisoformat(row["date"]), float(v)
        except ValueError:
            continue
        if not math.isfinite(x):
            continue
        out[d] = max(out.get(d, -math.inf), x)
    return out


def issues(series: dict[date, float], top: float, lo: date, hi: date) -> list[dict]:
    """The first falling day of each high spell with D in [lo, hi], and its outcome K (None if a day is missing)."""
    out = []
    days = sorted(d for d in series if lo <= d <= hi)
    done_spell = False
    for d in days:
        x, p = series.get(d), series.get(d - timedelta(days=1))
        if p is None or x is None:
            continue
        if p <= top:
            done_spell = False
        if x <= top:
            done_spell = False
            continue
        if done_spell or not (p > top and x < p):
            continue
        done_spell = True
        k, ok = CENSOR, True
        for n in range(1, MAX_K + 1):
            v = series.get(d + timedelta(days=n))
            if v is None:
                ok = False
                break
            if v <= top:
                k = n
                break
        out.append({"day": d.isoformat(), "x": x, "k": k if ok else None})
    return out


def recession_pairs(series: dict[date, float], top: float, base: float, hi: date) -> list[float]:
    out = []
    for d, x in series.items():
        if d >= hi:
            continue
        y = series.get(d + timedelta(days=1))
        if y is None or d + timedelta(days=1) >= hi:
            continue
        if x > top and y > top and y < x and x - base > 0:
            out.append((y - base) / (x - base))
    return out


def c1_predict(x: float, base: float, r: float, top: float) -> int:
    for n in range(1, MAX_K + 1):
        if base + (x - base) * r ** n <= top:
            return n
    return CENSOR


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def pct(vals: list[float], q: float) -> float:
    s = sorted(vals)
    if not s:
        return 0.0
    i = (len(s) - 1) * q
    lo, hi = math.floor(i), math.ceil(i)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def fit(data: dict[str, dict[date, float]], gauges: dict) -> dict:
    """B0 and C1 parameters from days before SPLIT only."""
    first = date(1900, 1, 1)
    per, all_k, all_r = {}, [], []
    for ref, s in data.items():
        top = gauges[ref]["high"]
        train = {d: v for d, v in s.items() if d < SPLIT}
        if not train:
            continue
        iss = [i for i in issues(train, top, first, SPLIT - timedelta(days=1)) if i["k"] is not None]
        # an issue whose outcome window runs past the split is not a training issue
        iss = [i for i in iss if date.fromisoformat(i["day"]) + timedelta(days=MAX_K) < SPLIT]
        base = statistics.median(train.values())
        rs = recession_pairs(train, top, base, SPLIT)
        per[ref] = {"top": top, "base": base, "n_issues": len(iss), "ks": [i["k"] for i in iss], "rs_n": len(rs),
                    "r_own": statistics.median(rs) if rs else None, "xs": [i["x"] for i in iss],
                    "train_from": min(train).isoformat(), "train_days": len(train)}
        all_k += per[ref]["ks"]
        all_r += rs
    pooled_k, pooled_r = half_up(statistics.median(all_k)), statistics.median(all_r)
    resid_all = []
    for ref, p in per.items():
        p["b0"] = half_up(statistics.median(p["ks"])) if len(p["ks"]) >= 5 else pooled_k
        p["r"] = p["r_own"] if p["rs_n"] >= 10 else pooled_r
        p["resid"] = [k - c1_predict(x, p["base"], p["r"], p["top"]) for k, x in zip(p["ks"], p["xs"])]
        resid_all += p["resid"]
    for ref, p in per.items():
        src = p["resid"] if len(p["resid"]) >= 10 else resid_all
        p["q10"], p["q90"] = pct(src, 0.10), pct(src, 0.90)
    return {"pooled_b0": pooled_k, "pooled_r": pooled_r, "pooled_q": [pct(resid_all, 0.1), pct(resid_all, 0.9)],
            "gauges": {ref: {k: p[k] for k in ("top", "base", "r", "b0", "q10", "q90", "n_issues", "rs_n", "train_from", "train_days")}
                       for ref, p in per.items()}}


def score(data: dict[str, dict[date, float]], frozen: dict, gauges: dict) -> dict:
    rows = []
    for ref, p in frozen["gauges"].items():
        s = data.get(ref)
        if not s:
            continue
        for i in issues(s, p["top"], SPLIT, TEST_END - timedelta(days=MAX_K)):
            if i["k"] is None:
                continue
            c1 = c1_predict(i["x"], p["base"], p["r"], p["top"])
            lo, hi = max(1, math.floor(c1 + p["q10"])), min(CENSOR, math.ceil(c1 + p["q90"]))
            rows.append({"gauge": ref, "system": gauges[ref]["system"], "day": i["day"], "k": i["k"], "r1": 1,
                         "b0": p["b0"], "c1": c1, "lo": lo, "hi": hi})
    mae = lambda m, rs: sum(abs(r[m] - r["k"]) for r in rs) / len(rs)  # noqa: E731
    systems = sorted({r["system"] for r in rows})
    by = {s: [r for r in rows if r["system"] == s] for s in systems}
    rnd = random.Random(SEED)
    diffs = []
    for _ in range(RESAMPLES):
        pick = [r for s in (rnd.choice(systems) for _ in systems) for r in by[s]]
        diffs.append(mae("b0", pick) - mae("c1", pick))
    cover = sum(r["lo"] <= r["k"] <= r["hi"] for r in rows) / len(rows)
    out = {"n_issues": len(rows), "n_gauges": len({r["gauge"] for r in rows}), "n_systems": len(systems),
           "mae": {m: mae(m, rows) for m in ("r1", "b0", "c1")},
           "diff_b0_minus_c1": {"point": mae("b0", rows) - mae("c1", rows), "ci95": [pct(diffs, 0.025), pct(diffs, 0.975)]},
           "coverage80": cover, "exact": {m: sum(r[m] == r["k"] for r in rows) / len(rows) for m in ("r1", "b0", "c1")},
           "bias": {m: sum(r[m] - r["k"] for r in rows) / len(rows) for m in ("r1", "b0", "c1")},
           "censored_share": sum(r["k"] == CENSOR for r in rows) / len(rows),
           "by_system": {s: {"n": len(v), "mae_b0": mae("b0", v), "mae_c1": mae("c1", v)} for s, v in by.items()},
           "rows": rows}
    m = out["mae"]
    out["conditions"] = {
        "1_c1_le_0.9_b0_and_ci_above_0": m["c1"] <= 0.9 * m["b0"] and out["diff_b0_minus_c1"]["ci95"][0] > 0,
        "2_c1_lt_r1": m["c1"] < m["r1"],
        "3_coverage_70_90": 0.70 <= cover <= 0.90,
        "4_enough": len(rows) >= 100 and len(systems) >= 8,
    }
    c = out["conditions"]
    out["verdict"] = ("inconclusive" if not c["4_enough"] else "pass" if all(c.values())
                      else "fail on intervals only" if c["1_c1_le_0.9_b0_and_ci_above_0"] and c["2_c1_lt_r1"] else "fail on accuracy")
    return out


# ----------------------------------------------------------------------------- commands

CORE = ("read_series", "issues", "recession_pairs", "c1_predict", "half_up", "pct", "fit", "score")


def core_hash() -> str:
    import inspect
    src = "".join(inspect.getsource(globals()[n]) for n in CORE)
    return hashlib.sha256(src.encode()).hexdigest()


def load(cache: Path) -> dict[str, dict[date, float]]:
    return {f.stem: read_series(f.read_text()) for f in sorted(cache.glob("*.csv"))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "freeze", "heldout"])
    ap.add_argument("--cache", type=Path, required=True)
    a = ap.parse_args(argv)
    gauges = json.loads(GAUGES.read_text())["gauges"]
    if a.cmd == "fetch":
        fetch(a.cache)
        return 0
    data = load(a.cache)
    if a.cmd == "freeze":
        # Only days before the split are passed to the fit.
        train = {ref: {d: v for d, v in s.items() if d < SPLIT} for ref, s in data.items() if ref in gauges}
        f = fit(train, gauges)
        f.update({"project": "RECOVERY-1", "statement": "docs/RIVER-RECOVERY-2026-12.md", "split": SPLIT.isoformat(),
                  "test_end": TEST_END.isoformat(), "core_sha256": core_hash(),
                  "inputs_sha256": {f2.stem: hashlib.sha256(f2.read_bytes()).hexdigest() for f2 in sorted(a.cache.glob("*.csv"))},
                  "fetch_log": json.loads((a.cache / "fetch_log.json").read_text()) if (a.cache / "fetch_log.json").exists() else None})
        FROZEN.write_text(json.dumps(f, indent=1, sort_keys=True))
        h = hashlib.sha256(FROZEN.read_bytes()).hexdigest()
        FROZEN.with_suffix(".json.sha256").write_text(h + "\n")
        print(f"frozen {len(f['gauges'])} gauges, sha256 {h}")
        return 0
    if OUT.exists():
        print("the held-out read exists; it is read once", file=sys.stderr)
        return 1
    want = FROZEN.with_suffix(".json.sha256").read_text().strip()
    if hashlib.sha256(FROZEN.read_bytes()).hexdigest() != want:
        print("frozen file changed since its hash", file=sys.stderr)
        return 1
    frozen = json.loads(FROZEN.read_text())
    if frozen["core_sha256"] != core_hash():
        print("scoring code changed since the freeze", file=sys.stderr)
        return 1
    for ref, h in frozen["inputs_sha256"].items():
        if hashlib.sha256((a.cache / f"{ref}.csv").read_bytes()).hexdigest() != h:
            print(f"input {ref} changed since the freeze", file=sys.stderr)
            return 1
    res = score(data, frozen, gauges)
    res["frozen_sha256"] = want
    OUT.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k not in ("rows", "by_system")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
