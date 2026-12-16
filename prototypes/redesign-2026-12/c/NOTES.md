# Prototype C: map first

**Idea.** The map is the home page at every width, and rivers are the main subject. OS Open Rivers glow on a deep navy night map, which is the default; a warm-white day map is one tap away. A five-day timeline re-colours the places, and Play steps through the days. Wide screens put the forecast in a panel beside the map. Phones use a sheet with three stops. Its lowest stop shows the place nearest the map's centre, or the open place's headline. Opening a place flies to it and draws its traced river and the live status of each upstream overflow.

**Type.** Instrument Sans (SIL OFL, one 77 KB Latin file in `fonts/`). It is precise without being cold. Its width axis gives the Lab its own look.

**Colour and marks.** The frame uses navy, teal and freshwater blue. The live site's four level colours and the red of official advice are the only strong colours. Level text uses lighter shades on night and darker ones on day. A level is never shown by colour alone:
- **Places:** a disc with one to four bars (a signal-strength count). A ring means no monitored overflow upstream, a dash means no forecast, and a diamond means the Environment Agency's advice.
- **Overflows:** a dot in a ring is discharging, an open ring stopped within 48 hours, and a cross has no reading.

The key says this, and each overlay that is on gets a note on the map.

**Strongest.**
- The place view: live status first, then the level, while the map shows Grassington discharging upstream of Burnsall.
- The timeline, which shows the open place's own levels.
- The five-day chart: score bands, the three rain-member ticks and rain bars, with a table and technical detail one tap away.
- The Lab twin. It runs the spill down the Wharfe at the modelled 5.3 hours and stays visibly apart from the forecast.

**Weakest or unfinished.**
- **Phone overview:** the map is short there, the UK-wide clusters overlap, and the attribution takes two lines.
- **All layers on:** the Lakes and Lancashire get crowded.
- **Windermere:** Natural Earth has no polygon for it, so the lake page shows no lake.
- **The sheet drag:** hand-written and only checked in desktop Chromium, never on a real phone.
- **Days screen:** at full height the sheet hides the map.
- **Accuracy:** no figures, because the data has none.
- **Prototype hooks:** URL parameters for the screenshots.

**Found in the data or shared code.**
1. `SS.changeSince` gives "No change since on Monday", because `dayWord` returns "on Monday". I patch it for display.
2. On 333 of 556 forecasts for days 1–4, the issued score is outside the range of its three `members` (Wharfe on Thursday: 36, against 44–71). The days page shows both and says so.
3. `SS.plainName` needs a "/" in the name, so "Haslingfield-Stw" becomes "Haslingfield-Stw storm overflow".
4. The last `SS_LEVELS` reading (23:00) is later than the prototype's "now" (22:54). The timezone may be wrong.
5. `wt[].air` holds air temperature. It is not shown anywhere.
6. Windermere's `now` counts 2 overflows upstream, but `contributors` lists 6 (the extra 4 have weights of 0.001 or less).

**Shared code.** `c/map.js` copies `shared/map.js` and adds setStyle, glow, an overflow hook (points bucketed once), insets for fly-to, label hooks, visibleCenter and zoom-sized clusters.
