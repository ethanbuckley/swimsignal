# Coverage register

Made by `scripts/coverage_register.py` from the site's published files, build of 22 December 2026 10:11 UTC.
One row per place is in `register.csv`. Facility columns draw on OpenStreetMap and are under ODbL 1.0.

**1045 places.** 139 have a forecast (139 of them for five days). 906 have no SwimSignal forecast.

| Places that hold | With a forecast | Without | All |
|---|---:|---:|---:|
| any place | 139 | 906 | 1045 |
| an official bathing-water record | 39 | 905 | 944 |
| a laboratory sample from the last 30 days | 0 | 15 | 15 |
| a laboratory sample from the last 120 days | 36 | 790 | 826 |
| a laboratory sample from the last 365 days | 36 | 792 | 828 |
| a monitored overflow counted nearby or upstream | 107 | 466 | 573 |
| a weather forecast | 139 | 3 | 142 |
| a measured water temperature | 6 | 0 | 6 |
| a water temperature estimate only | 133 | 906 | 1039 |
| recent or forecast rain | 139 | 792 | 931 |
| a sea temperature from a model | 0 | 368 | 368 |
| toilets mapped | 92 | 731 | 823 |
| parking mapped | 117 | 859 | 976 |

A blank or zero means the site holds nothing, not that nothing exists. Official sampling mostly stops outside
the bathing season, so the 30-day row is small in winter.

## Places with no forecast for any day

| Nation | River or lake | Other | All |
|---|---:|---:|---:|
| England | 3 | 426 | 429 |
| Northern Ireland | 1 | 32 | 33 |
| Republic of Ireland | 20 | 223 | 243 |
| Scotland | 0 | 87 | 87 |
| Wales | 4 | 110 | 114 |

## Where people are far from a place

Of 2863 postcode districts in England, Scotland and Wales, 1416 have no forecast place within 15 miles
in a straight line, and 676 have no listed place of either kind. A district is only a rough stand-in
for where people live. The 15 postcode areas with the most districts lacking a forecast place:

| Postcode area | Districts | No forecast within 15 miles | No place at all within 15 miles |
|---|---:|---:|---:|
| LL | 67 | 64 | 5 |
| NE | 64 | 54 | 5 |
| SA | 53 | 53 | 0 |
| PA | 67 | 47 | 32 |
| M | 46 | 46 | 46 |
| CF | 39 | 39 | 3 |
| G | 54 | 37 | 37 |
| IV | 50 | 34 | 20 |
| DN | 32 | 32 | 22 |
| L | 48 | 32 | 0 |
| PH | 43 | 31 | 26 |
| KA | 30 | 30 | 3 |
| PO | 34 | 30 | 0 |
| TS | 29 | 29 | 0 |
| MK | 28 | 28 | 28 |
