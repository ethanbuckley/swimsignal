"""SAT-SKY (docs/SAT-SKY-LAKE-TEMP-2026-12.md): the pure pieces, offline."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "sat_sky_lake"))

import sky  # noqa: E402


def test_grid_places_windermere_in_h17v03():
    t, r, c = sky.tile_of(*sky.global_cell(54.38, -2.95))
    assert t == "h17v03" and 0 <= r < 1200 and 0 <= c < 1200
    assert sky.tile_of(*sky.global_cell(52.6, 1.3))[0] == "h18v03"      # Norfolk is east of the meridian


def test_grid_matches_tile_corner():
    # the h17v03 north-west corner is x = -1,111,950.5 m, y = 6,671,703.1 m (the tile's own transform)
    y = 6671703.118599 - 0.5 * sky.CELL_M
    lat = np.degrees(y / sky.R)
    lon = np.degrees((-1111950.519767 + 0.5 * sky.CELL_M) / (sky.R * np.cos(np.radians(lat))))
    assert sky.tile_of(*sky.global_cell(lat, lon)) == ("h17v03", 0, 0)


def test_box_is_seven_by_seven_and_centred():
    b = sky.box_cells(100, 200)
    assert len(b) == 49 and (100, 200) in b and min(r for r, _ in b) == 97 and max(c for _, c in b) == 203


def test_clear_share_counts_bits():
    assert list(sky.clear_share(np.array([0, 1, 3, 255], np.uint8))) == [0.0, 0.125, 0.25, 1.0]


def test_usable_waits_eight_days_after_the_last_day():
    starts = [date(2020, 6, 1), date(2020, 6, 9), date(2020, 6, 17)]
    # 9 June composite ends 16 June: usable from 24 June, not on 23 June
    assert sky.usable(starts, date(2020, 6, 23)) == [date(2020, 6, 1)]
    assert sky.usable(starts, date(2020, 6, 24)) == [date(2020, 6, 9), date(2020, 6, 1)]
    assert sky.usable(starts, date(2020, 8, 30)) == []                 # older than 40 days: not used


def test_last_composite_of_a_year_stops_on_31_december():
    assert sky.composite_days(date(2020, 12, 26))[1] == date(2020, 12, 31)


def test_holding_takes_the_composite_holding_the_day():
    starts = [date(2020, 6, 1), date(2020, 6, 9), date(2020, 6, 17)]
    assert sky.holding(starts, date(2020, 6, 12)) == [date(2020, 6, 9), date(2020, 6, 1)]
    assert sky.holding(starts, date(2020, 5, 1)) == []


def test_sky_features_missing_and_present():
    d = date(2020, 6, 30)
    vals = {date(2020, 6, 9): 0.5, date(2020, 6, 1): 0.25}
    f = sky.sky_features([date(2020, 6, 9), date(2020, 6, 1)], d, vals.get)
    assert f == {"sky8": 0.5, "sky16": 0.375, "sky_age": 14.0}
    g = sky.sky_features([date(2020, 6, 9), date(2020, 5, 24)], d, vals.get)
    assert g["sky8"] == 0.5 and np.isnan(g["sky16"])                   # second composite missing: sky16 missing
    assert np.isnan(sky.sky_features([], d, vals.get)["sky8"])


def test_placebo_year_wraps_and_never_returns_the_same_year():
    ys = [sky.placebo_year(y) for y in range(2000, 2026)]
    assert sorted(ys) == list(range(2000, 2026)) and all(a != b for a, b in zip(ys, range(2000, 2026)))
    assert sky.placebo_year(2013) == 2000 and sky.placebo_year(2000) == 2013


def test_boot_diff_sign_and_identity():
    e = np.array([1.0, -1.0, 2.0, -2.0])
    g = np.array(["a", "a", "b", "b"])
    r = sky.boot_diff(e / 2, e, g, draws=200)
    assert r["diff"] < 0 and r["hi"] < 0
    same = sky.boot_diff(e, e, g, draws=50)
    assert same == {"diff": 0.0, "lo": 0.0, "hi": 0.0}


def test_decide():
    good = {"diff": -0.08, "lo": -0.12, "hi": -0.03}
    small = {"diff": -0.02, "lo": -0.04, "hi": -0.005}
    across = {"diff": -0.08, "lo": -0.15, "hi": 0.01}
    assert sky.decide(good, good).startswith("adds information; worth")
    assert sky.decide(small, small).startswith("adds information; too small")
    assert sky.decide(good, across).startswith("null")                  # must beat the placebo too
    assert sky.decide(across, good).startswith("null")


# --- amendment A2 ------------------------------------------------------------------------------------------------------

import amend_a2  # noqa: E402


def test_day_bits_little_endian():
    assert list(amend_a2.day_bits(np.array([1], np.uint8))[0]) == [1, 0, 0, 0, 0, 0, 0, 0]
    assert list(amend_a2.day_bits(np.array([128], np.uint8))[0]) == [0, 0, 0, 0, 0, 0, 0, 1]


def test_window_share_uses_only_days_before_the_reading():
    starts = [date(2020, 6, 1), date(2020, 6, 9)]
    seen = []

    def val(s, i):
        seen.append(s + timedelta(days=i))
        return 1.0 if s == date(2020, 6, 9) else 0.0
    d = date(2020, 6, 12)
    v = amend_a2.window_share(starts, d, (1, 7), val)       # 5 to 11 June: 4 days of the first composite, 3 of the next
    assert abs(v - 3 / 7) < 1e-12 and max(seen) == date(2020, 6, 11) and min(seen) == date(2020, 6, 5)
    assert np.isnan(amend_a2.window_share(starts, d, (1, 14), val))      # 29 May has no composite: missing


def test_window_lags_for_the_wait_arm():
    assert amend_a2.WINDOWS["L"] == [(4, 6), (4, 10), (4, 17)] and amend_a2.WINDOWS["Q"][0] == (1, 3)


def test_results_file_matches_the_record():
    import json
    f = ROOT / "data" / "research" / "sat_sky_lake.v1.json"
    d = json.loads(f.read_text())
    doc = (ROOT / "docs" / "SAT-SKY-LAKE-TEMP-2026-12.md").read_text()
    assert d["verdict"] == sky.decide(d["s_minus_b"], d["s_minus_p"]) == "null for this form: archived"
    assert d["test"] == {"rows": 6831, "waters": 463} and "6,831 test rows at 463 waters" in doc
    assert f"{d['s_minus_b']['diff']:+.3f}".replace("+", "") in doc.replace("+", "")
    a2 = d["amendment_a2_exploratory"]
    assert a2["label"].startswith("amendment A2: post-hoc") and a2["l_minus_b"]["lo"] < 0 < a2["l_minus_b"]["hi"]
    assert not any(k in json.dumps(d) for k in ("temp\": [", "AN-", "wb_id"))               # no row-level values


def test_a3_windows_end_two_and_three_days_before():
    import amend_a3
    assert amend_a3.WINDOWS == {"D2": [(2, 4), (2, 8), (2, 15)], "D3": [(3, 5), (3, 9), (3, 16)]}
    assert all(lo >= 2 for lo, _ in amend_a3.WINDOWS["D2"]) and all(hi - lo in (2, 6, 13) for lo, hi in amend_a3.WINDOWS["D3"])


def test_sun_toa_and_clearness_window():
    from datetime import date
    import sun
    # TOA near 54N at midsummer is about 41 MJ/m2, near the equinox about 22
    assert 40 < sun.toa_mj(54.0, date(2020, 6, 21)) < 43
    assert 20 < sun.toa_mj(54.0, date(2020, 3, 20)) < 24
    d = date(2020, 6, 15)
    ser = {d - __import__("datetime").timedelta(days=i): sun.toa_mj(54.0, d - __import__("datetime").timedelta(days=i)) / 2
           for i in range(1, 15)}
    assert abs(sun.window_mean(ser, d, 14, 54.0) - 0.5) < 1e-9
    ser[d] = 999.0                      # the reading day itself is never used
    assert abs(sun.window_mean(ser, d, 3, 54.0) - 0.5) < 1e-9
    del ser[d - __import__("datetime").timedelta(days=14)]
    assert sun.window_mean(ser, d, 14, 54.0) != sun.window_mean(ser, d, 14, 54.0)   # NaN when a day is missing


def test_sun_cell_weight_placebo():
    import sun
    assert sun.cell(54.37, -3.07) == (54.35, -3.05)
    assert sun.cell(54.30, -3.00) == (54.35, -2.95)
    assert abs(sun.weight(1, 169, 25) - 25 * 1.2071) < 0.01
    assert sun.weight(1, 10, 3) == 3.0
    assert [sun.placebo_year(y) for y in (2017, 2021, 2022, 2025)] == [2021, 2025, 2017, 2020]
    assert all(sun.placebo_year(y) != y for y in sun.YEARS)


def test_strict_daily_sums_local_day_and_missing_hour():
    import sun_strict
    t = [f"2024-06-01T{h:02d}:00" for h in range(24)] + [f"2024-06-02T{h:02d}:00" for h in range(24)]
    v = [100.0] * 24 + [100.0] * 23 + [None]
    s = sun_strict.daily_sums(t, v)
    from datetime import date
    assert abs(s[date(2024, 6, 1)] - 100 * 24 * 3600 / 1e6) < 1e-9
    assert s[date(2024, 6, 2)] != s[date(2024, 6, 2)]      # any missing hour makes the day missing
    assert sun_strict.VAR == "shortwave_radiation_previous_day1"
