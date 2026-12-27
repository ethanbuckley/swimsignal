# Blue-green algae on the lake pages (26 December 2026)

Ethan asked on 26 December 2026 to get algae forecasting on the site soon, without waiting for 2027.

## What a lake page shows

- **The last Environment Agency check**, dated, with the season's tally. These were on the page already (`dipcast.algae`).
- **What to look for and where to report it**, on every listed lake, with or without checks. The advice follows GOV.UK's
  "Algal blooms: advice for the public and landowners" (Open Government Licence v3.0). Reports go to the Bloomin' Algae
  app, or in England to the Environment Agency's incident line. Scottish pages name the app, which tells SEPA. The page
  links to the app and uses none of its records.
- **An outlook for today**, at the 18 lake bathing waters, May to September, with `DIPCAST_ALGAE_OUTLOOK=1`: "If the
  Environment Agency checked today, the chance its sampler would see some algae is about 3 in 10."

No lake page says a lake is clear of algae. The outlook does not change the level, and it is hidden where official
advice against bathing is shown.

## The evidence for the outlook

The model is `W` of `LAKE-ALGAE-WEATHER-2026-12.md`: the month, the lake's own rate, the last check, and the past
week's daily maximum temperature, wind and sunshine. It was frozen on 2020-24 and read once on 2025-26: 672 checks,
180 with algae seen.

- Brier score (the mean squared gap between the chance and what happened; lower is better): 0.126 with the weather,
  0.131 with month, lake and last check alone. The gain, 0.0057 (95% interval 0.0014 to 0.0099), beat the bar set
  beforehand, 0.0037.
- Most of the skill comes from the lake, the month and the last check. The weather adds about 4%.
- The mean chance was 0.90 of the observed rate, so it ran a little low.
- The weather helped at some lakes (Frensham most) and not others (worse at Colwick and two Hampstead ponds).
- Live weather is Open-Meteo, the model was fitted on ERA5-Land. On 2025-26 the two gave Brier 0.1258 and 0.1257.

What it does not claim: blue-green algae, toxins, cell counts, safety, or anything from October to April, when there
are no checks to fit or test it on.

This releases it on the frozen-model backtest (`RESEARCH-WORKFLOW.md`, "Backtest instead of waiting"). The 2027 log and
its read on 31 January 2028 (`LAKE-ALGAE-WEATHER-2027.md`) are unchanged and become the monitoring. The page shows the
logged number itself (`today_chances`), so what is shown is what is scored. That record's "nothing reaches the site" now
holds for the logging only. If the read fails, the switch goes off.

## Switching it off

Set the repository variable `DIPCAST_ALGAE_OUTLOOK` to `0`. The log and the rest of the section carry on.
