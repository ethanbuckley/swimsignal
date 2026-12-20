"""The sea temperature at each checked beach at each time of year, from the Copernicus North West Shelf reanalysis, and
the check that it can stand beside the forecast model's figure on the page: data/processed/sea_temp_usual.v1.json,
frozen. The protocol, written before any value was read, is docs/SEA-SEASON-CHECK-2026-12.md; this script carries it
out and does not change its numbers.

Reads Copernicus Marine's open ARCO store (geo-chunked Zarr, the copies the Copernicus Marine Toolbox reads) with plain
HTTPS: no login, no toolbox. About 100 MB once; nothing is kept but the result.

    uv run --with numcodecs --with numpy python -I scripts/make_sea_temp_usual.py [--out PATH]

Exit 1, with the reason, if the same-figure check fails; the file is still written with `ships: false` so the
result is on record. Waters that fail the agreement check get no `days`.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from statistics import median, quantiles
from zoneinfo import ZoneInfo

import numcodecs
import numpy as np

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "processed" / "sea_temp_usual.v1.json"
WATERS = REPO / "data" / "raw" / "sea_temp_waters.json"
ARCO = "https://s3.waw3-1.cloudferro.com/mdl-arco-geo-041/arco"
PAST = f"{ARCO}/NWSHELF_MULTIYEAR_PHY_004_009/cmems_mod_nws_phy-t_my_7km-3D_P1D-m_202012/geoChunked.zarr"
DAILY = f"{ARCO}/NWSHELF_ANALYSISFORECAST_PHY_004_013/cmems_mod_nws_phy-tem_anfc_1.5km-3D_P1D-m_202511/geoChunked.zarr"
HOURLY = f"{ARCO}/NWSHELF_ANALYSISFORECAST_PHY_004_013/cmems_mod_nws_phy-sst_anfc_1.5km-2D_PT1H-i_202511/geoChunked.zarr"
HEAD = {"User-Agent": "swimsignal-sea-temp-usual/1.0 (+https://swimsignal.co.uk/)"}
UK = ZoneInfo("Europe/London")
CREDIT = "Generated using E.U. Copernicus Marine Service Information; https://doi.org/10.48670/moi-00059"

# The protocol's numbers (docs/SEA-SEASON-CHECK-2026-12.md, "Method, fixed").
MAX_KM = 10.0
FIRST_YEAR, LAST_YEAR, WINDOW, MIN_DAYS, MIN_YEARS = 2006, 2025, 15, 10, 5
SAME_MEDIAN, SAME_P95 = 0.05, 0.2
AGREE_FROM, AGREE_TO = date(2024, 8, 2), date(2026, 9, 30)
AGREE_MIN_DAYS, AGREE_MEDIAN, AGREE_P90 = 365, 0.3, 1.0
HOURLY_SPATIAL_CHUNKS = 3

_got = {"bytes": 0, "chunks": 0}


def get(url: str) -> bytes | None:
    """The bytes at url, or None where the store has no such chunk (all land: Zarr leaves it out)."""
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=120) as r:
                b = r.read()
                _got["bytes"] += len(b)
                _got["chunks"] += 1
                return b
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            err = e
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(3 * 2 ** i)
    raise RuntimeError(f"{url}: {err}")


class Store:
    """One geo-chunked Zarr array, `thetao`, with its coordinates."""

    def __init__(self, url: str):
        self.url = url
        meta = json.loads(get(f"{url}/.zmetadata"))["metadata"]
        self.za, at = meta["thetao/.zarray"], meta["thetao/.zattrs"]
        self.dims = at["_ARRAY_DIMENSIONS"]
        self.scale, self.offset = at.get("scale_factor", 1.0), at.get("add_offset", 0.0)
        self.fill = self.za["fill_value"]
        self.coords = {d: self._coord(d, meta) for d in self.dims}
        self.time_units = meta["time/.zattrs"]["units"]

    def _coord(self, name: str, meta: dict) -> np.ndarray:
        za = meta[f"{name}/.zarray"]
        n, c = za["shape"][0], za["chunks"][0]
        parts = [self._decode(get(f"{self.url}/{name}/{k}"), za, (c,)) for k in range(math.ceil(n / c))]
        return np.concatenate(parts)[:n]

    @staticmethod
    def _decode(raw: bytes, za: dict, shape: tuple) -> np.ndarray:
        if za.get("compressor"):
            raw = numcodecs.get_codec(za["compressor"]).decode(raw)
        return np.frombuffer(raw, dtype=np.dtype(za["dtype"])).reshape(shape)

    def chunk(self, idx: tuple) -> np.ndarray:
        """°C, NaN for land or missing, the chunk at chunk index idx (one per dimension)."""
        shape = tuple(self.za["chunks"])
        raw = get(f"{self.url}/thetao/" + ".".join(str(i) for i in idx))
        if raw is None:
            return np.full(shape, np.nan)
        a = self._decode(raw, self.za, shape).astype("float64")
        a[a == self.fill] = np.nan
        return a * self.scale + self.offset

    def times(self) -> list[datetime]:
        per = 1000 if self.time_units.startswith("milliseconds") else 1
        assert self.time_units.split(" since ")[1].startswith("1970-01-01"), self.time_units
        return [datetime.fromtimestamp(float(t) / per, UTC) for t in self.coords["time"]]

    def nearest(self, lat: float, lon: float) -> tuple[int, int]:
        return int(np.abs(self.coords["latitude"] - lat).argmin()), int(np.abs(self.coords["longitude"] - lon).argmin())


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.pi / 180
    a = 0.5 - math.cos((lat2 - lat1) * p) / 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * (1 - math.cos((lon2 - lon1) * p)) / 2
    return 12742 * math.asin(math.sqrt(a))


def series(st: Store, squares: set[tuple[int, int]], t0: int, t1: int, surface: int | None) -> dict[tuple, np.ndarray]:
    """{(i, j): values for time indices t0 to t1 inclusive} at each square, read chunk by chunk."""
    cz = st.za["chunks"]
    tc, ic, jc = cz[0], cz[-2], cz[-1]
    by_chunk: dict[tuple, list] = {}
    for i, j in squares:
        by_chunk.setdefault((i // ic, j // jc), []).append((i, j))
    out = {sq: np.full(t1 - t0 + 1, np.nan) for sq in squares}
    jobs = [(ci, cj, k) for (ci, cj) in by_chunk for k in range(t0 // tc, t1 // tc + 1)]

    def one(job):
        ci, cj, k = job
        idx = (k, surface // cz[1], ci, cj) if surface is not None else (k, ci, cj)
        a = st.chunk(idx)
        if surface is not None:
            a = a[:, surface % cz[1]]
        return job, a

    with ThreadPoolExecutor(max_workers=6) as pool:
        for (ci, cj, k), a in pool.map(one, jobs):
            lo, hi = max(t0, k * tc), min(t1, k * tc + tc - 1)
            if lo > hi:
                continue
            for i, j in by_chunk[(ci, cj)]:
                v = a[lo - k * tc: hi - k * tc + 1, i - ci * ic, j - cj * jc]
                out[(i, j)][lo - t0: hi - t0 + 1] = v[: hi - lo + 1]
    return out


def _leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def usual(by: dict[date, float]) -> list[list | None]:
    """366 entries (index 59 is 29 February): [p10, p50, p90, days, [years]] or None. As make_lake_level_usual.usual."""
    out: list[list | None] = []
    years = sorted({d.year for d in by})
    for doy in range(366):
        vals: list[float] = []
        per_year: dict[int, int] = {}
        for y in years:
            centre = date(y, 1, 1) + timedelta(days=doy if _leap(y) or doy < 59 else doy - 1)
            got = [by[d] for d in (centre + timedelta(days=o) for o in range(-WINDOW, WINDOW + 1)) if d in by]
            if len(got) >= MIN_DAYS:
                per_year[y] = len(got)
                vals += got
        if len(per_year) < MIN_YEARS:
            out.append(None)
            continue
        q = quantiles(vals, n=10, method="inclusive")
        out.append([round(q[0], 2), round(q[4], 2), round(q[8], 2), sum(per_year.values()), sorted(per_year)])
    return out


def pct(xs: list[float], p: int) -> float:
    return quantiles(xs, n=100, method="inclusive")[p - 1]


def same_figure(ws: dict, daily: Store) -> dict:
    """Step 3: the daily dataset against the UK-day mean of the hourly one, the page's figure."""
    hourly = Store(HOURLY)
    hz = hourly.za["chunks"]
    ht = hourly.times()
    k = next(n for n in range(len(ht) // hz[0] + 1) if ht[n * hz[0]] >= datetime(2024, 8, 2, tzinfo=UTC))
    sq = {w: hourly.nearest(x["lat"], x["lon"]) for w, x in ws.items()}
    chunks = sorted({(i // hz[1], j // hz[2]) for i, j in sq.values()})[:HOURLY_SPATIAL_CHUNKS]
    picked = {w: s for w, s in sq.items() if (s[0] // hz[1], s[1] // hz[2]) in chunks}
    t0, t1 = k * hz[0], k * hz[0] + hz[0] - 1
    hv = series(hourly, set(picked.values()), t0, t1, None)
    dt = daily.times()
    dsq = {w: daily.nearest(ws[w]["lat"], ws[w]["lon"]) for w in picked}
    first = ht[t0].astimezone(UK).date()
    d0 = next(n for n, t in enumerate(dt) if t.date() >= first)
    d1 = next(n for n, t in enumerate(dt) if t.date() >= ht[t1].date())
    dv = series(daily, set(dsq.values()), d0, d1, len(daily.coords["elevation"]) - 1)
    diffs = []
    for w, s in picked.items():
        by_day: dict[date, list] = {}
        for n, v in enumerate(hv[s]):
            by_day.setdefault(ht[t0 + n].astimezone(UK).date(), []).append(v)
        for n in range(d1 - d0 + 1):
            d = dt[d0 + n].date()
            hrs = by_day.get(d, [])
            full = len(hrs) == round((datetime(d.year, d.month, d.day, tzinfo=UK) + timedelta(days=1)
                                      - datetime(d.year, d.month, d.day, tzinfo=UK)).total_seconds() / 3600)
            # the first and last UK days of the chunk lack hours: only whole days, both values present
            hv_mean = float(np.mean(hrs)) if full and np.all(np.isfinite(hrs)) else math.nan
            if math.isfinite(hv_mean) and math.isfinite(dv[dsq[w]][n]):
                diffs.append(abs(hv_mean - float(dv[dsq[w]][n])))
    out = {"waters": len(picked), "pairs": len(diffs), "from": first.isoformat(), "chunks": [list(c) for c in chunks]}
    if len(diffs) < 100:
        return out | {"pass": False, "why": "fewer than 100 pairs"}
    m, p95 = median(diffs), pct(diffs, 95)
    return out | {"median_abs_c": round(m, 3), "p95_abs_c": round(p95, 3), "pass": m <= SAME_MEDIAN and p95 <= SAME_P95}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    ws = json.loads(WATERS.read_text())["waters"]
    past, daily = Store(PAST), Store(DAILY)
    print(f"{len(ws)} waters; reading the stores", file=sys.stderr)

    same = same_figure(ws, daily)
    print(f"same figure: {same}", file=sys.stderr)

    # Step 1: each water's reanalysis square, the nearest with values within MAX_KM.
    plat, plon = past.coords["latitude"], past.coords["longitude"]
    cands = {}
    for w, x in ws.items():
        near = [(km(x["lat"], x["lon"], float(plat[i]), float(plon[j])), i, j)
                for i in range(len(plat)) if abs(plat[i] - x["lat"]) < 0.2
                for j in range(len(plon)) if abs(plon[j] - x["lon"]) < 0.3]
        cands[w] = sorted(c for c in near if c[0] <= MAX_KM)
    pt = past.times()
    pt0 = next(n for n, t in enumerate(pt) if t.date() >= date(FIRST_YEAR, 1, 1))
    pt1 = len(pt) - 1
    surf = len(past.coords["elevation"]) - 1
    assert past.coords["elevation"][surf] == 0 and daily.coords["elevation"][-1] == 0
    pv = series(past, {(i, j) for c in cands.values() for _, i, j in c}, pt0, pt1, surf)
    pick = {}
    for w, c in cands.items():
        for d, i, j in c:
            if np.isfinite(pv[(i, j)]).mean() > 0.9:
                pick[w] = (d, i, j)
                break

    # Step 4: agreement with the forecast model's daily values at the frozen square.
    dt = daily.times()
    d0 = next(n for n, t in enumerate(dt) if t.date() >= AGREE_FROM)
    d1 = max(n for n, t in enumerate(dt) if t.date() <= AGREE_TO)
    dsq = {w: daily.nearest(x["lat"], x["lon"]) for w, x in ws.items()}
    dv = series(daily, set(dsq.values()), d0, d1, len(daily.coords["elevation"]) - 1)
    pday = {t.date(): n - pt0 for n, t in enumerate(pt) if n >= pt0}

    stations, passed = {}, 0
    for w, x in ws.items():
        rec: dict = {"lat": x["lat"], "lon": x["lon"]}
        i0, j0 = dsq[w]
        if abs(daily.coords["latitude"][i0] - x["lat"]) > 0.005 or abs(daily.coords["longitude"][j0] - x["lon"]) > 0.01:
            rec["why"] = "the forecast model's grid has moved from the frozen square"
            stations[w] = rec
            continue
        if w not in pick:
            rec["why"] = f"no reanalysis sea square within {MAX_KM:g} km"
            stations[w] = rec
            continue
        dist, i, j = pick[w]
        rec["past_square"] = [round(float(plat[i]), 4), round(float(plon[j]), 4)]
        rec["past_km"] = round(dist, 1)
        diffs = []
        for n in range(d1 - d0 + 1):
            day = dt[d0 + n].date()
            pn = pday.get(day)
            if pn is None:
                continue
            a_, b_ = float(dv[(i0, j0)][n]), float(pv[(i, j)][pn])
            if math.isfinite(a_) and math.isfinite(b_):
                diffs.append(a_ - b_)
        ok = len(diffs) >= AGREE_MIN_DAYS
        agree = {"days": len(diffs)}
        if diffs:
            agree |= {"median_c": round(median(diffs), 3), "p90_abs_c": round(pct([abs(v) for v in diffs], 90), 3)}
            ok = ok and abs(agree["median_c"]) <= AGREE_MEDIAN and agree["p90_abs_c"] <= AGREE_P90
        rec["agreement"] = agree | {"pass": ok}
        if ok:
            by = {pt[pt0 + n].date(): float(v) for n, v in enumerate(pv[(i, j)])
                  if math.isfinite(v) and pt[pt0 + n].year <= LAST_YEAR}
            rec["days"] = usual(by)
            passed += 1
        stations[w] = rec

    ships = bool(same.get("pass")) and passed >= len(ws) / 2
    doc = {"schema": "swimsignal.sea-temp-usual", "version": "1", "made_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "protocol": "docs/SEA-SEASON-CHECK-2026-12.md", "credit": CREDIT,
           "datasets": {"past": PAST.split("/")[-2], "daily": DAILY.split("/")[-2], "hourly": HOURLY.split("/")[-2]},
           "rules": {"max_km": MAX_KM, "first_year": FIRST_YEAR, "last_year": LAST_YEAR, "window_days": WINDOW,
                     "min_days_a_year": MIN_DAYS, "min_years": MIN_YEARS, "same_median_c": SAME_MEDIAN,
                     "same_p95_c": SAME_P95, "agree_from": AGREE_FROM.isoformat(), "agree_to": AGREE_TO.isoformat(),
                     "agree_min_days": AGREE_MIN_DAYS, "agree_median_c": AGREE_MEDIAN, "agree_p90_abs_c": AGREE_P90,
                     "entry": "[p10, p50, p90 in °C, days counted, years], index 0 = 1 January, 59 = 29 February"},
           "same_figure": same, "waters": len(ws), "passed": passed, "ships": ships,
           "read": {"chunks": _got["chunks"], "mb": round(_got["bytes"] / 1e6, 1)}, "stations": stations}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n")
    print(f"passed {passed} of {len(ws)}; same figure {same.get('pass')}; ships {ships}; "
          f"read {doc['read']}; wrote {a.out}", file=sys.stderr)
    return 0 if same.get("pass") else 1


if __name__ == "__main__":
    sys.exit(main())
