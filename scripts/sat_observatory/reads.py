"""SAT-OBSERVATORY stage 2: is each view usable? Windowed quality reads (docs/SAT-OBSERVATORY-2026-12.md, section 3).

    python scripts/sat_observatory/reads.py s2 --out "$OUT"
    python scripts/sat_observatory/reads.py landsat --out "$OUT"
    python scripts/sat_observatory/reads.py timeline --out "$OUT"     # offline: the per-day table and A2/A4 counts

Reads only quality layers: Sentinel-2 SCL (20 m) and Landsat QA_PIXEL and SR_QA_AEROSOL (30 m). No reflectance and no
temperature is read here.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
for p in (HERE, REPO / "scripts" / "lake_algae_sat_eval"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import cog  # noqa: E402
from catalogue import END, PILOT, START, holds, outlines_ll  # noqa: E402

S2_CLEAR = (2, 4, 5, 6, 7)       # #377 / #986 clear classes
MIN_PIXELS = 25
MIN_SHARE = 0.9
S2_MAX_CLOUD = 98.0              # #986: a tile at 98% cloud or more is not read
LS_SHRINK_M = 30.0
LS_BAD = 0b111111                # QA_PIXEL bits 0-5: fill, dilated cloud, cirrus, cloud, shadow, snow
LS_WATER = 1 << 7
AEROSOL_HIGH = 3                 # SR_QA_AEROSOL bits 6-7
MIN_LOW_AEROSOL_SHARE = 0.5
TOKEN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2"
WORKERS = 6


# --- pure pieces (tested) --------------------------------------------------------------------------------------------

def window(t: list[float], bounds) -> tuple[int, int, int, int]:
    """[r0, r1) x [c0, c1) covering bounds (x0, y0, x1, y1) on a north-up grid with transform t."""
    res = abs(t[0])
    return (int(math.floor((t[5] - bounds[3]) / res)), int(math.ceil((t[5] - bounds[1]) / res)),
            int(math.floor((bounds[0] - t[2]) / res)), int(math.ceil((bounds[2] - t[2]) / res)))


def inside(outline, t: list[float], win) -> np.ndarray:
    import shapely
    r0, r1, c0, c1 = win
    res = abs(t[0])
    X, Y = np.meshgrid(t[2] + (np.arange(c0, c1) + 0.5) * res, t[5] - (np.arange(r0, r1) + 0.5) * res)
    return shapely.contains_xy(outline, X, Y)


def s2_usable(scl: np.ndarray, ins: np.ndarray) -> dict:
    n = int(ins.sum())
    clear = int((np.isin(scl, S2_CLEAR) & ins).sum())
    water = int(((scl == 6) & ins).sum())
    share = clear / n if n else 0.0
    return {"n_inside": n, "clear_share": round(share, 4), "water_share": round(water / n, 4) if n else 0.0,
            "usable": bool(n >= MIN_PIXELS and share >= MIN_SHARE)}


def ls_clear_water(qa: np.ndarray) -> np.ndarray:
    q = qa.astype(np.uint32)
    return ((q & LS_BAD) == 0) & ((q & LS_WATER) != 0)


def ls_judge(qa: np.ndarray, aer: np.ndarray | None, ins: np.ndarray) -> dict:
    ok = ls_clear_water(qa) & ins
    n, k = int(ins.sum()), int(ok.sum())
    rec = {"n_inside": n, "clear_water": k, "qa_clear": bool(k >= MIN_PIXELS and k >= MIN_SHARE * n)}
    if aer is not None and k:
        a = aer.astype(np.uint32)[ok]
        level = (a >> 6) & 0b11
        rec |= {"aer_not_high_share": round(float((level < AEROSOL_HIGH).mean()), 4),
                "aer_valid_share": round(float(((a >> 1) & 1).mean()), 4),
                "aer_interp_share": round(float(((a >> 5) & 1).mean()), 4)}
        rec["colour_usable"] = bool(rec["qa_clear"] and rec["aer_not_high_share"] >= MIN_LOW_AEROSOL_SHARE)
    else:
        rec["colour_usable"] = False
    return rec


def best_per_day(rows: list[dict], key: str) -> dict[tuple[str, str], dict]:
    """One row per (wb_id, day): a usable one if any, else the one with the most clear pixels."""
    out: dict[tuple[str, str], dict] = {}
    for r in rows:
        k = (r["wb_id"], r["date"])
        cur = out.get(k)
        score = (bool(r.get(key)), r.get("clear_share", r.get("clear_water", 0)))
        if cur is None or score > (bool(cur.get(key)), cur.get("clear_share", cur.get("clear_water", 0))):
            out[k] = r
    return out


def landsat_adds(s2_days: set[str], ls_days: set[str]) -> set[str]:
    """Landsat colour days with no usable Sentinel-2 day within one day either side."""
    def near(d):
        x = date.fromisoformat(d)
        return {(x + timedelta(days=i)).isoformat() for i in (-1, 0, 1)}
    return {d for d in ls_days if not (near(d) & s2_days)}


# --- reads -----------------------------------------------------------------------------------------------------------

class Headers:
    def __init__(self, net, sign=lambda u: u):
        self.net, self.sign, self.open, self.lock = net, sign, {}, threading.Lock()

    def fetch(self, url):
        return lambda a, b: self.net.get_range(self.sign(url), a, b)

    def window(self, url, win):
        with self.lock:
            h = self.open.get(url)
        if h is None:
            h = cog.open_cog(self.fetch(url))
            with self.lock:
                self.open[url] = h
        return cog.read_window(h, self.fetch(url), *win)


class Token:
    def __init__(self, net):
        self.net, self.tok, self.exp, self.lock = net, None, None, threading.Lock()

    def sign(self, url: str) -> str:
        with self.lock:
            if self.tok is None or datetime.now(timezone.utc) > self.exp - timedelta(minutes=5):
                d = self.net.get_json(TOKEN_URL)
                self.tok = d["token"]
                self.exp = datetime.fromisoformat(d["msft:expiry"].replace("Z", "+00:00"))
        return f"{url}?{self.tok}"


def utm_outlines(epsg: int):
    import geopandas as gpd
    import shapely
    g = gpd.read_parquet(REPO / "data" / "processed" / "lakes.parquet")
    g = g[g.wb_id.isin(PILOT)].copy()
    g["geometry"] = shapely.make_valid(g.geometry.values)
    return g.set_index("wb_id").to_crs(epsg).geometry


def epsg_of(p: dict) -> int:
    return int(p.get("proj:epsg") or str(p["proj:code"]).split(":")[1])


def run_items(items, one, out_file: Path):
    done = {}
    if out_file.exists():
        for line in out_file.read_text().splitlines():
            r = json.loads(line)
            done[(r["scene"], r["wb_id"])] = r
    lock, stop = threading.Lock(), []

    def go(it):
        if stop:
            return
        try:
            rows = one(it, done)
        except Exception as e:  # noqa: BLE001  a cap, a stop or an unreadable file ends that scene, recorded
            from satnet import CapReached, Stop
            if isinstance(e, (CapReached, Stop)):
                stop.append(str(e))
                return
            rows = [{"scene": it["id"], "wb_id": wb, "date": it["datetime"][:10], "error": f"{type(e).__name__}: {e}"}
                    for wb in it["_wbs"]]
        with lock, out_file.open("a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")

    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(go, items))
    return stop


def cmd_s2(out: Path) -> None:
    from satnet import Capped
    polys = outlines_ll()
    items = json.loads((out / "items" / "s2.json").read_text())
    todo = []
    for it in sorted(items, key=lambda x: x["datetime"]):
        if not (START <= it["datetime"][:10] <= END):
            continue
        if (it["props"].get("eo:cloud_cover") or 0) >= S2_MAX_CLOUD:
            continue
        wbs = [wb for wb in PILOT if holds(it, polys[wb])]
        if wbs:
            todo.append(it | {"_wbs": wbs})
    net = Capped(out / "ledger.jsonl", max_requests=3000, max_bytes=150 * 1024**2)
    hdr = Headers(net)
    utm = {}

    def one(it, done):
        e = epsg_of(it["props"])
        if e not in utm:
            utm[e] = utm_outlines(e)
        a = it["assets"]["scl"]
        rows = []
        for wb in it["_wbs"]:
            if (it["id"], wb) in done:
                continue
            o = utm[e][wb]
            win = window(a["proj:transform"], o.bounds)
            scl = hdr.window(a["href"], win)
            rows.append({"scene": it["id"], "wb_id": wb, "date": it["datetime"][:10],
                         "cloud": it["props"].get("eo:cloud_cover"), **s2_usable(scl, inside(o, a["proj:transform"], win))})
        return rows

    stop = run_items(todo, one, out / "s2_reads.jsonl")
    print(json.dumps({"scenes": len(todo), "requests": net.requests, "MB": round(net.bytes / 1e6, 1), "stop": stop}))


def cmd_landsat(out: Path) -> None:
    from satnet import Capped
    polys = outlines_ll()
    items = json.loads((out / "items" / "landsat.json").read_text())
    todo = []
    for it in sorted(items, key=lambda x: x["datetime"]):
        if not (START <= it["datetime"][:10] <= END) or (it["props"].get("eo:cloud_cover") or 0) >= 100:
            continue
        wbs = [wb for wb in PILOT if holds(it, polys[wb])]
        if wbs:
            todo.append(it | {"_wbs": wbs})
    net = Capped(out / "ledger.jsonl", max_requests=3000, max_bytes=60 * 1024**2)
    tok = Token(net)
    hdr = Headers(net, tok.sign)
    utm = {}

    def one(it, done):
        e = epsg_of(it["props"])
        if e not in utm:
            utm[e] = utm_outlines(e)
        t = it["props"]["proj:transform"]
        rows = []
        for wb in it["_wbs"]:
            if (it["id"], wb) in done:
                continue
            o = utm[e][wb].buffer(-LS_SHRINK_M)
            win = window(t, o.bounds)
            ins = inside(o, t, win)
            qa = hdr.window(it["assets"]["qa_pixel"]["href"], win)
            pre = ls_judge(qa, None, ins)
            aer = hdr.window(it["assets"]["qa_aerosol"]["href"], win) if pre["qa_clear"] else None
            rows.append({"scene": it["id"], "wb_id": wb, "date": it["datetime"][:10],
                         "platform": it["props"].get("platform"), "cloud": it["props"].get("eo:cloud_cover"),
                         **ls_judge(qa, aer, ins)})
        return rows

    stop = run_items(todo, one, out / "landsat_reads.jsonl")
    print(json.dumps({"scenes": len(todo), "requests": net.requests, "MB": round(net.bytes / 1e6, 1), "stop": stop}))


def load(f: Path) -> list[dict]:
    return [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.exists() else []


def cmd_timeline(out: Path) -> None:
    s2 = best_per_day([r for r in load(out / "s2_reads.jsonl") if "error" not in r], "usable")
    ls = best_per_day([r for r in load(out / "landsat_reads.jsonl") if "error" not in r], "qa_clear")
    errors = {"s2": sum("error" in r for r in load(out / "s2_reads.jsonl")),
              "landsat": sum("error" in r for r in load(out / "landsat_reads.jsonl"))}
    res = {"period": [START, END], "errors": errors, "lakes": {}}
    months = sorted({d[:7] for _, d in list(s2) + list(ls)})
    for wb, name in PILOT.items():
        s2_seen = {d for (w, d) in s2 if w == wb}
        s2_ok = {d for (w, d), r in s2.items() if w == wb and r["usable"]}
        ls_seen = {d for (w, d) in ls if w == wb}
        ls_qa = {d for (w, d), r in ls.items() if w == wb and r["qa_clear"]}
        ls_col = {d for (w, d), r in ls.items() if w == wb and r.get("colour_usable")}
        adds = landsat_adds(s2_ok, ls_col)
        adds_qa = landsat_adds(s2_ok, ls_qa)
        aer = [r for (w, d), r in ls.items() if w == wb and r["qa_clear"]]
        res["lakes"][name] = {
            "s2_days_read": len(s2_seen), "s2_days_usable": len(s2_ok),
            "landsat_days_read": len(ls_seen), "landsat_days_qa_clear": len(ls_qa),
            "landsat_days_colour_usable": len(ls_col),
            "landsat_colour_days_added": sorted(adds), "landsat_qa_clear_days_added": sorted(adds_qa),
            "landsat_qa_clear_aerosol": [{"date": r["date"], "not_high": r.get("aer_not_high_share"),
                                          "valid": r.get("aer_valid_share"), "interp": r.get("aer_interp_share")}
                                         for r in sorted(aer, key=lambda r: r["date"])],
            "s2_usable_by_month": {m: sum(d.startswith(m) for d in s2_ok) for m in months},
            "longest_gap_days_s2": longest_gap(s2_ok, START, END),
            "longest_gap_days_s2_or_landsat": longest_gap(s2_ok | ls_col, START, END),
        }
    (out / "timeline.json").write_text(json.dumps(res, indent=1) + "\n")
    rows = [{"wb_id": w, "date": d, "source": "sentinel-2", "usable": r["usable"], "clear_share": r["clear_share"],
             "scene": r["scene"]} for (w, d), r in sorted(s2.items())]
    rows += [{"wb_id": w, "date": d, "source": "landsat", "usable": r.get("colour_usable", False),
              "qa_clear": r["qa_clear"], "scene": r["scene"]} for (w, d), r in sorted(ls.items())]
    (out / "timeline_days.json").write_text(json.dumps(rows) + "\n")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if not isinstance(vv, (list, dict))}
                      | {"added": v["landsat_colour_days_added"], "added_qa": v["landsat_qa_clear_days_added"]}
                      for k, v in res["lakes"].items()}, indent=1))


def longest_gap(days: set[str], start: str, end: str) -> int:
    ds = sorted({date.fromisoformat(start) - timedelta(days=1), *map(date.fromisoformat, days),
                 date.fromisoformat(end) + timedelta(days=1)})
    return max((b - a).days - 1 for a, b in zip(ds, ds[1:]))


def main(argv: list[str]) -> None:
    a = argparse.ArgumentParser()
    a.add_argument("stage", choices=["s2", "landsat", "timeline"])
    a.add_argument("--out", type=Path, required=True)
    ns = a.parse_args(argv)
    {"s2": cmd_s2, "landsat": cmd_landsat, "timeline": cmd_timeline}[ns.stage](ns.out)


if __name__ == "__main__":
    main(sys.argv[1:])
