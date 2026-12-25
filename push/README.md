# SwimSignal push alerts

This is a Cloudflare Worker that sends Web Push notifications for SwimSignal. A visitor turns on alerts on the Saved page, and their browser registers with the Worker along with the ids of their saved spots. Every 2 minutes the Worker reads the site's `data/alerts.json` and either revalidates a pending batch or identifies newly high spots. When a saved spot has just become high, or gone from high to very high (the only rise a water rated poor can have, since its level is never below high), it queues one notification for each visitor who saved it, and at most one for each spot in 20 hours: the site is rebuilt several times a day, and a spot near the line can cross it more than once. Once turned on, official advice newly shown at a saved spot queues one too, whatever the spot's level ([Official advice at a saved spot](#official-advice-at-a-saved-spot)). Visitors who ask also get a weekly note on Thursday evenings with the lowest-risk days ahead ([The weekly note](#the-weekly-note)). It has no npm dependencies. The encryption (RFC 8291) and sender signature (RFC 8292) use the Web Crypto API built into Workers. The same Worker can send these alerts by email too; that part is off until it is set up ([Email alerts](#email-alerts)). It also asks GitHub to build the site every 30 minutes, once a token is set ([Starting the site's build](#starting-the-sites-build)).

## What it stores

One Workers KV entry per browser, holding:

- the push subscription: the push service endpoint URL, its expiry time if the browser gave one, and the two public keys the browser supplied (`p256dh` and `auth`);
- the list of saved spot ids;
- `weekly: true`, only if the visitor asked for the weekly note ([The weekly note](#the-weekly-note));
- `dates`, only if the visitor asked on the organisers' page about a date: up to 10 pairs of a spot id and a date, each forgotten after its date ([Alerts for a date](#alerts-for-a-date));
- `clears`, only if the visitor asked on a spot's page to hear when it is back to low risk ([Back to low risk](#back-to-low-risk));
- `suits`, only if the visitor set days that suit them on a saved place's page: the choices, the day the place was last told about and the days named ([Days that suit you](#days-that-suit-you));
- `watch`, only if the visitor turned on Watch my swims: the choices and, if they picked a wave height, their saved beaches ([Watch my swims](#watch-my-swims));
- `weekend`, only if the visitor turned on Your weekend on the water: their limits for the risk level, wind, gusts, rain and air temperature ([Your weekend on the water](#your-weekend-on-the-water));
- the time of the last change.

No personal names, email addresses or IP addresses. (Email alerts, below, keep an address once its owner confirms it.) Cloudflare sees each request's IP address, as any host does, but the Worker does not store it. A second entry, `state`, holds the rank of every spot at the last run, and each spot's level on each of the forecast's five days, so the next run can tell what has changed. While alerts are pending, `queue` holds subscription key hashes, the affected spots' public forecast details, the comparison state needed to recover an interrupted run, and bounded retry counters/times. `weekq` holds the weekly note's Thursday date and the key hashes still to send to. From Friday to Sunday, `weekend` holds the same for Your weekend on the water, and `weekendtold` holds, for each key hash, the limits and the places and hours named. Both expire when the Sunday ends.

The endpoint and keys are enough to send that browser a notification, so treat the KV contents as private. Logs name a subscription by part of its hash, never by endpoint.

## Free-tier limits that matter

- Workers: 100,000 requests a day. Each subscribe, unsubscribe or CORS preflight is one request.
- Sign-up limits (`src/limit.js`): `/subscribe` takes 60 requests a day from one connection and 300 from everyone together, counted in the reviews service's D1 database (`hits` table). Past that it answers 429. `/unsubscribe` is never limited. Many addresses together can still use up the 300.
- KV (Cloudflare's KV limits page, read 29 Sep 2026): 100,000 reads and 1,000 writes a day, and 1,000 operations in one run. Each subscribe or change of saved spots is one write, so about 1,000 subscribes or changes a day. Finding affected subscribers lists metadata; subscriptions too large for metadata also need individual reads. Sending a batch reads its subscription records. Include queue/state writes and retries in the daily budget.
- Cron triggers: free.

## How many alerts go out, and how fast

Cloudflare's limits page (read 29 Sep 2026) gives the free plan 50 outgoing requests and 10 ms of CPU time per run, cron runs included, and 6 open connections at a time. Encrypting one notification took 0.28 ms of CPU in Node on a Mac, and signing once per push service 0.19 ms. So a run sends at most 15 (`SENDS_PER_RUN`) and keeps the rest in a queue for the next runs, 2 minutes apart: an ideal ceiling of about 450 attempts an hour before retries or runtime overhead. Every batch rechecks `alerts.json`, so an alert that waits in the queue still goes out in the latest forecast's words, or not at all if its spot is no longer high.

On the Workers Paid plan (about $5 a month) the limits are higher: set `SENDS_PER_RUN` in `wrangler.toml` to send more per run. `npx wrangler tail` shows each run's count, and a run cut short by a limit.

Finding who to alert needs no reads of the records: each subscription's spots are also kept in its key's metadata (up to 1,024 bytes, about 40 spot ids), so a run lists keys and reads only the records it sends to. KV can take up to a minute to show a write in every location, so a batch can occasionally go out twice; the second copy replaces the first on the device without a sound, because both carry the same tag.

### Queue recovery and changed saved spots

The complete queue is saved before advancing the comparison state. The first batch is sent on the next scheduled run, normally about two minutes later. This avoids writing the same KV key twice in rapid succession: [KV permits one write per second to a key](https://developers.cloudflare.com/kv/platform/limits/). If the state write fails after the queue was stored, a later run restores that checkpoint before sending. An interrupted batch retains its unsent recipients, although already-sent notifications can repeat if its checkpoint fails.

Before sending each queued notification, the Worker rereads the subscription and limits the notification to spots still saved in that record. A combined alert becomes a single-spot alert if only one affected spot remains. Removing all affected spots or deleting the subscription skips that notification. Updates are subject to [KV's eventual consistency](https://developers.cloudflare.com/kv/concepts/how-kv-works/): this is not an immediate-revocation or exactly-once guarantee, and these recovery steps do not serialize overlapping cron runs.

### Retries and expiry

Network errors, timeouts, HTTP 408/429/5xx and temporary subscription-read failures are retried, at most four attempts total. Delays start at two minutes, then four and eight; a later `Retry-After` (seconds or HTTP date) is respected, up to an hour; a longer one gives that alert up, since nothing new is looked for while the queue holds anything. Pending retries go behind unattempted recipients. HTTP 404/410 removes the subscription. Other failures are logged with the push service's reason (a VAPID key mismatch, say) and the endpoint cut out of it. Requests time out after 15 seconds.

Each batch rechecks the latest forecast and uses its current wording. Spots that disappeared or are no longer high are skipped. Failed forecast refreshes leave the queue intact and send nothing. Invalid, future-dated and regressed issue times are refused. A forecast expires after eight hours or at the next UK midnight, whichever is sooner: its wording says "today" and "tomorrow". An expired forecast pauses the queue rather than ending it, and the next fresh one decides which alerts still go out. So a spot that turns high in a late-evening build reaches everyone who saved it: those not reached by midnight get the next build's wording, if the spot is still high.

Push TTL is the forecast's remaining lifetime. Messages include an issue time and expiry; the device shows the UK issue time, or a neutral check-latest notice if delivery was delayed past expiry. It does not silently discard the push, because user-visible subscriptions require a visible result. Already-visible notifications cannot be withdrawn by this implementation. [Web Push TTL](https://www.rfc-editor.org/rfc/rfc8030#section-5.2), [visible push subscriptions](https://developer.mozilla.org/en-US/docs/Web/API/PushManager/subscribe).

Newly rising spots are looked for once the current queue has drained. KV still does not serialize overlapping cron invocations, so duplicate processing remains possible. Real-device push delivery and runtime-limit tests remain necessary before promising dependable paid alerts. Follow [the iPhone test guide](DEVICE_TEST.md); no physical-device test has been claimed yet.

## The weekly note

A notification on Thursday evenings, for those who ask: at each saved spot, the lowest level of the four days after today and the days that have it. It is off unless the visitor ticks the box that appears under "Turn off alerts" on the Saved page once alerts are on. The page then sends `weekly: true` with the saved spots, and the record keeps it, with `w: 1` in its key's metadata. The code is `src/weekly.js`.

### What it says

The title is "Lowest pollution risk this week", the Saved page's own words. Then one line a spot, the lowest level first, at most five, then "And N more on your Saved page.":

```
Nidd at the Lido, Knaresborough: low risk every day from tomorrow to Monday.
Wharfe at Burley: tomorrow and Sunday, moderate risk.
Wharfe at Cromwheel, Ilkley: at least high risk every day.
```

The device adds the forecast's issue time, as it does for an alert. Tapping opens the spot, or the Saved page when there are several. The words are made in the build: `scripts/alerts.js` gives each spot in `alerts.json` a `best` (`date`, `level`, `words`) with levels.js's day words and level words, so the note says what the page says. A water rated poor says "at least high risk every day". A spot whose level is the same every day (no monitored overflow upstream, an isolated lake) has no `best`, so no line; a browser with no line to send gets no note.

When no day is low, the note gives the lowest level in the same form, "Friday, high risk", rather than sending nothing. A note that came only in good weeks would be silent in bad ones, and that silence would look the same as a note that failed to arrive. The level always carries "risk", so a high day cannot read as a good one.

### When

The 2-minute cron does it; there is no new trigger. From 18:00 UK time on a Thursday, the first run in which the alerts have nothing to send or queue lists the subscriptions and queues those with `w: 1` in `weekq`. Each later such run sends `SENDS_PER_RUN` notes, each made from that run's `alerts.json`, as an alert is. Alerts come first: a run that sends or queues an alert sends no note. A forecast that expires before midnight pauses the notes until a newer build arrives. At midnight UK time the window closes: notes not sent by then are dropped, and the next Thursday's first run logs how many. Outside the window the cron reads nothing for the note.

### Free-plan budget

From Cloudflare's Workers limits page (updated 5 Sep 2026) and its KV limits and pricing pages (updated 21 Apr 2026), all read 4 Oct 2026. N is the number of browsers that asked.

| Free-plan limit | One run that sends notes | One Thursday |
|---|---|---|
| 50 outgoing requests a run | 1 for `alerts.json` + up to 15 notes + up to 10 emails = 26 | |
| 1,000 KV operations a run | 3 reads (`queue`, `state`, `weekq`) + 15 record reads + 1 write + up to 15 deletes = 34 | |
| 10 ms CPU a run | 15 encryptions, about 4.2 ms, plus 0.19 ms per push service: the same as an alert batch, and never in the same run as one | |
| 1,000 KV writes a day | 1 | 1 to queue + 1 for each sending run = 1 + N ÷ 15, rounded up; at most 180 |
| 100,000 KV reads a day | 18 | 1 for each run in the window (180) + N |
| 1,000 KV lists a day | | 1 for each 1,000 subscriptions, once |
| 1,000 KV deletes a day | up to 15 | 1 for each 404 or 410 |

The window is 6 hours, so 180 runs: one queues and up to 179 send, at most 179 × 15 = 2,685 notes. For N = 100 that is 7 sending runs (14 minutes) and 8 writes; for N = 1,000, 67 runs (2 hours 14 minutes) and 68 writes. Past about 2,685 the rest are dropped at midnight; on the Workers Paid plan, raise `SENDS_PER_RUN`. Each run that sends or queues an alert on a Thursday evening is one run fewer for the note.

### Not by email

The note is push only. Email alerts are off for now, and their free allowance is 100 emails a day, 80 of them for alerts: a weekly email to every address would use it on Thursdays, when an alert for a spot turning high may need it. Their sign-up also asks consent for alerts when a spot turns high, so a weekly email would need its own box and words in the confirmation. Both are open questions for the operator.

### Deploying it

Merge first, then deploy from an up-to-date main within about 3 minutes: `git switch main && git pull`, then `npx wrangler deploy` from `push/`. The box appears only when the site build after the merge goes live (the build jobs on 3 Oct 2026 took 196 to 333 seconds), so a Worker deployed by then loses no ticks. The new Worker takes both the old page and the new one (no `weekly` means off). The old Worker ignores `weekly`: a box ticked while it still runs shows ticked on the page while the Worker holds it off, until the page next sends the list (when the saved spots change, or after a week).

The most likely mistake is deploying from a checkout that does not have the merge yet. It happens because the local main stays behind GitHub until it is pulled, and wrangler deploys whatever is on disk: the old Worker, with no error. Before deploying, `ls src/weekly.js` (from `push/`) should list the file.

On a Thursday after 18:00 UK time, `npx wrangler tail` shows `weekly: 2026-10-08: N weekly notes to send`, and two minutes later `weekly: sent N, removed 0, failed 0; 0 still queued`.

## Official advice at a saved spot

"Official advice appeared at a spot I saved, and I heard nothing." Until 8 Nov 2026 a saved-spot alert went out only when a spot rose to high or very high. A spot at low risk could gain an advice-against-bathing notice (`official` in `alerts.json`) and no alert went out; only [alerts for a date](#alerts-for-a-date) carried the news. Now a notice that is newly shown at a saved spot sends one alert to each browser that saved it. It is off until the build turns it on ([Deploying it](#deploying-it-1)).

### What it says

The same as a high-risk alert for that spot, with "New official notice" as its marker: the spot's name, then the headline, then what to do, which is the notice itself while it shows (`scripts/alerts.js`).

```
Frensham Great Pond
New official notice · Low risk for the next five days. Official: EA advice against bathing (harmful algae) · since 19 Jun · checked 26 Oct. Follow it first; the level is SwimSignal's sewage forecast only.
```

Its tag carries a short mark of the notice (`dipspot-<id>-n<8 hex>`), so it never silently replaces an earlier high-risk alert for the spot (the service worker sets no `renotify`). Several spots in one alert: "New official advice at 2 of your saved spots", or "3 of your saved spots: high risk or new official advice" when some also rose. Tapping opens the spot, or the Saved page for several.

### How it decides

Once a build, beside the rises, from the notices `state` already keeps for alerts for a date (`notices`, compared without the check, `noticeKey` in `src/shared.js`, so a re-check is not news). A spot's notice is news when it is not empty and differs from the last build's: one appeared, or it changed to another (`newAdvice` in `src/index.js`).

- **At most once a day for each spot.** `state.advised` keeps when each spot was last alerted for advice, and a spot is not alerted again for 20 hours, the same rule as rises. It is separate from the rises' 20 hours, so a rise in the morning does not hide a notice in the afternoon.
- **A spot that rises with a new notice gets one alert, the rise.** It already leads with the notice's marker and gives the notice as what to do, and counts as told for the notice too.
- **No alert when a notice lifts.** Saved-spot alerts are warnings: a spot falling back from high sends none either. "No longer shown" would read as an all-clear, and neither SwimSignal's level nor a lifted notice is one. The spot's page shows the change, and alerts for a date still tell of a lift on an asked-for day.
- **Checked again when sent.** A queued advice alert goes out only if the spot still shows that notice in the latest `alerts.json` (or is now high). A notice lifted before sending sends nothing.
- **Off until the build says so.** The Worker sends these only while `alerts.json` has `"advice_alerts": true`, which `scripts/alerts.js` writes only when `spots.json` has `push.advice`, set by the repository variable `DIPCAST_PUSH_ADVICE`. The same build changes the Alerts tile and the privacy notice to say these alerts exist. So the words and the sending switch on together, and deleting the variable switches both off with no redeploy.

A notice already showing when it is turned on is not news: it was in the last build. A `state` from before notices compares none.

### Free-plan budget

No new KV keys, lists or writes beyond those a rise already uses: the decision lives in `state`, written once a build already, and the alerts go through the same queue, `SENDS_PER_RUN` a run. A build with a new notice lists the subscriptions once, as a build with a rise does. `state` grows by one timestamp for each spot alerted in the last 20 hours.

### Not by email

Email alerts are off for now, and their sign-up asks consent for alerts when a spot turns high. Advice alerts are push only, and the tile says so when email is on.

### Deploying it

Deploy the Worker first, then set the variable. The new Worker does nothing new until a build says `"advice_alerts": true`, so deploying it first is safe.

1. Merge the pull request. Then, in a terminal: `git switch main && git pull`.
2. `cd push`, then `grep -c newAdvice src/index.js`. It prints a number above 0. If it prints 0, the pull did not bring the merge: stop and pull again.
3. `npx wrangler deploy`. It prints the Worker's address, as in [Setup](#setup) step 6.
4. In GitHub: Settings, Secrets and variables, Actions, Variables, New repository variable. Name `DIPCAST_PUSH_ADVICE`, value `1`. (`site.yml` passes it to the build.)
5. Wait for the next site build (every 30 minutes).

How you will know it worked:

- `curl -s https://swimsignal.co.uk/data/alerts.json | python3 -c "import json,sys; print(json.load(sys.stdin).get('advice_alerts'))"` prints `True`.
- The Saved page's Alerts tile says "Another when official advice is newly shown at one of them, also at most once a day for each." The privacy notice's Alerts section says "or when official advice is newly shown at one of them".
- When a notice next appears at a saved spot, `npx wrangler tail` shows `cron: ...: 0 spots rose to high, 1 with new official advice, N alerts to send`, and two minutes later `cron: sent N, ...`.

The most likely mistake is setting the variable before step 3. It happens because the variable takes effect at the next build, which can come before you have deployed. The old Worker ignores `advice_alerts`, so the tile and the privacy notice would promise alerts that are not sent. Nothing errors, so nothing tells you. If it happens, deploy at once, or delete the variable until you can.

To turn it off, delete the variable: the next build removes the words and the flag, and the Worker stops sending them.

## Alerts for a date

"Tell me when 12 June enters the forecast, and again if its level or an official notice changes." An event organiser picks a spot and a day on the organisers' page. A browser that already has alerts on can then ask for a notification when that day first enters the forecast, four days before it, and one more each time that day's level changes or official advice at the spot appears, lifts or changes. It may ask about up to 10 pairs of a spot and a date. Each pair is forgotten once its date has passed. The code is `src/dates.js`; the page's side is in `src/dipcast/site/organisers.js`.

### What it says

The title is the spot and the day; the body is that day's headline and what to do, in the page's words (`scripts/alerts.js` writes them from levels.js). The device adds the issue time, as it does for an alert.

```
Wharfe at Cromwheel, Ilkley · Saturday 12 June
Moderate risk: sewage spills. Take more care: young children, older people and anyone with a
weakened immune system may want a lower day or spot. This is the first forecast for this day, and it can change.
```

A change says what it was: `High risk: sewage spills. Was moderate risk. Better to choose a lower day or spot. …`. Several pairs with news in one build make one notification, a line each. Tapping opens the spot's page on that day (`spot/<id>/#day=<date>`), for an outing and an event alike; several pairs in one notification open the first one's. A spot with nothing upstream (or an isolated lake) has the same level every day, so it is told once, when the day enters the forecast, and again only if an official notice there changes.

An official notice (`official` in `alerts.json`: today the EA's advice against bathing at Frensham Great Pond) holds for the spot, not one day, so a notice that appears, lifts or changes is news on every asked-for day already in the forecast, whether or not the level moved. The line says which: `An official notice is new since the last forecast.`, `The official notice shown before is no longer shown.` or `The official notice has changed since the last forecast.` While a notice shows, the body starts with its marker and what to do is the notice, as for a level change: "Follow it first" only where `alerts.json` marks it `official_restricts` (its reviewer said it restricts swimming), else "Read the official notice first". Its tag carries a short mark of the notice, so it does not silently replace the earlier notification for the same level on the device.

### How it decides

Once a build, for everyone at once, as the high-risk alerts are. `alerts.json` now carries the forecast's five `dates`, and at each spot whose level changes from day to day each day's `[level, headline, action]` (the sentences as places in `words`, to keep the file small: 45 KB against 38 KB on 6 Oct 2026's data). `state` keeps each spot's level on each day, and each spot's official notice (`notices`). When a new build arrives and the queue is empty, a day whose level is new or different, or whose spot's notice appeared, lifted or changed, is news, and each browser that asked about that pair gets one notice in the alerts' own queue. Sending checks the latest `alerts.json` again, as an alert does: a pair no longer asked for, or a day back at the level and notice it had, sends nothing.

A day with no level in one build (its rain forecast late) keeps its last level in `state`, so it is not "new" again in the next. A pair asked for while its day is already in the forecast hears only of changes after that: the page already shows the day.

A notice is compared without its check (`noticeKey` in `src/shared.js`): the daily "checked 26 Oct" moving on, or the check going stale ("not re-checked since"), is the same notice and not news. A `state` from before notices has no `notices`, so the first build after deploying compares none and only records them; notices are news from the build after.

### The API

`POST /subscribe` takes `dates: [{"spot": "<id>", "date": "yyyy-mm-dd"}]` beside or instead of `spots`. What a request leaves out is kept: the Saved page sends `spots` (and `weekly`) and never `dates`, so the dates stay; the organisers' page sends `dates` alone, so the saved spots and the weekly note stay. `dates: []` removes them all. A record with no spots and no dates is deleted, and `/unsubscribe` deletes everything. Refused with 400: a date before today in the UK, one more than 400 days ahead, more than 10 pairs, the same pair twice, a date that is not a real `yyyy-mm-dd`, or a spot id that is not letters, digits, `-` and `_`. Old pages and old records work as before: a record without `dates` is one that asked about none.

### Free-plan budget

From the same Cloudflare limits pages as [the weekly note](#free-plan-budget).

| Free-plan limit | What dates add |
|---|---|
| 50 outgoing requests a run | Nothing: notices go through the alerts' queue, `SENDS_PER_RUN` (15) a run |
| 10 ms CPU a run | Reading the larger `alerts.json`, every run: 0.08 ms in Node on a Mac, against 0.05 ms before. Comparing its days with `state`, in a run with a new build: 0.09 ms |
| 1,000 KV operations a run | 1 list per 1,000 subscriptions in a run with news, a read for each record whose spots and dates do not fit its metadata, and up to 40 for forgetting past dates (20 records) |
| 1,000 KV writes a day | No write for telling anyone: the decision lives in `state`, written once a build already, and the queue is written as for alerts. Asking or stopping is one write, as any change of saved spots. Forgetting a passed date is one write for that record, at most 20 a run |
| 100,000 KV reads a day | 1 more for each `/subscribe`, to keep what the request leaves out |
| 1,000 KV lists a day | 1 per 1,000 subscriptions for each build with news. The site builds every 30 minutes, so at most 48 a day per 1,000 |

### Not by email

Date alerts are push only. Email sign-up has its own confirmation, records and wording, and its free allowance is 100 emails a day. Adding dates would need a second sign-up path and its own consent words. That is left for when email alerts are on.

### Deploying it

Deploy the Worker first, then turn the page's button on. The button appears only when the build puts `"dates": true` in `spots.json`, which it does only when the repository variable `DIPCAST_PUSH_DATES` is `1`. So the button cannot appear before the Worker that takes dates is live.

1. Merge the pull request. Then, in a terminal: `git switch main && git pull`.
2. `cd push`, then `ls src/dates.js`. It lists the file. If it says "No such file", the pull did not bring the merge: stop and pull again.
3. `npx wrangler deploy`. It prints the Worker's address, as in [Setup](#setup) step 6.
4. In GitHub: Settings, Secrets and variables, Actions, Variables, New repository variable. Name `DIPCAST_PUSH_DATES`, value `1`. (`site.yml` already passes it to the build.)
5. Wait for the next site build (every 30 minutes), or run the workflow by hand.

How you will know it worked:

- `curl -s https://swimsignal.co.uk/data/spots.json | python3 -c "import json,sys; print(json.load(sys.stdin)['push'])"` prints a dictionary with `'dates': True`.
- On the organisers' page, in a browser with alerts on, pick a spot and a day more than five days ahead: "Alert me about this date" appears under the dates to plan for. Press it: the page says "Alerts are on for this date."
- When that day enters the forecast, `npx wrangler tail` shows `cron: ...: 0 spots rose to high, 0 alerts to send, 1 date notices`, and two minutes later `cron: sent 1, removed 0, failed 0; 0 still queued`.

The most likely mistake is setting the variable before step 3. It happens because the variable takes effect at the next build, which can come before you have deployed, and an old Worker cannot read a request with dates alone. The page then says "Could not change alerts for this date: spots must be an array." Deploy, and the same button works.

With the variable set, the privacy notice's Alerts section also says that the record may hold up to 10 pairs of a spot and a date, what they are for, and that each is deleted after its date (`PUSH_DATES_SWAPS` in `scripts/build_site.py`).

To turn it off, delete the variable: the next build hides the button and those sentences. Pairs already asked for still get their notices until their dates pass, unless the Worker is rolled back too.

## Back to low risk

"It was very high today. Tell me when it is low again." A browser with alerts on can ask this from a raised spot's page (`src/clears.js`). It gets one message, the first time a build gives that spot the level low, and the request is then deleted.

Until 11 Nov 2026 the service sent warnings only: a spot falling back from high sent nothing, because "no longer high" would read as an all-clear. Ethan chose to offer this one message, asked for spot by spot. Saved-spot alerts are unchanged: saving a spot still sends nothing when it falls back.

### What it says

The spot's name with "back to low risk", then the page's headline and what to do, then the page's caveat.

```
River Dart, Dartington Pontoon: back to low risk
Low risk for the next five days. Usual care: cover cuts, try not to swallow water and wash your hands before eating. A forecast, not a water test: check the signs at the water before you swim.
```

The site's worker adds the issue time. Where an official notice that does not restrict swimming shows, its marker goes first. Several spots in one build are one message: "2 spots you asked about are back to low risk", their names, the caveat. The tag is `dipspot-<id>-low`, so it never silently replaces a high-risk alert for the spot.

### How it decides

Once a build, as every alert is. A request is answered when all of these hold:

- **The build turned it on.** `alerts.json` has `"clear_alerts": true`, which `scripts/alerts.js` writes only when `spots.json` has `push.clears`, set by the repository variable `DIPCAST_PUSH_CLEARS`. The same build shows the button and changes the Alerts tile and the privacy notice.
- **The spot's level is low.** `rank` is 0. That level takes right now, today and tomorrow (`levels.js`, `level`), so a spot low today and raised tomorrow is not back to low.
- **No notice restricting swimming shows there** (`official_restricts`). The request waits, and is answered if the level is still low once the notice has lifted.
- **The request has not lapsed.** It is kept for 14 days (`CLEAR_DAYS`), then forgotten unsent.

It is checked again when sent, against the latest `alerts.json`: a spot that rose again before sending gets no message, and its request waits for the next low. After a message is sent, the spots it answered leave the record. A record with nothing else left is deleted.

### The API

`POST /subscribe` takes `{"subscription": {...}, "clears": ["spot-id", ...]}`: the whole list each time, at most 10, none twice. `[]` stops them all. What the request leaves out (saved spots, the weekly note, dates) is kept. A spot already asked about keeps the day it lapses.

### What it stores

In the subscription's record, `clears: [{spot, until}]`, and in its key's metadata `c: ["<spot> <until>"]`. Nothing else, and nothing in `state`.

### Free-plan budget

While it is on, each new build lists the subscriptions once, as a build with a rise does. Unlike the other alerts it writes to a record after sending, to delete the request: one KV write for one message.

### Not by email

Email alerts are off, and their sign-up asks consent for alerts when a spot turns high. This is push only.

### Deploying it

Deploy the Worker first, then set the variable. An older Worker refuses a request with `clears` alone ("spots must be an array"), so the button must not show before the new Worker is live. The new Worker sends nothing new until a build says `"clear_alerts": true`.

1. Merge the pull request. Then, in a terminal: `git switch main && git pull`.
2. `cd push`, then `ls src/clears.js`. It prints the file's name. If it says "No such file", the pull did not bring the merge: stop and pull again.
3. `npx wrangler deploy`. It prints the Worker's address, as in [Setup](#setup) step 6.
4. In GitHub: Settings, Secrets and variables, Actions, Variables, New repository variable. Name `DIPCAST_PUSH_CLEARS`, value `1`. (`site.yml` passes it to the build.)
5. Wait for the next site build, or start one from the Actions tab.

How you will know it worked: open a spot at moderate risk or higher in a browser where alerts are on. Under the five days there is a button, "Tell me when it is back to low risk". `https://swimsignal.co.uk/data/alerts.json` contains `"clear_alerts":true`. The privacy notice's Alerts section has the sentence that begins "If you ask to hear when a spot is back to low risk".

The mistake to avoid: setting the variable before deploying the Worker. The button would show, and pressing it would say "Could not change this alert: spots must be an array".

To turn it off: delete the variable. The next build removes the button and stops the Worker sending. Requests already made lapse within 14 days.

## Days that suit you

"Tell me when a coming weekend morning here is low risk and the water is at least 10 °C." On a saved place's page, a browser with alerts on picks what suits it there, and gets a message when a coming day in the issued forecast matches (`src/suits.js`). Built 14 Dec 2026, off until Ethan deploys the Worker and sets `DIPCAST_PUSH_SUITS`.

### The choices

One set a place, at most 10 places. Each is from a fixed list, which the page offers and the Worker checks:

- **Spill risk:** `low` (low risk) or `moderate` (low or moderate risk). The day's level is the page's own for that day. Only places with a daily level count, and only the four risk levels: "No monitored overflow found upstream" never matches "low risk".
- **Water:** any, or at least 8, 10, 12, 14 or 16 °C. The figure is the one the page shows for that day: the river estimate for the days ahead (`water_temp_days`, given with its give-or-take, October to December at rivers). A day without a figure never matches a water choice, and the page offers the water choice only where there is one.
- **Days:** any, weekends (Saturday and Sunday) or weekdays (Monday to Friday). Bank holidays count as the weekday they fall on.
- **Time of day:** any, mornings (the forecast's sunrise at or before 07:30) or evenings (sunset at 18:00 or later). The times are Open-Meteo's, as the page shows them. So in midwinter no day matches "mornings" or "evenings": the choice is about daylight, and there is none before or after work then.

### When it fires

At every build while the alert is on, between 07:00 and 21:00 UK time (a build in the night tells no one; the first build after 07:00 does). For each place:

- the coming days that match: never today (a message about today could come after the morning or evening it names), never while official advice restricting swimming shows there;
- minus the days already named in a message;
- and nothing at all if the place had a message today (UK date). **At most one message a place a day.**

It is checked again when sent, against the latest `alerts.json`: a day that stopped matching is left out, and nothing is sent if none is left. After a message the record keeps the day it went (`last`) and the days it named (`told`). Changing a place's choices keeps `last`, so a change cannot bring a second message the same day, and clears `told`, so the new choices can name a day again.

### What it says

One place: its name and the days, each day's headline and figures, what to do for a single day, and the page's caveat. It opens the place's page on the first day named.

```
River Dart, Spitchwick: Saturday matches your alert
Saturday 19 December: Moderate risk: sewage spills. Water about 11 °C, give or take 3 °C. Sunrise 06:40. Take more care. A forecast, not a water test: check the signs at the water before you swim.
```

Where an official notice that does not restrict swimming shows, its marker goes first. Several places in one build are one message, "Days that match your alerts at 2 places", a line each, opening the Saved page. It never says "safe" or "clean" and never tells anyone to swim (a test checks). Tag `dipspot-<id>-suits-<first date>`.

### The API

`POST /subscribe` takes `{"subscription": {...}, "suits": [{"spot", "max", "min_c", "days", "time"}, ...]}`: the whole list each time, none twice. `[]` stops them all. What the request leaves out (saved spots, the weekly note, dates, back to low risk) is kept.

### What it stores

In the subscription's record, `suits: [{spot, max, min_c, days, time, last?, told?}]`, and in its key's metadata `m: ["<spot> <max> <min_c> <days> <time> <last or -> <told,... or ->"]`. Nothing in `state`. The browser keeps its own list in `dipcast.pushsuits`, to show which are on.

### What the build adds to alerts.json

Only with the switch on, so the file is byte for byte as before until then: `"suit_alerts": true`, and at each place with a daily level `light` (each day's `[sunrise, sunset]`) and, where the page has one for the days ahead, `water` (`{"pm": 3, "c": [null, 9, 9, 8, 9]}`; today's is always null). On the issue of 14 Dec 2026 20:06 UTC that took the file from 68,108 to 81,638 bytes. The Worker reads it every 2 minutes, so parsing it costs a little more CPU each run; the 10 ms limit was not measured with it.

### Free-plan budget

While it is on, every build between 07:00 and 21:00 lists the subscriptions once (one list call per 1,000 records). Each message sent writes its record once, as back to low risk does; the free plan allows 1,000 KV writes a day. Two items that would each write the same record (a "back to low risk" and a "days that suit you") go in separate runs, two minutes apart, because KV takes one write a second to a key.

### Not by email

Push only, like back to low risk.

### Deploying it (Ethan)

The order matters: Worker first, then the workflow line, then the variable. The live Worker (version 5ed30815, deployed 10 Nov 2026 from 9d3cfd6a) predates both this and back to low risk; deploying from main brings both, and back to low risk stays off until `DIPCAST_PUSH_CLEARS` is set. It also brings the `wrangler.toml` change of 6d6d1530 (`DISPATCH_FRESH_MIN = "150"`), which does nothing while `GITHUB_DISPATCH_TOKEN` is unset.

1. Merge the pull request. Then, in a terminal, in the main checkout: `git switch main && git pull`.
2. `cd push`, then `ls src/suits.js`. It prints `src/suits.js`. If it says "No such file", the pull did not bring the merge: stop and pull again.
3. `npm test`. The last lines say `fail 0`.
4. `npx wrangler deploy`. It prints the Worker's address and a new version id.
5. Add the variable to the build. In `.github/workflows/site.yml`, under `DIPCAST_PUSH_CLEARS: ${{ vars.DIPCAST_PUSH_CLEARS }}`, add these two lines with the same indent, then commit and push to main (your token can change workflow files; the sessions' cannot):

   ```
             # Days that suit you, set on a saved place's page (push/README.md): 1 once the Worker that takes the choices is deployed.
             DIPCAST_PUSH_SUITS: ${{ vars.DIPCAST_PUSH_SUITS }}
   ```
6. In GitHub: Settings, Secrets and variables, Actions, Variables, New repository variable. Name `DIPCAST_PUSH_SUITS`, value `1`.
7. Wait for the next site build, or start one from the Actions tab.

How you will know it worked:

- `https://swimsignal.co.uk/data/alerts.json` contains `"suit_alerts":true`, and a place's entry has `"light":[[`.
- On your phone, in the Home Screen app with alerts on, open a saved place with a daily level. Under its other alert there is "Tell me when a day here suits me". Pick "Low risk", "Any day", "Any time" and press "Turn on this alert". It says "Alert on: Low risk, any day."
- At the next build between 07:00 and 21:00 where a coming day there is low risk, a notification arrives: "<place>: <day> matches your alert". `npx wrangler tail swimsignal-push` while a build lands shows the cron line ending `, 1 days that suit`.
- The privacy notice's Alerts section has the sentence that begins "If you set, on a saved place's page, what suits you there", and its date line ends "alerts for days that suit you)".

The mistake to avoid: setting the variable before deploying the Worker, or before the `site.yml` line. Before the deploy, the button would show and pressing it would say "Could not change this alert: spots must be an array" (the old Worker does not know `suits`). Without the `site.yml` line the variable never reaches the build, so nothing changes and it looks as though the switch is broken.

To turn it off: delete the variable `DIPCAST_PUSH_SUITS`. The next build removes the choices from the page and drops `suit_alerts`, so the Worker sends none. Choices already stored stay in their records, unused, until the browser turns alerts off. To roll the Worker back as well: `npx wrangler rollback 5ed30815` from `push/` (or pick that version under Workers, swimsignal-push, Deployments, in the Cloudflare dashboard). Roll back only after deleting the variable: the old Worker refuses `suits`, so a page still offering the choices would show an error.

## Watch my swims

One message when something at a saved place changes enough to alter a plan (`src/watch.js`). A browser with alerts on ticks "Watch my swims" under Alerts on the Saved page. Off until Ethan deploys the Worker and sets `DIPCAST_PUSH_WATCH` in `switches.toml`.

### What it sends

For a browser that turned it on, it takes the place of the saved-spot alerts (a rise to high risk, new official advice), so nothing is told twice. It differs from them in two ways:

- **7 am to 9 pm only.** A change in the night is judged by the first run after 07:00 UK time, on the newest forecast. If it has gone by then, nothing is sent.
- **A step from high to very high is told too.** A water rated poor is never below high, so the saved-spot alert, which waits for a rise to high, can never fire there.

And it adds what the browser chose:

| Choice | Message when | Not when |
| --- | --- | --- |
| Flood alerts (on to start with) | an Environment Agency flood alert or warning for the place's water is new | the EA did not answer: the last known alerts stand |
| When it eases (off to start with) | a place told as high is back to low risk; waves are back under the picked height by 0.2 m | official advice restricts swimming there |
| Waves, 0.5 m or 1 m (off to start with) | the highest forecast between 07:00 and 19:00, today or tomorrow, reaches the height at a saved UK sea beach. From 18:00 only tomorrow counts | the build has no hourly waves for the beach |
| River levels, only with `DIPCAST_PUSH_WATCH = "river"` | the river at the place's own gauge goes above its usual range or is rising fast | the gauge is not in `GAUGES` (`src/dipcast/watch.py`): tides move some gauges, and there the words come and go twice a day |

One message a place in 20 hours for each kind of change, except that a worse level is always told. Several changes in one build are one message. Before sending, each is checked again against the newest forecast and the browser's list, and what no longer holds is left out. A message never says a place is safe and never says to swim (a test checks).

Not covered: pollution at beaches, which have no SwimSignal forecast; wind; and the tide.

### The files

`scripts/build_site.py` writes `data/watch.json` (`src/dipcast/watch.py`) after the pages: flood alerts, river words and each beach's highest wave today and tomorrow, about 40 KB. It must be of the same forecast as `alerts.json` (`generated_at`). If it is missing, the Worker waits until 45 minutes after the forecast was issued, then sends the pollution messages without it. The page keeps the choices in `swimsignal.watch` and reads the saved beaches from `swimsignal.waters`, which the beach pages write.

### The API

`POST /subscribe` takes `"watch": {"river": true, "ease": false, "waves": 0, "beaches": []}`, or `null` to turn it off. Left out, it stays as it was.

### Free-plan budget

Limits from Cloudflare's [KV](https://developers.cloudflare.com/kv/platform/limits/) and [Workers](https://developers.cloudflare.com/workers/platform/limits/) limits pages, read 23 Dec 2026. The other alerts share them.

| | Free plan | Watch my swims adds |
| --- | --- | --- |
| KV reads a day | 100,000 | 2 a run between 07:00 and 21:00 (840), and 1 for each message |
| KV writes a day | 1,000 | 1 for each new forecast in those hours, 1 when messages are queued, 1 for every 15 sent, and 1 when a swimmer changes a choice |
| Outgoing requests a run | 50 | 1, and the 15 messages every kind of alert shares |
| CPU time a run | 10 ms | about 2 ms on a new forecast in Node; not measured on Cloudflare |

So it costs nothing at today's size. Speed is the first limit: 15 messages a run is at most 450 an hour, so 1,000 messages from one forecast take over two hours. The paid plan (about $5 a month) allows more in a run.

### Deploying it (Ethan)

The Worker goes first: an older one refuses the request.

1. Merge the pull request, then in a terminal: `git switch main && git pull`, `cd push`, `npm test`. The last lines say `fail 0`.
2. `npx wrangler deploy`. Note the version it replaces (`npx wrangler deployments list`).
3. In `switches.toml`, set `DIPCAST_PUSH_WATCH = "1"` (or `"river"`), in a pull request of its own. The next build turns it on. No workflow line is needed.

It worked if `data/alerts.json` has `"watch_alerts":true`, `data/watch.json` exists, and `npx wrangler tail` shows a line starting `watch:`.

To turn it off, set the switch back to `""`. The next build removes the choices, and those browsers get the ordinary saved-spot alerts again. Roll the Worker back only after that.

## Your weekend on the water

One message on a Friday with the hours that weekend that fit a swimmer's own limits, and one more if they stop fitting (`src/weekend.js`). A browser with alerts on ticks it under Alerts on the Saved page. Off until Ethan deploys the Worker and sets `DIPCAST_PUSH_WEEKEND` in `switches.toml`.

It is meant instead of [Days that suit you](#days-that-suit-you), not beside it: that one can send for any day in the forecast, so it sends far more messages.

### What it sends

| When (UK time) | Message | Not sent when |
| --- | --- | --- |
| Friday, from 7 am to 9 pm | the hours on Saturday or Sunday that fit, at each saved river or lake with any, and why. If none has any, up to two places within 15 miles that do | nothing can be said of any saved place |
| After that, 7 am to 9 pm, until the hours named begin | the hours named no longer hold two in a row that fit, with the reason and, once for each place, another time that weekend that fits | a figure is missing: that is no news |

- **What fits** is decided by the site's own rule, `preview/swimwindow.js`, with the limits set on "Where should I swim this weekend?". `src/swimwindow.js` is a copy, because only `push/` is deployed, and a test fails if the two differ. **A change to the rule needs a Worker deploy too**, or the message and the page can disagree until there is one.
- **The risk level is never without a limit.** With "No limit" set on the page, the message goes no higher than moderate.
- **Never named:** a place under official advice restricting swimming, a designated bathing water whose advice cannot be read, a place with no level by day. The Saved page names the saved places this rules out.
- **Beaches are left out.** There is no pollution forecast for them, and their warnings are in no file the Worker reads.
- **A message can fail to arrive**, so the page says to look at the place's page on the day.
- Someone who turns it on after Friday hears nothing until the next Friday. A Friday message not sent by 9 pm is dropped.
- It does not replace the Thursday weekly note or Watch my swims. A browser with all of them on can get a level alert and a change message about the same morning.

### The file

`scripts/weekend.js` writes `data/weekend.json`, about 90 KB, after the pages: each listed place's levels, daylight and hourly weather for the coming Saturday and Sunday, and whether official advice restricts swimming or cannot be read. It uses the page's own functions. The Worker waits until the file is of the same forecast as `alerts.json`.

### The API

`POST /subscribe` takes `"weekend": {"level": "moderate", "wind": 15, "gust": 0, "rain": 1, "air": null}`, or `null` to turn it off. Left out, it stays as it was. The values allowed are the ones the weekend page offers (`CHOICES`).

### Free-plan budget

| | Free plan | This adds, Friday to Sunday only |
| --- | --- | --- |
| KV reads a day | 100,000 | 1 to 2 a run between 7 am and 9 pm (up to 840), and 1 for each message |
| KV writes a day | 1,000 | 2 for every 3 messages sent, and 1 or more for each new forecast |
| Outgoing requests a run | 50 | 1, and up to 3 messages |
| CPU time a run | 10 ms | 5 to 12 ms in Node for a run that sends, so it may go over; not measured on Cloudflare |

Three messages a run is 90 an hour, so about 1,200 on a Friday, which would use up to 840 of the day's 1,000 KV writes. The CPU time is the figure to watch: `npx wrangler tail` says if a run was cut short. A run cut short is tried again, and a repeat of the same message replaces the last one silently.

### Deploying it (Ethan)

The Worker goes first: an older one refuses the request.

1. Merge the pull request, then in a terminal: `git switch main && git pull`, `cd push`, `npm test`. The last lines say `fail 0`.
2. `npx wrangler deploy`. It warns about a CommonJS "module" variable in `swimwindow.js`: that is expected. Note the version it replaces (`npx wrangler deployments list`).
3. Read the new words in the privacy notice (`PUSH_WEEKEND_SWAPS` in `scripts/build_site.py`).
4. In `switches.toml`, set `DIPCAST_PUSH_WEEKEND = "1"`, in a pull request of its own. That file alone does not start a build, so run the site workflow by hand once it is merged.

It worked if `data/alerts.json` has `"weekend_alerts":true`, `data/weekend.json` exists, and on a Friday `npx wrangler tail` shows a line starting `weekend:`.

To turn it off, set the switch back to `""`. The next build removes the choice and nothing more is sent. Roll the Worker back only after that.

## Setup

Run every command from the `push/` folder: `cd push`.

1. Log in to Cloudflare: `npx wrangler login`. The first run downloads wrangler, then a browser tab asks you to allow access. The terminal then says you are logged in.
2. Create the KV namespace: `npx wrangler kv namespace create PUSH`. It prints an `id`. Paste it into `wrangler.toml` in place of `REPLACE_WITH_KV_NAMESPACE_ID`.
3. Make the key pair: `node scripts/vapid-keys.mjs`. It prints two lines, `VAPID_PUBLIC_KEY=...` and `VAPID_PRIVATE_KEY=...`. It writes nothing to disk. Keep the terminal open.
4. Store the private key as a secret: `npx wrangler secret put VAPID_PRIVATE_KEY`. When asked, paste only the text after `VAPID_PRIVATE_KEY=`. If wrangler says the Worker does not exist yet and offers to create it, answer yes. Never commit this key.
5. Edit `wrangler.toml`. Set `VAPID_PUBLIC_KEY` to the text after `VAPID_PUBLIC_KEY=`. `VAPID_SUBJECT` is already `"mailto:hello@swimsignal.co.uk"`. Push services use it to contact you if the Worker misbehaves, so change it only if that address stops working.
6. Deploy: `npx wrangler deploy`. It prints the Worker's URL, `https://swimsignal-push.<account>.workers.dev`.
7. In the GitHub repository, open Settings → Secrets and variables → Actions → Variables, and add two repository variables:
   - `DIPCAST_PUSH_URL` = the Worker's URL with a trailing slash, `https://swimsignal-push.<account>.workers.dev/`
   - `DIPCAST_VAPID_PUBLIC_KEY` = the public key from step 3

   The site reads these when it builds, so they take effect at the next build.

## How you will know it worked

- Run `npx wrangler tail` and leave it open. Within 2 minutes you see a scheduled run. The first one logs `cron: first run, saved ranks for N spots, sent nothing`. Later runs log `cron: alerts.json unchanged (...)` or a line saying how many spots rose and how many alerts were sent, removed or failed.
- After the next site build, the Saved page shows an alerts button.

A run that fails with `VAPID_SUBJECT must be a mailto: or https: URL` or `public key must be a 65-byte uncompressed P-256 point` means step 5 was not finished.

## The mistake to avoid

The most likely mistake is pasting the private key into `wrangler.toml` or into the GitHub variable instead of the secret. It happens because the two keys are printed together and look alike, and the public key does go in both of those places. `wrangler.toml` is committed and the GitHub variable ends up in the published site, so either one publishes the private key. If it happens, make a new pair and repeat steps 3 to 7. Changing the key pair breaks every existing subscription, so everyone has to turn alerts on again.

## Email alerts

The same alerts by email, for visitors whose browser cannot take push. On an iPhone, push works only after the site is added to the Home Screen, so most iPhone visitors cannot have push alerts at all. Email alerts are built and tested but **off**: every `/email/` address answers 404, and the cron leaves email alone, until the secrets `MAIL_API_KEY` and `MAIL_HASH_KEY` are set and `EMAIL_FROM` and `WORKER_URL` are in `wrangler.toml`. The Saved page offers email only when the repository variable `DIPCAST_EMAIL_URL` is set, and the privacy notice gains its "Email alerts" section only then (`EMAIL_PRIVACY` in `scripts/build_site.py`).

### Why it is in this Worker

Push and email must alert for the same spots at the same builds. The decision lives in one place: each run, `index.js` compares `alerts.json` with the saved ranks in `state`, applies the 20-hour quiet time, and gets one list of spots that have just risen. That one list fills both queues, in the same run, before `state` moves on. When each alert is sent, push and email both recheck the latest `alerts.json` with the same rank (`HIGH`), the same expiry (`forecastExpiry`) and the same retry schedule (`src/shared.js`). A second Worker would need its own `state`, its own fetch and its own clock; if a build replaced another between its run and push's, the two could disagree. `test/email.test.js` runs a day and a half of builds through both and checks that they alert for the same spots each time.

Email has its own queue, `mailq`, because it drains more slowly: the email service allows 100 a day on the free plan, against about 450 pushes an hour. A long email queue must not hold back push, which looks for new rises only once its own queue is empty. Email sends in each run after push, from the same `alerts.json`, but never in the run that queued it (KV allows one write a second to a key).

The costs of sharing: email uses the same run's 50 outgoing requests (1 for `alerts.json`, up to 15 pushes, up to 10 emails), and a run that fails on bad VAPID settings sends no email either.

### Choosing the email service (read 4 October 2026)

| Service | Free | Cheapest paid | Tracking | UK GDPR terms | From a Worker |
|---|---|---|---|---|---|
| **Resend** (chosen) | 100 emails a day and 3,000 a month; the daily count resets at midnight UTC ([pricing](https://resend.com/pricing), [quotas](https://resend.com/docs/knowledge-base/account-quotas-and-limits)) | $20 a month for 50,000 | Open and click tracking "disabled by default for all domains" ([docs](https://resend.com/docs/dashboard/domains/tracking)) | A DPA that binds on accepting the terms, with the UK Addendum to the EU standard contractual clauses (section 6.4); processing mainly in the United States ([DPA](https://resend.com/legal/dpa), updated 31 Dec 2025) | One HTTPS POST with a bearer key; an `Idempotency-Key` kept 24 hours; custom headers allowed |
| Postmark | 100 emails a month | $15 a month for 10,000 ([pricing](https://postmarkapp.com/pricing)) | Not checked | A GDPR page is linked; its DPA was not read | HTTPS API |
| Amazon SES | No lasting free tier: new AWS accounts get up to $200 of credits for 6 months | $0.10 per 1,000 ([pricing](https://aws.amazon.com/ses/pricing/)) | Not checked | AWS's DPA (not read) | HTTPS API with AWS request signing (SigV4), which this Worker would have to implement |
| Brevo | 300 emails a day, once Brevo approves the account ([pricing](https://www.brevo.com/pricing/)) | Starter, from 5,000 a month (price not shown without scripts) | Link tracking in transactional email cannot be turned off; Brevo staff said in its forum (Dec 2023 to May 2024) that this was not planned outside Enterprise plans ([thread](https://community.brevo.com/t/no-way-to-disable-by-option-tracking-in-transactional-e-mail/201)). Removing the "Sent with Brevo" footer is a Standard-plan feature | EU company (not read) | HTTPS API |
| Cloudflare Email Service | On the Workers Free plan it sends only to verified addresses in the account | Sending to anyone needs the Workers Paid plan (about $5 a month): 3,000 emails a month included, then $0.35 per 1,000 ([pricing](https://developers.cloudflare.com/email-service/platform/pricing/), updated 9 Jun 2026). New accounts start with "a conservative daily quota" ([limits](https://developers.cloudflare.com/email-service/platform/limits/), updated 25 Sep 2026) | Not checked | Cloudflare's DPA, which already covers this Worker | A Worker binding, no key |

Resend is the one with a free tier that fits, tracking off by default, UK transfer terms that apply without signing anything, and a plain HTTP API. Its limits: 100 emails a day, and addresses processed in the United States under the UK Addendum. Brevo fails the no-tracking rule. Cloudflare's own service is the natural move once SwimSignal pays for Workers, which would also raise the push limits.

The service sits behind one function, `sendEmail` in `src/mail.js`, which returns one of five outcomes (sent, retry, quota, config, rejected). To swap services, rewrite that function and change the secret; nothing else names Resend except the privacy section (`EMAIL_PRIVACY`).

### What it stores

In the same KV namespace as push, under keys that never contain an address (`src/email.js` has the list):

- `mail:<id>` for each confirmed address: the address, the saved spot ids and the time of confirming (UK GDPR Article 7(1) asks the controller to be able to show consent). Nothing else.
- `pend:<id>` for a sign-up waiting for its confirmation: the address, the spots and a random number for the link. KV deletes it after two days.
- `mailq`: alerts waiting to go, by `<id>` and spot, with no address in them.
- `quota:<day>`: how many emails went out that UTC day.
- `rl:ip:<hash>` and `rl:to:<hash>`: sign-up counts, one per connection per hour and one per address per day. KV deletes them after the hour or the day.

`<id>` and the hashes are HMAC-SHA-256 under the secret `MAIL_HASH_KEY`. The hour or day is part of each count's hash, so counts cannot be matched across hours or days, and raw IP addresses are never stored. An IPv6 address is counted by its first 64 bits, as the reviews Worker does.

### How a sign-up and an alert go

1. The Saved page posts the address and the saved spots' ids to `/email/subscribe` (only from `ALLOWED_ORIGIN`). A hidden field catches bots. The answer is 202 whether or not the address is known, so the form cannot be used to find out who has signed up.
2. Limits: 5 sign-ups an hour from one connection (then 429), and 3 confirmation emails a day to one address (later ones get 202 and no email). Spot names in the email come from `alerts.json`, never from the request.
3. The confirmation email links to `/email/confirm`. Opening the link shows a page with a Confirm button; only pressing it stores `mail:<id>`. Mail scanners open links in emails on their own, and that must not confirm anyone. Signing up again replaces the list of spots once the new list is confirmed.
4. When a saved spot rises, the address is queued. Each run sends at most `EMAILS_PER_RUN` (10), and alerts stop at `EMAIL_DAILY_CAP` (100) minus `EMAIL_CONFIRM_RESERVE` (20), so sign-ups still work on a busy day. Before each email the record is read again: an address that has unsubscribed, a spot no longer saved or no longer high, or an expired forecast sends nothing, as with push.
5. Each alert is plain text with a short HTML version: the spot, its level with "risk", the day and why (the page's own headline), the issue time, a link to the spot, and an unsubscribe link. No images, no web fonts, no redirected links. It carries `List-Unsubscribe` and `List-Unsubscribe-Post: List-Unsubscribe=One-Click` (RFC 8058): a mail program's unsubscribe button POSTs to the link and the record is deleted at once. The link in the email body shows a page with an Unsubscribe button, for the same reason as Confirm.
6. The email service's answers: a network error, timeout, 408, 429 rate limit or 5xx is retried on push's schedule (2, 4, 8 minutes; four attempts). A daily or monthly quota answer pauses the queue until midnight UTC. A 401 or 403 (a wrong key, or a sender domain not verified) pauses it for an hour and logs "check MAIL_API_KEY and EMAIL_FROM". Anything else is dropped and logged. Logs name an address by part of its id, and an address in the service's reason is cut out.

7. Bounces and complaints: Resend reports to `/email/events` an email the receiving server rejected for good (`email.bounced`, with `bounce.type` "Permanent"), one the recipient marked as spam (`email.complained`), and one it would not send because the address is on its suppression list (`email.suppressed`). Each deletes the address's `mail:<id>` and any `pend:<id>` at once, so nothing more goes to it, and logs `email <id>: deleted after bounced (General)` with no address. A bounce that is not permanent (a full mailbox, say) deletes nothing. Every other event is answered 200 and ignored, so Resend does not send it again. A report is believed only with a valid signature from the last five minutes (Svix's scheme, which Resend uses: HMAC-SHA-256 under `MAIL_WEBHOOK_SECRET`); anything else is answered 401. Without `MAIL_WEBHOOK_SECRET` the address is 404, and a dead address keeps its record until it unsubscribes or is removed by hand.

### Free-tier budget

KV writes are the tight one (1,000 a day, shared with push). A bounce or complaint report costs 2 deletes. A sign-up costs 4 writes (two counts, the pending request, the day's email count) and a confirmation 1 write and 1 delete. Each run that sends email writes the queue and the count. So a few hundred sign-ups in a day would reach the limit. The email service's 100 a day is the other: on a day when many spots rise, alerts wait for the next day, and the next build's wording decides what still goes out.

### Setup

Do these in order; the page stays unchanged until the last step. Run commands from the `push/` folder.

1. Create a Resend account at https://resend.com/signup, on the free plan. Accepting its terms accepts its DPA (https://resend.com/legal/dpa); read it first, since it is the processor agreement the privacy notice relies on.
2. In Resend, open Domains, then Add domain, and enter `swimsignal.co.uk`. If it offers a region, pick the one nearest the UK.
3. Add the DNS records Resend lists, at Cloudflare (dash.cloudflare.com, swimsignal.co.uk, DNS, Records), each with proxy status **DNS only**: an MX record named `send` (priority 10), a TXT record named `send` (the SPF value), and a TXT record named `resend._domainkey` (the DKIM value). Resend's "Sign in to Cloudflare" button can add them for you instead. Leave the existing records alone: the root MX and SPF records are iCloud Mail's, for hello@, and `_dmarc` already exists (`p=none`). Then press Verify DNS Records and wait until the domain shows Verified (Resend says up to 72 hours, often minutes).
4. In the domain's Configuration tab, check that open tracking and click tracking are both off. They are off by default, and the privacy notice says the emails carry no tracking.
5. In API Keys, create a key with "Sending access" for swimsignal.co.uk only. It starts `re_`.
6. Store it: `npx wrangler secret put MAIL_API_KEY`, and paste the key.
7. Make and store the hashing key: run `openssl rand -base64 32`, then `npx wrangler secret put MAIL_HASH_KEY`, and paste what it printed. Keep a copy in your password manager.
8. Check `wrangler.toml`: `EMAIL_FROM` is `SwimSignal <alerts@swimsignal.co.uk>`, `EMAIL_REPLY_TO` is `hello@swimsignal.co.uk` (replies go to iCloud), and `WORKER_URL` is this Worker's address with a trailing slash. It is set to `https://swimsignal-push.swimsignal-push.workers.dev/`, the address in the live site's `spots.json`; if `npx wrangler deploy` prints a different one, use that.
9. Deploy: `npx wrangler deploy`.
10. Try it on yourself before the page offers it. Pick a spot id from https://swimsignal.co.uk/data/alerts.json, then:

    ```
    curl -i -X POST https://swimsignal-push.swimsignal-push.workers.dev/email/subscribe \
      -H 'Origin: https://swimsignal.co.uk' -H 'Content-Type: application/json' \
      -d '{"email":"YOUR ADDRESS","spots":["SPOT ID"]}'
    ```

    It answers `HTTP/2 202`, and the confirmation email arrives within a minute. Open its link and press Confirm; the page says "Email alerts are on". In Gmail, "Show original" on the email should say `DKIM: 'PASS' with domain swimsignal.co.uk`.
11. Bounces and complaints. In Resend, open Webhooks, then Add Webhook. Endpoint: `https://swimsignal-push.swimsignal-push.workers.dev/email/events`. Events: `email.bounced`, `email.complained` and `email.suppressed`, and no others. Save it, open it, and copy its signing secret (it starts `whsec_`). Then `npx wrangler secret put MAIL_WEBHOOK_SECRET` and paste it; wrangler puts the new secret live at once. To check it: run `npx wrangler tail` in one terminal, and in another sign up `bounced@resend.dev` as in step 10. Resend's test address bounces the confirmation email, and within a minute the tail shows `email <id>: deleted after bounced`. In Resend's webhook page the delivery shows 200. A 401 there means the secret was pasted wrong.
12. Add the repository variable (Settings, Secrets and variables, Actions, Variables): `DIPCAST_EMAIL_URL` = `https://swimsignal-push.swimsignal-push.workers.dev/`.
13. Pass it to the build: in `.github/workflows/site.yml`, in the "Build forecasts and site" step's `env:`, under the two `DIPCAST_PUSH_URL` lines, add:

    ```yaml
              # Email alerts (push/README.md, "Email alerts"): the Worker's address; unset = no email sign-up.
              DIPCAST_EMAIL_URL: ${{ vars.DIPCAST_EMAIL_URL }}
    ```


### How you will know it worked

- After the next build, the Saved page's Alerts tile has "Or by email" with an address field, and the privacy notice has an "Email alerts" section under Alerts.
- `npx wrangler tail` shows, when a saved spot rises, `cron: ...: N spots rose to high, M alerts to send, K emails queued`, and on the next run `email: sent K, failed 0; 0 still queued`.

### The mistake to avoid

The most likely mistake is setting the repository variable and skipping step 13. Nothing changes, because the workflow hands the build only the variables named in `site.yml`, and a variable it does not name is invisible to it.

The most damaging one is changing `MAIL_HASH_KEY` later. Every record's key and every unsubscribe link already sent are derived from it, so a new key orphans every subscriber and breaks the links in their inboxes. If it must change, delete all email records first (below) and ask people to sign up again.

### Turning it off

- Remove the repository variable `DIPCAST_EMAIL_URL`: the next build hides the form and the privacy section.
- `npx wrangler secret delete MAIL_API_KEY` and deploy: the Worker stops all email at once and answers 404 on `/email/`.
- To delete every stored address: `npx wrangler kv key list --binding PUSH --prefix mail: --remote > mail-keys.json`, then `npx wrangler kv bulk delete mail-keys.json --binding PUSH --remote`, then delete `mail-keys.json`. Repeat with `--prefix pend:`. (Checked on a local copy of the namespace, not on the live one.)

### Trying it on this computer

`npx wrangler dev --local --test-scheduled` with `--var` for `SITE_URL`, `ALLOWED_ORIGIN`, `WORKER_URL`, `MAIL_API_KEY`, `MAIL_HASH_KEY`, the VAPID keys, and `MAIL_API_URL` pointing at a stand-in that accepts `POST` and answers `{"id":"x"}`. `MAIL_API_URL` exists only for this; leave it unset on the real Worker. `curl 'http://127.0.0.1:8787/__scheduled?cron=*/2+*+*+*+*'` runs the cron.

## Starting the site's build

GitHub runs the site's workflow (`.github/workflows/site.yml`) on its own half-hourly schedule only when it has capacity. From 17 Sep to 15 Oct 2026 it ran 289 times in 29 days against the 1,392 the schedule asked for (20.8%): a median gap of 2 h and a longest of 7.7 h. The live scores drop any day whose longest gap between runs is over 8 h, and 8 and 9 Oct were lost that way (`data/verification.json`, `service.runs`; docs/REVIEW-2026-10-16.md, finding 8 and task B1).

So a second cron, every 30 minutes (`*/30 * * * *` in `wrangler.toml`), asks GitHub to run the workflow now. The code is `src/dispatch.js`. Each run:

1. Does nothing if the secret `GITHUB_DISPATCH_TOKEN` is not set. It logs `dispatch: GITHUB_DISPATCH_TOKEN not set`.
2. Reads the start of the live `data/spots-lite.json` (the first 4 KB; the file is about 430 KB) for its `generated_at`, the time the last build made its forecasts. If that is under 20 minutes ago, it does nothing (`DISPATCH_FRESH_MIN` changes the 20; see [What it costs](#what-it-costs)).
3. Otherwise it sends `POST https://api.github.com/repos/ethanbuckley/swimsignal/actions/workflows/site.yml/dispatches` with `{"ref":"main"}`. If the file could not be read, it asks anyway: a site that cannot be read needs a build most.
4. If GitHub refuses, it logs the status with what to check and throws, so the run shows as an error in the Worker's cron events.

GitHub's own schedule stays in `site.yml` as the fallback. The workflow's `concurrency: site` runs one build at a time; a request that arrives while one runs waits, and a newer request replaces a waiting one, so builds never pile up. At :00 and :30 both of this Worker's crons fire, as two separate runs, each with its own limits.

There is a second way that needs no token: the job `next-build` in `site.yml`, switched on by the repository variable `SELF_PACE` set to `1` (off by default). Each build asks for the next one 30 minutes after it started, with the workflow's own token. Turn on one of the two, not both: a run this Worker asks for counts as a manual run, and each manual run republishes the `state` release.

### The token

A fine-grained personal access token, with:

- **Repository access:** only `ethanbuckley/swimsignal`.
- **Permissions:** Actions: **Read and write**. Metadata: Read is added by GitHub and cannot be removed. Nothing else.

GitHub's list of the permissions each endpoint needs puts this one, `POST /repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches`, under Actions, write (docs.github.com, "Permissions required for fine-grained personal access tokens", read 16 Oct 2026). With this token someone could start, cancel and re-run this repository's workflows, delete their runs and logs, and turn workflows on or off. They could not read or change code, issues, settings or secrets. So it is a nuisance if it leaks, not a takeover, and it is stored only as a Worker secret, never in a file.

### Setting it up (Ethan)

Run the commands from the `push/` folder of an up-to-date main.

1. Open https://github.com/settings/personal-access-tokens/new?name=swimsignal-site-dispatch&description=push%20Worker%3A%20starts%20site.yml&expires_in=366&actions=write. The link fills in the name, the description, an expiry of 366 days (GitHub's longest apart from none) and Actions: Read and write.
2. Check **Resource owner** is `ethanbuckley`.
3. Under **Repository access** choose **Only select repositories** and pick `ethanbuckley/swimsignal`. The link cannot do this step.
4. Under **Permissions**, check that **Actions** says **Read and write** and that nothing else is set except Metadata: Read. If Actions is not set, set it by hand.
5. Press **Generate token** and copy it. It starts `github_pat_`. GitHub shows it once.
6. `npx wrangler secret put GITHUB_DISPATCH_TOKEN`, and paste it. The secret is live at once.
7. `npx wrangler deploy`. This puts the new cron and `src/dispatch.js` live.
8. Put the expiry date in your calendar, a week early, with "renew swimsignal-site-dispatch".

The most likely mistake is step 3: a token left on **Public repositories** (read-only access to every public repository) cannot dispatch. GitHub's answer is then HTTP 403 or 404, and the tail shows `dispatch: HTTP 403: the token lacks Actions: write on this repository`. It happens because the URL can fill in permissions but not repositories.

The second most likely is deploying from a checkout without this change: wrangler deploys what is on disk. Before step 7, `ls src/dispatch.js` should list the file.

### How you will know it worked

- Within 30 minutes, `npx wrangler tail` shows either `dispatch: site.yml asked to run; the last build started N min ago` or `dispatch: the last build started N min ago; not asked`.
- `gh run list -R ethanbuckley/swimsignal -w site.yml -e workflow_dispatch -L 5` lists runs started by the dispatch. The Actions page shows them as "Manually run by ethanbuckley", since the token is yours.
- On the Accuracy page (https://swimsignal.co.uk/verification.html), section "Did the forecast run on time?", the **Runs** row should climb towards "a median of 48 a day" and **Longest wait between runs** should fall under 1 h. The record covers whole days from 17 Sep 2026, so it moves slowly. The median gap, task B1's test, is in https://swimsignal.co.uk/data/verification.json as `service.runs.median_gap_h`, and the page does not show it. It was 1.98 h on 16 Oct. With 48 runs a day, one week adds about 336 short gaps to the 289 gaps so far, so it should drop under 1 h about a week after the token is set. That is an estimate, not a measurement.

At `DISPATCH_FRESH_MIN = "150"` (below) expect a dispatched run about every 3 hours, not 48 a day, and a longest wait near 3 hours. Live since 5 December 2026. `PYTHONPATH=src python scripts/build_cadence.py <first day>` prints each day's builds and longest gap and how long ago the last dispatched build was; over 4 hours means the dispatch has stopped (`docs/LIVE-FORECAST-2026-12.md`, section 7).

### What it costs

GitHub: nothing. The repository is public, and Actions minutes on GitHub's standard runners are free for public repositories.

Cloudflare: 48 more runs a day, against 100,000 requests a day; each makes at most 2 outgoing requests and no KV operations.

Open-Meteo: this is the one to watch. Each build asks for rain at the spots' 332 cells (when over an hour old) and up to 300 click-anywhere cells, each with 37 days of hourly rain, and for weather at 105 points. By the repository's own reckoning (`scottish_shadow.forecast_calls`: locations × days ÷ 14), one cell of 37 days is 2.64 calls. Then one build is up to about 877 + 793 + 105 = 1,775 calls, and 16 Oct's 13 builds were about 25,000, already over the free tier's 10,000 a day. At 48 builds a day, about 67,000. No build log on 16 Oct showed HTTP 429. That is probably because each GitHub run has a different IP address and Open-Meteo counts by IP, but that was not checked. Whether this fits Open-Meteo's terms is the operator's call. To build about once an hour instead of twice, set `DISPATCH_FRESH_MIN = "50"` in `wrangler.toml`'s `[vars]` and deploy.

**Set to 150 on 1 December 2026** (`docs/BUILD-CADENCE-2026-12.md`): a build about every 2.5 to 3 hours, 8 to 10 a day with GitHub's own schedule. That is enough for the live scores (6 polls a day, no gap over 8 hours) at a fifth of the 30-minute pace. Open-Meteo's calls stay inside the build's enforced daily ration (9,000, PR #243), which postdates the figures above.

### Turning it off and revoking the token

- To stop the dispatches and keep the token: `npx wrangler secret delete GITHUB_DISPATCH_TOKEN`. The next run logs `GITHUB_DISPATCH_TOKEN not set`, and GitHub's own schedule carries on.
- To revoke the token: https://github.com/settings/personal-access-tokens, then **Fine-grained tokens**, `swimsignal-site-dispatch`, **Delete**. It stops working at once; the next run logs `dispatch: HTTP 401` and shows as an error. Then delete the secret as above.
- If it leaks: revoke it first, then check https://github.com/ethanbuckley/swimsignal/actions for runs you did not start.
- When it expires, GitHub answers 401 in the same way. Make a new one (steps 1 to 6) and put it with `npx wrangler secret put GITHUB_DISPATCH_TOKEN`; no deploy is needed.

## Tests

`node --test test/*.test.js` (or `npm test`). They need nothing installed. They were run on Node 26.
