# Three visual treatments of Home and Place, 21 December 2026

A prototype for one choice. Nothing here is published: no build reads this folder, and `preview/app.js` calls it only when
`window.TREATMENT` is set, which only the local preview server does.

    python3 scripts/preview_redesign.py --treatments prototypes/treatments-2026-12

Then open `http://localhost:8797/preview/?look=3`. `look` is `1` Field journal, `2` Lake house, `3` Waterline, or `a` for
the design they start from. A strip at the foot moves between them; `&bare` leaves it out.

`--photos DIR` serves larger copies of the guides' photos (from `scripts/fetch_post_photos.py`) in place of the committed ones.

Every level, figure and advice line comes from the page's own functions. The treatments change how they are drawn, not what
they say. Under official advice the advice is the largest thing on the page and the level steps back.

After the choice: move the chosen stylesheet into `preview/next.css`, its drawing into `preview/app.js`, and delete this folder,
the `TREAT` hooks and the older `?look=b` and `?look=c`.
