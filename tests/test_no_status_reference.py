"""The weather test's reference without live status (scripts/engine/no_status_reference.py)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import duckdb
import pytest

_spec = importlib.util.spec_from_file_location(
    "no_status_reference", Path(__file__).parents[1] / "scripts" / "engine" / "no_status_reference.py")
ref = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ref)

ON = "spill=a;status=live-status-v1;head=ens-mean-2-4"


def _db(path: Path, rows: list[tuple]) -> Path:
    con = duckdb.connect(str(path))
    con.execute("""CREATE TABLE forecast_overflows (id VARCHAR, lead INTEGER, p_cal DOUBLE, p_cal_single DOUBLE,
        p_cal_members FLOAT[], status_known BOOLEAN, rain_available BOOLEAN, version VARCHAR)""")
    con.executemany("INSERT INTO forecast_overflows VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    con.close()
    return path


def _p(path: Path) -> dict:
    con = duckdb.connect(str(path), read_only=True)
    out = dict(con.execute("SELECT id, round(p_cal, 4) FROM forecast_overflows").fetchall())
    con.close()
    return out


def test_only_known_rows_after_the_switch_are_rewritten(tmp_path):
    src = _db(tmp_path / "a.duckdb", [
        ("today", 0, 0.9, 0.2, [0.5, 0.5, 0.5], True, True, ON),
        ("later", 2, 0.9, 0.2, [0.1, 0.2, 0.3], True, True, ON),
        ("later, one member missing", 3, 0.9, 0.2, [0.1, None, 0.3], True, True, ON),
        ("unknown", 2, 0.2, 0.7, [0.1, 0.2, 0.3], False, True, ON),
        ("before the switch", 0, 0.9, 0.2, None, True, True, "spill=a;head=ens-mean-2-4"),
    ])
    got = ref.rewrite(src, tmp_path / "b.duckdb")
    assert got == {"unknown_rows_checked": 1, "rows_rewritten": 3}
    assert _p(tmp_path / "b.duckdb") == {"today": 0.2, "later": 0.2, "later, one member missing": 0.2,
                                          "unknown": 0.2, "before the switch": 0.9}
    assert _p(src)["today"] == 0.9   # the source is not touched


def test_a_rebuild_that_does_not_hold_stops_and_leaves_no_copy(tmp_path):
    src = _db(tmp_path / "a.duckdb", [("unknown", 0, 0.5, 0.2, None, False, True, ON)])
    with pytest.raises(ValueError, match="does not hold"):
        ref.rewrite(src, tmp_path / "b.duckdb")
    assert not (tmp_path / "b.duckdb").exists()
