# OWN-RECORD switch: C1 in the issued spill forecast, off by default (14 December 2026)

What it is: `src/dipcast/model/own_record.py`. With the environment variable `DIPCAST_OWN_RECORD` set, the build's
spill model (`forecast._model()`) adds C1's frozen offsets ([the read](OWN-RECORD-2026-12.md), column `off_c1_own` of
`OWN-RECORD-2026-12-offsets.csv`) to the overflows of the companies the switch covers. Everything downstream (the
lead calibration maps, the ensemble, the live-status switch, the pages) reads the same model, so nothing else changes.

Off by default. **Switched on 14 December 2026** (Ethan, after Read 2's September part passed): the repository
variable `DIPCAST_OWN_RECORD` reaches the build through one line in `.github/workflows/site.yml`, in the "Build
forecasts and site" step's `env:`. `tests/test_own_record_switch.py` checks that this line is there and that nothing
else in the repository names the variable. The method page's sentence about each overflow's own record is built from
the same variable (`build_site.with_own_record`), so it names the three companies only while the build uses them.

## Which companies

- `1` covers Severn Trent, Southern and Yorkshire (`own_record.SUPPORTED`). These are the three that Read 1 showed
  better on their own (interval wholly below zero): −2.7%, −1.8% and −2.5% in Brier score.
- A list of names covers the supported ones it names, for example `yorkshire,southern`.
- A name outside the three is logged and left out. That includes the five companies Read 1 tested where C1 sat inside
  the noise. Anglian (+0.15%), Northumbrian (+0.27%) and Thames (+0.51%) had the point estimate the wrong way. Wessex
  and South West were better on the point estimate but not shown better. Adding a company is a code change with its
  evidence.
- United Utilities keeps production's own offsets. C1 never replaces or adds to an offset production already has.

## Fail-safe and rollback

- The build reads `data/processed/own_record/c1_offsets.csv`: site id, company and C1 offset copied as text from
  the frozen `OWN-RECORD-2026-12-offsets.csv` (`adee2ce2...`). A test checks the two match, and the build checks the
  copy's SHA-256 (`b5983c07...`). If the copy is missing or different, the switch stays off for that build and the
  log says so. The build reads no file under `docs/`, which page-only builds treat as page source.
- With the switch on, the version stamp (forecast log, and each spot's `assumptions.version`) gains
  `;own=c1-v1:Severn+Southern+Yorkshire`. Live scores
  split at that date, as they did for the live-status switch.
- Rollback: delete the repository variable (or set it to empty). The next build is exactly as before.

## Before and after, one build's predictions

I ran one build's spill chances three ways on the same inputs. The inputs:

- every English overflow in the 2025 returns (14,180);
- seven days, 25 to 31 August 2026;
- rain from the shared cache's 2026 files (read only);
- production's model and the lead-0 calibration map;
- scratch `DIPCAST_ROOT`.

| Run | Finite chances | SHA-256 of the array | Model stamp ends |
|---|---|---|---|
| `main` (ebec7c42), variable unset | 99,260 | `0aa015ac...bc52eb` | `rain=open-meteo-forecast` |
| this branch, variable unset | 99,260 | `0aa015ac...bc52eb` | `rain=open-meteo-forecast` |
| this branch, `DIPCAST_OWN_RECORD=1` | 99,260 | `36ec6a22...0f4d0f` | `;own=c1-v1:Severn+Southern+Yorkshire` |

With the variable unset the two arrays are byte for byte the same, so issued forecasts do not change. With it set,
the chances changed only for the three companies:

| Company | Overflows | Changed | Mean chance off | Mean chance on | Largest change |
|---|---|---|---|---|---|
| Severn Trent | 2,452 | 2,421 | 0.0694 | 0.0691 | 0.34 |
| Southern | 977 | 941 | 0.0375 | 0.0371 | 0.14 |
| Yorkshire | 2,186 | 2,141 | 0.0770 | 0.0769 | 0.19 |
| the other six, United Utilities included | 8,565 | 0 | | | 0 |

The changed overflows are exactly the 5,503 with a C1 offset. The other 112 of the three companies had under 50%
EDM operation in their 2025 return (89) or none recorded (23), so the fit gave them no offset.

## Switching it on (Ethan, 14 December 2026)

1. In `.github/workflows/site.yml`, in the "Build forecasts and site" step's `env:`, directly under the
   `DIPCAST_LIVE_STATUS` line, add `DIPCAST_OWN_RECORD: ${{ vars.DIPCAST_OWN_RECORD }}`, indented 10 spaces like the
   lines around it. The session's GitHub token has no workflow scope, so this edit is yours.
2. Set the repository variable `DIPCAST_OWN_RECORD` to `1` (Settings, Secrets and variables, Actions, Variables).
3. How you'll know it worked: after the next full build, each spot's `assumptions.version` in `data/spots.json` (and
   the forecast log's version) contains `;own=c1-v1:Severn+Southern+Yorkshire`. To check:
   `curl -s https://swimsignal.co.uk/data/spots.json | grep -o 'own=c1-v1[^;"]*' | head -1` prints
   `own=c1-v1:Severn+Southern+Yorkshire`; before, it prints nothing. The build log has the line "own record: C1
   offsets on for 5,503 overflows", and the method page names Severn Trent, Southern and Yorkshire beside United Utilities.

Rollback: delete the repository variable. The next build is as it was before, page included. The workflow line can
stay: with the variable unset it passes an empty value, which is off.
