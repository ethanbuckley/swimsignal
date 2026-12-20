"""SAT-RUTLAND (docs/SAT-RUTLAND-OLCI-2026-12.md): Sentinel-3 OLCI over Rutland Water, June to August 2026.

    PYTHONPATH=<folder with h5py> python scripts/sat_rutland_olci/olci.py search --out "$OUT"
    ... flags --out "$OUT"     # tie-point geolocation + WQSF window per granule
    ... refl  --out "$OUT"     # Oa08 and Oa11 only for usable granules on days Sentinel-2 is also usable
    ... score --out "$OUT"     # writes data/research/sat_rutland_olci.v1.json (counts and summaries only)
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
from rangefile import Budget, RangeFile  # noqa: E402

WB_ID = "GB30536479"
PERIOD = ("2026-06-01", "2026-08-31")
SEARCH = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
TOKEN = "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel3euwest/sentinel-3"
PIXEL_M = 300.0
MIN_VALID = 4
TIE_STEP = 64
BAD = ("INVALID", "LAND", "CLOUD", "CLOUD_AMBIGUOUS", "CLOUD_MARGIN", "SNOW_ICE", "SUSPECT", "HISOLZEN",
       "SATURATED", "AC_FAIL", "ADJAC")
# Amendment A1 (post hoc): every inland-water pixel also carries LAND, so A1 drops LAND and requires INLAND_WATER.
BAD_A1 = tuple(n for n in BAD if n != "LAND")
NEED_A1 = "INLAND_WATER"
LAND_BIT, INLAND_BIT = 2, 5   # bit positions in these files' WQSF flag_masks (read from the file, 20 Dec 2026)
S2_CLEAR = 0.8
MIN_PAIRS, AGREE_RHO = 8, 0.6
MAX_BYTES, MAX_REQUESTS = 250 * 1024 ** 2, 1500


# ---- pure pieces (tested) ------------------------------------------------------------------------------------------

def tie_interp(tie: np.ndarray, cols: np.ndarray, step: int = TIE_STEP) -> np.ndarray:
    """Values at full-resolution columns `cols` from a tie grid sampled every `step` columns (rows unchanged)."""
    x = np.arange(tie.shape[1]) * step
    return np.vstack([np.interp(cols, x, row) for row in tie])


def flag_bits(masks, meanings: str, wanted=BAD) -> tuple[int, list[str]]:
    names = meanings.split()
    m = {n: int(v) for n, v in zip(names, np.asarray(masks).astype(np.uint64).tolist())}
    bits = 0
    for n in wanted:
        bits |= m.get(n, 0)
    return bits, [n for n in wanted if n not in m]


def valid(wqsf: np.ndarray, bad_bits: int) -> np.ndarray:
    return (wqsf.astype(np.uint64) & np.uint64(bad_bits)) == 0


def valid_a1(wqsf: np.ndarray, masks, meanings: str) -> np.ndarray:
    bad, _ = flag_bits(masks, meanings, BAD_A1)
    need, _ = flag_bits(masks, meanings, (NEED_A1,))
    q = wqsf.astype(np.uint64)
    return valid(q, bad) & ((q & np.uint64(need)) != 0)


def adds(olci_days: set, s2_days: set) -> list:
    """OLCI usable days with no Sentinel-2 view the day before, on the day or the day after (#1070 A4)."""
    return sorted(d for d in olci_days if not any(d + timedelta(days=k) in s2_days for k in (-1, 0, 1)))


def s2_days(series: list[dict], period=PERIOD, share: float = S2_CLEAR) -> dict:
    """{date: ndci} for clear Sentinel-2 views in the period (clear_core >= share x n_core)."""
    a, b = date.fromisoformat(period[0]), date.fromisoformat(period[1])
    out = {}
    for x in series:
        d = date.fromisoformat(x["date"])
        if a <= d <= b and x.get("n_core") and x.get("clear_core") is not None and x["clear_core"] >= share * x["n_core"]:
            out[d] = x.get("ndci")
    return out


def spearman(a, b) -> float:
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    return float(np.corrcoef(ra, rb)[0, 1])


# ---- inputs --------------------------------------------------------------------------------------------------------

def scalar(x, default: float = 0.0) -> float:
    """A netCDF attribute as a float: files store scale and offset as one-element arrays."""
    return default if x is None else float(np.asarray(x).ravel()[0])


def outline():
    import geopandas as gpd
    g = gpd.read_parquet(REPO / "data" / "processed" / "lakes.parquet")
    return g[g.wb_id == WB_ID].geometry.iloc[0]


def budget(out: Path) -> Budget:
    led = out / "ledger.jsonl"
    b = Budget(MAX_BYTES, MAX_REQUESTS, led)
    if led.exists():
        for x in led.read_text().splitlines():
            b.requests += 1
            b.bytes += json.loads(x)["bytes"]
    return b


def cmd_search(out: Path) -> None:
    import geopandas as gpd
    from shapely.geometry import shape
    poly = gpd.GeoSeries([outline()], crs=27700).to_crs(4326).iloc[0]
    out.mkdir(parents=True, exist_ok=True)
    body = json.dumps({"collections": ["sentinel-3-olci-wfr-l2-netcdf"], "intersects": json.loads(gpd.GeoSeries([poly]).to_json())["features"][0]["geometry"],
                       "datetime": f"{PERIOD[0]}T00:00:00Z/{PERIOD[1]}T23:59:59Z", "limit": 200}).encode()
    req = urllib.request.Request(SEARCH, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
    budget(out).charge(len(raw), SEARCH)
    feats = json.loads(raw)["features"]
    keep = [f for f in feats if shape(f["geometry"]).contains(poly)]
    items = [{"id": f["id"], "datetime": f["properties"]["datetime"],
              "assets": {k: {"href": f["assets"][k]["href"], "size": f["assets"][k]["file:size"]}
                         for k in ("tie-geo-coordinates", "wqsf", "oa08-reflectance", "oa11-reflectance")}} for f in keep]
    (out / "items.json").write_text(json.dumps(items, indent=1))
    print(json.dumps({"found": len(feats), "covering": len(items)}))


def open_h5(asset: dict, tok: str, b: Budget):
    import h5py
    return h5py.File(RangeFile(asset["href"] + "?" + tok, asset["size"], b), "r")


def window(lat: np.ndarray, lon: np.ndarray, poly4326, rows_half: int = 40, max_deg: float = 0.25):
    """Row and column bounds around the outline: from the tie point nearest its centroid, +-rows_half rows and one
    tie step either side in columns (tie points are 64 columns, about 19 km, apart: wider than the lake)."""
    cx, cy = poly4326.centroid.x, poly4326.centroid.y
    d2 = (lat - cy) ** 2 + ((lon - cx) * np.cos(np.radians(cy))) ** 2
    if not np.isfinite(d2).any():
        return None
    r, j = np.unravel_index(np.nanargmin(d2), d2.shape)
    if d2[r, j] > max_deg ** 2:
        return None
    r0, r1 = max(r - rows_half, 0), min(r + rows_half + 1, lat.shape[0])
    c0 = max((j - 1) * TIE_STEP, 0)
    c1 = min((j + 1) * TIE_STEP + 1, (lat.shape[1] - 1) * TIE_STEP + 1)
    return int(r0), int(r1), int(c0), int(c1)


def cmd_flags(out: Path) -> None:
    import geopandas as gpd
    from pyproj import Transformer
    poly = outline()
    p4326 = gpd.GeoSeries([poly], crs=27700).to_crs(4326).iloc[0]
    pure, margin = poly.buffer(-PIXEL_M / 2, join_style="mitre"), poly.buffer(-1.5 * PIXEL_M, join_style="mitre")
    from shapely import contains_xy
    tr = Transformer.from_crs(4326, 27700, always_xy=True)
    items = json.loads((out / "items.json").read_text())
    tok = json.load(urllib.request.urlopen(TOKEN, timeout=30))["token"]
    b = budget(out)
    res_f = out / "flags.jsonl"
    done = {json.loads(x)["id"] for x in res_f.read_text().splitlines()} if res_f.exists() else set()
    for it in items:
        if it["id"] in done:
            continue
        rec = {"id": it["id"], "datetime": it["datetime"]}
        try:
            g = open_h5(it["assets"]["tie-geo-coordinates"], tok, b)
            lat_ds, lon_ds = g["latitude"], g["longitude"]
            lat = lat_ds[:] * scalar(lat_ds.attrs.get("scale_factor"), 1) + scalar(lat_ds.attrs.get("add_offset"))
            lon = lon_ds[:] * scalar(lon_ds.attrs.get("scale_factor"), 1) + scalar(lon_ds.attrs.get("add_offset"))
            w = window(lat, lon, p4326)
            if w is None:
                rec["status"] = "outline not in grid"
            else:
                r0, r1, c0, c1 = w
                cols = np.arange(c0, c1)
                la, lo = tie_interp(lat[r0:r1], cols), tie_interp(lon[r0:r1], cols)
                x, y = tr.transform(lo, la)
                is_pure, is_margin = contains_xy(pure, x, y), contains_xy(margin, x, y)
                f = open_h5(it["assets"]["wqsf"], tok, b)
                ds = f["WQSF"]
                bits, missing = flag_bits(ds.attrs["flag_masks"], ds.attrs["flag_meanings"].decode()
                                          if isinstance(ds.attrs["flag_meanings"], bytes) else ds.attrs["flag_meanings"])
                q = ds[r0:r1, c0:c1]
                v = valid(q, bits)
                meanings = ds.attrs["flag_meanings"]
                meanings = meanings.decode() if isinstance(meanings, bytes) else meanings
                counts = {n: int(((q[is_margin].astype(np.uint64) & np.uint64(int(m))) != 0).sum())
                          for n, m in zip(meanings.split(), np.asarray(ds.attrs["flag_masks"]).astype(np.uint64).tolist())}
                rec["margin_flag_counts"] = {k: c for k, c in counts.items() if c}
                va1 = valid_a1(q, ds.attrs["flag_masks"], meanings)
                rec["valid_margin_a1"] = int((va1 & is_margin).sum())
                rec.update({"status": "read", "window": [int(r0), int(r1), int(c0), int(c1)], "flags_missing": missing,
                            "pure": int(is_pure.sum()), "margin": int(is_margin.sum()),
                            "valid_margin": int((v & is_margin).sum()), "valid_pure": int((v & is_pure).sum())})
                np.savez_compressed(out / f"px_{it['id']}.npz", margin=is_margin, valid=v, valid_a1=va1, wqsf=q)
        except SystemExit:
            raise
        except Exception as ex:  # noqa: BLE001
            rec["status"] = f"error: {str(ex)[:120]}"
        with res_f.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
    print(json.dumps({"requests": b.requests, "bytes": b.bytes}))


def usable_by_day(out: Path) -> dict:
    days: dict = {}
    for x in (out / "flags.jsonl").read_text().splitlines():
        r = json.loads(x)
        if r.get("status") == "read":
            d = date.fromisoformat(r["datetime"][:10])
            days.setdefault(d, []).append(r)
    return days


def s2_series() -> list[dict]:
    o = json.loads((REPO / "data" / "research" / "lake_observations.v1.json").read_text())
    by = {L["name"]: L["series"] for L in o["lakes"] if "rutland" in L["name"].lower()}
    sykes = {x["date"]: x for x in by.get("Rutland Water Sykes Lane", [])}
    whit = {x["date"]: x for x in by.get("Rutland Water Whitwell Creek", [])}
    return [sykes.get(d) or whit[d] for d in sorted(set(sykes) | set(whit))]


def cmd_refl(out: Path, rule: str = "stated") -> None:
    key_n, key_v = ("valid_margin", "valid") if rule == "stated" else ("valid_margin_a1", "valid_a1")
    s2 = s2_days(s2_series())
    days = usable_by_day(out)
    tok = json.load(urllib.request.urlopen(TOKEN, timeout=30))["token"]
    b = budget(out)
    items = {it["id"]: it for it in json.loads((out / "items.json").read_text())}
    res_f = out / "refl.jsonl"
    done = {json.loads(x)["id"] for x in res_f.read_text().splitlines()} if res_f.exists() else set()
    for d, recs in sorted(days.items()):
        if d not in s2:
            continue
        for r in recs:
            if r.get(key_n, 0) < MIN_VALID or r["id"] in done:
                continue
            r0, r1, c0, c1 = r["window"]
            px = np.load(out / f"px_{r['id']}.npz")
            m = px["margin"] & px[key_v]
            vals = {}
            for band, key in (("Oa08", "oa08-reflectance"), ("Oa11", "oa11-reflectance")):
                f = open_h5(items[r["id"]]["assets"][key], tok, b)
                ds = f[f"{band}_reflectance"]
                raw = ds[r0:r1, c0:c1].astype(float)
                fill = ds.attrs.get("_FillValue")
                if fill is not None:
                    raw[raw == scalar(fill)] = np.nan
                vals[band] = raw * scalar(ds.attrs.get("scale_factor"), 1) + scalar(ds.attrs.get("add_offset"))
            nd = (vals["Oa11"] - vals["Oa08"]) / (vals["Oa11"] + vals["Oa08"])
            sel = nd[m & np.isfinite(nd)]
            with res_f.open("a") as fh:
                fh.write(json.dumps({"id": r["id"], "rule": rule, "date": d.isoformat(), "n": int(sel.size),
                                     "ndci_olci": float(np.median(sel)) if sel.size else None}) + "\n")
    print(json.dumps({"requests": b.requests, "bytes": b.bytes}))


def outcome(read: list[dict], key: str, s2: dict, refl: list[dict], rule: str) -> dict:
    by: dict = {}
    for r in read:
        by.setdefault(date.fromisoformat(r["datetime"][:10]), []).append(r)
    usable = {d for d, rs in by.items() if any(r.get(key, 0) >= MIN_VALID for r in rs)}
    add = adds(usable, set(s2))
    best: dict = {}
    for r in refl:
        if r.get("rule", "stated") == rule and r["ndci_olci"] is not None and (
                r["date"] not in best or r["n"] > best[r["date"]]["n"]):
            best[r["date"]] = r
    pairs = [(s2[date.fromisoformat(k)], v["ndci_olci"]) for k, v in sorted(best.items())
             if s2.get(date.fromisoformat(k)) is not None]
    rho = spearman([a for a, _ in pairs], [b for _, b in pairs]) if len(pairs) >= MIN_PAIRS else None
    res = {"granules_usable": int(sum(r.get(key, 0) >= MIN_VALID for r in read)),
           "valid_margin_per_granule": [int(r.get(key, 0)) for r in read],
           "olci_usable_days": sorted(d.isoformat() for d in usable),
           "olci_days_without_s2_within_a_day": [d.isoformat() for d in add],
           "both_same_day": sorted(d.isoformat() for d in usable & set(s2)), "pairs": len(pairs),
           "pair_values": [[round(a, 4), round(b, 4)] for a, b in pairs],
           "spearman_s2_vs_olci_ndci": None if rho is None else round(rho, 3)}
    if not add:
        res["outcome"] = "OLCI adds no days"
    elif rho is not None and rho >= AGREE_RHO:
        res["outcome"] = "adds days and agrees"
    else:
        res["outcome"] = "adds days, agreement weak or unmeasurable (fewer than 8 pairs or rho under 0.6)"
    return res


def both_flags(out: Path, r: dict) -> int:
    """Margin pixels with both LAND and INLAND_WATER set, counted from the saved flag words (not from per-flag totals)."""
    px = np.load(out / f"px_{r['id']}.npz")
    land, inland = 1 << LAND_BIT, 1 << INLAND_BIT
    q = px["wqsf"][px["margin"]].astype(np.uint64)
    return int((((q & np.uint64(land)) != 0) & ((q & np.uint64(inland)) != 0)).sum())


def cmd_score(out: Path) -> dict:
    flags = [json.loads(x) for x in (out / "flags.jsonl").read_text().splitlines()]
    read = [r for r in flags if r.get("status") == "read"]
    s2 = s2_days(s2_series())
    refl = [json.loads(x) for x in (out / "refl.jsonl").read_text().splitlines()] if (out / "refl.jsonl").exists() else []
    b = budget(out)
    res = {"record": "docs/SAT-RUTLAND-OLCI-2026-12.md", "period": PERIOD, "wb_id": WB_ID,
           "credit": "Contains modified Copernicus Sentinel data 2026",
           "claim": "colour-index screen only; not chlorophyll, algae, toxin or safety evidence; no view means unknown",
           "granules_covering": len(flags), "granules_read": len(read),
           "first_last_granule": [min(r["datetime"] for r in flags), max(r["datetime"] for r in flags)],
           "granules_not_read": {r["id"]: r["status"] for r in flags if r.get("status") != "read"},
           "flags_missing_from_files": sorted({n for r in read for n in r.get("flags_missing", [])}),
           "pixels_per_granule": {k: {"median": float(np.median([r[k] for r in read])) if read else None,
                                      "min": int(min(r[k] for r in read)) if read else None,
                                      "max": int(max(r[k] for r in read)) if read else None} for k in ("pure", "margin")},
           "nominal_estimate_margin": 7.1,
           "margin_pixels_with_land_and_inland_water": [both_flags(out, r) for r in read],
           "granules": [{"datetime": r["datetime"], "pure": r["pure"], "margin": r["margin"],
                         "valid_margin": r["valid_margin"], "valid_margin_a1": r.get("valid_margin_a1")} for r in read],
           "days_with_a_granule": len({r["datetime"][:10] for r in read}),
           "s2_clear_days": sorted(d.isoformat() for d in s2),
           "stated_rule": outcome(read, "valid_margin", s2, refl, "stated"),
           "amendment_a1_post_hoc": outcome(read, "valid_margin_a1", s2, refl, "a1"),
           "requests": b.requests, "bytes": b.bytes}
    (REPO / "data" / "research" / "sat_rutland_olci.v1.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k not in ("s2_clear_days",)}, indent=1, default=str))
    return res


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("stage", choices=["search", "flags", "refl", "score"])
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--rule", choices=["stated", "a1"], default="stated")
    ns = a.parse_args()
    if ns.stage == "refl":
        cmd_refl(ns.out, ns.rule)
    else:
        {"search": cmd_search, "flags": cmd_flags, "score": cmd_score}[ns.stage](ns.out)
