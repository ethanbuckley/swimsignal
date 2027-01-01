# Monitoring the live site, in launch week and after

24 December is the rehearsal. 25 to 28 December are the live days. The checks cost nothing: the repository is
public, so GitHub Actions minutes are free. The monitor keeps running after 28 December, less often (Ethan, 23 December).
The alerts keep the name "Launch monitor".

## How it works

`monitoring/launch_monitor.py` runs in `.github/workflows/launch-monitor.yml`.

- **24 to 28 December.** One job runs a round about every 15 minutes and then starts the next job.
- **Any other time.** One round runs after each site build, whether it passed or failed. Builds are asked for about
  every three hours, and every half hour once the forecast is over 2.5 hours old, so a site that stops updating is
  still checked. If no build starts at all, GitHub's schedule is the fallback. It has started the site build's own
  half-hourly schedule about every 5 hours (the middle gap since September; 1 in 10 was over 8.6 hours), so an alert
  could then come many hours late.

It sends plain GET requests and runs no page script, so it adds nothing
to the visit counts.

A failed check is run again two minutes later. If it fails twice, the job opens a GitHub issue called
"Launch monitor: <check>" that mentions and is assigned to Ethan. It opens no second issue while that one is open.
When the check passes twice, it comments "recovered" and closes the issue. The issues are public.

| Check | What fails it |
|---|---|
| homepage | no answer, or a page under 10,000 characters |
| search | a search file missing, under 140 places with a forecast, or under 850 other official waters |
| place pages | Cromwheel, Rydal Water, Frensham Great Pond or Rowardennan missing or without its name |
| forecast age | the forecast or the alerts file over 6 hours old, over 5 failed forecasts, or a past first day |
| overflow feeds | a company feed down or short (outside launch week, only when the build before had it too), or over 20 stale river gauges |
| overflow polls | the feeds were last read over 4.5 hours ago. Builds read them at most about 3.25 hours apart. A gap over 8 hours stops the forecast using live readings for a week. A check runs after a build or on GitHub's own schedule, which can be up to about 8 hours apart, so if builds stop entirely the alert may come late. Added 31 December 2026 |
| live status | the forecast uses live readings at under 60% of the overflows that report them: after a pause of over 8 hours in site builds this lasts up to seven days |
| live status: (company) | one company's readings are used at under three quarters of its usual share of overflows. A stale feed alerts once it is over 12 hours old. Added 31 December 2026 |
| official warnings | a notice in `data/advisories/approved.json` missing from the data or from its page |
| beach waves | Hove's page has no waves by the hour, or they have all passed |
| data: sea temperature | the daily file is missing, over 30 hours old at the last build, or shown at under 330 of 368 beaches. The site drops it at 48 hours |
| data: Irish EPA | the build could not read the EPA's restrictions, its list of waters was last read over 30 hours ago, or no Irish water is listed. The pages are removed 30 days after the list was last read |
| data: Scottish bathing waters, data: Northern Irish bathing waters | the list is empty or over 30 hours old |
| data: water samples | river and lake samples, or beach samples, last read over 36 hours ago |
| data: rain forecast | over 5 places without rain for today, over 100 weather squares on an older forecast with the oldest past 6 hours, or over a third of the click-anywhere map without rain |
| data: soil moisture | over a tenth of river places had none for the E. coli estimate |
| data: river readings | under 70 places with a river level (usually about 98), or flood alerts not checked at over half the places |
| data: weather and waves | Rydal Water's hourly weather over 12 hours old, or Hove's waves from a forecast two days old |
| data: forecast archive | the build could not save the day's forecasts for later scoring |
| forecast log copy | the copy of the forecast log on the `state` release is over 30 hours old or missing, the last publish failed, or a file there is over 1.6 GB (the limit is 2 GiB). To get the state back: `python scripts/state_release.py restore DIR` |
| links and assets | in launch week once a day after 07:00 UTC, else every round: a link or file on the main and example pages that does not load |

Six hours is the limit for the forecast because builds are asked for about every three hours. The checks read
those files every 15 minutes in launch week, but the values only change when the site builds.

The "data:" checks watch sources that can stop while the site goes on building. The pages then show a rougher figure
or leave a line out, so nothing looks broken. Each has its own alert, so one that stays open hides no other.
When the homepage or `data/spots.json` cannot be downloaded they are not checked, because "homepage" or "forecast age"
already alerts.

**Not checked:** satellite pictures (they follow their own publication dates), the Environment Agency's and Natural
Resources Wales's bathing water lists and advice (known to refuse GitHub's machines, so an alert would never close),
official notices waiting for their next check by hand, pages in a real
browser or phone, push and email alerts, and whether a forecast is right.

**The visit counter** is checked by hand, from Ethan's Mac, because reading it needs `READ_TOKEN`, which stays
there. Once a day, with `ACTIONS_URL` and `ACTIONS_READ_TOKEN` set in the shell:

    python3 monitoring/launch_monitor.py --only "visit counter"

It reports when the day has used 80% of its writes or reached the limit. A capped day's totals are a minimum.
Saving and sharing still work when the counter is full.

## Limits of the alerts

- GitHub sends the email or phone notification according to Ethan's notification settings.
- The monitor and the site both run on GitHub. If GitHub is down, the monitor may be too. In launch
  week a scheduled Claude task runs the same checks from elsewhere every few hours. After it, nothing outside GitHub does.
- If a job dies, the schedule restarts it, but GitHub can start a schedule hours late.

## If something is wrong

1. **Stop promotion.** Nothing posts on its own (`docs/AUTOPOST.md`: posting is off). Post nothing new, and pause
   or delete anything scheduled by hand in Meta Business Suite or LinkedIn.
2. **Look.** Open the page on a phone and read the newest site build in the Actions tab.
3. **Old forecast or a failed build.** Run it again: `gh workflow run site.yml`. Builds take up to about 25 minutes.
4. **A new feature shows something wrong.** If it has a switch in `switches.toml`, set its line to `""` by pull request
   and merge it. The push to main rebuilds the site. A repository variable works only for a switch that
   `.github/workflows/site.yml` passes to the build. Of those on now that is `DIPCAST_LIVE_STATUS` alone:
   `gh variable set DIPCAST_LIVE_STATUS --body 0`, then run the build.
5. **A change broke the site.** Revert its merge on a branch, open a pull request and merge it:
   `git revert -m 1 <merge commit>`. The push to main rebuilds the site. If git reports a conflict, a later change
   touched the same lines: run `git revert --abort`, then revert the later merge first, or fix the fault directly.
   Put `[urgent]` in the merge's title. A full build otherwise waits until 6 minutes after the last one's build step
   (`scripts/build_gap.py`). On a manual run, tick "urgent" instead. The variable `BUILD_GAP_MIN` set to 0 turns the wait off.
6. **A warning is missing.** Add or restore its line in `data/advisories/approved.json` by pull request. Never
   remove a warning because it is old or its source cannot be reached.
7. **Wrong information with no switch.** There is no switch that hides one place or one figure. Revert the change
   that brought it in, or merge a fix.
8. **Say so.** If people may have seen wrong water information, put a short dated correction where the post was.

Steps 4 to 7 change the live site, so they are Ethan's decision.

## Stopping the monitor

In the Actions tab, open "Launch monitor", choose "Disable workflow" and cancel the running job.
