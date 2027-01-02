"""What counting a spill whose monitor went offline would have changed (docs/OFFLINE-SPILLS-2026-12.md).

Replays the builds in the state's forecast_points as scripts/measure_missing_event_end.py does, with three rules:
  today    a spill with no end is counted only while the feed says it is running
  offline  as transport.spill_end, for monitors that are offline only (status -1)
  all      transport.spill_end as written: any spill lost sight of, offline or back with no end given

    DIPCAST_STATE=/path/state uv run python scripts/measure_offline_spills.py --out /path/out
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measure_missing_event_end import PRIMARY_FROM, group_builds, level_rank, prepare_history, spot_points, trace  # noqa: E402

RULES = ("today", "offline", "all")


def for_rule(ov: pd.DataFrame, rule: str) -> pd.DataFrame:
    """`ov` as spill_end should read it under `rule`: the start is hidden from it where the rule does not apply."""
    if rule == "all":
        return ov
    keep = ov["status"].eq(-1) if rule == "offline" else pd.Series(False, index=ov.index)
    return ov.assign(latest_event_start=ov["latest_event_start"].where(keep))


def state_at(h: pd.DataFrame, t: pd.Timestamp) -> pd.DataFrame:
    """Each site's row at the build at t: the one that began last, among those a poll was still to see (or had seen in
    the 15 minutes before). A monitor that drops out for an hour comes back with its old status start, so the row that
    began last can be the dropout, long over (SBB00986, 21 to 23 Dec 2026). With none, the one that began last."""
    x = h[h["begin"] <= t]
    x = x.assign(_open=x["fetched_at"] >= t - pd.Timedelta(minutes=15))
    return x.sort_values(["_open", "begin", "fetched_at"], kind="stable").drop_duplicates("site_id", keep="last").set_index("site_id")


def seen_at(on: pd.DataFrame, t: pd.Timestamp) -> pd.Series:
    """The last poll up to t that saw each site discharging. A history row keeps only the last poll that saw it, so one
    that began by t and was last seen after it counts as seen at t."""
    x = on[on["begin"] <= t]
    return x["fetched_at"].clip(upper=t).groupby(x["site_id"]).max()


def run(out: Path) -> dict:
    import duckdb

    from dipcast import config
    from dipcast.model.transport import live_now_risk, lost_spill, risk_label

    tr = trace(out)
    h = prepare_history(pd.read_parquet(config.state_read("live_history.parquet")))
    h = h[h["site_id"].isin(set(tr["site_id"]))]
    on = h[h["status"].eq(1)]
    con = duckdb.connect(str(config.state_read("dipcast.duckdb")), read_only=True)
    fp = con.sql("select issued_at, lat, lon, lead, now_risk, risk from forecast_points where lead in (0, 1)").df()
    con.close()
    fp["issued_at"] = pd.to_datetime(fp["issued_at"], utc=True)
    fp["spot"] = spot_points(fp, tr[["spot", "lat", "lon"]].drop_duplicates("spot"))
    fp = fp.dropna(subset=["spot"])
    l0 = fp[fp["lead"].eq(0)].drop(columns="lead").rename(columns={"risk": "today_risk"})
    l1 = fp[fp["lead"].eq(1)][["issued_at", "spot", "risk"]].rename(columns={"risk": "tomorrow_risk"})
    sb = l0.merge(l1, on=["issued_at", "spot"], how="left").drop_duplicates(["issued_at", "spot"])
    sb["build"] = group_builds(sb["issued_at"])
    tr = tr[tr["weight"] > 0].reset_index(drop=True)
    cols = ["status", "latest_event_start", "latest_event_end", "company"]
    res, spills = [], []
    for b, g in sb.groupby("build"):
        t = g["issued_at"].min()   # one clock per build: its places are issued within minutes of each other
        st = state_at(h, t)
        st["last_seen_spilling"] = pd.to_datetime(st.index.to_series().map(seen_at(on, t)), utc=True)
        ov = tr.join(st[[*cols, "last_seen_spilling"]], on="site_id")
        ov["status"] = pd.to_numeric(ov["status"], errors="coerce").fillna(-2)
        row = g.rename(columns={"now_risk": "prod_now"}).set_index("spot")
        for rule in RULES:   # the risk of each place from its own overflows, as live_now_risk combines them
            _, c = live_now_risk(for_rule(ov, rule), t)
            row[f"now_{rule}"] = 1 - (1 - c.clip(0, 1)).groupby(ov["spot"]).prod()
        res.append(row.dropna(subset=["now_today"]).reset_index())
        x = ov[lost_spill(ov) & (c.to_numpy() > 0) & ov["spot"].isin(g["spot"]).to_numpy()]
        spills.append(x.assign(build=b, issued_at=t, start=x["latest_event_start"])[
            ["build", "issued_at", "spot", "site_id", "company", "status", "start", "last_seen_spilling", "weight", "travel_h"]])
    df, sp = pd.concat(res, ignore_index=True), pd.concat(spills, ignore_index=True)
    df.to_parquet(out / "offline_builds.parquet", index=False)
    sp.to_parquet(out / "offline_spills.parquet", index=False)
    return summarise(df, sp, risk_label)


def summarise(df: pd.DataFrame, sp: pd.DataFrame, risk_label) -> dict:
    lab = lambda s: level_rank(s.map(risk_label))  # noqa: E731
    df = df.copy()
    df["lv_prod"] = lab(df["prod_now"].fillna(0))
    day = np.maximum(lab(df["today_risk"].fillna(0)), lab(df["tomorrow_risk"].fillna(0)))
    for rule in RULES:
        df[f"lv_{rule}"] = lab(df[f"now_{rule}"])
        df[f"head_{rule}"] = np.maximum(df[f"lv_{rule}"], day)
    out = {}
    for name, d in [("primary", df[df["issued_at"] >= PRIMARY_FROM]), ("all", df)]:
        same = (d["now_today"] - d["prod_now"]).abs() <= 0.005   # the replay gives the risk the site gave
        s = {"spot_builds": len(d), "same_risk_as_live": int(same.sum()), "builds": int(d["build"].nunique()), "spots": int(d["spot"].nunique()),
             "from": str(d["issued_at"].min()), "to": str(d["issued_at"].max()),
             "match_level": round(float((d["lv_today"] == d["lv_prod"])[d["prod_now"].notna()].mean()), 4)}
        for rule in RULES[1:]:
            diff = d[f"now_{rule}"] - d["now_today"]
            up, head = same & (d[f"lv_{rule}"] != d["lv_today"]), same & (d[f"head_{rule}"] != d["head_today"])
            s[rule] = {"risk_changed": int((same & (diff.abs() > 0.0005)).sum()), "diff_max": round(float(diff[same].max()), 3), "diff_min": round(float(diff[same].min()), 3),
                       "level_changed": int(up.sum()), "level_changed_builds": int(d.loc[up, "build"].nunique()),
                       "level_changed_days": int(d.loc[up, "issued_at"].dt.date.nunique()),
                       "level_changed_by_spot": d.loc[up, "spot"].value_counts().to_dict(),
                       "level_moves": {f"{a}->{b}": int(n) for (a, b), n in d[up].groupby(["lv_today", f"lv_{rule}"]).size().items()},
                       "headline_changed": int(head.sum()), "headline_raised_from_low": int((head & d["head_today"].eq(0)).sum()),
                       "headline_changed_by_spot": d.loc[head, "spot"].value_counts().to_dict()}
        q = sp[sp["issued_at"] >= d["issued_at"].min()]
        s["lost_spills"] = int(q.drop_duplicates(["site_id", "start"]).shape[0])
        s["lost_spills_by_company"] = q.drop_duplicates(["site_id", "start"])["company"].value_counts().to_dict()
        out[name] = s
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    s = run(a.out)
    (a.out / "summary.json").write_text(json.dumps(s, indent=1, default=str))
    print(json.dumps(s, indent=1, default=str))


if __name__ == "__main__":
    main()
