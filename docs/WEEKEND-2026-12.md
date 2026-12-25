# Where should I swim this weekend? (23 December 2026)

`?view=weekend`, code in `src/dipcast/site/preview/weekend.js`. It reads files the site already publishes and adds none.

## Rules

- A swimmer gives a start (town or postcode), a distance in a straight line, morning or afternoon, and limits. They stay
  in the browser (`swimsignal.weekend`). Nothing is sent.
- A river or lake day is **Outside your limits** if any figure that is known breaks a limit. It is **within** only if
  every figure a limit needs is there for every hour, the official advice was read where it is read routinely, and the
  forecast is under eight hours old. Otherwise it is **Cannot say**.
- A place under advice restricting swimming is listed apart, whatever its figures.
- A place sits in the group of its best day, so "Within your limits" can hold a place whose other day is outside them.
- The order is distance. The nearest 30 rivers and lakes with a forecast are looked at.
- Beaches: wind, gusts, rain and air come from each beach's hourly file (`water/hours/<id>.json`, six days). Waves come
  from its page's own hours (`data-co`), for today and tomorrow. Past that, a beach can be outside the limits on wind or
  rain, but is not within them while a wave limit is set. No pollution forecast. Official warnings at beaches are not in
  any file this page reads, and the page says so.

## Limits of what it does

- Straight-line distance, not travel time.
- No tides, currents, water temperature, access or parking.
- The default limits (wind 15 mph, rain 1 mm, moderate risk level, waves 0.5 m) are our guess. No swimmer has tried them.
- Each beach shown costs one small file, and one page more when its waves are within reach.

## Hours that fit your limits (25 December 2026)

The rule is `preview/swimwindow.js`, which has no page or storage code so that a message can use it too.
`preview/bestwindow.js` draws it on river and lake pages and on beach pages.

- A window is at least two daylight hours in a row with wind, gusts, air and (beaches) waves within the limits, rain
  added up across them within the rain limit, and (rivers and lakes) the day's risk level within its limit.
- A figure that is missing makes the day "cannot say", unless every hour breaks a limit anyway.
- Advice restricting swimming: no hours. A designated river bathing water whose advice was not read: the hours are shown
  as "cannot say". Beaches: pollution and warnings are not part of it, and the card says so. A beach page that carries
  official advice against bathing offers no hours.
- The calmest fit is the lowest risk level, then the smallest waves, then the lightest wind, then the soonest.
- Nearby: rivers and lakes within 15 miles, the nearest 12 looked at, up to 3 shown, only days that pass in full. Beaches:
  the nearest 6 without official advice, on a press of a button, since each one costs a page and a file.
- Reach: the risk level five days, wind, rain and air five days shown, waves today and tomorrow. Tides are not used.
- The weekend page asks a stricter question (does the whole morning or afternoon fit), so a place can fail it and still
  have two fitting hours.
- `announce` is true only where a message may call it a good window. It is never true for a beach.

