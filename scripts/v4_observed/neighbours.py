"""v4-transport, step N: do connected river points' days move together? (docs/V4-OBSERVED-SPILLS-2026-12.md,
"Connected points, stated before any outcome was joined").

    (the environment of features.py)
    python scripts/v4_observed/neighbours.py map <pairs.parquet>          # inputs only: who is upstream of whom
    python scripts/v4_observed/neighbours.py read <pairs.parquet> [draws]  # refuses until the plan is committed

`map` places every river point of the RIVER-UNSEEN rows (all now seen) on the network as the builds do, and lists
ordered pairs (A, B) where A is upstream of B within 60 km along the river, with the distance and a travel time at
production's fixed speed, and unconnected pairs (neither upstream of the other) within 20 km in a straight line.

`read` joins results. A point's day deviation is its log10 count minus the mean of its log10 counts on other days.
  H1 (hindsight): correlation of A's and B's same-day deviations, connected pairs minus unconnected pairs.
  H2 (earlier days): correlation of the earlier point's latest deviation 1 to 3 days before the later point's
      sample with that sample's deviation, upstream-earlier (A then B) minus downstream-earlier (B then A).
Correlations pool all pair-days (Pearson). Intervals: 2,000 resamples of (river cluster, season) blocks, where a
cluster is a connected group of points in the pair list, seed 20261115.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "src"))
OUT = REPO / "docs" / "v4-observed"
RECORD = REPO / "docs" / "V4-OBSERVED-SPILLS-2026-12.md"
FILES = {"fit points 2012-22": "river-unseen/heldout_rows_best_match.parquet",
         "fit points 2023-26": "river-unseen/dev_rows_2023_26_best_match.parquet",
         "v2-live half 2012-22": "river-unseen/unseen_set_heldout_best_match.parquet",
         "v2-live half 2023-26": "river-unseen/unseen_set_dev_best_match.parquet",
         "held-back half 2012-22": "river-unseen/unseen_set_heldback_2012_22_best_match.parquet",
         "held-back half 2023-26": "river-unseen/unseen_set_heldback_2023_26_best_match.parquet"}
CAP_KM = 60.0
NEAR_KM = 20.0
LAGS_D = (1, 3)
BANDS_H = ((0, 6), (6, 24), (24, 1e9))
SEED, DRAWS = 20261115, 2000
TZ = "Europe/London"


def points() -> pd.DataFrame:
    st = Path(os.environ["V4_PRIVATE"])
    p = pd.concat([pd.read_parquet(st / f, columns=["bw_id", "lat", "lon"]) for f in FILES.values()])
    return p.drop_duplicates("bw_id").reset_index(drop=True)


def map_pairs() -> pd.DataFrame:
    from dipcast import config
    from dipcast.model.transport import locate_pin
    from dipcast.network.rivers import RiverNetwork
    net = RiverNetwork.load()
    pts = points()
    pins = {r.bw_id: locate_pin(net, float(r.lon), float(r.lat), kind_hint="river") for r in pts.itertuples()}
    pins = {k: p for k, p in pins.items() if p.mode == "river" and p.snap is not None and p.trace_node is not None}
    cap = CAP_KM * 1000.0
    length = net.links["length"]
    rows = []
    for b, pb in pins.items():
        up = net.upstream_edges(pb.trace_node, cap)
        for a, pa in pins.items():
            if a == b:
                continue
            la, fa = pa.snap.link_id, pa.snap.frac
            if la == pb.snap.link_id:
                d = (pb.snap.frac - fa) * float(length.get(la, 0.0)) if fa < pb.snap.frac else None
            elif la in up:
                d = up[la] + (1 - fa) * float(length.get(la, 0.0)) + pb.trace_offset_m
            else:
                d = None
            if d is not None and d <= cap:
                rows.append({"a": a, "b": b, "kind": "connected", "river_km": d / 1000.0,
                             "travel_h": d / config.RIVER_VELOCITY_MS / 3600.0})
    con = pd.DataFrame(rows)
    linked = set(zip(con["a"], con["b"], strict=True)) | set(zip(con["b"], con["a"], strict=True))
    xy = pts.set_index("bw_id").loc[list(pins)]
    lat, lon = np.radians(xy["lat"].to_numpy()), np.radians(xy["lon"].to_numpy())
    ids = list(xy.index)
    near = []
    for i, a in enumerate(ids):
        dl = np.sin((lat - lat[i]) / 2) ** 2 + np.cos(lat[i]) * np.cos(lat) * np.sin((lon - lon[i]) / 2) ** 2
        km = 6371.0 * 2 * np.arcsin(np.sqrt(dl))
        for j in np.flatnonzero(km <= NEAR_KM):
            b = ids[j]
            if a < b and (a, b) not in linked:
                near.append({"a": a, "b": b, "kind": "unconnected", "river_km": np.nan, "travel_h": np.nan,
                             "line_km": float(km[j])})
    out = pd.concat([con, pd.DataFrame(near)], ignore_index=True)
    # Clusters: connected groups of points over every pair listed.
    parent = {p: p for p in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in zip(out["a"], out["b"], strict=True):
        parent[find(a)] = find(b)
    out["cluster"] = out["b"].map(lambda x: find(x))
    return out


def committed() -> str:
    for p in (Path(__file__), RECORD):
        rel = str(p.relative_to(REPO))
        if subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO, capture_output=True).returncode:
            raise SystemExit(f"{rel} is not committed: state the plan first")
        if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=REPO).returncode:
            raise SystemExit(f"{rel} differs from HEAD")
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()


def deviations() -> pd.DataFrame:
    """One value per point and local day (the mean log10 count that day), as its deviation from the point's mean on
    other days."""
    st = Path(os.environ["V4_PRIVATE"])
    s = pd.concat([pd.read_parquet(st / f, columns=["bw_id", "sample_time", "ecoli"]) for f in FILES.values()])
    s["day"] = pd.to_datetime(s["sample_time"], utc=True).dt.tz_convert(TZ).dt.tz_localize(None).dt.normalize()
    s["y"] = np.log10(s["ecoli"].clip(lower=1))
    d = s.groupby(["bw_id", "day"], as_index=False)["y"].mean()
    tot = d.groupby("bw_id")["y"].transform("sum")
    n = d.groupby("bw_id")["y"].transform("size")
    d = d[n >= 2].copy()
    d["dev"] = d["y"] - (tot[n >= 2] - d["y"]) / (n[n >= 2] - 1)
    d["season"] = d["day"].dt.year
    return d[["bw_id", "day", "season", "dev"]]


def same_day(pairs: pd.DataFrame, dev: pd.DataFrame) -> pd.DataFrame:
    x = pairs.merge(dev.rename(columns={"bw_id": "a", "dev": "dev_a"}), on="a")
    x = x.merge(dev.rename(columns={"bw_id": "b", "dev": "dev_b"}).drop(columns="season"), on=["b", "day"])
    return x


def lagged(con: pd.DataFrame, dev: pd.DataFrame, first: str, then: str) -> pd.DataFrame:
    """For each sample day of `then`, the latest deviation of `first` 1 to 3 days earlier."""
    out = []
    by = {k: g.sort_values("day") for k, g in dev.groupby("bw_id")}
    for r in con.itertuples():
        f, t = by.get(getattr(r, first)), by.get(getattr(r, then))
        if f is None or t is None:
            continue
        fd = f["day"].to_numpy()
        for day, season, dv in zip(t["day"], t["season"], t["dev"], strict=True):
            lo, hi = np.datetime64(day - pd.Timedelta(days=LAGS_D[1])), np.datetime64(day - pd.Timedelta(days=LAGS_D[0]))
            k = np.searchsorted(fd, hi, side="right") - 1
            if k >= 0 and fd[k] >= lo:
                out.append({"cluster": r.cluster, "season": season, "travel_h": r.travel_h,
                            "dev_first": float(f["dev"].iloc[k]), "dev_then": float(dv)})
    return pd.DataFrame(out)


def corr(x: pd.DataFrame, a: str, b: str) -> float:
    return float(np.corrcoef(x[a], x[b])[0, 1]) if len(x) > 2 else float("nan")


def blocks(*frames: pd.DataFrame):
    keys = sorted(set().union(*[set(zip(f["cluster"], f["season"], strict=True)) for f in frames]))
    return keys, [{k: np.flatnonzero((f["cluster"].to_numpy() == k[0]) & (f["season"].to_numpy() == k[1]))
                   for k in keys} for f in frames]


def interval(fa: pd.DataFrame, fb: pd.DataFrame, ca: tuple, cb: tuple, draws: int) -> list[float]:
    keys, (ia, ib) = blocks(fa, fb)
    rng = np.random.default_rng(SEED)
    v = []
    for _ in range(draws):
        pick = [keys[i] for i in rng.integers(0, len(keys), len(keys))]
        xa = fa.iloc[np.concatenate([ia[k] for k in pick])]
        xb = fb.iloc[np.concatenate([ib[k] for k in pick])]
        v.append(corr(xa, *ca) - corr(xb, *cb))
    return [round(float(q), 4) for q in np.nanpercentile(v, [2.5, 97.5])]


def count(f: pd.DataFrame) -> dict:
    return {"pair_days": int(len(f)), "clusters": int(f["cluster"].nunique()),
            "blocks": int(len(set(zip(f["cluster"], f["season"], strict=True))))}


def read(pairs: pd.DataFrame, draws: int) -> dict:
    head = committed()
    dev = deviations()
    sd = same_day(pairs, dev)
    con, unc = sd[sd["kind"] == "connected"], sd[sd["kind"] == "unconnected"]
    cp = pairs[pairs["kind"] == "connected"]
    down = lagged(cp, dev, "a", "b")      # upstream point earlier, downstream later
    rev = lagged(cp, dev, "b", "a")       # downstream point earlier, upstream later
    res = {"head": head, "draws": draws,
           "H1": {"connected": count(con) | {"r": round(corr(con, "dev_a", "dev_b"), 4)},
                  "unconnected": count(unc) | {"r": round(corr(unc, "dev_a", "dev_b"), 4)},
                  "difference": round(corr(con, "dev_a", "dev_b") - corr(unc, "dev_a", "dev_b"), 4),
                  "ci95": interval(con, unc, ("dev_a", "dev_b"), ("dev_a", "dev_b"), draws)},
           "H2": {"upstream_earlier": count(down) | {"r": round(corr(down, "dev_first", "dev_then"), 4)},
                  "downstream_earlier": count(rev) | {"r": round(corr(rev, "dev_first", "dev_then"), 4)},
                  "difference": round(corr(down, "dev_first", "dev_then") - corr(rev, "dev_first", "dev_then"), 4),
                  "ci95": interval(down, rev, ("dev_first", "dev_then"), ("dev_first", "dev_then"), draws)},
           "reported": {"same_day_by_travel_h": {}, "upstream_earlier_by_travel_h": {}}}
    for lo, hi in BANDS_H:
        k = f"{lo}-{hi if hi < 1e8 else 'more'}"
        c = con[(con["travel_h"] >= lo) & (con["travel_h"] < hi)]
        d = down[(down["travel_h"] >= lo) & (down["travel_h"] < hi)]
        res["reported"]["same_day_by_travel_h"][k] = count(c) | {"r": round(corr(c, "dev_a", "dev_b"), 4)}
        res["reported"]["upstream_earlier_by_travel_h"][k] = count(d) | {"r": round(corr(d, "dev_first", "dev_then"), 4)}
    return res


def main(argv: list[str]) -> None:
    if argv[0] == "map":
        p = map_pairs()
        p.to_parquet(argv[1], index=False)
        s = {"connected_pairs": int((p["kind"] == "connected").sum()),
             "unconnected_pairs_within_20_km": int((p["kind"] == "unconnected").sum()),
             "points_in_pairs": int(len(set(p["a"]) | set(p["b"]))), "clusters": int(p["cluster"].nunique()),
             "connected_travel_h": {q: round(float(p.loc[p["kind"] == "connected", "travel_h"].quantile(v)), 1)
                                    for q, v in (("p10", .1), ("median", .5), ("p90", .9))}}
        (OUT / "neighbours_map.json").write_text(json.dumps(s, indent=1) + "\n")
        print(json.dumps(s, indent=1))
    else:
        res = read(pd.read_parquet(argv[1]), int(argv[2]) if len(argv) > 2 else DRAWS)
        (OUT / "neighbours.json").write_text(json.dumps(res, indent=1) + "\n")
        print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
