# Consumer experience audit and sprint, 21 December 2026

Ethan's brief asked for ten things and said to audit the live product and `main` first. This is that audit, what was built, and
what was not. Method: read `docs/DESIGN.md`, the code on `main` at 5fbb628f and the live site (swimsignal.co.uk) at 390 and
1,440 px on 21 December 2026, using headless Chrome. Screenshots are in this folder.

## The ten items

| # | Item | Status on `main` | This sprint |
| --- | --- | --- | --- |
| 1 | Personalised briefing for saved places | **Exists.** "Your places today" (15 Dec); the next look (19 Dec) puts search first and keeps the first saved place's five days and its "since you looked" line, with the readings in a sheet. | Not rebuilt. |
| 2 | Changes since the last visit | **Exists.** `since.js` on Saved, the briefing's per-place note (`briefNote`), and "Since yesterday" on a place's page (`yesterday.js`). | Not rebuilt. |
| 3 | Interactive five-day conditions timeline | **Missing.** The day strip showed the pollution level only; rain, river level, water and wind were in separate sections for one day. | **Built:** [PR 1095](https://github.com/ethanbuckley/swimsignal/pull/1095), "Five days here". |
| 4 | Compare up to three locations | **Exists.** "Compare your places" on Saved (`compareHtml`: three places, five days, what each level rests on). | Not rebuilt. |
| 5 | Shareable location and conditions reports | **Partly exists.** Share as a picture, as text, a shared list link, a plan link, `record.html` (one A4 decision record) and the sites view. | Not built. See below. |
| 6 | Forecast change explained with real inputs | **Exists.** "Since yesterday" gives the issued forecast against the last one, with the readings that moved, and says changes seen together are not evidence of cause. "Since the highest reading" on rivers. | Not rebuilt. |
| 7 | Historical forecast performance | **Exists in general** (`verification.html`, "How accurate is it?"). **Missing for a single place.** | Not built. See below. |
| 8 | Observation freshness | **Partly exists.** Each tile has its own time; a stale gauge is "no current reading"; feeds age (PR 1087, 20 Dec). Nothing listed every input's time in one place. | **Built** inside PR 1095: "How current is each input". |
| 9 | Mobile map and saved-place interactions | **Redesigned 19 to 20 Dec** (four tabs, map sheets, Saved with five days side by side). | Not changed. I did not test map gestures in this sprint. |
| 10 | Professional multi-location organiser prototype | **Partly exists.** The sites view lists venues with their five days; the maker is on the organisers' page. | **Built:** [PR 1096](https://github.com/ethanbuckley/swimsignal/pull/1096), "Organiser board". |

## What was left out, and why

- **5, a shareable report page.** A shared place link already opens live conditions, which is better than a snapshot for a
  swimmer. `record.html` is the snapshot, for organisers. A consumer "report as issued" would be a third thing with its own
  wording to maintain and no evidence yet that swimmers want it. The cheapest next step is a "Share a venue board" link from
  PR 1096, which needs no new page.
- **7, forecast performance for one place.** No file holds the forecast and the outcome for a single place, so a per-place
  record would need either new logging or a research decision on what may be claimed. `AGENTS.md` keeps active evaluation
  windows frozen and says not to claim what the data cannot carry. Nothing was drawn or estimated.
- **Coast and international pages** (`/water/...`) say "SwimSignal makes no forecast for this water" and show the official
  record with dates. There is no five-day grid to add there. They carry their own tile times (see
  `audit-coast-and-ireland-390.webp`).

## Pages tested

River (Wharfe, Burnsall), lake (Rydal Water), English coast (Downderry), Republic of Ireland coast (Aillebrack/Silverhill), the
home page and the sites view, at 390, 768 and 1,440 px, on the dev copy with the live data of 21 December.

| Check | Result |
| --- | --- |
| Horizontal overflow | None on any page at any width. |
| One `h1`, no skipped heading levels, no duplicate ids | Pass on all. |
| Images without `alt`; buttons or links without a name | None. |
| Layout shift (390 px) | River and lake 0. Sites view **0.26 on `main`, 0 on PR 1096** (the foot jumped as rows loaded). |
| Five-days grid | Buttons are 48 px tall; Left and Right arrows move between days; the day's sentence is a live region. |

**Not checked:** colour contrast by a tool (the grid uses the design tokens, which `docs/DESIGN.md` records at 5.2:1 or more for
level words), Safari, a screen reader beyond the accessible names, throttled-network load times (the local copy is not
representative; the five-days grid adds one 15 kB script, unminified, and no request). The home page's layout shift on the dev
copy (0.7) is the unbuilt template; the live home page measures 0.

## Figma

The Figma connector signs in, but the account's seat is "View" on a starter plan. I did not try to create files, so the
designs were checked as built pages and not drawn first.
