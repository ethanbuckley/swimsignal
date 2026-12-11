"""WATER-TEMP-SUMMER C1 at swim spots: settle the two open identity cases, write the spot offsets file the build reads,
and check that the frozen offsets reproduce #916's held-out result. Record: docs/WATER-TEMP-SUMMER-2026-12.md, section
"C1 at the spots that are an EA point". Offline: no request is sent. Reads the cached EA pages, the OS Open Rivers
network pickle and the model test's private tables, all read only and hashed before and after.

    python scripts/water_temp_c1_spots.py settle     # Featherstone and Chilbolton: cached EA pages and the river network
    python scripts/water_temp_c1_spots.py export     # data/processed/water_temp_c1_spots.v1.json from the frozen offsets
    python scripts/water_temp_c1_spots.py reproduce  # #916's held-out RMSE from the frozen file, and Ilkley's July rows

Set scratch DIPCAST_ROOT and DIPCAST_STATE before running. Output: docs/WATER-TEMP-SUMMER-2026-12-c1.json.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (REPO / "src", HERE, HERE / "water_temperature_model_eval", HERE / "coastal_c1"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import water_temp_summer_offsets as so  # noqa: E402

wd = so.wd
EA_FOLDERS = (wd.PRIVATE / "ea", wd.PRIVATE / "ea-2026")
NETWORK = Path.home() / "Documents" / "GitHub" / "dipcast" / "data" / "processed" / "river_network.pkl"   # read only
OUT = REPO / "docs" / "WATER-TEMP-SUMMER-2026-12-c1.json"
SPOTS_FILE = REPO / "data" / "processed" / "water_temp_c1_spots.v1.json"
OFFSETS_SHA = "464e6fd66e7659397d0bd2ee8d1626b29d2c1d3adce62ab66dc0a0cacd74c146"   # as frozen by #916

# The river spots that are the EA sampling point itself. #920 settled the first five; `settle` below the last two.
# Dartington is out: its point is a catch-all with a grid reference rounded to 100 m.
MATCHED = {
    "bw-uke4100-08901": ("NE-49705000", "Same point: the bathing water's own sampling point (#920)"),
    "bw-ukd4308-46501": ("NW-88003439", "Same point: the bathing water's own sampling point (#920)"),
    "eden-armathwaite": ("NW-88006301", "Same place by name and position (#920); not sampled since 2017"),
    "barle-tarr-steps": ("SW-70581085", "Same place by name and position (#920)"),
    "fowey-respryn": ("SW-81520205", "Same place by name and position (#920)"),
    "south-tyne-featherstone": ("NE-43200307", "Same place: 33 m apart on one OS Open Rivers link of the South Tyne, "
                                               "nothing joins between; the point is the gauging station and the spot's "
                                               "record names a weir about 40 m from the pin"),
    "osm-test-chilbolton": ("SO-G0003926", "Same place: 26 m apart on one OS Open Rivers link of the Test, nothing "
                                           "joins between, the other mapped channel 88 m or more away; not sampled "
                                           "since 2015"),
}
NOT_MATCHED = {"osm-dart-dartington": ("SW-70729999", "A catch-all pollution and investigation point whose grid reference "
                                                      "is rounded to 100 m (#920)")}
SETTLE = {"south-tyne-featherstone": "NE-43200307", "osm-test-chilbolton": "SO-G0003926"}
ILKLEY = ("bw-uke4100-08901", "NE-49705000")


def sha256(path: Path) -> str:
    return wd.sha256(path)


def folder_hash(folder: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(Path(folder).glob("fresh_*.csv")):
        h.update(f.name.encode())
        h.update(sha256(f).encode())
    return h.hexdigest()


def spots_table() -> pd.DataFrame:
    s = pd.concat([pd.read_csv(REPO / f) for f in ("spots.csv", "spots-osm.csv")], ignore_index=True)
    return s[s["kind"] == "river"].drop_duplicates("id").set_index("id")


def bng(lon: float, lat: float) -> tuple[float, float]:
    from dipcast.network.rivers import lonlat_to_bng
    return lonlat_to_bng(lon, lat)


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def same_day_pairs(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    """Readings at two points on the same London day: count and the differences (b minus a), °C."""
    j = a.merge(b, on="day", suffixes=("_a", "_b"))
    d = (j["temp_b"] - j["temp_a"]).to_numpy(float)
    if not len(d):
        return {"days": 0}
    return {"days": int(len(d)), "mean_diff": float(d.mean()), "max_abs_diff": float(np.abs(d).max()),
            "minutes_apart_median": float((j["at_b"] - j["at_a"]).abs().dt.total_seconds().median() / 60)}


def rounded_grid(e: float, n: float) -> bool:
    return e % 100 == 0 and n % 100 == 0


def spot_offsets(offsets: dict[str, float], matched: dict = MATCHED) -> dict:
    """The build's file body: each matched spot's EA point and that point's frozen offset, unchanged."""
    return {s: {"point": p, "offset_c": offsets[p], "why": why} for s, (p, why) in sorted(matched.items())}


# ------------------------------------------------------------------ inputs
def ea_rows(points: set[str]) -> pd.DataFrame:
    frames = []
    for folder in EA_FOLDERS:
        for f in sorted(glob.glob(str(folder / "fresh_*.csv"))):
            d = pd.read_csv(f, dtype=str)
            frames.append(d[d["samplingPoint.notation"].isin(points)])
    d = pd.concat(frames).drop_duplicates("id")
    d["at"] = pd.to_datetime(d["phenomenonTime"])
    d["temp"] = pd.to_numeric(d["result"], errors="coerce")
    d["day"] = d["at"].dt.date
    return d


def all_points() -> pd.DataFrame:
    """Every point in the cached pages, one row each, with its grid reference."""
    cols = ["samplingPoint.notation", "samplingPoint.prefLabel", "samplingPoint.easting", "samplingPoint.northing",
            "samplingPoint.samplingPointStatus"]
    frames = []
    for folder in EA_FOLDERS:
        for f in sorted(glob.glob(str(folder / "fresh_*.csv"))):
            frames.append(pd.read_csv(f, dtype=str, usecols=cols).drop_duplicates("samplingPoint.notation"))
    d = pd.concat(frames).drop_duplicates("samplingPoint.notation")
    d["e"] = d["samplingPoint.easting"].astype(float)
    d["n"] = d["samplingPoint.northing"].astype(float)
    return d


def input_hashes() -> dict:
    return {"ea": folder_hash(EA_FOLDERS[0]), "ea-2026": folder_hash(EA_FOLDERS[1]), "network": sha256(NETWORK),
            "offsets": sha256(so.OFFSETS), "spots.csv": sha256(REPO / "spots.csv"), "spots-osm.csv": sha256(REPO / "spots-osm.csv")}


# ------------------------------------------------------------------ stages
def network_check(links, x: float, y: float, px: float, py: float) -> dict:
    """Where the pin (x, y) and the EA point (px, py) meet OS Open Rivers: nearest link for each, how far along it,
    what joins at its two ends, and other links within 150 m of the pin."""
    from shapely.geometry import Point

    def near(qx, qy, r=300.0):
        q = Point(qx, qy)
        c = links.iloc[links.sindex.query(q.buffer(r), predicate="intersects")].copy()
        c["dist_m"] = c.geometry.distance(q)
        return c.sort_values("dist_m")

    a, b = near(x, y), near(px, py)
    la, lb = a.iloc[0], b.iloc[0]
    out = {"pin_link": {"id": la["id"], "name": la["watercourse_name"], "form": la["form"], "dist_m": round(float(la["dist_m"]), 1)},
           "point_link": {"id": lb["id"], "name": lb["watercourse_name"], "form": lb["form"], "dist_m": round(float(lb["dist_m"]), 1)},
           "same_link": bool(la["id"] == lb["id"])}
    if out["same_link"]:
        g = la.geometry
        fa, fb = g.project(Point(x, y)), g.project(Point(px, py))
        out["along_link_m"] = {"pin": round(float(fa), 1), "point": round(float(fb), 1), "link_length": round(float(g.length), 1),
                               "apart": round(abs(float(fb - fa)), 1)}
        ends = {}
        for end, node in (("upstream_end", la["start_node"]), ("downstream_end", la["end_node"])):
            other = links[((links["start_node"] == node) | (links["end_node"] == node)) & (links["id"] != la["id"])]
            ends[end] = {"from_pin_m": round(float(fa if end == "upstream_end" else g.length - fa), 1),
                         "links": [{"name": None if pd.isna(o["watercourse_name"]) else o["watercourse_name"], "form": o["form"],
                                    "flows": "in" if o["end_node"] == node else "out"} for _, o in other.iterrows()]}
        out["ends"] = ends
    others = a[(a["dist_m"] <= 150) & (a["id"] != la["id"])]
    out["other_links_within_150_m_of_pin"] = [{"name": None if pd.isna(o["watercourse_name"]) else o["watercourse_name"],
                                               "form": o["form"], "dist_m": round(float(o["dist_m"]), 1)} for _, o in others.iterrows()]
    return out


def cmd_settle() -> dict:
    before = input_hashes()
    spots = spots_table()
    with open(NETWORK, "rb") as f:
        links = pickle.load(f)["links"]   # OS links as drawn (RiverNetwork.oriented), no repairs: local geometry only
    pts = all_points()
    res = {}
    for spot, pid in SETTLE.items():
        s = spots.loc[spot]
        x, y = bng(float(s["lon"]), float(s["lat"]))
        d = ea_rows({pid})
        p = d.iloc[0]
        px, py = float(p["samplingPoint.easting"]), float(p["samplingPoint.northing"])
        grids = sorted({(r["samplingPoint.easting"], r["samplingPoint.northing"]) for _, r in d.iterrows()})
        dist = np.hypot(pts["e"] - x, pts["n"] - y)
        near = pts[dist <= 1000].assign(m=dist[dist <= 1000].round()).sort_values("m")
        r = {"spot": {"id": spot, "name": s["name"], "river": s["river"], "source": s["source"], "lat": float(s["lat"]),
                      "lon": float(s["lon"]), "easting": round(x, 1), "northing": round(y, 1)},
             "point": {"id": pid, "label": sorted(set(d["samplingPoint.prefLabel"])), "type": sorted(set(d["samplingPoint.samplingPointType"])),
                       "status": sorted(set(d["samplingPoint.samplingPointStatus"])), "area": sorted(set(d["samplingPoint.area"])),
                       "sub_area": sorted(set(d["samplingPoint.subArea"])), "purposes": sorted(set(d["samplingPurpose"].dropna())),
                       "grid_refs": [list(map(int, g)) for g in grids], "grid_rounded_to_100_m": any(rounded_grid(float(e), float(n)) for e, n in grids),
                       "rows_cached": int(len(d)), "first": str(d["at"].min()), "last": str(d["at"].max()),
                       "rows_by_year": {int(k): int(v) for k, v in d["at"].dt.year.value_counts().sort_index().items()},
                       "hour_median": float(d["at"].dt.hour.median()), "metres_from_pin": round(float(np.hypot(px - x, py - y)), 1)},
             "ea_points_within_1_km": [{"id": q["samplingPoint.notation"], "label": q["samplingPoint.prefLabel"],
                                        "status": q["samplingPoint.samplingPointStatus"], "m": int(q["m"])} for _, q in near.iterrows()],
             "network": network_check(links, x, y, px, py)}
        res[spot] = r
    # Featherstone: a second point 340 m down the same river (2023-24). Readings on the same day, both points.
    a = ea_rows({"NE-43200307"})
    b = ea_rows({"NE-RSN0223"})
    res["south-tyne-featherstone"]["same_day_with_NE-RSN0223"] = same_day_pairs(a[["day", "temp", "at"]], b[["day", "temp", "at"]])
    assert input_hashes() == before, "an input changed"
    return {"settle": res, "inputs": before}


def cmd_export() -> dict:
    assert sha256(so.OFFSETS) == OFFSETS_SHA, "not the offsets #916 froze"
    offs = so.load_offsets()
    spots = spots_table()
    body = spot_offsets(offs)
    missing = [s for s in body if s not in spots.index]
    assert not missing, f"not river spots: {missing}"
    doc = {"what": "WATER-TEMP-SUMMER candidate C1 at the river spots that are an EA sampling point: today's river estimate, "
                   "May to September (route river_model), less the point's frozen offset. Off unless DIPCAST_WATER_TEMP_C1=1",
           "record": "docs/WATER-TEMP-SUMMER-2026-12.md",
           "offsets_file": "data/research/water_temp_point_offsets.v1.json", "offsets_sha256": OFFSETS_SHA,
           "rule": "estimate = round(max(0, live unrounded estimate - offset_c)); offset = sum(estimate - reading) / (n + k) "
                   "over the point's May-September 2000-22 rows, k = 1.39",
           "spots": body,
           "not_matched": {s: {"point": p, "why": why} for s, (p, why) in NOT_MATCHED.items()}}
    SPOTS_FILE.write_text(json.dumps(doc, indent=1) + "\n")
    return {"spots": len(body), "sha256": sha256(SPOTS_FILE)}


def stats(e) -> dict:
    e = np.asarray(e, float)
    return {"n": int(len(e)), "bias": round(float(e.mean()), 3), "rmse": round(float(math.sqrt((e * e).mean())), 3)}


def heldout() -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """#916's held-out rows (May-September 2023-25 rivers), the live model's estimate and C1's from the frozen file."""
    _, m = so.model()
    ho = pd.read_parquet(so.HELD_OUT)
    ho = ho[(ho["type"] == "river") & ho["year"].between(2023, 2025)].reset_index(drop=True)
    live = m.predict_rows(ho)
    return ho, live, so.apply_offsets(ho["point"], live, so.load_offsets())


def cmd_reproduce() -> dict:
    before = {"held_out": sha256(so.HELD_OUT), "offsets": sha256(so.OFFSETS)}
    ho, live, cand = heldout()
    t = ho["temp"].to_numpy(float)
    out = {"rows": int(len(ho)), "groups": int(ho["group"].nunique()), "live": stats(live - t), "c1": stats(cand - t)}
    doc = json.loads(SPOTS_FILE.read_text())
    per = {}
    for spot, s in doc["spots"].items():
        k = (ho["point"] == s["point"]).to_numpy()
        per[spot] = {"rows": int(k.sum())} | ({"live": stats(live[k] - t[k]), "c1": stats(cand[k] - t[k])} if k.any() else {})
    out["matched_points_held_out"] = per   # development detail: a handful of rows each
    k = ((ho["point"] == ILKLEY[1]) & (ho["date"].dt.month == 7)).to_numpy()
    out["ilkley_july"] = [{"date": str(d.date()), "a7": round(float(a7), 1), "live": round(float(lv), 2), "c1": round(float(c), 2),
                           "shown_live": int(round(max(0.0, lv))), "shown_c1": int(round(max(0.0, c))), "reading": float(r)}
                          for d, a7, lv, c, r in zip(ho.loc[k, "date"], ho.loc[k, "a7"], live[k], cand[k], t[k], strict=True)]
    assert {"held_out": sha256(so.HELD_OUT), "offsets": sha256(so.OFFSETS)} == before, "an input changed"
    out["inputs"] = before
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("settle", "export", "reproduce"))
    a = ap.parse_args(argv)
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    got = json.loads(OUT.read_text()) if OUT.exists() else {}
    r = {"settle": cmd_settle, "export": cmd_export, "reproduce": cmd_reproduce}[a.stage]()
    got[a.stage] = r.get(a.stage, r) if a.stage == "settle" else r
    if a.stage == "settle":
        got["settle_inputs"] = r["inputs"]
    OUT.write_text(json.dumps(got, indent=1, default=str) + "\n")
    print(json.dumps(got[a.stage], indent=1, default=str)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
