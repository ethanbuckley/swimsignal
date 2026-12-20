# What SwimSignal could do next: ranked opportunities, December 2026

Written 28 November 2026 for Ethan, against main `a9e7291d` and the live site as issued at 20:53 UTC that day.
A proposal document. Nothing here was built, switched on, sent or run for release. No Open-Meteo call was made.

**Note, 21:52 UTC 28 Nov.** From then the live site returned GitHub Pages' "Site not found" (404) on every path,
and github.com/ethanbuckley and the repository returned 404 to an anonymous request. `gh` on this Mac answered 401.
Every first PR below waits on GitHub working again. The cause is not known (see "How this was done").

Marks used throughout:
- **[site]** I read it on https://swimsignal.co.uk on 28 Nov 2026, between 21:00 and 21:40 UTC, from the 20:53
  issue. A second check was asked for, since builds now run more often (`SELF_PACE`, set 21:36 UTC); it could not
  be done because the site was down. Each [site] number is therefore as of the 20:53 issue.
- **[repo]** read from a file in this repository, named.
- **[count]** the private weekly analytics count, `swimsignal-private/measure/weekly.csv` and its weekly notes,
  written by the scheduled task from Cloudflare Web Analytics. I could not query Web Analytics myself (no token in
  this session), so the last week counted is 16 to 22 November.
- **[inferred]** my reasoning, not a measured fact.

Each item is also marked against `docs/DESIGN.md` and the research records: **new**, **already decided** (with
where), **already proposed** (with where, not yet decided), or **reversing** (with why).

## Decisions for Ethan

Every decision in this document, in one place. My recommendation is the first option each time.

| # | Decision | Recommendation | Item |
|---|---|---|---|
| E1 | Take the ICO fee self-assessment, and register at tier 1 (£52 a year) if it says pay? | **Yes**, before email alerts go on. `docs/PARTNER-PROGRAMME-2026-11.md` infers the fee is probably owed already | 1 |
| E2 | Switch on email alerts (Resend account, DNS, three secrets, the repository variable; about two hours)? | **Yes**, once the redesign port (first PR, item 1) is merged and D1 is settled | 1 |
| E3 | Switch on "back to low risk" (`DIPCAST_PUSH_CLEARS`, Worker deploy)? | **Yes**, with E2 | 1 |
| E4 | Email test's start: the 28-day clock starts in the first week spot pages pass 100 visits, or on the day email goes on? | **First week over 100 visits** | 1 |
| E5 | If ensemble rain D4's M1 to M3 pass, deploy the members' mean as the headline at leads 2 to 4, as its protocol states? | **Yes**, as written; the read itself needs no decision | 2 |
| E6 | After live-status window 2 and the memo: combined-v1 at the eight companies where it passed, United Utilities kept on production? | **Decide on the memo**; yes if window 2 does not contradict the backtest | 2 |
| E7 | Company calibration A8: if it passes, adopt? (Its protocol makes adoption your call, after option B's run) | **Wait for option B**, as the protocol says | 2 |
| E8 | Build a page for each bathing-water card outside the forecast, indexable by search engines? | **Yes**, with the kill rule in item 3 | 3 |
| E9 | Clear time: variant B (part of a day, condition first) or keep the minute? | **Variant B** | 4 |
| E10 | Send the Yorkshire Water email for DENSE (drafted, unsent)? | **Yes** | 8 |
| E11 | Hold three organiser interviews, event organisers first (owner's private pre-sale check first)? | **Yes** | 9 |
| E12 | Add columns to the private weekly count (email, back-to-low requests, beach pages, record/sites/demo)? | **Yes** | 11 |
| E13 | Send the drafted UKCEH email about Bloomin' Algae reuse? | **Yes** | 13 |

## Can start now, no decision needed

Each is routine work already inside a decided rule. All wait on GitHub working again.

1. Fix the "From swimmers" contradiction (item 5).
2. One sentence in the coverage page's opening naming the rain lines its cards carry (item 5).
3. Keep the search words in a place page's title after the script runs (item 6). It restores what `spot_title`
   already decided.
4. Port the email sign-up and the "back to low risk" button to the redesign, behind their existing switches, which
   stay off (item 1, first PR). Off, the built pages are unchanged.
5. Add "email alerts" to the privacy notice's date line when email is on (item 1, first PR).
6. Run the ensemble rain D4 read and the company calibration A8 read as their protocols state (item 2). The lead
   session routes these.
7. The count of places with no lower-risk alternative within 20 miles (item 10, first step).
8. Thames stream warnings as a dated reading with a 60-day log (item 7).
9. A phone measurement of the spot page and the coverage page (item 12).
10. Openings for more places, by the existing rules (item 6).

## Top 5

1. **Alerts that reach readers who arrive from Facebook.** Switch on the email alerts that are built and off, put
   "Tell me when it is back to low risk" on the redesign's place page, and send that one by email too. Push has had
   1 subscriber in each of five weeks. The site tells a reader in Facebook's or Instagram's own browser that alerts
   cannot be turned on there.
2. **Clear the calibration backlog, then decide on combined-v1.** Two scheduled reads are overdue (ensemble rain D4,
   due on or after 21 Nov; company calibration A8, due on or after 25 Nov). The live page says high warnings came
   true 388 times in 963 (40%). combined-v1 beat production at eight of nine companies on a frozen backtest.
3. **A page for each bathing water outside the forecast.** About 760 cards in England, Wales, Northern Ireland and
   the Republic sit folded inside one 1.1 MB page, with no address of their own. Their rain lines are counts of the
   water's own past samples. At the coast they rest on tested results; at the 14 inland cards they are labelled not
   tested.
4. **Drop the minute from the "should have passed by" time.** The spot page says "by Tuesday 20:42" from a travel
   speed the page itself labels a development result.
5. **Two faults on live pages.** A place with no reviews shows "Write a review" and "Reviews and notes are not being
   taken just now" together. The coverage page's opening does not mention the rain lines its cards carry.

## What the evidence says about the site today

Established:
- **Audience is small and mostly arrives cold.** Weekly visits 164, 417, 115, 189, 166 for the five weeks from
  19 Oct to 22 Nov [count]. Facebook sent 69, 143, 5, 62, 55 of them; Google 9, 12, 9, 12, 22 [count]. In the week of
  16 Nov, 114 of 166 visits were to `/` and spot pages had 11 visits in all [count].
- **Almost nobody comes back through the tools built for it.** Push subscriptions: 1 in each of the five weeks.
  Reviews, visit notes and illness reports: 0 in each week [count]. Email alerts are built and off (`push/README.md`,
  "Email alerts") [repo].
- **No organiser has been interviewed.** "No interview has been held" (`docs/ORGANISER-INTERVIEWS-2026-11.md`, top)
  [repo]. Spot requests filed: none (`docs/ROADMAP-2026-10.md`, rank 7) [repo].
- **The forecast over-warns at the top.** Ilkley's page: "Live, its chances run too high: 388 of 963 high warnings
  came true (40%)" [site]. In the lead calibration B window (18 Oct to 14 Nov), forecasts in the 0.4 bin came true
  0.352 of the time against a mean forecast of 0.445 (`docs/LEAD-CALIBRATION-B-TEST-2026-10.md`, Step 4) [repo]. On
  29 Sep to 16 Oct the current forecast's Brier score, pooled over eight companies, was about 9% above a flat rate's,
  and about 57% above at Thames (`docs/COMPANY-CALIBRATION-TEST-2026-11.md`, amendment 2, marked there as inferred)
  [repo].
- **The E. coli estimate has no live skill yet.** Live table: 39 samples at 27 sites, AUC 0.51, `"skill": false`
  (`data/spots-lite.json`, `ecoli_check.live`) [site]. That is a short window at the end of a season, not a verdict.
- **Wet weeks leave whole areas with no alternative.** On the 20:53 issue: 27 of 133 places at low risk; Yorkshire 0
  of 14, South West 0 of 17, Severn and the Welsh borders 0 of 8 [site]. Ilkley's page: "No listed place within 20
  miles is at lower risk today" [site].
- **Search finds overflow pages more than spot pages.** The sitemap listed 1,413 overflow pages and 266 spot pages
  [site, sitemap.xml counted before the outage]. In the week of 16 Nov, `/overflow/WXW00164/` had 6 visits, more than
  any spot page [count].
- **The Research Lab is little read.** In the week of 16 Nov `/lab/` was among the paths with 1 visit [count].

Inferred:
- Retention is the binding limit. A forecast visited once after a Facebook post and never again cannot help anyone
  decide on a later day [inferred].
- Winter traffic is too thin to test demand. A test that counts sign-ups should start its clock when traffic rises,
  not on a fixed date [inferred].

## The ranked list

Effort: S is one PR, M two or three, L a project (as `docs/ROADMAP-2026-10.md` uses them).

| Rank | Opportunity | For | Kind | Effort | Blocked by | Mark |
|---|---|---|---|---|---|---|
| 1 | Alerts that reach Facebook readers | Swimmer | Retention | S + Ethan's setup | E1, E2, E3 | Already proposed (ALERTS-BY-EMAIL); the port is new |
| 2 | Calibration backlog and a combined-v1 decision | Swimmer | Research | M | Nothing for the reads | Already scheduled; the memo is new |
| 3 | A page for each bathing water outside the forecast | Swimmer | Coverage, reach | M | E8 | New |
| 4 | Clear time without the minute | Swimmer | Clarity, risk | S | E9 | Already proposed |
| 5 | Two live-page faults | Swimmer | Clarity | S | Nothing | New |
| 6 | Search: titles, openings and links that make pages findable | Swimmer | Reach | S to M | Nothing | Partly decided; title fix new |
| 7 | Thames stream warnings at 11 spots | Swimmer, organiser | Whether to get in | S to M | Nothing | Already proposed (shortlist rank 4) |
| 8 | DENSE: Yorkshire Water's four-a-week samples | Researcher, then swimmer | Research | M | E10 | Already proposed (portfolio rank 2) |
| 9 | Three organiser interviews before the 2027 events fill | Organiser | Organiser tools | Ethan's time | E11 | Already proposed |
| 10 | Lower-risk alternatives where an area has none | Swimmer | Coverage | M | Open-Meteo headroom recount | New |
| 11 | Count what would show any of this worked | Ethan | Measurement | S | E12 | Partly proposed |
| 12 | Lighter data on spot pages and the coverage page | Swimmer on a phone | Speed | S to M | A phone measurement first | New |
| 13 | Bloomin' Algae sightings at 16 lakes with no EA check | Swimmer | Whether to get in | S once licensed | E13 | Already proposed (shortlist rank 6) |

Blocked or owned elsewhere, not ranked: Scotland's trial switch and Gate B (other sessions); Wales inland forecast
(Dŵr Cymru gives no reuse terms); Scotland's coast (SEPA's terms forbid republishing its samples); Northern Ireland
spill forecasts (NI Water's data cannot be republished without permission); any inland forecast in the Republic
(Uisce Éireann publishes no spill data). See "Coverage gaps".

---

## 1. Alerts that reach readers who arrive from Facebook

**What it is.** Switches and one port, on things already built:
1. Email alerts on (`push/src/email.js`; `push/README.md`, "Email alerts") [repo].
2. "Back to low risk" on (`DIPCAST_PUSH_CLEARS`; `docs/DESIGN.md`, "Back to low risk, asked for", 11 Nov) [repo].
3. Port both to the redesign, which has been the site since 24 Nov. The email sign-up form exists only in the
   earlier app (`src/dipcast/site/index.html`; no "Or by email" or `email/subscribe` anywhere under
   `src/dipcast/site/preview/`) [repo, grep]. The "back to low risk" button is also only in the earlier app: the
   redesign has the consent sentence for it (`preview/app.js:364`) and no button [repo, grep]. So setting the
   variables today would offer both only at `classic/` [inferred from the grep].
4. Offer "back to low risk" by email too. The email route covers rises only (`docs/AMBITION-PORTFOLIO-2026-11.md`,
   "ALERTS-BY-EMAIL") [repo].

**Who for.** A swimmer who reads a Facebook post about a high-risk river, taps through, and wants to know when it is
worth going. On the 20:53 issue, 106 of 133 places were not at low risk [site].

**Evidence.**
- 1 push subscriber in each of five weeks [count].
- In Facebook's and Instagram's own browsers, the site tells the reader alerts cannot be turned on there and to open
  the page in their own browser (`docs/DESIGN.md`, lines 1447 to 1451). The redesign decides this by feature
  detection: where `serviceWorker`, `PushManager` or `Notification` is missing, and the user agent is Facebook's or
  Instagram's, it shows that message (`preview/alerts.js`, lines 11, 15 and 39) [repo]. Which platforms lack push
  there is **[inferred, not tested here]**: on iOS, these in-app browsers are WebKit views, and Safari offers web push
  only to a site added to the Home Screen; on Android, Facebook's in-app browser is a WebView, which I believe has no
  Push API. Neither was tested on a device in this work.
- Facebook sent 34% and 33% of visits in the weeks of 26 Oct and 16 Nov (143 of 417; 55 of 166) [count].
- Ethan chose to build "back to low risk" on 11 Nov ("Yes, build it", `docs/DESIGN.md`) [repo].

### Switching email alerts on, end to end

All from `push/README.md`, "Email alerts", and `scripts/build_site.py` [repo], except where marked.

- **Provider.** Resend, chosen on 4 Oct 2026 over Postmark, Amazon SES, Brevo and Cloudflare's own service. Free:
  100 emails a day and 3,000 a month; cheapest paid $20 a month for 50,000. Open and click tracking off by default.
  Its DPA binds on accepting the terms, with the UK Addendum; processing mainly in the United States. These terms
  were read on 4 Oct and **not re-checked today**.
- **The Worker's own limits.** Each run sends at most 10 emails; alerts stop at 80 a day so 20 stay for
  confirmations. Workers KV allows 1,000 writes a day, shared with push; a sign-up costs 4 writes and a confirmation
  1 write and 1 delete, so a few hundred sign-ups in a day would reach the limit.
- **Personal data collected.** The email address, the saved spots' ids, and the time of confirming (kept to show
  consent). A sign-up waiting for confirmation is deleted after two days. Sign-up rate counts are kept for an hour or
  a day under a keyed hash of the IP address or the address; raw IP addresses are not stored.
- **Where it is stored.** Cloudflare Workers KV, the same namespace as push (`mail:<id>`, `pend:<id>`, `mailq`,
  `quota:<day>`, `rl:...`), keys made with HMAC-SHA-256 under `MAIL_HASH_KEY`, so no key contains an address.
  Resend keeps its record of each email, address included, for 30 days (as `EMAIL_PRIVACY` in
  `scripts/build_site.py` says).
- **Confirm and unsubscribe.** Double opt-in: the confirmation link opens a page with a Confirm button, so a mail
  scanner opening the link confirms nobody. Every email has an unsubscribe link (a page with a button) and
  `List-Unsubscribe` with one-click POST (RFC 8058); either deletes the record at once. A permanent bounce, a spam
  complaint or a suppressed address, reported by Resend's webhook to `/email/events`, deletes it too.
- **What the privacy page must say.** The build writes it: with `DIPCAST_EMAIL_URL` set, the notice gains an
  "Email alerts" section (`EMAIL_PRIVACY`) covering what is kept, the basis (consent), unsubscribing, the rate
  counts, Resend as processor with the US transfer terms, and Cloudflare. One gap: the notice's lead keeps "Last
  updated 17 November 2026." Other switches add their name after the date (`privacy_updated`, used for the counter,
  tips, map images, action counts and Ask SwimSignal), and email does not (`scripts/build_site.py`, the calls at
  lines 471, 501, 736 and 767) [repo]. A reader would see a new section under an old date. The first PR fixes that,
  with a test beside the existing date tests (`tests/test_site_pages.py`, line 1108 and on).
- **Ethan's steps.** In `push/README.md`, "Setup": the Resend account, the domain's three DNS records at Cloudflare
  (DNS only), tracking checked off, a sending key (`MAIL_API_KEY`), a hashing key (`MAIL_HASH_KEY`), a deploy, a test
  sign-up on his own address, the webhook and `MAIL_WEBHOOK_SECRET`, then the repository variable
  `DIPCAST_EMAIL_URL`. The workflow already passes that variable (`.github/workflows/site.yml`, line 225) and
  `wrangler.toml` already holds `EMAIL_FROM` and `WORKER_URL` [repo]. The README's own warning: never change
  `MAIL_HASH_KEY` later, since it would orphan every subscriber and break every unsubscribe link.
- **Cost.** £0 inside Resend's free tier [repo]. The ICO fee (tier 1, £52 a year) is probably owed already, whatever
  email does (`docs/PARTNER-PROGRAMME-2026-11.md`, marked inferred there) [repo]. If sign-ups outgrew 100 emails a
  day, the next step is $20 a month, which the no-spending rule would block until a decision [repo: pivot rule].
- **Not verifiable here.** Resend's current prices and terms; the ICO's own fee page (it returned an error on 31 Oct,
  per the partner programme document); whether the Worker as deployed today is the version in the repository.

### First PR

"Alerts on the redesign: email sign-up and back to low risk, both still off."
- Files: `src/dipcast/site/preview/alerts.js` and `preview/app.js` (the Saved page's alerts tile gains the email form
  the earlier app has, reusing its words; a place's page gains the "Tell me when it is back to low risk" button
  under the answer when `push.clears` is on); `scripts/build_site.py` (`privacy_updated(html, "email alerts")` when
  email is on); tests in `tests/site_preview*.test.cjs` and `tests/test_site_pages.py`.
- The check that it worked: a local build with `DIPCAST_EMAIL_URL` and `DIPCAST_PUSH_CLEARS` set shows "Or by email"
  on the redesign's Saved page, the button at Ilkley, and "(email alerts)" after the privacy date; a build with both
  unset is the same as main's but for the build's stamp, as the redesign switch was checked
  (`docs/DESIGN.md`, "The switch").
- Second PR, in the Worker: "back to low risk" by email (`push/src/email.js` and the clears code, with
  `push/test/`), off until the same secrets are set.

**Ethan decides.** E1, E2, E3, E4.

**Risk.** Low for wording: every message already says "The forecast's level, not a test of the water" [repo]. The
real risk is "back to low risk" when the level falls for a reason the model cannot see, such as an overflow that does
not report. The message should carry the count of overflows upstream that do not report, where it is above zero
[new].

**How we'd know.** The portfolio's test: 28 days, 5 or more confirmed addresses and at least 1 per 100 spot-page
visits [repo]. E4 proposes starting the clock in the first week spot pages pass 100 visits: at last week's 11 visits,
5 addresses in 4 weeks would need about 1 visitor in 9 to sign up (5 of 44), so a winter fail would say nothing about
demand [inferred, arithmetic on count]. Second measure: "back to low risk" requests per 100 visits to places at high
or very high risk, from the Worker's own count.

---

## 2. Clear the calibration backlog, then decide on combined-v1

**What it is.** Research that changes what every swimmer is told, in three steps, none of them a new test. The lead
session routes the reads; this section says what each needs.

**Step 1: the two overdue reads.**

| | Ensemble rain D4 | Company calibration A8 |
|---|---|---|
| Protocol | `docs/ENSEMBLE-RAIN-TEST-2026-11.md`: statement (amended 18 Oct, before any code ran), window dates written 21 Oct under "Results" | `docs/COMPANY-CALIBRATION-TEST-2026-11.md`: statement, amendment 1 (24 Oct) and amendment 2 (25 Oct, the noise allowance, conditions A to D), all before the window |
| Window | Target days 23 Oct to 19 Nov, read on or after 21 Nov | Target days 26 Oct to 22 Nov, read on or after 25 Nov |
| State today | Results: "None yet" | Step 4: "Not yet run" |
| Script | `scripts/ensemble_rain_check.py` | `scripts/company_calibration.py check`, tests in `tests/test_company_calibration.py` |
| Data | The `state` release's `dipcast.duckdb` (`forecast_overflows`, with `p_cal_members`) and the published `data/verification_live.csv` | The published `verification_live.csv` (on or after 25 Nov), the `state` release's `dipcast.duckdb` for the `spill=` stamps, and the fitted offsets `docs/COMPANY-CALIBRATION-TEST-2026-11-offsets.json` |
| Short of data | Under 500 spill rows at leads 2 to 4 with members, or under 300 units: extend 14 days once, then inconclusive | A changed company under 50 spill rows: extend to 6 Dec, read on or after 9 Dec, then inconclusive |
| Open-Meteo | None for the deciding parts. The "reported, not deciding" rain comparison fetches ERA5-Land for the window's days "from the archive API, about one call per cell" (332 cells in the build of 18 Oct): that is Open-Meteo. Either budget it under the ration or state before reading that the CDS ERA5-Land copy (#702) stands in | None |
| Needs Ethan to run? | No | No |
| What follows, as written | Band stays or comes off by S1 and S2. The headline switches to the members' mean at leads 2 to 4 only if M1, M2 and M3 all pass (E5) | Adoption only if conditions hold at every changed company, as a separate PR, Ethan's call, not before option B's run (E7). The document itself expects "not adopted" |

Both need the `state` release from GitHub, so both wait on GitHub working again.

**Step 2: keep the dated reads on their dates.** Option B on or after 2 Dec (`docs/UPGRADED-OVERFLOWS-TEST-B-2026-10.md`),
live-status window 1 on 7 Dec, winter recalibration fit on or after 10 Dec (`docs/RESEARCH-RECOVERY-2026-10.md`,
"Active or scheduled"; PR #781) [repo].

**Step 3: one memo for Ethan on combined-v1 (E6).** Should combined-v1 replace production at the eight companies
where it passed, with United Utilities kept on production? It cannot be written honestly yet: its live-status input
had no known status on any forecast from 27 Oct until `SELF_PACE` was set on 28 Nov (PR #781's description) [repo].
Write it after window 2 has data (window 2 opens from 6 Dec).

**Who for.** Every swimmer who reads a level. This model sets the level at 98 of 133 places
(`docs/FORECAST-MAP-2026-11.md`) [repo].

**Evidence.**
- Live high warnings came true 40% of the time (388 of 963) [site].
- combined-v1 on Jan to Aug 2026, frozen before scoring: lead 1, all nine companies, Brier 0.0307 against
  production's 0.0419, interval −0.0186 to −0.0054; it fails at United Utilities (`docs/RESEARCH-RECOVERY-2026-10.md`,
  combined candidate row) [repo]. This is the frozen-model backtest route the workflow allows
  (`docs/RESEARCH-WORKFLOW.md`, "Routes to use") [repo].
- Lead calibration B failed all three conditions; today's map stays (`docs/LEAD-CALIBRATION-B-TEST-2026-10.md`,
  Step 4) [repo].

**First PRs.** One per read: the read's output JSON beside its document, and its Results section filled in as the
protocol asks. The check that it worked: the script's sanity checks pass (D4: joined p matches the CSV within 0.0005,
and members on at least 80% of rows; A8: the `spill=` stamp rule), and the verdict is printed and quoted. Then the
register row and the catalogue entry, as the workflow requires.

**Risk.** A late read is fine while its window and rules stay as written (`AGENTS.md`). Risk to a swimmer comes only
from a switch, which stays Ethan's.

**How we'd know.** On the accuracy page, the share of high warnings that came true moves toward the chance the
warning stated, at each company, over the 28 days after any switch. The 2027 primary stays as written.

---

## 3. A page for each bathing water outside the forecast

**What it is.** One plain page per card the coverage page already holds, with the card's own content: rating and
year, the latest sample with its date, past samples by rain, today's rain, the overflows near or upstream with how
many reported a spill in 48 hours (English coast only), the official link, the credit. No level, no forecast, no
chance. Linked from the coverage page's rows, from "Every spot", and from the home page's line "Beaches, and waters
in Wales, Scotland and Ireland that are not listed here".

**Who for.** Coastal swimmers and surfers, and swimmers in Wales, Northern Ireland and the Republic.

**Evidence.**
- Cards with past samples: England's coast 404, Wales 112, Northern Ireland 33, the Republic 210
  (`docs/FORECAST-MAP-2026-11.md`, "Today"), about 760 [repo]. Rain lines are on 545 cards in England, Wales and
  Northern Ireland (#764), 220 Irish coast and estuary cards (#766), and 14 inland cards in the Republic, Wales and
  Northern Ireland (#769) [repo]. The two Irish counts come from different files and I did not reconcile them.
- **What the lines are, and what was tested.** Each line counts the water's own past samples after heavy rain and
  after dry days. It is a count, labelled "Not a forecast" on the card [site]. The test behind the coast and estuary
  lines was C1: rain improved the over-500 chance on unseen English seasons 2012 to 21, and the frozen model ordered
  unseen Welsh, Northern Irish and Irish samples within each beach (`docs/FORECAST-MAP-2026-11.md`, ranks 1 to 3)
  [repo]. At the 14 inland cards the lines count over 900 and "were not tested: the test was on the coast", as the
  page says above each list (`docs/INLAND-RAIN-HISTORY-2026-11.md`) [repo]. A beach page must carry those same labels.
- The coverage page holds the cards in folded lists: 910 list rows in a page of 1,122,892 characters of HTML [site,
  measured in the browser].
- A windsurfer on Facebook (15 Nov) asked to compare her own beaches after a storm (`docs/DESIGN.md`, "The coverage
  page", 22 November note) [repo].
- Overflow pages, plain and one per address, draw search visits that spot pages do not [count]. A card inside a
  folded list cannot be linked, saved or found by a search for the beach's name [inferred].

**Data or model.** All on disk; the build already writes the card's lines [repo]. No new request, no Open-Meteo call.
Scottish beaches get the rating and SEPA's link only, since SEPA's samples cannot be republished [repo]. Northern
Irish and Irish pages repeat what the coverage page already publishes, with the same credits [inferred: no new
licence question; check each source's credit line when building].

**First PR.** "A page for each bathing water outside the forecast."
- Files: `scripts/build_site.py` (a writer for the pages, from the same rows the coverage directories use:
  `coastal.py`, `wales.py`, `northern_ireland.py`, `ireland.py`, `scotland.py`), a plain template beside the prose
  pages, sitemap entries, links from each coverage row, a test file.
- The check: a local build writes one page per card; every page has "Not a forecast", its source's credit and no
  level word or level colour (a test, as the redesign's test refuses "safe"); the 14 inland pages carry "not tested";
  no sideways scroll at 320 px; the coverage page still works without scripts.

**Ethan decides.** E8.

**Risk.** A beach page beside a river spot page could read as a forecast. Hence the card's fixed words at the top,
the inland "not tested" label, and no level colour (`docs/DESIGN.md`, Rules for changes, rule 5) [repo].

**How we'd know.** Google visits per week (9 to 22 today [count]) and visits to the new paths in the weekly count,
read in June and August 2027 [inferred: when beaches are searched for]. Kill rule, stated now: fewer than 50 visits
to these pages in July 2027 and they fold back into the coverage page.

---

## 4. Clear time without the minute

**What it is.** Change "The spills upstream should have passed and died off by Tuesday 20:42" [site, Ilkley] to a
part of a day ("by about Tuesday evening"), and where an overflow is still discharging, lead with the condition.
Variant B of `docs/CLEAR-TIME-WORDING-2026-11.md` [repo].

**Who for.** A swimmer deciding which day to go.

**Evidence.**
- The time rests on a travel speed the same page labels "Development result, on data already seen", "a fitted
  setting, not a measured speed" (Ilkley, "What each figure was tested on") [site].
- When a spill was running in 2024, it was still running 6 hours later 61% of the time
  (`docs/CLEAR-TIME-WORDING-2026-11.md`, citing `docs/SPILL-DURATION-TEST-2026-11.md`) [repo].
- A time to the minute reads as a tested prediction (the same document's concern, 30 Oct) [repo].

**First PR.** "Clear time to a part of the day."
- Files: `src/dipcast/site/levels.js` (`clearWords`), `src/dipcast/site/preview/model.js` (where `out.clears` is
  set), the earlier app's `clearSentence` in `index.html`, the alerts' text if they use it, tests.
- The check: a test that no clear sentence contains a clock time (`\d{1,2}:\d{2}`); Ilkley's built page reads "by
  about Tuesday evening"; the alert text matches the page.

**Ethan decides.** E9.

**Risk.** Lower than today's. The words should be checked in a comprehension session when one is held; none has been
("planned, not run", `docs/REVIEW-2026-11-12.md`) [repo].

**How we'd know.** In the first comprehension sessions, ask when readers think the river will be fine. Count how
many give a time earlier than the page's.

**Mark.** Already proposed (prototype, 30 Oct), not decided. If taken, it reverses the minute-precise time first
written for the Right now tile (`levels.js`, `clearWords`), for the reason above.

---

## 5. Two faults on live pages

**What it is.**
1. On a place with no reviews yet, "From swimmers" shows the "Know this spot?" tile with "Say what it's like today"
   and "Write a review", then "Reviews and notes are not being taken just now" [site, the Serpentine, checked in the
   page's markup]. The redesign adds that line whenever no element with class `rv-tile` exists
   (`src/dipcast/site/preview/app.js:1186`); the invitation tile's class is `tile know` [repo]. So the refusal shows
   at every place with no published review, which is every place [inferred from count: reviews 0 each week].
2. The coverage page opens with "For the coast, Wales, Scotland and Ireland, use the official services below" and
   ends "Links checked 3 October 2026" [site]. Its cards carry past samples by rain and today's rain (507 matches for
   the rain lines in the page's text [site]), which the opening does not mention.

**First PR (one each, or one together).**
- Files: `preview/app.js` (`done` in `mountSwimmers` also counts `.know` as drawn); `src/dipcast/pages/coverage.html`
  (one sentence in the opening); tests.
- The check: a test that the refusal and the invitation never show together, and that the refusal shows alone when
  the reviews service is stubbed down; a test that the coverage opening names the lines its cards print, with "Not a
  forecast" and the inland "not tested" label kept.

**Ethan decides.** Nothing.

**Risk.** None to swimmers. The coverage opening must keep "Never a chance or a level" (`docs/FORECAST-MAP-2026-11.md`,
rank 1) [repo].

**Mark.** New. The coverage page's words were decided on 3 Oct (`docs/DESIGN.md`, "The coverage page"); one sentence
about the new lines extends that and reverses nothing.

---

## 6. Search: titles, openings and links that make pages findable

**What it is.** Small changes that help a search engine show the right page for "swimming [river] [town]" or
"[beach] water quality", none of which claims more than the page tests.

**Evidence.**
- Spot pages had 11 visits in the week of 16 Nov; Google sent 9 to 22 visits a week [count]. On 24 Oct the
  sitemap's pages were "discovered, not indexed" (`docs/DESIGN.md`, "A spot's opening", 10 Nov) [repo].
- Already done (10 Nov): titles in search words (`spot_title`: "sewage spill risk for swimming" or "swimming and
  sewage overflows"); an opening of two or three facts as the description at 40 places
  (`guides/openings/openings.toml`, 40 entries); schema.org Place and Dataset in the head, with no level in it,
  because "a level here would outlive its forecast in a search engine's copy" (`scripts/build_site.py`,
  `spot_structured_data`); photos at 108 places [repo].
- **A gap, new.** The built page's title is "Wharfe at Cromwheel, Ilkley: sewage spill risk for swimming ·
  SwimSignal", but the redesign's script replaces it with "Wharfe at Cromwheel, Ilkley · SwimSignal"
  (`preview/app.js:1221`) [repo; seen in the browser tab, site]. Google renders scripts and may index the shorter
  title [inferred]. `spot_title`'s own comment says the earlier app's script writes the same title as the build.
- Overflow pages already draw search visits [count]. They are plain pages with the overflow's name, which is what
  people search after a news story [inferred].

**What to do, in order.**
1. Keep the build's title after the script runs (S, no decision: restores `spot_title`'s rule).
2. Openings for the other 93 places, by the existing rules (`src/dipcast/openings.py`) (M, no decision).
3. Links from each overflow page to the places it feeds ("downstream of this overflow: these swim places"), so search
   visitors to an overflow page reach a forecast [new; check first whether overflow pages already link, which I could
   not do with the site down].
4. Beach pages (item 3) with the same Place markup and the card's facts as the description.

**What never goes in.** No level, colour or "safe" in a title, description or structured data; no "clean", no
"tested" on an untested line. These are the rules the build already holds for spot pages [repo].

**First PR.** "Keep a place's search title after the script runs." Files: `preview/app.js` (document.title from the
same rule as `spot_title`, held by a test that compares the two), `tests/site_preview*.test.cjs`. The check: Ilkley's
tab reads the build's title after load.

**Ethan decides.** Nothing for steps 1 to 3. Search Console access, if he wants indexing figures, is his.

**How we'd know.** Google referrals and spot-page visits in the weekly count, monthly; indexing in Search Console if
Ethan opens it.

---

## 7. Thames stream warnings at 11 spots

**What it is.** The EA's River Thames conditions (stream warnings by lock reach) as a dated reading on the 11 listed
Thames spots, beside the river state, never part of the level (`docs/NEXT-RESEARCH-SHORTLIST-2026-11.md`, rank 4 and
option C) [repo].

**Who for.** Swimmers and organisers on the Thames. Thames Valley spot pages were the most visited area in the week
of 16 Nov (5 visits) [count]. Henley's course briefing is drafted (`docs/COURSE-BRIEFING-HENLEY-2026-11.md`) [repo].

**Evidence.** Feed probed on 24 Nov: 45 reaches, 2 at "Yellow caution: stream increasing", OGL, no archive [repo:
shortlist]. A fast stream is a reason not to get in that the sewage level does not cover [inferred].

**Data or model.** One request per build, no Open-Meteo call [repo: shortlist]. Start a 60-day log the day it ships.

**Effort.** S to M. **Risk.** A missing or stale reading must say so, not read as "no warning", as the forecast's
stale notice does from 8 hours (`docs/DESIGN.md`, "A redesign kept as a preview", the kept list) [repo].

**How we'd know.** The log shows how often a warning is up on a day the sewage level is low; if never in 60 days of
winter, the line is not worth its space [inferred].

---

## 8. DENSE: Yorkshire Water's four-a-week samples

**What it is.** Score the issued E. coli chance against Yorkshire Water's dense lab samples at listed river spots,
May to September 2027. Statement drafted (`docs/AMBITION-PORTFOLIO-2026-11.md`, rank 2) [repo].

**Evidence.** The live E. coli table has 39 samples at 27 sites [site], too few to tell skill from noise. Four
samples a week at a few spots would give hundreds a season [inferred]. Yorkshire is also where levels were worst on
28 Nov (0 of 14 low) [site]. The shortlist's sentinel idea (rank 5) and time-of-day question (rank 7) wait on the
same source [repo].

**Data.** Yorkshire Water's; the email is drafted and unsent (E10). Stop rule already stated: no release or reply by
1 Mar 2027 [repo]. **Effort.** M once the data arrives. **Risk.** None to swimmers until a result passes.

---

## 9. Three organiser interviews before the 2027 events fill

**What it is.** No new tool. The organiser tools are built: the sites view, the decision record, date alerts, signs,
`demo.html` (`docs/ORGANISER-INTERVIEWS-2026-11.md`, section 1) [repo]. Hold three of the ten planned interviews,
event organisers first, because 2027 risk assessments are written in the spring [inferred]. Take the "since your
sample" mock-up (shortlist rank 3) as the one new thing.

**Evidence.** 0 interviews, 0 commitments [repo]. British Triathlon's guidance asks organisers to know when overflows
spill (`docs/ORGANISER-INTERVIEWS-2026-11.md`, section 2) [repo].

**Ethan decides.** E11. The owner's private pre-sale check comes first (the pivot plan's phase 0) [repo].

**How we'd know.** Section 6 of the interviews document: completed planning journeys and written commitments [repo].

**Mark.** Already proposed. Building more organiser features before an interview would go against the 12 Nov review's
rule ("Nothing should be added to the swimmer's site until something is removed or folded", as quoted in the
portfolio) [repo].

---

## 10. Lower-risk alternatives where an area has none

**What it is.** A one-off count, then targeted additions. For each listed place, on each day of the 2026 live record:
was there a listed place within 20 miles at lower risk? Where the answer is "rarely", look for a swim place on another
river or a lake with fewer overflows upstream, by the rules in `docs/SPOT-ADDITIONS-2026-11.md`.

**Evidence.** On the 20:53 issue, 0 of 14 Yorkshire places, 0 of 17 in the South West and 0 of 8 on the Severn and
Welsh borders were at low risk; Ilkley: "No listed place within 20 miles is at lower risk today" [site]. "Lower risk
nearby" never offers a place at high or very high risk (`docs/DESIGN.md`, 11 Nov) [repo], so it has nothing to offer on
such days.

**Data.** The count uses the forecast log [inferred: `forecast_points` in the state database]. New places cost
Open-Meteo calls: on 31 Oct the busiest day used 6,827, and the rule is busiest recent day plus new places' cost under
8,500 (`docs/SPOT-ADDITIONS-2026-11.md`) [repo]. `SELF_PACE` (28 Nov) may add builds (PR #781) [repo]; recount the
ledger first [inferred]. Places in Wales cannot join the forecast (Dŵr Cymru) [repo].

**Effort.** M. **Risk.** A new place with few overflows upstream may read low because they do not report; each place
shows its reporting count [site]. **How we'd know.** The count repeated after additions, per area.

---

## 11. Count what would show any of this worked

Add columns to the private weekly count: confirmed email addresses, "back to low risk" requests, visits to beach pages
if item 3 ships, and visits to `/record.html`, `/sites.html` and `/demo.html` (the interviews document already asks for
the last three, section 6) [repo]. The count records push subscriptions, reviews and plan and saved visits, and none of
the newer features [count]. Keep one query shape and quote `sampleSize` (same document) [repo]. S, in the private
scheduled task, which is Ethan's (E12).

---

## 12. Lighter data on spot pages and the coverage page

**Evidence.** On the Serpentine's page at 375 px: 38 requests, about 1.9 MB of decoded files, the largest
`data/spots-lite.json` at 823 KB decoded and 85 KB gzipped [site, measured]. The coverage page is 1,122,892 characters
of HTML [site]. Page heights are already down: the Serpentine's page is 5,824 px at 375 px and 1,018 words [site],
against the old page's 8,739 px at Ilkley (`docs/DESIGN.md`, 24 Nov) [repo]. On a desktop connection the spot page
reached DOMContentLoaded at 846 ms [site]. I have no phone measurement.

**What to do.** Measure largest contentful paint on a throttled phone profile, with added latency (Lighthouse locally
overstates otherwise). If it is under 2.5 s, close the item. If not, give a place's page only its own data. Keep the
offline copy working. **Mark.** New; ranked low because nothing measured shows a problem.

---

## 13. Bloomin' Algae sightings at 16 lakes with no EA check

Dated public algae reports beside the lake's page, labelled by verification category, never part of the level
(`docs/NEXT-RESEARCH-SHORTLIST-2026-11.md`, rank 6) [repo]. The CSV states no licence; blocked on the drafted UKCEH
email (E13). A report is not a confirmed bloom, and no report is not an absence (the coverage page's own words)
[site]. S once licensed.

---

## Coverage gaps, and why they stay gaps

| Water | Places | Status | What would open it |
|---|---|---|---|
| Wales inland | 4 bathing waters, plus rivers | Rain beside past samples live (#774); no forecast | Dŵr Cymru's reuse terms (asked 1 Oct 2026; `docs/ROADMAP-2026-10.md`, rank 12) |
| Scotland inland | 12 trial spots | Built, behind `DIPCAST_SCOTLAND_TRIAL` | Ethan's switch; Gate B in February (other sessions own this) |
| Scotland coast | 90 | Rating and SEPA's link | SEPA's permission to republish samples |
| Northern Ireland | 33 cards | Past samples by rain live | NI Water's permission for spill data |
| Republic of Ireland inland | 14 inland cards with a 900 line | Past samples by rain, labelled not tested (#769) | Uisce Éireann publishes no spill data: no route to a spill forecast |
| England, 35 places with no daily level | 15 rivers, 20 lakes | Rain word at the 15 rivers (#763); lake word from 1 May 2027 at 5 of the lakes (#767); the other lake spots get nothing, since the test covered only lake bathing waters | Nothing more without a test |

All rows from `docs/FORECAST-MAP-2026-11.md` and the register [repo].

## What I would not do now

- **More Research Lab exhibits.** The Lab had 1 visit in the week of 16 Nov [count]; eight exist [site].
- **A native app or a Wallet pass.** "Not now" (`docs/ROADMAP-2026-10.md`, rank 20) [repo]. Email does what push
  cannot, for no fee.
- **A paid personal tier.** Decided against for 2027 (`docs/SWIM-TOGETHER-2026-10.md`, item 8) [repo].
- **Social and club features.** Parked (`docs/SWIM-TOGETHER-2026-10.md`) [repo]; reviews and notes have had 0 entries
  a week [count].
- **A coastal forecast before the C1 shadow is read.** The 2027 shadow is read after 15 Oct 2027
  (`docs/COASTAL-C1-SHADOW-2027.md`) [repo].

## Changes this proposes to other records (not made here)

Other sessions are editing these files, so I list the changes instead of making them.

**Research register (`docs/RESEARCH-RECOVERY-2026-10.md`), "Active or scheduled":**
- Ensemble rain D4: "Read overdue since 21 Nov 2026; not run as of 28 Nov", then the PR that runs it.
- Company calibration A8: the same, "since 25 Nov".
- Live-status: "No forecast had a known status from 27 Oct to 28 Nov (PR #781); window 2 from 6 Dec".
- ALERTS-BY-EMAIL (portfolio rank 4): the start rule in E4, if Ethan accepts it before the switch.

**Research catalogue (`data/research/research_catalogue.v1.json`):** nothing until a read runs.

**`docs/DESIGN.md`:**
- A "Ported:" section for email sign-up and "back to low risk" on the redesign, when item 1's first PR is built.
- "The coverage page (3 October 2026)": the opening's new sentence; a section for beach pages if item 3 is built.
- The reviews line: the refusal shows only when the reviews service did not answer.
- The clear-time words, marked as reversing the minute-precise time, if E9 is taken.
- The title rule for the redesign's script, beside "A spot's opening".

## How this was done, and what was not checked

- Read: `AGENTS.md`, `docs/DESIGN.md` (rules for changes, the redesign sections from 24 Nov, the coverage page, back
  to low risk, Today's EA advice, the opening, the shared-list notes on in-app browsers), `docs/RESEARCH-WORKFLOW.md`,
  `docs/RESEARCH-RECOVERY-2026-10.md`, `docs/FORECAST-MAP-2026-11.md`, `docs/ROADMAP-2026-10.md` sections 3 and 5,
  `docs/ORGANISER-INTERVIEWS-2026-11.md`, `docs/AMBITION-PORTFOLIO-2026-11.md`, `docs/NEXT-RESEARCH-SHORTLIST-2026-11.md`,
  `docs/CLEAR-TIME-WORDING-2026-11.md`, `docs/SPOT-ADDITIONS-2026-11.md`, `docs/INLAND-RAIN-HISTORY-2026-11.md`,
  `docs/PARTNER-PROGRAMME-2026-11.md` (the ICO section), `push/README.md` ("Email alerts"), the ensemble rain D4 and
  company calibration A8 protocols in full, and the results of lead calibration B. A records search over competitor,
  market, feature-idea and usage documents was done by a helper agent and spot-checked.
- Live site, in the app's built-in browser at 375 px and desktop width, 21:00 to 21:40 UTC: home, the Serpentine, the
  Wharfe at Cromwheel, `coverage.html`, `/lab/`, `data/spots-lite.json`. Claude in Chrome was not reachable.
- **The outage.** At 21:52 UTC every path on swimsignal.co.uk returned GitHub Pages' "Site not found" (404, server
  GitHub.com), as did github.com/ethanbuckley/swimsignal, github.com/ethanbuckley and api.github.com/users/ethanbuckley
  to an anonymous request; `gh` answered 401. Inferred, not confirmed: the account is suspended, flagged or renamed. A
  private repository would stop Pages but would not hide the profile. Signing in at github.com would show which.
- Checked and dropped: "Today's official advice was not checked" shows at every bathing water in winter. It is
  decided: out of season the EA's panel still shows open incidents (`docs/DESIGN.md`, "Today's EA advice", 6 Oct note).
- Not checked: a real phone, a screen reader, Search Console, the reviews service's state, push in an in-app browser
  on a device, Resend's current terms, and this week's traffic (the count for 23 to 29 Nov is read on 30 Nov).
