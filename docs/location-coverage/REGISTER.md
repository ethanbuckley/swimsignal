# Coverage register

Made by `scripts/coverage_register.py` from the site's published files, build of 22 December 2026 12:26 UTC.
One row per place is in `register.csv`. Facility columns draw on OpenStreetMap and are under ODbL 1.0.

**1045 places.** 107 have a daily spill forecast (107 of them for five days). 938 do not. 32 of those have days of rain and river data but no monitored overflow counted upstream, so the site gives no daily level. The other 906 have no days at all.

| Places that hold | With a daily forecast | Without | All |
|---|---:|---:|---:|
| any place | 107 | 938 | 1045 |
| an official bathing-water record | 33 | 911 | 944 |
| a laboratory sample from the last 30 days | 0 | 15 | 15 |
| a laboratory sample from the last 120 days | 31 | 795 | 826 |
| a laboratory sample from the last 365 days | 31 | 797 | 828 |
| a monitored overflow counted nearby or upstream | 107 | 466 | 573 |
| a weather forecast | 107 | 35 | 142 |
| a measured water temperature | 6 | 0 | 6 |
| a water temperature estimate only | 101 | 938 | 1039 |
| recent or forecast rain | 107 | 824 | 931 |
| a sea temperature from a model | 0 | 368 | 368 |
| toilets mapped | 77 | 746 | 823 |
| parking mapped | 94 | 882 | 976 |

A blank or zero means the site holds nothing, not that nothing exists. Official sampling mostly stops outside
the bathing season, so the 30-day row is small in winter.

## Places with no daily forecast

| Nation | River or lake | Other | All |
|---|---:|---:|---:|
| England | 32 | 426 | 458 |
| Northern Ireland | 1 | 32 | 33 |
| Republic of Ireland | 20 | 223 | 243 |
| Scotland | 3 | 87 | 90 |
| Wales | 4 | 110 | 114 |

## Where people are far from a place

Of 2863 postcode districts in England, Scotland and Wales, 1657 have no place with a daily forecast within 15 miles
in a straight line, and 676 have no listed place of either kind. A district is only a rough stand-in
for where people live. The 15 postcode areas with the most districts lacking a daily-forecast place:

| Postcode area | Districts | No daily forecast within 15 miles | No place at all within 15 miles |
|---|---:|---:|---:|
| LL | 67 | 64 | 5 |
| NE | 64 | 54 | 5 |
| SA | 53 | 53 | 0 |
| PA | 67 | 47 | 32 |
| M | 46 | 46 | 46 |
| S | 51 | 45 | 3 |
| CF | 39 | 39 | 3 |
| G | 54 | 37 | 37 |
| PH | 43 | 37 | 26 |
| IV | 50 | 36 | 20 |
| L | 48 | 36 | 0 |
| DN | 32 | 32 | 22 |
| NG | 31 | 30 | 8 |
| KA | 30 | 30 | 3 |
| PO | 34 | 30 | 0 |
