"""The licence register behind the intelligence API prototype (docs/INTELLIGENCE-API-2026-12.md, section 4).

One entry per upstream source that a field of the API is made from, or that a planned field would be made from.
Each says whether SwimSignal may pass that source's data, or values made from it, to a third party through a paid
API. That is a different question from whether the public site may show it, so the answer here can be stricter
than the terms page.

`api_status` takes one of five values:

  open                 the licence allows copying, adapting and commercial reuse with attribution, and the route
                       we use to get it adds no condition (OGL v3.0, CC BY 4.0)
  open_share_alike     as open, but adapted material or a derived database must be offered under the same
                       licence (ODbL 1.0, CC BY-SA 4.0)
  access_terms         the data's own licence is open, but the service we fetch it from allows only
                       non-commercial use on its free plan (Open-Meteo)
  permission_needed    no licence is stated, the stated one is unnamed or blank, or it cannot be passed on
                       (not sub-licensable): ask the publisher in writing first
  not_redistributable  the terms forbid reuse, public display or republishing without written permission

`evidence` says where the reading comes from: "checked 16 Dec 2026" means the publisher's own page was read in
this work; a doc name means the reading is taken from that repo record and was not re-read. Nothing here is legal
advice. A solicitor reads the commercial terms before any API is sold (README, "Before taking money").
"""

from __future__ import annotations

API_STATUSES = ("open", "open_share_alike", "access_terms", "permission_needed", "not_redistributable")
# Statuses whose data the commercial profile may serve. access_terms is left out: the free route forbids
# commercial use, so the field waits for a paid upstream plan or an open replacement.
COMMERCIAL_OK = ("open", "open_share_alike")
# Statuses each profile may serve. The free research tier may also serve access_terms data, because its users
# agree to non-commercial use only, which is what the upstream free plan allows. Neither profile serves a source
# with no usable licence (permission_needed) or one whose terms forbid reuse (not_redistributable): the public
# page may show such data under its own terms, but an API hands it to someone else to reuse.
ALLOWED = {"research": ("open", "open_share_alike", "access_terms"), "commercial": COMMERCIAL_OK}

SOURCES: list[dict] = [
    # --- Environment Agency and other English public bodies ---
    {"id": "ea-flood-monitoring", "name": "Environment Agency real-time flood-monitoring API",
     "publisher": "Environment Agency", "nations": ["england"],
     "used_for": ["river levels", "level trend", "flood alerts"],
     "licence": "OGL v3.0", "api_status": "open",
     "attribution": "This uses Environment Agency flood and river level data from the real-time data API (Beta)",
     "notes": "No registration. The API reference asks for the attribution line above.",
     "evidence": "checked 16 Dec 2026 (environment.data.gov.uk/flood-monitoring/doc/reference)", "in_product": True},
    {"id": "ea-bathing-water", "name": "Environment Agency bathing water quality data and pollution risk forecasts",
     "publisher": "Environment Agency", "nations": ["england"],
     "used_for": ["classifications", "latest sample", "official pollution risk forecasts at coastal waters"],
     "licence": "OGL v3.0", "api_status": "open",
     "attribution": "Environment Agency data © Environment Agency copyright and/or database right",
     "notes": "The EA's own daily forecasts may be passed on, labelled as the EA's, never as SwimSignal's.",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 18", "in_product": True},
    {"id": "ea-water-quality-archive", "name": "Environment Agency Water Quality Archive samples",
     "publisher": "Environment Agency", "nations": ["england"],
     "used_for": ["sample history", "typical readings", "model training labels"],
     "licence": "OGL v3.0", "api_status": "open",
     "attribution": "Environment Agency data © Environment Agency copyright and/or database right",
     "notes": "", "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 5", "in_product": True},
    {"id": "ea-edm", "name": "Event Duration Monitoring annual returns and start/stop records",
     "publisher": "Environment Agency", "nations": ["england"],
     "used_for": ["spill model training", "seasonal spill counts", "overflow records"],
     "licence": "OGL v3.0", "api_status": "open",
     "attribution": "Environment Agency data © Environment Agency copyright and/or database right",
     "notes": "", "evidence": "docs/SOURCE-INVENTORY-2026-11.md rows 1 and 10", "in_product": True},
    {"id": "os-open-data", "name": "OS Open Rivers and OS Open Names",
     "publisher": "Ordnance Survey", "nations": ["england", "wales", "scotland"],
     "used_for": ["river network tracing", "place-name search"],
     "licence": "OGL v3.0", "api_status": "open",
     "attribution": "Contains OS data © Crown copyright and database right 2026",
     "notes": "", "evidence": "LICENSE-DATA.md; spots.json credits", "in_product": True},
    {"id": "haduk-grid", "name": "Met Office HadUK-Grid air temperature",
     "publisher": "Met Office", "nations": ["england", "wales", "scotland", "northern_ireland"],
     "used_for": ["training the water-temperature estimate"],
     "licence": "OGL v3.0", "api_status": "open",
     "attribution": "Met Office HadUK-Grid, OGL v3.0", "notes": "Training data only.",
     "evidence": "spots.json credits", "in_product": True},
    # --- Overflow (sewage spill) data ---
    {"id": "storm-overflow-hub", "name": "National Storm Overflow Hub live statuses (nine English companies) and the Stream ID lookup",
     "publisher": "Anglian, Northumbrian, Severn Trent, South West, Southern, Thames, United Utilities, Wessex, Yorkshire; via Stream",
     "nations": ["england"],
     "used_for": ["overflow status now", "recent spills", "spill forecasts", "pollution forecasts"],
     "licence": "CC BY 4.0", "api_status": "open",
     "attribution": "Storm overflow status from {companies}, via the National Storm Overflow Hub, and overflow identifiers from the Stream ID lookup, via Stream",
     "notes": "CC BY 4.0 asks that changes be indicated: every response says SwimSignal combined, matched and modelled them. "
              "Companies flag the live data as unvalidated telemetry.",
     "evidence": "spots.json credits; docs/SOURCE-INVENTORY-2026-11.md rows 11 and 15", "in_product": True},
    {"id": "company-event-layers", "name": "Company overflow event layers (Northumbrian, Wessex, United Utilities, Anglian, Severn Trent, Yorkshire)",
     "publisher": "Water companies, via Stream and ArcGIS", "nations": ["england"],
     "used_for": ["seasonal spill counts", "spill model training"],
     "licence": "CC BY 4.0", "api_status": "open",
     "attribution": "Each company's event data, CC BY 4.0", "notes": "",
     "evidence": "LICENSE-DATA.md (seasonal_spills.json); docs/SOURCE-INVENTORY-2026-11.md row 11", "in_product": True},
    {"id": "thames-discharge-api", "name": "Thames Water Discharge to Environment API (alert history)",
     "publisher": "Thames Water", "nations": ["england"],
     "used_for": ["Thames spill history (research)"],
     "licence": "Unnamed licence with CC BY 4.0's wording", "api_status": "permission_needed",
     "attribution": "", "notes": "Thames's live status reaches the product through the Hub (open). Only the separate alert "
                                 "history is in doubt: ask Thames Water to name the licence before an API passes it on.",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 16", "in_product": False},
    {"id": "scottish-water-events", "name": "Scottish Water published overflow event files",
     "publisher": "Scottish Water", "nations": ["scotland"],
     "used_for": ["Scotland trial spill model"], "licence": "OGL v3.0", "api_status": "open",
     "attribution": "Contains Scottish Water data: overflow event history (OGL v3.0)", "notes": "",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 6", "in_product": True},
    {"id": "scottish-water-live", "name": "Scottish Water Overflow Map API (near real time)",
     "publisher": "Scottish Water", "nations": ["scotland"],
     "used_for": ["Scottish overflow status now", "Scotland trial forecasts"],
     "licence": "'an open license for reuse', unnamed; data.gov.uk copy says 'Not set'", "api_status": "permission_needed",
     "attribution": "Live overflow status from Scottish Water's near-real-time API",
     "notes": "A written licence is already on Ethan's list of outside requests. Until it arrives, a paid API leaves "
              "Scottish live statuses and the forecasts made from them out.",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 27", "in_product": True},
    {"id": "dwr-cymru", "name": "Dŵr Cymru Welsh Water overflow data (live layer and history)",
     "publisher": "Dŵr Cymru Welsh Water", "nations": ["wales", "england"],
     "used_for": ["nothing yet"], "licence": "Live layer: none. History: personal download only, no reuse without written permission",
     "api_status": "not_redistributable", "attribution": "", "notes": "EIR/3090/2026 is open.",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md rows 24 and 25", "in_product": False},
    {"id": "ni-water-edm", "name": "NI Water storm overflow EDM data", "publisher": "NI Water",
     "nations": ["northern_ireland"], "used_for": ["nothing yet"],
     "licence": "Legal notice: personal, non-commercial use; no public display without written approval",
     "api_status": "not_redistributable", "attribution": "", "notes": "",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 34", "in_product": False},
    # --- Weather ---
    {"id": "open-meteo", "name": "Open-Meteo forecast, ensemble and previous-runs APIs (ECMWF IFS, DWD ICON and others)",
     "publisher": "Open-Meteo", "nations": ["england", "wales", "scotland", "northern_ireland", "ireland"],
     "used_for": ["rain forecasts behind every pollution forecast", "soil moisture", "daily weather"],
     "licence": "Data CC BY 4.0; free API for non-commercial use only", "api_status": "access_terms",
     "attribution": "Weather data by Open-Meteo.com",
     "notes": "The free API is non-commercial and capped at 10,000 calls a day. A subscription grants the commercial "
              "licence; the ensemble, historical-forecast and previous-runs APIs need the Professional plan "
              "(5M calls a month). The production forecast uses the UK ensemble and previous runs, so a paid API "
              "needs Professional, or a rain route with no access terms (NOAA GFS, tested in Galileo).",
     "evidence": "checked 16 Dec 2026 (open-meteo.com/en/pricing, /en/terms, /en/licence)", "in_product": True},
    {"id": "met-office-via-open-meteo", "name": "Met Office UKV and UK ensemble rain, served by Open-Meteo",
     "publisher": "Met Office", "nations": ["england", "wales", "scotland", "northern_ireland"],
     "used_for": ["rain forecasts", "48-hour rain figures"],
     "licence": "CC BY-SA 4.0", "api_status": "open_share_alike",
     "attribution": "Met Office data © Crown copyright, served by Open-Meteo",
     "notes": "Raw rain figures stay CC BY-SA 4.0 and are labelled so. The README's 29 Sep reading: forecasts computed "
              "from the rain are not Adapted Material. For a paid product, ask for a CC BY model or get the reading confirmed.",
     "evidence": "checked 16 Dec 2026 (open-meteo.com/en/licence lists the UK Met Office as CC-BY-SA); README 'Before taking money'",
     "in_product": True},
    {"id": "met-office-radar", "name": "Met Office UK radar observations (AWS open data)", "publisher": "Met Office",
     "nations": ["england", "wales", "scotland", "northern_ireland"], "used_for": ["radar shadow (research only)"],
     "licence": "CC BY-SA 4.0", "api_status": "open_share_alike", "attribution": "Met Office radar © Crown copyright",
     "notes": "Not shown; a shadow log only.", "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 9", "in_product": False},
    {"id": "noaa-gfs", "name": "NOAA GFS 0.25° forecasts (NOAA Open Data Dissemination, AWS)", "publisher": "NOAA",
     "nations": ["england", "wales", "scotland", "northern_ireland", "ireland"],
     "used_for": ["candidate: live rain for a commercial forecast (benchmark in docs/GFS-RAIN-BENCHMARK-2026-12.md)"],
     "licence": "NODD: open to the public and can be used as desired; attribution requested", "api_status": "open",
     "attribution": "Contains NOAA GFS forecast data",
     "notes": "NOAA asks for attribution of unaltered data, and that nobody state or imply NOAA's endorsement or call "
              "modified data original NOAA data. Fetched straight from the AWS bucket: no service terms in between.",
     "evidence": "checked 16 Dec 2026 (registry.opendata.aws/noaa-gfs-bdp-pds)", "in_product": False},
    {"id": "ecmwf-open-data", "name": "ECMWF Open Data (IFS and AIFS)", "publisher": "ECMWF",
     "nations": ["england", "wales", "scotland", "northern_ireland", "ireland"],
     "used_for": ["candidate: a second open live rain source"],
     "licence": "CC BY 4.0", "api_status": "open", "attribution": "Contains ECMWF Open Data, CC BY 4.0",
     "notes": "25 km, with 9 km native resolution from 2026, per ECMWF's page.",
     "evidence": "checked 16 Dec 2026 (ecmwf.int, service agreements page)", "in_product": False},
    {"id": "era5-land", "name": "ERA5 and ERA5-Land reanalysis (Copernicus Climate Change Service)", "publisher": "ECMWF for C3S",
     "nations": ["england", "wales", "scotland", "northern_ireland", "ireland"], "used_for": ["model training"],
     "licence": "Licence to Use Copernicus Products: free, any lawful purpose, including distribution and adaptation",
     "api_status": "open",
     "attribution": "Contains modified Copernicus Climate Change Service information 2026. Neither the European "
                    "Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains",
     "notes": "The licence itself allows commercial use. The training rain SwimSignal holds came through Open-Meteo's free "
              "archive API, so see the model rights table (MODELS) for what that means for a paid product.",
     "evidence": "checked 16 Dec 2026 (apps.ecmwf.int/datasets/licences/copernicus, sections 4.2 and 5)", "in_product": True},
    # --- Lakes, places and safety ---
    {"id": "hydrolakes", "name": "HydroLAKES v1.0", "publisher": "Messager et al. 2016",
     "nations": ["england", "wales", "scotland", "northern_ireland", "ireland"], "used_for": ["lake residence times"],
     "licence": "CC BY 4.0", "api_status": "open",
     "attribution": "Lake residence times from HydroLAKES v1.0 (Messager et al. 2016, Nature Communications 7: 13603)",
     "notes": "", "evidence": "LICENSE-DATA.md", "in_product": True},
    {"id": "openstreetmap", "name": "OpenStreetMap (swim spots, toilets, car parks, Irish river names)",
     "publisher": "OpenStreetMap contributors", "nations": ["england", "wales", "scotland", "northern_ireland", "ireland"],
     "used_for": ["places whose source is openstreetmap", "amenities"],
     "licence": "ODbL 1.0", "api_status": "open_share_alike",
     "attribution": "© OpenStreetMap contributors, ODbL 1.0 (openstreetmap.org/copyright)",
     "notes": "A response naming one OSM place is a produced work. A bulk layer or export of OSM places is a derived "
              "database and must be offered under the ODbL. Keep OSM places in their own layer, as LICENSE-DATA.md does.",
     "evidence": "LICENSE-DATA.md", "in_product": True},
    {"id": "rnli-lifeguards", "name": "RNLI lifeguard units", "publisher": "RNLI", "nations": ["england", "wales", "scotland", "northern_ireland"],
     "used_for": ["lifeguards on beach pages"],
     "licence": "RNLI GIS Open Data Licence: revocable, not sub-licensable, content unchanged", "api_status": "permission_needed",
     "attribution": "Contains Open Data licensed under the GIS Open Data Licence",
     "notes": "Not sub-licensable, so an API customer cannot take a licence from SwimSignal. Link to the RNLI's own dataset instead.",
     "evidence": "docs/DATA-SOURCES-2026-12.md", "in_product": True},
    {"id": "cefas-wavenet", "name": "Cefas WaveNet buoys", "publisher": "Cefas", "nations": ["england", "wales"],
     "used_for": ["waves and sea temperature at beaches"], "licence": "OGL v3.0", "api_status": "open",
     "attribution": "Contains public sector information licensed under the Open Government Licence v3.0",
     "notes": "Some third-party buoys on the WaveNet site are restricted: serve only Cefas's own holding.",
     "evidence": "docs/DATA-SOURCES-2026-12.md", "in_product": True},
    {"id": "ukceh-nrfa", "name": "UKCEH National River Flow Archive", "publisher": "UKCEH", "nations": ["england", "wales", "scotland", "northern_ireland"],
     "used_for": ["nothing in the product"], "licence": "Display allowed; republishing downloads is not",
     "api_status": "not_redistributable", "attribution": "", "notes": "EA flows cover the same need.",
     "evidence": "docs/DATA-SOURCES-2026-12.md", "in_product": False},
    {"id": "ea-consents-register", "name": "EA consented discharges register", "publisher": "Environment Agency",
     "nations": ["england"], "used_for": ["nothing"], "licence": "EA Conditional Licence, internal use only",
     "api_status": "not_redistributable", "attribution": "", "notes": "",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 37", "in_product": False},
    # --- Wales, Scotland, Northern Ireland, Republic of Ireland ---
    {"id": "nrw", "name": "Natural Resources Wales bathing waters and Water Quality Archive", "publisher": "NRW",
     "nations": ["wales"], "used_for": ["Welsh directory, samples, coastal forecasts"], "licence": "OGL v3.0",
     "api_status": "open", "attribution": "Contains Natural Resources Wales information © Natural Resources Wales and database right",
     "notes": "NRW river levels need a subscription key (an account).", "evidence": "docs/SOURCE-INVENTORY-2026-11.md rows 8 and 20", "in_product": True},
    {"id": "sepa-bathing-list", "name": "SEPA bathing water list (names and positions)", "publisher": "SEPA",
     "nations": ["scotland"], "used_for": ["Scottish places"], "licence": "OGL v2.0", "api_status": "open",
     "attribution": "Contains SEPA data © Scottish Environment Protection Agency and database right",
     "notes": "", "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 21", "in_product": True},
    {"id": "sepa-bathing-results", "name": "SEPA bathing water results and daily predictions", "publisher": "SEPA",
     "nations": ["scotland"], "used_for": ["nothing in an API"],
     "licence": "Results: SEPA terms v3.1 prohibit publishing; predictions: none stated",
     "api_status": "not_redistributable", "attribution": "",
     "notes": "Stay out of any API until SEPA agrees in writing.",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 21", "in_product": False},
    {"id": "sepa-levels", "name": "SEPA river levels (KiWIS)", "publisher": "SEPA", "nations": ["scotland"],
     "used_for": ["planned: Scottish river levels"], "licence": "OGL", "api_status": "open",
     "attribution": "Contains SEPA data © Scottish Environment Protection Agency and database right",
     "notes": "SEPA advises registering for web use.", "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 12", "in_product": False},
    {"id": "daera", "name": "DAERA bathing waters and NIEA algae records", "publisher": "DAERA / NIEA",
     "nations": ["northern_ireland"], "used_for": ["NI directory", "algae records"], "licence": "OGL v3.0",
     "api_status": "open", "attribution": "Contains DAERA data, OGL v3.0",
     "notes": "DAERA's predictive model layer has a blank licence field: permission_needed for that layer alone.",
     "evidence": "docs/NORTHERN-IRELAND-AUDIT-2026-12.md section 6", "in_product": True},
    {"id": "epa-ireland", "name": "EPA Ireland Bathing Water Open Data API", "publisher": "EPA Ireland",
     "nations": ["ireland"], "used_for": ["Irish directory", "latest results"], "licence": "CC BY 4.0",
     "api_status": "open", "attribution": "EPA Ireland, CC BY 4.0", "notes": "",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 7", "in_product": True},
    {"id": "opw-levels", "name": "OPW waterlevel.ie", "publisher": "Office of Public Works", "nations": ["ireland"],
     "used_for": ["planned: Irish river levels"], "licence": "CC BY 4.0", "api_status": "open",
     "attribution": "OPW, CC BY 4.0", "notes": "A courtesy email to OPW comes first (drafted, unsent).",
     "evidence": "docs/SOURCE-INVENTORY-2026-11.md row 13", "in_product": False},
    {"id": "copernicus-sentinel-2", "name": "Copernicus Sentinel-2 imagery", "publisher": "ESA / European Commission",
     "nations": ["england", "wales", "scotland", "northern_ireland", "ireland"], "used_for": ["planned: Galileo lake algae reading"],
     "licence": "Copernicus free and open data terms", "api_status": "open",
     "attribution": "Contains modified Copernicus Sentinel data 2026", "notes": "Licence text not re-read here.",
     "evidence": "galileo-satellite notes; licence [not checked]", "in_product": False},
]

BY_ID = {s["id"]: s for s in SOURCES}

# Rights across a model's whole life: what it was trained on, what it takes live, what it puts out. A paid API sells
# the output, so a doubt at any stage is a doubt about the sale. `route` is how SwimSignal obtained the data, which
# can add terms the data's own licence does not have (Open-Meteo's free API is the case that matters).
MODELS: list[dict] = [
    {"model": "Spill model (pooled, monotone gradient boosting; src/dipcast/model/spill_model.py)",
     "training": [
         {"what": "Spill labels", "sources": ["ea-edm", "company-event-layers"], "route": "EA and company downloads", "clear": True},
         {"what": "Site covariates (long-term average spills, spill hours, monitor uptime)", "sources": ["ea-edm"],
          "route": "EA annual returns", "clear": True},
         {"what": "Hourly rain at each overflow's 0.1° cell", "sources": ["era5-land", "open-meteo"],
          "route": "Open-Meteo's free archive API, default best_match (ERA5, ERA5-Land, IFS; docs/ERA5-LAND-BULK-RAIN-2026-11.md)",
          "clear": False,
          "why": "The data's licences allow commercial use, but it was fetched through a free, non-commercial service. "
                 "Clean route tested: refit on GFS short-range rain from NOAA's open bucket; on 2025 it was no worse than "
                 "production (docs/GFS-RAIN-BACKTEST-2025.md, development). Production still uses this model."},
     ],
     "live": [
         {"what": "Hourly rain forecast and the past 31 days", "sources": ["open-meteo", "met-office-via-open-meteo"],
          "route": "Open-Meteo free forecast, ensemble and previous-runs APIs", "clear": False,
          "why": "Non-commercial access; the ensemble and previous runs need the Professional plan. NOAA GFS direct was no "
                 "worse on 2025 (docs/GFS-RAIN-BACKTEST-2025.md); not switched."},
         {"what": "Overflow status now", "sources": ["storm-overflow-hub"], "route": "National Storm Overflow Hub", "clear": True},
     ],
     "output": "Each overflow's daily spill chance; SwimSignal's own estimate"},
    {"model": "Transport to the place (src/dipcast/model/transport.py)",
     "training": [{"what": "River network, lake residence", "sources": ["os-open-data", "hydrolakes"], "route": "OS and HydroLAKES downloads", "clear": True}],
     "live": [{"what": "The spill chances above", "sources": [], "route": "internal", "clear": True}],
     "output": "The exposure index and level at the place"},
    {"model": "E. coli over 900 cfu/100 ml (src/dipcast/model/ecoli.py)",
     "training": [
         {"what": "Sample labels", "sources": ["ea-bathing-water", "ea-water-quality-archive"], "route": "EA downloads", "clear": True},
         {"what": "Rain (48 h and 24 h to the sample time) and soil moisture at the place", "sources": ["open-meteo"],
          "route": "Open-Meteo's archived forecasts at lead 0 (scripts/train_ecoli.py) and ECMWF IFS soil moisture from "
                   "the previous-runs API", "clear": False,
          "why": "Fetched through the free, non-commercial service; the archived-forecast API needs the Professional plan "
                 "for commercial use. Clean route: refit on archived GFS (AWS) or ERA5 from Copernicus."},
     ],
     "live": [{"what": "Rain and ECMWF IFS soil moisture", "sources": ["open-meteo", "met-office-via-open-meteo"],
               "route": "Open-Meteo free API", "clear": False, "why": "As the spill model's live rain."}],
     "output": "The experimental exceedance probability"},
    {"model": "Water temperature estimate (src/dipcast/model/water_temp.py)",
     "training": [{"what": "Air temperature", "sources": ["haduk-grid"], "route": "Met Office HadUK-Grid download", "clear": True}],
     "live": [{"what": "Air temperature forecast", "sources": ["open-meteo"], "route": "Open-Meteo free API", "clear": False,
               "why": "Non-commercial access. GFS or ECMWF Open Data 2 m temperature would replace it."}],
     "output": "An estimated water temperature"},
    {"model": "Scotland trial spill model (src/dipcast/scotland_trial.py)",
     "training": [{"what": "Spill labels and covariates", "sources": ["scottish-water-events"], "route": "Scottish Water files", "clear": True}],
     "live": [{"what": "Overflow status now", "sources": ["scottish-water-live"], "route": "Scottish Water API", "clear": False,
               "why": "Unnamed licence: written permission needed."}],
     "output": "Trial spill chances in Scotland"},
]


def status(source_id: str) -> str:
    return BY_ID[source_id]["api_status"]


def commercial_ok(source_ids) -> bool:
    """True if every source in the list may be passed on through a paid API today."""
    return all(BY_ID[s]["api_status"] in COMMERCIAL_OK for s in source_ids)


def allowed(source_ids, profile: str) -> bool:
    """True if every source in the list may be passed on under this profile today."""
    return all(BY_ID[s]["api_status"] in ALLOWED[profile] for s in source_ids)


def blockers(source_ids, profile: str = "commercial") -> list[dict]:
    """The sources that stop a field from being served under this profile, with what each needs."""
    return [{"source": s, "api_status": BY_ID[s]["api_status"], "needs": NEEDS[BY_ID[s]["api_status"]],
             "details": f"/v1/sources#{s}"}
            for s in source_ids if BY_ID[s]["api_status"] not in ALLOWED[profile]]


NEEDS = {
    "access_terms": "a paid plan with the upstream service, or an open replacement for it",
    "permission_needed": "a written licence from the publisher",
    "not_redistributable": "written permission from the publisher; its terms forbid reuse",
}
