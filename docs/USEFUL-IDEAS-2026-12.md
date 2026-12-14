# What would make SwimSignal more useful, December 2026

Written 11 December 2026. I walked the site as four people would, noted each point where they had to leave it to
decide, then ranked fifteen ideas. The first two are built in the PR that adds this file. Every "built" or "new" below
was checked against the code (`src/dipcast/site/*.js`, `src/dipcast/site/preview/`, `scripts/build_site.py`) and
`docs/DESIGN.md`, not from memory.

## The four walks

Done on the live site from 00:50 UTC on 11 December (forecast issued 10 December, 23:08), then on a copy of that build
served locally once GitHub Pages started refusing this machine.

**A Sunday river dip near Leeds.** Typed "Leeds". The first thing on the screen was "Bathing waters SwimSignal does not
forecast": Hayle Towans and Praa Sands, near Leedstown in Cornwall. The search had found two towns and put the second
one's beaches first. Under that, "Near Leeds": five places, all high or very high today. Flipping to Sunday: still none
at low risk within 20 miles. Saturday had one (Bolton Abbey), but only a tap on each day showed it. Plan a swim does the
same one day at a time, with one "better day" line. The place page gives Sunday's air, wind and daylight, and no water
temperature (that is today only). Where they leave: the day tabs, one by one, or a Facebook group to ask who is going.

**A lake swim in the Lake District.** "Windermere" finds five places, all low risk, with the wind's shore and the lake
level. Good. Missing: the water temperature after midnight (the estimate is dated the build's day, so it drops off the
page from midnight until the first build), and anything about how cold 6 °C is.

**A sea swim in Cornwall.** "St Ives" finds both St Ives, and Porthminster's page is the old long page: rating, past
samples, sea about 12 °C for five days, high water at Newlyn for two days, the tide's stream. All useful, all in
paragraphs. No wind, no waves, no daylight. Where they leave: a surf forecast for wind and swell, a tide app for Sunday's
tide, a weather app.

**A paddle on the Thames.** "Oxford" finds Port Meadow and Long Bridges, low risk all four days, river level steady at
Farmoor. The search also lists "Near Oxford Spires Park", the same places again. A paddle passes several places; the
area page orders a river from the top down, but there is no view of one stretch over the days. Where they leave: the
EA's Thames stream page when there is no warning on ours, and a map for get-in points.

## The ideas, ranked

Effort: S is one PR in a night, M two or three, L a project.

| # | Idea | Who | What they do differently | Data we have | Effort | Status |
|---|---|---|---|---|---|---|
| 1 | **The days near a town.** Under a town, postcode or "Places near me": one tile, a row a day, how many places within 20 miles are at low risk, the nearest of them and its weather | Anyone who searches a town (the Leeds dipper, a Windermere swimmer) | Picks the day and the place from one tile. Leeds on Sunday: "None of 5", then the nearest at low risk 38 miles away | `spots-lite.json`: each place's days and `weather.days` | S | **Built in this PR.** Extends decided things: the classic list's per-day counts (DESIGN, "The home page's opening, shorter", 29 Oct), Plan's better-day line, Saved's Find a window. ROADMAP 3.2 row 13 "Weekend planner" |
| 2 | **A town typed in full finds that town alone** | Everyone who searches a town | "Leeds" no longer lists Cornish beaches first; "Oxford" no longer lists Oxford Spires Park | `data/places.json` | S | **Built in this PR** (`findTowns`; the beaches-first test measures only the first town's waters) |
| 3 | **A beach's page as tiles**: sea temperature, next high water, rating and last sample as figures, the prose in sheets | Sea swimmers, 853 beaches with a sea square | Reads the day in one screen instead of a long page of paragraphs | All on the water pages now (`water_pages.py`) | M | New. Reverses "Hairlines, not tiles" for these pages only (DESIGN, "The prose pages", 8 Dec): a sea temperature and a high water are figures a reader acts on |
| 4 | **A text for a group chat**: "Sat at Bolton Abbey: low risk from sewage spills. High 8°, wind 24 km/h, light 08:17 to 15:45. A forecast, not a water test." and the link | Organisers in WhatsApp and Facebook groups | Pastes one line instead of a screenshot | Everything in `answer()` | S | New as text. The picture share exists (`sharePicture`), and an outing's link (`outing.js`) |
| 5 | **Water temperature on every day, and through the night** | Winter dippers | Knows Sunday's water before driving | Today's estimate (`water_temp_est`); the winter curve passed on unseen winters (#638) | S for the night gap; M for future days | Partly built: `waterTemp` shows today only. Future days need a frozen-model backtest at leads 1 to 4 first (research workflow). 11 Dec: the backtest passed for rivers from October to December (#902), and the next four days show there (#906; DESIGN, "The water temperature on the next four days"). Summer, lakes and January to April keep today only. The night gap: after midnight the last estimate shows with its own day (DESIGN, "The water temperature after midnight", 11 Dec) |
| 6 | **The days-near tile in Plan and on an area page** | Planners, area browsers | Plan answers when as well as where, with its distance and kind of water | Same as 1 | S | **Built** (DESIGN, "The days near a town, on Plan and an area", 11 Dec). Plan's better-day line went |
| 7 | **A cold-water line beside the water temperature**, from RNLI guidance, cited | Winter dippers, beginners | Goes in knowing what 6 °C does in the first minute | The estimate; the guidance is RNLI's | S | New. "cold water" appears only in caveats (`findwindow.js`, `record.js`). Public safety wording: Ethan signs it off |
| 8 | **Tide times for all five days** | Sea swimmers planning ahead | Plans Sunday's swim on the site | The same model at the gauges | S code, plus a check | **Built** for five days after the check passed at every lead (TIDE-TIMES, "Days 3 to 5", 11 Dec; DESIGN, "Tide times at the nearest gauge, five days") |
| 9 | **A river stretch over the days**: the places on one river from the top down, a row each, a column a day | Paddlers (Thames, Wye, Wharfe) | Sees whether the whole trip is low risk, not one put-in | `downstream` lists; the area page's river order | S to M | **Built** on a river place's page (DESIGN, "A river from the top down", 11 Dec), where the route data links 3 or more places. Unlinked places (Burnsall, four on the Thames) are named, not ordered |
| 10 | **Wind and waves at beaches** | Sea swimmers, paddleboarders | Stops checking a surf app first | None now. Open-Meteo is near its daily limit, so not from there; Copernicus waves were named as reachable (#848) | M to L | New. Blocked on a source that adds no Open-Meteo calls |
| 11 | **A place kept for offline use** | Lake District and Dales swimmers with no signal | Opens the page at the water | The service worker already keeps the shell and the last forecast | S to M | Built, then removed with `classic/` (DESIGN, "The foot, the menus and the pages, cut", 8 Dec). Bringing it back reverses that |
| 12 | **A calendar file from a place's page** | Anyone planning a day | Puts the day in a calendar with the link | `spotdate.js` makes the file already | S | **Built 11 Dec 2026**: "Add to calendar" after the share actions, the outing's own file for the day shown, with no level (DESIGN, "Add to calendar on a place's page") |
| 13 | **"Changed since yesterday" on every place's page** | Regulars who do not save | Sees "was moderate, now low" on the page | `since.js` keeps what was shown | S | Built for saved places (Saved page). **Waiting on Ethan (11 Dec 2026)**: notes for visited places that are not saved are new storage, and privacy.html says the note is kept "for each saved spot"; the wording needed is in DESIGN, "Add to calendar on a place's page" |
| 14 | **A weekly note for the places near a postcode** | People who never save a place | Gets Thursday's weekend answer without opening the site | The alerts Worker's weekly note | M | Built for saved places. Needs a Worker deploy, which is Ethan's |
| 15 | **Step-free and easy entry, as a filter** | Disabled swimmers, families with young children | Finds a place they can get into | Guide topics `entry`, `path` at some places; no field for step-free | M (the data) | New. `arrive.js` (a prototype) mentions step-free; there is no filter |

## Looked at and left

- **"Within 30 minutes" in drive time.** No routing data; straight-line miles are what every list already says. A drive
  time from a straight line would be a guess.
- **One go/no-go call that joins sewage risk, wind and cold.** It would read as a safety verdict, which the site never
  gives (AGENTS.md: a forecast, not a water test; nothing called safe). The days-near tile puts the weather beside the
  level instead, as two things.
- **Meeting points for groups.** An outing already carries where to meet (parking or the way in), fixed choices only
  (`outing.js`, Swim Together decision 1).
