"""High and low water at a beach, from the tide's waves fitted to the Copernicus Marine model's sea level.

The numbers are a mean and a cosine and sine part for each wave in WAVES, fitted by least squares to the model's
15-minute sea level at the sea square nearest the beach (scripts/tide_times/fit.py). From them the level at any
minute is a sum, with no request. The moon's 18.6-year cycle is in: each lunar wave's size and timing are adjusted by
the standard nodal factors (f and u) for the time asked about.

This file is the method TIDE-TIMES froze before its check against tide gauges (docs/TIDE-TIMES-2026-12.md). Change
the sums here and the check no longer describes what the pages show.

A model's tide, not the sea on the day: wind and air pressure (a surge) can move high water by minutes and its height
by tens of centimetres, and neither is in these numbers.
"""

from __future__ import annotations

import math

import numpy as np

# Degrees an hour. One year of 15-minute values tells each from its neighbours (T2 from S2 needs the full year).
WAVES = {
    "Sa": 0.0410686, "Ssa": 0.0821373,
    "2Q1": 12.8542862, "Q1": 13.3986609, "RHO1": 13.4715145, "O1": 13.9430356, "P1": 14.9589314, "K1": 15.0410686,
    "J1": 15.5854433, "OO1": 16.1391017,
    "2N2": 27.8953548, "MU2": 27.9682084, "N2": 28.4397295, "NU2": 28.5125831, "M2": 28.9841042, "LAM2": 29.4556253,
    "L2": 29.5284789, "T2": 29.9589333, "S2": 30.0, "K2": 30.0821373,
    "MO3": 42.9271398, "M3": 43.4761563, "MK3": 44.0251729,
    "MN4": 57.4238337, "M4": 57.9682084, "MS4": 58.9841042, "MK4": 59.0662415, "S4": 60.0,
    "2MN6": 86.4079380, "M6": 86.9523127, "2MS6": 87.9682084, "M8": 115.9364166,
}
T0 = "2025-01-01T00:00:00"    # UTC; the waves' phases are counted from this hour
STAND = 0.10                  # m: a rise or dip smaller than this between two turning points is a stand, not a tide


def _node(unix_s):
    """The longitude of the moon's ascending node, radians, at unix seconds (Meeus)."""
    t = (np.asarray(unix_s, dtype=float) / 86400 + 2440587.5 - 2451545.0) / 36525
    return np.deg2rad(125.0445479 - 1934.1362891 * t + 0.0020754 * t * t)


def nodal(unix_s) -> tuple[dict, dict]:
    """Nodal factor f and phase u (radians) for each wave at unix seconds: Schureman's series for M2, O1, K1, K2, J1
    and OO1, and the waves built from them. S2, T2, P1, S4, Sa and Ssa are solar: f 1, u 0. L2 takes M2's (an
    approximation: L2 is small)."""
    n = _node(unix_s)
    c1, c2, c3, s1, s2, s3 = np.cos(n), np.cos(2 * n), np.cos(3 * n), np.sin(n), np.sin(2 * n), np.sin(3 * n)
    d = np.deg2rad
    f = {"M2": 1.0004 - 0.0373 * c1 + 0.0002 * c2,
         "O1": 1.0089 + 0.1871 * c1 - 0.0147 * c2 + 0.0014 * c3,
         "K1": 1.0060 + 0.1150 * c1 - 0.0088 * c2 + 0.0006 * c3,
         "K2": 1.0241 + 0.2863 * c1 + 0.0083 * c2 - 0.0015 * c3,
         "J1": 1.0129 + 0.1676 * c1 - 0.0170 * c2 + 0.0016 * c3,
         "OO1": 1.1027 + 0.6504 * c1 + 0.0317 * c2 - 0.0014 * c3}
    u = {"M2": d(-2.14) * s1,
         "O1": d(10.80) * s1 - d(1.34) * s2 + d(0.19) * s3,
         "K1": d(-8.86) * s1 + d(0.68) * s2 - d(0.07) * s3,
         "K2": d(-17.74) * s1 + d(0.68) * s2 - d(0.04) * s3,
         "J1": d(-12.94) * s1 + d(1.34) * s2 - d(0.19) * s3,
         "OO1": d(-36.68) * s1 + d(4.02) * s2 - d(0.57) * s3}
    one, zero = np.ones_like(n), np.zeros_like(n)
    fm, um = f["M2"], u["M2"]
    built = {   # name: (f, u)
        "Sa": (one, zero), "Ssa": (one, zero), "P1": (one, zero), "S2": (one, zero), "T2": (one, zero),
        "S4": (one, zero),
        "2Q1": (f["O1"], u["O1"]), "Q1": (f["O1"], u["O1"]), "RHO1": (f["O1"], u["O1"]), "O1": (f["O1"], u["O1"]),
        "K1": (f["K1"], u["K1"]), "J1": (f["J1"], u["J1"]), "OO1": (f["OO1"], u["OO1"]),
        "2N2": (fm, um), "MU2": (fm, um), "N2": (fm, um), "NU2": (fm, um), "M2": (fm, um), "LAM2": (fm, um),
        "L2": (fm, um), "K2": (f["K2"], u["K2"]),
        "MO3": (fm * f["O1"], um + u["O1"]), "M3": (fm ** 1.5, 1.5 * um), "MK3": (fm * f["K1"], um + u["K1"]),
        "MN4": (fm ** 2, 2 * um), "M4": (fm ** 2, 2 * um), "MS4": (fm, um), "MK4": (fm * f["K2"], um + u["K2"]),
        "2MN6": (fm ** 3, 3 * um), "M6": (fm ** 3, 3 * um), "2MS6": (fm ** 2, 2 * um), "M8": (fm ** 4, 4 * um),
    }
    return {k: v[0] for k, v in built.items()}, {k: v[1] for k, v in built.items()}


def unix(t) -> np.ndarray:
    """numpy datetime64 values (UTC) as unix seconds."""
    return (np.asarray(t, dtype="datetime64[s]") - np.datetime64(0, "s")).astype("int64").astype(float)


def design(unix_s) -> np.ndarray:
    """Columns: 1, then f cos(w h + u) and f sin(w h + u) for each wave in WAVES, h the hours since T0."""
    s = np.asarray(unix_s, dtype=float)
    h = (s - unix(np.datetime64(T0))) / 3600
    f, u = nodal(s)
    cols = [np.ones_like(h)]
    for name, deg in WAVES.items():
        a = np.deg2rad(deg) * h + u[name]
        cols += [f[name] * np.cos(a), f[name] * np.sin(a)]
    return np.stack(cols, 1)


def fit(unix_s, level) -> np.ndarray:
    """Least-squares coefficients (1 + 2 x len(WAVES)) for a level series; non-finite values are left out."""
    s, z = np.asarray(unix_s, dtype=float), np.asarray(level, dtype=float)
    ok = np.isfinite(z)
    return np.linalg.lstsq(design(s[ok]), z[ok], rcond=None)[0]


def level(coef, unix_s) -> np.ndarray:
    """The fitted level (m, the model's datum) at unix seconds."""
    return design(unix_s) @ np.asarray(coef, dtype=float)


def turning_points(unix_s, z) -> list[tuple[float, float, str]]:
    """High and low waters in an evenly spaced level series: (unix seconds, level, "high" or "low"), in order. A rise
    or dip under STAND between two turning points is a stand: the pair goes, the higher high (or lower low) stays.
    The series' ends are not turning points."""
    s, z = np.asarray(unix_s, dtype=float), np.asarray(z, dtype=float)
    dz = np.sign(np.diff(z))
    for i in range(1, len(dz)):      # carry a flat step's direction forward, so a flat top counts once
        if dz[i] == 0:
            dz[i] = dz[i - 1]
    idx = np.flatnonzero(dz[1:] != dz[:-1]) + 1
    ext = [[s[i], z[i], "high" if dz[i - 1] > 0 else "low"] for i in idx if dz[i - 1] != 0]
    while len(ext) > 1:
        gaps = [abs(ext[i][1] - ext[i + 1][1]) for i in range(len(ext) - 1)]
        i = int(np.argmin(gaps))
        if gaps[i] >= STAND:
            break
        if 0 < i and i + 1 < len(ext) - 1:
            del ext[i:i + 2]
            a, b = ext[i - 1], ext[i]
            if a[2] == b[2]:        # two highs (or lows) now side by side: keep the more extreme
                keep = a if (a[1] >= b[1]) == (a[2] == "high") else b
                ext[i - 1:i + 1] = [keep]
        else:                       # a small wiggle at an end: drop the end one
            del ext[0 if i == 0 else len(ext) - 1]
    return [(float(t), float(v), k) for t, v, k in ext]


def events(coef, start_unix: float, hours: float, step_s: int = 60) -> list[tuple[float, float, str]]:
    """High and low waters between start and start + hours, found on a step_s grid with an hour's margin each side so
    a turning point at either end is not lost; those outside the span are dropped."""
    s = np.arange(start_unix - 3600, start_unix + hours * 3600 + 3600 + step_s, step_s, dtype=float)
    return [e for e in turning_points(s, level(coef, s)) if start_unix <= e[0] <= start_unix + hours * 3600]


def amplitude(coef, name: str) -> float:
    """A wave's amplitude in metres, before the nodal factor."""
    k = list(WAVES).index(name)
    return math.hypot(coef[2 * k + 1], coef[2 * k + 2])
