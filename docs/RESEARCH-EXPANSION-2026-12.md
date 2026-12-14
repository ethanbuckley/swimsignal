# What else SwimSignal could predict, measure and show: December 2026

Written 5 December 2026 against main `23e5be44`, for Ethan. Owner: the Claude session "research expansion", run
beside two other sessions (UI redesign; beaches and the tide's stream). It proposes new things a swimmer or paddler
would act on, the data that could feed them, and one study built now ([BROWN-WATER](BROWN-WATER-2026-12.md)).

No Open-Meteo call was made. Requests made today: the EA Hydrology API (turbidity station and measure lists, then the
BROWN-WATER readings under that record's budget), the EA flood-monitoring API (tide gauge lists), the Copernicus
Marine catalogue (dataset lists and date ranges), and the National Network of Regional Coastal Monitoring Programmes
API page (terms).

Marks:
- **[checked]** I made the request or read the code today, 5 Dec 2026.
- **[inferred]** my reasoning, not measured.
- Each idea is also marked **new**, **already proposed** (where), **already tested** (where) or **already decided**
  (where), against the [register](RESEARCH-RECOVERY-2026-10.md), [OPPORTUNITIES-2026-12](OPPORTUNITIES-2026-12.md),
  the [ambition portfolio](AMBITION-PORTFOLIO-2026-11.md), the [shortlist](NEXT-RESEARCH-SHORTLIST-2026-11.md) and
  [DESIGN.md](DESIGN.md).

## Short version

The site says a lot about sewage and little about the water itself. The biggest gaps a swimmer notices are at the
coast: no sea temperature, no tide times, no waves. All three now have a free source with no Open-Meteo cost, because
Ethan's Copernicus Marine account (5 Dec) gives 1.5 km hourly sea temperature, waves and sea level from 29 Sep 2023
to about six days ahead [checked]. Each can be checked against measured buoys and tide gauges that are open data.

Inland, two things cost nothing to add: thunder and UV on the day rows, from the weather call the build already
makes. And one new prediction is now tested: whether rain tells you when a river will run muddy, using 237 EA
turbidity sensors (the BROWN-WATER study, result below).

## Ranked

| Rank | Idea | What a swimmer or paddler gets | Data, as checked | Cost and steps | Mark |
|---|---|---|---|---|---|
| 1 | Sea temperature at every beach | "Sea 11 °C today, 12 °C Sunday" on beach pages | Copernicus NWS `cmems_mod_nws_phy-sst_anfc_1.5km-2D_PT1H-i`, hourly, 1.5 km, 29 Sep 2023 to 11 Dec 2026 [checked]. Check against CCO buoy `sst` at 0.5 m [checked, terms below] | No Open-Meteo call. A daily fetch needs the Copernicus login where the build runs (Ethan adds two repository secrets) or a daily job on the Mac | Already proposed (COASTAL-SEA-TEMPERATURE-BRIEF, blocked by Open-Meteo quota and an 8 km cell answered 14-15 km offshore). The new route is new |
| 2 | Tide times at every beach | "High water 14:32, low 20:51" | Copernicus sea level `zos`, 15-minute, 1.5 km, same dates [checked]. A tidal fit like the tide's stream (`tide_stream.py`) needs no request in the build. Check against the EA's tide gauges: 88 stations, 303 "Tidal Level" measures in the flood-monitoring API, Open Government Licence, no key [checked] | Fit offline once; build computes any day. Frozen fit scored on months it never saw | New (no record mentions tide times or tide heights [checked by search of docs/]) |
| 3 | Waves at beaches | "Waves about 0.8 m, long swell from the west" | Copernicus NWS waves `cmems_mod_nws_wav_anfc_1.5km_PT1H-i`: significant height, peak period, direction, swell and wind sea apart, same dates [checked]. Check against CCO buoy `hs`, `tp` [checked] | As rank 1 | New |
| 4 | Thunder and UV on the day rows | "Thunder possible this afternoon" (worded as a forecast); "UV high" | Open-Meteo daily `weather_code` and `uv_index_max` in the weather call the build already makes. `WEATHER_DAILY` asks 5 variables over 5 days; 7 still weigh one call a location by `rainfall.call_weight` (max(1, 0.7, 0.7 x 5/14) = 1) [checked in code] | Zero extra calls. Product work only | New. Follows the wind precedent (DESIGN "Wind": a model's figure, said as a forecast) |
| 5 | A river runs muddy after rain | "Rain on Tuesday: the Wharfe is likely to run muddy until Thursday" | EA turbidity sondes: 1,737 deployments listed, 145 open now by the API's status; 259 ran a year or more (about 870 station-years); 80 of those within 10 km of a listed spot [checked] | Tested now: [BROWN-WATER](BROWN-WATER-2026-12.md) | New as a prediction. Sonde readings shown only beside ammonium (#687) |
| 6 | Which shore of a lake is sheltered | "Wind from the south west: the north east shore gets the chop" | Open-Meteo daily `wind_direction_10m_dominant` (an 8th variable, still weight 1) [checked in code]; lake outlines already used for clicks | Zero extra calls. Geometry only; no wave height, since no lake wave measurement exists to check it against [inferred] | New. Not the lake-wind E. coli test (#LAKE-WIND), which is about bacteria |
| 7 | Algae-friendly weather at lakes | "Warm, calm and sunny for five days: blooms more likely at Windermere's south basin" | Outcome: the satellite NDCI series (55 sites, 2,097 readings, `lake_observations.v1.json`) and EA measured chlorophyll. Inputs: ERA5-Land temperature, wind and sunshine, not on disk (only rain is) [checked]; the CDS route exists (#702) | One CDS download for the lake cells; a development study with a frozen read on later seasons | New as a weather study. Related to LAKE-ECO (already proposed: coverage inventory by 31 Jan 2027) |
| 8 | Swimmers' own water temperatures | A swimmer adds "12 °C at 9am" to a visit note; spots with no sensor get a measured check on the estimate | Visit notes Worker exists (#78) | A field in the Worker and the note form; Worker deploy is Ethan's step | New data route |
| 9 | "Muddy now" at sondes near river spots | Today's turbidity at the sensor, dated, as the river level is | 145 open sondes; 22 of them within 10 km of a river spot [checked]. 11 turbidity-only stations are not shown today (SONDE-READINGS-CONTRACT) | Small: the contract already reads turbidity | Partly built (#687 shows turbidity under ammonium). This is BROWN-WATER's fallback if its model fails |

## Where more data could come from

| Source | What it gives | Access and terms | Mark |
|---|---|---|---|
| EA Hydrology API turbidity, dissolved oxygen, chlorophyll, temperature sondes | 15 or 30 minute readings; turbidity alone 1,737 deployments since 2012 | Open Government Licence v3, no key [inventory, licence read 25 Oct; lists fetched today] | In the source inventory as "ready to integrate"; only ammonium used |
| EA flood-monitoring tide gauges | Measured sea level every 15 minutes at 88 stations | Open Government Licence, no key [checked] | New |
| Copernicus Marine NWS analysis and forecast | Sea temperature, waves, sea level, currents at 1.5 km, hourly or finer, Sep 2023 to six days ahead | Free; Ethan's account (5 Dec). Licence not re-read today | Currents already used (tide's stream). Temperature, waves and sea level new |
| National Network of Regional Coastal Monitoring Programmes (CCO) buoys | Measured wave height, period, direction and sea temperature at 0.5 m, every 30 minutes | Open Government Licence with a set attribution line; an API key per domain, by a form [checked: coastalmonitoring.org/ccoresources/api, section 1]. The form is Ethan's step | New |
| Open-Meteo daily weather variables | Thunder (`weather_code`), UV, wind direction, rain chance | Same call, same weight up to 10 variables [checked in code] | New |
| ERA5-Land temperature, radiation, wind | Hourly from 1950 at 0.1° | Copernicus CDS, the route in #702 | New variables on an existing route |
| Swimmers' own readings | Water temperature, clarity, what they saw | Our Worker; consent wording as visit notes have | New |

## Already tried: not re-proposed here

A river's rise from radar (#627, "not shown better than base rate"); river level as an E. coli input (#707); GloFAS
flow (#255, a third low and a day late); spills or currents near beaches (C2 #833, #840; C3 #838); radar at each
overflow (#640); lake wind for E. coli; die-off weather; farm pressure; dry-weather spills; a neural network. Their
reasons and reopening conditions are in the register.

A combined "good to swim" verdict is ruled out by DESIGN ("No score and no overall verdict").

## Who could take what

- **Ranks 1 to 3 (sea):** the beaches session holds the Copernicus setup and the tidal fit. Tide times (rank 2) is
  the smallest step from its tide's stream and needs no new secret. Ranks 1 and 3 need a decision on where the daily
  Copernicus fetch runs.
- **Ranks 4 and 6:** product work on the day rows and the outing panel, zero extra calls. They touch `dayplan.js`,
  `outing.js` and `build_site.attach_weather`, which the UI sessions are also editing; one PR after their redesign
  lands avoids conflicts [inferred].
- **Rank 5:** this session (below). **Rank 7:** a bounded study after one CDS download. **Rank 8:** needs Ethan for
  the Worker deploy.

## Built: ranks 4 and 6, thunder, UV and the sheltered shore (7 Dec 2026)

Built as product work, no research gate: the three daily variables ride on the weather call (eight variables, still
one call a location), the shore is geometry on the lake outlines. The wording and the choices (UV from WHO's high band,
the shore from 20 km/h) are in [DESIGN.md](DESIGN.md), "Thunder, UV and the sheltered shore on a day's conditions".
The example line in rank 4 said "this afternoon": the daily code has no hour, so the page says "some time in the day".

## Built now: BROWN-WATER

See [BROWN-WATER-2026-12.md](BROWN-WATER-2026-12.md) for the statement (pushed before any reading was downloaded), the
frozen model and both reads. In short:

- **As a chance across rivers, it fails.** Rain at the sonde's 10 km cell gave 3.2% skill at 39 sondes it never saw
  (1.8% to 4.4%; the bar was 5%). Rivers differ too much in how cloudy they run on a dry day.
- **As an order within one river, it passes narrowly.** On 2023-26 rows at 82 sonde rivers that no step had used, the
  frozen chance put muddy days above clear ones with a mean AUC of 0.705 (0.651 to 0.764; bar 0.65).
- After a day with 10 mm or more, muddy days run above the usual share on that day and the two after, then settle.

So the line it can support is "likely muddier than usual here", from forecast rain, never a percentage and never
about bacteria. Next: check how much forecast rain loses against archive rain, then a Lab version beside the sonde
readings, then a page line for Ethan.
