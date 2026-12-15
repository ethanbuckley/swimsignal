"""The published lake range log (lake_range.log_published, docs/VERIFICATION-ARCHIVE-2026-12.md "Published lake
ranges"): what a lake spot's page shows, kept apart from the shadow table, which holds the frozen rule's own figures.
At Waterhead the page shows Windermere's own level while the shadow table logs the average lake. Made-up rain only."""

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from dipcast import lake_range as lr
from dipcast import verification_archive as va
from dipcast.model.ecoli import features

ROOT = Path(__file__).resolve().parents[1]
WATERHEAD = (54.41897, -2.96235)
ISSUED = pd.Timestamp("2027-07-15T05:30:00Z")


def _days(r48):
    days = pd.date_range("2027-07-15", periods=len(r48), tz="Europe/London")
    X = features(r48, [0.0] * len(r48), [0.01] * len(r48), [1.0] * len(r48), list(days))
    return days, X


def _rows(days, shown):
    """The page's day rows, built as forecast_point builds them."""
    rows = []
    for j, d in enumerate(days):
        rows.append({"date": d.date().isoformat(),
                     "ecoli_range": ({**{k: lr.sig2(shown[k][j]) for k in ("low", "median", "high")},
                                      **lr.compared(shown, j, d)} if np.isfinite(shown["median"][j]) else None)})
    return rows


def _read(db, table):
    con = duckdb.connect(str(db))
    try:
        return con.execute(f"SELECT * FROM {table} ORDER BY target_day").df()
    finally:
        con.close()


def test_waterhead_logs_the_published_range_not_the_average_lake(tmp_path):
    days, X = _days([5.0, 12.0, float("nan")])
    ranges = lr.ranges(*WATERHEAD, X)
    shown = lr.shown(*WATERHEAD, X, ranges)
    rows = _rows(days, shown)
    db = tmp_path / "state.duckdb"
    assert lr.log_published(ISSUED, *WATERHEAD, rows, shown, "v", db) == 3
    got = _read(db, lr.PUBLISHED_TABLE)
    assert list(got["spot_id"].unique()) == ["osm-windermere-waterhead"]
    assert (got["basis"] == lr.SAME_LAKE_BASIS).all() and got["bw_id"].isna().all()
    assert got["lake_sites"].iloc[0].count(",") == 3
    for j in range(2):   # exactly the page's figures, not the shadow table's
        for k in ("low", "median", "high"):
            assert got[k].iloc[j] == rows[j]["ecoli_range"][k]
        assert got["median"].iloc[j] != lr.sig2(ranges["median"][j])
    assert list(got["shown"]) == [True, True, False]          # a missing input: the page says "Not estimated"
    assert got["median"].isna().iloc[2]
    con = duckdb.connect(str(db))
    assert not con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
                           [lr.TABLE]).fetchall()[0][0], "the shadow table is not touched"
    con.close()


def test_a_sampled_lake_logs_usual_and_direction_as_published(tmp_path):
    s = lr.model()["sites"]["ukd1203-45625"]
    days, X = _days([5.0, 30.0])
    shown = lr.shown(s["lat"], s["lon"], X, lr.ranges(s["lat"], s["lon"], X))
    rows = _rows(days, shown)
    db = tmp_path / "state.duckdb"
    lr.log_published(ISSUED, s["lat"], s["lon"], rows, shown, "v", db)
    got = _read(db, lr.PUBLISHED_TABLE)
    assert got["spot_id"].isna().all() and (got["bw_id"] == "ukd1203-45625").all()
    for j in range(2):
        assert got["usual"].iloc[j] == rows[j]["ecoli_range"].get("usual")
        assert got["direction"].iloc[j] == rows[j]["ecoli_range"].get("direction")


def test_the_forecast_logs_what_it_publishes_and_still_logs_the_shadow():
    src = (ROOT / "src" / "dipcast" / "model" / "forecast.py").read_text()
    assert "lake_range.log_published(now, lat, lon, day_rows, shown, version)" in src
    assert "lake_range.log_shadow(now, lat, lon, days, r48, r24, risk, ranges, version)" in src


def test_the_archive_copies_published_ranges_as_production_under_a_seal(tmp_path):
    days, X = _days([5.0, 12.0])
    shown = lr.shown(*WATERHEAD, X, lr.ranges(*WATERHEAD, X))
    state, arch = tmp_path / "state.duckdb", tmp_path / "arch.duckdb"
    lr.log_published(ISSUED, *WATERHEAD, _rows(days, shown), shown, "v", state)
    seals = va.load_seals()
    out = va.archive_tables(pd.Timestamp("2027-07-15T06:00:00Z"), state, arch, seals)
    assert out["published_lake_range_v1"] == 2
    con = duckdb.connect(str(arch))
    rec = con.execute("SELECT forecast, location_id, evidence_status, prediction, seal_id, inputs_detail "
                      "FROM archive_v1").df()
    con.close()
    assert (rec["forecast"] == "lake_ecoli_range_published").all()
    assert (rec["location_id"] == "osm-windermere-waterhead").all()
    assert (rec["evidence_status"] == "production").all()
    assert (rec["seal_id"] == "lake-range-published-2026-27").all(), "summer 2027 is sealed for the 2027 read"
    assert rec["inputs_detail"].str.contains("sites ukd1203").all()


def test_the_published_seal_widens_nothing_it_replaces():
    seals = {s.id: s for s in va.load_seals()}
    p = seals["lake-range-published-2026-27"]
    assert p.forecasts == {"lake_ecoli_range_published"} and "*" in p.locations
    assert str(p.valid_from) <= str(seals["lake-winter-2026-27"].valid_from)
    assert str(p.valid_to) >= str(seals["lake-range-2027"].valid_to)
    assert str(p.read_on_or_after) >= str(seals["lake-range-2027"].read_on_or_after)
