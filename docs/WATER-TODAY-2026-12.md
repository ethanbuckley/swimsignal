# Water Today: a national page of reported conditions (December 2026)

A prototype of a public page that says what England's storm overflows, rivers and rain gauges are reporting. It covers
the country, 10 river basin districts and 90 catchments, and links to the swimming places in each. Nothing is on the
live site, nothing was sent to anyone and nothing was spent.

- Page and data: `prototypes/water-today-2026-12/` ([how to open and rebuild it](../prototypes/water-today-2026-12/README.md)).
- Builder: `scripts/water_today/`. The counting rules are in `rules.py`, the words in `briefing.py`.
- Tests: `tests/test_water_today.py` and `tests/browser_water_today.mjs`.

**In short.** The figures hold up and the page is ready to look at. It is not ready to publish. The three things in the
way of the live page are under "Release assessment". A fixed weekly page is closer: it is built, with checks that stop it
showing old data, and is also unpublished.

## What the page shows

The snapshot is 21 December 2026. Overflows were read at 21:08, rivers at 22:39, and rain is for the whole of 20 December.

| Asked for | On the page | Figure in the snapshot |
|---|---|---|
| Active discharges | Yes | 527 of 13,907 overflows with a current reading |
| New and ended events | Yes, as overflows | Began at 1,556 and ended at 1,423 of 13,957 read in 24 hours |
| Coverage and freshness | Yes, for each company's feed | 307 of 14,214 overflows had no current reading |
| Regional rainfall | Yes | Middle gauge 1.1 mm, wettest 32.6 mm, 835 gauges |
| River levels and changes | Yes | 35 of 2,051 above typical range. 253 rising, 183 falling |
| Bathing-water incidents | **No count.** A notice says why | Could not be read in full for any nation |
| Recent lab sampling | Dates and coverage only | Newest: England 28 September, Wales 18 September, Northern Ireland 24 November |
| Historical comparisons | Two ways | 7 days against the 7 before; annual returns for 2021 to 2025 |
| National map | Yes, three layers and a 7-day replay | |
| Automatic briefing | Daily, weekly and one for each district | |

England only, because the nine English feeds are the ones with a stated licence for this use. Scottish Water publishes a
live feed, but the source inventory does not name a licence for it. Welsh overflows and Scottish and Irish samples are
left out and the page says so.

## Rules that decide the figures

1. **Overflows are counted, not events.** A feed holds only each overflow's latest event. A count of events depends on
   how often the feed is read. A count of overflows with at least one discharge does so much less.
2. **Every figure has a denominator.** The denominator of a count is the overflows that could have been in it. For "now"
   that is a current reading. For 24 hours it is a current reading on that day or the day before. For the two weeks it is
   a current reading on all of the last 15 days, so both weeks count the same 13,688 overflows.
3. **Repeats are joined.** Start times at one overflow within 5 seconds of each other are one discharge.
4. **An unread list is never a zero.** The notices have no count field at all, and a test keeps it that way.
5. **No area is ranked.** Districts are in name order. Below 90% current readings, no share is given.
6. **No company has a discharge figure, and no list names an overflow.** Companies appear only in the table of feed
   health. Lists give the receiving water and the catchment.
7. **The words are fixed templates.** No language model writes any of them. A test checks that every number in all the
   briefings is one of the figures that sentence says it uses.

"Discharging" is what a monitor reported. The page, the reports and each copied briefing say that a count is not a measure of
how much was discharged, what is in the water, or contamination, and is not swimming advice.

## The fixed weekly page

`scripts/water_today/weekly.py` makes one page for one Monday to Sunday, in UK days, kept at its own address. The first is
`prototypes/water-today-2026-12/weekly/2026-12-20/`. In that week a discharge began at 3,844 of 13,696 overflows, against 1,545 of the
same overflows in the week before. It needs only the overflow history the site already saves, so it has no rain, rivers or notices.

**Decided (Ethan, 21 December 2026):** the page may list the latest discharges by river, without naming the overflow or the company, once
automatic checks stop it showing old data. The list has 2,376 rows, one for each river in each catchment, newest first. Text about
the pipe ("via public sewer") is removed from river names, and a name that mentions the works or the overflow is not used.

**The page is not made at all if any of these is true.** It names the reason and writes nothing.

| Check | Limit |
|---|---|
| The week is not over, or ended too long ago | 7 days |
| A company's feed was not read again after the week ended, so late times could be missing | 12 hours |
| A company's feed was last read too long before the page is made | 6 hours |
| A gap between readings of a company's feed, in either week | 6 hours |
| A company has too few overflows with a current reading, on any day of either week or at the last reading. This catches a feed that answers but has frozen | under 90% |
| Fewer than nine companies, or a time in the future | |

**The page also checks its own age.** The list is hidden in the file as written. The page shows it only from the end of the week until
9 days later. With an old copy or no JavaScript, the list stays hidden and the week's totals stay, marked as an older week. The check
relies on the reader's own clock. `rivers.csv` beside it does not expire, and the page does not link to it.

**A written week is fixed.** Building it again with other figures fails unless the change is described. The description is then printed on the page.

The limits are my choices, set before any reader has used the page. All nine feeds passed on 21 December. How often a real week would fail is not known.

## Problems found in the data

| Problem | Size | What the builder does |
|---|---|---|
| One discharge written with two start times | 15,195 of 141,880 start times since September | Joins them |
| No end time, because the next discharge replaced it in the feed | 3,739 of 16,907 discharges in 7 days | Says "End not reported". "Ended" counts are more likely to be low than "began" counts |
| Offline monitors keep their old start time for weeks | Added about 65 to 105 overflows an hour to the first version of the replay | Ends a discharge at the last poll that showed it running |
| Last report "discharging", but the record stopped updating | 4 overflows | Leaves them out of "now" and says so |
| Discharging for over 7 days | 10 overflows | Counts them, and says some may be a stuck monitor |
| Late or missed polls | 227 polls in 14 days, longest gap 3.1 hours | Shows the number of polls for each day |
| Network size changes | 14,199 overflows on 5 October, 14,214 now | Shows both. The week comparison uses one fixed set |
| South West Water gave no event times before 4 October | | The daily series starts on 5 October |
| River gauges with impossible readings | 5, one at -27.61 m with a range of 0.39 to 0.45 m | Leaves out readings far below the range |

## Checks

- **Recount.** Separate SQL on the raw history gave 1,567 overflows for "began" and 1,429 for "ended". The page has 1,556
  and 1,423 because it takes out overflows with no current reading. 531 overflows had the status "discharging", which is
  the page's 527 and the 4 out-of-date ones.
- **Against the live site.** Its own file from 21:31, 23 minutes later, had 517 discharging. The page has 527.
- **The replay.** Compared with what the feeds showed at 118 polls in the week, the rebuilt count is typically 3.7% out
  and at most 32.7%. It is higher at 75 of the 118. Neither is the truth. The replay knows of discharges reported late,
  and a poll knows of ones the feed later replaced. The page states both figures.
- **Places.** 99.3% of 11,544 overflows with an official water-body code fall in the same catchment by position, and 99.9%
  in the same district. Two overflows fall in none.
- **Annual returns.** The totals match the published ones: 301,091 for 2022, 464,056 for 2023, 450,398 for 2024.
- **The week.** Separate SQL gave the same three figures: 13,696, 3,844 and 1,545.
- **Feed text.** Names from the feeds are escaped before they reach the page. A test puts markup into every kind of name and fails if any of it is
  read as HTML. I removed one escape to confirm that it does fail. Names that start like a formula are made safe in the downloads.
- **Browser.** 164 checks at 390, 768 and 1440 pixels in Chrome, 138 of them on the main page: no script error, no request, no sideways scroll, each district's
  map count equal to its table figure, menus, replay, keyboard, definitions, both downloads. I also looked at the printed page.
- **Not checked:** Safari, Firefox, a screen reader, measured colour contrast, and whether readers understand it.

## Release assessment

**The live page is not ready for the public.** These three have to be settled first.

1. **Official notices.** A national page with no bathing notices has a hole in the part that matters most to a swimmer.
   It says so plainly, but the better answer is access. The Environment Agency's and the Irish EPA's services refuse the site's
   requests. Asking them is Ethan's step (`docs/OFFICIAL-ADVICE-SOURCES-2026-12.md`, #1103).
2. **It does not update.** A live version needs a build step and a stop rule. If a feed is more than a few hours old, the
   headline must give the age or disappear. Neither exists yet.
3. **The rain file is large.** One day of the Agency's readings is 63 MB. Once a day is affordable, but not in the 30-minute build. Rain and the
   24-hour river change would come from a separate daily job, or from readings collected through the day.

The list of latest discharges is agreed for the weekly page only. It stays in this prototype of the live page, but publishing it there is a separate
decision. A reader could still match a river and a time to one overflow by using a company's own map.

**Smaller limits, stated on the page**

- The history is 11 weeks long. There is no "usual for December", and the page never says a day is high or low for the season.
- A river's typical range is one range for the year, so more rivers may be above it in winter without that being unusual.
- Rain gauges are not evenly spread. The middle gauge is not average rainfall.
- Annual returns use the Agency's 12 and 24 hour counting rule. They cannot be set beside the live figures.

**Risk of misuse.** The headline number is easy to quote alone. The copied text therefore carries its time, denominator,
definitions, caveat and credit. A picture of the map carries none of that, so a share image needs them drawn in.

**Licences.** Overflow feeds are CC BY 4.0. Environment Agency levels, rain, catchments and annual returns, and the ONS outline,
are under the Open Government Licence. The credits are in the footer. The page uses no Open-Meteo data, so its non-commercial
term does not apply. SEPA's terms do not allow republishing, so no Scottish result is shown.

## Daily and weekly reports

Two samples are in `prototypes/water-today-2026-12/reports/`. What I would and would not offer:

| Option | For | Cost | View |
|---|---|---|---|
| A dated page for each week, kept for good, with its data file | Journalists, who need a link that does not change | One build a week, no new data | **Do first.** It has the fairest comparison: the same overflows in both weeks |
| The daily briefing as text to copy | Local groups, social posts | None beyond the page | With the live page |
| A district or catchment report | Rivers trusts, swimming groups | None beyond the page. The words exist for districts | Second |
| A share image | Social posts | Small. Needs caveat and time in the image | After the wording is tested |
| Email or feed | Regular readers | An email account and sign-up duties | Later. A web feed is free and comes first |
| A league table of companies or areas | | | **No.** Networks, rainfall and coverage differ |

The weekly page has a corrections section and a rule for late data. I suggest building it on the Tuesday for the week to Sunday.

## Design notes (`docs/DESIGN.md`)

- **Already decided, followed:** the Figtree typeface; overflows not named as a national list (19 November 2026); measured, reported
  and forecast kept apart; an unread source is never "none".
- **New:** a national page with a dark map stage under a wave edge, in the style of the Waterline direction, which is itself not yet live;
  river basin districts as the unit for England; the 7-day chart as its own time slider; a "How this is counted" control on each figure.
- **Reverses:** nothing.

## If it goes ahead

1. Ethan looks at the weekly page.
2. Run the weekly build by hand for three or four weeks without publishing, to see how often the checks refuse a week.
3. The live page, once the stop rule for old data exists and the Waterline design is live.
4. Scotland's overflows, if Scottish Water's licence is confirmed.
