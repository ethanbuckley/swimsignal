# Spills whose monitor went offline

25 December 2026. Not live until Ethan says yes. Replay: `scripts/measure_offline_spills.py`. Figures:
`OFFLINE-SPILLS-2026-12-summary.json`.

## The fault

Right now's level counts a spill while it runs, then until 48 hours after its water has passed. It read the end of a spill
from `latest_event_end` alone. A monitor that goes offline during a spill gives a start and no end. At the next build the
spill was neither running nor ended, so it left the level at once. The level then read lower than the site's own rule gives.

Seen live in the build of 22:39 UTC on 25 December. Galloper Pool pumping station (UUP00769) reported a spill from 00:26 and
went offline at 00:28. It carries a weight of 0.111 at Devil's Bridge, 47 hours downstream. The page said moderate (0.324).
With the spill counted it is 0.40, where high starts.

## The rule

A spill with a start and no end, that the feed no longer gives as running, is taken to have ended **when it was last known to
be running**: the last poll that saw it discharging, or its start where no poll did (`transport.spill_end`). After that it is
treated as any other finished spill. An end dated before the start belongs to an earlier spill and is not used.

- **How long it counts.** Until 48 hours after its water has passed the place, as any spill does. In full until the water has
  passed, then for less as bacteria die off.
- **It cannot stay stuck.** The time is fixed in the past, whatever the monitor does next, so the level can only fall.
  `tests/test_offline_spills.py` steps through 60 hours, and checks monitors offline for 90 and 300 days add nothing.
- **Not `status_start`.** United Utilities stamps a new one each time a monitor drops out or comes back, which would make
  a spill from months ago look new.
- **Not "still running".** That would hold a level up for as long as a monitor stays offline.
- **A feed that is down is unchanged.** There the company's whole feed failed, and a spill running then is still held.

The spill may have run on unseen, so this can still give too little. It may also not have been a spill (below).

It also covers a monitor that comes back as "not discharging" with no end given. Otherwise a spill would count while its
monitor was offline and vanish when it returned. That form was measured before (`MISSING-EVENT-END-2026-10.md`) and left
alone on 12 November because it moved under 1% of levels. This one is under 1% too: see the next section.

## What it would have changed

A replay of the saved builds from 17 October (the last change to the model's weights) to 25 December: 746 builds, 91 places,
71,454 results (one place at one build). Results where the replay does not give the risk the site gave, to 0.005, are left
out: 68,917 remain.

| | Offline monitors only | The rule as written |
|---|---|---|
| Right-now risk higher | 434 | 722 |
| Right-now level higher | 66 | 75 (0.11%) |
| Days with one or more | 10 | 16 of 70 |
| Headline level higher | 59 | 64 |
| Headline raised from low | 4 | 4 |
| Lower at any place | 0 | 0 |

"Headline" is the worst spill level of right now, today and tomorrow. It leaves out ratings and algae, so it is an upper bound.

The 75, by place: Crook o' Lune 24, Devil's Bridge 19, Brungerley 12, Grasmere 9, Edisford Bridge 6 (listed as
`bw-ukd4308-46501`), Bassenthwaite 3, Spitchwick 1, Sharrah Pool 1. Moderate to high 49, high to very high 17, low to moderate 9.
Of the 67 spills behind any change in risk, 64 were United Utilities'.

From 13 September, before that model change, the replay adds 55 at Stainforth Force on 2 to 4 October, all from one spill
(UUP00990). It is kept apart because the site then used other weights.

## Were they spills?

Most of these starts came minutes before the monitor went offline, so they could be the fault itself and not a discharge.
A check on United Utilities, 16 September to 25 December: does another overflow within 15 km begin a spill within 3 hours?

| | Spills | Another began nearby | Same places, other weeks |
|---|---|---|---|
| Offline within 15 minutes of the start, no poll saw it run | 364 | 77% | 28% |
| Offline later, no poll saw it run | 160 | 74% | 20% |
| A poll saw it running, then offline | 121 | 79% | 24% |
| Ordinary spills (a sample) | 600 | 87% | 21% |

So most began when their neighbours did, as ordinary spills do. Taking the ordinary spills as the mark, roughly four in five
look real. The rest may be faults, and the rule counts them. One is Stainforth Force's: nothing nearby began with it.
Leaving all of them out, as before, is wrong more often than counting them.

## What a visitor is told

- The overflow, on the map and in a place's list: "Monitor offline. It went offline during a spill that began 00:26 GMT on 25
  Dec." If the monitor is back: "Not discharging. No end was given for the spill that began ...".
- Beside the count of overflows: "1 spill upstream has no reported end, so it may have run on unseen. It still counts here."
  It is not in the count of spills that ended, and an offline monitor is not in the count that report (`lost_upstream`).
- River pages list it. They left out any spill in the last 48 hours at a monitor that is offline now, even one with an end
  (16 overflows in the build of 22:39), and could say that none had spilled.

- Beach pages (`coastal_spills.py`, `scotland_spills.py`) use the same rule. On 25 December Meols said "None reported" for the
  48 hours to 23:51, though a works under 2 km away had reported a spill from 12:05 and then went offline.

## Limits

- The history keeps the last copy of each state, so an end filled in later is seen at every earlier build. The replay may miss
  some. It covers the 91 listed places with an overflow traced, not taps on the map.
- The check of neighbours is indirect. No official start and stop record was used.
- The map layer of spills that stopped in the last 48 hours still leaves these out, because it shows only current readings.
