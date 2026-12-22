# SwimSignal Earth, prototype

One map of pollution forecasts, spills, rain, river levels, wind, water temperature, official ratings, satellite pictures and
the water upstream, with a time slider. Three regions, one reading of the data (22 December 2026, 11:00). Not published.

`python scripts/earth/refresh.py <work folder>` makes the data again.

Serve the repository's root (`python -m http.server`) and open `/prototypes/swimsignal-earth-2026-12/`. Add `?trials=1` for the
trial river level model. Everything else is in `docs/SWIMSIGNAL-EARTH-2026-12.md`.

- `model.js`: what each layer may show at each hour, and in which words. No page and no clock.
- `draw.js`: the map. `app.js`: the panels, the slider and the address.
