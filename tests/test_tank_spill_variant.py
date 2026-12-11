"""TANK (docs/TANK-SPILL-VARIANT-2026-12.md): the pure parts of scripts/tank_spill_variant.py on made-up rows, and the
committed frozen file against its statement. Fast: no model, no rain, few bootstrap draws."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import tank_spill_variant as t  # noqa: E402


def test_is_tank_reads_the_returns_wording():
    got = t.is_tank(["Storm tank at WwTW", "Storm Tank at WwTW", "Storm tank at WwTW - with treatment",
                     "Inlet SO at WwTW", "SO on sewer network", None, " storm tank at wwtw"])
    assert got.tolist() == [True, True, True, False, False, False, True]


def test_adjust_changes_only_tanks():
    p = np.array([0.1, 0.2, 0.3])
    tank = np.array([True, False, True])
    q = t.adjust(p, tank, np.array([0.0, 5.0, 1.0]), a=-1.0, b=0.5)
    assert q[1] == p[1]
    assert q[0] == pytest.approx(1 / (1 + np.exp(-(np.log(0.1 / 0.9) - 1.0))))
    assert q[2] == pytest.approx(1 / (1 + np.exp(-(np.log(0.3 / 0.7) - 0.5))))


def test_adjust_with_zero_shift_is_production():
    p = np.array([0.0, 0.05, 0.5, 1.0])
    q = t.adjust(p, np.ones(4, bool), np.zeros(4), a=0.0, b=0.0)
    assert np.allclose(q, np.clip(p, t.P_CLIP, 1 - t.P_CLIP))


def test_zscore_clips():
    z = t.zscore([0.0, np.e - 1, 1e9], m=1.0, s=1.0)
    assert z[0] == pytest.approx(-1.0) and z[1] == pytest.approx(0.0) and z[2] == t.Z_CLIP


def test_fit_tank_recovers_a_known_shift():
    rng = np.random.default_rng(0)
    n = 4000
    p = rng.uniform(0.05, 0.4, n)
    z = rng.normal(size=n)
    true = 1 / (1 + np.exp(-(t.logit(p) - 1.0 + 0.8 * z)))
    y = (rng.uniform(size=n) < true).astype(int)
    a, b = t.fit_tank(y, p, z)
    assert a == pytest.approx(-1.0, abs=0.15) and b == pytest.approx(0.8, abs=0.15)
    assert t.fit_flat(y, p) < 0


def test_brier_log_loss_and_ratio():
    y, p = np.array([1, 0, 0, 1]), np.array([0.5, 0.5, 0.0, 1.0])
    assert t.brier(y, p) == pytest.approx(0.125)
    assert t.log_loss(y, np.full(4, 0.5)) == pytest.approx(np.log(2))
    assert t.ratio(y, p) == pytest.approx(1.0)


def test_boot_diff_sign_and_interval():
    rng = np.random.default_rng(1)
    c = np.repeat(np.arange(40), 25)
    y = (rng.uniform(size=c.size) < 0.1).astype(int)
    old = np.full(c.size, 0.4)
    new = np.full(c.size, 0.1)
    r = t.boot_diff(c, y, new, old, draws=50)
    assert r["diff"] < 0 and r["lo"] <= r["diff"] <= r["hi"] < 0
    assert r["clusters"] == 40 and r["gain_share"] > 0


def test_offline_days_marks_each_touched_date():
    al = pd.DataFrame({"location": ["A", "A", "B"], "kind": ["offline start", "offline stop", "offline start"],
                       "time": pd.to_datetime(["2026-06-01 22:00", "2026-06-03 01:00", "2026-06-30 12:00"], utc=True)})
    s0, s1 = pd.Timestamp("2026-05-15", tz="UTC"), pd.Timestamp("2026-07-02", tz="UTC")
    got = t.offline_days(al, s0, s1)
    d = pd.Timestamp
    assert {("A", d("2026-06-0%d" % k).date()) for k in (1, 2, 3)} <= got
    assert ("A", d("2026-06-04").date()) not in got
    assert {("B", d("2026-06-30").date()), ("B", d("2026-07-01").date())} <= got
    assert ("B", d("2026-07-02").date()) not in got


def test_label_days_uses_utc_dates():
    from dipcast.model.features import spill_days
    ev = pd.DataFrame({"site_id": ["X", "Y"],
                       "event_start": pd.to_datetime(["2026-06-01 23:30", "2026-06-05 10:00"], utc=True),
                       "event_end": pd.to_datetime(["2026-06-02 00:30", "2026-06-05 11:00"], utc=True)})
    got = t.label_days(ev, spill_days)
    d = pd.Timestamp
    assert got == {("X", d("2026-06-01").date()), ("X", d("2026-06-02").date()), ("Y", d("2026-06-05").date())}


def test_frozen_file_matches_the_statement():
    f = REPO / "data" / "research" / "tank_spill_frozen.v1.json"
    if not f.exists():
        pytest.skip("not frozen yet")
    doc = json.loads(f.read_text())
    assert doc["model"] == "tank-v1" and doc["statement_commit"] == t.STATEMENT_COMMIT
    assert set(doc["params"]) == {"a", "b", "m", "s"} and doc["params"]["s"] > 0
    assert doc["training"]["years"] == list(t.TRAIN_YEARS)
