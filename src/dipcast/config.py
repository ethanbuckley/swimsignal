"""Paths, service endpoints and physical constants.

Everything that a deployment might want to change lives here. Nothing in this
module performs I/O.
"""

from __future__ import annotations

import os
from pathlib import Path

from dipcast import __version__

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(os.environ.get("DIPCAST_ROOT", Path(__file__).resolve().parents[2]))
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
CACHE = Path(os.environ.get("DIPCAST_CACHE", DATA / "cache"))   # raw pulls; safe to lose
RIVERS_GPKG = RAW / "Data" / "oprvrs_gb.gpkg"
# Mutable runtime files (live status, overflow table, forecast log, live
# verification) go to STATE so a deployment can mount a volume there while the
# built artefacts stay read-only in PROCESSED. Reads fall back to PROCESSED.
STATE = Path(os.environ.get("DIPCAST_STATE", PROCESSED))
DUCKDB_PATH = STATE / "dipcast.duckdb"


def state_write(name: str) -> Path:
    STATE.mkdir(parents=True, exist_ok=True)
    return STATE / name


def state_read(name: str) -> Path:
    p = STATE / name
    return p if p.exists() else PROCESSED / name

# ---------------------------------------------------------------------------
# Live storm-overflow status feeds (one ArcGIS FeatureServer layer per company).
# All share the same schema: Id, Company, Status, StatusStart, LatestEventStart,
# LatestEventEnd, Latitude, Longitude, ReceivingWaterCourse, LastUpdated.
# Status: 1 = discharging, 0 = not discharging, -1 = monitor offline.
# Dwr Cymru (Wales) is not read live. Its map uses a public ArcGIS layer
# (Spill_Prod__view) with another schema and no licence, and its site asks for
# written permission before reuse. Terms were asked for on 1 Oct 2026
# (docs/WALES-PLAN-2026-10.md). Hafren Dyfrdwy is not in Severn
# Trent's layer.
# ---------------------------------------------------------------------------
LIVE_FEEDS: dict[str, str] = {
    "United Utilities": "https://services5.arcgis.com/5eoLvR0f8HKb7HWP/arcgis/rest/services/United_Utilities_Storm_Overflow_Activity/FeatureServer/0",
    "Thames Water": "https://services2.arcgis.com/g6o32ZDQ33GpCIu3/arcgis/rest/services/Thames_Water_Storm_Overflow_Activity_(Production)_view/FeatureServer/0",
    "Yorkshire Water": "https://services-eu1.arcgis.com/1WqkK5cDKUbF0CkH/arcgis/rest/services/Yorkshire_Water_Storm_Overflow_Activity/FeatureServer/0",
    "Severn Trent Water": "https://services1.arcgis.com/NO7lTIlnxRMMG9Gw/arcgis/rest/services/Severn_Trent_Water_Storm_Overflow_Activity/FeatureServer/0",
    "Anglian Water": "https://services3.arcgis.com/VCOY1atHWVcDlvlJ/arcgis/rest/services/stream_service_outfall_locations_view/FeatureServer/0",
    "Wessex Water": "https://services.arcgis.com/3SZ6e0uCvPROr4mS/arcgis/rest/services/Wessex_Water_Storm_Overflow_Activity/FeatureServer/0",
    "South West Water": "https://services-eu1.arcgis.com/OMdMOtfhATJPcHe3/arcgis/rest/services/NEH_outlets_PROD/FeatureServer/0",
    "Northumbrian Water": "https://services-eu1.arcgis.com/MSNNjkZ51iVh8yBj/arcgis/rest/services/Northumbrian_Water_Storm_Overflow_Activity_2_view/FeatureServer/0",
    "Southern Water": "https://services-eu1.arcgis.com/6qJmARkS2dt2IjVA/arcgis/rest/services/SouthernWater_StormOverflowActivity_PROD_view/FeatureServer/0",
}

# Dwr Cymru's own layer, with its own schema. Read only when
# DIPCAST_DWR_CYMRU=1, which stays off until Dwr Cymru gives reuse terms; ingest/dwr_cymru.py
# says what it keeps. Nothing from it is shown on the site or published.
DWR_CYMRU_LIVE = "https://services3.arcgis.com/KLNF7YxtENPLYVey/arcgis/rest/services/Spill_Prod__view/FeatureServer/0"
DWR_CYMRU = os.environ.get("DIPCAST_DWR_CYMRU", "") == "1"

# Event-level spill history (start/end per event). Used for model training.
STREAM_BASE = "https://services-eu1.arcgis.com/XxS6FebPX29TRGDJ/arcgis/rest/services"
EDM_EVENT_FEEDS: dict[str, str] = {
    "United Utilities 2023": f"{STREAM_BASE}/United_Utilities_Event_Duration_Monitoring_2023/FeatureServer/0",
    "United Utilities 2024": f"{STREAM_BASE}/United_Utilities_Event_Duration_Monitoring_2024/FeatureServer/0",
    "United Utilities 2025": f"{STREAM_BASE}/United_Utilities_Event_Duration_Monitoring_2025/FeatureServer/0",
}

# Event-level histories of other companies (docs/EARLIER-SPILL-HISTORY-2026-10.md), each
# written to its own data/processed/stream_events_<company>.parquet by scripts/import_stream_events.py.
# Kept out of EDM_EVENT_FEEDS on purpose: train.py builds a year of site-days for every year it finds in
# edm_events.parquet, and validate_ecoli.py reads the same file, so a feed added there changes the model.
# Northumbrian's service name still says 2020_2023, but the layer runs to December 2024 (checked 19 Oct 2026).
EDM_HISTORY_FEEDS: dict[str, str] = {
    "Northumbrian Water 2020-2024": f"{STREAM_BASE}/EDM_Spill_Data_Northumbrian_Water_2020_2023/FeatureServer/0",
    "Wessex Water 2020-2023": "https://services.arcgis.com/3SZ6e0uCvPROr4mS/arcgis/rest/services/Wessex_Water_Event_Duration_Monitoring_2020_23_view/FeatureServer/0",
    "South West Water 2025-2026": f"{STREAM_BASE}/South_West_Water_Storm_Overflow_EDM_Monthly/FeatureServer/0",
}
# Wessex Water's 2020-2023 layer names overflows by the company's own ids ("17385C"), which are in neither the
# annual returns nor the Stream ID lookup. Its 2024 layer uses the same ids, and the EA's 2024 file has the same
# events under the annual returns' ids, so matching the two years' events gives the crosswalk
# (edm_events.crosswalk_by_events). Read for that only.
WESSEX_EDM_2024 = "https://services.arcgis.com/3SZ6e0uCvPROr4mS/arcgis/rest/services/Wessex_Water_Event_Duration_Monitoring_2024_view/FeatureServer/0"

# Thames Water's discharge alert stream: no key, from April 2022; ingest/thames_alerts.py.
THAMES_ALERTS = "https://api.thameswater.co.uk/opendata/v2/discharge/alerts"

# Environment Agency annual returns, all years, all companies: spill counts and
# hours per overflow per calendar year, with WFD waterbody IDs. Used for priors.
EDM_ANNUAL_RETURNS = "https://services1.arcgis.com/JZM7qJpmv7vJ0Hzx/arcgis/rest/services/edm_annual_returns_all_years_public/FeatureServer/0"

# Scottish Water's near-real-time overflow API: not ArcGIS, its own schema.
# Polled in shadow only, and only when DIPCAST_SCOTTISH_WATER=1; ingest/scottish_water.py says what it
# keeps. Nothing from it is shown on the site or published.
SCOTTISH_WATER_API = "https://api.scottishwater.co.uk/overflow-event-monitoring/v1/near-real-time"
SCOTTISH_WATER = os.environ.get("DIPCAST_SCOTTISH_WATER", "") == "1"
# The Scotland trial (scotland_trial.py): Scottish Water's overflows join the published forecasts, with
# Scotland's own calibration map, and the Scottish spots (spots-scotland.csv) are listed. Off unless
# DIPCAST_SCOTLAND_TRIAL=1, and only with DIPCAST_SCOTTISH_WATER=1, which polls the live feed it reads.
SCOTLAND_TRIAL = os.environ.get("DIPCAST_SCOTLAND_TRIAL", "") == "1"
# Click-anywhere in Scotland (scotland_trial.anypoint_spec, docs/SCOTLAND-ANYPOINT-2026-11.md): a tap on a Scottish
# river or loch is traced as one in England is, from the trial's Scottish overflows, and labelled as the trial. Off
# unless DIPCAST_SCOTLAND_ANYPOINT=1, and only while the trial itself is on. Ethan decides, after Scotland's Gate B.
SCOTLAND_ANYPOINT = os.environ.get("DIPCAST_SCOTLAND_ANYPOINT", "") == "1"
# The live-status spill model (model/live_status.py, docs/LIVE-STATUS-BACKTEST-2026-11.md): with this on, the published
# spill chance at leads 0 to 4 is the live-status candidate wherever an English overflow's polled status is known,
# and production's everywhere else. Off unless DIPCAST_LIVE_STATUS=1. Ethan decides whether to set it, after the
# shadow read on or after 23 Nov 2026. Switching it on changes model_version, so live scores split at that date.
# The same variable can name the companies instead of "1" (live_status.switch_companies), for a release limited to
# where the evidence is: "Northumbrian Water,Wessex Water" (the unseen 2022 backtest, docs/UNSEEN-2020-22-BACKTEST-
# PROTOCOL.md), or every English company but United Utilities. No new workflow variable is needed for that.
LIVE_STATUS_SETTING = os.environ.get("DIPCAST_LIVE_STATUS", "").strip()
LIVE_STATUS = LIVE_STATUS_SETTING == "1" or any(ch.isalpha() for ch in LIVE_STATUS_SETTING)
LIVE_STATUS_COMPANIES = (None if LIVE_STATUS_SETTING == "1" or not LIVE_STATUS else
                         tuple(x.strip() for x in LIVE_STATUS_SETTING.split(",") if x.strip()))
# Regional routing at two companies (shadow_regional.adopted): with this on, the published spill chance of Northumbrian
# Water's and Wessex Water's overflows at REGIONAL_ROUTING_LEADS is regional-v1's (the nine-company v2 model, arm (b)),
# wherever it has one; production everywhere else. The unseen 2022 backtest confirmed it at those two companies, leads 1
# and 2 (docs/UNSEEN-2020-22-BACKTEST-PROTOCOL.md). Off unless DIPCAST_REGIONAL_ROUTING=1. Ethan decides, after the
# regional shadow's read on or after 26 Dec 2026 (docs/REGIONAL-ROUTING-2026-11.md), which stays its monitoring.
# Switching it on changes model_version, so live scores split at that date. Rollback: delete the variable.
REGIONAL_ROUTING = os.environ.get("DIPCAST_REGIONAL_ROUTING", "") == "1"
REGIONAL_ROUTING_COMPANIES = ("Northumbrian Water", "Wessex Water")
# Leads 0 to 2: 2022 confirmed leads 1 and 2. At leads 3 and 4 the first shadow read (1 Dec 2026) found the routed
# chance, which has no lead map, above production as shown (Wessex's interval wholly above zero at lead 4), so those
# leads keep production. At lead 2 the routed chance replaces the ensemble members' mean (ENSEMBLE_HEADLINE_LEADS).
REGIONAL_ROUTING_LEADS: tuple[int, ...] = (0, 1, 2)
# The radar shadow (shadow_radar.py, docs/RADAR-SHADOW-2026-11.md): with this on, a build fetches the Met Office radar
# composites for its rain cells and logs #697's frozen candidate and reference to shadow_radar_v1. Logs only; changes
# no forecast. Off unless DIPCAST_RADAR_SHADOW=1, which Ethan sets to start it.
RADAR_SHADOW = os.environ.get("DIPCAST_RADAR_SHADOW", "") == "1"
# LAKE-SAT-FRESH's shadow log (scripts/lake_sat_shadow.py, docs/LAKE-SAT-FRESH-2027.md): once a UK day, May to
# September, the newest Landsat scenes over 150 lakes, their readings and the frozen candidate beside the live lake
# estimate, in the state database. Logs only. Off unless DIPCAST_LAKE_SAT_SHADOW=1, which Ethan sets to start it.
LAKE_SAT_SHADOW = os.environ.get("DIPCAST_LAKE_SAT_SHADOW", "") == "1"
# ALGAE-WEATHER's 2027 shadow log (scripts/lake_algae_weather_shadow.py, docs/LAKE-ALGAE-WEATHER-2027.md): once a UK day,
# May to September, the frozen weather and comparator chances at the 18 lake bathing waters, from one Open-Meteo request
# on spare calls, in the state database. Logs only. Off unless DIPCAST_ALGAE_WEATHER_SHADOW=1, which Ethan sets.
ALGAE_WEATHER_SHADOW = os.environ.get("DIPCAST_ALGAE_WEATHER_SHADOW", "") == "1"
# Show that log's W chance on the 18 lake pages (docs/LAKE-ALGAE-OUTLOOK-2026-12.md). Needs the log above.
ALGAE_OUTLOOK = os.environ.get("DIPCAST_ALGAE_OUTLOOK", "") == "1"
# The ml-combined-v2-live shadow (shadow_ml_v2.py, docs/ML-COMBINED-V2-LIVE-2026-12.md): with this on, a build logs
# the frozen model's chance over 900 for today at each river bathing water in its file, beside production's, to the
# state table shadow_ml_v2_live, May to September. Logs only; changes no forecast. Off unless DIPCAST_ML_V2_SHADOW=1,
# which Ethan sets to start it.
ML_V2_SHADOW = os.environ.get("DIPCAST_ML_V2_SHADOW", "") == "1"
# The forecast engine shadow (src/dipcast/engine/, docs/FORECAST-ENGINE-2026-12.md): with this on, a build issues every
# active model in data/research/engine/models.v1.json from the build's own E. coli rows, with fallback to production,
# to monthly files in the state folder (engine-YYYY-MM.parquet). Logs only; changes no forecast. Off unless
# DIPCAST_ENGINE_SHADOW=1, which Ethan sets to start it.
ENGINE_SHADOW = os.environ.get("DIPCAST_ENGINE_SHADOW", "") == "1"
# The engine trial's automatic end (docs/ENGINE-SHADOW-TRIAL-2026-12.md): an ISO time; from then the build issues
# nothing even with the switch on. Unset = no end; a value that does not parse = ended.
ENGINE_SHADOW_UNTIL = os.environ.get("DIPCAST_ENGINE_SHADOW_UNTIL", "").strip()
# Each overflow's own spill record (model/own_record.py, docs/OWN-RECORD-2026-12.md): with this on, the spill model
# adds the frozen C1 offsets (fitted on January to August 2026) to the overflows of the companies it covers. Off unless
# DIPCAST_OWN_RECORD is set. "1" covers every company the read supports (own_record.SUPPORTED); a list of names covers
# those of them it names. Ethan decides whether to set it, after Read 2's September part. Switching it on changes
# model_version, so live scores split at that date. Rollback: delete the variable; the next build is as before.
OWN_RECORD_SETTING = os.environ.get("DIPCAST_OWN_RECORD", "").strip()

# The river line from October to April (river_usual.winter_direction, docs/RIVER-WINTER-LINE-2026-11.md): one word
# on today's day at a listed river spot, from the river model without soil moisture. Off unless
# DIPCAST_RIVER_WINTER_LINE=1. Ethan decides whether to set it; setting it reverses part of DESIGN's 20 October 2026
# out-of-season rule. While it is off no forecast, file or page differs.
RIVER_WINTER_LINE = os.environ.get("DIPCAST_RIVER_WINTER_LINE", "") == "1"

# A dated satellite reading of a lake's surface on lake places (build_site.attach_lake_sat,
# docs/LAKE-SAT-READING-2026-12.md): an observation beside the estimate, never part of it. Off unless
# DIPCAST_LAKE_SAT=1; Ethan decides whether to set it. Off, the build reads nothing from Landsat and no page differs.
LAKE_SAT = os.environ.get("DIPCAST_LAKE_SAT", "") == "1"

# Today's water at English lakes with no thermometer from the weather instead of the air curve (lake_weather.py,
# docs/LAKE-TEMPERATURE-WEATHER-2026-12.md). Off unless switches.toml sets "1". Turning it on or off is Ethan's.
LAKE_WEATHER = os.environ.get("DIPCAST_LAKE_WEATHER", "") == "1"

# A lake from space on lake places (build_site.attach_lake_satview, docs/LAKE-SATVIEW-2026-12.md): the newest clear
# Sentinel-2 picture all year, and at lakes that often appear green (amendment 2) that lake-level line with the date of
# the latest clear image. The weekly call is read but no longer shown. Off unless
# DIPCAST_LAKE_SATVIEW=1; Ethan decides whether to set it. Off, the build reads nothing and no page or file differs.
LAKE_SATVIEW = os.environ.get("DIPCAST_LAKE_SATVIEW", "") == "1"

# A lake's year from space on lake places (build_site.attach_lake_space, docs/LAKE-SPACE-2026-12.md): one wide
# Sentinel-2 picture a month and the newest with the lake clear, with the place ringed. Pictures only; nothing is
# measured. Off unless DIPCAST_LAKE_SPACE=1. Off, the build reads nothing extra.
LAKE_SPACE = os.environ.get("DIPCAST_LAKE_SPACE", "") == "1"

# The latest clear satellite picture of a beach in place of its summer one (docs/BEACH-RECENT-2026-12.md;
# scripts/beach_recent.py). Off unless DIPCAST_BEACH_RECENT=1. Off, the build reads nothing extra.
BEACH_RECENT = os.environ.get("DIPCAST_BEACH_RECENT", "") == "1"

# The upstream explorer (build_site.write_upstream_explorer, docs/UPSTREAM-EXPLORER-2026-12.md): 48 hours of rain, river
# levels and reported spills above a place, played back, from the demonstration's saved records. Off unless
# DIPCAST_UPSTREAM_EXPLORER=1; Ethan decides whether to set it. Off, no page or file differs.
UPSTREAM_EXPLORER = os.environ.get("DIPCAST_UPSTREAM_EXPLORER", "") == "1"

# The swim map (build_site.write_swim_map, src/dipcast/site/swims/): a map of the swims in someone's own journal, the
# eleven Lake District lakes, and a picture to share. "1" gives those three. "all" adds the yearly summary and the A3
# print. Off unless set; Ethan decides whether to set it. Off, no page or file differs.
SWIM_MAP = os.environ.get("DIPCAST_SWIM_MAP", "").strip() if os.environ.get("DIPCAST_SWIM_MAP", "").strip() in ("1", "all") else ""

# "Compared with your last swim" on a place's page (preview/app.js, swimCompareHtml): today's water, wind, rain and
# river level beside what the swim journal on that device kept with the last swim. The journal then keeps the day's wind
# too. Nothing is sent. Off unless DIPCAST_SWIM_COMPARE=1; Ethan decides whether to set it. Off, the data says nothing new.
SWIM_COMPARE = os.environ.get("DIPCAST_SWIM_COMPARE", "") == "1"

# The same word on the next four days as well (river_usual.winter_lead_ok, docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md,
# read 14 December 2026: leads 1 to 4 pass). Off unless DIPCAST_RIVER_WINTER_DAYS=1, and only does anything while
# RIVER_WINTER_LINE is on too. Ethan decides whether to set it; setting it reverses "Today's day only" in DESIGN's "The
# same word in winter, built and switched off" (24 November 2026) for days 1 to 4. Rollback: delete the variable.
RIVER_WINTER_DAYS = os.environ.get("DIPCAST_RIVER_WINTER_DAYS", "") == "1"
RIVER_WINTER_DAYS_AHEAD = 4   # the read's longest lead that passed; the forecast's later days keep no word
# River level on the next days (RIVER-LEVEL-AHEAD, docs/RIVER-LEVEL-AHEAD-2026-12.md, read 15 December 2026: days 1 to 3
# pass, day 4 fails). Read in src/dipcast/river_level_ahead.py, not here: DIPCAST_RIVER_LEVEL_AHEAD=a, b or c shows days 1
# to 3 on river places in that wording (docs/DESIGN.md, "River level on the next days"); DIPCAST_RIVER_LEVEL_AHEAD_SHADOW=1
# logs only. Both off by default; Ethan decides. Rollback: delete the variable.

# C1, the summer river water temperature less the EA point's own past error, at the river spots that are that EA point
# (water_temp_c1.py, docs/WATER-TEMP-SUMMER-2026-12.md). On since 12 December 2026, Ethan's decision ("yep switch it
# on"); it moves only May to September figures. DIPCAST_WATER_TEMP_C1=0 turns it off, and then no estimate, file or
# page differs from before C1. The site workflow passes no value, so the build runs with it on.
WATER_TEMP_C1 = os.environ.get("DIPCAST_WATER_TEMP_C1", "1") != "0"

# The Environment Agency's River Thames stream warnings (thames_stream.py, docs/THAMES-STREAM-WARNINGS-2026-11.md): one
# request a build for a dated line at the listed Thames spots, beside the river state and never part of the level, and
# a row a reach in the state database. On unless DIPCAST_THAMES_STREAM=0. The site workflow does not pass this
# variable, so it is on there; turning it off in the workflow needs a line in site.yml first.
THAMES_STREAM = os.environ.get("DIPCAST_THAMES_STREAM", "1") != "0"

# ---------------------------------------------------------------------------
# Rainfall: Open-Meteo. Archive is ERA5-Land reanalysis at ~0.1 deg. No key: the free hosts below;
# with DIPCAST_OPEN_METEO_KEY set, the paid plan's customer- hosts (rainfall.customer).
# Sites are snapped to a RAIN_GRID_DEG grid so one call serves many overflows.
# ---------------------------------------------------------------------------
OPEN_METEO_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_FORECAST = "https://api.open-meteo.com/v1/forecast"
RAIN_GRID_DEG = 0.1
FORECAST_DAYS = 5
FORECAST_PAST_DAYS = 31   # enough history for the 30-day and API features
# Ensemble rain for the listed spots (docs/ENSEMBLE-RAIN-TEST-2026-11.md): the Met Office's
# MOGREPS-UK at 2 km, as Open-Meteo serves it, the control and two perturbed members, to 126 hours.
OPEN_METEO_ENSEMBLE = "https://ensemble-api.open-meteo.com/v1/ensemble"
ENSEMBLE_MODEL = "ukmo_uk_ensemble_2km"
ENSEMBLE_MEMBERS = 3
# The headline at these leads (days after the issue day; day 1 on the page is lead 0) is the members' mean: each
# overflow's calibrated chance is the mean of the ENSEMBLE_MEMBERS members' chances, where the build has members and
# the row has all of them finite, and the single forecast's elsewhere. The D4 read of 7 Dec 2026 passed M1 to M3
# (docs/ENSEMBLE-RAIN-TEST-2026-11.md, "The read that decides"). To roll back, set it to (): the headline is the
# single forecast at every lead again, and the version stamp loses its "head=" part.
ENSEMBLE_HEADLINE_LEADS: tuple[int, ...] = (2, 3, 4)

# ---------------------------------------------------------------------------
# River flow: Environment Agency hydrology API (qualified, lagged) and
# flood-monitoring API (near real time).
# ---------------------------------------------------------------------------
EA_HYDROLOGY = "https://environment.data.gov.uk/hydrology"
EA_FLOOD_MONITORING = "https://environment.data.gov.uk/flood-monitoring"

# Sent with every request to environment.data.gov.uk, so the Environment Agency
# can tell whose traffic it is and where to get in touch. A fork should change it.
USER_AGENT = os.environ.get("DIPCAST_USER_AGENT",
                            f"dipcast/{__version__} (+https://github.com/ethanbuckley/swimsignal; hello@swimsignal.co.uk)")
EA_HEADERS = {"User-Agent": USER_AGENT}

# ---------------------------------------------------------------------------
# Physics defaults for transport. See model/transport.py for how they are used.
# ---------------------------------------------------------------------------
SNAP_MAX_M = 750.0            # max distance to snap an outfall to a river link
RIVER_VELOCITY_MS = 0.2       # reach-averaged velocity when no gauge; fitted (docs/TRANSPORT-FIT-TEST-2026-10.md)
LAKE_VELOCITY_MS = 0.05       # effective advection across a lake: ~1% of a 5 m/s wind
T90_HOURS = 72.0              # time for 90% die-off of faecal indicator bacteria; fitted (the same doc)
RECENT_SPILL_HOURS = 48.0     # how long a finished spill keeps contributing
MAX_UPSTREAM_KM = 60.0        # do not trace further than this upstream

# Two options for testing other transport rules. Both default to the production rule;
# model/transport.py says what each one does. Not switched on in production.
# VELOCITY_MODE  "fixed"      RIVER_VELOCITY_MS on every reach
#                "catchment"  each reach's own speed from its catchment area (reach_velocity)
# DILUTION_MODE  "length"     upstream network length at the overflow over that at the spot
#                "flow"       a fixed spill flow over the spot's estimated median flow (Q50)
#                "urban"      each overflow's spill flow, from its share of urban area, over the spot's Q50
VELOCITY_MODE = os.environ.get("DIPCAST_VELOCITY_MODE", "fixed")
DILUTION_MODE = os.environ.get("DIPCAST_DILUTION_MODE", "length")

# A lake on the way from an overflow to a spot: a spill into Grasmere has dissipated by the time the water
# leaves Rydal Water. "residence_spill" is the default after docs/LAKE-RESIDENCE-SPILL-2026-10.md (all seven
# stated conditions held); "lake" passed docs/LAKE-PATH-TEST-2026-10.md.
# LAKE_PATH_MODE "residence_spill"  as "residence", with tau divided by the lake's spill-time flow ratio R >= 1
#                         (LAKE_RESIDENCE_SPILL_FILE, scripts/make_lake_spill_ratio.py, EA Hydrology daily mean
#                         flows, OGL v3.0)
#                "residence"  a WFD lake crossed on the way with a residence time in LAKE_RESIDENCE_FILE is a
#                         well-mixed lake: 1 / (1 + ln10 x tau / T90_HOURS) of a spill's bacteria leave it alive.
#                         A lake without one is crossed as in "lake". Passed docs/LAKE-RESIDENCE-TEST-2026-10.md.
#                "lake"   each WFD lake crossed is treated as the spot's own lake is: its length at
#                         LAKE_VELOCITY_MS, and its area in the lake dilution factor
#                "river"  the lake's length is walked at river speed, with no lake dilution
LAKE_PATH_MODE = os.environ.get("DIPCAST_LAKE_PATH_MODE", "residence_spill")
# Residence times of WFD lakes (scripts/make_lake_residence.py, from HydroLAKES v1.0, CC BY 4.0).
LAKE_RESIDENCE_FILE = Path(os.environ.get("DIPCAST_LAKE_RESIDENCE_FILE", RAW / "lake_residence.csv"))
# The same at spill-time flow, tau / R (lake path "residence_spill").
LAKE_RESIDENCE_SPILL_FILE = Path(os.environ.get("DIPCAST_LAKE_RESIDENCE_SPILL_FILE", RAW / "lake_residence_spill.csv"))
RESIDENCE_MODES = ("residence", "residence_spill")

# A lake spot's distance from where an overflow's water enters its lake to the spot. Pooley Bridge's straight
# line from Glenridding runs 6.7 of 10.9 km over land. "water" is the default after docs/LAKE-DISTANCE-2026-10.md
# (all seven stated conditions held).
# LAKE_DISTANCE_MODE "water"  the shortest path inside the WFD lake polygons the spot's lake is made of
#                             (model/lake_water.py); the straight line where it stays in the water
#                    "line"   the straight line
LAKE_DISTANCE_MODE = os.environ.get("DIPCAST_LAKE_DISTANCE_MODE", "water")
LAKE_DISTANCE_MODES = ("line", "water")

# Which way water must go across a lake spot's own lake. Under "any", Glebe Road PS at Bowness counts at Waterhead,
# 7 km up Windermere from it. "down" met the conditions stated in docs/LAKE-DIRECTION-TEST-2026-10.md, but at every
# sampled lake water it changes the forecast followed each day's E. coli less well, so it stays off.
# LAKE_DIRECTION_MODE "any"   water that enters the spot's lake counts whichever way it must go to the spot
#                     "down"  it does not count when it enters nearer the lake's outlet than the spot, by more
#                             than transport.LAKE_DOWN_MARGIN_M through the water
LAKE_DIRECTION_MODE = os.environ.get("DIPCAST_LAKE_DIRECTION_MODE", "any")
LAKE_DIRECTION_MODES = ("any", "down")
