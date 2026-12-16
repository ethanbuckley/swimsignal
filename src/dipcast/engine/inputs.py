"""Inputs with their times, and the checks every input passes before a model may use it.

Each input value carries two times:

  valid_at      the time the value describes: an observation's reading time, or the issue time of the forecast run
                it came from (a rain forecast's model run, not the hour it forecasts)
  available_at  when SwimSignal held it: the poll, fetch or build that read it

Strict issue-time availability: at an issue time T a model may use a value only if available_at <= T. A value that
arrived later is "not yet available" and is refused, never used, even in a replay where the file now holds it. This is
the rule that keeps a replay honest: hindsight enters through available_at, so every value must carry one, and a value
without one is "inconsistent" rather than trusted.

The states, in the order they are checked:

  missing            no value, or not a finite number
  inconsistent       no available_at; a valid_at later than available_at (a reading from the future); outside its
                     physical range
  not_yet_available  available_at after the issue time
  stale              older than the input's max_age_h at the issue time (issue time minus valid_at)
  ok                 none of the above

Cross-input checks (CROSS_CHECKS) look at pairs: 24-hour rain cannot exceed 48-hour rain from the same source.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field

import pandas as pd

STATES = ("ok", "missing", "inconsistent", "not_yet_available", "stale")
FUTURE_TOLERANCE = pd.Timedelta(minutes=2)   # clocks differ: a reading this little ahead of its fetch is not an error


def _ts(x) -> pd.Timestamp | None:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    t = pd.Timestamp(x)
    if pd.isna(t):
        return None
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


@dataclass(frozen=True)
class Value:
    name: str
    value: float | None
    valid_at: pd.Timestamp | None
    available_at: pd.Timestamp | None
    source: str = ""
    # "exact": valid_at is the time the value describes. "fetch_stamp": the provider gives no such time, so valid_at
    # is when SwimSignal fetched it, which is later than the truth: its age is understated, and every row says so.
    time_basis: str = "exact"
    # When SwimSignal read it from the provider (for a cached record, the first read). Optional; kept out of the JSON
    # when unknown, so snapshots without it keep their fingerprints.
    ingested_at: pd.Timestamp | None = None

    def to_json(self) -> dict:
        def iso(t):
            t = _ts(t)
            return None if t is None else t.isoformat()
        v = None if self.value is None or not math.isfinite(float(self.value)) else float(self.value)
        out = {"name": self.name, "value": v, "valid_at": iso(self.valid_at), "available_at": iso(self.available_at),
               "source": self.source, "time_basis": self.time_basis}
        if self.ingested_at is not None:
            out["ingested_at"] = iso(self.ingested_at)
        return out

    @classmethod
    def from_json(cls, d: dict) -> Value:
        return cls(d["name"], d["value"], _ts(d.get("valid_at")), _ts(d.get("available_at")), d.get("source", ""),
                   d.get("time_basis", "exact"), _ts(d.get("ingested_at")))


@dataclass(frozen=True)
class Spec:
    """What an input is allowed to be. max_age_h is measured from valid_at to the issue time."""
    name: str
    kind: str              # observation, forecast or reference
    max_age_h: float
    lo: float = -math.inf
    hi: float = math.inf
    about: str = ""


# The inputs the prototype's models know. A new model that needs a new input adds its spec here, so its checks are
# written down before it is logged.
SPECS = {
    "production_p": Spec("production_p", "reference", 6.0, 0.0, 1.0,
                         "production's chance over 900 for the same place, target day and lead, from the same build"),
    "rain_48h": Spec("rain_48h", "forecast", 6.0, 0.0, 500.0,
                     "the target day's 48-hour rain (mm) that production used: the build's Open-Meteo forecast"),
    "rain_obs_24h": Spec("rain_obs_24h", "observation", 3.0, 0.0, 400.0,
                         "rain (mm) in the 24 hours to the reading time: gauge or radar accumulation"),
    "rain_fcst_day": Spec("rain_fcst_day", "forecast", 12.0, 0.0, 400.0,
                          "forecast rain (mm) from the issue time to the end of the target day: a weather model run"),
    "flow_ratio": Spec("flow_ratio", "observation", 6.0, 0.0, 200.0,
                       "river flow at the nearest gauge over its median flow, at the reading time"),
    "base_rate": Spec("base_rate", "reference", 24.0 * 400, 0.0, 1.0,
                      "the place's historical share of samples over 900 for its water type and month"),
    "exposure_risk": Spec("exposure_risk", "reference", 6.0, 0.0, 1.0,
                          "production's sewage exposure for the target day (forecast_points.risk), same build"),
    "om_rain_48h": Spec("om_rain_48h", "forecast", 6.0, 0.0, 500.0,
                        "Open-Meteo rain (mm) in the 48 h to 12:00 local on the target day at the spot's cell, by "
                        "production's own window rule (ecoli.rain_windows), from the build's rain cache"),
    "om_rain_24h": Spec("om_rain_24h", "forecast", 6.0, 0.0, 400.0, "as om_rain_48h, 24 h"),
    "gfs_rain_48h": Spec("gfs_rain_48h", "forecast", 12.0, 0.0, 500.0,
                         "NOAA GFS rain (mm) over the same window at the same cell centre (engine/gfs.py)"),
    "gfs_rain_24h": Spec("gfs_rain_24h", "forecast", 12.0, 0.0, 400.0, "as gfs_rain_48h, 24 h"),
    "exposure_om": Spec("exposure_om", "forecast", 6.0, 0.0, 1.0,
                        "production's spill model and transport rerun on the single Open-Meteo forecast at every "
                        "upstream overflow (engine/exposure.py): the replica of production's exposure"),
    "exposure_gfs": Spec("exposure_gfs", "forecast", 12.0, 0.0, 1.0,
                         "the same, on NOAA GFS rain at every upstream overflow, past month included"),
    "aifs_rain_48h": Spec("aifs_rain_48h", "forecast", 18.0, 0.0, 500.0,
                          "ECMWF AIFS-single after its run, the GFS chain before it (wx.py), same window"),
    "aifs_rain_24h": Spec("aifs_rain_24h", "forecast", 18.0, 0.0, 400.0, "as aifs_rain_48h, 24 h"),
    "mm4_rain_48h": Spec("mm4_rain_48h", "forecast", 18.0, 0.0, 500.0,
                         "the equal hourly mean of GFS, GEFS mean, IFS and AIFS (wx.py), same window"),
    "mm4_rain_24h": Spec("mm4_rain_24h", "forecast", 18.0, 0.0, 400.0, "as mm4_rain_48h, 24 h"),
    "exposure_aifs": Spec("exposure_aifs", "forecast", 18.0, 0.0, 1.0, "the overflow run on the aifs arm"),
    "exposure_mm4": Spec("exposure_mm4", "forecast", 18.0, 0.0, 1.0, "the overflow run on the mm4 arm"),
}

CROSS_CHECKS = (
    ("rain_obs_24h", "rain_48h", "24-hour observed rain is more than 48-hour rain plus 50 mm: different places or units"),
    ("om_rain_24h", "om_rain_48h", "24-hour rain is more than 48-hour rain from the same series"),
    ("gfs_rain_24h", "gfs_rain_48h", "24-hour rain is more than 48-hour rain from the same series"),
    ("aifs_rain_24h", "aifs_rain_48h", "24-hour rain is more than 48-hour rain from the same series"),
    ("mm4_rain_24h", "mm4_rain_48h", "24-hour rain is more than 48-hour rain from the same series"),
)


@dataclass(frozen=True)
class Check:
    state: str
    reason: str = ""


def check(v: Value | None, spec: Spec, issued_at) -> Check:
    t = _ts(issued_at)
    if v is None or v.value is None:
        return Check("missing", "no value")
    try:
        x = float(v.value)
    except (TypeError, ValueError):
        return Check("missing", f"not a number: {v.value!r}")
    if not math.isfinite(x):
        return Check("missing", "not finite")
    va, av = _ts(v.valid_at), _ts(v.available_at)
    if av is None:
        return Check("inconsistent", "no available_at: issue-time availability cannot be shown")
    if va is not None and va > av + FUTURE_TOLERANCE:
        return Check("inconsistent", f"valid_at {va:%Y-%m-%d %H:%M} is after it was held ({av:%Y-%m-%d %H:%M})")
    if not spec.lo <= x <= spec.hi:
        return Check("inconsistent", f"{x:g} outside [{spec.lo:g}, {spec.hi:g}]")
    if av > t:
        return Check("not_yet_available", f"held from {av:%Y-%m-%d %H:%M}, after the issue")
    if va is None:
        return Check("inconsistent", "no valid_at: its age cannot be shown")
    age_h = (t - va).total_seconds() / 3600
    if age_h > spec.max_age_h:
        return Check("stale", f"{age_h:.1f} h old, limit {spec.max_age_h:g} h")
    return Check("ok")


@dataclass
class Snapshot:
    """Everything one place's forecast may use at one issue time."""
    issued_at: pd.Timestamp
    location: str
    lat: float
    lon: float
    water_type: str
    target_day: str        # ISO date, the local day forecast
    lead: int
    values: dict[str, Value] = field(default_factory=dict)

    def checks(self, specs: dict[str, Spec] = SPECS) -> dict[str, Check]:
        out = {n: check(self.values.get(n), s, self.issued_at) for n, s in specs.items()}
        for a, b, why in CROSS_CHECKS:
            if out[a].state == "ok" and out[b].state == "ok":
                slack = 50.0 if a == "rain_obs_24h" else 0.01   # the same series: 24 h is inside 48 h
                if float(self.values[a].value) > float(self.values[b].value) + slack:
                    out[a] = Check("inconsistent", why)
        return out

    def to_json(self) -> dict:
        return {"issued_at": _ts(self.issued_at).isoformat(), "location": self.location, "lat": round(float(self.lat), 6),
                "lon": round(float(self.lon), 6), "water_type": self.water_type, "target_day": str(self.target_day),
                "lead": int(self.lead), "values": [self.values[k].to_json() for k in sorted(self.values)]}

    @classmethod
    def from_json(cls, d: dict) -> Snapshot:
        vals = {v["name"]: Value.from_json(v) for v in d["values"]}
        return cls(_ts(d["issued_at"]), d["location"], d["lat"], d["lon"], d["water_type"], d["target_day"],
                   int(d["lead"]), vals)

    def fingerprint(self) -> str:
        """sha256 of the snapshot's canonical JSON: the same inputs at the same issue give the same id."""
        return hashlib.sha256(json.dumps(self.to_json(), sort_keys=True).encode()).hexdigest()

    def inputs_fingerprint(self) -> str:
        """As fingerprint, without the issue time: unchanged inputs at a later issue give the same id (schedule)."""
        d = self.to_json()
        d.pop("issued_at")
        return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()


def as_of(series: pd.DataFrame, name: str, issued_at, source: str = "") -> Value | None:
    """The latest value of `series` that SwimSignal held at `issued_at`: the row with the greatest valid_at among those
    with available_at <= issued_at. Columns: valid_at, available_at, value. None when nothing was held yet.

    This is what makes a replay reproducible and honest: a series that now holds late-arriving or revised values
    gives, for a past issue time, only what was held then."""
    if series is None or series.empty:
        return None
    t = _ts(issued_at)
    av = pd.to_datetime(series["available_at"], utc=True)
    held = series[av <= t]
    if held.empty:
        return None
    held = held.assign(_va=pd.to_datetime(held["valid_at"], utc=True), _av=av[av <= t])
    last = held.sort_values(["_va", "_av"], kind="mergesort").iloc[-1]   # a revision of the same time: the later one
    return Value(name, float(last["value"]), last["_va"], last["_av"], source)
