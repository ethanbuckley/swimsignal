# SwimSignal Research Lab

Exploratory exhibits on data already read. They change nothing in the forecast. The site build copies this folder to
`lab/` (`scripts/build_site.py` `write_lab`, record `docs/RESEARCH-LAB-LIVE-2026-11.md`), with a frozen copy of the
research files it reads. Run from the repository root, as below, the exhibits read `data/research/` as committed.

The numbers below are for this folder's own notes and the records. Since 22 December 2026 the pages do not show them: each
page is headed by the question it answers, and opened from a swim spot it leads with that spot (`lab.js`, `LAB.atPlace`;
`docs/DESIGN.md`, "Research where it helps"). The front page's answers are typed, and `tests/test_lab_build.py` holds each
figure in them to the file it came from.

| Exhibit | Folder | State | Record |
|---|---|---|---|
| 1. The lake from space | `lake-from-space/` | live, exploratory | `docs/LAKE-FROM-SPACE-EXPLORATION-2026-11.md` |
| 2. Where does the pollution go? | `pollution/` | live, exploratory | `docs/POLLUTION-PATHS-EXHIBIT-2026-11.md` |
| 3. How good are the forecasts? | `forecasts/` | live, exploratory | `docs/FORECAST-RECORD-EXPLORATION-2026-11.md` |
| 4. Catchment workspace | `workspace/` | live, exploratory | `docs/CATCHMENT-WORKSPACE-2026-11.md` |
| 5. Sampling gaps | `sampling/` | exploratory planning aid | `docs/SAMPLING-GAPS-EXHIBIT-2026-11.md` |
| 6. The overflow ledger | `overflow-ledger/` | live from 25 Nov 2026, model accounting, no test | `docs/OVERFLOW-LEDGER-2026-11.md` |
| 7. A river's bad days | `rivers/` | live from 25 Nov 2026, two frozen-model backtests, each read once | `docs/RIVER-UNSEEN-PROTOCOL-2026-11.md`, `docs/RIVER-WINTER-READ-2026-11.md` |
| 8. A lake the model has never seen | `lakes/` | live, three dated reads | `docs/LAB-LAKES-EXHIBIT-2026-11.md` |
| 9. Warm weeks and algae | `algae-weather/` | from 8 Dec 2026, one frozen-model read on two unseen summers | `docs/LAKE-ALGAE-WEATHER-2026-12.md` |
| 10. Rain at the beach | `beach-rain/` | from 11 Dec 2026, every beach's samples by rain; coastal C1 read once on each set | `docs/COASTAL-C1-PROTOCOL-2026-11.md`, `docs/ANYWATER-UK-STATEMENT-2026-11.md`, `docs/ANYWATER-IE-STATEMENT-2026-11.md` |

Exhibit 6 keeps Ethan's decisions of 19 Nov 2026: no national list of overflows (they are named one catchment at a
time, as exhibit 2 and each spot page name them), no table by company, and no season figure (stage 2's reproduction
check failed as stated, `docs/OVERFLOW-LEDGER-SEASON-2026-11.md`). The build publishes its research file without
the company dimension (`build_site.lab_ledger_copy`); the season file is not copied.

Pages inside an exhibit (`build_site.LAB_SUBPAGES`), in the sitemap but with no Lab bar entry or front-page card:

| Page | Folder | Linked from | Record |
|---|---|---|---|
| What if (CATCH-SIM) | `workspace/whatif/` | exhibit 4 only (its section 5) | `docs/CATCH-SIM-2026-12.md`, `docs/WHATIF-LAB-PUBLISH-2026-11.md` |

The what-if view is published from 28 Nov 2026 on Ethan's decision: in the Lab only, and with overflows unnamed. Its
files show each overflow as "overflow A", "overflow B", ... in the export's order (the model's weight at the spot,
largest first; equal weights by the company's id, not shown). `scripts/lab_catch_sim.py` writes them that way through
`scripts/lab_whatif_unname.py`, whose `check` fails if a file names one. No Lab folder is left out of the build now
(`build_site.LAB_UNPUBLISHED` is empty).

## Run it

1. From the repository root, start a static server:

   ```bash
   python3 -m http.server 8823
   ```

2. Open http://localhost:8823/prototypes/research-lab/

It worked if the front page lists nine exhibits and each one opens with its answer and "The figures behind it".
"This exhibit's data could not be loaded" means the server was started in the wrong folder. From the repository the
header is a stand-in with the name only; the site build puts the site's own header and phone bar there. A page showing the main
SwimSignal app means another server or an old service worker holds that port: pick another.

## Shared
- `lab.js`: the drawn map of Great Britain (`LAB.drawMap`) and the dot-and-interval chart (`LAB.dots`).
- `assets/wide/`: one 4 km true-colour picture per weekly lake, made by `scripts/lab_wide_pictures.py` (1 Nov 2026: 18
  requests, 25.3 MiB, caps 80 requests and 60 MiB; scratch `DIPCAST_ROOT`/`DIPCAST_STATE`; `data/research` hashed
  before and after, unchanged). `wide.json` records each scene, its time and hash. Pictures, not readings.
- `refresh.json` exists only in a site build (`build_site.write_lab_refresh`): each part's date, read by the
  "Data as of" line in `lab.js`. Run from the repository, that line stays empty.
- `places.json` exists only in a site build too (`build_site.write_lab_places`, 11 Dec 2026): every listed place each
  exhibit holds. `lab.js` lists them at the foot of an exhibit ("N places in this exhibit"), and the front page finds
  the visitor's saved places in it. Run from the repository, neither shows.
- `assets/paths/` (the site build remakes these every build from its own network): each spot's upstream overflows (the forecast's own distance, travel time and weight) and the mapped
  rivers joining them, from `scripts/lab_pollution_paths.py` (offline; scratch root linking the cached network).
- `workspace/data/`: one file per catchment (Windermere, the Wharfe at Ilkley) with every layer the workspace draws, from
  `scripts/lab_catchment_workspace.py` (offline; scratch `DIPCAST_ROOT` linking the rain cache and the EA event files,
  hashed before and after, unchanged). Outcomes to 30 Sep 2026 only.
- `assets/britain.json`: England, Wales and Scotland outlines from ONS (OGL), simplified on the server, one request
  (`scripts/lab_britain_outline.py`).

- The shell: every page links the site's `src/dipcast/pages/page.css` before `lab.css`, so the fonts, header, phone bar,
  fields and tables are the site's. The build swaps the stand-in header for `build_site.site_header` and adds the phone
  bar. Each exhibit has one link back to the Lab over its title (`.crumb`) and ends with the previous and next one
  (docs/DESIGN.md, "The Research Lab on the app look", 8 December 2026).
- `lab.css`: what the Lab adds to `page.css`: an exhibit's opening, the figure tiles, plates and captions, the drawn
  maps. Since 8 December 2026 on the site's own page, ink and typeface, with no grain, dark opening or monospaced face.
- `sampling/gaps.json`: every spot's place and samples, the calendar and the fixed-day rain shares, from
  `scripts/lab_sampling_gaps.py` (committed files only; `check` matches it to the planner's file, which exhibit 5 also reads).
- `storm/` (exhibit 11): a replay of 12 to 19 December 2026 on the Wharfe. It reads
  `../../data/research/storm_wharfe_2026_12.v1.json`, made by `scripts/make_storm_replay.py` from the river twin's
  snapshot, EA readings and the build's overflow polls (the script's docstring has the exact inputs). No cover picture yet.
- `assets/covers/`: the ten exhibits' covers as 320 px pictures, for the Research page, Accuracy and the
  earlier place page (not this front page or a place's page, from 22 Dec 2026). All nine retaken on 11 Dec 2026, and exhibit 10's taken the same way the same day, from this front page's light drawn covers of 8 Dec (a local
  build, headless Chrome at 2x: each cover drawn square at 320 px with its corners and text hidden and the map widened
  to fill the square, then scaled to 320 px, JPEG quality 85). Retake them if an exhibit's cover changes.
- `../../data/research/overflow_ledger.v1.json` (exhibit 6 and its cover on this front page): ledger v1 as committed,
  from `scripts/export_overflow_ledger.py`. The build copies it to `lab/data/`.
- `lakes/reads.json` (exhibit 8): the lake reads as committed (#584's scores, bench reads 1 and 2, the average-lake check)
  and the tested lakes' positions, from `scripts/lab_lake_reads.py` (`check` compares it with those files).
- `../../data/research/coastal_rain_history.v1.json` (exhibit 10 and its cover on this front page): every beach's samples
  split by the rain in the 2 days before, as committed by `scripts/coastal_c1/export_rain_history.py`; the same file
  the beach pages' rain lines read. Names come from the site's `water/index.json`, so a repository preview shows ids.
- `algae-weather/reads.json` (exhibit 9): every EA algae check at the 18 lake bathing waters, May to September 2020-26, with
  the frozen ALGAE-WEATHER model's chance with and without the week's weather, and the read's figures, from
  `scripts/lab_algae_weather.py`. `make` needs #377's checks file (swimsignal-private) and the model's weather table
  (scratch), both hash-checked, and refuses unless the 2025-26 Brier scores equal `read.json`'s; `check` needs neither.
  2020-24 chances are in-sample and the page says so.
- `rivers/reads.json` (exhibit 7): the two river read results as committed (`docs/river-unseen/result.json`,
  `docs/river-winter/result.json`) and the summer read's 59 points, from `scripts/lab_river_reads.py` (committed files
  only; `check` compares the file with the results, and a test runs it). Figures the winter result reports on summer
  rows already read are labelled development on the page.
- Links in: `#lake=`, `#spot=`, `#bw=` and `#c=…&spot=` open an exhibit on a place; a place an exhibit lacks is said in a
  status line, never swapped quietly. Each exhibit links back to "Today's forecast for" the place it shows.
- Each exhibit: a question and a plain answer with figures; numbered sections; real data only, missing data drawn as
  missing; notes labelled "stated in advance" or "exploratory"; what it cannot tell you; next questions with what
  would be unconvincing. Every figure is read from a committed file when the page loads.
- Screenshots: `shots/` here and in each exhibit, clock fixed at 1 Nov 2026 14:00 UTC.
