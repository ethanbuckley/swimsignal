"""TIDE-TIMES, tide-v3: the tides the sea model leaves out (docs/TIDE-TIMES-2026-12.md, "tide-v3").

The Copernicus Marine model has the large tides right and almost lacks six smaller ones. They are worked out here from
the large ones in the model's own fit: the sea answers the moon's and sun's pull at nearby speeds in nearly the same
way, so its answer at N2, M2 and S2 gives its answer at the speeds between and beside them. The result is added to what
the model has there, which is made by shallow water. No gauge reading sets any number in with_missing().

    uv run python scripts/tide_times/missing.py --ea <folder of daily archive lines> --ie <folder of ERDDAP files>

scores the live method and this one on the same days, as the statement says, and writes docs/tide-times/read_v3.json.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime, UTC
from multiprocessing import Pool
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "src"), str(Path(__file__).resolve().parent)]
from dipcast import tide_times as tt  # noqa: E402

# Each wave's size in the tide-raising force (Cartwright and Tayler, metres), and how many times its argument counts the
# mean longitudes of the moon, the sun, the moon's perigee and the sun's perigee, with a constant in degrees.
FORCE = {"M2": (.63192, (-2, 2, 0, 0), 0), "S2": (.29400, (0, 0, 0, 0), 0), "N2": (.12099, (-3, 2, 1, 0), 0),
         "NU2": (.02298, (-3, 4, -1, 0), 0), "MU2": (.01932, (-4, 4, 0, 0), 0), "2N2": (.01600, (-4, 2, 2, 0), 0),
         "L2": (.01786, (-1, 2, -1, 0), 180), "LAM2": (.00466, (-1, 0, 1, 0), 180), "T2": (.01720, (0, -1, 0, 1), 0)}
FROM = {"NU2": ("N2", "M2"), "MU2": ("N2", "M2"), "2N2": ("N2", "M2"), "L2": ("M2", "S2"), "LAM2": ("M2", "S2"), "T2": ("M2", "S2")}
NAMES = list(tt.WAVES)


def pull(name: str) -> complex:
    """The force's size and its angle at T0, a midnight UTC, as one complex number (mean longitudes: Meeus)."""
    t = (float(tt.unix(np.datetime64(tt.T0))) / 86400 + 2440587.5 - 2451545.0) / 36525
    longitudes = (218.3164477 + 481267.88123421 * t, 280.46646 + 36000.76983 * t, 83.3532465 + 4069.0137287 * t, 282.93735 + 1.71946 * t)
    size, counts, plus = FORCE[name]
    return size * np.exp(1j * np.radians(sum(a * b for a, b in zip(counts, longitudes, strict=True)) + plus))


def with_missing(coef) -> list[float]:
    """tide_times.fit's coefficients with the six waves added."""
    out = np.array(coef, dtype=float)
    z = out[1::2] - 1j * out[2::2]

    def answer(name: str) -> complex:
        return z[NAMES.index(name)] / pull(name)

    for name, (a, b) in FROM.items():
        part = (tt.WAVES[name] - tt.WAVES[a]) / (tt.WAVES[b] - tt.WAVES[a])
        more, k = (answer(a) * (1 - part) + answer(b) * part) * pull(name), NAMES.index(name)
        out[1 + 2 * k] += more.real
        out[2 + 2 * k] -= more.imag
    return [round(float(c), 5) for c in out]


# ------------------------------------------------------------------ the read
FIRST, LAST = date(2025, 12, 23), date(2026, 12, 21)


def learns(t: float) -> bool:
    """A day of tide-v1's blocks, before December 2026: the offsets are learned on these and scored on the others."""
    d = datetime.fromtimestamp(t, UTC)
    return 5 <= d.day <= 19 and (d.year, d.month) != (2026, 12)


def one(job):
    import score
    gid, coef, t, z = job
    t, z, _ = score.despike(t, z)
    out = {}
    for method, c in (("live", coef), ("v3", with_missing(coef))):
        got = {"high": [], "low": []}
        for e in score.predicted(c, FIRST, LAST)[0]:
            g = score.estimate(t, z, e[0], e[2])
            if not isinstance(g, str):
                got[e[2]].append((e[0], (e[0] - g[0]) / 60))
        for kind, rows in got.items():
            learn, test = [x for u, x in rows if learns(u)], [(u, x) for u, x in rows if not learns(u)]
            if len(learn) < 100 or len(test) < 100:
                continue
            off = float(np.median(learn))
            err = np.array([x - off for _, x in test])
            m, p = float(np.median(abs(err))), float(np.percentile(abs(err), 90))
            out[f"{method}_{kind}"] = {"offset": round(off, 2), "n": len(err), "median_min": round(m, 1), "p90_min": round(p, 1),
                                       "signed_min": round(float(np.median(err)), 1), "pass": m <= 15 and p <= 30,
                                       "days": [(u, round(float(x), 1)) for (u, _), x in zip(test, err, strict=True)]}
    return gid, out


def main() -> int:
    import score
    a = argparse.ArgumentParser()
    a.add_argument("--ea", type=Path, required=True)
    a.add_argument("--ie", type=Path, required=True)
    a = a.parse_args()
    out = REPO / "docs" / "tide-times" / "read_v3.json"
    if out.exists():
        raise SystemExit(f"{out.name} exists: the read is done once")
    frozen = json.loads((REPO / "data/research/tide_times/frozen.v1.json").read_text())["sites"]
    shown = json.loads((REPO / "docs/tide-times/read_v2.json").read_text())["sites"]
    rows = {r["station"]: r for r in csv.DictReader(open(REPO / "docs/tide-times/gauges.csv")) if r["network"] in ("national", "ie")}
    used = {g: rows[g] for g, s in shown.items() if g in rows and s.get("own_offset")}
    ea = score.ea_readings(a.ea, {r["measure"] for r in used.values() if r["network"] == "national"})
    jobs = [(g, frozen[g]["coef"], *(score.ie_readings(a.ie, g) if r["network"] == "ie" else ea[r["measure"]])) for g, r in used.items()]
    with Pool() as p:
        got = dict(p.imap_unordered(one, [j for j in jobs if len(j[2]) > 5000]))
    doc = {"method": "tide-v3", "statement": "docs/TIDE-TIMES-2026-12.md", "days": [str(FIRST), str(LAST)], "summary": {}, "sites": {}}
    for net in ("national", "ie"):
        for kind in ("high", "low"):
            sites = {g: s for g, s in got.items() if used[g]["network"] == net and f"live_{kind}" in s and f"v3_{kind}" in s}
            row = {"gauges": len(sites)}
            for m in ("live", "v3"):
                r = [s[f"{m}_{kind}"] for s in sites.values()]
                daily: dict = {}
                for s in r:
                    for u, x in s["days"]:
                        daily.setdefault(datetime.fromtimestamp(u, UTC).date(), []).append(x)
                day = [float(np.median(v)) for v in daily.values() if len(v) >= len(r) / 2]
                row[m] = {"median_of_medians": round(float(np.median([s["median_min"] for s in r])), 1),
                          "median_of_p90": round(float(np.median([s["p90_min"] for s in r])), 1), "pass": sum(s["pass"] for s in r),
                          "daily_median_p5_p95": [round(float(np.percentile(day, q)), 1) for q in (5, 95)], "days": len(day)}
            row["passed_live_fails_v3"] = [used[g]["label"] for g, s in sites.items() if s[f"live_{kind}"]["pass"] and not s[f"v3_{kind}"]["pass"]]
            row["fails_live_passed_v3"] = [used[g]["label"] for g, s in sites.items() if s[f"v3_{kind}"]["pass"] and not s[f"live_{kind}"]["pass"]]
            doc["summary"][f"{net}_{kind}"] = row
    for g in sorted(got):
        doc["sites"][g] = {"label": used[g]["label"], "network": used[g]["network"], **{k: {x: y for x, y in v.items() if x != "days"} for k, v in got[g].items()}}
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(doc["summary"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
