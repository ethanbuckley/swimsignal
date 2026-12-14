"""C4: where a coastal overflow's spill water goes with the tide, and whether it adds to the rain model
(docs/COASTAL-C4-PLUME-STATEMENT-2026-12.md).

The model, in one sentence: water from each spilling hour is followed for 48 hours on the tide's stream (the tide's
waves fitted to the Copernicus sea model at every sea square), fading as sunlight and salt kill the bacteria (90% gone
in T90 = 24 hours), and a beach's dose is how much of it is within 2 km of the beach's sea square at the sample's hour.

    python scripts/coastal_c1/sea_plume.py field    --currents ~/dipcast-scratch/coastal-c3-currents --out <scratch>
    python scripts/coastal_c1/sea_plume.py check    --currents <same> --out <same> --main <main checkout's data>
    python scripts/coastal_c1/sea_plume.py features --out <same> --main <same> --rain <rain> --fetch <..> --fetch-ie <..> \\
        --edm <main checkout's data/cache/edm> --edm2026 ~/dipcast-scratch/coastal-c2-2026
    python scripts/coastal_c1/sea_plume.py fit      --out <same> --rain <rain>
    python scripts/coastal_c1/sea_plume.py read     --out <same> --rain <..> --fetch <..> --fetch-ie <..> --sha <SHA-256>

`field` and `check` read currents and positions only. `features` writes each sample's dose from positions, spill times
and sample times; it reads no count. `fit` reads the 2024-25 counts only. `read` checks the frozen file's hash, refuses
a second read, and writes docs/coastal-c4/result.json. No request anywhere.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))

FROZEN = REPO / "data" / "research" / "coastal" / "c4_frozen.v1.json"
OUT = REPO / "docs" / "coastal-c4"

# ------------------------------------------------------------------ fixed by the statement
T0 = np.datetime64("2024-01-01T00:00:00")     # hours are counted from here, UTC (as data/raw/tide_streams.json)
SPEEDS = {"M2": 28.9841042, "S2": 30.0, "N2": 28.4397295, "K1": 15.0410686, "O1": 13.9430356, "M4": 57.9682084,
          "MS4": 58.9841042, "M6": 86.9523127, "K2": 30.0821373, "P1": 14.9589314, "Q1": 13.3986609}
NB = 1 + 2 * len(SPEEDS)                       # mean, then a cosine and a sine part for each wave
LAT0, LON0, DLAT, DLON = 49.44595, -5.545454, 1 / 74, 1 / 33   # the sea model's squares, as on disk
WET_SHARE = 0.99          # a square is sea when it has a current in this share of hours
OUTFALL_KM = 1.5          # an overflow counts when a sea square's centre is this close: its water is released there
RANGE_KM = 20.0           # an overflow counts for a beach within this distance of the sampling point
BEACH_KM = 3.0            # a beach's sea square: the nearest within this distance of its sampling point
ARRIVE_KM = 2.0           # water within this distance of the beach's sea square counts as at the beach
WINDOW_H = 48             # spilling hours in the 48 hours before the sample's hour
T90_H = 24.0              # hours for 90% of the bacteria to die (statement: Kay et al. 2005)
T90_SENSITIVITY = (11.5, 51.0)   # reported, deciding nothing
PARTICLES = 16            # per spilling hour
STEP_MIN = 15
DIFFUSION_M2S = 1.0       # random spread, Okubo (1971) at the 1.5 km scale
S_KM = 5.0                # the comparator without the tide: decayed spill hours within this straight-line distance
SEED = 20261214
BOOT, MIN_EVENTS = 2000, 150
FIT_YEARS = (2024, 2025)


def hours_since_t0(t) -> np.ndarray:
    """UTC times (pandas or numpy) as float hours since T0."""
    t = pd.DatetimeIndex(t)
    if t.tz is not None:
        t = t.tz_convert("UTC").tz_localize(None)
    return (t.to_numpy("datetime64[s]") - T0).astype("timedelta64[s]").astype(float) / 3600


def basis(h) -> np.ndarray:
    """(n, NB): 1, then cos and sin of each wave at hours h since T0."""
    h = np.atleast_1d(np.asarray(h, float))
    cols = [np.ones_like(h)]
    for deg in SPEEDS.values():
        w = np.deg2rad(deg) * h
        cols += [np.cos(w), np.sin(w)]
    return np.stack(cols, 1)


def km(lat0, lon0, lat, lon) -> np.ndarray:
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    return np.hypot((lat - lat0) * 111.2, (lon - lon0) * 111.2 * np.cos(np.radians(lat0)))


# ------------------------------------------------------------------ the tide's stream at every sea square
@dataclass
class Field:
    cu: np.ndarray      # (ny, nx, NB) float32: east m/s; zero on land
    cv: np.ndarray      # north
    wet: np.ndarray     # (ny, nx) bool
    lat0: float = LAT0
    lon0: float = LON0
    dlat: float = DLAT
    dlon: float = DLON

    @property
    def shape(self):
        return self.wet.shape

    def grid_uv(self, h: float) -> tuple[np.ndarray, np.ndarray]:
        b = basis(h)[0].astype(np.float32)
        return self.cu @ b, self.cv @ b

    def index(self, lat, lon) -> tuple[np.ndarray, np.ndarray]:
        """Fractional (row, column) of positions on the squares' centres."""
        return (np.asarray(lat) - self.lat0) / self.dlat, (np.asarray(lon) - self.lon0) / self.dlon

    def is_wet(self, lat, lon) -> np.ndarray:
        fi, fj = self.index(lat, lon)
        i, j = np.rint(fi).astype(int), np.rint(fj).astype(int)
        ny, nx = self.shape
        ok = (i >= 0) & (i < ny) & (j >= 0) & (j < nx)
        out = np.zeros(np.shape(fi), bool)
        out[ok] = self.wet[i[ok], j[ok]]
        return out

    def sample(self, U: np.ndarray, V: np.ndarray, lat, lon) -> tuple[np.ndarray, np.ndarray]:
        """Bilinear (east, north) m/s at positions from grids U, V (land squares are zero, so the shore slows water)."""
        fi, fj = self.index(lat, lon)
        ny, nx = self.shape
        i0 = np.clip(np.floor(fi).astype(int), 0, ny - 2)
        j0 = np.clip(np.floor(fj).astype(int), 0, nx - 2)
        a, b = np.clip(fi - i0, 0, 1), np.clip(fj - j0, 0, 1)
        w00, w01, w10, w11 = (1 - a) * (1 - b), (1 - a) * b, a * (1 - b), a * b
        u = w00 * U[i0, j0] + w01 * U[i0, j0 + 1] + w10 * U[i0 + 1, j0] + w11 * U[i0 + 1, j0 + 1]
        v = w00 * V[i0, j0] + w01 * V[i0, j0 + 1] + w10 * V[i0 + 1, j0] + w11 * V[i0 + 1, j0 + 1]
        return u, v

    def nearest_wet(self, lat: float, lon: float, max_km: float) -> tuple[float, float, float] | None:
        """The centre of the nearest sea square within max_km, and its distance; None when there is none."""
        fi, fj = self.index(lat, lon)
        r = int(math.ceil(max_km / (self.dlat * 111.2))) + 1
        c = int(math.ceil(max_km / (self.dlon * 111.2 * math.cos(math.radians(lat))))) + 1
        ii, jj = np.meshgrid(np.arange(int(fi) - r, int(fi) + r + 2), np.arange(int(fj) - c, int(fj) + c + 2), indexing="ij")
        ny, nx = self.shape
        ok = (ii >= 0) & (ii < ny) & (jj >= 0) & (jj < nx)
        ii, jj = ii[ok], jj[ok]
        sea = self.wet[ii, jj]
        if not sea.any():
            return None
        la, lo = self.lat0 + ii[sea] * self.dlat, self.lon0 + jj[sea] * self.dlon
        d = km(lat, lon, la, lo)
        k = int(np.argmin(d))
        return (float(la[k]), float(lo[k]), float(d[k])) if d[k] <= max_km else None

    def save(self, f: Path) -> None:
        np.savez_compressed(f, cu=self.cu, cv=self.cv, wet=self.wet,
                            grid=np.array([self.lat0, self.lon0, self.dlat, self.dlon]))

    @classmethod
    def load(cls, f: Path) -> Field:
        d = np.load(f)
        g = d["grid"]
        return cls(d["cu"], d["cv"], d["wet"], *map(float, g))


def fit_squares(t: np.ndarray, u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Least-squares tide at many squares at once: t (hours,) datetime64, u and v (hours, squares). Returns (NB, squares)."""
    x = basis((t - T0).astype("timedelta64[s]").astype(float) / 3600)
    return np.linalg.lstsq(x, u, rcond=None)[0], np.linalg.lstsq(x, v, rcond=None)[0]


def box_hours(currents: Path, stem: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None:
    """One box's 2024 and 2025 hours joined: (time, lat, lon, uo, vo)."""
    parts = [np.load(f) for f in sorted(currents.glob(f"{stem}_*.npz"))]
    if not parts:
        return None
    t = np.concatenate([p["time"].astype("datetime64[s]") for p in parts])
    u = np.concatenate([p["uo"] for p in parts])
    v = np.concatenate([p["vo"] for p in parts])
    return t, parts[0]["latitude"], parts[0]["longitude"], u, v


def build_field(currents: Path, before: np.datetime64 | None = None) -> tuple[Field, dict]:
    """The tide fitted at every sea square of every box on disk; `before` keeps only hours before it (the check)."""
    stems = sorted({f.name.rsplit("_", 1)[0] for f in currents.glob("cur_*.npz")})
    rows = cols = None
    tiles = []
    for stem in stems:
        got = box_hours(currents, stem)
        if got is None:
            continue
        t, la, lo, u, v = got
        if before is not None:
            keep = t < before
            t, u, v = t[keep], u[keep], v[keep]
        fi, fj = (la - LAT0) / DLAT, (lo - LON0) / DLON
        if np.abs(fi - np.rint(fi)).max() > 0.05 or np.abs(fj - np.rint(fj)).max() > 0.05:
            raise SystemExit(f"{stem}: squares off the common grid")
        i, j = np.rint(fi).astype(int), np.rint(fj).astype(int)
        wet = np.isfinite(u).mean(0) > WET_SHARE
        uu, vv = np.nan_to_num(u[:, wet]), np.nan_to_num(v[:, wet])
        ok = np.isfinite(u[:, wet]).all(1) & np.isfinite(v[:, wet]).all(1)
        a, b = fit_squares(t[ok], uu[ok], vv[ok])
        ii, jj = np.meshgrid(i, j, indexing="ij")
        tiles.append((ii[wet], jj[wet], a.T, b.T))
        rows = ii.max() + 1 if rows is None else max(rows, ii.max() + 1)
        cols = jj.max() + 1 if cols is None else max(cols, jj.max() + 1)
    cu = np.zeros((rows + 1, cols + 1, NB), np.float32)
    cv = np.zeros_like(cu)
    wet = np.zeros((rows + 1, cols + 1), bool)
    for ii, jj, a, b in tiles:
        cu[ii, jj], cv[ii, jj], wet[ii, jj] = a, b, True
    return Field(cu, cv, wet), {"boxes": len(stems), "sea_squares": int(wet.sum())}


# ------------------------------------------------------------------ spilling hours
def spilling_hours(ev: pd.DataFrame) -> pd.DataFrame:
    """Events (id, start, end; UTC) as one row per overflow and hour with its share of that hour spent spilling:
    id, hour (integer hours since T0, the hour's start), share in (0, 1]."""
    d = pd.DataFrame({"id": ev["id"].astype(str).to_numpy(),
                      "a": np.floor(hours_since_t0(ev["start"]) * 3600).astype(np.int64),
                      "b": np.floor(hours_since_t0(ev["end"]) * 3600).astype(np.int64)})
    d = d[d["b"] > d["a"]].sort_values(["id", "a"], kind="stable")
    # overlapping events of one overflow are merged first, so an hour is never counted twice
    ids, a, b = [], [], []
    for o, x, y in zip(d["id"], d["a"], d["b"]):
        if ids and ids[-1] == o and x <= b[-1]:
            b[-1] = max(b[-1], y)
        else:
            ids.append(o)
            a.append(x)
            b.append(y)
    out_id, out_h, out_s = [], [], []
    for o, s, e in zip(ids, a, b):
        if e <= s:
            continue
        h0, h1 = s // 3600, (e - 1) // 3600
        hrs = np.arange(h0, h1 + 1)
        share = (np.minimum(e, (hrs + 1) * 3600) - np.maximum(s, hrs * 3600)) / 3600
        out_id.append(np.full(len(hrs), o, dtype=object))
        out_h.append(hrs)
        out_s.append(share)
    if not out_h:
        return pd.DataFrame({"id": [], "hour": np.array([], np.int64), "share": []})
    df = pd.DataFrame({"id": np.concatenate(out_id), "hour": np.concatenate(out_h), "share": np.concatenate(out_s)})
    df = df.groupby(["id", "hour"], as_index=False)["share"].sum()
    df["share"] = df["share"].clip(upper=1.0)
    return df[df["share"] > 0].reset_index(drop=True)


def counted_outfalls(field: Field, pos: pd.DataFrame, beaches: pd.DataFrame) -> pd.DataFrame:
    """Overflows (id, lat, lon) with a sea square within OUTFALL_KM and a sampling point within RANGE_KM; with the
    release point (rel_lat, rel_lon) and the beaches each is counted for."""
    rows = []
    for o in pos.itertuples():
        d = km(o.lat, o.lon, beaches["lat"], beaches["lon"])
        near = beaches["site_id"].to_numpy()[d <= RANGE_KM]
        if not len(near):
            continue
        sq = field.nearest_wet(o.lat, o.lon, OUTFALL_KM)
        if sq is None:
            continue
        rows.append({"id": o.id, "lat": o.lat, "lon": o.lon, "rel_lat": sq[0], "rel_lon": sq[1], "rel_km": sq[2],
                     "beaches": list(near)})
    return pd.DataFrame(rows, columns=["id", "lat", "lon", "rel_lat", "rel_lon", "rel_km", "beaches"])


# ------------------------------------------------------------------ the plume
def simulate(field: Field, rel: pd.DataFrame, qry: pd.DataFrame, t90s=(T90_H,), seed: int = SEED,
             particles: int = PARTICLES, step_min: int = STEP_MIN, diffusion: float = DIFFUSION_M2S,
             window_h: int = WINDOW_H, arrive_km: float = ARRIVE_KM) -> np.ndarray:
    """Doses at queries. rel: hour (int, since T0), lat, lon (release point), weight, src (int). qry: hour (int),
    lat, lon (the beach's sea square), srcs (a set of src allowed for this query). Returns (len(qry), len(t90s)):
    the sum over particles within arrive_km at the query's hour, released in its window_h hours before, of
    weight / particles x 10^(-age / T90)."""
    out = np.zeros((len(qry), len(t90s)))
    if not len(rel) or not len(qry):
        return out
    rng = np.random.default_rng(seed)
    rel = rel.sort_values("hour", kind="stable").reset_index(drop=True)
    r_hour, q_hour = rel["hour"].to_numpy(np.int64), qry["hour"].to_numpy(np.int64)
    q_order = np.argsort(q_hour, kind="stable")
    start, end = int(min(r_hour.min(), q_hour.min())), int(q_hour.max())
    lat = np.empty(0)
    lon = np.empty(0)
    born = np.empty(0, np.int64)
    w = np.empty(0)
    src = np.empty(0, np.int64)
    ri = qi = 0
    n_sub = 60 // step_min
    dt = step_min * 60.0
    sigma = math.sqrt(2 * diffusion * dt)
    q_lat, q_lon = qry["lat"].to_numpy(float), qry["lon"].to_numpy(float)
    q_srcs = qry["srcs"].to_list()
    rates = np.log(10) / np.asarray(t90s, float)
    h = start
    while h <= end:
        # samples at this hour see what is there now, released in the window before
        while qi < len(q_order) and q_hour[q_order[qi]] == h:
            q = q_order[qi]
            age = h - born
            m = (age > 0) & (age <= window_h) & (np.abs(lat - q_lat[q]) < (arrive_km + 0.5) / 111.2)
            if m.any():
                m[m] &= np.isin(src[m], list(q_srcs[q]))
                if m.any():
                    near = km(q_lat[q], q_lon[q], lat[m], lon[m]) <= arrive_km
                    if near.any():
                        a = age[m][near].astype(float)
                        out[q] = (w[m][near][:, None] * np.exp(-a[:, None] * rates[None, :])).sum(0) / particles
            qi += 1
        # releases at the start of this hour
        k = ri
        while k < len(r_hour) and r_hour[k] == h:
            k += 1
        if k > ri:
            part = rel.iloc[ri:k]
            lat = np.concatenate([lat, np.repeat(part["lat"].to_numpy(float), particles)])
            lon = np.concatenate([lon, np.repeat(part["lon"].to_numpy(float), particles)])
            born = np.concatenate([born, np.full((k - ri) * particles, h, np.int64)])
            w = np.concatenate([w, np.repeat(part["weight"].to_numpy(float), particles)])
            src = np.concatenate([src, np.repeat(part["src"].to_numpy(np.int64), particles)])
            ri = k
        # drop water older than the window, then move the rest through the hour
        keep = (h - born) < window_h
        lat, lon, born, w, src = lat[keep], lon[keep], born[keep], w[keep], src[keep]
        if qi >= len(q_order):
            break
        if len(lat):
            for s in range(n_sub):
                lat, lon = step(field, lat, lon, h + s * dt / 3600, dt, sigma, rng)
            h += 1
        else:   # nothing in the water: jump to the next release or sample
            nxt = [int(q_hour[q_order[qi]])] + ([int(r_hour[ri])] if ri < len(r_hour) else [])
            h = max(h + 1, min(nxt))
    return out


def step(field: Field, lat, lon, t: float, dt: float, sigma: float, rng, uv=None) -> tuple[np.ndarray, np.ndarray]:
    """One midpoint step on the stream with a random spread; a step that would end on land or off the squares is not
    taken. uv(t) gives (U, V) grids on the field's squares; the tide's by default."""
    uv = uv or field.grid_uv
    U, V = uv(t)
    u, v = field.sample(U, V, lat, lon)
    coslat = np.cos(np.radians(lat))
    mlat = lat + 0.5 * dt * v / 111200
    mlon = lon + 0.5 * dt * u / (111200 * coslat)
    U, V = uv(t + dt / 7200)
    u, v = field.sample(U, V, mlat, mlon)
    dx = dt * u + (rng.normal(0, sigma, len(lat)) if sigma else 0)
    dy = dt * v + (rng.normal(0, sigma, len(lat)) if sigma else 0)
    nlat, nlon = lat + dy / 111200, lon + dx / (111200 * coslat)
    ok = field.is_wet(nlat, nlon)
    return np.where(ok, nlat, lat), np.where(ok, nlon, lon)


def straight_line(spill: pd.DataFrame, outf: pd.DataFrame, qry: pd.DataFrame, t90: float = T90_H) -> np.ndarray:
    """The comparator without the tide: decayed spilling hours in the window at counted overflows within S_KM of the
    sampling point. qry: hour, site_lat, site_lon."""
    out = np.zeros(len(qry))
    by = {o: (g["hour"].to_numpy(np.int64), g["share"].to_numpy(float)) for o, g in spill.groupby("id")}
    rate = math.log(10) / t90
    ol, on, oid = outf["lat"].to_numpy(float), outf["lon"].to_numpy(float), outf["id"].to_numpy()
    for k, q in enumerate(qry.itertuples()):
        for o in oid[km(q.site_lat, q.site_lon, ol, on) <= S_KM]:
            if o not in by:
                continue
            hh, ss = by[o]
            age = q.hour - hh
            m = (age > 0) & (age <= WINDOW_H)
            out[k] += float((ss[m] * np.exp(-rate * age[m])).sum())
    return out


def doses(field: Field, ev: pd.DataFrame, pos: pd.DataFrame, samples: pd.DataFrame, sites: pd.DataFrame,
          t90s=(T90_H, *T90_SENSITIVITY)) -> tuple[pd.DataFrame, dict]:
    """Every sample's plume dose (at each T90) and the comparator's, from one source of spill events.
    ev: id, start, end. pos: id, lat, lon. samples: sample_key, site_id, time. sites: site_id, lat, lon."""
    beaches = sites[["site_id", "lat", "lon"]].dropna().reset_index(drop=True)
    sea = {}
    for b in beaches.itertuples():
        sea[b.site_id] = field.nearest_wet(b.lat, b.lon, BEACH_KM)
    outf = counted_outfalls(field, pos, beaches)
    src = {o: k for k, o in enumerate(outf["id"])}
    spill = spilling_hours(ev[ev["id"].astype(str).isin(set(outf["id"]))])
    sm = samples.copy()
    sm["hour"] = np.floor(hours_since_t0(sm["time"])).astype(np.int64)
    at = beaches.set_index("site_id")
    sm["site_lat"], sm["site_lon"] = sm["site_id"].map(at["lat"]), sm["site_id"].map(at["lon"])
    per_site = {s: set() for s in sm["site_id"].unique()}
    for o, bs in zip(outf["id"], outf["beaches"]):
        for b in bs:
            if b in per_site:
                per_site[b].add(src[o])
    # only spilling hours some sample could see: a sample within RANGE_KM in the window after
    keep = np.zeros(len(spill), bool)
    sample_hours = {s: np.sort(g["hour"].to_numpy()) for s, g in sm.groupby("site_id")}
    o_hours = {}
    for o, bs in zip(outf["id"], outf["beaches"]):
        hs = [sample_hours[b] for b in bs if b in sample_hours]
        o_hours[o] = np.sort(np.concatenate(hs)) if hs else np.empty(0, np.int64)
    for o, idx in spill.groupby("id").indices.items():
        hs = o_hours.get(o, np.empty(0, np.int64))
        if not len(hs):
            continue
        h = spill["hour"].to_numpy()[idx]
        nxt = np.searchsorted(hs, h, side="right")
        ok = nxt < len(hs)
        ok[ok] &= hs[nxt[ok]] - h[ok] <= WINDOW_H
        keep[idx] = ok
    sp = spill[keep]
    rp = outf.set_index("id")
    rel = pd.DataFrame({"hour": sp["hour"].to_numpy(np.int64), "lat": sp["id"].map(rp["rel_lat"]).to_numpy(float),
                        "lon": sp["id"].map(rp["rel_lon"]).to_numpy(float), "weight": sp["share"].to_numpy(float),
                        "src": sp["id"].map(src).to_numpy(np.int64)})
    has_sea = sm["site_id"].map(lambda s: sea.get(s) is not None).to_numpy()
    q = sm[has_sea].reset_index(drop=True)
    qry = pd.DataFrame({"hour": q["hour"].to_numpy(np.int64),
                        "lat": [sea[s][0] for s in q["site_id"]], "lon": [sea[s][1] for s in q["site_id"]],
                        "srcs": [per_site[s] for s in q["site_id"]]})
    got = simulate(field, rel, qry, t90s)
    res = pd.DataFrame({"sample_key": sm["sample_key"], "site_id": sm["site_id"], "sea_square": has_sea,
                        "outfalls_in_range": sm["site_id"].map(lambda s: len(per_site[s])).to_numpy()})
    for k, t in enumerate(t90s):
        col = np.zeros(len(sm))
        col[has_sea] = got[:, k]
        res[f"dose_t{t:g}"] = col
    res["straight"] = straight_line(sp, outf, sm[["hour", "site_lat", "site_lon"]])
    info = {"overflows_with_positions": int(len(pos)), "overflows_counted": int(len(outf)),
            "overflows_counted_with_spills": int(spill["id"].nunique()), "spilling_hours": float(spill["share"].sum()),
            "releases_simulated": int(len(rel)), "samples": int(len(sm)), "samples_without_sea_square": int((~has_sea).sum()),
            "samples_with_dose": int((res[f"dose_t{T90_H:g}"] > 0).sum()), "samples_with_straight": int((res["straight"] > 0).sum())}
    return res, info


# ------------------------------------------------------------------ steps
def sha256(f: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(f).read_bytes()).hexdigest()


def commit() -> str:
    return subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def do_field(a) -> int:
    f, info = build_field(a.currents)
    a.out.mkdir(parents=True, exist_ok=True)
    f.save(a.out / "field.npz")
    info["file"] = str(a.out / "field.npz")
    (a.out / "field.json").write_text(json.dumps(info, indent=1))
    print(json.dumps(info, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    import sea_plume_steps as steps   # the steps that read samples and models, kept apart from the model
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=("field", "check", "features", "fit", "read", "diagnose"))
    ap.add_argument("--currents", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--main", type=Path)
    ap.add_argument("--rain", type=Path)
    ap.add_argument("--fetch", type=Path)
    ap.add_argument("--fetch-ie", type=Path)
    ap.add_argument("--edm", type=Path)
    ap.add_argument("--edm2026", type=Path)
    ap.add_argument("--sha")
    a = ap.parse_args(argv)
    return {"field": do_field, "check": steps.do_check, "features": steps.do_features, "fit": steps.do_fit,
            "read": steps.do_read, "diagnose": steps.do_diagnose}[a.step](a)


if __name__ == "__main__":
    sys.exit(main())
