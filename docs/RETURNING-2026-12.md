# Coming back to a saved place (21 December 2026)

What a swimmer gets for saving a place, on the redesign (`html.nx`). The code is `src/dipcast/site/preview/returning.js`
and `returning.css`. The rules are tested in `tests/site_returning.test.cjs`. Nothing here is live, and nothing here
sends a notification until a visitor asks for one.

## The journey as it was

Read in the code and pressed in headless Chrome on the smoke fixture (5 November 2026, three places).

| Step | What was there | What was wrong |
|---|---|---|
| First visit | Search, areas, map | Nothing said why to save a place |
| Save | A Save button on the place, on the lists and on the map | A press before the forecast file had loaded was lost without a word (below). After a save, only the button changed |
| Return | The redesign's Home listed the saved places under the search | The comparison with the last look was one "Changed" line. The older briefing did more, but the redesign's Home does not draw it |
| Weekend | A five-day strip for each place | No view of the swimmer's own days across their places |
| Preferences | "Days that suit you", one place at a time, for notifications, switched off | Nothing to use without notifications |
| A date | An outing on Plan could be watched; a raised place offered an alert for its next low day | Nothing on a place's page for a day of the swimmer's choice |
| Alerts | On Saved | Turning them on meant leaving the place |

**The lost Save.** Built pages show the Save button at once, but `app.js` answered no press until `spots-lite.json` had been
read (`if (!DATA ...) return`). With that file held back three seconds, a press saved nothing and counted nothing. The
same line is on `main`. `returning.js` now keeps the press, shows "Saving…", and saves when the file arrives.
How often this happened to real visitors is not known.

## What was built

1. **First save.** Home and an unsaved place's page say what saving does. After a save, the page says what happens next.
   It also says when the browser is not keeping data, or when the page is open inside an app such as Facebook, whose
   browser keeps its places apart.
2. **What has changed**, on Home. Each saved place against this browser's last look, with the time of that look. If nothing
   has moved since then, it compares with the last look on an earlier day. A missing forecast is called missing.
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
![Home with three places saved, on a phone](returning/3-several-saved-phone.webp)
![A place just saved and a Saturday watched, on a phone](returning/4-saved-and-watching-phone.webp)
![Home with three places saved, on a wide screen](returning/5-several-saved-desktop.webp)

The pictures use the test fixture, with one level changed by hand so that there is a change to show.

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
apart, by design. The page works it out from the notes it already keeps for "What has changed"; nothing is stored for counting.

## Not done, or not known

- Not checked in Safari, with a screen reader, or on a real phone with a real notification.
- Places saved in one browser do not follow a swimmer to another.
- Many places have no water temperature for the days ahead, so a water preference often reads "Cannot say".
- On a raised place, `mountClear`'s alert for the next low day and "Watch this swim" both offer an alert for a date. They
  share one list, so they cannot disagree, but one should go.
