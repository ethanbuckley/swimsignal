"""UPSTREAM-1, the single read of the held-out years (October 2020 to September 2024).

Written 20 December 2026, after the frozen candidate (docs/UPSTREAM-1-FROZEN-2026-12.json) and before any test-year
reading was fetched. Ethan (20 December 2026): score the untouched years once, with the frozen 3-hour rise window.

It refuses to run unless the frozen file's SHA-256 matches its .sha256 file and scripts/upstream_one.py still has the
hash the frozen file records, so every rule below is the frozen code's. It reads only the eligible pairs' measures,
only inside the test years, and stops if a test result already exists: a failed pair stays failed.

    python scripts/upstream_one_test.py --cache <scratch> --out <scratch>            # size only, sends nothing
    python scripts/upstream_one_test.py --cache <scratch> --out <scratch> --fetch    # fetch, then score once
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import upstream_one as u1  # noqa: E402

FROZEN = ROOT / "docs" / "UPSTREAM-1-FROZEN-2026-12.json"
RESULT = ROOT / "docs" / "UPSTREAM-1-TEST-2026-12.json"
TEST_START = pd.Timestamp("2020-10-01", tz="UTC")
TEST_END = pd.Timestamp("2024-10-01", tz="UTC")          # exclusive
TEST_YEARS = [(f"{y}-10-01", f"{y + 1}-10-01") for y in range(2020, 2024)]
CAP = 120


def check_frozen(frozen: Path = FROZEN, code: Path = HERE / "upstream_one.py") -> dict:
    """The frozen candidate, after both hash checks; SystemExit if either fails."""
    want = (frozen.parent / (frozen.name + ".sha256")).read_text().split()[0]
    got = hashlib.sha256(frozen.read_bytes()).hexdigest()
    if got != want:
        raise SystemExit(f"frozen file changed: {got} is not {want}")
    doc = json.loads(frozen.read_text())
    code_sha = hashlib.sha256(code.read_bytes()).hexdigest()
    if code_sha != doc["code_sha256"]:
        raise SystemExit(f"upstream_one.py changed since the freeze: {code_sha} is not {doc['code_sha256']}")
    return doc


def guard_test_only(url: str, params: dict | None) -> None:
    """Refuse any readings request that is not bounded inside the test years."""
    if "/readings" not in url:
        raise SystemExit(f"refused: the test step asks only for readings ({url})")
    p = params or {}
    if "max-date" not in p or "mineq-date" not in p:
        raise SystemExit(f"refused: a readings request needs mineq-date and max-date ({url} {p})")
    if pd.Timestamp(p["mineq-date"], tz="UTC") < TEST_START or pd.Timestamp(p["max-date"], tz="UTC") > TEST_END:
        raise SystemExit(f"refused: {p} reaches outside the test years")


def eligible(doc: dict) -> list[dict]:
    return [p for p in doc["pairs"] if p["eligible"] and not p["drop_mostly_negative_lags"]]


def measures(pairs: list[dict]) -> list[str]:
    return sorted({p["down_measure"] for p in pairs} | {p["up_measure"] for p in pairs})


def path(cache: Path, m: str) -> Path:
    return Path(cache) / "test_series" / f"{m}.parquet"


def to_test_grid(df: pd.DataFrame) -> pd.Series:
    """As upstream_one.to_grid, over the test years."""
    grid = pd.date_range(TEST_START, TEST_END, freq=u1.SLOT, inclusive="left")
    if df.empty:
        return pd.Series(np.nan, index=grid)
    t = pd.to_datetime(df["dateTime"], utc=True, errors="coerce").dt.floor(u1.SLOT)
    v = pd.to_numeric(df["value"], errors="coerce")
    keep = t.notna() & v.notna() & ~df["quality"].fillna("").isin({"Suspect", "Rejected", "Missing"})
    s = pd.Series(v[keep].to_numpy(), index=t[keep]).groupby(level=0).first()
    s = s[(s.index >= TEST_START) & (s.index < TEST_END)]
    return s.reindex(grid)


def fetch(ms: list[str], cache: Path) -> int:
    u1.guard_dev_only = guard_test_only           # the shared client checks every request with this
    client = u1.Client(cache / "http", True, cap=CAP)
    (cache / "test_series").mkdir(parents=True, exist_ok=True)

    def one(m):
        if path(cache, m).exists():
            return
        parts = []
        for a, b in TEST_YEARS:
            text = client.get(f"{u1.HY}/id/measures/{m}/readings.csv", {"mineq-date": a, "max-date": b, "_limit": 200000})
            if text:
                parts.append(pd.read_csv(io.StringIO(text), usecols=["dateTime", "value", "quality"], dtype=str))
        df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["dateTime", "value", "quality"])
        t = pd.to_datetime(df["dateTime"], utc=True, errors="coerce")
        if len(t) and (t.min() < TEST_START or t.max() >= TEST_END):
            raise SystemExit(f"{m}: a reading outside the test years came back; stopping")
        df.to_parquet(path(cache, m), index=False)
        print(f"{m}: {len(df)} rows", flush=True)

    with ThreadPoolExecutor(u1.IN_FLIGHT) as ex:
        list(ex.map(one, ms))
    return client.n


def score(pairs: list[dict], load, d_h: float) -> tuple[list[dict], pd.DataFrame]:
    """Each frozen pair at d_h with its frozen N and ranges, by the frozen code's functions."""
    rows, evs = [], []
    for p in pairs:
        s, up = load(p["down_measure"]), load(p["up_measure"])
        n_h, rng, urng = float(p["n_h"]), float(p["spot_range"]), float(p["up_range"])
        so, uf = u1.onsets(s, rng), u1.onsets(up, urng)
        persist = u1.persistence_times(s, rng)
        covered = lambda f, s=s, n=n_h: s.loc[f:f + pd.Timedelta(hours=n + u1.FALSE_PAD_H)].notna().mean() >= 0.8  # noqa: E731
        m = u1.score_pair(so, uf, persist, n_h, d_h, covered)
        ev = m.pop("events")
        ci = u1.boot_median_ci(ev["extra_h"], u1.storm_ids(list(ev["onset"]))) if len(ev) else None
        if len(ev):
            ev["gauge"], ev["up"] = p["gauge"], p["up"]
            evs.append(ev)
        rows.append({"gauge": p["gauge"], "up": p["up"], "places": p["places"], "n_h": n_h,
                     "managed": bool(p["managed"] or p["managed_known"]), "managed_known": p["managed_known"],
                     "spot_cover": round(float(s.notna().mean()), 3), "up_cover": round(float(up.notna().mean()), 3),
                     **m, "extra_ci": ci, "passes": u1.passes(m, ci)})
    return rows, (pd.concat(evs, ignore_index=True) if evs else pd.DataFrame())


def pooled(rows: list[dict], ev: pd.DataFrame, keep) -> dict:
    per = pd.DataFrame(rows)
    per = per[per.apply(keep, axis=1)] if len(per) else per
    e = ev[ev["gauge"].isin(set(per["gauge"]))] if len(ev) else ev
    if not len(e):
        return {"pairs": int(len(per)), "rises": 0}
    ci = u1.boot_median_ci(e["extra_h"], u1.storm_ids(list(e["onset"])))
    fl = per["flags"].sum()
    fa = (per["false_alarm_rate"].fillna(0) * per["flags"]).sum()
    return {"pairs": int(len(per)), "rises": int(len(e)), "median_extra_h": round(float(e["extra_h"].median()), 2),
            "extra_ci": ci, "hit_rate": round(float(e["hit"].mean()), 3),
            "false_alarm_rate": round(float(fa / fl), 3) if fl else None, "pairs_passing": int(per["passes"].sum())}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args(argv)
    doc = check_frozen()
    pairs = eligible(doc)
    ms = measures(pairs)
    todo = [m for m in ms if not path(a.cache, m).exists()]
    print(f"frozen file and code hashes match. {len(pairs)} eligible pairs, {len(ms)} measures x {len(TEST_YEARS)} test "
          f"years = {len(ms) * len(TEST_YEARS)} requests ({len(todo) * len(TEST_YEARS)} not cached); about "
          f"{len(todo) * len(TEST_YEARS) * 6} MB; about {len(todo) * len(TEST_YEARS) * (u1.SECONDS_PER_YEAR_REQUEST + u1.PAUSE_S) / u1.IN_FLIGHT / 3600:.1f} h.")
    if RESULT.exists():
        raise SystemExit(f"{RESULT.name} exists: the test years have been read once already")
    if not a.fetch:
        return
    n = fetch(ms, a.cache)
    memo: dict[str, pd.Series] = {}

    def load(m):
        if m not in memo:
            memo[m] = to_test_grid(pd.read_parquet(path(a.cache, m)))
        return memo[m]

    out = {"label": "UPSTREAM-1 held-out test, read once (Oct 2020 to Sep 2024). Research only: nothing on the site.",
           "read_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "frozen_sha256": hashlib.sha256(FROZEN.read_bytes()).hexdigest(), "code_sha256": doc["code_sha256"],
           "rise_window_h": u1.RISE_WINDOW_H, "requests": n, "bar": doc["bar"], "results": {}}
    a.out.mkdir(parents=True, exist_ok=True)
    for name, d_h in (("primary", float(doc["d_h"])), ("d_3h", float(doc["d_sensitivity_h"]))):
        rows, ev = score(pairs, load, d_h)
        if len(ev):
            ev.to_csv(a.out / f"test_events_{name}.csv", index=False)
        out["results"][name] = {"d_h": d_h, "pairs": rows,
                                "pooled_eligible": pooled(rows, ev, lambda r: True),
                                "pooled_unmanaged": pooled(rows, ev, lambda r: not r["managed"])}
    RESULT.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "results"}, indent=1))
    for name, r in out["results"].items():
        print(name, json.dumps(r["pooled_eligible"]), json.dumps(r["pooled_unmanaged"]))
        for p in r["pairs"]:
            print(f"  {p['gauge']} from {p['up']}: rises {p['rises']}, flags {p['flags']}, extra {p['median_extra_h']} "
                  f"{p['extra_ci']}, hits {p['hit_rate']}, false {p['false_alarm_rate']}, honest {p['lag_honesty']}, "
                  f"{'PASS' if p['passes'] else 'fail'}{' (managed)' if p['managed'] else ''}")


if __name__ == "__main__":
    main()
