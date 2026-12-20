"""scripts/era5land/points.py (docs/ERA5-LAND-POINT-NORM-2026-12.md), offline: made-up CSV files and a stand-in
client only. No CDS or Open-Meteo request, no shared cache read, no real key."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "scripts" / "era5land"
sys.path.insert(0, str(HERE))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"era5land_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


# points.py does "import fetch"; another test in this worker may have cached a different scripts/*/fetch.py.
sys.modules.pop("fetch", None)
pts = _load("points")
TOKEN = ("https://cds.climate.copernicus.eu/api", "made-up-token", "test")


def _squares(tmp_path: Path) -> pd.DataFrame:
    f = tmp_path / "spots.csv"
    f.write_text("id,name,lat,lon\na,A,51.76,-1.26\nb,B,51.7649,-1.2649\nc,C,54.57,-2.91\n", encoding="utf-8")
    return pts.place_squares((f,))


def _csv(hours: int = 72, start: str = "2024-12-31T00:00", per_hour: bool = True, lat=51.8, lon=-1.3) -> str:
    t = pd.date_range(start, periods=hours, freq="h", tz="UTC")
    rng = np.random.default_rng(7)
    rain = np.where(rng.random(hours) < 0.3, rng.random(hours) * 0.002, 0.0)   # metres an hour
    if not per_hour:   # ERA5-Land's running total from 00 UTC, restarting at 01 UTC
        acc, run = [], 0.0
        for k, ts in enumerate(t):
            run = rain[k] if ts.hour == 1 else run + rain[k]
            acc.append(run)
        rain = np.asarray(acc)
    rows = ["valid_time,latitude,longitude,tp"] + [f"{ts.strftime('%Y-%m-%d %H:%M:%S')},{lat},{lon},{v:.6f}"
                                                    for ts, v in zip(t, rain)]
    return "\n".join(rows) + "\n"


def test_places_share_a_square(tmp_path):
    sq = _squares(tmp_path)
    assert list(sq.key) == ["51.800_-1.300", "54.600_-2.900"]
    assert sq.places[0] == ["a", "b"]


def test_request_and_dry_run_send_nothing(tmp_path):
    sq = _squares(tmp_path)
    req = pts.point_request(51.8, -1.3, "1991-01-01", "2026-12-13")
    assert req == {"variable": ["total_precipitation"], "location": {"longitude": -1.3, "latitude": 51.8},
                   "date": ["1991-01-01/2026-12-13"], "data_format": "csv"}
    d = pts.dry_run(tmp_path / "out", sq, "1991-01-01", "2026-12-13")
    assert d["requests_left"] == 2 and d["open_meteo_calls"] == 0
    assert pts.default_end(date(2026, 12, 19)) == "2026-12-13"


def test_no_key_stops_before_any_request(tmp_path):
    def never():
        raise AssertionError("no client without a key")
    sq = _squares(tmp_path)
    assert pts.run(tmp_path / "o", sq, "1991-01-01", "1991-12-31", client_factory=never,
                   config=(None, None, "~/.cdsapirc")) == pts.NO_KEY
    assert pts.run(tmp_path / "o", sq, "1991-01-01", "1991-12-31", client_factory=never,
                   config=("https://cds.climate.copernicus.eu/api/v2", "1:abc", "rc")) == pts.NO_KEY
    assert not (tmp_path / "o").exists()


def test_refuses_shared_cache(tmp_path):
    sq = _squares(tmp_path)
    out = tmp_path / "data" / "cache" / "era5"
    assert pts.run(out, sq, "1991-01-01", "1991-12-31", client_factory=lambda: None, config=TOKEN) == pts.BAD_OUT


class FakeClient:
    def __init__(self, payload: bytes, fail_on: int | None = None):
        self.calls, self.payload, self.fail_on = [], payload, fail_on

    def retrieve(self, name, request, target):
        self.calls.append((name, request))
        if self.fail_on is not None and len(self.calls) == self.fail_on:
            raise Exception("403 required licences not accepted")
        Path(target).write_bytes(self.payload)


def test_run_resumes_logs_and_stops_on_licence(tmp_path):
    sq = _squares(tmp_path)
    out = tmp_path / "o"
    c = FakeClient(_csv().encode(), fail_on=2)
    assert pts.run(out, sq, "1991-01-01", "1991-12-31", client_factory=lambda: c, config=TOKEN,
                   free_bytes=lambda p: 10**12) == pts.FAILED
    rows = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert [r["outcome"] for r in rows] == ["ok", "licence"]
    assert c.calls[0][0] == "reanalysis-era5-land-timeseries"
    c2 = FakeClient(_csv().encode())
    assert pts.run(out, sq, "1991-01-01", "1991-12-31", client_factory=lambda: c2, config=TOKEN,
                   free_bytes=lambda p: 10**12) == pts.OK
    assert len(c2.calls) == 1   # the square on disk is not asked for again
    assert pts.status(out, sq)["left"] == 0


def test_zip_and_bad_files(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("reanalysis-era5-land-timeseries-sfc-abc.csv", _csv())
    assert pts.csv_text(buf.getvalue()).startswith("valid_time")
    with pytest.raises(ValueError):
        pts.csv_text(b"\x89HDF\r\n\x1a\nxxxx")
    sq = _squares(tmp_path)
    c = FakeClient(b"<html>error</html>")
    assert pts.run(tmp_path / "o", sq, "1991-01-01", "1991-12-31", client_factory=lambda: c, config=TOKEN,
                   free_bytes=lambda p: 10**12) == pts.FAILED
    assert not list((tmp_path / "o" / "raw").glob("*"))


def test_convert_writes_cache_shaped_years(tmp_path):
    sq = _squares(tmp_path)
    out = tmp_path / "o"
    text = _csv(hours=72)
    # one hour missing and one tiny negative value
    lines = text.splitlines()
    del lines[10]
    lines[20] = lines[20].rsplit(",", 1)[0] + ",-0.000001"
    pts.raw_file(out, "51.800_-1.300").parent.mkdir(parents=True)
    pts.raw_file(out, "51.800_-1.300").write_text("\n".join(lines) + "\n", encoding="utf-8")
    m = pts.convert(out, sq)
    s = m["squares"]["51.800_-1.300"]
    assert s["grid_lat"] == 51.8 and s["missing_hours"] == 1 and s["below_minus_0.05mm"] == 0
    assert s["hours_by_year"] == {2024: 23, 2025: 48}   # the missing hour is 09:00 on 31 December
    df = pd.read_parquet(out / "cache" / "rain" / "archive_51.800_-1.300_2025.parquet")
    assert list(df.columns) == ["cell_lat", "cell_lon", "time", "precip_mm"]
    assert str(df["time"].dtype) == "datetime64[us, UTC]"
    v = df["precip_mm"].dropna().to_numpy()
    assert (v >= 0).all() and np.allclose(v, np.round(v, 1))
    assert (out / "POINTS_MANIFEST.json").exists()


def test_running_total_is_refused(tmp_path):
    frame, _ = pts.read_point(_csv(hours=24 * 120, per_hour=False))
    assert pts.looks_accumulated(frame["time"], frame["precip_m"].to_numpy())
    with pytest.raises(ValueError, match="running total"):
        pts.to_hourly_mm(frame)
    frame2, _ = pts.read_point(_csv(hours=24 * 120))
    assert not pts.looks_accumulated(frame2["time"], frame2["precip_m"].to_numpy())


def test_metres_to_mm(tmp_path):
    frame = pd.DataFrame({"time": pd.date_range("2020-01-01", periods=3, freq="h", tz="UTC"),
                          "precip_m": [0.0, 0.00123, 0.0005]})
    hourly, _ = pts.to_hourly_mm(frame)
    assert hourly["precip_mm"].tolist() == [0.0, 1.2, 0.5]
