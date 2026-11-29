"""The overflow ledger's gap diagnosis (docs/OVERFLOW-LEDGER-GAP-2026-11.md): the gap read from the season file with
its definitions unchanged, the company table, the top-overflow share, how a usable record reached its count, timing
agreement and monitor offline hours, on made-up rows; and the committed season file's own Thames 2025 figures."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ledger_gap as lg  # noqa: E402


def _doc():
    """A made-up season file: three overflows, two companies; the third has no usable record."""
    return {"companies": ["A Water", "B Water"],
            "overflows": {"site_id": ["a1", "a2", "b1"], "company": [0, 0, 1]},
            "seasons": {"2025": {"source": ["recorded", "recorded", "modelled"], "spill_days": [2, 0, None],
                                 "expected_days": [5.0, 1.5, 9.0]}}}


def test_the_gap_is_recorded_minus_expected_over_usable_records_only():
    df = lg.gap_frame(_doc(), "2025")
    assert list(df["site_id"]) == ["a1", "a2"]          # b1 has no usable record: left out, never counted as 0
    assert list(df["gap"]) == [-3.0, -1.5]


def test_company_table_splits_net_gap_into_shortfall_and_excess():
    df = pd.DataFrame({"company": ["A", "A", "A", "B"], "recorded": [0.0, 4.0, 1.0, 6.0],
                       "expected": [3.0, 2.0, 1.0, 2.0]})
    df["gap"] = df["recorded"] - df["expected"]
    t = lg.company_table(df)
    assert t.loc["A", "gap"] == -1.0 and t.loc["A", "shortfall"] == -3.0 and t.loc["A", "excess"] == 2.0
    assert t.loc["B", "ratio"] == 3.0
    assert t.loc["A", "share_of_shortfall"] == 1.0
    assert t["share_of_excess"].sum() == pytest.approx(1.0)
    assert list(t.index) == ["A", "B"]                  # most negative net gap first


def test_top_share_counts_only_the_side_asked_for():
    gaps = [-6, -3, -1, 4, 0]
    assert lg.top_share(gaps, 1) == pytest.approx(0.6)
    assert lg.top_share(gaps, 2) == pytest.approx(0.9)
    assert lg.top_share(gaps, 10) == pytest.approx(1.0)
    assert lg.top_share(gaps, 1, sign=1) == pytest.approx(1.0)
    assert lg.top_share([1, 2], 1) == 0.0               # no shortfall at all


def test_record_class():
    got = lg.record_class([3, 0, 0, 0], [5, 0, 7, 0], [4, 0, 6, 2])
    assert list(got) == ["season days", "no event, return 0", "events outside the season only",
                         "events outside the season only"]


def test_daily_agreement_separates_timing_from_level():
    e = np.array([0.1, 5.0, 0.2, 3.0, 0.1])
    r = e / 4                                           # right days, a quarter of the level
    a = lg.daily_agreement(r, e, top=2)
    assert a["corr"] == pytest.approx(1.0)
    assert a["top_days_recorded"] == pytest.approx(2.0) and a["top_days_expected"] == pytest.approx(8.0)
    assert a["rest_recorded"] + a["top_days_recorded"] == pytest.approx(r.sum(), abs=0.1)
    assert lg.daily_agreement(np.zeros(5), e)["corr"] is None


def test_offline_hours_clips_to_the_window_and_closes_open_spells():
    t = lambda s: pd.Timestamp(s, tz="UTC")   # noqa: E731
    al = pd.DataFrame({"location": ["x", "x", "x", "y", "z"],
                       "kind": ["offline start", "offline stop", "offline start", "offline stop", "start"],
                       "time": [t("2025-05-14 12:00"), t("2025-05-15 06:00"), t("2025-05-16 00:00"),
                                t("2025-05-15 03:00"), t("2025-05-15 01:00")]})
    h = lg.offline_hours(al, t("2025-05-15"), t("2025-05-17"))
    assert h["x"] == pytest.approx(6 + 24)              # 6 h inside the window, then open to the window's end
    assert h["y"] == pytest.approx(3)                   # a stop with no start counts from the window's start
    assert "z" not in h.index                           # a discharge alert is not an offline spell


def test_the_committed_season_file_gives_the_record_s_thames_2025_figures():
    doc = json.loads(lg.SEASON_FILE.read_text())
    df = lg.gap_frame(doc, "2025")
    t = lg.company_table(df)
    th = t.loc[lg.THAMES]
    assert (th["usable"], th["recorded"]) == (189, 136)
    assert th["expected"] == pytest.approx(744.55, abs=0.05)
    cmp = doc["comparison"]["2025"]["by_company"][lg.THAMES]   # the season run's own figure, unchanged
    assert round(th["ratio"], 2) == cmp["ratio"] == 0.18
    assert round(lg.top_share(df[df["company"] == lg.THAMES]["gap"], 10), 3) == 0.149
