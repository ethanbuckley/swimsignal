# Two Lake District spots added on 23 December 2026

Beech Hill on Windermere and High Dam above Finsthwaite. Rules as on 1 and 10 November
(`SPOT-ADDITIONS-ENGLAND-2026-11-10.md`): not a paid or managed venue, not under 1 km from a listed spot on the same
water, placed by the river network, and no owner or authority page saying no. Finding no "no" is not a yes, so both
pages say permission has not been confirmed (`access.py`, `DEC23_SPOTS`). Pages were read on 23 December 2026, some as
stored copies up to a few days old.

## 1. What each can carry

| Spot | Water | Monitored overflows upstream | What its page says |
|---|---|---:|---|
| `windermere-beech-hill` | Windermere, south basin | 6, United Utilities, the same six as Lakeside and Fell Foot | A daily sewage spill level, as at the other Windermere spots |
| `high-dam` | High Dam, no Water Framework Directive polygon | 0 | "No monitored overflow found upstream": no daily level. It never reads as safe or clean |

Placed with `scripts/spot_cost.py` and the build's own `locate_pin` and `upstream_overflows`, on the `data-v1` network
and the state release's `live_latest.parquet`. Beech Hill is nearer the Bowness and Near Sawrey overflows than Lakeside
is, so it carries more of their weight (0.277 in all, against 0.179 at Lakeside and 0.110 at Fell Foot) and will often
read a little higher than either.

A check on 23 December, with Near Sawrey works (UUP01370, into Cunsey Beck) reported as discharging since 19 December
13:51 UTC: its weight is 0.089 at Beech Hill, 0.058 at Lakeside and 0.035 at Fell Foot. `transport.live_now_risk` gives
a risk now of **9 of 100 at Beech Hill**, 6 at Lakeside and 4 at Fell Foot. The last two match the live site. So Fell
Foot's figure does not carry over: Beech Hill's is about 2.5 times it, and still inside "low" (under 15). A spill at
Glebe Road, Bowness (weight 0.185) would put Beech Hill at "moderate" by itself. These are modelled weights, not
measurements, and no sample has tested them at Beech Hill.

The four designated Windermere sites are sampled by the Environment Agency; neither of
these two is. The bacteria model has not been validated on lakes, which the page already says.

## 2. Evidence

**Beech Hill.**
- The [National Park Authority's lakes guide](https://lakedistrict.gov.uk/explore/things-to-do/on-the-water/lakes-activities-guide/): Windermere, "Swimming: yes".
- Its [car parks page](https://lakedistrict.gov.uk/explore/visitor-facilities/car-parks-and-parking/) lists lakeshore access, a picnic area and seasonal toilets at Beech Hill.
- [Visit Lake District](https://www.visitlakedistrict.com/explore/travel/beech-hill-car-park-p1396171): the car park is operated by the National Park; "Access to lakeshore down some steep steps."
- **Weaker than usual:** no page found names Beech Hill as a swimming place. A [diving site](https://finstrokes.com/inland-dive/beech-hill) describes divers entering from the beach there.
- **Hazard:** the same diving site says the bed drops off about three metres from the shore. That is not a source the guides accept, so the page only says to check the depth. Check it on site.

**High Dam.**
- The [Authority's swimming page](https://www.lakedistrict.gov.uk/visiting/things-to-do/water/swimming): "You can swim in most of the lakes, tarns and rivers in the Lake District." Not allowed: Ennerdale Water and the Haweswater, Thirlmere and Kentmere reservoirs. High Dam is not named either way.
- The Authority's [1980 access land byelaws](https://lakedistrict.gov.uk/wp-content/uploads/2026/02/byelaws_access_land.pdf) list "High Dam together with the adjoining woodland". The part of the scan that could be read has a vehicle rule and no swimming rule. The [2025 draft lakes byelaws](https://lakedistrict.gov.uk/wp-content/uploads/2026/02/2025_12_10-Lake-District-Small-Lakes-Byelaws-Annex-1.pdf) list High Dam Tarn for a ban on powered boats, with nothing on swimming.
- Directories and local guides name it as a place people swim ([one](https://www.findwildswimming.com/wild-swimming-lake-district), [another](https://luxury-yurt-holidays.co.uk/top-5-picnic-swimming-spots-lake-district/)).
- Natural England's layer puts the pin on open access land. That right does not include bathing in non-tidal water ([CRoW Act 2000, Schedule 2, paragraph 1(1)(i)](https://www.legislation.gov.uk/ukpga/2000/37/schedule/2)), and the page says so.

## 3. Positions

Neither is an OpenStreetMap position; a map drawn from OpenStreetMap was used only to check them.
- **Beech Hill, 54.32068, -2.94314.** The shore of the Water Framework Directive lake polygon nearest the midpoint of postcodes LA23 3PR (the car park) and LA23 3LR (the hotel next door), both from OS Open Names, moved 15 m out onto the water. The check: 23 m from the foot of the mapped steps, and 88 m or more from the private jetties. 2.6 km from Lakeside.
- **High Dam, 54.28949, -2.98084.** On OS Open Rivers link `F9F9E5B4-614D-4B97-A724-799FACD72911`, form "lake". The check: inside the mapped tarn.

## 4. Open-Meteo budget

The rule: the busiest recent day plus the new spots' planned most stays under 8,500 calls.

| Day | Calls in the last build's ledger | Held |
|---|---:|---:|
| 20 Dec | 8,388 | 0 |
| 21 Dec | 8,115 | 0 |
| 22 Dec | 8,452 | 0 |

Beech Hill costs at most 21 a day (one new rain cell) and High Dam 9. **8,452 + 30 = 8,482, which passes by 18.** Another
spot with its own rain cells would probably not fit on days this busy. The 9,000 cap is enforced before every request.

## 5. Data files

- `rnags.json`, `designations.json`, `getting_there.json`: the two spots' entries added with each script's own functions. Other entries, and the files' dates, are unchanged. `place_rain_gauges.v1.json` was remade in full; no other place's gauge changed.
- **Not made:** `amenities.json` (Geofabrik's extract could not be downloaded), so no mapped toilets or parking tile yet, and `wildlife.json`. A missing entry leaves its tile out.
- **Photos (added later on 23 December):** both are Geograph photos under CC BY-SA 2.0, taken from Wikimedia Commons' copies, because Geograph refuses automated page downloads. Photographer, date and licence are from each file's Commons record.
  - Beech Hill: "Windermere lake shore" by Gareth James (4527293). The subject is about 200 m south of the pin and the caption says so. No official page was matched to it.
  - High Dam: "High Dam Tarn" by Peter S (7623072). The title names the tarn, and the subject is 140 m from the pin.
- The overflow ledger stays the 17 November account, as for the Lark.

## 6. Windows

Beech Hill brings no overflow that is not already upstream of a listed spot, and High Dam brings none, so the logs that
score one row per overflow gain no rows. `spots.csv` is a watched path for the 2027 evaluation, so the change is listed
there; its eligible spots are the frozen list in `data/eval2027/spots.csv`, untouched.

## 7. For a human

At Beech Hill: the steps, the depth off the beach and any sign. At High Dam: any sign at the car park or the dam, and
where people get in.
