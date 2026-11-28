# What SwimSignal could do next: ranked opportunities, December 2026

Written 28 November 2026 for Ethan, against main `a9e7291d` and the live site as issued at 20:53 UTC that day.
A proposal document. Nothing here was built, switched on, sent or run for release. No Open-Meteo call was made.

Marks used throughout:
- **[site]** I read it on https://swimsignal.co.uk on 28 Nov 2026, between 21:00 and 22:30 UTC.
- **[repo]** read from a file in this repository, named.
- **[count]** the private weekly analytics count, `swimsignal-private/measure/weekly.csv` and its weekly notes, written
  by the scheduled task from Cloudflare Web Analytics. I could not query Web Analytics myself (no token in this
  session), so the last week counted is 16 to 22 November.
- **[inferred]** my reasoning, not a measured fact.

Each item is also marked against `docs/DESIGN.md` and the research records: **new**, **already decided** (with where),
**already proposed** (with where, not yet decided), or **reversing** (with why).

## Top 5

1. **Alerts that reach readers who arrive from Facebook.** Switch on the email alerts that are built and off, put
   "Tell me when it is back to low risk" on the redesign's place page, and send that one by email too. Push has had
   1 subscriber every week for five weeks, and Facebook's in-app browser cannot take push at all. Mostly Ethan's
   switches; one small PR.
2. **Clear the calibration backlog, then decide on combined-v1.** Two scheduled reads are overdue (ensemble rain D4,
   due 21 Nov; company calibration A8, due 25 Nov). The live page says high warnings came true 388 times in 963
   (40%). combined-v1 beat production at eight of nine companies on a frozen backtest. One decision memo in
   December, with a United Utilities fallback.
3. **A page for each bathing water outside the forecast.** 759 beach and inland cards in England, Wales, Northern
   Ireland and the Republic already hold tested past-samples-by-rain lines, but they live folded inside one 1.1 MB
   page with no address of their own. Pages of their own could be found by search, linked from Facebook and saved.
4. **Drop the minute from the "should have passed by" time.** The spot page says "by Tuesday 20:42" from a travel
   speed the page itself labels a development result. Variant B in `docs/CLEAR-TIME-WORDING-2026-11.md` is written
   and waiting.
5. **Two faults on live pages.** A place with no reviews shows "Write a review" and, under it, "Reviews and notes are
   not being taken just now". The coverage page's opening still says only "use the official services", though 545
   UK cards and 220 Irish cards now carry rain lines. One small PR each.

The rest, ranked, are in the table below and described after it.

## What the evidence says about the site today

Established:
- **Audience is small and mostly arrives cold.** Weekly visits 164, 417, 115, 189, 166 for the five weeks from
  19 Oct to 22 Nov [count]. Facebook sent 69, 143, 5, 62, 55 of them; Google 9, 12, 9, 12, 22 [count]. In the week of
  16 Nov, 114 of 166 visits were to `/` and spot pages had 11 visits in all [count].
- **Almost nobody comes back through the tools built for it.** Push subscriptions: 1 in each of the five weeks.
  Reviews, visit notes and illness reports: 0 in each week [count]. Email alerts are built and off (`push/README.md`,
  "Email alerts"; `scripts/build_site.py:361`) [repo].
- **No organiser has been interviewed.** "No interview has been held" (`docs/ORGANISER-INTERVIEWS-2026-11.md`, top)
  [repo]. Spot requests filed: none (`docs/ROADMAP-2026-10.md`, rank 7) [repo].
- **The forecast over-warns at the top.** Ilkley's page: "Live, its chances run too high: 388 of 963 high warnings
  came true (40%)" [site]. In the lead calibration B window (18 Oct to 14 Nov), forecasts in the 0.4 bin came true
  0.352 of the time against a mean forecast of 0.445 (`docs/LEAD-CALIBRATION-B-TEST-2026-10.md`, Step 4) [repo].
- **The E. coli estimate has no live skill yet.** Live table: 39 samples at 27 sites, AUC 0.51, "skill": false
  (`data/spots-lite.json`, `ecoli_check.live`) [site]. That is a short window at the end of a season, not a verdict.
- **Wet weeks leave whole areas with no alternative.** Today: 27 of 133 places at low risk; Yorkshire 0 of 14, South
  West 0 of 17, Severn and the Welsh borders 0 of 8 [site]. Ilkley's page: "No listed place within 20 miles is at
  lower risk today" [site].
- **Search finds overflow pages more than spot pages.** The sitemap lists 1,413 overflow pages and 266 spot pages
  [site, sitemap.xml counted]. In the week of 16 Nov, `/overflow/WXW00164/` had 6 visits, more than any spot page
  [count].
- **The Research Lab is little read.** In the week of 16 Nov `/lab/` was among the paths with 1 visit [count].

Inferred:
- Retention is the binding limit. A forecast that is visited once after a Facebook post and never again cannot help
  anyone decide on a later day [inferred].
- Winter traffic is too thin to test anything about demand. Any test that counts sign-ups should start its clock when
  traffic rises, not on a fixed date [inferred].

## The ranked list

Effort: S is one PR, M two or three, L a project (as `docs/ROADMAP-2026-10.md` uses them). "Ethan" means a step only
Ethan can take (an account, a secret, a switch, an email).

| Rank | Opportunity | For | Kind | Effort | Blocked by | Mark |
|---|---|---|---|---|---|---|
| 1 | Alerts that reach Facebook readers: email on, back to low risk on the redesign and by email | Swimmer | Retention | S (+ Ethan) | Ethan: mail account, five secrets, ICO fee question | Already proposed (ALERTS-BY-EMAIL); port is new |
| 2 | Calibration backlog and a combined-v1 decision | Swimmer | Research | M | Nothing for the reads; the switch is Ethan's | Already scheduled; the memo is new |
| 3 | A page for each bathing water outside the forecast | Swimmer | Coverage, reach | M | Nothing | New |
| 4 | Clear time without the minute | Swimmer | Clarity, risk | S | Ethan picks the words | Already proposed |
| 5 | Two live-page faults | Swimmer | Clarity | S | Nothing | New |
| 6 | Thames stream warnings at 11 spots | Swimmer, organiser | Whether to get in | S to M | Nothing | Already proposed (shortlist rank 4) |
| 7 | DENSE: Yorkshire Water's four-a-week samples | Researcher, then swimmer | Research | M | Ethan: one email | Already proposed (portfolio rank 2) |
| 8 | Three organiser interviews before the 2027 events fill | Organiser | Organiser tools | S (Ethan's time) | Ethan: emails, employer check | Already proposed |
| 9 | Lower-risk alternatives where an area has none | Swimmer | Coverage | M | Open-Meteo headroom recount | New |
| 10 | Count what would show any of this worked | Ethan | Measurement | S | Ethan: the private scheduled task | Partly proposed |
| 11 | Lighter data on spot pages and the coverage page | Swimmer on a phone | Speed | S to M | A real-phone measurement first | New |
| 12 | Bloomin' Algae sightings at 16 lakes with no EA check | Swimmer | Whether to get in | S once licensed | Ethan: UKCEH email | Already proposed (shortlist rank 6) |

Blocked or owned elsewhere, not ranked: Scotland's trial switch and Gate B (other sessions); Wales inland forecast
(Dŵr Cymru gives no reuse terms); Scotland's coast (SEPA's terms forbid republishing its samples); Northern Ireland
spill forecasts (NI Water's data cannot be republished without permission); any inland forecast in the Republic
(Uisce Éireann publishes no spill data). See "Coverage gaps" below.

---

## 1. Alerts that reach readers who arrive from Facebook

**What it is.** Three switches and one small port, all on things already built:
1. Email alerts on (`push/src/email.js`, off until `MAIL_API_KEY`, `MAIL_HASH_KEY`, `EMAIL_FROM`, `WORKER_URL` and
   `DIPCAST_EMAIL_URL` are set; `push/README.md`, "Email alerts") [repo].
2. "Back to low risk" on (`DIPCAST_PUSH_CLEARS`; `docs/DESIGN.md`, "Back to low risk, asked for", 11 Nov) [repo].
3. Port the button "Tell me when it is back to low risk" to the redesign's place page. Today the redesign has only the
   consent sentence for it (`src/dipcast/site/preview/app.js:364`); no button is drawn there [repo, grep]. Since the
   redesign became the site on 24 Nov, the button exists only at `classic/` [inferred from the grep].
4. Offer "back to low risk" by email as well as push. The email route covers rises only today (`docs/AMBITION-PORTFOLIO-2026-11.md`,
   "ALERTS-BY-EMAIL") [repo].

**Who for.** A swimmer who reads a Facebook post about a high-risk river, taps through, and wants to know when it is
worth going. On a wet day that is most of them: today 106 of 133 places are not at low risk [site].

**Evidence.**
- 1 push subscriber in each of five weeks [count].
- Push needs the Home Screen app on an iPhone and cannot work in Facebook's or Instagram's in-app browser
  (`docs/DESIGN.md`, lines 1443 to 1449, as cited in the portfolio) [repo].
- Facebook sent 33% to 34% of visits in the weeks of 26 Oct and 16 Nov (143 of 417; 55 of 166) [count].
- The question a reader on a high-risk page has is "when can I go?". "Back to low risk" answers it with one message
  and then stops [inferred]. Ethan chose to build it on 11 Nov ("Yes, build it", `docs/DESIGN.md`) [repo].

**Data or model.** None new. The Worker stores a confirmed address and a hash; the build already writes
`data/alerts.json` [repo]. Within the mail service's free allowance of 100 emails a day, as the portfolio records
[repo]. No Open-Meteo call.

**Effort.** S for the port and the email route for "back to low risk" (one PR, with the Worker's tests). Ethan: about
two hours for the mail account, the secrets, and reading the privacy notice's email section [repo: portfolio].

**Risk.** Low for wording: every message already says "The forecast's level, not a test of the water" [repo]. The
real risk is a message that says "back to low risk" when the level falls for a reason the model cannot see, such as
an overflow that does not report. The redesign already says how many overflows upstream do not report [site]; the
message should carry the same count where it is above zero [new, inferred]. Legal: holding an email address raises
the ICO fee question, which is Ethan's (portfolio, "What needs Ethan", item 4) [repo].

**How we'd know.** The portfolio's stated test: 28 days, 5 or more confirmed addresses and at least 1 per 100
spot-page visits [repo]. One change I propose, before any data: start the 28-day clock in the first week that spot
pages pass 100 visits, not on the day it is switched on. At last week's 11 spot-page visits, 5 addresses in 4 weeks
would need about 1 visitor in 9 to sign up (5 out of 44), which would make a winter fail say nothing about demand
[inferred, arithmetic on count]. Second measure: "back to low risk" requests per 100 visits to places at high or very
high risk, from the Worker's own count.

---

## 2. Clear the calibration backlog, then decide on combined-v1

**What it is.** Research that changes what every swimmer is told, in three steps, none of them a new test:
1. Run the two overdue reads exactly as their documents state. Ensemble rain D4: window 23 Oct to 19 Nov, "Read on
   or after 21 Nov 2026"; its Results section says "None yet" (`docs/ENSEMBLE-RAIN-TEST-2026-11.md`) [repo]. Company
   calibration A8: "Read on or after Wednesday 25 November 2026"; Step 4 says "Not yet run"
   (`docs/COMPANY-CALIBRATION-TEST-2026-11.md`) [repo].
2. Keep the dated ones on their dates: option B on or after 2 Dec, live-status window 1 on 7 Dec, winter
   recalibration fit on or after 10 Dec (`docs/RESEARCH-RECOVERY-2026-10.md`, "Active or scheduled"; PR #781) [repo].
3. Then one decision memo for Ethan: should combined-v1 replace production at the eight companies where it passed,
   with United Utilities kept on production? Today the memo cannot be written honestly because the live-status input
   it uses has had no known status on any forecast since 27 Oct (PR #781 body: builds came up to 10 hours apart until
   `SELF_PACE` was set at 21:36 UTC on 28 Nov) [repo]. Write it after window 2 has data (window 2 opens from 6 Dec).

**Who for.** Every swimmer who reads a level. The level is set by this model at 98 of 133 places [repo:
`docs/FORECAST-MAP-2026-11.md`].

**Evidence.**
- Live high warnings came true 40% of the time (388 of 963) [site].
- combined-v1 on Jan to Aug 2026, frozen before scoring: lead 1, all nine companies, Brier 0.0307 against
  production's 0.0419, interval −0.0186 to −0.0054; it fails at United Utilities (`docs/RESEARCH-RECOVERY-2026-10.md`,
  combined candidate row) [repo]. This is the frozen-model backtest route the workflow allows for a limited forecast
  (`docs/RESEARCH-WORKFLOW.md`, "Routes to use") [repo].
- Lead calibration B failed all three conditions; today's map stays (`docs/LEAD-CALIBRATION-B-TEST-2026-10.md`, Step 4)
  [repo]. So a fix for over-warning has to come from the other routes [inferred].

**Data or model.** All on disk or published: `verification_live.csv`, the state release's `dipcast.duckdb`, the check
scripts named in each document [repo]. Reads use published files; no Open-Meteo call [repo, each protocol].

**Effort.** M: two read PRs now, the dated reads as they fall, one memo in December.

**Risk.** Running a read late is fine as long as its window and rules are not changed (`AGENTS.md`). The risk to a
swimmer comes only from a switch, which stays Ethan's. combined-v1 would need the United Utilities fallback the
register already names [repo].

**How we'd know.** On the accuracy page, the share of high warnings that came true moves toward the chance the
warning stated, at each company, over the 28 days after any switch. The 2027 primary stays as written.

---

## 3. A page for each bathing water outside the forecast

**What it is.** One plain page per card that the coverage page already holds: `beach/<id>/` (name to be decided),
with the card's own content. Rating and year, the latest sample with its date, past samples by rain, today's rain,
the overflows near or upstream with how many reported a spill in 48 hours (English coast only), the official link,
and the credit. No level, no forecast, no chance. Linked from the coverage page's rows, from "Every spot", and from
the place search on the home page ("Beaches, and waters in Wales, Scotland and Ireland that are not listed here").

**Who for.** Coastal swimmers and surfers, and swimmers in Wales, Northern Ireland and the Republic, who are most of
the UK's and Ireland's bathing waters [inferred].

**Evidence.**
- Cards: England's coast 404, Wales 112, Northern Ireland 33, Republic 210 (`docs/FORECAST-MAP-2026-11.md`, "Today")
  [repo]. The coverage page holds them in folded lists: 910 list rows in a page of 1,122,892 characters of HTML
  [site, measured in the browser].
- The lines on them are tested where the page says so: C1 passed on unseen seasons 2012 to 21; Wales and NI, and the
  Republic, passed the transfer tests (`docs/FORECAST-MAP-2026-11.md`, ranks 1 to 3) [repo].
- A windsurfer on Facebook (15 Nov) asked to compare her own beaches after a storm (`docs/DESIGN.md`, "The coverage
  page", 22 November note) [repo].
- Overflow pages, which are plain and one per address, already draw search visits that spot pages do not [count].
  A card inside a folded list cannot be linked, saved or found by a search for the beach's name [inferred].

**Data or model.** All on disk; the build already writes the card's lines [repo]. No new request, no Open-Meteo call.
Scottish beaches get a page with the rating and SEPA's link only, since SEPA's samples cannot be republished
(`docs/FORECAST-MAP-2026-11.md`, rank 4) [repo]. Northern Irish and Irish lines repeat what the coverage page already
publishes, with the same credits [inferred: no new licence question, since nothing new is shown; check each source's
credit line when building].

**Effort.** M. A page template, about 760 pages a build, sitemap entries, a test that no page carries a level word.

**Risk.** A beach page beside a river spot page could read as a forecast. The page needs the card's own fixed words
("Not a forecast", which the card already prints [site]) at the top, and no level colour (`docs/DESIGN.md`, Rules for
changes, rule 5) [repo]. Also, "One product in the bar" (`docs/DESIGN.md`, 6 Nov) is unaffected: these pages add no
bar entry [repo].

**How we'd know.** Google visits per week (9 to 22 today [count]) and visits to `beach/` paths in the weekly count,
read in June and August 2027, when beaches are searched for [inferred]. Kill rule, stated now: fewer than 50 visits to
beach pages in July 2027 means they are not worth their build time, and they fold back into the coverage page.

---

## 4. Clear time without the minute

**What it is.** Change "The spills upstream should have passed and died off by Tuesday 20:42" [site, Ilkley] to a
part of a day ("by about Tuesday evening"), and where an overflow is still discharging, lead with the condition.
This is variant B of `docs/CLEAR-TIME-WORDING-2026-11.md` [repo].

**Who for.** A swimmer deciding which day to go.

**Evidence.**
- The time comes from a travel speed the same page labels "Development result, on data already seen", "a fitted
  setting, not a measured speed" (Ilkley, "What each figure was tested on") [site].
- When a spill was running in 2024, it was still running 6 hours later 61% of the time
  (`docs/CLEAR-TIME-WORDING-2026-11.md`, citing `docs/SPILL-DURATION-TEST-2026-11.md`) [repo].
- A time to the minute reads as a tested prediction (the same document's own concern, 30 Oct) [repo]. That is the
  standing rule this project keeps: never tell a swimmer something untested as if tested.

**Data or model.** None. The number stays; only its precision on the page changes [repo].

**Effort.** S.

**Risk.** Lower than today's. The words should be checked in a comprehension session when one is held; none has been
("planned, not run", `docs/REVIEW-2026-11-12.md`) [repo].

**How we'd know.** In the first comprehension sessions, ask readers when they think the river will be fine. Count
how many give a time earlier than the page's.

**Mark.** Already proposed (prototype, 30 Oct), not decided. Reverses nothing in DESIGN.md that I found.

---

## 5. Two faults on live pages

**What it is.**
1. On a place with no reviews yet, "From swimmers" shows the "Know this spot?" tile with "Say what it's like today"
   and "Write a review", then the line "Reviews and notes are not being taken just now" [site, the Serpentine,
   checked in the page's markup]. The redesign adds that line whenever no element with class `rv-tile` exists
   (`src/dipcast/site/preview/app.js:1186`), but the invitation tile's class is `tile know` [repo]. So the refusal
   shows at every place that has no published review, which is every place [inferred from count: reviews 0 each week].
2. The coverage page opens with "For the coast, Wales, Scotland and Ireland, use the official services below" and
   ends "Links checked 3 October 2026" [site]. Its cards now carry past samples by rain and today's rain (507 matches
   for the rain lines in the page's text [site]), which the opening does not mention.

**Who for.** Any reader of a place's page; any coastal or Irish reader.

**Evidence.** As above, read on the live site.

**Data or model.** None.

**Effort.** S each.

**Risk.** None to swimmers. The coverage opening must keep "not a forecast" and the C1 limits
(`docs/FORECAST-MAP-2026-11.md`, rank 1: "Never a chance or a level") [repo].

**How we'd know.** A test that the refusal line and the invitation never show together; a test that the coverage
opening names the lines its cards print.

**Mark.** New. The words of the coverage page were decided on 3 Oct (`docs/DESIGN.md`, "The coverage page"); adding a
sentence about the new lines extends that decision and reverses nothing.

---

## 6. Thames stream warnings at 11 spots

**What it is.** The EA's River Thames conditions (stream warnings by lock reach) as a dated reading on the 11 listed
Thames spots, beside the river state, never part of the level. Proposed in `docs/NEXT-RESEARCH-SHORTLIST-2026-11.md`,
rank 4 and option C [repo].

**Who for.** Swimmers and organisers on the Thames. The weekly count's Thames Valley spot pages were the most
visited area in the week of 16 Nov (5 visits) [count]. Henley's course briefing is drafted
(`docs/COURSE-BRIEFING-HENLEY-2026-11.md`) [repo].

**Evidence.** Feed probed on 24 Nov: 45 reaches, 2 at "Yellow caution: stream increasing", OGL, no archive [repo:
shortlist]. A fast stream is a reason not to get in that the sewage level does not cover [inferred].

**Data or model.** Exists, one request per build, no Open-Meteo call [repo: shortlist]. No archive, so start a 60-day
log the day it ships.

**Effort.** S to M (a lock-name table, the reading, the log).

**Risk.** A missing or stale reading must say so, not read as "no warning", as the forecast's own stale notice does
from 8 hours (`docs/DESIGN.md`, "A redesign kept as a preview", the kept list) [repo].

**How we'd know.** The log shows how often a warning is up on a day the sewage level is low; if never in 60 days of
winter, the line is not worth its space [inferred].

---

## 7. DENSE: Yorkshire Water's four-a-week samples

**What it is.** Score the issued E. coli chance against Yorkshire Water's dense lab samples at listed river spots,
May to September 2027. Statement drafted. `docs/AMBITION-PORTFOLIO-2026-11.md`, rank 2 [repo].

**Who for.** Researchers first; swimmers in Yorkshire if it passes.

**Evidence.** The live E. coli table has 39 samples at 27 sites [site]: too few to tell skill from noise. Four samples
a week at a few spots would give hundreds a season [inferred]. Yorkshire is also where today's levels are worst
(0 of 14 low) [site]. The shortlist's sentinel idea (rank 5) and time-of-day question (rank 7) also wait on this
source [repo].

**Data or model.** The data is Yorkshire Water's; the email is drafted and unsent [repo: portfolio, "What needs Ethan"].
Stop rule already stated: no release or reply by 1 Mar 2027 [repo].

**Effort.** M once the data arrives.

**Risk.** None to swimmers until a result passes. Yorkshire Water's own forecasting partner makes it a competitor
too (portfolio) [repo].

**How we'd know.** The portfolio's own test.

---

## 8. Three organiser interviews before the 2027 events fill

**What it is.** No new tool. The organiser tools are built: the sites view, the decision record, date alerts, signs,
`demo.html` (`docs/ORGANISER-INTERVIEWS-2026-11.md`, section 1) [repo]. What is missing is anyone using them. Hold
three of the ten planned interviews, with event organisers first, because 2027 event risk assessments are written
in the spring [inferred]. Take the "since your sample" mock-up (shortlist rank 3) to them as the one new thing.

**Who for.** Event organisers and centres.

**Evidence.** 0 interviews, 0 commitments [repo]. British Triathlon's guidance asks organisers to know when overflows
spill (`docs/ORGANISER-INTERVIEWS-2026-11.md`, section 2) [repo].

**Data or model.** None.

**Effort.** Ethan's time: emails, three calls, notes. The employer check comes first (the pivot plan's phase 0) [repo].

**Risk.** None to swimmers. The interview rules (routine first, no price unless asked) are written [repo].

**How we'd know.** Section 6 of the interviews document: completed planning journeys, and written commitments by its
definition [repo].

**Mark.** Already proposed. Building more organiser features before an interview would repeat what the 12 Nov review
warned against ("Nothing should be added to the swimmer's site until something is removed or folded", as quoted in
the portfolio) [repo].

---

## 9. Lower-risk alternatives where an area has none

**What it is.** A one-off count, then targeted additions. For each listed place, on each day of the 2026 live record,
was there a listed place within 20 miles at lower risk? Where the answer is "rarely", look for a swim place on another
river or a lake with fewer overflows upstream, by the access and evidence rules in `docs/SPOT-ADDITIONS-2026-11.md`.

**Who for.** Swimmers in Yorkshire, the South West and the Welsh borders.

**Evidence.** Today, 0 of 14 Yorkshire places, 0 of 17 in the South West and 0 of 8 on the Severn and Welsh borders
are at low risk [site]. Ilkley: "No listed place within 20 miles is at lower risk today" [site]. "Lower risk nearby"
is a decided feature (`docs/DESIGN.md`, "Lower risk nearby never offers a spot at high or very high risk", 11 Nov)
[repo]; it has nothing to offer on such days.

**Data or model.** The count uses the forecast log [repo, inferred: `forecast_points` in the state database]. New
places cost Open-Meteo calls. On 31 Oct the busiest day used 6,827 calls, leaving about 2,170 of the 9,000 ration; the
rule is busiest recent day plus new spots' cost under 8,500 (`docs/SPOT-ADDITIONS-2026-11.md`) [repo]. `SELF_PACE`
was set on 28 Nov and may add builds (PR #781) [repo]; recount the ledger before planning any addition [inferred].
Places in Wales cannot be added to the forecast (Dŵr Cymru) [repo].

**Effort.** M: the count is S; each batch of places is a PR.

**Risk.** A new place with few overflows upstream may read low because its overflows do not report. Each addition
shows its reporting count, as every place does [site].

**How we'd know.** The count repeated after additions: the share of wet days with a lower-risk option within 20 miles,
per area.

---

## 10. Count what would show any of this worked

**What it is.** Add columns to the private weekly count: confirmed email addresses, "back to low risk" requests,
visits to beach pages if item 3 ships, and visits to `/record.html`, `/sites.html` and `/demo.html` (the organiser
interviews already ask for the last three: `docs/ORGANISER-INTERVIEWS-2026-11.md`, section 6) [repo].

**Who for.** Ethan, to decide what to keep.

**Evidence.** The weekly count already records push subscriptions, reviews and plan and saved visits [count]. None
of the newer features has a column [count].

**Data or model.** The Worker's own counts and Web Analytics paths. Web Analytics samples adaptively; keep the same
query shape and quote `sampleSize` (`docs/ORGANISER-INTERVIEWS-2026-11.md`, section 6) [repo].

**Effort.** S, in the private scheduled task, which is Ethan's to change [repo].

**Risk.** None.

**How we'd know.** The columns exist and are read each Monday.

---

## 11. Lighter data on spot pages and the coverage page

**What it is.** Measure first on a mid-range phone; then, if it matters, give a place's page only what it needs.

**Evidence.** On the Serpentine's page at 375 px: 38 requests, about 1.9 MB of decoded files, the largest
`data/spots-lite.json` at 823 KB decoded (85 KB gzipped on the wire) [site, measured]. The coverage page is
1,122,892 characters of HTML [site]. Page heights are already down: the Serpentine's page is 5,824 px at 375 px wide
and 1,018 words [site], against the old page's 8,739 px at Ilkley (`docs/DESIGN.md`, 24 Nov) [repo]. On a desktop
connection the spot page reached DOMContentLoaded at 846 ms [site]. I have no phone measurement.

**Who for.** A swimmer opening a page at the water's edge on a weak signal [inferred].

**Data or model.** None.

**Effort.** S to measure (the headless recipe in Claude's memory; Lighthouse with added latency, as
`reference-lighthouse-local-latency` notes). M to split the data if needed.

**Risk.** None. The offline copy keeps the last forecast; any split must keep it working (`docs/DESIGN.md`, "A page
for each place, written by the build") [repo].

**How we'd know.** Largest contentful paint on a throttled phone profile before and after. If it is already under
2.5 s, close the item.

**Mark.** New. Lower ranked because nothing measured shows a problem.

---

## 12. Bloomin' Algae sightings at 16 lakes with no EA check

**What it is.** Dated public algae reports beside the lake's page, labelled by verification category, never part of
the level. `docs/NEXT-RESEARCH-SHORTLIST-2026-11.md`, rank 6 [repo].

**Who for.** Lake swimmers, May to October.

**Evidence.** Coverage measured: 16 lakes with no EA check [repo: shortlist]. The coverage page already sends readers
to the map [site].

**Data or model.** The CSV states no licence. Blocked on Ethan's drafted email to UKCEH [repo].

**Effort.** S once licensed.

**Risk.** A report is not a confirmed bloom, and no report is not an absence (the coverage page's own words) [site].

**How we'd know.** Lake page visits in July and August 2027 that open the line.

---

## Coverage gaps, and why they stay gaps

| Water | Places | Status | What would open it |
|---|---|---|---|
| Wales inland | 4 bathing waters, plus rivers | Rain beside past samples live (#774); no forecast | Dŵr Cymru's reuse terms (asked 1 Oct 2026; `docs/ROADMAP-2026-10.md`, rank 12) |
| Scotland inland | 12 trial spots | Built, behind `DIPCAST_SCOTLAND_TRIAL` | Ethan's switch; Gate B in February (other sessions own this) |
| Scotland coast | 90 | Rating and SEPA's link | SEPA's permission to republish samples |
| Northern Ireland | 33 cards | Past samples by rain live | NI Water's permission for spill data |
| Republic of Ireland inland | 14 inland cards with a 900 line | Past samples by rain, not tested (#769) | Uisce Éireann publishes no spill data: no route to a spill forecast |
| England, 35 places with no daily level | 15 rivers, 20 lakes | Rain word at the 15 rivers (#763); lake word from 1 May 2027 at 5 of the lakes (#767); the other lake spots get nothing, since the test covered only lake bathing waters | Nothing more without a test |

All rows from `docs/FORECAST-MAP-2026-11.md` and the register [repo].

## What I would not do now

- **More Research Lab exhibits.** The Lab had 1 visit in the week of 16 Nov [count]. Eight exist [site]. More Lab work
  should follow a tested result that changes a page, not lead it [inferred].
- **A native app or a Wallet pass.** "Not now" (`docs/ROADMAP-2026-10.md`, rank 20) [repo]. Email does the job push
  cannot, for no fee.
- **A paid personal tier.** Decided against for 2027 (`docs/SWIM-TOGETHER-2026-10.md`, as the records digest found)
  [repo].
- **Social and club features (check-ins, messaging, club pages).** Parked (`docs/SWIM-TOGETHER-2026-10.md`) [repo];
  reviews and notes have had 0 entries a week [count].
- **A new coastal forecast before the C1 shadow is read.** The 2027 shadow is built and read after 15 Oct 2027
  (`docs/COASTAL-C1-SHADOW-2027.md`) [repo]. A coastal level now would claim more than C1 tested.

## Changes this proposes to other records (not made here)

Other sessions are editing these files, so I list the changes instead of making them.

**Research register (`docs/RESEARCH-RECOVERY-2026-10.md`), "Active or scheduled":**
- Ensemble rain D4: add "Read overdue since 21 Nov 2026; not run as of 28 Nov" and the PR that runs it.
- Company calibration A8: the same, "since 25 Nov".
- Live-status: add "No forecast had a known status from 27 Oct to 28 Nov (PR #781); window 2 from 6 Dec".
- ALERTS-BY-EMAIL (ambition portfolio rank 4): add the proposed start rule (clock starts in the first week spot pages
  pass 100 visits), if Ethan accepts it before the switch.

**Research catalogue (`data/research/research_catalogue.v1.json`):** nothing until a read runs.

**`docs/DESIGN.md`:**
- "Ported: ..." sections: a new one for "Back to low risk" on the redesign's place page, if item 1 is built.
- "The coverage page (3 October 2026)": one sentence for the rain lines in the opening; and a section for beach pages
  if item 3 is built.
- A note under "Swimmers' reviews" or "Ported: reviews, notes on a visit and reports of illness": the refusal line
  shows only when the reviews service did not answer.
- If item 4 is taken: the clear-time words, marked as reversing the minute-precise time first written for the Right
  now tile (`levels.js`, `clearWords`).

## How this was done, and what was not checked

- Read: `AGENTS.md`, `docs/DESIGN.md` (rules for changes, the redesign sections from 24 Nov, the coverage page,
  back to low risk, Today's EA advice), `docs/RESEARCH-WORKFLOW.md`, `docs/RESEARCH-RECOVERY-2026-10.md`,
  `docs/FORECAST-MAP-2026-11.md`, `docs/ROADMAP-2026-10.md` sections 3 and 5, `docs/ORGANISER-INTERVIEWS-2026-11.md`,
  `docs/AMBITION-PORTFOLIO-2026-11.md`, `docs/NEXT-RESEARCH-SHORTLIST-2026-11.md`, `docs/CLEAR-TIME-WORDING-2026-11.md`,
  `docs/SPOT-ADDITIONS-2026-11.md`, and the results sections of the lead calibration B, company calibration A8,
  ensemble rain D4 and winter recalibration documents. A records search over competitor, market, feature-idea and
  usage documents was done by a helper agent and spot-checked.
- Live site, in the app's built-in browser at 375 px and desktop width: home, the Serpentine, the Wharfe at Cromwheel,
  `coverage.html`, `/lab/`, and `data/spots-lite.json`. Claude in Chrome was not reachable this session.
- One thing I checked and dropped: "Today's official advice was not checked" shows at every bathing water in winter.
  I first read it as a fault. It is decided: out of season the EA's panel still shows open incidents
  (`docs/DESIGN.md`, "Today's EA advice", 6 Oct note), so the line stays.
- Not checked: a real phone, a screen reader, Search Console (I have no access), the reviews service's own state, and
  this week's traffic (the count for 23 to 29 Nov is read on 30 Nov).
