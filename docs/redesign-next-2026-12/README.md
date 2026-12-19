# The next look: screenshots (19 December 2026, second pass)

The redesign behind `?ui=next` (docs/DESIGN.md, "The next look"). Headless Chrome, the clock fixed at
19 December 2026 15:10 UTC, the forecast issued 13:35 that day. Five places saved: Windermere Waterhead, Rydal Water,
Grasmere, Wharfe at Cromwheel (Ilkley) and Loughrigg Tarn. Phones are 2x, desktop 1x. Full-page shots show the
tab bar where the page ends.

## The four pages at four widths

| Page | 375 | 430 | 768 | 1440 |
| --- | --- | --- | --- | --- |
| Home | [375](home-375.webp) | [430](home-430.webp) | [768](home-768.webp) | [1440](home-1440.webp) |
| Plan (from Ambleside, 20 miles) | [375](plan-375.webp) | [430](plan-430.webp) | [768](plan-768.webp) | [1440](plan-1440.webp) |
| Map | [375](map-375.webp) | [430](map-430.webp) | [768](map-768.webp) | [1440](map-1440.webp) |
| Saved | [375](saved-375.webp) | [430](saved-430.webp) | [768](saved-768.webp) | [1440](saved-1440.webp) |

## States

- Home, first visit with nothing saved: [375](state-home-first-visit-375.webp)
- Search results ("Windermere"): [375](state-search-results-375.webp), [1440](state-search-results-1440.webp)
- Plan, Filters sheet: [375](state-plan-filters-375.webp)
- Plan, every place within reach opened: [375](state-plan-every-place-375.webp)
- Plan for Sunday, then its Map button: the map opens on Sunday: [375](state-plan-sunday-then-map-375.webp)
- Map, a cluster tapped (zoomed to its places): [375](state-map-cluster-zoomed-375.webp)
- Map, a place selected: [375](state-map-selected-375.webp)
- Map, the place card expanded: [375](state-map-expanded-375.webp), [1440](state-map-expanded-1440.webp)
- Map, Layers sheet: [375](state-map-layers-375.webp); Filter sheet: [375](state-map-filter-375.webp)
- Saved, empty: [375](state-saved-empty-375.webp), [1440](state-saved-empty-1440.webp)
- Saved, list menu: [375](state-saved-manage-375.webp)

## Missing forecasts and official warnings (edited data)

The live forecast that afternoon had no missing days and no official notices, so these use a copy of it with four
edits, made for the screenshots only:

- Grasmere: an Environment Agency advice against bathing (blue-green algae), since 16 December, checked 18 December.
- Windermere Waterhead: a National Park notice of blue-green algae near the jetty, not re-checked since 10 December.
- Rydal Water: no forecast for Monday 21 and Tuesday 22 December.
- Ullswater, Glenridding: an Environment Agency advice against bathing (sewage), since 17 December. This is the case
  Ethan found: it had been offered as plan B from Ambleside.

Shots: Saved [375](state-missing-and-warnings-saved-375.webp) and [1440](state-missing-and-warnings-saved-1440.webp),
Home [375](state-warnings-home-375.webp), Map with Grasmere expanded [375](state-warnings-map-375.webp),
Plan from Ambleside with Grasmere and Ullswater under advice [375](state-plan-advice-375.webp).

## First pass and second pass side by side

In [compare/](compare/): each image is the first pass (left, as reviewed) beside this pass (right), same data and clock.
Home, Plan, Map and Saved at 375 px, Home and Map at 1440 px, and the map's selected and expanded card.

## Next: place pages

A written proposal, not built: [PLACE-PAGES-PROPOSAL.md](PLACE-PAGES-PROPOSAL.md).
