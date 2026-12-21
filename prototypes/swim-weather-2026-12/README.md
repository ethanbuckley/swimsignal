# Swimming weather and lake wind: demonstration

Components on saved, real records from 21 December 2026. Not published: the site build copies only
`prototypes/research-lab/`. The evidence, licences, limits and integration plan are in
[docs/SWIM-WEATHER-2026-12.md](../../docs/SWIM-WEATHER-2026-12.md).

From the repository's root:

```
python3 -m http.server 8899 --bind 127.0.0.1
```

Then open <http://127.0.0.1:8899/prototypes/swim-weather-2026-12/>. The buttons at the top change the place.

- `swim-hours.js`: `SwimHours.mount(element, forecast, place, { hour, onHour, nameOf })`. `nameOf` writes an
  overflow's name as the site does; the page passes `overflowNames` from the live `levels.js`
- `lake-wind.js`: `LakeWind.mount(element, lake, { image, spot, wind, onFree })`
- `buoys.js`: `Buoys.mount(element, buoys)`, the four buoys against the failed estimate. For the research page only
- `swim-weather.css`: every rule is under `.sw`
- `data/`: written by `scripts/wind_exposure/build.py` (lakes) and `forecast.py` (hours). `buoys.json` is copied from the
  test's score file, `docs/LAKE-WIND-EXPOSURE-2026-12-score.json`

Tests: `node --test tests/site_swim_weather.test.cjs` and `uv run pytest tests/test_wind_exposure.py`.
