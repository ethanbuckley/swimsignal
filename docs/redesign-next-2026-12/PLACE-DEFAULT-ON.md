# Place page, next look: default on (20 December 2026)

This PR makes the place page from #1064 the default and brings in the storm replay from #1054. Both were reviewed
by an independent read on 20 December 2026. The three safety findings on #1064 were fixed before this PR (see
PLACE-PAGES-PROPOSAL.md, "Working preview").

## What changes for a visitor

- Every listed place's page opens in the new layout, including the build's prerendered copy (so nothing jumps when
  the script runs). Points on the map that are not listed places, and places whose data failed, keep the current
  layout.
- The "Preview" line at the top of the page goes, because it is no longer a preview.
- `?place=current` on any place's address opens the current layout in that browser and keeps it. `?place=next`
  goes back to the new one.
- The Research page lists the storm replay as exhibit 11. Wharfe places link to it under "Why this level".

## The switch

Two lines, both in this PR:

- `src/dipcast/site/preview/app.js`: `const PN_DEFAULT = true;`
- `src/dipcast/site/preview/index.html` head script: add the class `pn` unless `dipcast.place` is `current`.

## Rollout

1. Wait for this PR's checks (browser, test, the full test job) to pass. `main` has no required check, so do not use
   auto-merge.
2. Merge with a merge commit. The push to `main` starts the site build (`site.yml`, on push).
3. Wait for the build and deploy jobs to finish (`gh run list --workflow site.yml --limit 3`).
4. On swimsignal.co.uk, check these pages at 375 px and 1,440 px, and in Safari:
   - `spot/bw-uke4100-08901/` (Ilkley): the dated forecast, five cells, the alert lines when raised, the storm link.
   - `spot/osm-windermere-waterhead/` (Waterhead), a lake: the lake level marked as a reading.
   - a place with an official notice that day, if any: the notice above the name.
   - a place with an older forecast, if the build is late: the "Older forecast" note.
   - a place with a missing day, if any: "No data" cells.
   - `lab/storm/` and `research.html`.
   - The page's source (view-source) starts the answer with "Forecast for", which shows the prerender drew the new
     layout.

## Rollback

Fastest, for every visitor: revert the merge commit (`git revert -m 1 <merge commit>`), push to `main`, and the
next build publishes the current layout. A smaller rollback that keeps the storm replay: set `PN_DEFAULT` to false
and restore the head script's two lines from #1064, in one commit.

For one browser, without a deploy: open any place with `?place=current`.

## Not checked

A real phone, or a screen reader by ear. Safari 26.6.2 on a Mac was checked at 1,440 px and 800 px (Safari on a Mac
cannot go narrower).
