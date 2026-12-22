# Quality checks

Two sets of checks for the pages a swimmer uses.

## On every pull request

`tests/site_qa_scenarios.test.cjs` draws seven made-up places (`scenarios.cjs`) with the pages' own code, without a
browser. The existing site test workflow runs it, because its name starts `site_`. The made-up places are: an official
restriction with a low forecast, no forecast early in the week and very high later, a stale river gauge with heavy rain,
no water sample, a spill under way, silent monitors, and a very long name with no photo.

## Before a release (optional, real browsers)

    cd tests/qa && npm install && npx playwright install chromium webkit
    node run.mjs --quick                                Chromium, phone and laptop, about a minute and a half
    node run.mjs                                        Chromium and WebKit, seven sizes, about 10 minutes
    node run.mjs --live https://swimsignal.co.uk/       the published site, about 15 minutes

`--only journeys` or `--only sweep`, `--browser`, `--size` (names in `harness.mjs`) and `--out` narrow a run.
Results go to `tests/qa/out/results.json`, with screenshots. The exit code is 1 when a journey fails or a page throws.
Layout, accessibility and keyboard findings are listed in `results.json` and do not fail the run: read them.

- **Journeys** (`journeys.mjs`): one whole swim (plan, compare, watch, place, back), search, save and remove, day tabs and shared addresses, Back and Forward, the map,
  official restrictions on every page that carries them, failed and old forecasts, offline and back (live, Chromium).
- **Sweep**: each page at each size for sideways scroll, cut-off text, covered or tiny controls, controls with no name,
  links to a missing part of the page, script errors, broken internal links, keyboard focus, and axe-core's
  accessibility rules.

A run against the live site reads it and writes nothing: the harness refuses every request that is not a GET to the
site itself, turns off `sendBeacon` and opts the browser out of the action counter. Map tiles are refused too, so the
map's background is grey in screenshots.

## Limits

- WebKit here is Playwright's build, not Safari on an iPhone. No phone keyboard opens, so keyboard overlap is untested.
- Browser zoom is stood in for by a smaller window (640 x 400 is 1280 x 800 at 200%).
- The source pages are not built pages: what `build_site.py` adds (a place's own address, the service worker, the
  pre-drawn HTML) is only checked by the live run.
- A finding by `results.json` is a lead. Look at the screenshot before calling it a fault.
