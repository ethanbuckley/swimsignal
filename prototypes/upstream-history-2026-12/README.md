# Upstream explorer and "How today compares": demonstration

Two components on saved, real records from 21 December 2026. Not published: the site build copies only
`prototypes/research-lab/`. The evidence, licences, limits and release scope are in
[docs/UPSTREAM-HISTORY-2026-12.md](../../docs/UPSTREAM-HISTORY-2026-12.md).

From the repository's root:

```
python3 -m http.server 8899 --bind 127.0.0.1
```

Then open <http://127.0.0.1:8899/prototypes/upstream-history-2026-12/>. The links at the top change the place.

- `upstream.js`: `Upstream.mount(element, { latest, replay })`
- `history.js`: `ThenAndNow.mount(element, history)`
- `upstream-history.css`: every rule is under `.uh`
- `data/`: written by `scripts/upstream_history/build.py`

Tests: `node --test tests/site_upstream_history.test.cjs` and `uv run pytest tests/test_upstream_history.py`.
