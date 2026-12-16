# Redesign prototypes: the shared brief

Three working prototypes of three different directions for SwimSignal, built on the same real data and the same
rules, so that Ethan can compare how each one looks and works before anything in production changes. This folder is
not published: `scripts/build_site.py` copies `prototypes/research-lab/` only.

## Run it

    python3 -m http.server 8811        # from the repository root
    open http://localhost:8811/prototypes/redesign-2026-12/

The data is fixed at one forecast issue, so every prototype opens on the evening of **Tuesday 15 December 2026**,
55 minutes after the 21:59 issue.

## The data (all real, nothing invented)

| File | What | Source |
|---|---|---|
| `shared/data.js` (`window.SS_DATA`) | 142 places: the issued level for today and each of five days, the score, rain in the 48 h to midday, live status counts, the bathing-water rating, algae check, last lab sample, Environment Agency advice, water temperature estimates; each place's upstream overflows with weight, travel time, spill chance per day and live status; all 14,214 monitored overflows (discharging now, stopped within 48 h, no current reading); each place's daily level since 1 November; the 2026 lab samples; the traced river path for 9 places | the `state` release of this repository (`tools/make_data.py`), the forecast issued 15 Dec 2026 21:59 UTC |
| `shared/levels.js` (`window.SS_LEVELS`) | hourly river level at the nearest Environment Agency gauge on the same river, 8 to 15 Dec, with the gauge's typical range, for 4 places | EA flood-monitoring API, Open Government Licence (`tools/fetch_levels.py`) |
| `shared/geo.js` (`window.SS_GEO`) | land, lakes and three tiers of rivers | OS Open Rivers (OGL) for Great Britain, Natural Earth (public domain) for land, lakes and Ireland's rivers (`tools/make_geo.py`) |
| `../../guides/photos/*.jpg` | the site's own place photos, 640 x 480, CC BY-SA 2.0 from Geograph | credit, title and licence are in each place's `photo` field: show the credit wherever a photo shows |

What the data does **not** hold, so no prototype may show it: weather (air temperature, wind, sun), forecast rain
as a field over the map (only the rain total at each place), river levels away from the 4 gauges above, tides and
waves, satellite imagery, the E. coli estimate as a figure in December.

## The shared code

- `shared/model.js` (`window.SS`): every sentence about a level, in the live site's own words (`src/dipcast/site/levels.js`):
  `SS.headline(p, day)`, `SS.action(p, day)`, `SS.liveLine(p)`, `SS.clearsLine(p)`, `SS.levelWord(l)`, `SS.level(p, day)`,
  `SS.issuedLine()`, `SS.isStale()`, `SS.counts(day)`, `SS.changeSince(id)`, `SS.saved()`, `SS.toggleSaved(id)`,
  `SS.demoSaved()`, `SS.dates`, `SS.dayShort(iso)`, `SS.dayWord(iso)`, `SS.plainName(name)`, `SS.distanceKm(a,b)`,
  `SS.miles(km)`, constants `SS.CAVEAT`, `SS.OTHER_RISKS`, `SS.ECOLI_OFF`, `SS.FOUND_NONE`, `SS.NO_FORECAST`.
- `shared/map.js` (`window.SSMap.create(el, opts)`): a canvas map of land, lakes and rivers with pan, wheel and pinch
  zoom, keyboard control, fly-to, clustering, an overflow layer, a traced-path layer and hooks to draw places your way
  (`style.drawPlace`, `style.drawCluster`, `style.drawOverlay`, `style.drawRain`). It makes no network request.

## Places to show (each demonstrates a state the design must handle)

| id | What it shows |
|---|---|
| `wharfe-burnsall` | very high risk today, an overflow discharging upstream, 22 mm of rain forecast tomorrow, level falling to moderate on Thursday: the main showcase |
| `lune-crook-o-lune` | a severe event: very high all five days, 12 of 26 overflows upstream discharging |
| `bw-ukd1203-45625` (Windermere, Lakeside YMCA) | a lake, low risk, rated excellent, a designated bathing water |
| `bw-ukh1201-09801` (Sheep's Green, River Cam) | rated poor, so high risk whatever the spills; live status unavailable from one company (partial monitoring) |
| `bw-ukj2310-11945` (Frensham Great Pond) | low forecast but the Environment Agency advises against bathing (harmful algae): the official advice must win visually |
| `gordale-janets-foss` | no monitored overflow found upstream: teal, never "low" |
| `loughrigg-tarn` | no forecast in this update: grey, says so, never reads as favourable |

States every direction must show somewhere: stale data (open any page with `?stale` and the issue time reads 31 hours
old, with a visible notice), winter (the E. coli estimate is out of season and says so), and missing data.

## Rules (from docs/DESIGN.md and Ethan's brief; non-negotiable)

1. Never call water safe or clean. Low is "Low risk", with the action sentence beside it.
2. Missing data never reads as favourable: no forecast is grey and worded; "No monitored overflow found upstream" is
   teal, worded, and never counted as low.
3. A level is never colour alone: its word sits beside or under every mark, and charts work in greyscale.
4. Keep the kinds of information apart, each with its own label and treatment: a direct measurement (a lab sample, a
   gauge reading), a live monitor indication (an overflow's status), a modelled estimate (the level, water temperature),
   a forecast (days 1 to 4), a historical tendency (the seasonal pattern, the past levels), official advice (the
   Environment Agency) and experimental research (the Research Lab).
5. Show when and how fresh: the issue time is beside the answer; a reading has its own time.
6. Uncertainty is shown, not hidden: the three rain-forecast members give a range for days 1 to 4; days 3 to 5 are
   less certain than tomorrow and say so.
7. Strong warning colours are for raised levels and official warnings only. No gradients for decoration, no blobs,
   no pills for their own sake, no emoji, no uppercase tracked labels, no oversized marketing copy.
8. No third-party request: no CDN, no web fonts from another host, no map tiles. Fonts are SIL Open Font License
   files kept in the prototype's own folder with their licence.
9. Mobile first. 44 px touch targets, 16 px inputs, focus rings, `prefers-reduced-motion` respected, light and dark.
10. The action sentences, caveat and live-status line are `shared/model.js`'s words: do not rewrite what the site
    claims. Layout, hierarchy and how much shows before a tap are the design's to change.

## Screens each prototype has

Hash routes, so every screen has a link: `#/` home for a first visit, `#/you` home for a returning swimmer with saved
places, `#/map`, `#/place/<id>`, `#/place/<id>/days` (the five-day forecast in depth). Each works from 320 px to
1,600 px wide.
