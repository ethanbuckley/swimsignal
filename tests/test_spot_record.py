import json

import pandas as pd

from dipcast import spot_record


def _rows(spot: str, n: int, high: int, lead: int = 1, start: str = "2026-10-01") -> pd.DataFrame:
    """n days at one spot, the first `high` of them High as observed and as forecast."""
    index = [0.9] * high + [0.1] * (n - high)
    return pd.DataFrame({"spot_id": spot, "day": pd.date_range(start, periods=n), "lead": lead,
                         "forecast": index, "observed": index, "climatology": 0.2})


def test_counts_need_enough_days_on_both_sides():
    rows = pd.concat([_rows("few", 40, spot_record.MIN_EACH - 1), _rows("enough", 40, spot_record.MIN_EACH),
                      _rows("enough", 40, 40, lead=0)])
    spots = spot_record.summarise(rows)["spots"]
    assert "hits" not in spots["few"] and spots["few"]["high_days"] == spot_record.MIN_EACH - 1
    assert (spots["enough"]["hits"], spots["enough"]["misses"], spots["enough"]["false_alarms"]) == (10, 0, 0)
    assert spots["enough"]["days_checked"] == 40, "only the day-before rows count"


def test_the_high_line_and_unchecked_days():
    rows = _rows("a", 3, 0)
    rows["forecast"] = [0.395, 0.394, 0.5]   # 39.5 rounds to 40
    rows["observed"] = [0.1, 0.1, None]
    r = spot_record._record(rows)
    assert (r["days_forecast"], r["days_checked"], r["high_days"]) == (3, 2, 0)
    assert bool(spot_record._high(pd.Series([0.395]))[0]) and not spot_record._high(pd.Series([0.394]))[0]


def test_summer_2027_is_left_out():
    rows = _rows("a", 20, 0, start="2027-04-21")   # ten days before the window and ten inside it
    out = spot_record.summarise(rows)
    assert out["held_back"] and out["spots"]["a"]["days_checked"] == 10 and out["spots"]["a"]["last_day"] == "2027-04-30"


def test_write_and_withdraw(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "verification_spots_live.csv").write_text("# credits\n" + _rows("a", 5, 1).to_csv(index=False))
    assert spot_record.write(tmp_path, pd.Timestamp("2026-12-22T00:00Z"), {"x": "y"}) == 1
    out = json.loads((data / "spot_record.json").read_text())
    assert out["spots"]["a"]["summer_days"] == 0 and out["credits"] == {"x": "y"}
    (data / "verification_spots_live.csv").unlink()
    assert spot_record.write(tmp_path, pd.Timestamp("2026-12-22T00:00Z"), {}) is None
    assert not (data / "spot_record.json").exists()
