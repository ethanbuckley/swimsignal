"""ML-COMBINED (docs/ML-COMBINED-2026-12.md): the candidate uses issue-time inputs only. Rain after a window's end
cannot change a feature, a thin window is missing and never zero, outcome and post-season columns cannot change a
prediction, a training row's site figures leave out its own season, and one row's prediction does not depend on the
other rows scored with it. Synthetic rows and synthetic ERA5-Land files only: the bench rows live outside git."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "backtest_bench"))
_spec = importlib.util.spec_from_file_location(
    "ml_combined_v1", ROOT / "scripts" / "backtest_bench" / "candidates" / "ml_combined_v1.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

SITES = [("bw0", 54.30, -3.00, "lake"), ("bw1", 51.50, -0.20, "lake"), ("bw2", 52.00, -1.00, "river"),
         ("bw3", 53.40, -1.50, "river")]


def era5(root: Path, years=(2024, 2025), rain=None) -> Path:
    """Hourly files for every site cell, labelled at the end of each hour, 0.2 mm an hour unless `rain` changes it."""
    root.mkdir(parents=True, exist_ok=True)
    for _, lat, lon, _ in SITES:
        for y in years:
            t = pd.date_range(f"{y}-01-01 00:00", f"{y}-12-31 23:00", freq="h", tz="UTC")
            v = np.full(len(t), 0.2)
            if rain is not None:
                v = rain(t, v)
            pd.DataFrame({"time": t, "precip_mm": v}).to_parquet(
                root / f"archive_{C.cell_of(lat, lon)}_{y}.parquet", index=False)
    return root


def rows(per=40, seed=0, seasons=(2024, 2025)) -> pd.DataFrame:
    from dipcast.model.ecoli import features
    rng = np.random.default_rng(seed)
    out = []
    for bw, lat, lon, kind in SITES:
        for s in seasons:
            t = pd.Series(pd.date_range(f"{s}-05-10 11:00", periods=per, freq="3D", tz="Europe/London"))
            n = len(t)
            r48, r24, risk = rng.gamma(1.0, 5.0, n), rng.gamma(1.0, 2.5, n), rng.uniform(0, 0.3, n)
            lake = float(kind == "lake")
            X = features(r48, r24, risk, np.full(n, lake), t)
            log_e = 2.0 + 0.5 * X["lrain48"] + (0 if lake else 0.8) + rng.normal(0, 0.6, n)
            ecoli = np.round(10 ** log_e)
            d = pd.DataFrame({"bw_id": bw, "name": bw, "kind": kind, "lat": lat, "lon": lon, "sample_time": t,
                              "season": s, "ecoli": ecoli, "log_ecoli": np.log10(np.clip(ecoli, 1, None)),
                              "over": (ecoli > 900).astype(int), "ecoli_qual": "=", "upstream": 0 if lake else 12,
                              "sm": np.nan if lake else rng.uniform(0.15, 0.4, n),
                              "prev_over_3d": rng.integers(0, 2, n).astype(float)})
            out.append(pd.concat([d, X], axis=1))
    return pd.concat(out, ignore_index=True)


def test_window_ends_seven_days_before_the_sample_day():
    st = pd.Series(pd.to_datetime(["2025-06-20 11:00"]).tz_localize("Europe/London"))
    for n in C.WET_DAYS:
        start, end = C.window_bounds(st, n)
        assert end.iloc[0] == pd.Timestamp("2025-06-14 00:00", tz="Europe/London")   # covers through 13 June
        assert start.iloc[0] == end.iloc[0] - pd.Timedelta(days=n)
        assert st.iloc[0] - end.iloc[0] > pd.Timedelta(days=6)
    assert C.WET_LAG_DAYS == 7


def test_rain_after_the_window_cannot_change_a_feature(tmp_path):
    r = rows(per=5)
    base = C.wet_weeks(r, era5(tmp_path / "a"))
    # A flood in every hour after each sample's window end, up to and after the sample itself.
    ends = C.window_bounds(pd.to_datetime(r["sample_time"]), 7)[1].min()

    def flood(t, v):
        v = v.copy()
        v[t > ends] = 50.0
        return v
    wet = C.wet_weeks(r, era5(tmp_path / "b", rain=flood))
    first = C.window_bounds(pd.to_datetime(r["sample_time"]), 7)[1] == ends
    pd.testing.assert_frame_equal(base[first.to_numpy()], wet[first.to_numpy()])
    # Rain inside the window does change it (the check above is not vacuous).

    def inside(t, v):
        v = v.copy()
        v[(t > ends - pd.Timedelta(days=3)) & (t <= ends)] = 5.0
        return v
    wet2 = C.wet_weeks(r, era5(tmp_path / "c", rain=inside))
    assert (wet2[first.to_numpy()]["wet7"] > base[first.to_numpy()]["wet7"]).all()


def test_window_is_the_sum_of_its_hours(tmp_path):
    r = rows(per=3).iloc[:1]
    wet = C.wet_weeks(r, era5(tmp_path / "a"))
    for n in C.WET_DAYS:
        assert wet[f"wet{n}"].iloc[0] == pytest.approx(np.log1p(0.2 * 24 * n))


def test_a_thin_window_is_missing_never_zero(tmp_path):
    r = rows(per=3).iloc[:1]
    start, end = C.window_bounds(pd.to_datetime(r["sample_time"]), 7)

    def gap(t, v):
        v = v.copy()
        v[(t > start.iloc[0]) & (t <= start.iloc[0] + pd.Timedelta(days=2))] = np.nan   # 2 of 7 days missing
        return v
    wet = C.wet_weeks(r, era5(tmp_path / "a", rain=gap))
    assert np.isnan(wet["wet7"].iloc[0])
    assert not np.isnan(wet["wet30"].iloc[0])   # 2 of 30 days missing leaves 93%
    none = C.wet_weeks(r, tmp_path / "empty")
    assert none.isna().all().all()


def test_outcomes_and_post_season_columns_cannot_change_a_prediction(tmp_path):
    root = era5(tmp_path / "a")
    d = rows()
    tr, te = d[d["season"] == 2024], d[d["season"] == 2025].reset_index(drop=True)
    m = C.fit(tr, root=root)
    blind = te.drop(columns=["ecoli", "log_ecoli", "over", "ecoli_qual"])
    p = C.predict(m, blind)["p900"]
    rng = np.random.default_rng(1)
    noisy = blind.assign(ecoli=rng.integers(0, 10**5, len(te)), log_ecoli=rng.normal(3, 1, len(te)),
                         over=rng.integers(0, 2, len(te)), ecoli_qual="=", classification="Poor",
                         discountable="true", abnormal_weather=True, prior_reads="x")
    np.testing.assert_array_equal(p, C.predict(m, noisy)["p900"])
    assert not set(C.features_for(("P", "S", "L", "W"))) & C.FORBIDDEN
    assert m["columns"] == C.features_for(C.GROUPS)


def test_one_rows_prediction_does_not_depend_on_the_others(tmp_path):
    root = era5(tmp_path / "a")
    d = rows()
    tr, te = d[d["season"] == 2024], d[d["season"] == 2025].reset_index(drop=True)
    m = C.fit(tr, root=root)
    blind = te.drop(columns=["ecoli", "log_ecoli", "over", "ecoli_qual"])
    full = C.predict(m, blind)["p900"]
    part = C.predict(m, blind.iloc[::7].reset_index(drop=True))["p900"]
    np.testing.assert_allclose(full[::7], part)
    again = C.predict(C.fit(tr, root=root), blind)["p900"]
    np.testing.assert_array_equal(full, again)   # deterministic


def test_training_site_figures_leave_out_their_own_season():
    d = rows(per=10)
    d.loc[(d["bw_id"] == "bw0") & (d["season"] == 2024), "ecoli"] = 5000   # all over 900 in 2024
    d.loc[(d["bw_id"] == "bw0") & (d["season"] == 2025), "ecoli"] = 20     # none in 2025
    d["log_ecoli"] = np.log10(d["ecoli"])
    s = C.site_out_of_season(d)
    rest25 = d[d["season"] == 2025]
    p0 = float((rest25["ecoli"] > 900).mean())
    want = (0 + C.SHRINK_M * p0) / (10 + C.SHRINK_M)   # 2024 rows see only 2025's record: none over
    got = s.loc[(d["bw_id"] == "bw0") & (d["season"] == 2024), "site_rate900"]
    assert got.unique().tolist() == [pytest.approx(want)]
    tab, pooled = C.site_table(d)
    assert tab.loc["bw0", "site_rate900"] == pytest.approx((10 + C.SHRINK_M * pooled[0]) / (20 + C.SHRINK_M))


def _shadow():
    spec = importlib.util.spec_from_file_location("ml_combined_shadow", ROOT / "scripts" / "ml_combined" / "shadow.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_exported_trees_give_sklearns_chance(tmp_path):
    S = _shadow()
    root = era5(tmp_path / "a")
    d = rows()
    m = C.fit(d[d["season"] == 2024], root=root)
    te = d[d["season"] == 2025].reset_index(drop=True)
    te.loc[te.index[::5], "logit_risk"] = np.nan   # missing values take the learned branch in both
    blind = te.drop(columns=["ecoli", "log_ecoli", "over", "ecoli_qual"])
    want = C.predict(m, blind)["p900"]
    got = S.chance(S.export_model(m), te, C.wet_weeks(te, root))
    np.testing.assert_allclose(got, want, rtol=0, atol=1e-12)


def test_shadow_falls_back_to_production_when_an_input_is_missing(tmp_path):
    S = _shadow()
    root = era5(tmp_path / "a")
    d = rows()
    exp = S.export_model(C.fit(d[d["season"] == 2024], root=root))
    te = d[d["season"] == 2025].head(4).reset_index(drop=True)
    wet = C.wet_weeks(te, root)
    wet.loc[1, "wet30"] = np.nan
    te.loc[2, "lrain48"] = np.nan
    end = C.window_bounds(pd.to_datetime(te["sample_time"]), 7)[1]
    recs = S.records(exp, te, wet, np.full(4, 0.2), "2027-05-01T05:00:00Z", end)
    assert [r["used"] for r in recs] == ["model", "production", "production", "model"]
    assert recs[1]["p_model"] is None and recs[1]["fallback_reason"] == ["wet30"]
    assert recs[2]["fallback_reason"] == ["lrain48"]
    assert all(r["p_production"] == 0.2 and r["version"] == "ml-combined-v1" for r in recs)
    path = S.append(tmp_path / "state", recs)
    assert path.parent == tmp_path / "state" and len(path.read_text().splitlines()) == 4
