"""The regional routing switch (config.REGIONAL_ROUTING, shadow_regional.adopted): off by default; with it on,
regional-v1's chance is published for Northumbrian Water's and Wessex Water's overflows at leads 0 to 2 only, and the
shadow table keeps production's chance as its comparator (docs/UNSEEN-2020-22-BACKTEST-PROTOCOL.md)."""

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from dipcast import config, shadow_regional as sr  # noqa: E402

COMPANIES = ["Northumbrian Water", "Wessex Water", "Thames Water", "United Utilities", None]
FIRST_LEAD = -2   # columns are leads -2 to 4, as a forecast's history days come first


def frames():
    ov = pd.DataFrame({"site_id": [f"s{i}" for i in range(len(COMPANIES))], "company": COMPANIES})
    p = np.full((len(COMPANIES), 7), 0.10)
    routed = {"p": np.full((len(COMPANIES), 7), 0.30), "v2": np.array([True, True, True, False, False])}
    return ov, p, routed


def test_the_switch_is_off_unless_set():
    assert "DIPCAST_REGIONAL_ROUTING" not in os.environ and config.REGIONAL_ROUTING is False
    src = (ROOT / "src" / "dipcast" / "config.py").read_text()
    assert 'REGIONAL_ROUTING = os.environ.get("DIPCAST_REGIONAL_ROUTING", "") == "1"' in src
    assert config.REGIONAL_ROUTING_COMPANIES == ("Northumbrian Water", "Wessex Water")
    assert config.REGIONAL_ROUTING_LEADS == (0, 1, 2)
    assert sr.switch_on() is False and sr.stamp() == ""


def test_on_it_needs_the_frozen_model_file(monkeypatch):
    monkeypatch.setattr(config, "REGIONAL_ROUTING", True)
    monkeypatch.setattr(sr, "v2_model", lambda: None)
    assert sr.switch_on() is False and sr.stamp() == ""
    monkeypatch.setattr(sr, "v2_model", lambda: object())
    assert sr.switch_on() is True and sr.stamp() == ";route=regional-v1:Northumbrian+Wessex:0-2"


def test_only_the_two_companies_at_leads_0_to_2_take_the_routed_chance():
    ov, p, routed = frames()
    before = (p.copy(), routed["p"].copy())
    out = sr.adopted(p, routed, ov, FIRST_LEAD)
    leads = FIRST_LEAD + np.arange(p.shape[1])
    on = np.isin(leads, (0, 1, 2))
    for i, company in enumerate(COMPANIES):
        want = np.where(on, 0.30, 0.10) if company in ("Northumbrian Water", "Wessex Water") else np.full(7, 0.10)
        assert np.array_equal(out[i], want), company
    assert np.array_equal(p, before[0]) and np.array_equal(routed["p"], before[1])   # inputs not altered
    assert out is not p


def test_missing_values_and_status_overflows_keep_what_was_published():
    ov, p, routed = frames()
    p[0, 2] = np.nan            # no rain at Northumbrian's lead 0: stays unknown, never the routed figure
    routed["p"][1, 3] = np.nan  # no routed chance at Wessex lead 1: production stays
    out = sr.adopted(p, routed, ov, FIRST_LEAD)
    assert np.isnan(out[0, 2]) and out[1, 3] == 0.10 and out[1, 2] == 0.30
    keep = np.array([True, False, False, False, False])   # live status already uses Northumbrian's own readings
    out = sr.adopted(p, routed, ov, FIRST_LEAD, keep=keep)
    assert np.array_equal(out[0], p[0], equal_nan=True) and out[1, 2] == 0.30


def test_nothing_changes_without_a_shadow_or_overflows():
    ov, p, _ = frames()
    assert sr.adopted(p, None, ov, FIRST_LEAD) is p
    assert sr.adopted(p, {"p": p}, ov.iloc[:0], FIRST_LEAD) is p


def test_the_forecast_applies_it_after_live_status_and_logs_production_as_the_comparator():
    src = (ROOT / "src" / "dipcast" / "model" / "forecast.py").read_text()
    live, route, risk = (src.index("p = live_status.adopted("), src.index("p = shadow_regional.adopted("),
                         src.index("risk = combine_daily(p, weights, travel)"))
    assert live < route < risk
    assert src.index("p_shown = p") < route
    assert "shadow_regional.log_shadow(now, lat, lon, days, ov, p_raw, p_shown, regional, version)" in src
    assert "own_record.stamp() + shadow_regional.stamp()" in src


def test_the_method_page_paragraph_only_while_the_switch_is_on(monkeypatch):
    import build_site as bs
    page = (ROOT / "src" / "dipcast" / "pages" / "methods.html").read_text()
    assert page.count(bs.REGIONAL_ROUTING_MARK) == 1
    off = bs.with_regional_routing(page)
    assert off == page.replace(bs.REGIONAL_ROUTING_MARK, "") and "regional-routing" not in off
    monkeypatch.setattr(config, "REGIONAL_ROUTING", True)
    monkeypatch.setattr(sr, "v2_model", lambda: object())
    on = bs.with_regional_routing(page)
    assert 'id="regional-routing"' in on and "Northumbrian Water" in on and "Wessex Water" in on
    assert "today and the next two days" in on and "UNSEEN-2020-22-BACKTEST-PROTOCOL.md" in on
    with pytest.raises(ValueError):
        bs.with_regional_routing(off)
