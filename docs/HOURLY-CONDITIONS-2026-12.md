# The conditions by the hour on a place's page (December 2026)

"Above the water" on a place's page opens with a day and an hour to pick, up to six days ahead. A reader can choose Saturday at
08:00 and see the wind, gusts, rain, air temperature, cloud and UV for that hour, and under them what is known of the whole day.

Code: `src/dipcast/hourly.py` (the data), `src/dipcast/site/preview/hours.js` and `hours.css` (the page). Tests:
`tests/test_hourly.py`, `tests/site_hours.test.cjs`. The demonstration it grew from: `docs/SWIM-WEATHER-2026-12.md`.

## What the page says, and what it does not

- **The hour** has weather only. **The whole day** has the pollution level, the water temperature, daylight, and thunder or a
  high UV where the page has them. Those are the page's own answer for that day (`model.js`), so the two cannot disagree.
- The pollution level is never given an hour. On the sixth day it says "Not made yet".
- There is no score, no verdict on a swim and no word about shelter.
- A figure nobody has is "Not known". After about two days there is no UV by the hour, and rain is an average over three hours.
- Reported spills, official notices and the river level stay where the page has them. They are not repeated here.
- It replaces the day's rain, air, wind, daylight and UV cells. They stay on the page until the hours are drawn, and stay for
  good where the file is missing, over 24 hours old, or has under 24 hours left. A point picked on the map keeps them too.

## Where the figures come from

Met Office forecasts, read from the files Open-Meteo publishes on AWS Open Data. That makes no API call and costs nothing. The first
two days or so are the 2 km model. The hours after are the 10 km world model. Every figure of an hour comes from one model.

| | Measured on 21 December 2026 |
|---|---|
| All 142 places, all figures | 49 seconds, in a cloud container |
| When it is read | At most once in three hours. Between, the kept answer is used |
| Limit | 150 seconds, then it is given up. A failure never stops the build, and the last answer stands for up to 24 hours |
| Size | About 5.4 kB a place, before compression |

**Compared with the site's own daily figures**, which come from Open-Meteo's API, at all 142 places on 22 to 25 December: the
median difference was 0 to 1 km/h in the day's strongest wind, 0 to 2 km/h in the strongest gust, and 0.3 to 0.6 °C in the
high. The high here is a little lower, as it is the highest of 24 hourly values. This shows the files are read rightly. It does
not show that the forecast is right: neither has been compared with weather stations here.

## The gust's hour

Until 22 December 2026 the page showed each hour's gust from the next hour's figure, on the belief that it was the strongest of
the hour just ended. It is the gust for the wind of the same time. On the 142 live files of that evening, the median match
(correlation, where 1 is a perfect match) between hourly wind and gust was:

| | Gust of the same time | Gust of an hour later |
|---|---|---|
| 2 km model, first two days | 0.997 | 0.86 |
| 10 km model, after that | 0.997 | 0.957 |

The gust now goes with its own wind. Rain is still the total for the hour after the time shown.

## Limits and open points

- `omfiles`, which reads the files, is under GPL-2.0-only. The build uses it. The site does not publish it.
- Before any commercial use: whether the Met Office's share-alike terms reach these values, and whether the files carry
  the non-commercial rule of Open-Meteo's free API. The page credits both and gives the licence.
- Not checked: Safari, a real phone, a screen reader, a summer day.

Design marks. **New:** the hours strip and its picker. **Reversing:** UV below "high" is shown here, because an hour needs a
figure. **Already decided:** no score, UK clock times, each figure's kind said.
