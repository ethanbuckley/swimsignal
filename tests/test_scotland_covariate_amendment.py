"""docs/SCOTLAND-COVARIATE-AMENDMENT-2026-11.md: from 1 January 2027 Scottish forecasts keep the latest return year held
instead of falling to defaults; nothing changes while the year before is held."""

import pandas as pd
import pytest

from dipcast import config
from dipcast.ingest import sw_covariates as swc


def table(rows):
    return pd.DataFrame(rows, columns=["site_id", "year", "spills", "lta_spills", "spill_hours", "edm_operational_pct", "lta_basis"])


def test_while_the_year_before_is_held_nothing_changes():
    cov = table([("A", 2025, 10, 9.0, 50.0, 99.0, "x"), ("B", 2024, 4, 5.0, 20.0, 90.0, "x"), ("B", 2025, None, None, None, None, "x")])
    got, held = swc.covariates_live(cov, 2026)
    assert held is None
    pd.testing.assert_frame_equal(got, swc.covariates_for(cov, 2026))
    assert list(got["site_id"]) == ["A"], "B has no 2025 count: default fill, as before"


def test_with_no_return_for_the_year_before_each_overflow_keeps_its_latest():
    cov = table([("A", 2025, 10, 9.0, 50.0, 99.0, "x"), ("B", 2024, 4, 5.0, 20.0, 90.0, "x"), ("B", 2025, None, None, None, None, "x")])
    assert swc.covariates_for(cov, 2027).empty, "the old rule: everything falls to defaults"
    got, held = swc.covariates_live(cov, 2027)
    assert held == 2025 and set(got["year"]) == {2027}
    assert got.set_index("site_id").loc["A", "lta_spills"] == 9.0 and got.set_index("site_id").loc["B", "lta_spills"] == 5.0


def test_on_the_committed_table_january_uses_the_same_values_as_now():
    p = config.PROCESSED / "sw_covariates.parquet"
    if not p.exists():
        pytest.skip("no committed Scottish covariate table in this checkout")
    cov = pd.read_parquet(p)
    now, held_now = swc.covariates_live(cov, 2026)
    jan, held_jan = swc.covariates_live(cov, 2027)
    assert held_now is None and held_jan == 2025
    a, b = now.drop(columns="year").set_index("site_id").sort_index(), jan.drop(columns="year").set_index("site_id").sort_index()
    pd.testing.assert_frame_equal(a.loc[a.index.intersection(b.index)], b.loc[a.index.intersection(b.index)])
    assert len(jan) >= len(now)


def test_the_shadow_path_uses_it_and_says_so():
    import inspect

    from dipcast import scottish_shadow
    src = inspect.getsource(scottish_shadow)
    assert "covariates_live(pd.read_parquet(p), year)" in src
    assert 'f"sw{held}-latest" if held else f"sw{year - 1}"' in src
