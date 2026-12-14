"""The regional routing shadow's read (docs/REGIONAL-ROUTING-2026-11.md): section 4's measures, section 5's
outcomes, and the margin and guardrail settled before the window opened. It reads copies and writes one JSON file.

Off CI, by hand, after the window:

    gh release download state -R ethanbuckley/swimsignal -p dipcast.duckdb -D <dir>
    curl -o <dir>/verification_live.csv https://swimsignal.co.uk/data/verification_live.csv
    PYTHONPATH=src python scripts/regional_shadow_read.py read --db <dir>/dipcast.duckdb \\
        --scored <dir>/verification_live.csv --refs docs/REGIONAL-ROUTING-2026-11-references.csv \\
        --end 2026-11-27 --out read.json

--end is the window's last target day: 27 Nov 2026, or 25 Dec 2026 once the one extension (section 5) has run.

Rows. The published scored live rows (`verification_live.csv`, forecast_log.verify_live's selection and labels:
spill-days from SwimSignal's own polls, a dry day only under the coverage rules), target days from the window's
first day to --end. Each is joined to the shadow row of the same decision forecast: forecast_log's rule (the
latest issued by 08:00 local on the issue day, rain present) applied to `shadow_regional_v1`, one row per overflow,
issue day and target day. Production as shown is that shadow row's own `p_cal`, logged on the same issue. A row
issued before the window's first day (leads 1 to 4 early in the window) predates the shadow and has no shadow row.

Checks before any score (the harness's, not the protocol's): every shadow row carries the frozen rule and model
stamp, production-routed rows carry production's raw chance, the eight companies and only they go to v2
(scripts/regional_shadow_check.py); at least 99% of the scored rows at the eight issued from the window's first day
have a shadow row; at least 99% of those were issued in the same minute as the scored forecast; and on those, the
logged chances equal the published ones to the file's 4 decimals. A row from another issue is left out of both sides.

Primary measure (lead 0, the eight companies): the routed Brier against production as shown; the difference with a
95% interval from a two-way bootstrap over overflows and 7-day blocks of target days counted from the window's first
day (2,000 resamples, seed 20261106). Useful: the routed Brier at least 5% below production's and the interval's
upper end below zero. Guardrail, per company at lead 0: routed Brier more than 5% above production's with the
interval wholly above zero sends that company to the fallback in any rollout proposal. Minimum data: 10,000 known
overflow-days at the eight; under it, the window extends once by 28 days (to 25 Dec 2026) and is then read.
Reported, not deciding: leads 1 to 4, routed against production's raw chance, reliability tables, the company flat
rate and overflow climatology from 2024-25, and coverage.

The references come from the EA start/stop files for 2024-25 (not in the repository) with `refs`:

    DIPCAST_ROOT=<root holding data/processed/ea_events_*.parquet and annual_returns.parquet> PYTHONPATH=src \\
        python scripts/regional_shadow_read.py refs --out docs/REGIONAL-ROUTING-2026-11-references.csv
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from dipcast.forecast_log import DECISION_HOUR, LOCAL_TZ
from dipcast.model.training import NINE, ece, load_events, site_years
from dipcast.model.verify import reliability_table
from dipcast.shadow_regional import EIGHT, TABLE

START = "2026-10-31"            # the window's first target day (confirmed 31 Oct 2026)
FIRST_END = "2026-11-27"        # its last
EXTENDED_END = "2026-12-25"     # after the one further 28-day window (section 5)
MIN_KNOWN = 10_000              # known overflow-days at the eight companies (section 5)
MARGIN = 0.05                   # useful: routed lead-0 Brier at least 5% below production's (settled 30 Oct)
GUARD = 0.05                    # a company more than 5% worse, interval above zero: fallback (settled 30 Oct)
N_BOOT, SEED = 2000, 20261106   # section 4
BLOCK_DAYS = 7
LEADS = (0, 1, 2, 3, 4)
PRIMARY_LEAD = 0
REF_YEARS = (2024, 2025)
MAX_SPAN_DAYS = 60              # features.spill_days' cap on one event's days
# The harness's own checks, not the protocol's.
MIN_SHADOW_SHARE = 0.99
MIN_SAME_ISSUE = 0.99
ROUNDING = 0.00005 + 1e-9       # the published file rounds chances to 4 decimals

SHADOW_SQL = f"""
    WITH f AS (
        SELECT site_id, company, issue_day, target_day, lead, p_regional, route, p_raw, p_cal, rule, v2_sha,
               issued_at, epoch_ms(issued_at) AS issued_ms,
               (issued_at AT TIME ZONE '{LOCAL_TZ}') <= (issue_day::TIMESTAMP + INTERVAL {int(DECISION_HOUR)} HOUR) AS before_cutoff
        FROM {TABLE}
        WHERE target_day BETWEEN ? AND ? AND p_raw IS NOT NULL)
    SELECT site_id, company AS company_shadow, strftime(target_day, '%Y-%m-%d') AS day, lead, p_regional, route,
           p_raw, p_cal, rule, v2_sha, issued_ms
    FROM f WHERE before_cutoff
    QUALIFY row_number() OVER (PARTITION BY site_id, issue_day, target_day ORDER BY issued_at DESC) = 1
"""

# Production's decision rows (forecast_log.select_decision_forecasts, before the cutoff): coverage's denominator.
DECISION_SQL = f"""
    WITH f AS (
        SELECT site_id, issue_day, target_day, lead, issued_at,
               (issued_at AT TIME ZONE '{LOCAL_TZ}') <= (issue_day::TIMESTAMP + INTERVAL {int(DECISION_HOUR)} HOUR) AS before_cutoff
        FROM forecast_overflows
        WHERE has_live AND coalesce(rain_available, TRUE) AND target_day BETWEEN ? AND ?)
    SELECT site_id, strftime(target_day, '%Y-%m-%d') AS day, lead FROM f WHERE before_cutoff
    QUALIFY row_number() OVER (PARTITION BY site_id, issue_day, target_day ORDER BY issued_at DESC) = 1
"""


# ---------------------------------------------------------------- rows
def read_scored(path: str | Path) -> pd.DataFrame:
    return pd.read_csv(path, comment="#", dtype={"overflow_id": str})


def load_rows(db: str | Path, scored: pd.DataFrame, end: str, start: str = START) -> pd.DataFrame:
    """The scored rows from `start` to `end`, each with its shadow decision row (NaN where there is none)."""
    sc = scored[(scored["day"] >= start) & (scored["day"] <= end)].copy()
    con = duckdb.connect(str(db), read_only=True)
    try:
        sh = con.execute(SHADOW_SQL, [start, end]).df()
    finally:
        con.close()
    sh = sh.rename(columns={"site_id": "overflow_id"})
    sh["overflow_id"] = sh["overflow_id"].astype(str)
    sh["lead"] = sh["lead"].astype(int)
    out = sc.merge(sh, on=["overflow_id", "day", "lead"], how="left")
    out["issued_scored"] = pd.to_datetime(out["issued_at"], utc=True).dt.floor("min")
    out["issued_shadow"] = pd.to_datetime(out["issued_ms"], unit="ms", utc=True).dt.floor("min")
    issue_day = pd.to_datetime(out["day"]) - pd.to_timedelta(out["lead"], unit="D")
    out["before_shadow"] = (issue_day < pd.Timestamp(start)).to_numpy()   # issued before the first logged build's day
    return out.drop(columns=["issued_ms"])


def decision_counts(db: str | Path, end: str, companies: dict[str, str], start: str = START) -> pd.DataFrame:
    """Production's decision rows at the eight, by lead: what a known label could have scored."""
    con = duckdb.connect(str(db), read_only=True)
    try:
        dc = con.execute(DECISION_SQL, [start, end]).df()
    finally:
        con.close()
    dc["company"] = dc["site_id"].astype(str).map(companies)
    return dc[dc["company"].isin(EIGHT)]


def shadow_companies(db: str | Path) -> dict[str, str]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        m = con.execute(f"SELECT DISTINCT site_id, company FROM {TABLE} WHERE company IS NOT NULL").df()
    finally:
        con.close()
    return dict(zip(m["site_id"].astype(str), m["company"], strict=True))


# ---------------------------------------------------------------- bootstrap
def blocks(day: pd.Series, start: str = START) -> np.ndarray:
    """7-day blocks of target days, counted from the window's first day."""
    return ((pd.to_datetime(day) - pd.Timestamp(start)).dt.days // BLOCK_DAYS).to_numpy()


class TwoWay:
    """Section 4's interval: each draw takes overflows with replacement and, independently, 7-day blocks with
    replacement; a row counts (times its overflow was drawn) x (times its block was drawn). Drawn once, overflows
    then blocks for each draw, from default_rng(SEED), and shared by every lead, company and comparison. A mean's
    draws are sum(S D W) / sum(S N W) over the overflow x block table of summed values D and row counts N."""

    def __init__(self, overflow: np.ndarray, block: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED):
        self.ov, self.oi = np.unique(overflow, return_inverse=True)
        self.bl, self.bi = np.unique(block, return_inverse=True)
        rng = np.random.default_rng(seed)
        no, nb = len(self.ov), len(self.bl)
        self.S, self.W = np.empty((n_boot, no)), np.empty((n_boot, nb))
        for r in range(n_boot):
            self.S[r] = np.bincount(rng.integers(0, no, no), minlength=no)
            self.W[r] = np.bincount(rng.integers(0, nb, nb), minlength=nb)

    def draws(self, d: np.ndarray, mask: np.ndarray) -> np.ndarray:
        no, nb = len(self.ov), len(self.bl)
        cell = self.oi[mask] * nb + self.bi[mask]
        D = np.bincount(cell, weights=d[mask], minlength=no * nb).reshape(no, nb)
        N = np.bincount(cell, minlength=no * nb).reshape(no, nb).astype(float)
        num = ((self.S @ D) * self.W).sum(1)
        den = ((self.S @ N) * self.W).sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            stat = num / den
        return stat[np.isfinite(stat)]

    def interval(self, d: np.ndarray, mask: np.ndarray) -> list[float] | None:
        stat = self.draws(d, mask)
        if not len(stat):
            return None
        lo, hi = np.percentile(stat, [2.5, 97.5])
        return [float(lo), float(hi)]


# ---------------------------------------------------------------- scores
def brier(p: np.ndarray, y: np.ndarray) -> float | None:
    return float(np.mean((p - y) ** 2)) if len(y) else None


def compare(y: np.ndarray, p_new: np.ndarray, p_ref: np.ndarray, mask: np.ndarray, boot: TwoWay) -> dict:
    """Brier of p_new and p_ref on the masked rows, their difference (p_new minus p_ref) and its interval."""
    yy, a, b = y[mask], p_new[mask], p_ref[mask]
    out = {"rows": int(mask.sum()), "spills": int(yy.sum()), "brier_new": brier(a, yy), "brier_ref": brier(b, yy)}
    if not out["rows"]:
        return out | {"difference": None, "relative": None, "interval": None}
    d = (p_new - y) ** 2 - (p_ref - y) ** 2
    out["difference"] = float(d[mask].mean())
    out["relative"] = out["difference"] / out["brier_ref"] if out["brier_ref"] else None
    out["interval"] = boot.interval(d, mask)
    return out


def useful(c: dict, margin: float = MARGIN) -> bool:
    """At least `margin` of production's Brier below it, with the interval below zero."""
    return bool(c["rows"] and c["brier_new"] <= (1 - margin) * c["brier_ref"] and c["interval"] is not None
                and c["interval"][1] < 0)


def to_fallback(c: dict, guard: float = GUARD) -> bool:
    """More than `guard` above production's Brier, with the interval wholly above zero."""
    return bool(c["rows"] and c["brier_new"] > (1 + guard) * c["brier_ref"] and c["interval"] is not None
                and c["interval"][0] > 0)


def sanity(rows: pd.DataFrame) -> dict:
    """The harness's checks on the joined rows at the eight companies (stamp_check is regional_shadow_check's)."""
    from regional_shadow_check import check as stamp_check
    e8 = rows[rows["company"].isin(EIGHT)]
    e = e8[~e8["before_shadow"]]   # a forecast issued before the shadow's first day cannot have a shadow row
    have = e["p_regional"].notna() & e["route"].notna()
    same = have & (e["issued_shadow"] == e["issued_scored"])
    j = rows[rows["route"].notna()]
    stamps = stamp_check(j[["route", "p_regional", "p_raw", "company_shadow", "rule", "v2_sha"]]
                         .rename(columns={"company_shadow": "company"})) if len(j) else ["no shadow rows joined"]
    s = e[same]
    out = {
        "scored_rows_at_eight": int(len(e8)),
        "issued_before_the_shadow_at_eight": int(e8["before_shadow"].sum()),
        "with_shadow_row": int(have.sum()),
        "shadow_share": float(have.mean()) if len(e) else 0.0,
        "same_issue": int(same.sum()),
        "same_issue_share": float(same.sum() / have.sum()) if have.any() else 0.0,
        "max_abs_p_cal_vs_published": float((s["p_cal"] - s["forecast_calibrated"]).abs().max()) if len(s) else None,
        "max_abs_p_raw_vs_published": float((s["p_raw"] - s["forecast_raw"]).abs().max()) if len(s) else None,
        "company_matches": bool((j["company"] == j["company_shadow"]).all()),
        "stamp_checks": stamps or "hold",
    }
    out["sane"] = bool(out["shadow_share"] >= MIN_SHADOW_SHARE and out["same_issue_share"] >= MIN_SAME_ISSUE
                       and out["max_abs_p_cal_vs_published"] is not None
                       and out["max_abs_p_cal_vs_published"] <= ROUNDING
                       and out["max_abs_p_raw_vs_published"] <= ROUNDING
                       and out["company_matches"] and not stamps)
    return out


def with_refs(rows: pd.DataFrame, refs: pd.DataFrame | None) -> pd.DataFrame:
    """The company flat rate and overflow climatology from 2024-25 on each row; an overflow with no 2024-25 rate
    takes its company's (nine_v2_eval's rule)."""
    if refs is None:
        return rows
    comp = refs[refs["kind"] == "company"].set_index("id")["rate"]
    ovr = refs[refs["kind"] == "overflow"].set_index("id")["rate"]
    flat = rows["company"].map(comp)
    own = rows["overflow_id"].map(ovr)
    return rows.assign(p_flat=flat.to_numpy(dtype=float), p_clim=own.fillna(flat).to_numpy(dtype=float),
                       clim_own=own.notna().to_numpy())


def read(rows: pd.DataFrame, end: str, decisions: pd.DataFrame | None = None, refs: pd.DataFrame | None = None,
         n_boot: int = N_BOOT, min_known: int = MIN_KNOWN) -> dict:
    """Sanity checks, minimum data, the primary measure and guardrails at lead 0, and what is reported beside them."""
    out: dict = {"window": [START, end], "rows_in_window": int(len(rows))}
    eight = rows["company"].isin(EIGHT)
    known = rows.loc[eight, ["overflow_id", "day"]].drop_duplicates()
    out["known_overflow_days_at_eight"] = int(len(known))
    out["scored_target_days"] = sorted(rows.loc[eight, "day"].unique().tolist())
    out["lead0_rows_by_day_at_eight"] = rows[eight & (rows["lead"] == 0)].groupby("day").size().astype(int).to_dict()
    out["enough_data"] = out["known_overflow_days_at_eight"] >= min_known
    out["sanity"] = sanity(rows)
    if not out["sanity"]["sane"]:
        out["verdict"] = "stopped: a sanity check failed"
        return out

    use = (rows["p_regional"].notna() & rows["p_cal"].notna() & (rows["issued_shadow"] == rows["issued_scored"])
           & ~rows["before_shadow"])
    r = with_refs(rows[use].reset_index(drop=True), refs)
    out["rows_used"] = int(len(r))
    out["rows_issued_before_the_shadow"] = int(rows["before_shadow"].sum())
    out["rows_left_out_other_issue"] = int((rows["p_regional"].notna() & ~rows["before_shadow"] & ~use).sum())
    y = r["observed"].to_numpy(dtype=float)
    pr, ps, pw = (r[c].to_numpy(dtype=float) for c in ("p_regional", "p_cal", "p_raw"))
    boot = TwoWay(r["overflow_id"].to_numpy(), blocks(r["day"]), n_boot=n_boot)
    out["clusters"] = {"overflows": int(len(boot.ov)), "blocks": int(len(boot.bl))}
    lead = r["lead"].to_numpy()
    at8 = r["company"].isin(EIGHT).to_numpy()

    m0 = at8 & (lead == PRIMARY_LEAD)
    out["lead0_rows_used_at_eight"] = int(m0.sum())
    prim = compare(y, pr, ps, m0, boot)
    out["primary"] = prim | {"useful": useful(prim)}
    comp = {}
    for c in [*EIGHT, "United Utilities"]:
        mc = (lead == PRIMARY_LEAD) & (r["company"] == c).to_numpy()
        res = compare(y, pr, ps, mc, boot)
        comp[c] = res | ({"fallback": to_fallback(res)} if c in EIGHT else {"note": "production by construction"})
    out["guardrails_lead0"] = comp
    out["fallback"] = sorted(c for c in EIGHT if comp[c].get("fallback"))

    rep: dict = {}
    for k in LEADS:
        mk = at8 & (lead == k)
        e = {"routed_vs_shown": compare(y, pr, ps, mk, boot), "routed_vs_raw": compare(y, pr, pw, mk, boot),
             "ece": {"routed": ece(y[mk], pr[mk]) if mk.any() else None, "shown": ece(y[mk], ps[mk]) if mk.any() else None,
                     "raw": ece(y[mk], pw[mk]) if mk.any() else None},
             "reliability": {n: reliability_table(y[mk], p[mk]).round(5).to_dict("records") if mk.any() else []
                             for n, p in (("routed", pr), ("shown", ps), ("raw", pw))}}
        if refs is not None:
            pf, pc = r["p_flat"].to_numpy(dtype=float), r["p_clim"].to_numpy(dtype=float)
            ok = mk & np.isfinite(pf) & np.isfinite(pc)
            e["references"] = {"rows_with_rates": int(ok.sum()),
                               "rows_with_own_climatology": int((ok & r["clim_own"].to_numpy()).sum()),
                               "routed_vs_company_flat_rate": compare(y, pr, pf, ok, boot),
                               "routed_vs_overflow_climatology": compare(y, pr, pc, ok, boot),
                               "shown_vs_company_flat_rate": compare(y, ps, pf, ok, boot),
                               "shown_vs_overflow_climatology": compare(y, ps, pc, ok, boot)}
        if k != PRIMARY_LEAD:
            e["by_company"] = {c: compare(y, pr, ps, mk & (r["company"] == c).to_numpy(), boot) for c in EIGHT}
        rep[k] = e
    out["reported"] = rep
    if decisions is not None:
        s = rows[eight].groupby("lead").size()
        d = decisions.groupby("lead").size()
        out["coverage_at_eight"] = {int(k): {"decision_rows": int(d.get(k, 0)), "with_known_label": int(s.get(k, 0)),
                                             "share": float(s.get(k, 0) / d.get(k, 1)) if d.get(k, 0) else None}
                                    for k in LEADS}

    if not out["enough_data"] and end < EXTENDED_END:
        out["verdict"] = (f"too few known labels ({out['known_overflow_days_at_eight']} < {min_known}): the window "
                          f"extends once, to {EXTENDED_END}, and is read on or after "
                          f"{(pd.Timestamp(EXTENDED_END) + pd.Timedelta(days=1)).date()}; nothing above decides")
    else:
        out["verdict"] = "useful" if out["primary"]["useful"] else "not useful"
        if not out["enough_data"]:
            out["verdict"] += " (read after the one extension with the minimum still short, as section 5 states)"
    return out


# ---------------------------------------------------------------- references
def local_spill_days(ev: pd.DataFrame, max_span_days: int = MAX_SPAN_DAYS) -> pd.DataFrame:
    """(site_id, day): UK local days touched by an event, start to end (start alone when the end is missing)."""
    ev = ev.dropna(subset=["event_start"])
    d0 = ev["event_start"].dt.tz_convert(LOCAL_TZ).dt.tz_localize(None).dt.normalize()
    d1 = ev["event_end"].fillna(ev["event_start"]).dt.tz_convert(LOCAL_TZ).dt.tz_localize(None).dt.normalize()
    n = ((d1 - d0).dt.days.clip(lower=0, upper=max_span_days) + 1).to_numpy()
    base = np.repeat(d0.to_numpy().astype("datetime64[D]"), n)
    offs = np.concatenate([np.arange(k) for k in n]) if len(n) else np.array([], dtype=int)
    return pd.DataFrame({"site_id": np.repeat(ev["site_id"].to_numpy(), n),
                         "day": pd.to_datetime(base + offs.astype("timedelta64[D]"))}).drop_duplicates()


def references(ar: pd.DataFrame, ev: pd.DataFrame, companies=NINE, years=REF_YEARS) -> pd.DataFrame:
    """Spill-days over days for each overflow (overflow climatology) and each company (company flat rate), over the
    overflow-years v2 trained on (training.site_years: 2024 and 2025), every UK local day of each kept year."""
    sd = local_spill_days(ev[ev["site_id"].notna()])
    parts = []
    for yr in years:
        sites, _ = site_years(ar, ev, companies, yr)
        n_days = (date(yr + 1, 1, 1) - date(yr, 1, 1)).days
        k = sd[sd["day"].dt.year == yr].groupby("site_id").size()
        parts.append(pd.DataFrame({"id": sites["site_id"].to_numpy(), "company": sites["company"].to_numpy(),
                                   "days": n_days, "spill_days": sites["site_id"].map(k).fillna(0).astype(int).to_numpy()}))
    sy = pd.concat(parts, ignore_index=True)
    ov = sy.groupby(["id", "company"], as_index=False)[["days", "spill_days"]].sum().assign(kind="overflow")
    co = sy.groupby("company", as_index=False)[["days", "spill_days"]].sum().assign(kind="company")
    co["id"] = co["company"]
    out = pd.concat([co, ov], ignore_index=True)
    out["rate"] = out["spill_days"] / out["days"]
    return out[["kind", "id", "company", "days", "spill_days", "rate"]].sort_values(["kind", "id"]).reset_index(drop=True)


def read_refs(path: str | Path) -> pd.DataFrame:
    refs = pd.read_csv(path, comment="#", dtype={"id": str})
    refs["rate"] = refs["spill_days"] / refs["days"]
    return refs


# ---------------------------------------------------------------- cli
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    rd = sub.add_parser("read")
    rd.add_argument("--db", required=True)
    rd.add_argument("--scored", required=True)
    rd.add_argument("--refs")
    rd.add_argument("--end", required=True, choices=[FIRST_END, EXTENDED_END])
    rd.add_argument("--out", required=True)
    rf = sub.add_parser("refs")
    rf.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "refs":
        from dipcast import config
        ar = pd.read_parquet(config.PROCESSED / "annual_returns.parquet")
        ref = references(ar, load_events(NINE))
        Path(a.out).write_text("# The regional shadow's two simple references (docs/REGIONAL-ROUTING-2026-11.md): spill-days "
                               "over days, 2024-25, UK local days,\n# from the EA start/stop files, written by "
                               "scripts/regional_shadow_read.py refs.\n" + ref.drop(columns="rate").to_csv(index=False))
        return
    rows = load_rows(a.db, read_scored(a.scored), a.end)
    res = read(rows, a.end, decision_counts(a.db, a.end, shadow_companies(a.db)), read_refs(a.refs) if a.refs else None)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    print(res["verdict"])


if __name__ == "__main__":
    main()
