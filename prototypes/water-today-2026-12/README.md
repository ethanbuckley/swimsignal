# Water Today (prototype, December 2026)

A national page of what England's storm overflows, rivers and rain gauges are reporting. It is a prototype: one
snapshot from 21 December 2026, on no site and in no build. The record, the checks and the release assessment are in
[docs/WATER-TODAY-2026-12.md](../../docs/WATER-TODAY-2026-12.md).

Open `index.html` in a browser. It is one file and asks for nothing from the network.

| Path | What it is |
|---|---|
| `index.html` | The page, built. Do not edit it |
| `src/` | The page's template, styles and script |
| `data/water-today.json` | Every figure on the page, with its definition, denominator, time and source |
| `data/catchments.json` | 90 management catchments in 10 river basin districts, simplified |
| `reports/` | The daily and weekly briefings as plain text |
| `weekly/` | The fixed weekly page: one folder for each week, by its last day |
| `screenshots/` | The page at 1440 and 390 pixels wide |

Rebuild it with new data (14 requests, about 73 MB, about 4 seconds to build):

    uv run python -m scripts.water_today.build --fetch /tmp/water-today
    uv run python -m scripts.water_today.build /tmp/water-today

Build the page for the last full week (four files, about 6 MB). It writes nothing if a feed is late or incomplete:

    uv run python -m scripts.water_today.weekly --fetch /tmp/water-today
    uv run python -m scripts.water_today.weekly /tmp/water-today

Check it:

    uv run pytest -q tests/test_water_today.py tests/test_water_today_weekly.py
    node tests/browser_water_today.mjs [folder for screenshots]
