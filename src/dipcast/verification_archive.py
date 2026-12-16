"""The forecast verification archive: one record per issued forecast, in one place (docs/VERIFICATION-ARCHIVE-2026-12.md).

The forecasts SwimSignal issues are logged in many tables, each with its own columns (forecast_points, the shadow
tables, water_temp_days_v1, ...), and some are logged nowhere (the Copernicus sea temperature and wave files keep only
the latest run). This module copies each issued forecast into one record shape, in its own file in the state folder
(ARCHIVE_FILE), and joins the observation that verifies it once one exists. It never changes a source table, and
nothing here reaches the site.

A record: forecast, location, issue time, valid day, lead, model version, prediction, interval, what inputs it had,
the baseline it should beat, its evidence status (production, computed, shadow, prospective, external) and the seal
it falls under, if any. The forecasts and how each is verified are listed in FORECASTS_PATH.

Seals (SEALS_PATH). A preregistered read owns some outcomes: the lake winter samples, the 2027 primary evaluation,
the v2-live shadow, and others. A record whose forecast, location and valid day fall in a seal is never scored by the
development report. For a seal whose mode is "external" the archive does not even join the observation: the
preregistered read does that with its own code. For a seal whose mode is "archive" the observation goes to a separate
file (SEALED_FILE) that only sealed_read() opens, once, on or after the seal's read date. Seals are read from the
committed file every run, so a seal added later also covers records archived before it.

Three routes in, each run by run() once a build, none able to stop it:

* archive_tables(): new rows of the source tables in the state database, a bounded number of rows a run per table,
  from where the last run stopped (the watermark table). Rows are copied, never reconstructed: an issue time is the
  source's own.
* capture_files(): the prospective log. The day's sea temperature and wave files hold six days of the model's
  forecast, and Copernicus keeps no past run, so every day of every file is archived as issued. The EA's pollution
  risk forecasts the build already read are archived the same way. No request beyond the build's own, except the wave
  file once a UK day while its page switch is off.
* join_observations(): EA E. coli samples (the build's ecoli_samples.parquet), the gauge level at the first issue on
  the valid day, and the provider's own same-day value for sea temperature and waves (a model value, labelled so).

report() writes REPORT_FILE: by forecast, error by lead, month, water type and location, drift by issue week,
missing-input rates, interval coverage and the gain over the baseline, on unsealed records only, with the sealed
counts beside them. A development report: none of it is a test.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa

from dipcast import config

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
SEALS_PATH = ROOT / "data" / "research" / "verification" / "seals.v1.json"
FORECASTS_PATH = ROOT / "data" / "research" / "verification" / "forecasts.v1.json"
ARCHIVE_FILE = "verification_archive.duckdb"
SEALED_FILE = "verification_sealed.duckdb"
REPORT_FILE = "verification_report.json"
SEALED_READS_FILE = "verification_sealed_reads.jsonl"
TZ = "Europe/London"
ROWS_PER_RUN = 200_000   # source rows copied per table per run (whole issue times only): a cold archive catches up in a few builds
_LOCK = threading.Lock()

# (name, DuckDB type) in table order. record_id is a hash of what makes a record unique, so a rerun adds nothing.
COLUMNS = (
    ("record_id", "VARCHAR"), ("forecast", "VARCHAR"), ("location_id", "VARCHAR"), ("water_type", "VARCHAR"),
    ("issued_at", "TIMESTAMPTZ"), ("issue_day", "DATE"), ("valid_day", "DATE"), ("lead_days", "INTEGER"),
    ("model_version", "VARCHAR"), ("prediction", "DOUBLE"), ("interval_low", "DOUBLE"), ("interval_high", "DOUBLE"),
    ("category", "VARCHAR"), ("inputs", "VARCHAR"), ("inputs_detail", "VARCHAR"), ("baseline_name", "VARCHAR"),
    ("baseline_prediction", "DOUBLE"), ("evidence_status", "VARCHAR"), ("seal_id", "VARCHAR"), ("source", "VARCHAR"),
    ("archived_at", "TIMESTAMPTZ"), ("archive_lag_h", "DOUBLE"),
)
# A record copied more than this after its issue was backfilled from the log. Every field the source logged is issue
# time; but whether the page showed it depended on switches and display rules nobody logged, so for those forecasts a
# backfilled record's evidence status says "not logged" rather than read today's switches back into the past.
LIVE_COPY_H = 6.0
DISPLAY_DEPENDENT = {("ecoli_gt900", "forecast_points"), ("river_level", "shadow_river_level_ahead_v1")}
NOT_LOGGED_STATUS = "not logged: copied after issue, display state unknown"
NAMES = tuple(c for c, _ in COLUMNS)
OBS_COLUMNS = (("record_id", "VARCHAR"), ("observed_at", "TIMESTAMPTZ"), ("observation", "DOUBLE"),
               ("obs_source", "VARCHAR"), ("rule", "VARCHAR"), ("joined_at", "TIMESTAMPTZ"))
OBS_NAMES = tuple(c for c, _ in OBS_COLUMNS)
INPUT_STATES = ("complete", "partial", "missing", "fallback", "not logged")
_ARROW = {"VARCHAR": pa.string(), "TIMESTAMPTZ": pa.timestamp("us", tz="UTC"), "DATE": pa.date32(),
          "INTEGER": pa.int32(), "DOUBLE": pa.float64(), "BIGINT": pa.int64()}


# ---------------------------------------------------------------- seals

@dataclass(frozen=True)
class Seal:
    id: str
    forecasts: frozenset
    locations: frozenset      # resolved ids, or {"*"}
    valid_from: date
    valid_to: date
    read_on_or_after: date
    mode: str                 # "external" or "archive"
    record: str


class SealsUnresolved(ValueError):
    """The seals cannot be resolved to the places they protect. Nothing may be paired or scored until they can."""


BW_FILE = "bathing_waters_inland.json"
GROUP_KINDS = {"inland-river-bathing-waters": ("river",), "inland-lake-bathing-waters": ("lake",),
               "inland-bathing-waters": ("river", "lake")}


def _bathing_waters() -> list[dict]:
    """The inland bathing waters, for naming a record's place only: an unreadable file leaves spot ids, never a seal
    decision (seal_groups reads the file strictly)."""
    try:
        return json.loads((config.RAW / BW_FILE).read_text())
    except (OSError, ValueError):
        return []


def seal_groups(path: Path | None = None) -> tuple[dict[str, frozenset], frozenset]:
    """({group: ids}, every id) from the bathing-water file, or SealsUnresolved. Fails closed: a missing or unreadable
    file, a record without a string id and a kind of river or lake, or a group that comes out empty would otherwise
    shrink a seal to nothing, and its protected outcomes would be paired and scored (found in review, 15 Dec 2026)."""
    p = Path(path) if path else config.RAW / BW_FILE
    try:
        doc = json.loads(p.read_text())
    except (OSError, ValueError) as e:
        raise SealsUnresolved(f"{p.name} unreadable: {e}") from e
    if not isinstance(doc, list) or not doc:
        raise SealsUnresolved(f"{p.name}: not a non-empty list")
    bad = [b for b in doc if not (isinstance(b, dict) and isinstance(b.get("id"), str) and b["id"]
                                  and b.get("kind") in ("river", "lake"))]
    if bad:
        raise SealsUnresolved(f"{p.name}: {len(bad)} record(s) without an id and a kind of river or lake")
    groups = {g: frozenset(b["id"] for b in doc if b["kind"] in kinds) for g, kinds in GROUP_KINDS.items()}
    empty = [g for g, ids in groups.items() if not ids]
    if empty:
        raise SealsUnresolved(f"{p.name}: group(s) {', '.join(empty)} came out empty")
    return groups, frozenset(b["id"] for b in doc)


def load_seals(path: Path = SEALS_PATH, waters: Path | None = None) -> list[Seal]:
    """The seals in force, each resolved to the places it protects, or SealsUnresolved. A location is "*", a group
    in GROUP_KINDS, or a bathing water id in the file: an unknown name is an error, never a literal id that matches
    nothing."""
    try:
        doc = json.loads(Path(path).read_text())
        entries = doc["seals"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SealsUnresolved(f"seals file unreadable: {e}") from e
    groups, known = seal_groups(waters)
    # The frozen membership: a file that lost even one protected place (truncated, or an entry edited away) fails.
    frozen = doc.get("frozen_groups")
    if not isinstance(frozen, dict):
        raise SealsUnresolved("seals file has no frozen_groups")
    for g in GROUP_KINDS:
        if g == "inland-bathing-waters":
            want = set(frozen.get("inland-river-bathing-waters") or []) | set(frozen.get("inland-lake-bathing-waters") or [])
        else:
            want = frozen.get(g)
            if not isinstance(want, list) or not want:
                raise SealsUnresolved(f"seals file: frozen group {g} missing or empty")
            want = set(want)
        lost = sorted(want - groups[g])
        if lost:
            raise SealsUnresolved(f"group {g} lacks {len(lost)} frozen place(s): {', '.join(lost[:5])}")
        groups[g] = groups[g] | frozenset(want)
    out = []
    for s in entries:
        try:
            locs: set = set()
            for loc in s["locations"]:
                if loc == "*":
                    locs = {"*"}
                    break
                if loc in groups:
                    locs |= groups[loc]
                elif loc in known:
                    locs.add(loc)   # an id named in a seal: checked against the file here
                else:
                    raise SealsUnresolved(f"seal {s['id']}: location {loc!r} is no group or known bathing water")
            if not locs or not s["forecasts"]:
                raise SealsUnresolved(f"seal {s['id']}: covers no place or no forecast")
            if s["mode"] not in ("external", "archive"):
                raise SealsUnresolved(f"seal {s['id']}: unknown mode {s['mode']!r}")
            out.append(Seal(s["id"], frozenset(s["forecasts"]), frozenset(locs), date.fromisoformat(s["valid_from"]),
                            date.fromisoformat(s["valid_to"]), date.fromisoformat(s["read_on_or_after"]), s["mode"],
                            s["record"]))
        except SealsUnresolved:
            raise
        except (KeyError, TypeError, ValueError) as e:
            raise SealsUnresolved(f"seal {s.get('id') if isinstance(s, dict) else s!r}: malformed: {e}") from e
    return out


def seal_of(forecast: str, location_id: str, valid_day, seals: list[Seal]) -> Seal | None:
    """The first seal covering this record, else None."""
    day = pd.Timestamp(valid_day).date()
    loc = _bare(location_id)
    for s in seals:
        if (forecast in s.forecasts and s.valid_from <= day <= s.valid_to
                and ("*" in s.locations or loc in s.locations)):
            return s
    return None


def seal_ids(df: pd.DataFrame, seals: list[Seal]) -> pd.Series:
    """seal_of for each record in `df` (forecast, location_id, valid_day), as ids; None where unsealed."""
    if df.empty:
        return pd.Series([], dtype=object)
    keys = df[["forecast", "location_id", "valid_day"]].astype(str).drop_duplicates()
    found = {tuple(k): (s.id if (s := seal_of(*k, seals)) else None) for k in keys.itertuples(index=False)}
    return pd.Series([found[tuple(k)] for k in df[["forecast", "location_id", "valid_day"]].astype(str)
                      .itertuples(index=False)], index=df.index, dtype=object)


def _bare(location_id: str) -> str:
    """A bathing water's id without the spot prefix: spots.csv names them bw-<id>."""
    s = str(location_id)
    return s[3:] if s.startswith("bw-") else s


# ---------------------------------------------------------------- the store

def _conn(path: Path | None = None, sealed: bool = False) -> duckdb.DuckDBPyConnection:
    path = Path(path) if path else config.state_write(SEALED_FILE if sealed else ARCHIVE_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    if sealed:
        con.execute(f"CREATE TABLE IF NOT EXISTS observed_sealed_v1 (seal_id VARCHAR, "
                    f"{', '.join(f'{c} {k}' for c, k in OBS_COLUMNS)})")
        return con
    con.execute(f"CREATE TABLE IF NOT EXISTS archive_v1 ({', '.join(f'{c} {k}' for c, k in COLUMNS)})")
    con.execute(f"CREATE TABLE IF NOT EXISTS observed_v1 ({', '.join(f'{c} {k}' for c, k in OBS_COLUMNS)})")
    con.execute("CREATE TABLE IF NOT EXISTS watermarks (source VARCHAR PRIMARY KEY, last_issued_ms BIGINT)")
    return con


def _arrow(df: pd.DataFrame, columns) -> pa.Table:
    arrays = []
    for name, kind in columns:
        t = _ARROW[kind.split()[0]]
        v = df[name] if name in df else pd.Series([None] * len(df))
        if pa.types.is_timestamp(t):
            v = pd.to_datetime(v, utc=True)
            arrays.append(pa.array(v, type=t, from_pandas=True))
        elif pa.types.is_date(t):
            arrays.append(pa.array([None if pd.isna(x) else pd.Timestamp(x).date() for x in v], type=t))
        elif t == pa.string():
            arrays.append(pa.array([None if x is None or (isinstance(x, float) and np.isnan(x)) else str(x) for x in v],
                                   type=t))
        else:
            arrays.append(pa.array(pd.to_numeric(v, errors="coerce"), type=t, from_pandas=True))
    return pa.Table.from_arrays(arrays, names=[c for c, _ in columns])


def insert(con: duckdb.DuckDBPyConnection, table: str, df: pd.DataFrame, columns=COLUMNS) -> int:
    """Insert the rows of `df` whose key (record_id, and observed_at for observations) is not already there, once
    each. No primary key: its index made the file six times the size of the data. Returns how many were new."""
    if df.empty:
        return 0
    names = [c for c, _ in columns]
    key = ["record_id"] + (["observed_at"] if "observed_at" in names else [])
    before = con.execute(f"SELECT count(*) FROM {table}").fetchall()[0][0]
    con.register("_va_rows", _arrow(df, columns))
    try:
        on = " AND ".join(f"n.{k} IS NOT DISTINCT FROM t.{k}" for k in key)
        cols = ", ".join(names)
        con.execute(f"""INSERT INTO {table} ({cols})
                        SELECT {cols} FROM (SELECT *, row_number() OVER (PARTITION BY {', '.join(key)}) AS _k FROM _va_rows) n
                        WHERE _k = 1 AND NOT EXISTS (SELECT 1 FROM {table} t WHERE {on})""").fetchall()
    finally:
        con.unregister("_va_rows")
    return con.execute(f"SELECT count(*) FROM {table}").fetchall()[0][0] - before


def read(con: duckdb.DuckDBPyConnection, sql: str, params=(), times=()) -> pd.DataFrame:
    """A query as a frame, with the named columns (selected as epoch_ms(...) AS name) made UTC times. DuckDB wants pytz
    to hand back zoned times, which the project does not install (as forecast_log reads them)."""
    df = con.execute(sql, list(params)).df()
    for c in times:
        df[c] = pd.to_datetime(df[c], unit="ms", utc=True)
    return df


def record_ids(df: pd.DataFrame) -> pd.Series:
    """A stable id from forecast, location, issue time (ms), valid day, lead and model version."""
    ms = pd.to_datetime(df["issued_at"], utc=True).astype("int64") // 10**6
    keys = (df["forecast"].astype(str) + "|" + df["location_id"].astype(str) + "|" + ms.astype(str) + "|"
            + pd.to_datetime(df["valid_day"]).dt.strftime("%Y-%m-%d") + "|" + df["lead_days"].astype(str) + "|"
            + df["model_version"].fillna("").astype(str))
    return keys.map(lambda k: hashlib.sha1(k.encode()).hexdigest()[:24])


def finish(df: pd.DataFrame, seals: list[Seal], now) -> pd.DataFrame:
    """Fill the columns every record has: its id, the seal it falls under, when it was archived."""
    if df.empty:
        return pd.DataFrame(columns=NAMES)
    df = df.copy()
    df["issued_at"] = pd.to_datetime(df["issued_at"], utc=True)
    if "issue_day" not in df:
        df["issue_day"] = df["issued_at"].dt.tz_convert(TZ).dt.date
    df["valid_day"] = pd.to_datetime(df["valid_day"]).dt.date
    df["lead_days"] = pd.to_numeric(df["lead_days"]).astype(int)
    df["record_id"] = record_ids(df)
    df["seal_id"] = seal_ids(df, seals)
    df["archived_at"] = pd.Timestamp(now).tz_convert("UTC")
    df["archive_lag_h"] = ((df["archived_at"] - df["issued_at"]).dt.total_seconds() / 3600).round(2)
    late = df["archive_lag_h"] > LIVE_COPY_H
    dep = pd.Series([(f, s) in DISPLAY_DEPENDENT for f, s in zip(df["forecast"], df.get("source", pd.Series(None, index=df.index)))],
                    index=df.index, dtype=bool)
    df.loc[late & dep, "evidence_status"] = NOT_LOGGED_STATUS
    return df.reindex(columns=NAMES)


# ---------------------------------------------------------------- source tables (archive_tables)

def _point_locations(pts: pd.DataFrame) -> pd.Series:
    """A bathing water's id where the point is one (4 dp, as forecast_log.match_points_to_sites), else the spot's id,
    else pt:<lat>,<lon>."""
    key = pts["lat"].round(4).astype(str) + "," + pts["lon"].round(4).astype(str)
    out = pd.Series(None, index=pts.index, dtype=object)
    bws = pd.DataFrame(_bathing_waters())
    if len(bws):
        k = bws["lat"].round(4).astype(str) + "," + bws["lon"].round(4).astype(str)
        out = key.map(dict(zip(k, bws["id"])))
    try:
        from dipcast.forecast_log import spot_list
        sp = spot_list()
        k = sp["lat"].round(4).astype(str) + "," + sp["lon"].round(4).astype(str)
        out = out.fillna(key.map(dict(zip(k, sp["id"].map(_bare)))))
    except Exception as e:  # noqa: BLE001 - a missing spot list leaves coordinates
        log.info("verification archive: no spot list: %s", e)
    return out.fillna("pt:" + key)


def ecoli_base_rates() -> dict:
    """{E. coli model stamp: base rate by water type}: the committed table of past models (forecasts.v1.json,
    ecoli_gt900.baseline_by_stamp, each worked out from the model files in git), and the model in the checkout under its
    own stamp. A record stamped with none of these, or with no stamp (before 28 Sep 2026), gets no baseline: a base
    rate read from today's file would not be what the forecast had."""
    out = {k: v for k, v in _meta()["ecoli_gt900"].get("baseline_by_stamp", {}).items() if not k.startswith("_")}
    try:
        from dipcast.model import ecoli
        from dipcast.model.forecast import model_version
        k = re.search(r"ecoli=([0-9a-f]{8})", model_version())
        em = ecoli.load()
        rate = (em.meta.get("base_rate_by_type") if em else None) or {}
        if k and rate:
            out.setdefault(k.group(1), rate)
    except Exception as e:  # noqa: BLE001 - the committed table stands alone
        log.info("verification archive: current E. coli stamp not read: %s", e)
    return out


def from_forecast_points(df: pd.DataFrame) -> pd.DataFrame:
    """forecast_points: the spot's sewage spill risk and its E. coli chance, each a record per target day."""
    if df.empty:
        return pd.DataFrame()
    df = df.assign(location_id=_point_locations(df), valid_day=df["target_day"], lead_days=df["lead"],
                   water_type=df["mode"], model_version=df["version"])
    members = df["risk_members"] if "risk_members" in df else pd.Series([None] * len(df), index=df.index)
    def spread(m, f):
        """The members' lowest or highest risk where every member has one (as the page's band), else NaN."""
        if not isinstance(m, list | tuple | np.ndarray) or np.ndim(m) != 1 or not len(m):
            return np.nan
        try:   # DuckDB hands a list with a missing member back as a masked array
            v = np.ma.filled(np.ma.asarray(m, dtype=float), np.nan)
        except (TypeError, ValueError):
            v = np.array([np.nan if x is None else float(x) for x in m])
        return float(f(v)) if np.isfinite(v).all() else np.nan
    lo, hi = members.map(lambda m: spread(m, np.min)), members.map(lambda m: spread(m, np.max))
    risk = df.assign(forecast="river_sewage_risk", prediction=df["risk"], interval_low=lo, interval_high=hi,
                     inputs=np.where(df["risk"].isna(), "missing", "not logged"),
                     inputs_detail="forecast_points logs no data status for the risk",
                     baseline_name="persistence: risk right now at issue", baseline_prediction=df["now_risk"],
                     evidence_status="production", source="forecast_points")
    ec = df[df["p_ecoli"].notna() | df["rain_48h"].notna()]
    stamp = ec["version"].astype(str).str.extract(r"ecoli=([0-9a-f]{8})", expand=False)
    rates = ecoli_base_rates()
    base = [rates.get(k, {}).get(m, np.nan) if isinstance(k, str) else np.nan for k, m in zip(stamp, ec["mode"])]
    # The page's rule since 8 Dec 2026 (levels.js, ecoliUntested): the river figure counts in the level May to
    # September and stays out of the main view October to April. Lakes never show it.
    season = pd.to_datetime(ec["target_day"]).dt.month.between(5, 9)
    ecoli = ec.assign(forecast="ecoli_gt900", prediction=ec["p_ecoli"],
                      inputs=np.where(ec["p_ecoli"].isna(), "missing", np.where(ec["rain_48h"].isna(), "partial", "complete")),
                      inputs_detail="rain in the 48 hours to the sampling hour",
                      baseline_name="climatology: the base rate in the E. coli model the forecast was stamped with",
                      baseline_prediction=base,
                      evidence_status=np.where((ec["mode"] == "river") & season, "production", "computed"),
                      source="forecast_points")
    return pd.concat([risk, ecoli], ignore_index=True)


def from_water_temp_days(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    from dipcast.water_temp_ahead import GIVE_OR_TAKE_C
    today = df[df["lead"] == 0].set_index(["issued_at", "spot"])["temp_c"]
    base = pd.Series(list(zip(df["issued_at"], df["spot"]))).map(today.to_dict()).to_numpy()
    return df.assign(forecast="water_temp", location_id=df["spot"].map(_bare), water_type=df["kind"],
                     valid_day=df["target_day"], lead_days=df["lead"], model_version=df["version"],
                     prediction=df["temp_c"], interval_low=df["temp_c"] - GIVE_OR_TAKE_C,
                     interval_high=df["temp_c"] + GIVE_OR_TAKE_C,
                     inputs=np.where(df["temp_c"].isna(), "missing", "complete"), inputs_detail=df["route"],
                     baseline_name="persistence: the same issue's figure for today", baseline_prediction=base,
                     evidence_status="production", source="water_temp_days_v1")


def from_river_level(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    from dipcast import river_level_ahead as rla
    shown = bool(rla.setting())
    used, total = df["cells_used"].fillna(0), df["cells_total"].fillna(0)
    inputs = np.where(df["pred_m"].isna() | (used == 0), "missing", np.where(used < total, "partial", "complete"))
    return df.assign(forecast="river_level", location_id=df["gauge"], water_type="river", issue_day=df["issue_day"],
                     valid_day=df["target_day"], lead_days=df["lead"], model_version=df["version"],
                     prediction=df["pred_m"], category=df["pred_band"], inputs=inputs,
                     inputs_detail="rain cells " + used.astype(int).astype(str) + " of " + total.astype(int).astype(str),
                     baseline_name="persistence: gauge level at issue", baseline_prediction=df["now_m"],
                     evidence_status=np.where(shown & df["lead"].isin(rla.SHOWN), "production", "shadow"),
                     source="shadow_river_level_ahead_v1")


def from_lake_range(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    inputs = np.where(df["median"].isna(), "missing",
                      np.where(df["rain_48h"].isna() | df["rain_24h"].isna(), "partial", "complete"))
    loc = df["bw_id"].fillna("pt:" + df["lat"].round(4).astype(str) + "," + df["lon"].round(4).astype(str))
    return df.assign(forecast="lake_ecoli_range", location_id=loc.map(_bare), water_type="lake",
                     issue_day=df["issue_day"], valid_day=df["target_day"], lead_days=df["lead"],
                     model_version=df["version"].fillna("") + ";" + df["model_sha"].fillna("").str[:12],
                     prediction=df["median"], interval_low=df["low"], interval_high=df["high"], category=df["basis"],
                     inputs=inputs, inputs_detail="basis " + df["basis"].fillna("?"), baseline_name=None,
                     baseline_prediction=np.nan, evidence_status="computed", source="shadow_lake_range_v1")


def from_published_lake_range(df: pd.DataFrame) -> pd.DataFrame:
    """What the lake spot's page published (lake_range.log_published): the figures as shown, two significant figures.
    At Waterhead and Calfclose Bay the place is the spot (the range is on the lake's sampled sites, no one bathing
    water); elsewhere the bathing water, else the coordinates."""
    if df.empty:
        return pd.DataFrame()
    shown = df["shown"].fillna(False).astype(bool)
    pt = "pt:" + df["lat"].round(4).astype(str) + "," + df["lon"].round(4).astype(str)
    loc = df["spot_id"].fillna(df["bw_id"]).fillna(pt)
    detail = "basis " + df["basis"].fillna("?") + np.where(df["lake_sites"].notna(), "; sites " + df["lake_sites"].fillna(""), "") + \
        np.where(df["direction"].notna(), "; usual " + df["usual"].astype(str) + ", " + df["direction"].fillna(""), "")
    return df.assign(forecast="lake_ecoli_range_published", location_id=loc.map(_bare), water_type="lake",
                     issue_day=df["issue_day"], valid_day=df["target_day"], lead_days=df["lead"],
                     model_version=df["version"].fillna("") + ";" + df["model_sha"].fillna("").str[:12],
                     prediction=df["median"], interval_low=df["low"], interval_high=df["high"], category=df["basis"],
                     inputs=np.where(shown, "complete", "missing"), inputs_detail=detail, baseline_name=None,
                     baseline_prediction=np.nan, evidence_status="production", source="published_lake_range_v1")


def from_ml_v2(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    fell = df["used"].fillna("") != "model"
    return df.assign(forecast="ecoli_gt900_ml_v2_live", location_id=df["bw_id"].map(_bare), water_type="river",
                     issue_day=df["issue_day"], valid_day=df["issue_day"], lead_days=0,
                     model_version=df["version"].fillna("") + ";" + df["model_sha256"].fillna("").str[:12],
                     prediction=df["p_model"], inputs=np.where(fell, "fallback", "complete"),
                     inputs_detail=df["fallback_reason"], baseline_name="production p_ecoli_gt900 on the same line",
                     baseline_prediction=df["p_production"], evidence_status="shadow", source="shadow_ml_v2_live")


def from_engine(df: pd.DataFrame) -> pd.DataFrame:
    """The forecast engine shadow (src/dipcast/engine/, docs/FORECAST-ENGINE-2026-12.md): one record per model per line.
    The model is in model_version (name@version+sha), so competing models never share a record id. The prediction is
    what the engine served, fallbacks included (inputs "fallback"); the interval is the model's 10th to 90th
    percentile, as E. coli counts so it is compared with the sample as issued."""
    if df.empty:
        return pd.DataFrame()
    fell = df["used"].astype(str) != df["model"].astype(str)
    lo = np.power(10.0, pd.to_numeric(df["q10"], errors="coerce"))
    hi = np.power(10.0, pd.to_numeric(df["q90"], errors="coerce"))
    return df.assign(forecast="ecoli_gt900_engine", location_id=_point_locations(df), valid_day=df["target_day"],
                     lead_days=df["lead"],
                     model_version=df["model"].astype(str) + "@" + df["model_version"].astype(str) + "+" + df["model_sha"].astype(str),
                     prediction=df["p"], interval_low=lo, interval_high=hi,
                     inputs=np.where(df["p"].isna(), "missing", np.where(fell, "fallback", "complete")),
                     inputs_detail=df["fallback_reason"], baseline_name="production p_ecoli_gt900 on the same line",
                     baseline_prediction=df["p_production"], evidence_status="shadow", source="shadow_engine_v1")


@dataclass(frozen=True)
class Source:
    table: str
    columns: tuple            # selected; TIMESTAMPTZ columns as epoch_ms
    times: tuple
    convert: object
    where: str = ""


SOURCES = (
    Source("forecast_points", ("issued_at", "lat", "lon", "mode", "target_day", "lead", "risk", "now_risk", "p_ecoli",
                               "rain_48h", "version", "risk_members"), ("issued_at",), from_forecast_points),
    Source("water_temp_days_v1", ("issued_at", "spot", "kind", "lead", "target_day", "temp_c", "route", "version"),
           ("issued_at",), from_water_temp_days),
    Source("shadow_river_level_ahead_v1", ("issued_at", "issue_day", "gauge", "lead", "target_day", "now_m", "pred_m",
                                           "pred_band", "cells_used", "cells_total", "version"), ("issued_at",),
           from_river_level),
    Source("shadow_lake_range_v1", ("issued_at", "issue_day", "lat", "lon", "bw_id", "basis", "target_day", "lead",
                                    "rain_48h", "rain_24h", "median", "low", "high", "model_sha", "version"),
           ("issued_at",), from_lake_range),
    Source("published_lake_range_v1", ("issued_at", "issue_day", "lat", "lon", "spot_id", "bw_id", "lake_sites",
                                       "basis", "target_day", "lead", "shown", "median", "low", "high", "usual",
                                       "direction", "model_sha", "version"), ("issued_at",), from_published_lake_range),
    Source("shadow_ml_v2_live", ("issued_at", "issue_day", "bw_id", "p_model", "p_production", "used",
                                 "fallback_reason", "model_sha256", "version"), ("issued_at",), from_ml_v2),
)
# Sources kept as files rather than state tables: (watermark name, reader, convert). The engine's log is monthly Parquet
# (engine/storage.py); its reader takes the watermark and the row budget and returns (rows, last issue copied in ms).
FILE_SOURCES = (("shadow_engine_v1", "engine", from_engine),)


def archive_tables(now, state_db: Path | None = None, archive_db: Path | None = None, seals: list[Seal] | None = None,
                   per_run: int = ROWS_PER_RUN) -> dict:
    """Copy up to `per_run` new issues from each source table into the archive. Returns {table: records added}."""
    from dipcast.forecast_log import _LOCK as STATE_LOCK
    from dipcast.forecast_log import _conn as state_conn
    seals = load_seals() if seals is None else seals
    out = {}
    con = _conn(archive_db)
    try:
        marks = dict(con.execute("SELECT source, last_issued_ms FROM watermarks").fetchall())
        for s in SOURCES:
            try:
                with STATE_LOCK:
                    sc = state_conn(state_db)
                    try:
                        have = {r[0] for r in sc.execute(f"DESCRIBE {s.table}").fetchall()} if _exists(sc, s.table) else set()
                        if not have:
                            out[s.table] = "no table"
                            continue
                        cols = [c for c in s.columns if c in have]
                        mark = marks.get(s.table, -1)
                        # The issue time of the per_run-th new row: every row up to it is copied, so an issue is
                        # never split between runs. (forecast_points stamps each spot's rows with their own time.)
                        upto = sc.execute(
                            f"SELECT max(t) FROM (SELECT epoch_ms(issued_at) AS t FROM {s.table} "
                            "WHERE epoch_ms(issued_at) > ? ORDER BY t LIMIT ?)", [mark, per_run]).fetchall()[0][0]
                        if upto is None:
                            out[s.table] = 0
                            continue
                        sel = ", ".join(f"epoch_ms({c}) AS {c}" if c in s.times else c for c in cols)
                        df = read(sc, f"SELECT {sel} FROM {s.table} WHERE epoch_ms(issued_at) > ? "
                                      "AND epoch_ms(issued_at) <= ?", [mark, upto], times=[c for c in s.times if c in cols])
                    finally:
                        sc.close()
                for c in s.columns:
                    if c not in df:
                        df[c] = None
                recs = finish(s.convert(df), seals, now)
                n = insert(con, "archive_v1", recs)
                con.execute("INSERT OR REPLACE INTO watermarks VALUES (?, ?)", [s.table, int(upto)]).fetchall()
                out[s.table] = n
            except Exception as e:  # noqa: BLE001 - one source failing leaves the others
                log.warning("verification archive: %s not copied: %s", s.table, e)
                out[s.table] = f"error: {e}"
        for name, _, convert in FILE_SOURCES:
            try:
                from dipcast.engine import storage
                df, upto = storage.read_since(marks.get(name, -1), per_run,
                                              Path(state_db).parent if state_db else None)
                if upto is None:
                    out[name] = 0
                    continue
                n = insert(con, "archive_v1", finish(convert(df), seals, now))
                con.execute("INSERT OR REPLACE INTO watermarks VALUES (?, ?)", [name, int(upto)]).fetchall()
                out[name] = n
            except Exception as e:  # noqa: BLE001
                log.warning("verification archive: %s not copied: %s", name, e)
                out[name] = f"error: {e}"
    finally:
        con.close()
    return out


def _exists(con, table: str) -> bool:
    return bool(con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = ?", [table]).fetchall()[0][0])


# ---------------------------------------------------------------- prospective files (capture_files)

def from_daily_file(doc: dict | None, key: str, forecast: str, water_type: str, source: str) -> pd.DataFrame:
    """Every site and day in a sea temperature ("sites") or wave ("beaches") file, issued at the file's fetch time,
    the lead counted from the file's own UK day."""
    if not isinstance(doc, dict) or not isinstance(doc.get(key), dict) or not doc.get("fetched_at"):
        return pd.DataFrame()
    issued = pd.Timestamp(doc["fetched_at"])
    issued = issued.tz_localize("UTC") if issued.tzinfo is None else issued.tz_convert("UTC")
    day0 = issued.tz_convert(TZ).date()
    rows = []
    for site, vals in doc[key].items():
        if not isinstance(vals, dict):
            continue
        first = vals.get(day0.isoformat())
        for d, v in vals.items():
            try:
                lead = (date.fromisoformat(d) - day0).days
            except (TypeError, ValueError):
                continue
            if lead < 0:
                continue
            ok = isinstance(v, int | float) and np.isfinite(v)
            rows.append({"location_id": str(site), "valid_day": d, "lead_days": lead,
                         "prediction": float(v) if ok else np.nan, "inputs": "complete" if ok else "missing",
                         "baseline_prediction": float(first) if isinstance(first, int | float) else np.nan})
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    return df.assign(forecast=forecast, water_type=water_type, issued_at=issued, issue_day=day0,
                     model_version=str(doc.get("product") or doc.get("source") or source),
                     baseline_name="persistence: the same file's figure for its own day",
                     evidence_status="prospective", source=source)


def from_prf(sites: list[dict] | None) -> pd.DataFrame:
    """The EA's pollution risk forecast where it provides one (origin PRF_PROVIDED), as the build read it."""
    rows = []
    for s in sites or []:
        a = s.get("advice") or {}
        if a.get("origin") != "PRF_PROVIDED" or a.get("state") not in ("increased", "no_increased_risk"):
            continue
        at = pd.Timestamp(a["predicted_at"]).tz_convert("UTC")
        rows.append({"location_id": str(s.get("id")), "water_type": s.get("kind") or "coastal", "issued_at": at,
                     "valid_day": at.tz_convert(TZ).date(), "lead_days": 0,
                     "prediction": 1.0 if a["state"] == "increased" else 0.0, "category": a["state"],
                     "inputs": "complete", "inputs_detail": f"published {a.get('published_at')}"})
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).assign(forecast="ea_prf", model_version="EA stp-risk-prediction",
                                     evidence_status="external", source="EA bathing water risk prediction")


def _logged_today(con, forecast: str, day: date) -> bool:
    return bool(con.execute("SELECT count(*) FROM archive_v1 WHERE forecast = ? AND issue_day = ?",
                            [forecast, day]).fetchall()[0][0])


def capture_files(now, archive_db: Path | None = None, seals: list[Seal] | None = None, coastal_sites=None,
                  sea_doc=None, waves_doc=None, fetch_waves=None) -> dict:
    """The prospective log. Sea temperature from the file the build kept (sea_temp_last.json), else the release's;
    waves from the file the build kept when its switch is on, else the release's once a UK day; the EA's forecasts
    from the coastal snapshot. Returns {forecast: records added}."""
    from dipcast import sea_temp, waves_ahead
    seals = load_seals() if seals is None else seals
    today = pd.Timestamp(now).tz_convert(TZ).date()
    out = {}
    con = _conn(archive_db)
    try:
        def kept(name):
            try:
                return json.loads((config.STATE / name).read_text())
            except (OSError, ValueError):
                return None
        if sea_doc is None:
            sea_doc = kept(sea_temp.KEPT_NAME)
            if (sea_doc is None or sea_temp.issue_day(sea_doc) < today) and not _logged_today(con, "sea_temp", today):
                sea_doc = sea_temp.load() or sea_doc
        if waves_doc is None:
            waves_doc = kept(waves_ahead.KEPT_NAME) if waves_ahead.on() else None
            if (waves_doc is None or sea_temp.issue_day(waves_doc) < today) and not _logged_today(con, "wave_height", today):
                waves_doc = waves_ahead.load(fetch=fetch_waves) or waves_doc
        for forecast, df in (("sea_temp", from_daily_file(sea_doc, "sites", "sea_temp", "sea", "sea temperature file")),
                             ("wave_height", from_daily_file(waves_doc, "beaches", "wave_height", "sea", "wave file")),
                             ("ea_prf", from_prf(coastal_sites))):
            try:
                out[forecast] = insert(con, "archive_v1", finish(df, seals, now))
            except Exception as e:  # noqa: BLE001
                log.warning("verification archive: %s not captured: %s", forecast, e)
                out[forecast] = f"error: {e}"
    finally:
        con.close()
    return out


# ---------------------------------------------------------------- observations (join_observations)

ECOLI_RULE = "latest issue before the sample time on the sample's local day, per lead (as forecast_log.verify_ecoli)"


def ecoli_observations(recs: pd.DataFrame, samples: pd.DataFrame) -> pd.DataFrame:
    """EA samples paired with E. coli records: for each sample, forecast and lead, the record issued last before the
    sample time whose valid day is the sample's local day."""
    if recs.empty or samples is None or samples.empty:
        return pd.DataFrame(columns=OBS_NAMES)
    s = samples.dropna(subset=["bw_id", "sample_time", "ecoli"]).copy()
    s["sample_time"] = pd.to_datetime(s["sample_time"], utc=True)
    s["valid_day"] = s["sample_time"].dt.tz_convert(TZ).dt.date
    s["location_id"] = s["bw_id"].astype(str).map(_bare)
    r = recs.assign(valid_day=pd.to_datetime(recs["valid_day"]).dt.date)
    m = r.merge(s[["location_id", "valid_day", "sample_time", "ecoli"]], on=["location_id", "valid_day"])
    m = m[m["issued_at"] < m["sample_time"]]
    if m.empty:
        return pd.DataFrame(columns=OBS_NAMES)
    m = m.sort_values("issued_at").groupby(["forecast", "location_id", "sample_time", "lead_days"], as_index=False).last()
    return pd.DataFrame({"record_id": m["record_id"], "observed_at": m["sample_time"], "observation": m["ecoli"].astype(float),
                         "obs_source": "EA bathing water sample (ecoli_samples.parquet)", "rule": ECOLI_RULE})


def same_day_observations(recs: pd.DataFrame, rule: str, obs_source: str) -> pd.DataFrame:
    """For records whose later issues carry the valid day's own value: the gauge level at the first issue on the valid
    day (river_level's baseline), or the provider's figure for its own day (sea_temp, wave_height lead 0)."""
    if recs.empty:
        return pd.DataFrame(columns=OBS_NAMES)
    r = recs.assign(valid_day=pd.to_datetime(recs["valid_day"]).dt.date, issue_day=pd.to_datetime(recs["issue_day"]).dt.date)
    if rule == "level":
        obs = r[r["baseline_prediction"].notna()].sort_values("issued_at").groupby(["location_id", "issue_day"]).first()
        obs = obs.reset_index()[["location_id", "issue_day", "issued_at", "baseline_prediction"]].rename(
            columns={"issue_day": "valid_day", "issued_at": "observed_at", "baseline_prediction": "observation"})
        text = "gauge level logged at the first issue on the valid day (now_m)"
    else:
        obs = r[(r["lead_days"] == 0) & r["prediction"].notna()].sort_values("issued_at").groupby(["location_id", "issue_day"]).last()
        obs = obs.reset_index()[["location_id", "issue_day", "issued_at", "prediction"]].rename(
            columns={"issue_day": "valid_day", "issued_at": "observed_at", "prediction": "observation"})
        text = "the provider's own figure for the day, in the file issued that day (a model value, not a measurement)"
    m = r[r["lead_days"] > 0].merge(obs, on=["location_id", "valid_day"])
    m = m[m["observed_at"] > m["issued_at"]]
    return pd.DataFrame({"record_id": m["record_id"], "observed_at": m["observed_at"], "observation": m["observation"],
                         "obs_source": obs_source, "rule": text})


def join_observations(now, archive_db: Path | None = None, sealed_db: Path | None = None,
                      seals: list[Seal] | None = None, samples: pd.DataFrame | None = None) -> dict:
    """Join what verifies each record, keeping sealed outcomes out of the development store. Returns counts."""
    seals = load_seals() if seals is None else seals
    if not seals:   # an empty list would pair and score everything: fail closed
        raise SealsUnresolved("no seals given: pairing and scoring need them")
    by_id = {s.id: s for s in seals}
    if samples is None:
        p = config.state_read("ecoli_samples.parquet")
        samples = pd.read_parquet(p) if p.exists() else pd.DataFrame()
    cols = "record_id, forecast, location_id, epoch_ms(issued_at) AS issued_at, issue_day, valid_day, lead_days, " \
           "prediction, baseline_prediction, seal_id, model_version"
    con = _conn(archive_db)
    try:
        skipped = 0

        def recs(forecasts):
            """The records to pair, without those an external seal covers: their outcomes are not even paired here."""
            nonlocal skipped
            q = ", ".join("?" * len(forecasts))
            r = read(con, f"SELECT {cols} FROM archive_v1 WHERE forecast IN ({q})", forecasts, times=["issued_at"])
            s = seal_ids(r, seals).fillna(r["seal_id"]) if len(r) else pd.Series([], dtype=object)
            ext = s.map(lambda x: isinstance(x, str) and (x not in by_id or by_id[x].mode == "external"))
            skipped += int(ext.sum())
            return r[~ext.astype(bool)] if len(r) else r
        found = [ecoli_observations(recs(["ecoli_gt900", "lake_ecoli_range", "lake_ecoli_range_published",
                                         "ecoli_gt900_ml_v2_live"]), samples),
                 # The engine's competing models are paired model by model: pooled, the latest record of any model
                 # before a sample would stand for all of them.
                 *[ecoli_observations(g, samples) for _, g in recs(["ecoli_gt900_engine"]).groupby("model_version")],
                 same_day_observations(recs(["river_level"]), "level", "EA gauge reading as logged by the build")]
        for f in ("sea_temp", "wave_height"):
            found.append(same_day_observations(recs([f]), "provider", "Copernicus daily file"))
        obs = pd.concat([f for f in found if len(f)], ignore_index=True) if any(len(f) for f in found) else \
            pd.DataFrame(columns=OBS_NAMES)
        if obs.empty:
            return {"observed": 0, "sealed_kept_apart": 0, "sealed_records_not_paired": skipped}
        meta = read(con, "SELECT record_id, forecast, location_id, valid_day, seal_id FROM archive_v1 WHERE record_id IN "
                         "(SELECT unnest(?::VARCHAR[]))", [list(obs["record_id"].unique())])
        meta["seal_now"] = seal_ids(meta, seals)
        meta["seal"] = meta["seal_now"].fillna(meta["seal_id"])
        obs = obs.merge(meta[["record_id", "seal"]], on="record_id", how="left")
        obs["joined_at"] = pd.Timestamp(now).tz_convert("UTC")
        mode = obs["seal"].map(lambda s: by_id[s].mode if isinstance(s, str) and s in by_id else
                               ("external" if isinstance(s, str) else None))
        open_ = obs[mode.isna()]
        apart = obs[mode == "archive"]
        n_open = insert(con, "observed_v1", open_, OBS_COLUMNS)
    finally:
        con.close()
    n_apart = 0
    if len(apart):
        sc = _conn(sealed_db, sealed=True)
        try:
            n_apart = insert(sc, "observed_sealed_v1", apart.rename(columns={"seal": "seal_id"}),
                             (("seal_id", "VARCHAR"),) + OBS_COLUMNS)
        finally:
            sc.close()
    return {"observed": n_open, "sealed_kept_apart": n_apart, "sealed_records_not_paired": skipped}


# ---------------------------------------------------------------- the development report

def _meta() -> dict:
    return json.loads(FORECASTS_PATH.read_text())["forecasts"]


def scores(g: pd.DataFrame, kind: str, threshold) -> dict:
    """The main figures for one group of observed records."""
    out = {"n": int(len(g))}
    p, y, b = (g["prediction"].to_numpy(float), g["observation"].to_numpy(float), g["baseline_prediction"].to_numpy(float))
    if kind == "probability":
        hit = (y > threshold).astype(float)
        out.update(brier=float(np.mean((p - hit) ** 2)), observed_share=float(hit.mean()))
        ok = np.isfinite(b)
        if ok.any():
            out.update(baseline_brier=float(np.mean((b[ok] - hit[ok]) ** 2)),
                       brier_gain=float(np.mean((b[ok] - hit[ok]) ** 2) - np.mean((p[ok] - hit[ok]) ** 2)), n_baseline=int(ok.sum()))
    elif kind in ("continuous", "range"):
        if kind == "range":   # E. coli is scored on the log scale: a count is not a temperature
            p, y = np.log10(np.clip(p, 1, None)), np.log10(np.clip(y, 1, None))
        e = p - y
        out.update(mae=float(np.mean(np.abs(e))), bias=float(np.mean(e)), rmse=float(np.sqrt(np.mean(e ** 2))))
        ok = np.isfinite(b)
        if ok.any() and kind == "continuous":
            mae_b = float(np.mean(np.abs(b[ok] - y[ok])))
            out.update(baseline_mae=mae_b, mae_gain=mae_b - float(np.mean(np.abs(e[ok]))), n_baseline=int(ok.sum()))
    elif kind == "category":
        out.update(agree=float(np.mean(p == y)))
    lo, hi = g["interval_low"].to_numpy(float), g["interval_high"].to_numpy(float)
    has = np.isfinite(lo) & np.isfinite(hi)
    if has.any():
        yy = g["observation"].to_numpy(float)[has]
        out.update(interval_coverage=float(np.mean((yy >= lo[has]) & (yy <= hi[has]))), n_interval=int(has.sum()))
    return out


def report(now, archive_db: Path | None = None, seals: list[Seal] | None = None, out_path: Path | None = None,
           spill_delays: dict | None = None) -> dict:
    """The development report: unsealed records only, with what is sealed counted beside them."""
    seals = load_seals() if seals is None else seals
    if not seals:   # an empty list would pair and score everything: fail closed
        raise SealsUnresolved("no seals given: pairing and scoring need them")
    meta = _meta()
    con = _conn(archive_db)
    try:
        counts = read(con, "SELECT forecast, location_id, valid_day, seal_id, inputs, evidence_status, count(*) AS n "
                           "FROM archive_v1 GROUP BY ALL")
        obs = read(con, """SELECT a.record_id, a.forecast, a.location_id, a.water_type, epoch_ms(a.issued_at) AS issued_at,
                                  a.valid_day, a.lead_days, a.prediction, a.interval_low, a.interval_high,
                                  a.baseline_prediction, a.seal_id, a.model_version, a.inputs, o.observation
                           FROM archive_v1 a JOIN observed_v1 o USING (record_id)""", times=["issued_at"])
        split = [f for f, m in meta.items() if m.get("split_by") == "model_version"]
        kinds = read(con, f"SELECT forecast, model_version, inputs, count(*) AS n FROM archive_v1 WHERE forecast IN "
                          f"({', '.join('?' * len(split))}) GROUP BY ALL", split) if split else pd.DataFrame()
    finally:
        con.close()
    out = {"generated_at": pd.Timestamp(now).tz_convert("UTC").isoformat(), "kind": "development report, not a test",
           "seals": [{"id": s.id, "read_on_or_after": s.read_on_or_after.isoformat(), "mode": s.mode, "record": s.record}
                     for s in seals],
           "not_computed": ["performance in extreme weather: records carry no weather field yet"], "forecasts": {}}
    if len(counts):
        counts["seal"] = seal_ids(counts, seals).fillna(counts["seal_id"])
    if len(obs):
        obs["seal"] = seal_ids(obs, seals).fillna(obs["seal_id"])
        obs = obs[obs["seal"].isna()]
    for f, m in meta.items():
        c = counts[counts["forecast"] == f] if len(counts) else counts
        entry = {"name": m["name"], "kind": m["kind"], "records": int(c["n"].sum()) if len(c) else 0}
        if len(c):
            entry["sealed"] = {k: int(v) for k, v in c[c["seal"].notna()].groupby("seal")["n"].sum().items()}
            entry["inputs"] = {k: int(v) for k, v in c.groupby("inputs")["n"].sum().items()}
            # Missing, partial or fallback, over every record; "not logged" is unknown, counted in neither part.
            bad = c["inputs"].isin(["missing", "partial", "fallback"])
            entry["missing_input_share"] = round(float(c.loc[bad, "n"].sum() / c["n"].sum()), 4)
            entry["evidence_status"] = {k: int(v) for k, v in c.groupby("evidence_status")["n"].sum().items()}
            if m.get("split_by") == "model_version" and len(kinds):
                # Records per model by input state: "complete" is the model's own forecast, "fallback" production's.
                k = kinds[kinds["forecast"] == f]
                entry["records_by_model"] = {str(mv): {str(i): int(n) for i, n in zip(x["inputs"], x["n"], strict=True)}
                                             for mv, x in k.groupby("model_version")}
        g = obs[obs["forecast"] == f] if len(obs) else obs
        if len(g) and m["kind"] != "index":
            th = m.get("threshold")
            g = g.assign(month=pd.to_datetime(g["valid_day"]).dt.month,
                         week=g["issued_at"].dt.tz_convert(TZ).dt.strftime("%G-W%V"))
            entry["overall"] = scores(g, m["kind"], th)
            entry["by_lead"] = {int(k): scores(x, m["kind"], th) for k, x in g.groupby("lead_days")}
            entry["by_month"] = {int(k): scores(x, m["kind"], th) for k, x in g.groupby("month")}
            entry["by_water_type"] = {str(k): scores(x, m["kind"], th) for k, x in g.groupby("water_type")}
            entry["by_location"] = {str(k): scores(x, m["kind"], th) for k, x in g.groupby("location_id")}
            entry["by_issue_week"] = {str(k): scores(x, m["kind"], th) for k, x in g.groupby("week")}
            if m.get("split_by") == "model_version":   # competing models in one forecast: never pooled
                # Served: what the engine would have issued, production's figure on fallback records included.
                # Own: only the records where the model made its own forecast (inputs "complete").
                entry["by_model"] = {str(k): scores(x, m["kind"], th) for k, x in g.groupby("model_version")}
                own = g[g["inputs"] == "complete"]
                entry["by_model_own"] = {str(k): scores(x, m["kind"], th) for k, x in own.groupby("model_version")}
        out["forecasts"][f] = entry
    if spill_delays is not None:
        out["spill_feed_delay"] = spill_delays
    path = Path(out_path) if out_path else config.state_write(REPORT_FILE)
    path.write_text(json.dumps(out, indent=1, default=str))
    return out


# ---------------------------------------------------------------- sealed reads

def sealed_read(seal_id: str, now, sealed_db: Path | None = None, ledger: Path | None = None,
                reader: str = "") -> pd.DataFrame:
    """The observations held apart for an "archive" seal, once, on or after its read date. A second read is refused:
    the ledger keeps every read."""
    seal = next((s for s in load_seals() if s.id == seal_id), None)
    if seal is None or seal.mode != "archive":
        raise ValueError(f"{seal_id}: not a seal this archive holds outcomes for")
    if pd.Timestamp(now).tz_convert(TZ).date() < seal.read_on_or_after:
        raise ValueError(f"{seal_id}: not before {seal.read_on_or_after}")
    ledger = Path(ledger) if ledger else config.state_write(SEALED_READS_FILE)
    done = [json.loads(x) for x in ledger.read_text().splitlines() if x.strip()] if ledger.exists() else []
    if any(d.get("seal_id") == seal_id for d in done):
        raise ValueError(f"{seal_id}: already read")
    con = _conn(sealed_db, sealed=True)
    try:
        df = read(con, "SELECT record_id, epoch_ms(observed_at) AS observed_at, observation, obs_source, rule "
                       "FROM observed_sealed_v1 WHERE seal_id = ?", [seal_id], times=["observed_at"])
    finally:
        con.close()
    with ledger.open("a") as f:
        f.write(json.dumps({"seal_id": seal_id, "read_at": pd.Timestamp(now).tz_convert("UTC").isoformat(),
                            "rows": len(df), "reader": reader}) + "\n")
    return df


# ---------------------------------------------------------------- the build's call

def run(now, coastal_sites=None) -> dict:
    """Archive, capture, join and report, once a build. Never raises: the build's health gets what happened.

    When the seals cannot be resolved (SealsUnresolved), forecasts are still collected, since collecting opens no
    outcome, but nothing is paired with an observation and no report is written until they can be: a record's seal is
    worked out again at pairing and scoring time, so records collected meanwhile are covered once the seals resolve."""
    out: dict = {}
    try:
        seals, sealed_ok = load_seals(), True
    except Exception as e:  # noqa: BLE001 - fail closed: collect, but neither pair nor score
        log.warning("verification archive: seals unresolved, pairing and scoring off: %s", e)
        seals, sealed_ok = [], False
        out["seals"] = {"state": "unresolved", "error": str(e) or type(e).__name__,
                        "effect": "forecasts collected; no observation paired and no report written"}
    steps = [("archived", lambda: archive_tables(now, seals=seals)),
             ("prospective", lambda: capture_files(now, seals=seals, coastal_sites=coastal_sites))]
    if sealed_ok:
        steps.append(("joined", lambda: join_observations(now, seals=seals)))
    for name, step in steps:
        try:
            with _LOCK:
                out[name] = step()
        except Exception as e:  # noqa: BLE001
            log.warning("verification archive: %s failed: %s", name, e)
            out[name] = {"error": str(e) or type(e).__name__}
    if not sealed_ok:
        out["state"] = "seals unresolved"
        return out
    try:
        from dipcast import spill_feed_delay
        delays = spill_feed_delay.summary()
    except Exception as e:  # noqa: BLE001
        delays = {"error": str(e)}
    try:
        with _LOCK:
            r = report(now, seals=seals, spill_delays=delays)
        out["report"] = {f: v.get("records", 0) for f, v in r["forecasts"].items()}
    except Exception as e:  # noqa: BLE001
        log.warning("verification archive: report failed: %s", e)
        out["report"] = {"error": str(e) or type(e).__name__}
    out["state"] = "ok"
    return out
