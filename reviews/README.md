# SwimSignal reviews

Swimmers can review a spot: say whether they would swim there again, when they swam, what it was like, and add up to three photos. A spot's page shows the share who would swim there again (from three reviews), the reviews themselves and a form to write one. This folder is the Cloudflare Worker that takes reviews in and holds them until you publish them. It has no npm dependencies.

Deployed on 3 October 2026 at https://swimsignal-reviews.swimsignal-push.workers.dev/. The database is restricted to the EU, the photo store is configured in `wrangler.toml`, and the site uses the repository variable `DIPCAST_REVIEWS_URL` to enable reviews. Nothing is published until you approve it.

The moderation password is in your Mac's Keychain, under **swimsignal-reviews-admin**, for your Mac user account. Open Keychain Access, search for that name and choose Show password when you need to sign in at [/moderate](https://swimsignal-reviews.swimsignal-push.workers.dev/moderate). The password is not in the repository or this document.

## How a review travels

1. The page shrinks each photo on the swimmer's phone (1280 px on the long side, and a 240 px thumbnail) and saves it again from a canvas, which leaves out the GPS position and everything else the camera recorded. It then sends the review to this Worker (`POST /reviews`).
2. The Worker checks it, strips camera metadata and untrusted colour profiles a different client left in the photos (`src/jpeg.js`), and stores it as waiting: the text in D1, the photos in Workers KV. It hands the swimmer's browser the review's id and a random key, and keeps only a hash of the key. The browser keeps both, so the swimmer sees their review while it waits and can delete it at any time.
3. You open `/moderate`, read it, and press Publish or Delete. Nothing is published without you.
4. The next site build (`src/dipcast/reviews.py`) fetches the published reviews (`GET /published`) and their photos and writes them into the site, `reviews/index.json` and `reviews/photos/`. So a visitor reading reviews gets them from GitHub Pages with the rest of the site and never contacts the Worker. The site's rule that nothing is fetched from another site but the map's tiles still holds (docs/DESIGN.md, rule 8). The cost is a delay: a review appears at the next build after you publish it, usually within a few hours.

The build keeps the photos in its cache between runs, so each photo is downloaded once. If the Worker does not answer, the build publishes the last list it had and the page says the newest may be missing.

## Stars

A review can give the place one to five stars: the setting, getting in, parking, crowds, never the water (docs/DESIGN.md, "Reviews with stars"). The page shows a score from three starred reviews. The form asks for stars only when this Worker says it keeps them (`review_stars` in `/published`), so the site can be merged before or after this Worker is deployed.

To turn them on, from this folder, in this order:

```
npx wrangler d1 migrations apply swimsignal-reviews --remote
```
```
npx wrangler deploy
```

The first lists `0006_review_stars.sql`; answer yes. It adds one column and changes no review. You will know it worked when `curl -s https://swimsignal-reviews.swimsignal-push.workers.dev/published | grep -o '"review_stars":[a-z]*'` prints `"review_stars":true`, and after the next site build a spot's form asks for stars. The likely mistake is deploying without the migration: it then prints `false`, and reviews are still taken, without stars, until you apply it.

To take stars away, set `REVIEW_STARS = "off"` in `wrangler.toml` and run `npx wrangler deploy`. The next site build shows the share who would swim there again instead. The stars already given are kept and come back if you turn it on again.

`/moderate` shows a review's stars, and marks a waiting review that may say the water was clean or safe, or made someone ill (`WATER_CLAIM` in `src/rules.js`).

## Quick notes on a visit

Beside reviews, a swimmer can leave a short, dated note on what a spot was like today or yesterday: ticks from a fixed list (`src/rules.js`, `VISIT_KINDS`), up to 280 characters and one photo. A review describes the place; a note describes a day. The page's tile is "Recent visits", above the reviews (`src/dipcast/site/visits.js`).

- **Every tick ends.** How busy it was, parking that day and what the water looked like show for the day of the visit and the next; rough water for two days; suspected pollution three; algae a week; a closed way in or car park two weeks; damaged steps and a new warning sign a month. The Worker stores each note's last day (`until`); the build leaves out notes past it, and the page drops each tick on its own day, so a page that is not rebuilt still stops showing them. The daily cron deletes a note, with its photo, once it has ended.
- **Reconfirmation.** Damage, closures and signs can be confirmed by another swimmer ("Still like this", `POST /visits/confirm`), once a day from one connection, which starts their days again. Nothing a swimmer sends can end a warning early: "It is not like this any more" is a report reason, and you decide.
- **Suspected pollution and algae** read "Suspected pollution" or "Suspected algae", with "Not verified: what one swimmer saw, not a water test", until you verify them on `/moderate` by naming an official source. The page then shows "Verified:" and that source. The form gives the Environment Agency's and Natural Resources Wales's incident lines when either is ticked.
- **A good note never overrides a warning.** Notes are listed worst first (suspected pollution or algae, then hazards, then the rest, good news last), and a muted line above the first good note says it does not cancel the warnings above, or the forecast's, when the spot's level is above low or it is rated poor. Notes never change the forecast or the level.
- **Moderation.** A note of ticks alone is published as it arrives, because its words are the site's own and it names no one, and a note about today is worth little two days later. A note with words or a photo waits for you, as a review does. To make every note wait, set `PUBLISH_TICKS_AT_ONCE` to `false` in `src/rules.js` and deploy.
- **Limits.** Ten notes and 30 confirmations a day from one connection; 300 notes waiting; photos count towards the same daily cap and storage budget as reviews' photos.

The build writes the notes still showing into `reviews/index.json`, under `visits`, and their photos beside the reviews'.

### Wildlife notes

A swimmer can tick "Wildlife" and say what they saw (docs/DESIGN.md, "Wildlife notes from swimmers"). Unlike other
ticks, a wildlife note always waits for you on `/moderate`, even with no other words, and must have words. Publish one
only if it gives no nest, den, holt, sett or roost and sends no one looking for a protected species; the page flags
notes whose words may (`WILDLIFE_CHECK` in `src/rules.js`), but you decide. It is sent on its own, with no other tick, and shown for a week.

It needs no migration. The site offers the tick only once this Worker lists it in `/published` (`visit_kinds`), so
after `npx wrangler deploy` from this folder the next site build turns it on. You will know it worked when
`curl https://swimsignal-reviews.swimsignal-push.workers.dev/published` includes `"visit_kinds":[` with `"wildlife"`.

To check it end to end, from this folder after deploying:

```
node scripts/check-wildlife-live.mjs
```

It sends one note marked "SWIMSIGNAL TEST" to a spot id no page uses, checks it is held and not in `/published`, waits
while you look at its "Check before publishing" flag on `/moderate` (do not publish it), then deletes it with its own
key. With `REVIEWS_ADMIN_TOKEN` already set in your shell it checks the flag itself.

### Today at the water

Turns the notes into reports a swimmer can use the same day (docs/DESIGN.md, "Today at the water"): readable within a
minute (`GET /visits/now`), a line under the five days, three new ticks, a thermometer reading, and beach pages. Until this is done, the service behaves as before. The setting in
`wrangler.toml` is "on" since 23 December 2026 and takes effect at a deploy. From this folder, in this order:

```
npx wrangler d1 migrations apply swimsignal-reviews --remote
```

It lists `0007_today_reports.sql`; answer yes. It adds two empty columns and changes no note. Then set
`TODAY_REPORTS = "on"` in `wrangler.toml` and run `npx wrangler deploy`. You will know it worked when
`curl -s https://swimsignal-reviews.swimsignal-push.workers.dev/visits/now` prints a line starting `{"generated_at"`; the
pages change at the next site build. The likely mistake is deploying before the migration: that address then answers "Not
found", and notes are still taken as before.

To take it away, set it to `"off"` and deploy. Pages go back to the old notes at the next build, and until then they show
the notes from the last one.

What it asks of you: look at `/moderate` once a day. Words, photos, notes marked "Not any more" and anything past the day's
limits wait there. Do not count on an alert.

### Deploying notes

Notes need the third migration. From this folder, in this order:

```
npx wrangler d1 migrations apply swimsignal-reviews --remote
```
```
npx wrangler deploy
```

You will know it worked when `curl https://swimsignal-reviews.swimsignal-push.workers.dev/published` ends with `"visits":[]` and, after the next site build, a spot's page shows "Recent visits" above the reviews. The likely mistake is deploying before applying the migration: the Worker then answers `/published`, every published photo and every note with an error ("no such table: visits"), and the site build keeps publishing its last list of reviews, with the photos it already has, until you apply it. Reviews still arrive meanwhile. It happens because `wrangler deploy` does not apply migrations.

## Illness reports

Off. A swimmer can say "I got ill after swimming here": the day they swam (today or up to 14 days back), the kinds of symptom as ticks (stomach or gut, ear, eye, skin, something else), how many days after the swim it started (the same day, 1, 2, 3 or more), and, if they want, whether they saw a doctor or called 111. A report is information about health, special category data under UK GDPR Article 9, so it is built to hold as little as possible and is switched off until you decide (`ILLNESS_REPORTS` in `wrangler.toml`). The page's part is `src/dipcast/site/illness.js`, a tile after the reviews.

### What is kept, and what is not

- A report: the spot, the day of the swim, the ticks, the onset, the doctor answer or nothing, the day it arrived (London), and a SHA-256 hash of a random key. No name, contact, words, photo, time of day or IP address. Nothing links it to the rate-limit counts, which are counted under an HMAC of the connection and the day, as for reviews, and deleted within three days. So the service cannot tell who sent a report, or which reports came from one connection.
- The sender's browser keeps the report's id, the key, the spot and the day sent, so they can delete it (withdraw consent). Nothing about the illness.
- The daily cron deletes each report 400 days after it arrived (`ILLNESS_KEEP_DAYS`), long enough to compare one summer with the forecasts after it ends.

It is still treated as special category data, for two reasons: it arrives with an IP address, and in a small group a report's spot and day can point to a person whoever holds it.

### What is published

Only counts, never a report. For each spot, the reports that arrived in the last 30 days and in the last 365, each shown only from five (`ILLNESS_MIN`); a spot with fewer than five in a year is left out. The build checks the threshold again (`src/dipcast/reviews.py`, `site_illness`). The counts go to the spot's page and to `data/illness.json`, which the data page lists only while reports are on.

- **Why five, not three.** The ICO's anonymisation guidance ("How do we ensure anonymisation is effective?", read 4 Oct 2026) says that with public release "you should have a very robust approach", and cites the NHS's standard for publishing health and social care data, which sets k to five. A count of one or two can name a person to anyone who knows who swam there; three can still be one family. Five costs little: fewer than five reports is not a pattern anyone should act on.
- **Why by the day it arrived, not the day of the swim.** A rolling window counted by the day of the swim would, as it moves on, give away how many people swam on the day that drops out. Counted by arrival, it gives away only how many reports arrived on a day, which says nothing about when anyone swam.
- **Why a day late.** A report counts from the day after it arrives (`through` is yesterday). The figure then changes at most once a day, never just after someone sends a report, and you have a day to delete a flood before anyone sees it.
- **Why 12 months rather than "the season".** The two windows nest, so the 30-day figure can never exceed the longer one; winter swimmers are counted; and nothing resets on 1 May.
- **No public counts per day.** The brief asked for counts per spot per day for the model. Published, a day's count at a quiet spot can be the three people who swam there. So the counts per spot and day of swimming, with the mix of symptoms, onset and doctor answers, are for you only: `/moderate` has a button that downloads them (`/admin/illness.csv`). A later season joins that file with `forecast_points` (`src/dipcast/forecast_log.py`) by spot and day, and publishes the score, not the rows.

### Spam and abuse

- Four reports a day from one connection; 25 a day for one spot and 300 for everyone together; the hidden field that only a script fills in.
- Reports are not read one by one, because none is shown on its own. `/moderate` shows them as batches, one spot and one day each, for the last 30 days: how many, the mix of symptoms, on how many days the swims were, and how many differ ("all alike" is a script). Delete a batch whole. Today's batch is not public until tomorrow.
- Pre-moderating each report is possible (a status column, as for notes) but would show you individual health reports to judge with nothing to judge them by. Say if you want it.

### Before you turn it on

Do a short DPIA (data protection impact assessment) first. The ICO says you "must do a DPIA for any type of processing which is likely to be high risk", that its list of such processing includes special category data on a large scale and "innovative technology", and that "If in any doubt, we would always recommend that you do a DPIA" ("When do we need to do a DPIA?" and "What are the rules on special category data?", read 4 Oct 2026). SwimSignal's scale is small, but the data is health data, published as statistics, about places where small groups swim. Points for it: the threshold (five), the day's delay, what the private CSV allows, Cloudflare as processor in the EU, reports for a child (the form says "your own illness"; decide whether a parent may report for a child under 13), and whether to link Surfers Against Sewage's sickness form as well, which feeds its campaign evidence.

The legal basis written into the privacy section is consent with explicit consent as the Article 9 condition (Articles 6(1)(a) and 9(2)(a)). The ICO says explicit consent "must be confirmed in a clear statement" that names the kind of special category data, and that a box ticked next to such a statement does it; explicit consent needs no appropriate policy document. Inferred, not legal advice.

### Turning it on

From this folder, after the DPIA:

1. Apply the migration (it only adds a table; reviews and notes are untouched):
   ```
   npx wrangler d1 migrations apply swimsignal-reviews --remote
   ```
2. In `wrangler.toml`, change `ILLNESS_REPORTS = "off"` to `ILLNESS_REPORTS = "on"`, and commit it.
3. Deploy:
   ```
   npx wrangler deploy
   ```

You will know it worked when `curl -s https://swimsignal-reviews.swimsignal-push.workers.dev/published | grep -o '"illness":{[^}]*'` prints `"illness":{"on":true,"min":5,...`, and after the next site build a spot's page has an "Illness after swimming" tile after the reviews, the privacy notice has an "Illness reports" section and the data page lists `illness.json`. The likely mistake is step 2 without step 1: every report then fails ("The review service had a problem") while the page shows the form, because the Worker cannot find its table; reviews and notes carry on. Deploying this version without the migration, with reports off, changes nothing.

### Turning it off, and deleting everything

Set `ILLNESS_REPORTS = "off"` and deploy. The form, the counts and the data file leave the site at the next build. The privacy section stays while any report is held, because they are still kept; the cron deletes them as they reach 400 days, and senders can still delete theirs. To delete them all at once:
```
npx wrangler d1 execute swimsignal-reviews --remote --command "DELETE FROM illness"
```

## Partner files

A group, club or lab that samples the water can send a file of results in the `samples/` format
([samples/README.md](../samples/README.md); version 2 for partners,
[docs/PARTNER-SAMPLES-CONTRACT-v1.md](../docs/PARTNER-SAMPLES-CONTRACT-v1.md)), with its name and an email address to
reply to (`POST /partners/samples`, a form with the file). The code is at the end of `src/index.js`; the table is
`migrations/0005_partner_samples.sql`; the rules and privacy are in
[docs/PARTNER-PROGRAMME-2026-11.md](../docs/PARTNER-PROGRAMME-2026-11.md).

- **Nothing is published.** No public route reads the table and `/published` does not mention it. A file waits on
  `/moderate` under "Partner files", where you download it, Accept it (checked and kept privately) or Delete it.
  Accept publishes nothing either: results reach the site only the way any `samples/` result does, through
  `scripts/add_samples.py` and a pull request you make, after the partner has confirmed the permissions in writing.
- **The Worker checks the shape only:** the format's columns (`SAMPLE_COLUMNS` in `src/rules.js`, kept equal to
  `docs/samples-template-v2.csv` by a test; version 1's 13 columns are accepted too), one `supplier`, one to 2,000
  samples, at most 256 KB, UTF-8. The full check is `scripts/add_samples.py --dry-run` on your computer, the same
  as for an emailed file.
- **Limits.** Three files a day from one connection; 30 waiting for everyone together, after which the form says to
  email hello@swimsignal.co.uk instead.
- **Kept 90 days** from arrival (`PARTNER_KEEP_DAYS`), accepted or not, then the daily cron deletes the file with
  the sender's name and email. The sender's browser keeps a key that withdraws the file at any time
  (`POST /partners/samples/delete`), switched on or off.
- **Off** until `PARTNER_SAMPLES` is `"on"` in `wrangler.toml`. Off, the route answers 404 and nothing else changes.

### Deploying partner files

Not done yet. In this folder (`cd reviews`):

1. Apply the migration to the live database:
   ```
   npx wrangler d1 migrations apply swimsignal-reviews --remote
   ```
   It lists `0005_partner_samples.sql`; answer yes. You will know it worked when
   `npx wrangler d1 execute swimsignal-reviews --remote --command "SELECT count(*) FROM partner_submissions"` prints 0.
2. Run the tests: `node --test test/*.test.js`. All pass.
3. Deploy with the switch still off: `npx wrangler deploy`. Open `/moderate`: a "Partner files" section says
   "Off: the partner page takes no files" and "No files held".
4. When the partner page has its upload form (a later change: today the page asks for files by email), set
   `PARTNER_SAMPLES = "on"` in `wrangler.toml` and deploy again. The section then says "On".

The likely mistake is step 3 before step 1. Reviews and notes carry on, but `/moderate` shows no partner section and
any file is refused with "The partner table is missing", because the Worker cannot find its table. Run step 1.

To delete every file at once:
```
npx wrangler d1 execute swimsignal-reviews --remote --command "DELETE FROM partner_submissions"
```

## What it stores

- A review: the spot's id, yes or no, the day they swam, the text (at most 1,500 characters), the name to show (at most 40, may be empty), each photo's size, when it arrived and when it was published, and a SHA-256 hash of its key.
- The photos, in KV, under keys made from the review's id. A deleted review takes its photos with it.
- A note on a visit: the spot's id, the day (today or yesterday), the ticks, the text (at most 280 characters), one photo's size, when it arrived and was published, the day it was last confirmed and how many times, your verification source if any, its last day, and a SHA-256 hash of its key. No name. Deleted, with its photo, by the daily cron after its last day.
- A report: the review's or note's id, the reason picked from a list, and the time. Cleared when you keep or delete the review.
- A report of illness, when they are on: see "Illness reports" above.
- A partner's file, when they are on: the organisation, an optional contact name, an email address, an optional message, the file as sent and its SHA-256, its supplier, row count and first and last sampling day, when it arrived and was accepted, and a SHA-256 hash of its key. Deleted, with everything else, 90 days after it arrived. Three files a day from one connection.
- Rate-limit counts: requests a day from one connection, under an HMAC of the IP address, the kind of request and the day, keyed with `ADMIN_TOKEN`. Never the address itself. The daily cron deletes days before yesterday. Ten reviews, 20 reports, 30 deletions, 60 status checks and four reports of illness a day from one connection (an IPv6 /64 or an IPv4 address). The service also caps photos at 300 a day and pending reviews at 300, including simultaneous submissions. Published photos accumulate, so monitor total storage.

A review waiting for you is never public: `/published` lists only published ones, and a waiting review's photos answer only to the admin token.

## Free-tier limits that matter

Read from Cloudflare's pages on 3 Oct 2026:

- Workers: 100,000 requests a day, and 10 ms of CPU per request. Reading reviews costs the Worker nothing; only sending, deleting, reporting, moderating and the builds do.
- D1: 5 million rows read and 100,000 written a day, 500 MB a database. A review is a few rows; the text of 100,000 reviews would fit.
- KV: 1,000 writes a day and 1 GB stored. Each photo is two writes (it and its thumbnail), so at most about 160 reviews with three photos each a day. A photo is usually 150 to 400 KB, so 1 GB holds a few thousand.
- GitHub Pages: the published site may be up to 1 GB, and the photos are part of it.

R2 would be the natural home for photos at scale (10 GB free, no egress fees), but enabling it asks for a payment method, so KV is used to keep the setup card-free. Moving the photos to R2 later changes only `src/index.js`.

## Recreating the setup

The live service is already set up. These steps are for a new installation; do not recreate its database, photo store or admin password when deploying an update. For an update, apply any new migrations, run the tests below and deploy from this folder.

You need a terminal in this folder: `cd reviews`. Wrangler is already logged in on your Mac (you set up alerts with it). Each command takes a few seconds.

1. Create the database:
   ```
   npx wrangler d1 create swimsignal-reviews --jurisdiction=eu
   ```
   It prints a `database_id`. Paste it into `wrangler.toml` in place of `REPLACE_WITH_D1_DATABASE_ID`. `--jurisdiction=eu` keeps the reviews in the EU; it can only be set now, at creation.
2. Create the tables:
   ```
   npx wrangler d1 migrations apply swimsignal-reviews --remote
   ```
   If it asks whether to go ahead, answer yes. It applies `0001_reviews.sql`, which makes the three tables.
3. Create the photo store:
   ```
   npx wrangler kv namespace create PHOTOS
   ```
   It prints an `id`. Paste it into `wrangler.toml` in place of `REPLACE_WITH_KV_NAMESPACE_ID`.
4. Make the admin token and store it as a secret:
   ```
   node -e "console.log(require('crypto').randomBytes(32).toString('base64url'))"
   ```
   ```
   npx wrangler secret put ADMIN_TOKEN
   ```
   Paste the 43 characters the first command printed. If wrangler says the Worker does not exist yet and offers to create it, answer yes. Keep a copy in your Keychain, which asks for it twice:
   ```
   security add-generic-password -s swimsignal-reviews-admin -a "$USER" -w
   ```
5. Deploy:
   ```
   npx wrangler deploy
   ```
   It prints the Worker's address. On your account it should be `https://swimsignal-reviews.swimsignal-push.workers.dev`, since wrangler named the account's workers.dev subdomain `swimsignal-push` when you deployed alerts.
6. Open that address with `/moderate` on the end, paste the token, and press Open the queue. It says "Nothing waiting."
7. Turn reviews on for the site. In the repository's root folder:
   ```
   gh variable set DIPCAST_REVIEWS_URL --body https://swimsignal-reviews.swimsignal-push.workers.dev/
   ```
   Use the address step 5 printed, with a slash on the end. The site reads it at its next build.

### How you will know it worked

After the next site build (Actions, "Build and publish site"), open any spot. Below the other tiles is "Swimmers' reviews: No reviews yet" with a Write a review button, and the privacy notice and the terms each have a Reviews section. Write a review of a spot you know. It shows on that spot as "waiting to be checked", and in `/moderate` under Waiting. Publish it; after the next build it is on the spot's page for everyone, and the score line appears under the spot's name once three reviews are up.

### The mistake to avoid

The most likely one is skipping step 2. Everything deploys, but every review then fails with "no such table: reviews", and the page tells the swimmer the service did not answer. It happens because `d1 create` makes an empty database and nothing else complains until the first review. Run step 2 and send the review again.

The second is pasting the KV id into the database's slot, or the other way round: both are long hex strings. Check each id against what its command printed before step 5.

To turn reviews off, delete the variable (`gh variable delete DIPCAST_REVIEWS_URL`). The next build removes them from the site; the Worker and what it holds stay until you delete them (`npx wrangler delete`, and the database and namespace in the dashboard).

## Moderating

`/moderate` lists what is waiting, what has been reported and the latest published, with the photos. It keeps the token in that browser until you press Forget. Add it to your Home Screen to check it from your phone. Nothing notifies you of a new review yet, so look every few days.

- Publish a review that says what it was like to swim at the spot, good or bad.
- Delete one about something else, or one that is abusive, advertises, or names or identifies another person.
- Delete one that accuses a named person or business of something, a crime or a pollution incident say: once you publish a review you are its publisher.
- Delete one with a photo in which someone can be recognised, unless it is plainly the sender, and any in which a child can be.
- A reported review stays up until you look. Keep it clears the reports; Delete removes it and its photos.
- Notes have their own three lists below the reviews: waiting, reported and published. The "Notes on a visit" fold on the page has the rules. Verify a note of pollution or algae only against an official source, and name it.

A review is published or deleted whole: there is no editing.

## Legal notes

Inferred, not legal advice. Reviews make SwimSignal a user-to-user service under the Online Safety Act 2023, but Schedule 1, paragraph 4, exempts a service whose users can only post comments or reviews on the provider's own content, and rate them. Reviews of SwimSignal's spot pages appear to fit; Ofcom's online checker would settle it. Reading every review before it is published is the strongest safeguard against unlawful content either way. Under UK GDPR the basis is consent, which deleting the review withdraws; the privacy notice's Reviews section, which the build adds only when reviews are on (`src/dipcast/reviews.py`), says what is kept and for how long. The terms gain the review rules the same way.

## Try it on this computer

No Cloudflare account needed: `scripts/dev-server.mjs` runs the Worker in Node with an in-memory SQLite database and photo store, so everything goes when it stops.

1. From the repository root, download the live forecast for a local copy of the site:
   ```
   mkdir -p site/data && for f in spots.json verification.json overflows.geojson alerts.json; do curl -so site/data/$f https://swimsignal.co.uk/data/$f; done
   ```
2. Start the Worker for a site on port 8771:
   ```
   SITE_URL=http://localhost:8771/ node reviews/scripts/dev-server.mjs
   ```
   It prints the moderation address and its token, `local-admin-token`. Put `ILLNESS_REPORTS=on` before `node` to try reports of illness; their counts show from the next day, so a quick local try sees the form and the "No count to show" line, not a figure.
3. In a second terminal, write the pages with reviews on, then serve them:
   ```
   DIPCAST_REVIEWS_URL=http://localhost:8787/ uv run python -c "import json, sys; sys.path.insert(0, 'scripts'); import build_site as b; from pathlib import Path; from dipcast.reviews import write_reviews; s = json.load(open('site/data/spots.json'))['spots']; b.write_pages(Path('site'), s, root='http://localhost:8771/'); print(write_reviews(Path('site')))"
   ```
   ```
   python3 -m http.server 8771 --directory site
   ```
4. Open `http://localhost:8771/spot/wharfe-burnsall/`, write a review, publish it at `http://localhost:8787/moderate`, run step 3's first command again, and reload.

Locally the moderation page shows spot ids rather than names and falls back to other fonts: Python's server sends no cross-origin header, while GitHub Pages does.

## Tests

`node --test test/*.test.js` (or `npm test`) runs the Worker against real SQLite (Node's `node:sqlite`, Node 24 or later) with the migrations in `migrations/`; reports of illness are in `test/illness.test.js`, partners' files in `test/partners.test.js`. CI runs them on every change to this folder (`.github/workflows/reviews-tests.yml`). The page's parts are in `tests/site_reviews.test.cjs`, `tests/site_visits.test.cjs` and `tests/site_illness.test.cjs`, and the build's in `tests/test_reviews.py`.

Before deploying a change, run it once in Cloudflare's own runtime as well: `npx wrangler d1 migrations apply swimsignal-reviews --local`, then `npx wrangler dev --local --var ALLOWED_ORIGIN:http://localhost:8771 --var SITE_URL:http://localhost:8771/ --var ADMIN_TOKEN:local-admin-token`. Node does not catch everything: on 3 Oct 2026 workerd refused to start a version whose `src/index.js` exported a number, which every Node test had passed (`src/rules.js` explains; a test now guards it).

Hosted D1 and KV were checked on 3 October 2026: a temporary camera JPEG was submitted, kept private while waiting, fetched by the admin with Exif removed, published, fetched through the site's build, and deleted with the sender's key. The resulting JPEG decoded successfully. The test review and its photos were removed; the queue was empty afterwards. A missing admin token was refused.

Still untested: a photo from a physical iPhone (HEIC turned into JPEG by Safari). The desktop tests do not establish that this device-specific flow works.

Photos from the page are converted to sRGB. The Worker drops ICC profiles from other clients because they can contain arbitrary identifying text; such uploads may have different colours. It retains only a plain JFIF header and a rebuilt Adobe colour transform, scans the whole JPEG, drops metadata between scans, and discards data after the image ends.

The browser checks the status of its own unpublished reviews when the spot is opened, and forgets reviews the operator has declined or removed. The moderation page searches the newest 500 published reviews; use the deletion endpoint by id for older ones.
# Storage and operator alerts

Apply both migrations before deploying this version. `photo_storage` reserves the stripped
JPEG and thumbnail bytes before upload, atomically across concurrent requests. The photo
budget is 800 MB, with warnings at 640 MB and 760 MB; reviews without photos still work at
the limit. Legacy photos reserve their maximum permitted size until deleted. This ledger
counts photo payloads, not total account usage or provider overhead.

Failed photo deletions retain their reservation and are retried by the daily cleanup job.
At most five abandoned batches are cleaned per run; a growing cleanup count needs attention.
The moderation page displays storage use. The authenticated `/admin/summary` route returns
only aggregate queue/report counts, latest arrival times and storage accounting.

`scripts/check_reviews.py` reads the existing operator credential from Mac Keychain and
keeps an atomic, private checkpoint under ignored `state/`. The Codex hourly heartbeat
announces new arrivals, worsening storage thresholds, cleanup failures and service recovery.
Unchanged checks stay quiet. The credential is restricted to the configured review-service
host, and is never saved in monitor output. The heartbeat needs this Mac awake and Codex
available; it is not an always-on external monitoring service.
