"""ml-combined-v2 (docs/ML-COMBINED-V2-2026-12.md): a place's own record comes only from samples at least 7 local days
older than the forecast's; a row's own result and every later one cannot change its inputs or its chance; a place
with no record gets the pooled figures; the exported trees give scikit-learn's chance. Synthetic rows and synthetic
ERA5-Land files only."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "ml_combined"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ml_combined_v2 as V  # noqa: E402
from test_ml_combined import era5, rows  # noqa: E402


def rivers(**kw) -> pd.DataFrame:
    r = rows(**kw)
    return r[r["kind"] == "river"].reset_index(drop=True)


def hist(place: str, days: list[str], ecoli: list[float]) -> pd.DataFrame:
    t = pd.to_datetime(days).tz_localize("Europe/London")
    return pd.DataFrame({"bw_id": place, "sample_time": t, "ecoli": ecoli})


def target(place: str, day: str) -> pd.DataFrame:
    return pd.DataFrame({"bw_id": [place], "sample_time": pd.to_datetime([day]).tz_localize("Europe/London")})


def test_the_record_holds_samples_seven_local_days_older_and_no_newer():
    h = hist("p", ["2025-06-01 16:00", "2025-06-07 23:30", "2025-06-08 00:30"], [100.0, 10000.0, 20000.0])
    got = V.own_record(target("p", "2025-06-14 09:00"), h, (0.1, 2.0))
    # 7 June is 7 local days before 14 June and counts; 8 June is 6 days before and does not.
    assert np.exp(got["own_n"].iloc[0]) - 1 == pytest.approx(2)
    assert got["own_meanlog"].iloc[0] == pytest.approx((2.0 + 4.0 + 10 * 2.0) / 12)
    assert got["own_rate900"].iloc[0] == pytest.approx((1 + 10 * 0.1) / 12)
    assert V.LAG_DAYS == 7


def test_a_place_with_no_record_gets_the_pooled_figures():
    got = V.own_record(target("new", "2025-06-14 09:00"), hist("p", ["2025-05-01 10:00"], [500.0]), (0.2, 2.5))
    assert got.iloc[0].to_dict() == {"own_meanlog": 2.5, "own_recent": 2.5, "own_rate900": 0.2, "own_n": 0.0}


def test_recent_uses_the_last_ten_only():
    days = [f"2025-05-{d:02d} 10:00" for d in range(1, 21)]
    h = hist("p", days, [10.0] * 10 + [10000.0] * 10)
    got = V.own_record(target("p", "2025-06-30 10:00"), h, (0.0, 0.0))
    assert got["own_recent"].iloc[0] == pytest.approx(4.0 * 10 / 20)
    assert got["own_meanlog"].iloc[0] == pytest.approx((10 * 1.0 + 10 * 4.0) / 30)


def test_own_and_later_results_cannot_change_a_rows_record_or_chance(tmp_path):
    r = rivers(per=30)
    root = era5(tmp_path / "e")
    m = V.fit(r, root=root)
    t = r.iloc[[40]].copy()
    cut = V.local_day(t["sample_time"])[0] - V.LAG_DAYS
    late = V.local_day(r["sample_time"]) > cut
    assert late.any() and (~late).any()
    changed = r.copy()
    changed.loc[late, "ecoli"] = changed.loc[late, "ecoli"] * 50 + 5000
    a = V.own_record(t, r, m["pooled"])
    b = V.own_record(t, changed, m["pooled"])
    pd.testing.assert_frame_equal(a, b)
    assert V.predict(m, t, r)[0] == V.predict(m, t, changed)[0]
    earlier = r.copy()
    earlier.loc[~late & (r["bw_id"] == t["bw_id"].iloc[0]), "ecoli"] = 1.0
    assert not V.own_record(t, earlier, m["pooled"]).equals(a)   # the record does use older results


def test_outcomes_on_the_target_and_other_targets_change_nothing(tmp_path):
    r = rivers(per=30)
    m = V.fit(r, root=era5(tmp_path / "e"))
    t = r.iloc[50:70].copy()
    base = V.predict(m, t, r)
    noisy = t.assign(ecoli=1e6, log_ecoli=6.0, over=1, y=1.0)
    assert np.array_equal(V.predict(m, noisy, r), base)
    assert np.array_equal(V.predict(m, t.iloc[5:6], r), base[5:6])


def test_fit_is_deterministic_and_the_export_matches_sklearn(tmp_path):
    r = rivers(per=30)
    root = era5(tmp_path / "e")
    m1, m2 = V.fit(r, root=root), V.fit(r, root=root)
    p1, p2 = V.predict(m1, r, r), V.predict(m2, r, r)
    assert np.array_equal(p1, p2)
    exp = V.export(m1)
    assert np.max(np.abs(V.chance(exp, r, r, root=root) - p1)) < 1e-12
    noown = V.fit(r, groups=V.NOOWN, root=root)
    assert not any(c.startswith("own_") for c in noown["columns"])
    assert np.max(np.abs(V.chance(V.export(noown), r, r, root=root) - V.predict(noown, r, r))) < 1e-12


def test_it_refuses_a_v1_file_that_is_not_the_frozen_one():
    assert V.v1().CONFIG == {"max_depth": 3, "max_iter": 100, "min_samples_leaf": 30, "monotonic": True}
    assert V.V1_SHA.startswith("94d25fc4")


def test_conditions_tell_a_level_win_from_a_ranking_win():
    sys.path.insert(0, str(ROOT / "scripts" / "river_unseen"))
    import v2_read as R

    def s(c1, c2, c3):
        return {"differences": {"v2-production_deployed": {"brier": {"ci95": c1}, "level_matched": {"ci95": c2},
                                                           "rho": {"ci95": c3}}}}
    assert R.conditions(s([-0.03, -0.01], [-0.01, 0.004], [-0.02, 0.03]))["outcome"].startswith("C1 passes, C2 fails")
    both = R.conditions(s([-0.03, -0.01], [-0.02, -0.001], [0.01, 0.05]))
    assert both["outcome"].startswith("C1 and C2 pass") and both["C3_within_point_order"]
    assert R.conditions(s([-0.01, 0.002], [-0.02, -0.001], [0.01, 0.05]))["outcome"] == "C1 fails"
