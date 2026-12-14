"""The beach rain word: how the rain C1G uses compares with usual at the beach's own gauge (docs/BEACH-RAIN-WORD-2026-12.md).

C1G (docs/COASTAL-C1F-STATEMENT-2026-12.md, stage B, supported 8 Dec 2026) puts rain into its chance through two terms:
log1p(rain in the 24 hours to 06:00) and log1p(rain in the 72 hours to 06:00), at the beach's gauge, with the frozen
weights in data/research/coastal/c1f_gauge_frozen.v1.json (over 500). The word takes that rain part, s, on the day:

    s = b24 * log1p(rain 24 h) + b72 * log1p(rain 72 h)

and compares it with the same s on every covered May to September day 2012 to 2026 at the same gauge (the qualified
archive the test fetched, ~/dipcast-scratch/coastal-c1f-gauges, read only): over the upper third, "more"; under the
lower third, "less"; else "about". The same three-way rule as the river rain word (src/dipcast/rain_usual.py). No
E. coli result is read to set a cut-point.

    rain_word.py cuts  --gauges ~/dipcast-scratch/coastal-c1f-gauges --fm <flood-monitoring station list>
    rain_word.py check --gauges ~/dipcast-scratch/coastal-c1f-gauges --fetch ~/dipcast-scratch/coastal-c1-backtest

`cuts` writes data/processed/beach_rain_word.v1.json. `check` is development evidence on samples already read (C1G's
fit rows 2022-26 and its scored rows 2012-21): the share over 500 under each word, pooled and within beach. It decides
nothing; it shows whether cutting the rain part into three words keeps the order C1G was tested on.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import c1  # noqa: E402
import fallen  # noqa: E402

COASTAL = REPO / "data" / "research" / "coastal"
REFS = COASTAL / "c1f_gauge_refs.v1.csv"
OUT = REPO / "data" / "processed" / "beach_rain_word.v1.json"
CHECK = REPO / "docs" / "coastal-c1f" / "rain_word_check.json"
YEARS = tuple(range(2012, 2027))
SEED = 20261214


def weights() -> tuple[float, float]:
    """b24 and b72: the last two of C1G's over-500 weights (features end log1p(rain 24 h), log1p(rain 72 h))."""
    f = json.loads(fallen.GAUGE_FROZEN.read_text())
    assert f["features"][-2:] == ["log1p(rain 24 h)", "log1p(rain 72 h)"], f["features"]
    w = f["models"]["over_500"]["C1G"]
    return float(w[-2]), float(w[-1])


def rain_part(g24, g72) -> np.ndarray:
    b24, b72 = weights()
    return b24 * np.log1p(np.asarray(g24, float)) + b72 * np.log1p(np.asarray(g72, float))


def season_days(years=YEARS) -> pd.Series:
    """06:00 Europe/London on every May to September day, in UTC."""
    days = [pd.Timestamp(date(y, m, 1)) for y in years for m in c1.MONTHS]
    every = pd.DatetimeIndex([d for start in days for d in pd.date_range(start, start + pd.offsets.MonthEnd(0))])
    return pd.Series(fallen.issue_time_utc(pd.Series(every.tz_localize(fallen.TZ))))


def gauge_cuts(gauges: Path, measure: str) -> dict | None:
    rain = fallen.gauge_hours(gauges, measure, YEARS)
    if rain is None:
        return None
    t = season_days()
    g24, _ = c1.window_sums(t, rain, 24)
    g72, _ = c1.window_sums(t, rain, 72)
    ok = np.isfinite(g24) & np.isfinite(g72)
    if ok.sum() < 300:
        return None
    s = rain_part(g24[ok], g72[ok])
    lo, hi = np.quantile(s, [1 / 3, 2 / 3])
    return {"low": round(float(lo), 6), "high": round(float(hi), 6), "days": int(ok.sum()),
            "first": str(pd.DatetimeIndex(t[ok]).min().year), "last": str(pd.DatetimeIndex(t[ok]).max().year)}


def word(s: float, low: float, high: float) -> str:
    return "more" if s > high else "less" if s < low else "about"


def cuts(a) -> int:
    table = pd.read_csv(fallen.GAUGES)
    refs = pd.read_csv(REFS, dtype=str).fillna("").set_index("station")["ref"].to_dict()
    fm = json.loads(Path(a.fm).read_text())
    fm = fm.get("items", fm) if isinstance(fm, dict) else fm
    fm_measure, fm_at = {}, {}
    for st in fm:
        ref = str(st.get("stationReference") or st.get("notation"))
        for m in st.get("measures") or []:
            mid = str(m.get("@id") or "").rsplit("/", 1)[-1]
            if m.get("parameter") == "rainfall" and mid.endswith("-t-15_min-mm") and \
                    isinstance(st.get("lat"), (int, float)) and isinstance(st.get("long"), (int, float)):
                fm_measure[ref] = mid
                fm_at[ref] = (round(float(st["lat"]), 5), round(float(st["long"]), 5))
    by_measure: dict[str, dict | None] = {}
    beaches = {}
    for r in table.itertuples(index=False):
        ref = refs.get(r.station, "")
        if not ref or ref not in fm_measure:
            continue
        if r.measure not in by_measure:
            by_measure[r.measure] = gauge_cuts(Path(a.gauges), r.measure)
        c = by_measure[r.measure]
        if c:
            beaches[r.site_id] = {"station": r.station, "name": r.label, "ref": ref, "measure": fm_measure[ref],
                                  "lat": fm_at[ref][0], "lon": fm_at[ref][1], "km": float(r.km), **c}
    b24, b72 = weights()
    doc = {"schema": "swimsignal.beach-rain-word", "version": "1.0", "rule": "beach-rain-word-v1",
           "what": "s = b24*log1p(rain 24 h to 06:00) + b72*log1p(rain 72 h to 06:00) at the beach's C1G gauge; "
                   "over high: more, under low: less, else about. Cut-points: thirds of s on covered May-September "
                   "days 2012-2026 at the gauge (qualified archive).",
           "weights": {"b24": b24, "b72": b72, "from": "data/research/coastal/c1f_gauge_frozen.v1.json",
                       "sha256": c1.sha256(fallen.GAUGE_FROZEN)},
           "gauges": {"file": "data/research/coastal/c1f_gauges.v1.csv", "sha256": c1.sha256(fallen.GAUGES)},
           "months": list(c1.MONTHS), "cover": c1.MIN_COVER, "beaches": dict(sorted(beaches.items()))}
    raw = json.dumps(doc, indent=1, sort_keys=True).encode() + b"\n"
    OUT.write_bytes(raw)
    print(json.dumps({"beaches": len(beaches), "gauges": len({b["ref"] for b in beaches.values()}),
                      "high_is_zero": sum(b["high"] == 0 for b in beaches.values()),
                      "sha256": hashlib.sha256(raw).hexdigest()}, indent=1))
    return 0


def check(a) -> int:
    import backtest as bt
    doc = json.loads(OUT.read_text())
    old, info = bt.backtest_rows(Path(a.fetch))
    old["over_500"] = c1.over(old["ecoli"], old["ecoli_qual"], 500).astype(int)
    new = pd.read_parquet(COASTAL / "samples.parquet")
    new = new[new["month"].isin(c1.MONTHS)]
    new = new.assign(over_500=new["exceeds_500"].astype(int))
    df = pd.concat([old[["site_id", "time", "year", "over_500"]], new[["site_id", "time", "year", "over_500"]]],
                   ignore_index=True)
    df = df[df["site_id"].isin(doc["beaches"])].reset_index(drop=True)
    df = fallen.gauge_rain(df, Path(a.gauges), YEARS)
    ok = (df["g24"].notna() & df["g72"].notna()).to_numpy()
    df = df[ok].reset_index(drop=True)
    s = rain_part(df["g24"], df["g72"])
    cut = doc["beaches"]
    df["word"] = [word(v, cut[b]["low"], cut[b]["high"]) for v, b in zip(s, df["site_id"], strict=True)]

    def rates(d: pd.DataFrame) -> dict:
        g = d.groupby("word")["over_500"].agg(["sum", "count"])
        return {w: {"over_500": int(g.loc[w, "sum"]), "samples": int(g.loc[w, "count"]),
                    "share": round(float(g.loc[w, "sum"] / g.loc[w, "count"]), 4)} for w in g.index}

    def within(d: pd.DataFrame) -> float:
        """Mantel-Haenszel risk difference, "more" against "about" and "less", stratified by beach."""
        num = den = 0.0
        for _, g in d.groupby("site_id"):
            a1, n1 = g.loc[g["word"] == "more", "over_500"].sum(), (g["word"] == "more").sum()
            a0, n0 = g.loc[g["word"] != "more", "over_500"].sum(), (g["word"] != "more").sum()
            if n1 and n0:
                w = n1 * n0 / (n1 + n0)
                num += w * (a1 / n1 - a0 / n0)
                den += w
        return num / den if den else float("nan")

    rng = np.random.default_rng(SEED)
    sites = df["site_id"].unique()
    groups = {s_: g for s_, g in df.groupby("site_id")}
    boots = [within(pd.concat([groups[s_] for s_ in rng.choice(sites, len(sites))], ignore_index=True)) for _ in range(500)]
    res = {"kind": "development evidence: every row here was read before (C1G's fit rows 2022-26, its scored rows 2012-21)",
           "rule_file_sha256": c1.sha256(OUT), "rows": int(len(df)), "beaches": int(df["site_id"].nunique()),
           "pooled": rates(df), "by_period": {"2012-21": rates(df[df["year"] < 2022]), "2022-26": rates(df[df["year"] >= 2022])},
           "within_beach_more_minus_rest": {"estimate": round(within(df), 5),
                                            "interval_95_beach_bootstrap": [round(float(np.nanpercentile(boots, 2.5)), 5),
                                                                            round(float(np.nanpercentile(boots, 97.5)), 5)]}}
    CHECK.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    print(json.dumps(res, indent=1))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="step", required=True)
    c = sub.add_parser("cuts")
    c.add_argument("--gauges", type=Path, required=True)
    c.add_argument("--fm", type=Path, required=True)
    k = sub.add_parser("check")
    k.add_argument("--gauges", type=Path, required=True)
    k.add_argument("--fetch", type=Path, required=True)
    a = ap.parse_args(argv)
    return {"cuts": cuts, "check": check}[a.step](a)


if __name__ == "__main__":
    raise SystemExit(main())
