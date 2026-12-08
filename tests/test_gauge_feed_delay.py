"""The live rain gauge feed's delay log (src/dipcast/gauge_feed_delay.py)."""
import duckdb
import pandas as pd

from dipcast import gauge_feed_delay as g


def test_the_feed_is_read_by_station_reference_and_only_fifteen_minute_totals_count():
    m = "http://environment.data.gov.uk/flood-monitoring/id/measures/"
    feed = g.parse([{"measure": m + "E7050-rainfall-tipping_bucket_raingauge-t-15_min-mm", "dateTime": "2026-12-08T05:30:00Z"},
                    {"measure": m + "E7050-rainfall-tipping_bucket_raingauge-t-15_min-mm", "dateTime": "2026-12-08T05:45:00Z"},
                    {"measure": m + "E7050-rainfall-tipping_bucket_raingauge-t-1_h-mm", "dateTime": "2026-12-08T06:00:00Z"},
                    {"measure": m + "X1-level-stage-i-15_min-m", "dateTime": "2026-12-08T06:00:00Z"}])
    assert feed == {"E7050": pd.Timestamp("2026-12-08T05:45:00Z")}


def test_one_row_a_gauge_once_a_day_after_six_and_no_request_otherwise(tmp_path):
    db = tmp_path / "state.duckdb"
    gauges = g.gauges()
    assert len(gauges) == 123 and len({s for s, _ in gauges}) == 123 and sum(not r for _, r in gauges) == 8
    ref = next(r for _, r in gauges if r)
    calls = []

    def fetch():
        calls.append(1)
        return {ref: pd.Timestamp("2026-12-08T05:45:00Z")}

    assert g.log_day(pd.Timestamp("2026-12-08T05:59:00Z"), "v", db, fetch)["state"] == "before 06:00" and not calls
    out = g.log_day(pd.Timestamp("2026-12-08T06:20:00Z"), "v", db, fetch)
    assert out["state"] == "ok" and out["rows"] == 123 and out["in_feed"] >= 1 and out["median_lag_min"] == 35.0
    assert g.log_day(pd.Timestamp("2026-12-08T09:00:00Z"), "v", db, fetch)["state"] == "done today" and len(calls) == 1
    assert g.log_day(pd.Timestamp("2027-10-01T09:00:00Z"), "v", db, fetch)["state"] == "ended" and len(calls) == 1
    con = duckdb.connect(str(db), read_only=True)
    states = dict(con.execute(f"SELECT state, count(*) FROM {g.TABLE} GROUP BY 1").fetchall())
    con.close()
    assert states["no reference"] == 8 and states["ok"] >= 1 and sum(states.values()) == 123


def test_a_failed_request_is_an_error_entry_and_never_raises(tmp_path):
    def boom():
        raise RuntimeError("no answer")
    out = g.log_day(pd.Timestamp("2026-12-08T07:00:00Z"), "v", tmp_path / "s.duckdb", boom)
    assert out == {"state": "error", "rows": 0, "error": "no answer"}
