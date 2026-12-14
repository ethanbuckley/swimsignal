"""docs/SPILL-MAP-CHECK-2026-12.md: the dry rule, the flow speed and the bootstrap of scripts/spill_map_check/read.py,
on synthetic numbers. No file from the run and no request."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parents[1] / "scripts" / "spill_map_check"
# By path, under its own name, and sys.path put back afterwards: scripts/river_unseen/read.py is also imported as
# `read` in the same test run, and read.py puts its script folders at the front of sys.path.
_path = list(sys.path)
sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location("spill_map_check_read", HERE / "read.py")
read = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(read)
sys.path[:] = _path

from dipcast.model import transport as tr  # noqa: E402


def gauge(flow_after: float, hours: int = 120):
    t = np.arange(0, hours * 60, 15, dtype=float)
    v = np.where(t < 60 * 60, 2.0, flow_after)
    return t, v


def test_dry_when_flow_stays_within_the_factor_and_wet_when_it_rises():
    t, v = gauge(2.3)
    assert read.dry(t, v, 15.0, 60 * 60.0, 12.0, 1.2) is True
    t, v = gauge(2.5)
    assert read.dry(t, v, 15.0, 60 * 60.0, 12.0, 1.2) is False
    assert read.dry(t, v, 15.0, 60 * 60.0, 12.0, 1.5) is True


def test_dry_is_unknown_without_enough_gauge_readings():
    t, v = gauge(2.0)
    keep = (t < 32 * 60) | (t > 52 * 60)       # 20 of the baseline window's 24 hours missing
    assert read.dry(t[keep], v[keep], 15.0, 60 * 60.0, 12.0, 1.2) is None
    assert read.dry(np.array([]), np.array([]), float("nan"), 0.0, 12.0, 1.2) is None


def test_flow_speed_at_median_flow_is_the_codes_reach_velocity_and_rises_with_flow():
    area = 100.0
    upstream_m = area * tr.DRAINAGE_KM_PER_KM2 * 1000.0
    assert read.jobson_v(area, 1.0) == pytest.approx(float(tr.reach_velocity(upstream_m)))
    assert read.jobson_v(area, 4.0) > read.jobson_v(area, 1.0) > read.jobson_v(area, 0.25)
    assert read.jobson_v(1e6, 1e6) == tr.VEL_MAX


def test_q_at_takes_the_last_reading_within_two_hours():
    t = np.array([0.0, 60.0, 400.0])
    v = np.array([1.0, 2.0, 3.0])
    assert read.q_at(t, v, 100.0) == 2.0
    assert read.q_at(t, v, 60.0 + 121.0) is None


def test_two_probes_at_one_place_are_one_sonde():
    assert read.cluster_key("E03430A") == read.cluster_key("E03430B") == "E03430"
    assert read.cluster_key("BREPON") == "BREPON"


def test_bootstrap_resamples_whole_groups():
    groups = {"a": [0.0, 0.0], "b": [1.0, 1.0, 1.0]}
    est, lo, hi = read.boot(groups, read.mean_of, draws=500, seed=1)
    assert est == pytest.approx(0.6)
    assert lo == 0.0 and hi == 1.0
    d = read.share_diff([(3, 10, 1, 10), (1, 10, 1, 10)])
    assert d == pytest.approx(0.1)
