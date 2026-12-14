"""Count the winter E. coli rows that scripts/winter_samples/fetch.py saved, without reading a single result
(docs/WINTER-SAMPLES-INVENTORY-2026-12.md). Offline:

    python scripts/winter_samples/count.py <fetch out dir> <out json>

Every column is read except `result` (pandas `usecols`), so the values stay sealed for a later frozen read. Rows are
kept as river_unseen kept them: material a lake, pond or reservoir (types FA, FL) or sea water (CA), and a routine or
investigation purpose (MS, MP, MU, MN, PI, PN; incident and reactive samples left out). Each point is placed against
the listed places of its kind (spots.csv, spots-osm.csv, spots-scotland.csv), by straight-line distance."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Transformer

REPO = Path(__file__).resolve().parents[2]
COLUMNS = ["id", "samplingPoint.notation", "samplingPoint.prefLabel", "samplingPoint.easting", "samplingPoint.northing",
           "samplingPoint.region", "samplingPoint.samplingPointType", "phenomenonTime", "samplingPurpose",
           "sampleMaterialType"]   # never "result"
MATERIAL = {"FA": "POND / LAKE / RESERVOIR WATER", "FL": "POND / LAKE / RESERVOIR WATER", "CA": "SEA WATER"}
PURPOSES = {   # river_unseen/stage.py's KEPT_PURPOSES
    "ENVIRONMENTAL MONITORING STATUTORY (EU DIRECTIVES)": "MS",
    "ENVIRONMENTAL MONITORING (GQA & RE ONLY)": "MP",
    "MONITORING (UK GOVT POLICY - NOT GQA OR RE)": "MU",
    "MONITORING (NATIONAL AGENCY POLICY)": "MN",
    "PLANNED INVESTIGATION (LOCAL MONITORING)": "PI",
    "PLANNED INVESTIGATION (NATIONAL AGENCY POLICY)": "PN",
}
PLACE_KIND = {"FA": "lake", "FL": "lake", "CA": None}   # beaches are not listed places: each has a bathing water page
NEAR_M = 2000          # a point this close to a listed place is counted as at it
WINTERS_COUNTED = range(2012, 2028)   # fetch.py's WINTERS: 2027 is the winter now running
ENOUGH = (10, 15)      # rows a point needs over the winters counted to be scored on its own (the river reads used 15)


def load(raw: Path) -> pd.DataFrame:
    frames = []
    for f in sorted(raw.glob("ecoli_*_w*_s*.csv")):
        if f.stat().st_size == 0:
            continue
        d = pd.read_csv(f, dtype=str, usecols=lambda c: c in COLUMNS)
        d["type"], d["winter"] = f.name.split("_")[1], int(f.name.split("_")[2][1:])
        frames.append(d)
    d = pd.concat(frames, ignore_index=True).drop_duplicates("id")
    d["purpose"] = d["samplingPurpose"].str.replace(r"\s+", " ", regex=True).str.strip().str.upper()
    d["purpose_code"] = d["purpose"].map(PURPOSES)
    d["month"] = d["phenomenonTime"].str.slice(5, 7).astype(int)
    return d


def pairs(d: pd.DataFrame, col: str) -> dict:
    """Row counts by point type and one other column, keyed "type | value"."""
    return {f"{k} | {v}": int(n) for (k, v), n in d.groupby(["type", col]).size().items()}


def places() -> pd.DataFrame:
    frames = [pd.read_csv(REPO / f, dtype={"lat": float, "lon": float}) for f in ("spots.csv", "spots-osm.csv", "spots-scotland.csv")
              if (REPO / f).exists()]
    p = pd.concat(frames, ignore_index=True)[["id", "name", "lat", "lon", "kind"]]
    to_bng = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
    p["e"], p["n"] = to_bng.transform(p["lon"].to_numpy(), p["lat"].to_numpy())
    return p


def nearest(points: pd.DataFrame, listed: pd.DataFrame) -> pd.DataFrame:
    if listed.empty:
        return points.assign(place=None, place_m=np.nan)
    e, n = points["e"].to_numpy()[:, None], points["n"].to_numpy()[:, None]
    d = np.hypot(e - listed["e"].to_numpy()[None, :], n - listed["n"].to_numpy()[None, :])
    i = d.argmin(axis=1)
    return points.assign(place=listed["name"].to_numpy()[i], place_m=d[np.arange(len(points)), i].round())


def main(out_dir: Path, out_json: Path) -> None:
    d = load(out_dir / "raw")
    audit = {"rows_fetched": int(len(d)), "by_type_material": pairs(d, "sampleMaterialType")}
    audit["by_type_purpose"] = pairs(d, "purpose")
    d = d[(d["sampleMaterialType"] == d["type"].map(MATERIAL)) & d["purpose_code"].notna()].copy()
    d = d[d["month"].isin([10, 11, 12, 1, 2, 3, 4])]
    audit["rows_kept"] = int(len(d))
    pl = places()
    report = {"written_by": "scripts/winter_samples/count.py", "results_read": False, "audit": audit, "types": {}}
    for kind, g in d.groupby("type"):
        pts = g.groupby("samplingPoint.notation").agg(
            label=("samplingPoint.prefLabel", "first"), region=("samplingPoint.region", "first"),
            e=("samplingPoint.easting", lambda s: float(s.iloc[0])), n=("samplingPoint.northing", lambda s: float(s.iloc[0])),
            rows=("id", "size"), winters=("winter", "nunique"), first=("phenomenonTime", "min"), last=("phenomenonTime", "max"))
        pts = nearest(pts, pl[pl["kind"] == PLACE_KIND[kind]] if PLACE_KIND[kind] else pl.iloc[:0])
        at_place = pts["place_m"] <= NEAR_M
        t = {"rows": int(len(g)), "points": int(len(pts)),
             "rows_by_winter": {int(k): int(v) for k, v in g.groupby("winter").size().items()},
             "rows_by_month": {int(k): int(v) for k, v in g.groupby("month").size().items()},
             "rows_by_purpose": {str(k): int(v) for k, v in g.groupby("purpose_code").size().items()},
             "rows_by_region": {str(k): int(v) for k, v in g.groupby("samplingPoint.region").size().items()}}
        for k in ENOUGH:
            big = pts["rows"] >= k
            t[f"points_with_{k}_or_more"] = int(big.sum())
            t[f"rows_at_points_with_{k}_or_more"] = int(pts.loc[big, "rows"].sum())
        bw = pts["label"].str.extract(r"\((\d{5})\)\s*$", expand=False)
        t["points_naming_a_bathing_water"] = int(bw.notna().sum())
        t["rows_at_points_naming_a_bathing_water"] = int(pts.loc[bw.notna(), "rows"].sum())
        t["rows_by_winter_at_points_naming_a_bathing_water"] = {
            int(k): int(v) for k, v in g[g["samplingPoint.notation"].isin(pts.index[bw.notna()])].groupby("winter").size().items()}
        t[f"points_within_{NEAR_M}_m_of_a_listed_place"] = int(at_place.sum())
        t[f"rows_within_{NEAR_M}_m_of_a_listed_place"] = int(pts.loc[at_place, "rows"].sum())
        t["listed_places_with_a_point_within"] = sorted(pts.loc[at_place, "place"].unique().tolist())
        now = g[g["winter"] == max(WINTERS_COUNTED)]
        t["this_winter"] = {"winter": max(WINTERS_COUNTED), "rows": int(len(now)), "points": int(now["samplingPoint.notation"].nunique()),
                            "first": now["phenomenonTime"].min()[:10] if len(now) else None,
                            "last": now["phenomenonTime"].max()[:10] if len(now) else None,
                            "labels": sorted(now["samplingPoint.prefLabel"].str.replace(r"\s+", " ", regex=True).unique().tolist())}
        top = pts.sort_values("rows", ascending=False).head(25).reset_index()
        t["top_points"] = [{"point": r["samplingPoint.notation"], "label": r["label"], "region": r["region"], "rows": int(r["rows"]),
                            "winters": int(r["winters"]), "first": r["first"][:10], "last": r["last"][:10],
                            "nearest_listed_place": r["place"], "metres": None if pd.isna(r["place_m"]) else int(r["place_m"])}
                           for _, r in top.iterrows()]
        report["types"][kind] = t
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    for kind, t in report["types"].items():
        print(kind, t["rows"], "rows at", t["points"], "points;", t["points_with_15_or_more"], "points with 15 or more")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
