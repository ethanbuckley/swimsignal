"""input_log: what is kept rebuilds the logged chance exactly (docs/INPUT-LOG-2027.md)."""

from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import input_log
from dipcast.model import forecast
from dipcast.model.features import ALL_FEATURES, RAIN_FEATURES, SITE_FEATURES

ROOT = Path(__file__).resolve().parents[1]
NOW = pd.Timestamp("2027-01-10 07:00", tz="Europe/London")
DAYS = forecast.day_grid(NOW, 2, 4)


def overflows():
    return pd.DataFrame({"site_id": ["A1", "B2"], "lat": [53.93, 54.41], "lon": [-1.82, -2.97],
                         "company": ["Yorkshire Water", "United Utilities"], "lta_spills": [41.0, 12.0],
                         "spill_hours": [310.0, 55.0], "edm_operational_pct": [97.0, 88.0]})


def rain(ov, seed=1):
    cells = forecast.cells_for_sites(ov["lat"], ov["lon"])
    times = pd.date_range("2026-12-09", "2027-01-15", freq="h", tz="UTC")
    rng = np.random.default_rng(seed)
    return pd.concat([pd.DataFrame({"cell_lat": a, "cell_lon": b, "time": times,
                                    "precip_mm": rng.gamma(0.2, 1.5, len(times))})
                      for a, b in cells], ignore_index=True)


def rebuild(model, state, at):
    r = input_log.lookup("rain", at, state)
    r = r[r["member"] == input_log.SINGLE]
    x = input_log.lookup("sites", at, state).drop(columns="seen_at").merge(r, on=["cell_lat", "cell_lon"])
    doy = pd.to_datetime(x["day"]).dt.dayofyear
    x["doy_sin"] = np.sin(2 * np.pi * doy / 365.25).astype("float32")
    x["doy_cos"] = np.cos(2 * np.pi * doy / 365.25).astype("float32")
    x["p"] = model.predict(x.fillna({f: 0.0 for f in ALL_FEATURES}))
    return x.pivot(index="site_id", columns="day", values="p").reindex(index=["A1", "B2"], columns=DAYS.date)


def test_the_kept_inputs_give_back_the_same_chances(tmp_path):
    ov, model = overflows(), forecast._model()
    first = forecast.spill_probabilities(ov, DAYS, model, rain=rain(ov), return_frame=True)
    input_log.add(NOW, first[2])               # not started: nothing is held
    assert input_log.flush(tmp_path)["bytes"] == 0
    input_log.start()
    input_log.add(NOW, first[2])
    assert input_log.flush(tmp_path)["rain"] == 2 * len(DAYS)
    later = NOW + pd.Timedelta(hours=3)
    input_log.start()
    input_log.add(later, first[2])           # nothing changed: nothing written
    assert input_log.flush(tmp_path) | {"bytes": 0} == {"rain": 0, "sites": 0, "bytes": 0}
    second = forecast.spill_probabilities(ov, DAYS, model, rain=rain(ov, seed=2), return_frame=True)
    latest = NOW + pd.Timedelta(hours=6)
    input_log.start()
    input_log.add(latest, second[2])
    input_log.flush(tmp_path)
    for at, want in ((NOW, first[0]), (later, first[0]), (latest, second[0])):
        np.testing.assert_array_equal(rebuild(model, tmp_path, at).to_numpy(dtype=float), want)


def test_members_are_kept_from_the_issue_day(tmp_path):
    ov, model = overflows(), forecast._model()
    sd = forecast.spill_probabilities(ov, DAYS, model, rain=rain(ov), return_frame=True)[2]
    input_log.start()
    input_log.add(NOW, sd, {"frames": [sd, sd, sd]})
    input_log.flush(tmp_path)
    r = input_log.lookup("rain", NOW, tmp_path)
    assert sorted(r["member"].unique()) == [-1, 0, 1, 2]
    assert r[r["member"] == 0]["day"].min() == NOW.date() and r[r["member"] == -1]["day"].min() == DAYS[0].date()
    assert set(RAIN_FEATURES) <= set(r.columns) and set(SITE_FEATURES) <= set(input_log.lookup("sites", NOW, tmp_path))


def test_a_file_that_cannot_be_read_stops_nothing(tmp_path):
    ov = overflows()
    (tmp_path / "inputs-rain-2027-01.parquet").write_bytes(b"not parquet")
    input_log.start()
    input_log.add(NOW, forecast.spill_probabilities(ov, DAYS, forecast._model(), rain=rain(ov), return_frame=True)[2])
    assert "warning" in input_log.flush(tmp_path)
    assert (tmp_path / "inputs-rain-2027-01.parquet").read_bytes() == b"not parquet"


def test_the_workflow_keeps_every_month_in_the_release():
    assert "for f in state/inputs-*.parquet" in (ROOT / ".github" / "workflows" / "site.yml").read_text()
