# Coming back to a saved place (21 December 2026, Home reworked 22 December)

What a swimmer gets for saving a place, on the redesign (`html.nx`). The code is `src/dipcast/site/preview/returning.js`
and `returning.css`. The rules are tested in `tests/site_returning.test.cjs`. Nothing here is live, and nothing here
sends a notification until a visitor asks for one.

## The journey as it was

Read in the code and pressed in headless Chrome on the smoke fixture (5 November 2026, three places).

| Step | What was there | What was wrong |
|---|---|---|
| First visit | Search, areas, map | Nothing said why to save a place |
| Save | A Save button on the place, on the lists and on the map | A press before the forecast file had loaded was lost without a word (below). After a save, only the button changed |
| Return | The redesign's Home listed the saved places | The comparison with the last look was one "Changed" line. The older briefing did more, but the redesign's Home does not draw it |
| Weekend | A five-day strip for each place | No view of the swimmer's own days across their places |
| Preferences | "Days that suit you", one place at a time, for notifications, switched off | Nothing to use without notifications |
| A date | An outing on Plan could be watched; a raised place offered an alert for its next low day | Nothing on a place's page for a day of the swimmer's choice |
| Alerts | On Saved | Turning them on meant leaving the place |

**The lost Save.** Built pages show the Save button at once, but `app.js` answered no press until `spots-lite.json` had been
read (`if (!DATA ...) return`). With that file held back three seconds, a press saved nothing and counted nothing. The
same line was on `main`, and was fixed there first (#1102, `pressEarly` in `app.js`). The "Save this place" button here uses that fix.
How often this happened to real visitors is not known.

## What was built

1. **First save.** Home and an unsaved place's page say what saving does. After a save, the page says what happens next.
   It also says when the browser is not keeping data, or when the page is open inside an app such as Facebook, whose
   browser keeps its places apart.
2. **What has changed**, on Home. Each saved place against this browser's last look, with the time of that look. If nothing
   has moved since then, it compares with the last look on an earlier day, and says "since yesterday at 22:17" without "you
   looked", because Saved gives the time of the last look itself. A missing forecast is called missing.
   No reason is given for a change.
3. **Your weekend**, on Home and Saved. Saved places down the side, the swimmer's days across, up to six places and three
   days. Official advice has its own row.
4. **What suits you.** Days, highest pollution risk, water, air, wind. A day matches only when every chosen thing is known
   and met. A place under official advice against swimming is never compared. No place is ranked.
5. **Watch this swim**, on a place's page. One place on one day, up to ten. The page and Home say what has changed since the
   watch began.
6. **Notifications for a watched day.** Off until asked for. The page says what is sent, and what else comes on, before the
   browser asks its own question.

![Home, first visit, on a phone](returning/1-new-visitor-phone.webp)
![What Home says under three saved places, on a phone](returning/3-several-saved-phone.webp)
![A place just saved and a Saturday watched, on a phone](returning/4-saved-and-watching-phone.webp)
![The same on a wide screen](returning/5-several-saved-desktop.webp)

The first picture uses the forecast of 21 December 2026. The others use the test fixture, with one level changed by hand so
that there is a change to show.

## Home for someone with places saved (22 December 2026)

Written on top of the smaller Waterline scale (`claude/waterline-polish`). It replaces items 2 and 3 above on Home, and 3 on Saved.

| Part | What it says | Where it comes from |
|---|---|---|
| Greeting and briefing | "Good morning", today's levels counted, whether anything has changed and since when, the forecast's issue time | `dayTabs`, `official`, `sinceFor`, `issuedWords` |
| Since you looked | Up to three places, two lines each, the rest folded | the notes this browser keeps |
| Your next swim | Each watched swim: how far off, its level, that day's weather, what has moved since the watch began, "Notify me" | `outingwatch.js`, `spotdate.js` |
| Your weekend | A sentence on each swimming day, then a table: the places on one day, with risk, water, air, wind and rain in columns. Five days to pick from; it opens on the first swimming day | `dayTabs`, `waterTemp`, the day's weather |
| Home Screen | One folded line | `keep.js` |

By the number of places saved:

- **None.** "Where do you swim?" as before, then three things a save gives. Nothing else changes for a first visitor. Someone who
  watches a swim but has saved nothing is greeted with that swim: its place, day and level.
- **One.** The table has the five days as its rows. On a wide screen the three nearest other places stand beside it, each with
  its distance, because most photos are 640 px wide and one across the page is blurred.
- **Two to five.** Only their own places in the photos. Until now a wide screen filled up with others, unmarked.
- **More.** Five photos, six rows in the table, then "Show all".

Rules added:

- **No name.** The greeting has none, because the site asks for none. The hour is the device's.
- **Order of changes.** The notice, a level that rose, a level that fell or was lost, the overflows reported
  spilling, the weather, then the other readings. Places are ordered by
  their first line. This orders the news. It does not rank places: the table keeps the order they were saved in.
- **Official advice against swimming** is counted first in the briefing, as advice, and never at a level.
- **A dash** is a figure nobody has, and a screen reader hears "Not known". Water is an estimate unless it says measured.
- **The next swimming day** not yet forecast is given its day of arrival ("Sunday enters the forecast tomorrow").
- **Notifications** on Home use the same words and the same two presses as on a place's page. Where they cannot work, Home is silent.
- **The Home Screen line** appears only once this browser has shown a saved place on an earlier day. "Not now" ends it for good.

- **Weather changes** are compared for today, the swimmer's own days and a watched day, and said only when the forecast has moved
  by 15 km/h of wind, 4 °C of air or 10 mm of rain over two days. These amounts are a judgement about what would change someone's
  plan. No test set them. A watched swim that keeps its own weather is left to say its own changes.
- **A gauge's water temperature** is said once, when the last look had only an estimate or nothing, with where and when it was
  measured. After that the existing rule applies: a change of 1 °C or more.
- **"Nothing notable has changed"**, not "nothing has changed", because smaller movements are left out.

The notes this browser keeps now also hold each forecast day's air, wind and rain, and the measured water temperature. The privacy
notice says so. A note kept before this change has neither, and is not compared on them. Nothing new is sent or counted. Checked in headless Chrome at 320, 390 and 1,440 px on the live forecast of
22 December 2026 with 0, 1, 2, 3, 7 and 10 places. The changes in the pictures were made by moving this browser's own notes
back a day and editing a few levels, so they show the layout and are not real events.

## What it reuses

- Levels, notes of a past look and their comparison: `model.js` (`dayTabs`, `briefNote`, `briefSince`).
- A watched day's comparison: `outingwatch.js`.
- Notifications: the alert service's alerts for a date (`spotdate.js`), already live. No Worker changes.
- Lists: `app.js` and `lists.js`. No key was renamed.

New keys in local storage: `dipcast.watch` (place, day, what it showed, when) and `dipcast.prefs`. The privacy notice
says so. Neither is sent anywhere.

**For other scripts:** `window.PVReturn.save(id)` saves a place, counts it and draws the page again. It returns
`{ ok, added }`: `ok` is false when the browser kept nothing, `added` is false when the place was already saved.

## Counting it

Checked in headless Chrome with the counter's address replaced by a test one. These send one event each, with the right
name: `spot`, `day`, `save`, `plan`, `alerts`, `dayalert`, `logswim`, `search`, `mapday`. `lowalert` was not pressed.
`feed` has no control in the redesign.

What the counts miss: visitors who turned counting off or send Global Privacy Control or Do Not Track, blocked requests,
and the lost Save above. Lists added from a shared link are not counted as saves.

Three new names, sent once `COUNT_RETURNING` is true. The Worker must be deployed first, because it refuses a name it does not know
(`actions/README.md`, "Coming back"):

| Name | Sent when | Not sent |
|---|---|---|
| `savedback` | A saved place that this browser showed on an earlier day is shown again. At most once a day for each browser | which place, how long since |
| `watch` | "Watch this swim" is pressed | the place, the day |
| `prefs` | "Keep these" is pressed | the choices |

`savedback` counts browsers that came back on a day. It does not count people. Someone who returns on three days of a week adds
three, and someone who uses a phone and a laptop on one day adds two. So for a week, the number of different browsers that came
back is at least the busiest day's count and at most the sum of the days. The counter keeps nothing that could tell two visitors
apart, by design. For forecast places the page works it out from the notes it already keeps for "What has changed".

**Saved beaches and test traffic (29 December 2026).** Until this date neither Save button for a bathing water (the one on
its page, the one on the map's card) sent anything, and a browser that saved only beaches was never counted as coming back.
Both now send `save` with the water's id (no forecast place has a water page's Save button, so the id tells a beach from a
spot; the Worker is unchanged). A saved beach has no note of a past look, so `preview/savedback.js` keeps the day each was
last shown (`swimsignal.waters.seen`) and the day a return was last counted (`dipcast.savedback`), which spots and beaches
share. A beach saved before this date is counted from its second day of being shown after it. Figures before this date
leave beaches out, so do not compare `save` or `savedback` across it as like with like.

Browsers driven by a test or a script (`navigator.webdriver`, headless Chrome) are no longer counted, in actions or page
views. A person testing in an ordinary browser still is, until they turn counting off there: the button under "Saved spots,
offline use and your data", or opening any page once with `?count=off` on its address. Earlier figures cannot be cleaned:
the counter keeps nothing that says who did what.

## Not done, or not known

- Not checked in Safari, with a screen reader, or on a real phone with a real notification.
- Places saved in one browser do not follow a swimmer to another.
- Many places have no water temperature for the days ahead, so a water preference often reads "Cannot say".

## What came and went (December 2026)

Home compared two moments: the last look and now. A spill that began and ended between them was in neither. The build
now writes `data/since-visit.json` (`src/dipcast/since_visit.py`): each stopped spill of the last 14 days at overflows
counted (weight 0.1 or more) upstream of a listed place. It is one file for everyone, so asking for it does not say
which places are saved. It is made from the poll history the build already holds.

- A line appears where an overflow's spills since the look add up to 60 minutes or more. The hour is a judgement.
- It gives a count and, where the feed gave the end, when the last one stopped.
- Where a company's feed went unread for 12 hours or more, or the look is older than the file, Home says "No change
  seen" and that reports are missing, not "Nothing notable has changed".
- Without the file (offline, or the build could not write it) Home says what it said before.
