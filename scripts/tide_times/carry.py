"""TIDE-TIMES `tide-v2`: tide-v1's high and low water moved by a time offset carried from other tide gauges
(docs/TIDE-TIMES-2026-12.md, "tide-v2").

    # 1. development, on tide-v1's seen blocks only: which carry rule, leave-one-gauge-out
    uv run python scripts/tide_times/carry.py develop --events "$HOME/dipcast-scratch/tide-times/gauges/events.csv"
    # 2. freeze the offsets and the chosen rule
    uv run python scripts/tide_times/carry.py freeze --events "$HOME/dipcast-scratch/tide-times/gauges/events.csv" \
        --variant <A|B|C>
    # 3. the one read, on the gap days
    uv run python scripts/tide_times/carry.py score --gauges "$HOME/dipcast-scratch/tide-times/gauges-gaps" \
        --meta "$HOME/dipcast-scratch/tide-times/meta"

An offset is a gauge's median signed time error (predicted minus measured, minutes) over tide-v1's twelve blocks,
for high water and for low water apart. A place's carried offset comes from other gauges within MAX_KM (rule A, B
or C below). The corrected time is tide-v1's time minus the carried offset. Heights are not changed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import subprocess
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_gauges  # noqa: E402
import score  # noqa: E402
from dipcast import tide_times as tt  # noqa: E402

DOCS = REPO / "docs" / "tide-times"
FROZEN_V1 = REPO / "data" / "research" / "tide_times" / "frozen.v1.json"
CARRY = REPO / "data" / "research" / "tide_times" / "carry.v2.json"
DEVELOP = DOCS / "v2_develop.json"
READ_V2 = DOCS / "read_v2.json"
MAX_KM = 50.0            # donors farther than this give nothing; 95% of English and Welsh beaches have a gauge nearer
MIN_KM = 1.0             # inverse-distance weights use at least this distance
MIN_TIDES = 100
WITHHOLD_KM = 15.0
COAST = {"harbour", "open coast"}     # rule C's donors
VARIANTS = ("A", "B", "C")


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot((a[0] - b[0]) * 111.2, (a[1] - b[1]) * 111.2 * math.cos(math.radians((a[0] + b[0]) / 2)))


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def carried(at: tuple[float, float], donors: dict[str, dict], variant: str, leave_out: str | None = None):
    """The offset (minutes) carried to the place `at`, and the donors used [(id, km)], or (None, []) when no donor
    is within MAX_KM. donors: {id: {"lat", "lon", "offset", "setting"}}.

    A: the nearest donor's offset.
    B: the two nearest donors' offsets, weighted by 1 / distance (at least MIN_KM); one if only one is in range.
    C: as B, with only harbour and open coast gauges as donors (not estuary or river mouth)."""
    near = sorted((km(at, (d["lat"], d["lon"])), k) for k, d in donors.items()
                  if k != leave_out and (variant != "C" or d["setting"] in COAST))
    near = [(d, k) for d, k in near if d <= MAX_KM][: 1 if variant == "A" else 2]
    if not near:
        return None, []
    w = np.array([1 / max(d, MIN_KM) for d, _ in near])
    off = float(np.dot(w, [donors[k]["offset"] for _, k in near]) / w.sum())
    return off, [(k, round(d, 1)) for d, k in near]


def passes(err: np.ndarray) -> bool:
    a = np.abs(err)
    return err.size >= MIN_TIDES and float(np.median(a)) <= 15 and float(np.percentile(a, 90)) <= 30


def v1_sites() -> dict[str, dict]:
    """tide-v1's scored sites with position, network, setting and whether low water was judged (not drying)."""
    read = json.loads((DOCS / "read.json").read_text())["sites"]
    return {k: {"lat": s["lat"], "lon": s["lon"], "network": s["network"], "setting": s["setting"],
                "high_n": s["high"]["n"], "low_n": s["low"]["n"], "drying": s["low"]["drying"]}
            for k, s in read.items()}


def offsets(events: Path, sites: dict[str, dict]) -> dict[str, dict[str, dict]]:
    """{kind: {site: {"offset", "n"}}}: the median signed error of each site's matched tides on the seen blocks, for
    sites with at least MIN_TIDES of that kind (low water: not drying)."""
    ev = defaultdict(list)
    for r in csv.DictReader(open(events)):
        if not r["skip"] and r["err_min"]:
            ev[(r["site"], r["kind"])].append(float(r["err_min"]))
    out = {"high": {}, "low": {}}
    for (sid, kind), e in ev.items():
        if len(e) >= MIN_TIDES and not (kind == "low" and sites[sid]["drying"]):
            out[kind][sid] = {"offset": round(float(np.median(e)), 2), "n": len(e)}
    return out


def donors_for(kind: str, offs: dict, sites: dict) -> dict[str, dict]:
    return {k: {"lat": sites[k]["lat"], "lon": sites[k]["lon"], "setting": sites[k]["setting"], "offset": v["offset"]}
            for k, v in offs[kind].items()}


# ------------------------------------------------------------------ 1. development on the seen blocks
def do_develop(a) -> int:
    sites = v1_sites()
    offs = offsets(a.events, sites)
    ev = defaultdict(list)
    for r in csv.DictReader(open(a.events)):
        if not r["skip"] and r["err_min"]:
            ev[(r["site"], r["kind"])].append(float(r["err_min"]))
    out = {"made_at": datetime.now(UTC).isoformat(timespec="seconds"), "data": "tide-v1's twelve blocks (seen)",
           "events_sha256": sha(a.events.read_bytes()), "variants": {}}
    for v in VARIANTS:
        res = {}
        for kind in ("high", "low"):
            don = donors_for(kind, offs, sites)
            per = {}
            for sid, s in sites.items():
                e = np.array(ev[(sid, kind)])
                if s["high_n"] < MIN_TIDES or e.size < MIN_TIDES or (kind == "low" and s["drying"]):
                    continue
                off, used = carried((s["lat"], s["lon"]), don, v, leave_out=sid)
                if off is None:
                    per[sid] = {"network": s["network"], "donor": None}
                    continue
                c = e - off
                per[sid] = {"network": s["network"], "donor": used, "carried": round(off, 1),
                            "own": offs[kind].get(sid, {}).get("offset"),
                            "median_abs": round(float(np.median(np.abs(c))), 1),
                            "p90_abs": round(float(np.percentile(np.abs(c), 90)), 1), "pass": passes(c),
                            "v1_pass": passes(e)}
            res[kind] = {"sites": per, "by_network": {
                net: {"scored": sum(1 for p in per.values() if p["network"] == net and p["donor"]),
                      "no_donor": sum(1 for p in per.values() if p["network"] == net and not p["donor"]),
                      "pass": sum(1 for p in per.values() if p["network"] == net and p.get("pass")),
                      "v1_pass_same_sites": sum(1 for p in per.values() if p["network"] == net and p.get("v1_pass"))}
                for net in ("national", "ea", "ie")}}
        out["variants"][v] = res
        print(v, {k: res[k]["by_network"] for k in res})
    key = lambda v: (out["variants"][v]["high"]["by_network"]["national"]["pass"],
                     out["variants"][v]["low"]["by_network"]["national"]["pass"], -VARIANTS.index(v))
    out["chosen"] = max(VARIANTS, key=key)
    DEVELOP.write_text(json.dumps(out, indent=1) + "\n")
    print("chosen:", out["chosen"])
    return 0


# ------------------------------------------------------------------ 2. freeze
def do_freeze(a) -> int:
    sites = v1_sites()
    offs = offsets(a.events, sites)
    doc = {"method": "tide-v2", "statement": "docs/TIDE-TIMES-2026-12.md",
           "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "base": {"frozen_v1_sha256": sha(FROZEN_V1.read_bytes()),
                    "tide_times_py_sha256": json.loads(FROZEN_V1.read_text())["tide_times_py_sha256"]},
           "carry_py_sha256": sha(Path(__file__).read_bytes()),
           "events_sha256": sha(a.events.read_bytes()),
           "rule": {"variant": a.variant, "max_km": MAX_KM, "min_km": MIN_KM, "coast_settings": sorted(COAST),
                    "withhold_km": WITHHOLD_KM},
           "what": ("offset: a gauge's median signed time error (tide-v1 predicted minus measured, minutes) over "
                    "tide-v1's twelve blocks, Dec 2025 to Nov 2026, 5th to 19th of each month. Corrected time = "
                    "tide-v1's time minus the offset carried to the place by the rule."),
           "donors": {kind: {k: {**v, "lat": sites[k]["lat"], "lon": sites[k]["lon"],
                                 "setting": sites[k]["setting"], "network": sites[k]["network"]}
                             for k, v in sorted(offs[kind].items())} for kind in ("high", "low")}}
    CARRY.write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps({"variant": a.variant, "high_donors": len(offs["high"]), "low_donors": len(offs["low"]),
                      "carry_sha256": sha(CARRY.read_bytes())}))
    return 0


# ------------------------------------------------------------------ 3. the read on the gap days
def shifted(off: dict[str, float]):
    """score.match's pred_fn: tide-v1's turning points with each kind's time moved back by its carried offset."""
    def fn(ev, s0, s1):
        return [(e[0] - off[e[2]] * 60, e[1], e[2]) for e in ev if off.get(e[2]) is not None]
    return fn


def do_score(a) -> int:
    if READ_V2.exists():
        raise SystemExit("docs/tide-times/read_v2.json exists: the read was made")
    raw = CARRY.read_bytes()
    committed = subprocess.run(["git", "show", f"HEAD:{CARRY.relative_to(REPO)}"], cwd=REPO,
                               capture_output=True).stdout
    if sha(raw) != sha(committed):
        raise SystemExit("carry.v2.json differs from the committed file")
    carry = json.loads(raw)
    if sha(FROZEN_V1.read_bytes()) != carry["base"]["frozen_v1_sha256"]:
        raise SystemExit("frozen.v1.json differs from the hash carry.v2.json holds")
    if sha(Path(__file__).read_bytes()) != carry["carry_py_sha256"]:
        raise SystemExit("carry.py differs from the hash carry.v2.json holds")
    if sha((REPO / "src" / "dipcast" / "tide_times.py").read_bytes()) != carry["base"]["tide_times_py_sha256"]:
        raise SystemExit("src/dipcast/tide_times.py differs from the frozen hash")
    frozen = json.loads(FROZEN_V1.read_text())
    variant = carry["rule"]["variant"]
    donors = carry["donors"]
    score.blocks = fetch_gauges.gap_blocks          # match() and _own_tide() walk these days instead
    gauges = {r["station"]: r for r in csv.DictReader(open(DOCS / "gauges.csv"))}
    settings = {r["station"]: r["setting"] for r in csv.DictReader(open(DOCS / "settings.csv"))}
    best = fetch_gauges.best_measures(a.meta)
    want = set()
    for sid in frozen["sites"]:
        g = gauges[sid]
        if g["network"] != "ie":
            want |= {g["measure"]} | {best[r] for r in g["same_place"].split() if r in best}
    ea = score.ea_readings(a.gauges / "ea", want)
    sites = {}
    for sid, f in frozen["sites"].items():
        g, coef = gauges[sid], np.array(f["coef"])
        tries = [(sid, g["measure"])] + ([(r, best[r]) for r in g["same_place"].split() if r in best]
                                         if g["network"] != "ie" else [])
        got = None
        for station, measure in tries:     # tide-v1's fallback: the first with enough tides, else the most
            t, z = score.ie_readings(a.gauges / "ie", sid) if g["network"] == "ie" else ea.get(measure, score._arr({}))
            t, z, spikes = score.despike(t, z)
            st = score.stats(score.match(coef, t, z), z)
            if got is None or st["high"]["n"] > got[4]["high"]["n"]:
                got = (station, measure, t, z, st, spikes)
            if st["high"]["n"] >= MIN_TIDES:
                break
        station, measure, t, z, v1, spikes = got
        at = (f["lat"], f["lon"])
        off, used = {}, {}
        for kind in ("high", "low"):
            don = {k: {"lat": d["lat"], "lon": d["lon"], "setting": d["setting"], "offset": d["offset"]}
                   for k, d in donors[kind].items()}
            off[kind], used[kind] = carried(at, don, variant, leave_out=sid)
        st = score.stats(score.match(coef, t, z, shifted(off)), z) if off["high"] is not None else None
        own = {k: (donors[k].get(sid) or {}).get("offset") for k in ("high", "low")}
        own_st = score.stats(score.match(coef, t, z, shifted(own)), z) if own["high"] is not None else None
        sites[sid] = {"network": g["network"], "label": g["label"], "setting": settings.get(sid), "lat": f["lat"],
                      "lon": f["lon"], "station_used": station, "readings": int(len(t)), "spikes": spikes,
                      "carried": {k: (round(v, 1) if v is not None else None) for k, v in off.items()},
                      "donors": used, "v2": st, "v1_uncorrected": v1, "own_offset": own_st, "own": own}
        h = (st or {}).get("high", {})
        print(f"{sid:14} {g['network']:8} v1 {v1['high']['median_abs_min']}/{v1['high']['p90_abs_min']} "
              f"v2 n={h.get('n')} {h.get('median_abs_min')}/{h.get('p90_abs_min')} "
              f"{'PASS' if h.get('pass') else 'fail'} donors={used['high']}", flush=True)
    read = decide(sites, carry)
    read["sites"] = sites
    READ_V2.write_text(json.dumps(read, indent=1) + "\n")
    print(json.dumps({k: v for k, v in read.items() if k != "sites"}, indent=1))
    return 0


def decide(sites: dict, carry: dict) -> dict:
    """tide-v1's conditions on tide-v2's figures: a site is scored with a donor in range and at least MIN_TIDES
    matched high waters on the gap days."""
    def scored(s):
        return s["v2"] is not None and s["v2"]["high"]["n"] >= MIN_TIDES

    def share(net, item, which="v2", extra=lambda s: True):
        sc = [s for s in sites.values() if s["network"] == net and s[which] is not None
              and s[which]["high"]["n"] >= MIN_TIDES and extra(s)]
        ok = sum(s[which][item]["pass"] for s in sc)
        return {"scored": len(sc), "pass": ok, "share": round(ok / len(sc), 3) if sc else None,
                "met": bool(sc) and ok / len(sc) >= 0.8}

    low_ok = lambda which: lambda s: s[which]["low"]["n"] >= MIN_TIDES and not s[which]["low"]["drying"] \
        and s["carried"]["low"] is not None
    rise_ok = lambda which: lambda s: s[which]["rise"]["n"] >= MIN_TIDES
    c1 = share("national", "high")
    c2 = share("national", "low", extra=low_ok("v2"))
    c3 = share("national", "rise", extra=rise_ok("v2"))
    ie = {"high": share("ie", "high"), "low": share("ie", "low", extra=low_ok("v2")),
          "rise": share("ie", "rise", extra=rise_ok("v2"))}
    c4_ok = ie["high"]["scored"] >= 8
    withhold = {item: sorted(k for k, s in sites.items() if scored(s) and not s["v2"][item]["pass"]
                             and not (item == "low" and not low_ok("v2")(s))
                             and not (item == "rise" and not rise_ok("v2")(s)))
                for item in ("high", "low", "rise")}
    no_donor = sorted(k for k, s in sites.items() if s["v2"] is None)
    reported = {which: {net: {"high": share(net, "high", which),
                              "low": share(net, "low", which, lambda s, w=which: s[w]["low"]["n"] >= MIN_TIDES
                                           and not s[w]["low"]["drying"])}
                        for net in ("national", "ea", "ie")}
                for which in ("v1_uncorrected", "own_offset")}
    return {"method": "tide-v2", "variant": carry["rule"]["variant"], "carry_sha256": sha(CARRY.read_bytes()),
            "days": [[str(a), str(b)] for a, b in fetch_gauges.gap_blocks()],
            "C1_high_water_GB_NI": c1, "C2_low_water": c2, "C3_rise": c3,
            "C4_ireland": {"enough_sites": c4_ok, **ie,
                           "high": ie["high"] | {"met": c4_ok and ie["high"]["met"] and c1["met"]},
                           "low": ie["low"] | {"met": c4_ok and ie["low"]["met"] and c2["met"]},
                           "rise": ie["rise"] | {"met": c4_ok and ie["rise"]["met"] and c3["met"]}},
            "inconclusive": c1["scored"] < 20, "high_water_ea_local": share("ea", "high"),
            "withhold_within_15_km_of": withhold, "no_donor_within_50_km": no_donor,
            "reported_not_deciding": reported}


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("develop")
    d.add_argument("--events", type=Path, required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--events", type=Path, required=True)
    f.add_argument("--variant", choices=VARIANTS, required=True)
    s = sub.add_parser("score")
    s.add_argument("--gauges", type=Path, required=True)
    s.add_argument("--meta", type=Path, required=True)
    a = ap.parse_args()
    return {"develop": do_develop, "freeze": do_freeze, "score": do_score}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
