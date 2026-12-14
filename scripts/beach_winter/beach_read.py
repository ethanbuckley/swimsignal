"""The read of docs/BEACH-WINTER-STATEMENT-2026-12.md: a rain word ("more / less rain than usual here") against past
winter E. coli samples at English beaches. Offline: ERA5-Land cells already on disk, no request.

    PYTHONPATH=src python scripts/beach_winter/beach_read.py counts <sealed raw dir>
    PYTHONPATH=src python scripts/beach_winter/beach_read.py cutpoints <ERA5-Land cell dir>
    PYTHONPATH=src python scripts/beach_winter/beach_read.py read <sealed raw dir> <ERA5-Land cell dir>

`counts` and `cutpoints` read no result. `read` refuses unless the statement and this script are committed and no
read is logged; it reads results for the chosen rows' ids only, writes docs/beach-winter/result.json and appends one
line to docs/beach-winter/reads.jsonl whatever it shows."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "winter_samples"))
sys.path.insert(0, str(HERE.parent / "river_unseen"))
sys.path.insert(0, str(HERE.parent / "river_winter"))
import build_rows as br  # noqa: E402
import count as wc  # noqa: E402
import read as rd  # noqa: E402
import winter_read as wr  # noqa: E402

STATEMENT = REPO / "docs" / "BEACH-WINTER-STATEMENT-2026-12.md"
OUT = REPO / "docs" / "beach-winter"
CUTS = OUT / "cutpoints.json"   # frozen before any result was read
TZ = "Europe/London"
POINTS = ("NE-43500297", "SW-70510107", "SW-81814942", "SW-70114448", "SW-81210345", "SW-81414820", "SW-73015038",
          "SW-82710102", "SW-H1314870", "SW-82514993")
LAST_WINTER, CUT_FROM, CUT_TO = 2026, "2012-02-01", "2026-04-30"
MIN_ROWS, DRAWS, SEED, BAR, MIN_GAP_MM = 15, 2000, 20261214, 0.15, 1.0
MIN_BEACHES, MIN_BEACHES_MONTH_REMOVED, MIN_READ_ROWS = 7, 6, 180
WINTER_MONTHS = (10, 11, 12, 1, 2, 3, 4)
MONTH_GROUPS = {"oct_nov": (10, 11), "dec_feb": (12, 1, 2), "mar_apr": (3, 4)}


def rows_without_results(raw: Path) -> pd.DataFrame:
    """The statement's rows, one per point per day (the earliest sample), from every column except the result."""
    d = wc.load(raw)
    assert "result" not in d.columns
    d = d[(d["type"] == "CA") & (d["sampleMaterialType"] == wc.MATERIAL["CA"]) & d["purpose_code"].notna()
          & d["month"].isin(WINTER_MONTHS) & (d["winter"] <= LAST_WINTER)].copy()
    d["day"] = d["phenomenonTime"].str.slice(0, 10)
    d = d.sort_values("phenomenonTime").drop_duplicates(["samplingPoint.notation", "day"], keep="first")
    return d[d["samplingPoint.notation"].isin(POINTS)].copy()


def cell_of(d: pd.DataFrame) -> pd.DataFrame:
    from pyproj import Transformer

    from dipcast.ingest.rainfall import grid_cell
    t = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
    lon, lat = t.transform(d["samplingPoint.easting"].astype(float).to_numpy(), d["samplingPoint.northing"].astype(float).to_numpy())
    cl, cn = grid_cell(lat, lon)
    return d.assign(cell_lat=cl, cell_lon=cn)


def hourly(era5: Path, cell: tuple[float, float]) -> pd.Series:
    from dipcast.ingest.rainfall import cell_key
    files = sorted(era5.glob(f"archive_{cell_key(*cell)}_*.parquet"))
    h = pd.concat(pd.read_parquet(f) for f in files)
    return h.assign(time=pd.to_datetime(h["time"], utc=True).dt.tz_convert(TZ)).set_index("time")["precip_mm"].sort_index()


def cutpoints(era5: Path, cells: list[tuple[float, float]]) -> dict:
    """Thirds of each cell's 48-hour rain to 12:00 local on October to April days, CUT_FROM to CUT_TO. Rain only."""
    from dipcast.model.ecoli import rain_windows
    out = {}
    for c in cells:
        h = hourly(era5, c)
        days = pd.date_range(CUT_FROM, CUT_TO, freq="D", tz=TZ)
        days = days[days.month.isin(WINTER_MONTHS)]
        r48, _ = rain_windows(h, pd.DatetimeIndex([d + pd.Timedelta(hours=12) for d in days]))
        r = np.asarray(r48, dtype=float)
        r = r[np.isfinite(r)]
        lo, hi = (float(round(x, 1)) for x in np.quantile(r, [1 / 3, 2 / 3]))
        out[f"{c[0]:.3f}_{c[1]:.3f}"] = {"days": int(len(r)), "lower": lo, "upper": hi, "word": bool(hi - lo >= MIN_GAP_MM)}
    return out


def word(rain: float, cut: dict) -> float:
    if not np.isfinite(rain) or not cut["word"]:
        return np.nan
    r = round(rain, 1)
    return -1.0 if r < cut["lower"] else 1.0 if r > cut["upper"] else 0.0


def with_results(raw: Path, d: pd.DataFrame) -> pd.DataFrame:
    """`d` with the result, read for its ids only."""
    ids = set(d["id"])
    frames = []
    for f in sorted(raw.glob("ecoli_CA_w*_s*.csv")):
        if f.stat().st_size:
            r = pd.read_csv(f, dtype=str, usecols=["id", "result"])
            frames.append(r[r["id"].isin(ids)])
    res = pd.concat(frames).drop_duplicates("id")
    assert len(res) == len(d)
    return d.merge(res, on="id", validate="one_to_one")


def build(raw: Path, era5: Path) -> tuple[pd.DataFrame, dict, dict]:
    from dipcast.model.ecoli import rain_windows
    d = cell_of(rows_without_results(raw))
    cells = sorted({(float(a), float(b)) for a, b in zip(d["cell_lat"], d["cell_lon"], strict=True)})
    cuts = cutpoints(era5, cells)
    d = with_results(raw, d)
    parsed = d["result"].map(br.parse_result)
    d["ecoli"], d["ecoli_qual"] = [p[0] for p in parsed], [p[1] for p in parsed]
    d["sample_time"] = pd.to_datetime(d["phenomenonTime"].str.slice(0, 19)).dt.tz_localize(TZ, ambiguous="NaT", nonexistent="NaT")
    audit = {"rows": int(len(d)), "unparsed": int(d["ecoli"].isna().sum()), "time_not_placeable": int(d["sample_time"].isna().sum())}
    d = d.dropna(subset=["ecoli", "sample_time"]).copy()
    r48 = np.full(len(d), np.nan)
    for (a, b), idx in d.groupby(["cell_lat", "cell_lon"]).groups.items():
        pos = d.index.get_indexer(idx)
        r48[pos] = np.asarray(rain_windows(hourly(era5, (a, b)), pd.DatetimeIndex(d.loc[idx, "sample_time"]))[0], dtype=float)
    d["rain"] = r48
    audit["no_rain_window"] = int(np.isnan(r48).sum())
    d = d[np.isfinite(d["rain"])].copy()
    d["word"] = [word(r, cuts[f"{a:.3f}_{b:.3f}"]) for r, a, b in zip(d["rain"], d["cell_lat"], d["cell_lon"], strict=True)]
    audit["no_word"] = int(d["word"].isna().sum())
    d = d[d["word"].notna()].copy()
    d["bw_id"] = d["samplingPoint.notation"]
    d["system"], d["season"] = d["bw_id"], d["winter"]          # for winter_read.month_removed's columns
    d["log_ecoli"] = np.log10(d["ecoli"].clip(lower=1))
    audit["rows_scored"] = int(len(d))
    return d.reset_index(drop=True), audit, cuts


def draws(d: pd.DataFrame, fn) -> np.ndarray:
    """`fn` on DRAWS resamples of whole beaches with replacement; a beach drawn twice counts as two."""
    rng = np.random.default_rng(SEED)
    blocks = [g for _, g in d.groupby("bw_id")]
    out = []
    for _ in range(DRAWS):
        pick = rng.integers(0, len(blocks), len(blocks))
        out.append(fn(pd.concat([blocks[b].assign(_p=blocks[b]["bw_id"] + f"#{i}") for i, b in enumerate(pick)]), "_p"))
    return np.asarray(out, dtype=float)


def interval(d: pd.DataFrame, fn) -> dict:
    v = draws(d, fn)
    return {"value": round(float(fn(d, "bw_id")), 4), "ci95": [round(float(x), 4) for x in np.nanpercentile(v, [2.5, 97.5])]}


def raw_rho(col):
    return lambda x, p: rd.rho_points(x, col, p)


def month_rho(col):
    return lambda x, p: wr.rho_month_removed(x, col, p)


def n_beaches(d: pd.DataFrame) -> int:
    return int(sum(1 for _, g in d.groupby("bw_id") if len(g) >= MIN_ROWS and g["word"].nunique() > 1 and g["log_ecoli"].nunique() > 1))


def level(d: pd.DataFrame) -> dict:
    return {str(int(w)): {"rows": int(len(g)), "share_over_500": round(float((g["ecoli"] > 500).mean()), 4),
                          "share_over_1000": round(float((g["ecoli"] > 1000).mean()), 4), "median": float(g["ecoli"].median())}
            for w, g in d.groupby("word")}


def score(d: pd.DataFrame) -> dict:
    m = wr.month_removed(d, "word", "bw_id")
    res = {"rows": int(len(d)), "beaches_scored": n_beaches(d), "winters": sorted(int(w) for w in d["winter"].unique()),
           "beaches_scored_month_removed": int(sum(1 for _, g in m.groupby("bw_id") if len(g) >= MIN_ROWS and g["x"].nunique() > 1
                                                   and g["log_ecoli"].nunique() > 1))}
    if (res["beaches_scored"] < MIN_BEACHES or res["beaches_scored_month_removed"] < MIN_BEACHES_MONTH_REMOVED
            or res["rows"] < MIN_READ_ROWS):
        return {**res, "outcome": "not run"}
    c1, c2 = interval(d, raw_rho("word")), interval(d, month_rho("word"))
    res.update({"condition_1_raw": c1, "condition_1_pass": bool(c1["ci95"][0] > BAR),
                "condition_2_month_removed": c2, "condition_2_pass": bool(c2["ci95"][0] > BAR)})
    res["outcome"] = ("both pass" if res["condition_1_pass"] and res["condition_2_pass"] else
                      "order is the calendar: raw passes, month-removed fails" if res["condition_1_pass"] else "order fails")
    rep = {"rain_number": {"raw": interval(d, raw_rho("rain")), "month_removed": interval(d, month_rho("rain"))},
           "word_minus_number_month_removed": interval(d, lambda x, p: wr.rho_month_removed(x, "word", p) - wr.rho_month_removed(x, "rain", p)),
           "level_by_word": level(d),
           "each_beach": {b: {"rows": int(len(g)), "rho_word": round(float(rd.rho_points(g, "word", "bw_id")), 4),
                              "share_by_word": {str(int(w)): round(float((g["word"] == w).mean()), 3) for w in (-1, 0, 1)}}
                          for b, g in d.groupby("bw_id")},
           "without_cullercoats": {"raw": round(rd.rho_points(d[d["bw_id"] != "NE-43500297"], "word"), 4),
                                   "month_removed": round(wr.rho_month_removed(d[d["bw_id"] != "NE-43500297"], "word"), 4)}}
    subsets = {f"purpose_{'PI' if p == 'PI' else 'other'}": g for p, g in d.groupby(d["purpose_code"].where(d["purpose_code"] == "PI", "other"))}
    subsets.update({k: d[d["month"].isin(m)] for k, m in MONTH_GROUPS.items()})
    subsets.update({f"region_{r}": g for r, g in d.groupby("samplingPoint.region")})
    rep["subsets"] = {k: {"rows": int(len(g)), "beaches_15_or_more": n_beaches(g),
                          "raw": round(float(rd.rho_points(g, "word")), 4)} for k, g in subsets.items() if len(g)}
    res["reported"] = rep
    return res


def check_scratch() -> None:
    """AGENTS.md: build code is imported only with DIPCAST_ROOT, DIPCAST_STATE and DIPCAST_CACHE outside the checkouts."""
    import os
    main = REPO.parents[2] if REPO.parent.name == "worktrees" else REPO
    for k in ("DIPCAST_ROOT", "DIPCAST_STATE", "DIPCAST_CACHE"):
        v = os.environ.get(k)
        if not v or Path(v).resolve().is_relative_to(main.resolve()):
            raise SystemExit(f"{k} must point to a scratch folder outside the repository")


def check_committed() -> None:
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", str(STATEMENT.relative_to(REPO)),
                            str(CUTS.relative_to(REPO)), "scripts/beach_winter", "scripts/winter_samples", "scripts/river_unseen", "scripts/river_winter"],
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit("the statement or the scripts have uncommitted changes: commit them first")


def main(argv: list[str]) -> None:
    if argv[0] == "counts":
        d = rows_without_results(Path(argv[1]))
        c = d.groupby("samplingPoint.notation").size()
        print(json.dumps({"rows": int(len(d)), "points": {k: int(v) for k, v in c.items()}}, indent=1))
        return
    if argv[0] == "cutpoints":
        d = cell_of(rows_without_results(Path(argv[1])))
        cells = sorted({(float(a), float(b)) for a, b in zip(d["cell_lat"], d["cell_lon"], strict=True)})
        print(json.dumps(cutpoints(Path(argv[2]), cells), indent=1))
        return
    assert argv[0] == "read", argv[0]
    check_scratch()
    check_committed()
    log = OUT / "reads.jsonl"
    if log.exists() and log.read_text().strip():
        raise SystemExit("a read is already logged: the statement allows one")
    d, audit, cuts = build(Path(argv[1]), Path(argv[2]))
    if cuts != json.loads(CUTS.read_text()):
        raise SystemExit("the cut-points made now differ from the file frozen before the read")
    res = {"audit": audit, "cutpoints": cuts, **score(d)}
    commit = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    rows_sha = hashlib.sha256(pd.util.hash_pandas_object(d[["id", "rain", "word", "log_ecoli"]], index=False).to_numpy().tobytes()).hexdigest()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps({"read_at": stamp, "commit": commit, "rows_sha256": rows_sha, **res}, indent=1) + "\n")
    with log.open("a") as f:
        f.write(json.dumps({"read_at": stamp, "commit": commit, "outcome": res["outcome"], "rows": res["rows"],
                            "condition_1_raw": res.get("condition_1_raw"), "condition_2_month_removed": res.get("condition_2_month_removed"),
                            "rows_sha256": rows_sha}) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
