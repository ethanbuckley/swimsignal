"""RESTORE case notes and spill-hours comparison (docs/RESTORE-CASE-NOTES-2026-12.md). Internal research,
development grade. Reads committed files only; writes only --out. No network."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import restore as R  # noqa: E402
from spill_change import LEDGER, RETURNS, core  # noqa: E402

N_PLACES = 13          # the first check's count; the script stops if it differs
MIN_PEERS = 20         # NONE overflows in the same company and band for the comparison spread
YEARS = (2022, 2023, 2024, 2025)


def hours_panel(clean: pd.DataFrame, p: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """The first check's panel with base and 2025 hours; drops overflows missing hours in 2022, 2023 or 2025."""
    sub = clean[clean["site_id"].isin(p.index) & clean["year"].isin((*R.BASE, R.TARGET))]
    h = sub.pivot_table(index="site_id", columns="year", values="spill_hours", aggfunc="first")
    h = h.reindex(p.index)
    ok = h[[*R.BASE, R.TARGET]].notna().all(axis=1)
    q = p[ok.to_numpy()].copy()
    q["oh"] = h.loc[q.index, R.TARGET].astype(float)
    q["bh"] = (h.loc[q.index, R.BASE[0]] + h.loc[q.index, R.BASE[1]]).astype(float)
    return q, int((~ok).sum())


def as_hours(q: pd.DataFrame) -> pd.DataFrame:
    """Swap counts for hours, keeping the count bands (band() reads b, so band from counts first)."""
    h = q.copy()
    h["band"] = R.band(q)
    h["o"], h["b"] = q["oh"], q["bh"]
    h["e"] = R.expect_from_none(h)
    return h


def measures_h(h: pd.DataFrame, g: str) -> dict:
    """R.measures with the bands fixed from counts (column band) instead of recomputed from hours."""
    o, e, bd = h["o"].to_numpy(), h["e"].to_numpy(), h["band"].to_numpy()
    isg, isn = (h["group"] == g).to_numpy(), (h["group"] == "NONE").to_numpy()
    like = 0.0
    for k in range(len(R.BANDS)):
        m = isn & (bd == k)
        r = o[m].sum() / e[m].sum() if e[m].sum() > 0 else np.nan
        sel = isg & (bd == k)
        if sel.any():
            if not np.isfinite(r):
                return {"primary": np.nan, "plain": np.nan}
            like += (e[sel] * r).sum()
    return {"primary": float(o[isg].sum() / like) if like > 0 else np.nan,
            "plain": float((o[isg].sum() / e[isg].sum()) / (o[isn].sum() / e[isn].sum()))}


def boot_h(h: pd.DataFrame, g: str, n: int = core.N_BOOT, seed: int = core.SEED) -> dict:
    cl = core.clusters(h)
    ids = np.unique(cl)
    idx = {c: np.flatnonzero(cl == c) for c in ids}
    rng = np.random.default_rng(seed)
    prim, plain = [], []
    for _ in range(n):
        m = measures_h(h.iloc[np.concatenate([idx[c] for c in rng.choice(ids, len(ids))])], g)
        prim.append(m["primary"])
        plain.append(m["plain"])
    q = lambda v: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]
    return {"primary_95": q(prim), "plain_95": q(plain), "resamples": n, "clusters": int(len(ids)), "seed": seed}


def band_ratios(d: pd.DataFrame) -> dict[int, float]:
    """NONE's observed over expected in each band (d has o, e, band, group)."""
    out = {}
    for k in range(len(R.BANDS)):
        m = (d["group"] == "NONE") & (d["band"] == k)
        out[k] = float(d.loc[m, "o"].sum() / d.loc[m, "e"].sum()) if d.loc[m, "e"].sum() > 0 else float("nan")
    return out


def spread(d: pd.DataFrame, sid: str) -> dict:
    """Share of NONE overflows in the same company and band whose o/e is at or below this overflow's."""
    row = d.loc[sid]
    r = row["o"] / row["e"]
    peers = d[(d["group"] == "NONE") & (d["band"] == row["band"]) & (d["company"] == row["company"])]
    scope = "same company and band"
    if len(peers) < MIN_PEERS:
        peers = d[(d["group"] == "NONE") & (d["band"] == row["band"])]
        scope = "all companies, same band"
    pr = peers["o"] / peers["e"]
    return {"share_at_or_below": float((pr <= r).mean()), "peers": int(len(peers)), "scope": scope}


def why_out(sid: str, raw: pd.DataFrame, clean: pd.DataFrame) -> str:
    c = clean[clean["site_id"] == sid]
    if c.empty:
        return "no usable return row (no id match, ambiguous id or no data)"
    yrs = (*R.BASE, R.TARGET)
    pct = c.set_index("year")["edm_operational_pct"].reindex(yrs)
    if pct.isna().any():
        return "no return row for " + ", ".join(str(y) for y in yrs if pd.isna(pct[y]))
    low = [str(y) for y in yrs if pct[y] < core.USABLE_PCT]
    if low:
        return "monitor under 90% in " + ", ".join(low)
    return "no 2025 position"


def overflow_row(sid, d, dh, clean, rec24, link, b_ratio, bh_ratio) -> dict:
    c = clean[clean["site_id"] == sid].set_index("year")
    yr = {str(y): {"monitor_pct": _f(c, y, "edm_operational_pct"), "spills": _f(c, y, "spills"),
                   "hours": _f(c, y, "spill_hours")} for y in YEARS}
    row = d.loc[sid]
    flags = []
    for y0, y1 in zip(YEARS, YEARS[1:]):
        a, b = yr[str(y0)], yr[str(y1)]
        if a["spills"] == 0 and (a["monitor_pct"] or 0) >= core.USABLE_PCT and (b["spills"] or 0) >= 50:
            flags.append(f"reported-data anomaly in the EA annual returns: 0 spills in {y0} with the monitor reported "
                         f"{a['monitor_pct']:.0f}% working, then {b['spills']:.0f} in {y1}. Several explanations fit, "
                         "including a real operational change at the overflow, a new or reassigned monitor, or a "
                         "change in how events were counted or reported; none is verified. Observed after the run, "
                         "not a rule")
    sp, hr = yr["2022"]["spills"], yr["2022"]["hours"]
    if sp and hr is not None and sp >= 10 and hr < sp * 0.5:
        flags.append(f"reported-data anomaly in the EA annual return for 2022: {sp:.0f} spills in {hr:.1f} hours "
                     "(under half an hour each). Several explanations fit, including many short real events or a "
                     "recording or reporting issue; none is verified. Observed after the run, not a rule")
    out = {"site_id": sid, "flags": flags, "name": str(c["site_name"].dropna().iloc[-1]) if c["site_name"].notna().any() else None,
           "company": row["company"], "group": row["group"], "improvement_2024": rec24.get(sid),
           "ledger_weight": link[0], "river_km": link[1], "years": yr, "band": int(row["band"]),
           "base_mean_spills": float(row["b"] / 2),
           "counts_2025": {"observed": float(row["o"]), "expected_company": float(row["e"]),
                           "expected_like_none": float(row["e"] * b_ratio[int(row["band"])]),
                           "spread": spread(d, sid)}}
    if sid in dh.index:
        rh = dh.loc[sid]
        out["hours_2025"] = {"observed": float(rh["o"]), "expected_company": float(rh["e"]),
                             "expected_like_none": float(rh["e"] * bh_ratio[int(rh["band"])]),
                             "spread": spread(dh, sid)}
    return out


def years_only(sid: str, clean: pd.DataFrame) -> dict:
    c = clean[clean["site_id"] == sid].set_index("year")
    return {str(y): {"monitor_pct": _f(c, y, "edm_operational_pct"), "spills": _f(c, y, "spills"),
                     "hours": _f(c, y, "spill_hours")} for y in YEARS}


def _f(c: pd.DataFrame, y: int, col: str):
    if y not in c.index or pd.isna(c.loc[y, col]):
        return None
    return round(float(c.loc[y, col]), 2)


def run(out: Path) -> dict:
    raw = pd.read_parquet(RETURNS)
    clean, _ = core.clean(raw)
    rec = pd.read_parquet(R.RECORD)
    p = R.panel(clean)
    p["group"] = R.groups(rec).reindex(p.index).fillna("OTHER")
    p["e"] = R.expect_from_none(p)
    p["band"] = R.band(p)

    # Part 1: hours
    q, n_missing = hours_panel(clean, p)
    h = as_hours(q)
    part1 = {"overflows": int(len(h)), "dropped_missing_hours": n_missing, "groups": {}}
    for g in ("CAP", "OP", "NONE", "OTHER"):
        s = h[h["group"] == g]
        part1["groups"][g] = {"n": int(len(s)), "observed_hours": float(s["o"].sum()),
                              "expected_hours": float(s["e"].sum()),
                              "ratio": float(s["o"].sum() / s["e"].sum()) if len(s) else None}
    for g in ("CAP", "OP"):
        s = h[h["group"] == g]
        part1["groups"][g].update(measures_h(h, g))
        part1["groups"][g].update(boot_h(h, g))
        part1["groups"][g]["by_company"] = {c: {"n": int(len(x)), "ratio": float(x["o"].sum() / x["e"].sum())}
                                            for c, x in s.groupby("company")}
        top = s["o"].sort_values(ascending=False)
        part1["groups"][g]["top3_share_of_hours"] = float(top.iloc[:3].sum() / top.sum()) if top.sum() > 0 else None
    cap = part1["groups"]["CAP"]
    part1["reading"] = ("hours also fell more than at comparable unimproved overflows" if cap["primary_95"][1] < 1
                        else "not shown in hours")

    # Part 2: case notes
    L = json.loads(LEDGER.read_text())
    ov, spots = L["overflows"], L["spots"]
    links: dict[int, dict[str, tuple]] = {}
    for sid, ls in zip(ov["site_id"], ov["links"]):
        for ix, w, km in ls:
            links.setdefault(int(ix), {})[sid] = (round(float(w), 4), round(float(km), 1))
    names = L["companies"]
    comp_of = {sid: (names[c] if isinstance(c, int) else c) for sid, c in zip(ov["site_id"], ov["company"])}
    rec24 = rec[rec["year"] == 2024].drop_duplicates("site_id").set_index("site_id")["improvement"].to_dict()
    b_ratio, bh_ratio = band_ratios(p), band_ratios(h)
    g_all = R.groups(rec)
    cap_all = set(g_all[g_all == "CAP"].index)
    places = []
    for ix, s in enumerate(spots):
        up = links.get(ix, {})
        in_p = [sid for sid in up if sid in p.index]
        if not any(sid in cap_all for sid in up):
            continue
        pp = p.loc[in_p]
        ph = h.loc[[sid for sid in in_p if sid in h.index]]
        b_cap = pp.loc[pp["group"] == "CAP", "b"].sum()
        outside = {sid: why_out(sid, raw, clean) for sid in sorted(up) if sid not in p.index}
        reasons: dict[str, int] = {}
        for r in outside.values():
            key = "monitor under 90% in a year" if r.startswith("monitor") else r
            reasons[key] = reasons.get(key, 0) + 1
        comp_up = pd.Series([comp_of[sid] for sid in up]).value_counts()
        places.append({
            "id": s["id"], "name": s["name"], "area": s.get("area"),
            "coverage": {"upstream": len(up), "in_panel": len(in_p),
                         "groups": pp["group"].value_counts().to_dict(), "left_out": reasons,
                         "left_out_ids": outside},
            "companies_upstream": comp_up.to_dict(),
            "place_2025": {"counts": {"observed": float(pp["o"].sum()), "expected_company": float(pp["e"].sum())},
                           "hours": {"observed": float(ph["o"].sum()), "expected_company": float(ph["e"].sum())},
                           "cap_share_of_base_spills": float(b_cap / pp["b"].sum()) if pp["b"].sum() > 0 else None},
            "cap": [overflow_row(sid, p, h, clean, rec24, up[sid], b_ratio, bh_ratio)
                    for sid in sorted(in_p, key=lambda x: -up[x][0]) if p.loc[sid, "group"] == "CAP"],
            "cap_without_working_monitor": [
                {"site_id": sid, "company": comp_of[sid], "improvement_2024": rec24.get(sid),
                 "ledger_weight": up[sid][0], "river_km": up[sid][1], "why_out": outside[sid],
                 "years": years_only(sid, clean)}
                for sid in sorted(up) if sid in cap_all and sid not in p.index],
            "op": [overflow_row(sid, p, h, clean, rec24, up[sid], b_ratio, bh_ratio)
                   for sid in sorted(in_p, key=lambda x: -up[x][0]) if p.loc[sid, "group"] == "OP"],
        })
    if len(places) != N_PLACES:
        raise SystemExit(f"found {len(places)} places, the first check found {N_PLACES}; stopping")
    res = {"step": "restore-case-notes", "run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "statement": "docs/RESTORE-CASE-NOTES-2026-12.md", "stage": "internal research, development grade",
           "comparator": "same company's overflows with no improvement recorded in 2024 or 2025 (NONE): carries all "
                         "changes they shared, not weather alone",
           "inputs": {"annual_returns.parquet": core.file_sha256(RETURNS),
                      "overflow_record.parquet": core.file_sha256(R.RECORD),
                      "overflow_ledger.v1.json": core.file_sha256(LEDGER)},
           "band_ratios_none": {"counts": b_ratio, "hours": bh_ratio},
           "part1_hours": part1, "places": places}
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = run(Path(a.out))
    print(json.dumps(r["part1_hours"], indent=1)[:3000])
    print([pl["name"] for pl in r["places"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
