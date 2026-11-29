"""Click-anywhere in Scotland (DIPCAST_SCOTLAND_ANYPOINT; scotland_trial.anypoint_spec, scripts/build_any_point.py
"Scotland", docs/SCOTLAND-ANYPOINT-2026-11.md). Off by default, and off it changes nothing: every click-anywhere file is
byte for byte what the call before the setting wrote. On, with the trial on, the trial's rows are traced, and their rain
comes from the cache alone. Network-free: the small network of test_anypoint.py, a rain cache in tmp_path and a stand-in
spill model. Nothing is fetched: Open-Meteo's fetch is replaced by a recorder."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from dipcast import config, scotland_trial
from dipcast.ingest import rainfall
from dipcast.model import forecast
from test_anypoint import _bap, _overflows, _record, world  # noqa: F401  (world: fixture)

ROOT = Path(__file__).resolve().parents[1]
MAP = {"a": 0.44928584513880876, "b": 0.7496750672880154, "spill_stamp": "808da63d"}   # the committed map
T = pd.Timestamp("2026-11-20 09:30", tz="Europe/London")
# The trial's rows on the small network: on East Beck and Notch Beck, above Test Water, and one alone in its rain cell
# (on Quiet Pond, far from every English overflow), whose cache can be emptied without touching England's.
SCOTTISH = [("SW1", "E1", 0.3, "high"), ("SW2", "N0", 0.4, "high"), ("SW3", "R1", 0.7, "high"), ("SW4", "Q1", 0.5, "high")]


def _table(net, ov) -> pd.DataFrame:
    """The overflow table as a build with the trial on has it: England's rows, then the trial's."""
    scot = _overflows(net, SCOTTISH).assign(company=scotland_trial.COMPANY, trial=scotland_trial.TRIAL)
    t = pd.concat([ov, scot], ignore_index=True)
    for c in ("latest_event_start", "latest_event_end"):
        t[c] = pd.Series(pd.NaT, index=t.index, dtype="datetime64[ns, UTC]")
    t["fetched_at"] = t["last_updated"] = T.tz_convert("UTC")
    return t


def _cells(rows: pd.DataFrame) -> list[tuple[float, float]]:
    return rainfall.cells_for_sites(rows["lat"], rows["lon"])


def _rain_cache(d: Path, table: pd.DataFrame) -> Path:
    """A fresh cached forecast for every cell of the table, as fetch_forecast leaves them."""
    d.mkdir(parents=True)
    times = pd.date_range(T.tz_convert("UTC").normalize() - pd.Timedelta(days=12), periods=24 * 20, freq="h")
    for i, (a, b) in enumerate(_cells(table)):
        rng = np.random.default_rng(i)
        pd.DataFrame({"cell_lat": a, "cell_lon": b, "time": times, "precip_mm": rng.gamma(0.3, 2.0, len(times)).round(1),
                      "issued_at": T.tz_convert("UTC") - pd.Timedelta(hours=3)}).to_parquet(d / f"forecast_{rainfall.cell_key(a, b)}.parquet")
    return d


def _age(cache: Path, cells, hours: float) -> None:
    """Make these cells' cached forecasts `hours` old."""
    t = time.time() - hours * 3600
    for a, b in cells:
        os.utime(cache / f"forecast_{rainfall.cell_key(a, b)}.parquet", (t, t))


def _spill(ov, days, model, rain=None, **_):
    """A stand-in for forecast.spill_probabilities: a fixed chance per overflow and day, unknown where its cell has no rain."""
    have = set(zip(rain["cell_lat"].astype(float), rain["cell_lon"].astype(float))) if rain is not None and len(rain) else set()
    cl, cn = rainfall.grid_cell(ov["lat"].to_numpy(), ov["lon"].to_numpy())
    ok = np.array([(float(a), float(b)) in have for a, b in zip(cl, cn, strict=True)])[:, None].repeat(len(days), axis=1)
    seed = np.array([int(hashlib.md5(str(s).encode()).hexdigest()[:6], 16) for s in ov["site_id"]])
    p = ((seed[:, None] + 37 * np.arange(len(days))[None, :]) % 997) / 1000.0
    return np.where(ok, p, np.nan), ok


@pytest.fixture
def bs(monkeypatch, tmp_path, world):  # noqa: F811
    """build_site with the small network, the trial's table, the stand-in model, a rain cache in tmp_path, the clock at
    T and a recorder for Open-Meteo requests (bs.asked). The trial's map is the committed one; both settings start off."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_site
    net, _, ov = world
    table = _table(net, ov)
    monkeypatch.setattr(build_site, "_net", lambda: net)
    monkeypatch.setattr(build_site, "_overflows", lambda: table)
    monkeypatch.setattr(forecast, "_model", lambda: None)
    monkeypatch.setattr(forecast, "spill_probabilities", _spill)
    cache = _rain_cache(tmp_path / "rain", table)
    monkeypatch.setattr(rainfall, "CACHE", cache)
    asked = []
    monkeypatch.setattr(rainfall, "fetch_forecast", lambda cells, **k: asked.append(sorted(cells)) or pd.DataFrame())
    monkeypatch.setattr(pd.Timestamp, "now", classmethod(lambda cls, tz=None: T if tz else T.tz_localize(None)))
    monkeypatch.setattr(config, "STATE", tmp_path / "state")
    monkeypatch.setattr(scotland_trial, "calibration_map", lambda: MAP)
    monkeypatch.setattr(config, "SCOTTISH_WATER", True)
    monkeypatch.setattr(config, "SCOTLAND_TRIAL", False)
    monkeypatch.setattr(config, "SCOTLAND_ANYPOINT", False)
    build_site.asked, build_site.table, build_site.cache, build_site.net = asked, table, cache, net
    return build_site


def _files(site: Path) -> dict[str, bytes]:
    out = site / "data" / "anypoint"
    return {str(p.relative_to(out)): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}


def _before(bs, site: Path) -> dict[str, bytes]:
    """What the call before DIPCAST_SCOTLAND_ANYPOINT existed wrote (build_site.write_any_point until Nov 2026):
    build_any_point.build on the table less the trial's rows, the spill model bound, the credits, nothing else."""
    _bap().build(site, bs.net, scotland_trial.england_only(bs.table),
                 lambda ov, days, rain: forecast.spill_probabilities(ov, days, None, rain=rain), {})
    return _files(site)


# ------------------------------------------------------------------ the setting
def test_off_unless_its_own_setting_and_the_trial(monkeypatch, world):  # noqa: F811
    assert config.SCOTLAND_ANYPOINT == (os.environ.get("DIPCAST_SCOTLAND_ANYPOINT", "") == "1")   # unset: off
    net, _, ov = world
    table = _table(net, ov)
    monkeypatch.setattr(scotland_trial, "calibration_map", lambda: MAP)
    monkeypatch.setattr(config, "SCOTTISH_WATER", True)
    for setting, trial in ((False, False), (False, True), (True, False), (True, True)):
        monkeypatch.setattr(config, "SCOTLAND_ANYPOINT", setting)
        monkeypatch.setattr(config, "SCOTLAND_TRIAL", trial)
        assert scotland_trial.anypoint_enabled() == (setting and trial)
        assert (scotland_trial.anypoint_spec(table) is not None) == (setting and trial)
    # On, but no Scottish row (a missing Scottish Water snapshot): England only, never every Scottish tap read as clear.
    assert scotland_trial.anypoint_spec(scotland_trial.england_only(table)) is None
    assert scotland_trial.anypoint_spec(None) is None
    assert scotland_trial.anypoint_spec(table) == {"company": "Scottish Water", "map": {"a": MAP["a"], "b": MAP["b"]},
                                                   "spill_stamp": MAP["spill_stamp"], "overflows": len(SCOTTISH)}
    # The trial off by its own rule (a map for another spill model) keeps click-anywhere England only too.
    monkeypatch.setattr(scotland_trial, "calibration_map", lambda: None)
    assert scotland_trial.anypoint_spec(table) is None


def test_the_site_build_never_sets_the_setting():
    """site.yml does not pass the variable yet (the owner adds that line when he decides to switch it on), and it
    must never set it to a value."""
    wf = (ROOT / ".github" / "workflows" / "site.yml").read_text()
    lines = [ln.strip() for ln in wf.splitlines() if "DIPCAST_SCOTLAND_ANYPOINT:" in ln]
    assert lines in ([], ["DIPCAST_SCOTLAND_ANYPOINT: ${{ vars.DIPCAST_SCOTLAND_ANYPOINT }}"])


def test_write_any_point_makes_the_old_call_unless_the_setting_and_the_trial_are_on(monkeypatch, tmp_path, world):  # noqa: F811
    """build_any_point replaced by a recorder (as in test_anypoint_warning.py): off, it gets exactly the old arguments,
    the table less the trial's rows and no `scotland`; on, the whole table and the trial's spec."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_site
    net, _, ov = world
    table = _table(net, ov)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "build_any_point.py").write_text(
        "CALLS = []\n"
        "def build(site, net, ov, probabilities, credits, **kw):\n"
        "    import builtins\n"
        "    builtins._scot_anypoint_calls.append((list(ov['site_id']), sorted(kw), kw.get('scotland')))\n"
        "    return {'overflows': len(ov)}\n")
    import builtins
    calls = []
    monkeypatch.setattr(builtins, "_scot_anypoint_calls", calls, raising=False)
    monkeypatch.setattr(build_site, "ROOT", tmp_path)
    monkeypatch.setattr(build_site, "_net", lambda: net)
    monkeypatch.setattr(build_site, "_overflows", lambda: table)
    monkeypatch.setattr(forecast, "_model", lambda: None)
    monkeypatch.setattr(scotland_trial, "calibration_map", lambda: MAP)
    monkeypatch.setattr(config, "SCOTTISH_WATER", True)
    english = list(scotland_trial.england_only(table)["site_id"])
    for setting, trial in ((False, False), (False, True), (True, False)):
        monkeypatch.setattr(config, "SCOTLAND_ANYPOINT", setting)
        monkeypatch.setattr(config, "SCOTLAND_TRIAL", trial)
        assert build_site.write_any_point(tmp_path / "site", {}) == {"overflows": len(english)}
        assert calls.pop() == (english, [], None), (setting, trial)
    monkeypatch.setattr(config, "SCOTLAND_ANYPOINT", True)
    monkeypatch.setattr(config, "SCOTLAND_TRIAL", True)
    build_site.write_any_point(tmp_path / "site", {})
    ids, kw, spec = calls.pop()
    assert ids == list(table["site_id"]) and kw == ["scotland"] and spec == scotland_trial.anypoint_spec(table)


# ------------------------------------------------------------------ off: byte for byte
def test_with_the_setting_off_every_click_anywhere_file_is_byte_for_byte_as_before(bs, tmp_path, monkeypatch):
    before = _before(bs, tmp_path / "before")
    assert before and "overflow_days.json" in before and any(k.startswith("links/") for k in before)
    assert b"Scottish Water" not in b"".join(before.values()) and b"scotland_trial" not in before["overflow_days.json"]
    cases = {"off, trial off": (False, False), "off, trial on": (False, True), "on, trial off": (True, False)}
    for what, (setting, trial) in cases.items():
        monkeypatch.setattr(config, "SCOTLAND_ANYPOINT", setting)
        monkeypatch.setattr(config, "SCOTLAND_TRIAL", trial)
        site = tmp_path / what.replace(", ", "-").replace(" ", "_")
        assert bs.write_any_point(site, {}) is not None, what
        got = _files(site)
        assert sorted(got) == sorted(before), what
        assert [k for k in before if got[k] != before[k]] == [], what
    # On with the trial on, but no Scottish row to trace from: England only, the same files.
    monkeypatch.setattr(config, "SCOTLAND_ANYPOINT", True)
    monkeypatch.setattr(config, "SCOTLAND_TRIAL", True)
    monkeypatch.setattr(bs, "_overflows", lambda: scotland_trial.england_only(bs.table))
    bs.write_any_point(tmp_path / "no-rows", {})
    assert _files(tmp_path / "no-rows") == before
    assert bs.asked == []   # every cell fresh in the cache: nothing asked for


# ------------------------------------------------------------------ on
def _on(bs, monkeypatch, site: Path) -> tuple[dict, dict, dict]:
    monkeypatch.setattr(config, "SCOTLAND_ANYPOINT", True)
    monkeypatch.setattr(config, "SCOTLAND_TRIAL", True)
    summary = bs.write_any_point(site, {})
    out = site / "data" / "anypoint"
    return (summary, json.loads((out / "overflow_days.json").read_text()), json.loads((out / "overflow_ids.json").read_text()))


def test_with_the_setting_on_the_trials_overflows_are_traced_and_say_whose_map_they_take(bs, tmp_path, monkeypatch):
    before = _before(bs, tmp_path / "before")
    summary, od, ids = _on(bs, monkeypatch, tmp_path / "on")
    assert summary is not None and summary["scotland_trial"] == {"overflows": len(SCOTTISH)}
    assert {s for s, *_ in SCOTTISH} <= set(ids["ids"])
    assert od["scotland_trial"]["company"] == "Scottish Water"
    assert od["scotland_trial"]["map"] == {"a": MAP["a"], "b": MAP["b"]} and od["scotland_trial"]["spill_stamp"] == MAP["spill_stamp"]
    assert "Scottish Water" in od["companies"]
    # A link below a trial overflow carries it, as England's do: East Beck below SW1, and Test Water's inlet below SW3.
    bap = _bap()
    rec = _record(tmp_path / "on" / "data" / "anypoint", "E2", bs.net, ids["ids"], bap)
    assert "SW1" in {s for s, *_ in rec["other"]}
    lakes = json.loads((tmp_path / "on" / "data" / "anypoint" / "lakes.json").read_text())
    pos = ids["ids"].index("SW3")
    assert any(pos in inlet["o"][0::3] for lake in lakes["lakes"] for inlet in lake["inlets"])
    # England's rows keep their chances: the same p per English overflow as with the setting off.
    off = json.loads(before["overflow_days.json"])
    off_ids = json.loads(before["overflow_ids.json"])["ids"]
    for k, s in enumerate(off_ids):
        assert od["p"][ids["ids"].index(s)] == off["p"][k], s
    assert od["days"] == off["days"] and od["today"] == off["today"]
    # No request: the trial's cells are read from the cache.
    assert bs.asked == [] and summary["rain"]["scotland"]["calls"] == 0 and summary["rain"]["scotland"]["fetched"] == 0


def test_the_trials_rain_is_never_fetched_here_and_englands_requests_are_unchanged(bs, tmp_path, monkeypatch):
    """England's cells 13 hours old are due, as before; the trial's cell 30 hours old is too old to use, and is not asked
    for: its overflow has no rain data (null), never a dry day."""
    english = scotland_trial.england_only(bs.table)
    alone = bs.table[bs.table["site_id"] == "SW4"]
    assert not set(_cells(alone)) & set(_cells(english))
    _age(bs.cache, _cells(english), 13)
    _age(bs.cache, _cells(alone), 30)
    monkeypatch.setattr(config, "SCOTLAND_ANYPOINT", False)
    monkeypatch.setattr(config, "SCOTLAND_TRIAL", True)
    bs.write_any_point(tmp_path / "off", {})
    asked_off = list(bs.asked)
    bs.asked.clear()
    summary, od, ids = _on(bs, monkeypatch, tmp_path / "on")
    assert asked_off and bs.asked == asked_off                       # the same English cells, in the same order
    assert not set(_cells(alone)) & {c for req in bs.asked for c in req}
    assert summary["rain"]["scotland"]["usable"] == len(set(_cells(bs.table[bs.table["company"] == "Scottish Water"]))
                                                            - set(_cells(english))) - 1
    k = ids["ids"].index("SW4")
    assert all(v is None for v in od["p"][k])                        # no rain data: unknown, not 0
    assert all(v is not None for v in od["p"][ids["ids"].index("SW1")])   # a cell shared with England's: read once, used


def test_cached_rain_reads_only_young_cells_and_asks_nothing(monkeypatch, tmp_path):
    bap = _bap()
    rows = pd.DataFrame({"site_id": ["X", "Y", "Z"], "lat": [55.95, 56.40, 57.30], "lon": [-3.20, -3.43, -4.45]})
    cache = _rain_cache(tmp_path / "rain", rows)
    monkeypatch.setattr(rainfall, "CACHE", cache)
    monkeypatch.setattr(rainfall, "fetch_forecast", lambda *a, **k: pytest.fail("cached_rain must not fetch"))
    cells = _cells(rows)
    _age(cache, cells[:1], 25)
    rain, stats = bap.cached_rain(rows)
    assert stats == {"cells": 3, "usable": 2, "fetched": 0, "calls": 0}
    assert set(zip(rain["cell_lat"], rain["cell_lon"])) == set(cells[1:])
    rain, stats = bap.cached_rain(rows, skip=frozenset(cells[1:2]))
    assert stats["cells"] == 2 and set(zip(rain["cell_lat"], rain["cell_lon"])) == set(cells[2:])
    (cache / f"forecast_{rainfall.cell_key(*cells[2])}.parquet").write_bytes(b"not parquet")
    rain, stats = bap.cached_rain(rows)
    assert stats["usable"] == 1   # an unreadable cell has no rain data; nothing raises
