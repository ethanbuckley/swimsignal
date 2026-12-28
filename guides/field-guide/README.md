# The Water Field Guide

Three explanations that a reader can change, and a front page. `scripts/build_site.py` (`write_field_guide`) publishes them at `field-guide/` when `DIPCAST_FIELD_GUIDE` is "1".

- `index.html`, `rivers.html`, `overflows.html`, `lakes.html`: the words and sources. `{site}` is the site's root.
- `models.js`: the sums. `guide.js`: shared parts. `rivers.js`, `overflows.js`, `lakes.js`: one drawing each.
- `node --test tests/field_guide_models.test.mjs` checks the sums and the figures the pages say in words.

## What is measured and what is invented

- Measured: Wharfe at Addingham daily flow (Environment Agency, Open Government Licence) and rain (National River Flow Archive, station 27043). Windermere south basin surface temperature, May to September (Environment Agency).
- Invented: the river, the town, the lake below its surface, and the lake's surface from October to April.

The 31 days in `rivers.html`: days from 1975 to 2014 with 20 to 30 mm of rain, no more than 5 mm the day before and 3 mm on each of the two days after. The rise is the highest daily flow on that day or the next two, less the flow the day before. Split in half by rain in the 14 days before, the middle rises are 18.9 and 27.9 cubic metres a second. The Archive's rain day runs from 9 am to 9 am, so a flow can appear a day later than its rain.

## Bacteria in untreated sewage

The page uses 1 to 20 million *E. coli* in 100 ml, for sewage before rain thins it. No recent British measurement of overflow water was found, so the page works it out at 5 parts sewage in 100.
