// A spot's pollution level and headline from its forecast: the one copy of the rules, used by the
// page (index.html loads this first), by the build for the alerts file (scripts/alerts.js) and so
// by the alerts themselves, which must never disagree with the page.
//
// A plain script, not a module: in the page its names are globals the page's own script uses,
// and in Node the last lines export them.

// The forecast's own date: the build's date, not the phone's, so "today" is the day the forecast
// was issued for. Node calls setToday; the page sets it from spots.json, and to the phone's date
// between midnight and the next build (readerDay).
let serverToday = null;
const setToday = iso => { serverToday = iso; };

const ORDER = {low:0, moderate:1, high:2, 'very high':3};
const NOT_COVERED = 'not covered', NO_FORECAST = 'no forecast', NO_OVERFLOWS = 'no overflows';
// An isolated lake: the river network links no monitored overflow to it. A flooded quarry or gravel pit
// with no river in, or a tarn whose becks the network does not draw. The key stays as it was: the
// alerts, the journal and the push Worker store it; the words are COVER's.
const NO_RIVER = 'no river connection';
const localISO = d => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
const addDays = (iso, n) => { const d = new Date(iso + 'T12:00:00'); d.setDate(d.getDate() + n); return localISO(d); };
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const hasData = x => x.risk !== null && x.risk !== undefined;
const today = () => serverToday ?? localISO(new Date());
const shortDay = iso => iso === today() ? 'Today' : new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', {weekday:'short'});
// A day in a sentence: "today", "tomorrow", "on Monday"; dayName drops the "on". Headlines name a
// later day in full, as the five days' sentence does: "High risk on Monday", not "on Mon".
const dayWord = iso => iso === today() ? 'today' : iso === addDays(today(), 1) ? 'tomorrow'
  : 'on ' + new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', {weekday:'long'});
const dayName = iso => dayWord(iso).replace(/^on /, '');
// The reader's day. Builds come up to 7.7 h apart, so with the build's date as "today" everywhere,
// between midnight and the next build the page would call yesterday "Today". The page's day is the
// device's, if later, however old the forecast is; fromDay then moves the rows before it out of each
// spot's five days, each row keeping its own date. Until 2 Nov 2026 a forecast over eight hours old
// (the page's stale notice) kept the build's day, so at 07:45 the morning after a build at 23:20 the page
// called Sunday "Today" on Monday (docs/RELIABILITY-CHECKS-2026-11.md). The embed, the organisers' page, the
// decision record and the sites view take it too, from 11 December 2026 (each page's readerSet). The push alerts
// are worked out by the Worker, not by this file's callers.
function readerDay(generatedAt, nowMs) {
  const built = String(generatedAt).slice(0, 10), mine = localISO(new Date(nowMs));
  return mine > built ? mine : built;
}
// A spot's forecast from the day `iso`, `built` being the build's date: the rows before it move to `past`
// (a spot's page greys the last as "Yesterday"), and each overflow's chances of a spill, one a day from
// the build's date (p_spill_days), lose as many, so "today" in its list is today's. Changes the spot in
// place, and only once: a spot's own file, merged in later, brings its overflows back, and they are moved then.
// A build that runs across midnight dates its file the new day but starts the spots worked out before midnight on the
// old one (22 Dec 2026: 20 of 142, and every page opened on Monday, "No forecast", beside Tuesday's forecast), so a
// spot whose own first day is before the build's date is moved from that day.
function fromDay(s, iso, built) {
  const own = ((s.past || [])[0] || (s.days || [])[0] || {}).date, from = own && own < built ? own : built;
  const n = Math.round((Date.parse(iso + 'T12:00:00') - Date.parse(from + 'T12:00:00')) / 864e5);
  if (!(n > 0)) return s;
  const days = s.days || [], k = days.filter(x => x.date < iso).length;
  if (k) { s.past = days.slice(0, k); s.days = days.slice(k); }
  for (const c of s.contributors || []) {
    if (!Array.isArray(c.p_spill_days) || c.days_from === iso) continue;
    c.p_spill_days = c.p_spill_days.slice(n); c.days_from = iso;
    c.p_spill_today = c.p_spill_days[0] ?? null; c.p_spill_tomorrow = c.p_spill_days[1] ?? null;
  }
  return s;
}
// ------------------------------------------------------------------------------ risk
// A day's level is the worse of two forecasts and one record, because sewage from overflows is
// only part of what makes river water dirty: from spills alone, every Thames spot would read "low".
//  - Sewage spills: the exposure index's level, where monitored overflows are upstream.
//  - Water quality: the E. coli estimate, the calibrated chance a sample would be over 900 per 100 ml,
//    where it was tested (rivers with overflows upstream). Low under 10%: the minimum inland
//    standard ("sufficient", Bathing Water Regulations 2013, schedule 5) is a 90th percentile at
//    or under 900, so a water can be over 900 about one sample in ten and still pass. Moderate to
//    25%, high to 50%, very high above, when a sample would more likely than not be over. Not
//    tighter: on 29 Sep 2026 the model put Pangbourne and Wallingford on the Thames at 11-15%
//    while none of the 20 samples at each this season had been over 900, so a 10% line for
//    "high" would have called clean water poor.
//    In season only (May to September, `in_validated_season`). The EA takes no samples from
//    October to April, so nothing tests the figure then, and on 1 Oct 2026 it alone put 35 of 89
//    spots on high or very high while the spill forecast read low at 78 of 87: a list that red all
//    winter, from an untested number, would tell a swimmer nothing and cost the site its credibility.
//    Out of season the figure is still shown, in its own row and in the day cells, marked untested
//    (†), but it does not set the level or the headline.
//  - The Environment Agency's rating of a designated bathing water: at "poor", advice against
//    bathing applies while the rating stands, so the spot is at least high on every day, whatever
//    the forecast. The local authority that controls the water issues that advice, not the EA
//    (Bathing Water Regulations 2013, reg 13(1)(b)), so the page names no one; the EA issues it
//    for short-term pollution, which the level does not get (below). 13 of the 38 designated spots were
//    rated poor for 2025; on 29 Sep 2026 all 13 read
//    "low" for today, and 7 of them for today and tomorrow.
//  - The EA sampler's latest look at a bathing water, if under 14 days old: algae "enough to be
//    objectionable" makes the day at least high, "some at intervals" at least moderate. It cannot
//    tell blue-green algae from harmless kinds, so it is a reason to look before going in.
//  - The EA's latest lab sample at a bathing water, from the same visit, if under 14 days old and over
//    900 E. coli per 100 ml: the day is at least moderate (sampleLevel, below).
//  - Today only: right now's spills (the live status). The days come from the rain model alone
//    (forecast.py), so a day can read moderate while an overflow upstream is discharging now. Today is
//    at least right now.
// Where there is no daily forecast (nothing monitored upstream, or an isolated lake) a rating, an algae
// check or a sample sets the level only where it raises it: sufficient moderate, poor high, algae
// moderate or high, a sample moderate. Otherwise the level is a plain one of its own: "No monitored
// overflow found upstream", the same words whether the trace found none within its 60 km or the
// river network draws nothing into the lake (an isolated lake; the spot's page says which). The words
// claim no more than that: not "no risk", and not "no river connection", which is false at a fell tarn
// with becks in and out that the river network does not draw (Loughrigg Tarn). Nor "low", whatever the
// rating: that is the word for a forecast that had looked and found nothing.
// Not included: the EA's short-term advice against bathing after an incident (Frensham Great Pond's
// harmful-algae warning since 19 Jun 2026, say). Its service refuses the build's machines (HTTP 403
// in every build since 28 Sep 2026) and sends no access-control-allow-origin, so the page cannot read
// it either (checked again 11 Oct 2026, for the API and for the EA's widget). "Today's EA advice"
// (eatoday.js) loads the EA's own panel in a frame the page cannot read. So at every designated
// bathing water the answer says the advice could not be checked (eaUnchecked, below), rather than
// leave "Low risk" and "Usual care" to stand for it.
// The cut-offs between the four levels, as fractions: the spill exposure's (transport.risk_label,
// whose labels arrive in spots.json) and the E. coli estimate's. The page draws its scales from these.
const SPILL_CUTS = [0.15, 0.40, 0.70], ECOLI_CUTS = [0.10, 0.25, 0.50];
// A risk's level from the score shown, Math.round(100 x risk), as transport.risk_label has it: 0.149 shows
// as 15, so it is moderate, not low.
const spillLevel = v => ['low', 'moderate', 'high', 'very high'][SPILL_CUTS.filter(c => Math.round(v * 100) >= Math.round(c * 100)).length];
const shownRisk = v => Math.round(v * 100) / 100;   // the risk as shown, for a bar to agree with the word beside it
const ECOLI_BANDS = [...ECOLI_CUTS, Infinity].map((t, i) => [t, ['low', 'moderate', 'high', 'very high'][i]]);
const CLASS_LEVEL = { excellent: 'low', good: 'low', sufficient: 'moderate', poor: 'high' };
const rank = l => ORDER[l] ?? -1;
const higher = (a, b) => rank(b) > rank(a) ? b : a;
const nil = v => v === null || v === undefined;
const overflows = s => (s.upstream_summary || {}).overflows || 0;
// The overflows upstream that carry no weight here (forecast.py, weighted_here): a reach that
// shows as 0%. `overflows` and every count leave them out; this says once that they are there.
const tooFar = s => (s.upstream_summary || {}).too_far || 0;
const allUpstream = s => overflows(s) + tooFar(s);
const tooFarSaid = s => { const n = tooFar(s), o = (s.upstream_summary || {}).too_far_overflow;
  return !n ? '' : n > 1 ? `${n} more overflows are upstream, but their model weight here is too small to count.`
    : `${o && o.site_name ? overflowNames(o).plain : 'One more overflow'} is upstream too, but its model weight here is too small to count.`; };
// An overflow's weight in words, the one definition the pages give (the overflows tile, the organisers' table): a
// modelled relative contribution weight from the transport assumptions (transport.py: travel time and die-off, and
// dilution), not a measured concentration and not a calibrated chance. Until 30 Oct 2026 the pages called it "reach",
// "the share of a spill's bacteria the model expects to arrive" or "the chance a spill there affects the spot".
const WEIGHT_SAID = 'Weight: a modelled relative contribution weight, from 0 to 1 and shown as a percentage, for how much a spill there counts here. It comes from the model\'s assumptions on travel time and die-off on the way, and dilution by the river. It is neither a measured bacterial concentration nor a calibrated chance of contamination.';
const classOf = s => s.classification && s.classification.class ? String(s.classification.class).toLowerCase() : null;
const advisedAgainst = s => classOf(s) === 'poor';
const daily = s => !s.error && overflows(s) > 0;   // a forecast that changes from day to day
const isolated = s => String(s.error || '').startsWith('An isolated lake');   // forecast.py's words for it
const ecoliTested = s => daily(s) && (s.location || {}).mode !== 'lake';
// The figure's band, for its own row and cell, in any month.
const ecoliBand = (s, x) => ecoliTested(s) && x && !nil(x.p_ecoli_gt900) ? ECOLI_BANDS.find(([t]) => x.p_ecoli_gt900 < t)[1] : null;
// Untested from October to April (the build marks each day): not counted in the level, and its figure
// stays out of the main view (ECOLI_OFF, below).
const ecoliUntested = x => !!x && x.in_validated_season === false;
const ecoliLevel = (s, x) => ecoliUntested(x) ? null : ecoliBand(s, x);
// What stands in for the figure out of season. "Moderate risk" over a tile whose figure is "56%",
// labelled "Untested in October", reads as two answers to reconcile: a precise number gains authority
// whatever the words beside it say. So from October to April no percentage is in a tile's figure, a
// row's value, a summary line, the shared picture or the decision record: the tile says ECOLI_OFF, is
// named experimental, and keeps the daily figures under a fold of that name (ECOLI_FOLD). The
// day-by-day numbers, a folded table, keep them marked †. The band is out of the main view too ("Very
// high risk" under a "Low risk" answer read as a contradiction).
const ECOLI_OFF = 'Out of season';
// At a river spot in season, whether the chance over 900 is higher or lower than usual there (river_usual.py: `ecoli_usual` on the day, against
// the spot's own figures on 2023-26 season days; docs/RIVER-ORDER-LINE-PROPOSAL-2026-11.md). One sentence after the
// figure's; the figure, its band and the level are unchanged. No safety, colour or level from it.
const RIVER_USUAL = { higher: 'That is higher than usual here.', lower: 'That is lower than usual here.', about: 'That is about usual here.' };
const riverUsual = x => RIVER_USUAL[(x || {}).ecoli_usual] || '';
// At a water rated poor, a figure in the low or moderate band must not read as good news (31 Dec 2026): its own samples
// are often over 900, and some were on days the estimate was this low. No band word or colour beside it, no "lower"
// or "about usual" ("higher than usual" stays, being no comfort), and this sentence instead. The figure, the level and
// every cut-off are as they were.
const ECOLI_POOR_SAID = 'Do not take a low figure here as good news. Samples at waters rated poor have been over 900 on days with estimates like this.';
const poorLowEcoli = (s, x) => advisedAgainst(s) && ['low', 'moderate'].includes(ecoliLevel(s, x));
const riverUsualAt = (s, x) => poorLowEcoli(s, x) && x.ecoli_usual !== 'higher' ? '' : riverUsual(x);
// From October to April the build can put `ecoli_usual_winter` on today's day at a river spot (river_usual.py,
// winter_direction), behind a switch that is off (DIPCAST_RIVER_WINTER_LINE; docs/RIVER-WINTER-LINE-2026-11.md). The
// word comes from the river model without soil moisture, whose order was tested on winter samples it never saw
// (docs/RIVER-WINTER-READ-2026-11.md). Its size was not, so the tile still gives no figure and no band, and the
// level is unchanged. Without the field, which is every build while the switch is off, these give ''.
const RIVER_USUAL_WINTER = { higher: 'Today the estimate is higher than usual here for October to April.',
  lower: 'Today the estimate is lower than usual here for October to April.', about: 'Today the estimate is about usual here for October to April.' };
const RIVER_USUAL_WINTER_SAID = 'In winter only its order is tested: on past winter samples at river monitoring points it put the days at a place in the right order. Its size is untested, so no figure is given and it is not part of the level.';
// Behind a second switch that is off (DIPCAST_RIVER_WINTER_DAYS; docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md) the
// build can put the word on days 1 to 4 too, with `ecoli_usual_winter_lead`, the day's lead. That day's sentence does
// not say "Today", and what it rests on names the forecast test. Without the lead field, these are today's sentences.
const RIVER_USUAL_WINTER_AHEAD = { higher: 'On this day the estimate is higher than usual here for October to April.',
  lower: 'On this day the estimate is lower than usual here for October to April.', about: 'On this day the estimate is about usual here for October to April.' };
const RIVER_USUAL_WINTER_AHEAD_SAID = 'In winter only its order is tested: on past winter samples at river monitoring points it put the days at a place in the right order, and it still did with the forecast rain up to four days ahead. Its size is untested, so no figure is given and it is not part of the level.';
const winterAhead = x => Number((x || {}).ecoli_usual_winter_lead) > 0;
const riverUsualWinter = x => ecoliUntested(x) ? ((winterAhead(x) ? RIVER_USUAL_WINTER_AHEAD : RIVER_USUAL_WINTER)[(x || {}).ecoli_usual_winter] || '') : '';
const riverUsualWinterSaid = x => winterAhead(x) ? RIVER_USUAL_WINTER_AHEAD_SAID : RIVER_USUAL_WINTER_SAID;
// At a river spot with no monitored overflow upstream, whether today's rain in the 48 hours to midday is more or less
// than usual there (rain_usual.py: `rain_usual` on today's day only; docs/RAIN-WORD-NO-OVERFLOW-2026-11.md). A word
// about rain, under the plain level: it sets no level, colour or chance, and the plain level and its line stay.
const RAIN_USUAL = { more: 'More rain than usual here in the last two days.', about: 'About the usual rain here in the last two days.',
  less: 'Less rain than usual here in the last two days.' };
const RAIN_USUAL_SAID = 'At river sampling points with no overflow upstream, E. coli tended to be higher on days with more rain than usual. That held on past winter samples kept back to test it, and less strongly on summer samples. They were Environment Agency monitoring points on lowland rivers, not upland streams like this one, and not swim spots. This is not a level.';
const rainUsual = x => RAIN_USUAL[(x || {}).rain_usual] || '';
// At a lake bathing water with no monitored overflow upstream that bench read 1 scored, whether today's lake estimate
// is higher or lower than usual there (lake_order.py: `lake_order` on today's day only, in season;
// docs/LAKE-ORDER-NO-OVERFLOW-2026-11.md). Only the estimate's order is tested, so a word: no figure, colour or level.
const LAKE_ORDER = { higher: 'Today E. coli is estimated higher than usual for this lake.',
  about: 'Today E. coli is estimated about usual for this lake.', lower: 'Today E. coli is estimated lower than usual for this lake.' };
const LAKE_ORDER_SAID = 'Higher or lower than usual comes from the rain here and the time of year, as nothing upstream is monitored. Only its order is tested: on past summer samples kept back to test it, at this lake and six other lake bathing waters with no overflow upstream, days it put higher tended to read higher. How far above or below usual is not tested, so the word gives no amount. This is not a level.';
const lakeOrder = x => LAKE_ORDER[(x || {}).lake_order] || '';
// Past samples after rain at a lake bathing water with no overflow upstream (`ecoli_after_rain`, build_site.attach_after_rain;
// docs/AFTER-RAIN-SAMPLES-2026-11.md, #703, rebuilt for this page in docs/AFTER-RAIN-LAKES-2026-11.md): its own samples
// split by the rain in the 2 days before each, and today's rain. Past samples, not a forecast. In season only (x: today's row).
const afterRainCount = v => typeof v === 'string' ? `${v[0] === '<' ? 'under' : 'over'} ${Number(v.slice(1)).toLocaleString('en-GB')}`
  : v < 10 ? 'under 10' : Number(v).toLocaleString('en-GB');
const afterRainLine = (s, x) => {
  const a = s && s.ecoli_after_rain;
  if (!a || !a.after_rain || !a.after_less || !x || x.in_validated_season !== true) return '';
  const years = a.first_year === a.last_year ? `${a.first_year}` : `${a.first_year}–${a.last_year}`;
  const now = nil(x.rain_48h_mm) ? '' : ` Rain here in the 2 days to midday today: ${x.rain_48h_mm < 1 ? 'under 1' : `about ${Math.round(x.rain_48h_mm)}`} mm.`;
  return `Past samples here, May to September ${years}: after more than ${a.line_mm} mm of rain in the 2 days before, the middle of ${a.after_rain.samples} read ${afterRainCount(a.after_rain.median)}; after less, the middle of ${a.after_less.samples} read ${afterRainCount(a.after_less.median)}. E.\u00a0coli per 100\u00a0ml.${now} Past samples, not a forecast.`;
};
// The same word at a lake spot with overflows upstream whose range is withheld (docs/LAKE-ORDER-OVERFLOW-LAKES-2026-11.md):
// what it rests on is different, and said so.
const LAKE_ORDER_UP_SAID = 'Higher or lower than usual comes from the rain here, spills at the overflows upstream and the time of year. Only its order is tested: on past summer samples kept back to test it at Windermere and Frensham Great Pond, days it put higher tended to read higher. This lake has no samples, so it was not tested here. How far above or below usual is not tested, so the word gives no amount. This is not a level.';
// The lake E. coli range (lake_range.py, `ecoli_range` on each day, `ecoli_range_scope.basis`): the reading a sample
// would most likely show and the range 8 in 10 would fall in, at a lake with overflows upstream (#585) and at the lake
// bathing waters with no overflow upstream that have their own level (docs/LAKE-RANGE-OWN-LEVELS-2026-11.md). A row
// behind the level, never a level, band or colour: a low reading is a likely sample, not a clearance.
const lakeCount = v => v < 10 ? 'under 10' : Number(v).toLocaleString('en-GB');
const lakeRange = x => x && x.ecoli_range && !nil(x.ecoli_range.median) ? x.ecoli_range : null;
const LAKE_RANGE_BASIS = {
  tested: 'From this lake\'s own samples, rain here and spills upstream. On 2012–2022 samples it never saw at Windermere and Frensham Great Pond, including here, 79 in 100 fell inside its range, which claims 80.',
  'own samples': 'From this lake\'s own samples since 2023, rain here and spills upstream. Not tested on past seasons here; at Windermere and Frensham the same model held 79 in 100 inside its range, which claims 80.',
  'own level, tested here': 'From this lake\'s own samples since 2023, rain here and the time of year, as nothing upstream is monitored. On 2012–2022 samples it never saw, here and at six other lake bathing waters like it, 87 in 100 fell inside its range, which claims 80: a little wide.',
  "this lake's sampled sites": 'From the samples at this lake\'s bathing waters elsewhere on it, rain here and spills upstream. Checked on 2023–2026 samples by leaving one sampled site out and using the lake\'s others: 83 in 100 fell inside its range, which claims 80.',
  'average lake': 'This lake has no samples of its own, so this starts from a typical lake\'s level, with rain here and spills upstream. Less certain: at lakes it knew nothing of, more samples fell outside its range than it allows for, below it at Windermere and Frensham and above it at seven others.',
};
const LAKE_RANGE_OFF = 'Tested only for May to September, when the Environment Agency takes samples, so no figure is given now.';
// At a lake with no samples of its own and none elsewhere on it, the range is computed and logged but not shown: the
// average lake's range did not hold where it was checked (docs/LAKE-AVERAGE-BASIS-CHECK-2026-11.md).
const LAKE_RANGE_WITHHELD = 'Not given here. This lake has no samples of its own, and a typical lake\'s range did not hold when it was checked at sampled lakes treated as unknown: too few samples fell inside it.';
const lakeRangeRow = (s, x, when) => {
  const r = lakeRange(x), label = 'E.\u00a0coli estimate at a lake, experimental';
  if ((s.location || {}).mode !== 'lake') return null;
  if (!r && s.ecoli_range_withheld) return { key: 'ecoli', label, value: 'Not given', cls: 'lv-none', lines: [LAKE_RANGE_WITHHELD] };
  if (!r) return null;
  if (ecoliUntested(x)) return { key: 'ecoli', label, value: 'Out of season', cls: 'lv-none', lines: [LAKE_RANGE_OFF] };
  const likely = r.median < 10 ? 'under 10' : `about ${lakeCount(r.median)}`;
  const usual = ['higher', 'lower', 'about'].includes(r.direction) && !nil(r.usual)
    ? (r.direction === 'about' ? 'That is about usual for this lake at this time of year.' : `That is ${r.direction} than usual for this lake at this time of year (usually ${r.usual < 10 ? 'under 10' : `about ${lakeCount(r.usual)}`}).`) : '';
  return { key: 'ecoli', label, value: likely.charAt(0).toUpperCase() + likely.slice(1), cls: 'lv-none',
    lines: [`A sample ${when} would most likely read ${likely} E.\u00a0coli per 100\u00a0ml; 8 in 10 would read between ${lakeCount(r.low)} and ${lakeCount(r.high)}.`,
      usual, LAKE_RANGE_BASIS[(s.ecoli_range_scope || {}).basis] || LAKE_RANGE_BASIS['average lake'], 'It does not set the level.'].filter(Boolean) };
};
// The out-of-season tile's sentence in view: the winter word and what it rests on where today's day carries one,
// else the first of ecoliNotes, as before.
const ecoliOffSaid = (s, check, x) => riverUsualWinter(x) ? `${riverUsualWinter(x)} ${riverUsualWinterSaid(x)}` : ecoliNotes(s, check, x)[0];
const ECOLI_EXPERIMENTAL = 'Experimental E. coli estimate', ECOLI_FOLD = 'Experimental estimate';
const ECOLI_OFF_SAID = 'Out of season. The E. coli estimate is tested only for May to September, when the Environment Agency takes samples. From October to April it is experimental, so it is not given here and does not set the level.';
const algaeAge = a => (Date.parse(today()) - Date.parse(a.date)) / 864e5;
const algaeLevel = s => { const a = s.algae; if (!a || nil(a.level) || algaeAge(a) > 14) return null;
  return a.level >= 3 ? 'high' : a.level >= 2 ? 'moderate' : null; };
// A lab sample over the line, recent enough to count. Without it a page could show "3,800 E. coli per
// 100 ml" under "Low risk for the next five days", with nothing joining the two. The rule:
//  - The line is 900 per 100 ml, the one the E. coli estimate and the page's sample row already use (the
//    inland "sufficient" standard's, Bathing Water Regulations 2013, schedule 5). One sample sets no
//    rating, but a count over it is a measured failure of the water the level is about.
//  - It counts for 14 days from the day it was taken, as the algae check from the same EA visit does:
//    the EA samples about weekly in season, so that is the latest sample and one missed visit. Older,
//    one sample says little about the water now.
//  - It makes every day at least moderate, the level whose line says to take more care, as algae
//    "some at intervals" does. Not high: a single count, days old, is not a forecast that the water is
//    poor now. The headline names it ("a recent EA sample over 900 E. coli").
// A count given as a limit (">10000", "<10") counts only where the limit settles it.
const SAMPLE_LINE = 900, SAMPLE_DAYS = 14;
const sampleOver = x => { if (!x || !x.taken_at || nil(x.ecoli) || x.ecoli === '' || !Number.isFinite(Number(x.ecoli))) return false;
  const n = Number(x.ecoli); return x.qualifier === '<' ? false : x.qualifier === '>' ? n >= SAMPLE_LINE : n > SAMPLE_LINE; };
const sampleAge = x => (Date.parse(today()) - Date.parse(String(x.taken_at).slice(0, 10))) / 864e5;
const sampleLevel = s => sampleOver(s.lab_sample) && sampleAge(s.lab_sample) <= SAMPLE_DAYS ? 'moderate' : null;
// Where the level does not change from day to day: the highest of the rating, the algae and the sample,
// and which set it ('rating', 'sample' or 'algae'). A tie goes to the rating, then the sample.
const standingLevel = s => { const c = CLASS_LEVEL[classOf(s)] ?? null, a = algaeLevel(s), m = sampleLevel(s), l = [c, a, m].reduce(higher, null);
  return { level: l, by: !l ? null : rank(c) >= rank(l) ? 'rating' : rank(m) >= rank(l) ? 'sample' : 'algae' }; };
// Right now not known: overflows upstream, none of them reporting live and none discharging, the Right
// now tile's "Unknown" (index.html, nowTile). forecast.py sends right now as low, risk 0, even from no
// readings at all: Dŵr Cymru's overflows have no live feed SwimSignal reads, and a company's feed can
// be over six hours old. Taken as a real low, that would put "Low risk on every day with a forecast"
// beside a tile saying no overflow there reported. So a low right now with no reading behind it is no
// level at all: it sets nothing, and the headline does not claim it.
// A raised right now (spills that stopped lately, from the records the feeds last gave) still counts.
// What is watched is judged by weight where the build gives it (forecast.live_counts): right now is
// known when the overflows reporting live carry at least half the weight upstream. Sandy Lane, Chester,
// with its Caldy Brook overflows joined (12 Oct 2026): 1 of its 13 reports live, with 0.3% of the
// weight. On the live data of that day the rule changed Sandy Lane alone: the next lowest share is the
// Medway at Tonbridge, 66%, then 92%.
const NOW_WATCHED_SHARE = 0.5;
const nowWatched = s => { const n = s.now || {}, total = overflows(s), mon = Math.min(total, n.monitored_upstream ?? total);
  if (!mon) return 0;
  const w = Number(n.upstream_weight), m = Number(n.monitored_weight);
  return w > 0 && Number.isFinite(m) ? Math.min(1, Math.max(0, m) / w) : 1; };
const nowUnknown = s => { if (!daily(s) || !s.now || rank(s.now.label) >= 1 || (s.now.discharging_upstream || 0)) return false;
  return nowWatched(s) < NOW_WATCHED_SHARE; };
// Why right now is not known, after "Low risk forecast": none reports, or the ones that do matter little here.
const nowUnknownWhy = s => !Math.min(overflows(s), (s.now || {}).monitored_upstream ?? overflows(s))
  ? 'no overflow upstream reports live' : 'the overflows that matter most here do not report live';
// Too few report for "0 discharging" to stand as a count: some overflows upstream report live, none of
// them is discharging, and the ones that report are fewer than half by number or carry under half the
// weight (NOW_WATCHED_SHARE, as nowUnknown). The Right now tile then gives no figure, and the evidence
// row leads with how many report (index.html, nowTile; evidence.js). 'count' or 'weight' says which; ''
// where the count stands. Sandy Lane, Chester (6 Nov 2026): a large "0 discharging" over "1 of 13 report
// live". On that night's build two of the 91 spots with overflows upstream had 1 to 49% reporting: Sandy
// Lane (1 of 13) and Barcombe Mills (1 of 46). The next lowest was over 75%, so any cut from 8% to 75%
// picks the same two; half is "most do not report". A clicked point (anypoint.js) gives the weights too
// (8 Nov 2026): the Dee at Chester, 1 of 18 with 1.1% of the weight. A discharge is a reading, and its count stays.
const nowFew = s => { const n = s.now || {}, total = overflows(s), mon = Math.min(total, n.monitored_upstream ?? total);
  if (!total || !mon || (n.discharging_upstream || 0) > 0) return '';
  return mon < total * NOW_WATCHED_SHARE ? 'count' : nowWatched(s) < NOW_WATCHED_SHARE ? 'weight' : ''; };
// The overflows counted as discharging whose reading is not current (forecast.live_counts, old_spills): the feed has
// stopped, so they were spilling at its last update and nothing says whether they still are. South West Water's feed
// stopped on 30 December 2026 and the page went on saying "3 discharging now". The level still counts them.
// null where there is none; `all` where no discharge here is a current reading.
const oldSpills = now => { const n = now || {}, f = n.old_spills || [], dis = n.discharging_upstream || 0;
  const k = Math.min(dis, f.reduce((a, x) => a + x.overflows, 0)); if (!k) return null;
  const at = f.map(x => Date.parse(x.since)).filter(Number.isFinite);
  const when = at.length ? new Date(Math.min(...at)).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London' }) : '';
  const who = f.map(x => x.company).join(' and ');
  return { k, dis, all: k === dis, who, when,
    stopped: `${who}'s live feed has ${when ? `not updated since ${when}` : 'given no time for its last update'}` }; };
// What that leaves to say: "South West Water's live feed has not updated since 30 Dec, 00:28: 3 overflows were
// spilling then, and whether they are now is not known".
const oldSpillWords = o => `${o.stopped}: ${o.k === 1 ? '1 overflow upstream was spilling then, and whether it is' : `${o.k} overflows upstream were spilling then, and whether they are`} now is not known`;
// The live status behind a spot, in counts, said wherever a level is shown (review of PR #463, 30 Oct 2026:
// at the Wye at Symonds Yat, "Low risk from sewage spills" over five low days read as an observation, though
// none of its 14 overflows reports live). The statuses are what the companies' feeds said at the last poll
// before the update, counted as forecast.live_counts counts them (monitored_upstream: discharging, a spill
// lately, or a current "not discharging"), after the page has aged stale feeds (index.html, ageReadings).
// kind: 'none' (no overflow upstream gives a current status), 'partial' or 'full'; null where there is no daily
// forecast or the update gives no count. The modelled forecast is left as it is: a missing status never makes a
// level, and a valid forecast is never taken away (nowUnknown already keeps a low right now from setting one).
const LIVE_NONE = 'Live sewage spill status unavailable';
const liveCover = s => { const n = s.now || {}, total = overflows(s);
  if (!daily(s) || !total || !Number.isFinite(n.monitored_upstream)) return null;
  const mon = Math.min(total, Math.max(0, n.monitored_upstream));
  return { mon, total, kind: !mon ? 'none' : mon < total ? 'partial' : 'full' }; };
// "Live sewage spill status unavailable", "Live status from 1 of 13 overflows upstream", "Live status from all 16
// overflows upstream". '' where liveCover is null.
const liveHead = s => { const c = liveCover(s); if (!c) return '';
  return c.kind === 'none' ? LIVE_NONE : c.kind === 'partial' ? `Live status from ${c.mon} of ${c.total} overflows upstream`
    : c.total === 1 ? 'Live status from the overflow upstream' : `Live status from all ${c.total} overflows upstream`; };
// The same with what those statuses said, as at the last poll, and the ones with none said as unknown, never
// as dry: the line at the top of a spot's answer, before the level, on today's view. at: the poll's clock time
// ("Fri 15:34"), where the caller has it. A build can be 4 to 8 hours old when read (6 Nov 2026), and "none
// spilling at the last poll" with no time read as current.
const liveLine = (s, at = '') => { const c = liveCover(s); if (!c) return '';
  const k = Math.min(c.mon, (s.now || {}).discharging_upstream || 0), rest = c.total - c.mon;
  if (c.kind === 'none') return `${LIVE_NONE}: ${c.total === 1 ? 'the overflow upstream does not report live' : `none of the ${c.total} overflows upstream reports live`}`;
  const poll = `at the last poll${at ? ` (${at})` : ''}`;
  const o = oldSpills(s.now);
  if (o) { const fresh = o.dis - o.k, others = c.total - o.dis;
    return `${oldSpillWords(o)}${fresh ? `; ${fresh} more spilling ${poll}` : ''}${rest ? `; ${rest} of the ${others + fresh} others ${rest === 1 ? 'does' : 'do'} not report, so could be spilling unseen` : ''}`; }
  const said = c.total === 1 ? `${k ? 'spilling' : 'not spilling'} ${poll}` : `${k ? `${k} spilling` : 'none spilling'} ${poll}`;
  return `${liveHead(s)}: ${said}${rest ? `; ${rest} ${rest === 1 ? 'does' : 'do'} not report, so could be spilling unseen` : ''}`; };
// The live status over a level on today's view, for the spot's answer (index.html, answerParts): `live`, the line at the top
// of the answer, in counts; `blind`, no overflow upstream gives a current status, when the answer leads with
// "Live sewage spill status unavailable" and labels the level as the modelled forecast; `cardLive`, the
// short form a saved card gives above its level where right now is not known (nowUnknown) or nothing reports.
const MODELLED_FROM = "From the rain forecast and each overflow's past spills, not from live readings";
const liveParts = (d, isToday) => { const c = isToday ? liveCover(d) : null;
  return c ? { live: liveLine(d), blind: c.kind === 'none', cardLive: c.kind === 'none' || nowUnknown(d) ? liveHead(d) : '' } : { live: '', blind: false, cardLive: '' }; };
// Right now's level from the live status, where it has one.
const nowSpill = s => daily(s) && s.now && !nowUnknown(s) && ORDER[s.now.label] !== undefined ? s.now.label : null;
// One day, or right now (isNow, from the live overflow status): the level and what set it, 'spill',
// 'water', 'record', 'sample' or 'algae'. The rating is named unless a forecast is worse; then a tie
// goes to the spills, whose reasons the page can give, then the water, the sample and the algae.
// Today is at least right now (see the list above): where right now raises it, `now` is true, and the
// reason says "right now".
function risk(s, x, isNow = false) {
  let sp = !daily(s) || !x ? null : isNow ? (ORDER[x.label] !== undefined && !nowUnknown(s) ? x.label : null) : hasData(x) ? x.label : null;
  const lift = !isNow && !!x && x.date === today() && rank(nowSpill(s)) >= 1 && rank(nowSpill(s)) > rank(sp);   // a low right now raises nothing
  if (lift) sp = nowSpill(s);
  const wq = isNow ? null : ecoliLevel(s, x), rec = advisedAgainst(s) ? 'high' : null, alg = algaeLevel(s), smp = sampleLevel(s);
  const lv = [sp, wq, rec, alg, smp].reduce(higher, null);
  if (lv === null) return { level: null, by: null };
  const by = rec && rank(rec) >= rank(lv) ? 'record' : lv === sp ? 'spill' : lv === wq ? 'water' : lv === smp ? 'sample' : 'algae';
  if (by !== 'spill' || !(lift || isNow)) return { level: lv, by };
  const o = oldSpills(s.now);
  return { level: lv, by, ...(lift ? { now: true } : {}), ...(o && o.all ? { old: true } : {}) };
}
// Right now, today and tomorrow: what the headline and the map colour go by, and the worst of them.
const near = s => [[risk(s, s.now, true), 'right now'], [risk(s, s.days[0]), 'today'], [risk(s, s.days[1]), 'tomorrow']];
const worstNear = s => near(s).reduce((a, b) => rank(b[0].level) > rank(a[0].level) ? b : a);
const worst = s => worstNear(s)[0].level;
// No level for today from the rain forecast, and nothing else that raises it: right now's spills and tomorrow being low do
// not make today low. A raised level stands, as at least that. Without this a build whose rain data was missing for a
// spot called it "Low risk on every day with a forecast", with no such day, and counted it as back to low risk.
const todayUnseen = s => daily(s) && rank(worst(s)) <= 0 && !(s.days || []).slice(0, 1).some(hasData);
// Whether today's or tomorrow's level could be higher than shown, for want of rain data: the alerts keep the level before it.
const atLeast = s => daily(s) && (s.days || []).slice(0, 2).some(x => !hasData(x));
const level = s => {
  if (s.error && String(s.error).startsWith('forecast failed')) return NO_FORECAST;
  if (!daily(s)) { const raised = standingLevel(s).level;
    if (s.error && !isolated(s)) return raised || NOT_COVERED;   // no water within reach: not covered
    return rank(raised) >= 1 ? raised : isolated(s) ? NO_RIVER : NO_OVERFLOWS; }
  return todayUnseen(s) ? NO_FORECAST : worst(s) ?? NO_FORECAST;
};
// A later day (2 to 4 days ahead) worse than now, today and tomorrow: [its risk, the day]; the worst
// of them, the first where two are as bad.
const laterDay = s => { if (!daily(s)) return null; const w = rank(worst(s));
  const x = (s.days || []).slice(2, 5).map(d => [risk(s, d), d]).filter(([r]) => r.level).reduce((a, b) => !a || rank(b[0].level) > rank(a[0].level) ? b : a, null);
  return x && rank(x[0].level) > w ? x : null; };
// That day in the headline's words, "Very high risk on Tuesday", or ''.
const laterWords = s => { const x = laterDay(s); return x ? `${cap(x[0].level)} risk ${dayWord(x[1].date)}` : ''; };
// What set a level, in a forecast's words: "high E. coli likely". "Very poor water quality" read as
// the result of a test, which nothing here is. Today raised by right now's spills says so.
const because = r => r.by === 'spill' ? (r.old ? 'sewage spills at the last update' : r.now ? 'sewage spills right now' : 'sewage spills')
  : r.by === 'water' ? (r.level === 'moderate' ? 'E.\u00a0coli may be raised' : r.level === 'very high' ? 'high E.\u00a0coli likely' : 'raised E.\u00a0coli likely')
  : r.by === 'sample' ? 'a recent EA sample over 900 E.\u00a0coli'
  : r.by === 'algae' ? 'algae at the last check' : 'rated poor';
// What set right now's level. A spill counts until 48 h after its water has passed the spot, so right
// now can be raised with no overflow upstream discharging: then the spills are recent ones, not running
// now, as a tile saying "0 of 60 discharging" beside them shows. Where the count is not known,
// because()'s words.
const nowBecause = (s, r) => r.by === 'spill' && (s.now || {}).discharging_upstream === 0 ? 'recent sewage spills' : because(r);
// What set a day's level: right now's words where right now raised today.
const dayBecause = (s, r) => r.now ? nowBecause(s, r) : because(r);
// A water rated poor, on a day (iso). Advice against bathing applies in the bathing season, 15 May to
// 30 September (Bathing Water Regulations 2013); the rating keeps the level at least high on every day
// of the year all the same. So the advice is named only in season, and out of season the words say
// why the level is high and when the advice applies: "advice against bathing" beside a sentence
// saying it applies only in summer read as a contradiction in October. One wording for the
// headline's reason, the rating's sentence, the days' sentence and the alerts.
// The reason follows the level and its noun ("High risk: rated poor"), never replaces them, so every
// row on the list at a water rated poor says "High risk".
const inBathingSeason = iso => { const md = String(iso).slice(5, 10); return md >= '05-15' && md <= '09-30'; };
const poorReason = iso => inBathingSeason(iso) ? 'rated poor, advice against bathing' : 'rated poor';
const poorAdvice = iso => inBathingSeason(iso)
  ? 'Advice against bathing applies here while the rating is poor, and should be shown on signs at the water.'
  : 'The rating is poor, so the spot stays at high risk or worse; advice against bathing applies 15 May to 30 September.';   // the council's, not the EA's (above)
// The words for a spot without a risk level, the same wherever it is described (the headline, so the
// list row, the map's tooltip, the saved card and the alerts; the page's spills row; the comparison).
// The two plain levels share their words: what is true at both is that no monitored overflow was found
// upstream, and neither says there is no risk. Where an isolated lake's own reason adds something,
// ISOLATED_WHY says it (the spot's spills row, the organisers' page).
const FOUND_NONE = 'No monitored overflow found upstream';
const COVER = { [NO_FORECAST]: 'No forecast in this update', [NOT_COVERED]: 'Not covered by the forecast',
  [NO_OVERFLOWS]: FOUND_NONE, [NO_RIVER]: FOUND_NONE };
const ISOLATED_WHY = 'The river network draws no river or beck into this lake, so no monitored overflow can be traced to it. Small becks it does not draw are not checked.';
// The two plain levels, where the model has nothing to forecast: under the level, one line kept in view.
const plainLevel = l => l === NO_OVERFLOWS || l === NO_RIVER;
const OTHER_RISKS = 'Other risks apply: algae, wildlife, runoff and bathers. Check the signs at the water.';
// The Environment Agency's advice for today, at a designated bathing water. The EA's own panel can say
// "Bathing is not advised today due to pollution from harmful algae" (Frensham Great Pond, 11 Oct 2026)
// on a day the forecast reads "Low risk for the next five days" and "Usual care". Neither the build nor
// the page can read that advice (the list above), so where the EA gives it, the answer says it could
// not be checked and where to look, beside the level and its action: on the spot's page, the embed and
// the shared picture. A clicked point off the list is not checked against the bathing waters.
const eaUnchecked = s => !!s && !s.unlisted && s.source === 'designated' && !!s.classification;
const EA_UNCHECKED = "The Environment Agency's advice for today could not be checked.";
// Overflows in Wales: Dŵr Cymru Welsh Water's overflows in Wales are not in the data (no licence to
// reuse them yet), so at a spot whose traced river runs partly through Wales the
// forecast misses whatever they do. The build measures how much of the river the trace walks (within
// its 60 km) is in Wales (forecast.py, upstream_summary.wales_share; network/nations.py): on 11 Oct
// 2026 Sandy Lane, Chester 73%, Shrewsbury 44%, Hereford 29%, Ludlow 12%; Symonds Yat and Ironbridge
// 0%, their Welsh water being beyond the 60 km. Said near the headline wherever it shows: in full on
// the spot's page and the embed, short in the list, the saved card and the shared picture.
const walesShare = s => { const w = Number(((s || {}).upstream_summary || {}).wales_share); return w > 0 ? Math.min(1, w) : 0; };
const walesPct = s => Math.max(1, Math.round(walesShare(s) * 100));
function walesWords(s, short = false) {
  if (!walesShare(s)) return '';
  if (short) return `Overflows in Wales not counted (${walesPct(s)}% of the river above)`;
  return `Overflows in Wales are not counted: about ${walesPct(s)}% of the river within ${((s.assumptions || {}).max_upstream_km) ?? 60} km above this ${s.unlisted ? 'point' : 'spot'} is in Wales.`;   // a clicked point too (anypoint.js)
}
// The Scotland trial (scotland_trial.py): Scottish Water's overflows are forecast by the English spill model with
// Scotland's own calibration map. It beat each overflow's own history on Scottish Water's 2022-25 records, and the map
// was checked on 2025 (docs/SCOTLAND-HINDCAST-2026-11.md); live scores have not yet confirmed it and no outside review
// has taken place. Said wherever walesWords is, beside it.
// A tapped point under the trial (anypoint.js; only from a build with DIPCAST_SCOTLAND_ANYPOINT=1, off by default) adds
// what was and was not checked for it (docs/SCOTLAND-ANYPOINT-2026-11.md): lead 0 by the 2021 frozen-model backtest
// (docs/SCOTLAND-2021-BACKTEST-2026-11.md), leads 1 to 3 by the 2025 check alone, lead 4 by neither; no Scottish test
// of the travel and dilution to a point (fitted on English samples, PR #248; no Scottish sample is matched to the
// model and the lake path has no Scottish test, docs/SCOTLAND-PLAN-2026-10.md, 5.2); and on a loch, no outline.
const TRIAL_POINT = "At a tapped point: today's spill chances were also confirmed on Scottish Water's 2021 records, a year the model and map had not seen, for the overflows that reported then. The next three days rest on the 2025 check, and the fifth day was not checked. How spills travel down to this point was not checked in Scotland.";
const TRIAL_LOCH = 'No loch outline is loaded for Scotland, so the loch is followed along its centre line.';
const trialShare = s => (s || {}).trial === 'scotland';
function trialWords(s, short = false) {
  if (!trialShare(s)) return '';
  if (short) return 'Scotland: trial forecast';
  const said = "Scotland trial: Scottish Water's overflows, checked against their 2022 to 2025 records and calibrated for Scotland. Emergency overflows are not counted, nor outfalls that are both storm and emergency overflows. Not yet confirmed on live data.";
  if (!s.unlisted) return said;
  return [said, TRIAL_POINT, s.outside === 'scotland_point' && s.kind === 'lake' ? TRIAL_LOCH : ''].filter(Boolean).join(' ');
}
// What the E. coli estimate is, said wherever it shows on a spot's page (all year, labelled with what
// is true today). check is spots.json's ecoli_check (build_site.ecoli_check): its record on live
// samples, read from the scores in each build, and the test on Welsh river samples
// (docs/WALES-PLAN-2026-10.md). x is the day shown. Sentences, in order: what the level and the
// estimate each count, so that "Low risk" and "Usual care" over a high estimate do not read as a
// contradiction; its tested season; how it has done on live samples; and, where the river runs from
// Wales, the Welsh test.
const pctShare = p => `${(p * 100).toFixed(p < 0.095 ? 1 : 0)}%`;
function ecoliNotes(s, check, x) {
  const off = ecoliUntested(x), out = [off
    ? 'The level above counts sewage spills. This estimate counts E. coli from any source, but it is tested only for May to September, so it is not part of the level now.'
    : 'This estimate counts E. coli from any source, and is part of the level above from May to September, the only months it is tested for.'];
  const live = (check || {}).live, w = (check || {}).wales;
  if (live && live.n_samples) out.push(live.skill
    ? `On the ${live.n_samples} Environment Agency samples since the forecast began, it did better than chance at picking out the ones over 900.`
    : `It has not yet shown skill on live samples: on the ${live.n_samples} Environment Agency samples since the forecast began, it did no better than chance at picking out the ones over 900.`);
  if (w && walesShare(s)) out.push(`A test on ${w.n_samples} Welsh river samples found it far too high: it averaged ${pctShare(w.mean)} where ${pctShare(w.observed)} were over 900.`);
  return out;
}
// What a daily level counts and what it does not, said once on a spot's page, under the answer; a plain
// level says it in its own line, OTHER_RISKS. Without it "Low risk" reads as "the water is fine". Rain
// washes in runoff from grazing land and roads whatever the overflows do, and at a lake the wind
// decides whether an overflow's water reaches the shore. The forecast takes in neither: lake
// water drifts at one fixed speed (config.LAKE_VELOCITY_MS). On rivers from May to September the E. coli
// estimate does count the other sources, as an average from the rain at the spot and the time of year,
// so that day says so. iso is a picked day; without it, today. methods.html#limits has each limit and
// what a swimmer can do instead.
// Private sewage (septic tanks and small treatment plants) has no record of when it flows, so it is in no level
// (31 December 2026, after a reader's point about Grasmere and Windermere). Every spot's list of what is not counted
// names it; where a public source says it matters at that lake, one more line says so. Keyed on the lake the forecast
// places the spot in (location.watercourse). The figures and links are in methods.html#private-sewage; check both
// together. The Environment Agency's figures are of phosphorus, never to be read as bacteria.
// The lakes where the Environment Agency's Catchment Data Explorer lists private sewage treatment as a confirmed
// reason the water body is not in good status (data/raw/rnags.json, read 1 Dec 2026). About plants, algae and oxygen.
const PRIVATE_LISTED = ['Ullswater', 'Derwent Water', 'Loweswater'];
const PRIVATE_BASIN = { 'Windermere (N Basin)': ['north', '10 to 13%', '5 to 9%'], 'Windermere (S Basin)': ['south', '10 to 14%', '6 to 10%'] };
function privateSewageHere(s) {
  const lake = (s.location || {}).watercourse, b = PRIVATE_BASIN[lake];
  if (b) return `Private sewage reaches Windermere. The Environment Agency estimated in 2023 where the ${b[0]} basin's phosphorus came from. Private treatment works gave ${b[1]} and septic tanks ${b[2]}. Phosphorus is a nutrient, not bacteria.`;
  if (lake === 'Grasmere') return 'Many properties around Grasmere are not on mains sewers. In 2025 the South Cumbria Rivers Trust chose it for work on private sewage.';
  if (PRIVATE_LISTED.includes(lake)) return `The Environment Agency lists private sewage as a reason ${lake} is not in good condition. That is about the lake's ecology, not a measure of bacteria.`;
  return '';
}
function levelScope(s, iso = null) {
  if (!daily(s)) return '';
  const x = (s.days || []).slice(0, 5).find(d => d.date === (iso || today()));
  const out = ['This forecast counts sewage from the monitored storm overflows upstream, and the rain that makes them spill.',
    // Treated sewage from sewage works, let out every day, is a source of its own (11 Oct 2026: it was missing here).
    ecoliLevel(s, x) ? 'It counts treated sewage from sewage works, private sewage, runoff, wildlife and other bathers only as an average. That average comes from the rain here and the time of year.'
      : 'It does not count treated sewage from sewage works, runoff from farmland and roads, wildlife or other bathers. Nor does it count private sewage, from septic tanks and small treatment plants.'];
  if ((s.location || {}).mode === 'lake') out.push('In a lake, the wind decides where river water goes. The forecast does not use wind.');
  if (privateSewageHere(s)) out.push(privateSewageHere(s));
  return out.join(' ');
}
// A spot whose forecast could not be made (s.error): failed in this update, an isolated lake, or out of the model's reach.
const coverage = s => COVER[String(s.error).startsWith('forecast failed') ? NO_FORECAST : isolated(s) ? NO_RIVER : NOT_COVERED];
// The gist in a few words, for the list and the top of a spot's page: the worst of now, today and
// tomorrow, when, and what set it; then the worst later day, where it is worse. If now, today and
// tomorrow are all low, the first words name that later day instead.
// [the level and when, what set it, the worse later day or '']; the list joins them, a spot's page puts
// the first two on two lines and the third under them (weekNext).
// A level always says "risk": a bare "Very high today" read as very high what.
// A worse later day is named whatever now, today and tomorrow are: "Moderate risk today" over a very
// high Tuesday would otherwise leave nothing above the five days to say so.
function headParts(s) {
  const l = level(s);
  if (l === NO_FORECAST && daily(s)) return ['No forecast for today', '', laterWords(s)];   // a worse later day is still named
  if (COVER[l]) return [COVER[l], '', ''];
  if (!daily(s)) { const by = standingLevel(s).by;
    return [`${cap(l)} risk`, by === 'algae' ? 'algae at the last check' : by === 'sample' ? because({ by })
      : advisedAgainst(s) ? poorReason(today()) : `rated ${classOf(s)} by the Environment Agency`, '']; }
  if (worstNear(s)[0].by === 'record') return [`${cap(l)} risk`, poorReason(today()), laterWords(s)];
  const [r, when] = worstNear(s);
  // A raised day from the spill forecast where no overflow upstream reports live: modelled, and said so, so
  // "Moderate risk today: sewage spills" is not read as spills seen.
  const blind = (liveCover(s) || {}).kind === 'none' && r.by === 'spill' && !r.now;
  if (rank(r.level) > 0) return [`${cap(r.level)} risk ${when}`, when === 'right now' ? nowBecause(s, r) : because(r) + (blind ? ' (modelled, no live status)' : ''), laterWords(s)];
  const later = laterWords(s);
  // Right now not known (nowUnknown): the live status leads, in counts (liveHead), then the forecast's low,
  // named as a forecast, so a low is never read as a reading.
  if (nowUnknown(s)) return [liveHead(s) || 'Live sewage spill status not known', 'low risk forecast', later];
  if (later) return [`Low risk now · ${later}`, '', ''];
  // Four days between midnight and the next build, when yesterday's has left them (fromDay).
  return [s.days.slice(0, 5).every(hasData) ? `Low risk for the next ${s.days.length === 4 ? 'four' : 'five'} days` : 'Low risk on every day with a forecast', '', ''];
}
// "Moderate risk today: sewage spills · Very high risk on Tuesday".
const headline = s => { const [h, w, later] = headParts(s); return [h, w].filter(Boolean).join(': ') + (later ? ` · ${later}` : ''); };
// The answer's headline names what it covers: a bare "Moderate risk" reads as a verdict on the water,
// beside an E. coli tile that may seem to say something else. Where the sewage spill forecast or right
// now's spills set the level, and at low risk (the forecast looked and found little), the level's noun
// says so: "Moderate risk from sewage spills", the words all one size, and the line under it gives when
// ("Tomorrow"), not the cause again (spillSet). A poor rating, algae at the last check, a lab sample
// and the E. coli estimate are not forecasts of sewage spills: there the headline stays "High risk"
// over its cause. The list, the map's tooltips, Nearby, the comparison and the alerts keep headline(),
// whose raised rows already name the cause after a colon.
const HEAD_SCOPE = 'risk from sewage spills';
// Whether a level was set by the spills: r is a day's or right now's risk (risk()), at a spot with a daily forecast.
const spillSet = (s, r) => daily(s) && !!r && !!r.level && (r.by === 'spill' || rank(r.level) === 0);
// The level on one day (a date in s.days), for the map's day picker and the alerts: where the
// forecast does not change from day to day, the spot's own level, the same on every day.
const dayLevel = (s, iso) => {
  if (!daily(s)) return level(s);
  const x = s.days.slice(0, 5).find(d => d.date === iso);
  return x ? risk(s, x).level ?? NO_FORECAST : NO_FORECAST;
};

// A picked day's headline, the one form for the list, the map's tooltips, Nearby, the comparison and
// the shared picture: "Moderate risk: sewage spills", "Low risk". Standing ratings stay distinct from
// daily predictions.
function dayHeadline(s, iso) {
  if (!daily(s)) return headline(s);
  const x = s.days.slice(0, 5).find(d => d.date === iso), r = x ? risk(s, x) : {level:null};
  if (!r.level) return 'No forecast for this day';
  if (r.by === 'record') return `${cap(r.level)} risk: ${poorReason(iso)}`;
  return `${cap(r.level)} risk${rank(r.level) > 0 ? ': ' + dayBecause(s, r) : ''}`;
}
// One line on a tile of what the level rests on, saying how the tile's own figure stands to the level
// above: "High risk" over a spills tile at "Moderate risk" and a water tile marked out of season needs
// something to join them up. kind is 'spill', 'water', 'rating', 'algae' or 'now'. iso is a picked day,
// whose rows show that day's
// figures; without it the line is for the answer (right now, today and tomorrow) and the tiles,
// which show today's. Empty where there is nothing to say: no level above (a plain level, a failed
// forecast), no figure, or an E. coli estimate out of season, whose tile already says it is not counted.
function tileLine(s, kind, iso = null) {
  const x = iso ? (s.days || []).slice(0, 5).find(d => d.date === iso) : (s.days || [])[0];
  const c = classOf(s);
  if (level(s) === NO_FORECAST && !daily(s)) return '';   // a failed forecast: nothing is counted
  let L, by, when = 'today', lifted = false;
  if (!daily(s)) { L = ORDER[level(s)] === undefined ? null : level(s);
    by = { algae: 'algae', sample: 'sample' }[standingLevel(s).by] || 'record'; }
  else if (iso) { const r = x ? risk(s, x) : { level: null }; L = r.level; by = r.by; lifted = !!r.now; }
  else { const [r, w] = worstNear(s); L = r.level; by = r.by; when = w; }
  let t = null;
  if (kind === 'rating') {
    if (!c) return '';
    if (daily(s) ? c !== 'poor' : rank(CLASS_LEVEL[c]) < 1)
      return daily(s) ? 'Not counted in the level: only a poor rating is.' : 'Not counted in the level: only a rating of sufficient or poor is.';
    t = CLASS_LEVEL[c];
  } else if (kind === 'algae') {
    const a = s.algae; if (!a || nil(a.level)) return '';
    t = algaeLevel(s);
    if (!t) return algaeAge(a) > 14 ? 'Over two weeks old, so not counted in the level.' : 'Does not raise the level.';
  } else if (kind === 'spill') { t = daily(s) && x && hasData(x) ? x.label : null;
  } else if (kind === 'water') { t = x && !ecoliUntested(x) ? ecoliBand(s, x) : null;
  } else if (kind === 'now') { if (iso || !daily(s)) return ''; t = risk(s, s.now, true).level; }
  if (!L || !t) return '';
  // Right now is named only when it raises the level: at low, the spills tile says it for both.
  const sets = kind === 'now' ? when === 'right now' && by === 'spill' && rank(L) > 0
    : t === L && by === { spill: 'spill', water: 'water', rating: 'record', algae: 'algae' }[kind]
      && !(kind === 'spill' && when === 'right now' && rank(L) > 0);   // set by right now, whose tile says so
  if (sets) return 'This sets the level above.';
  if (kind === 'now') return '';
  if (t === L) return `On its own: ${t} risk too.`;
  if (rank(t) > rank(L)) return '';
  // What raises the level above the tile's own; on a picked today, right now's spills where they do.
  const day = when === 'today' ? 'The' : `${cap(when)}'s`, recent = nowBecause(s, { by }).startsWith('recent');
  const raiser = by === 'record' ? `The ${c} rating raises the level to ${L} risk.`
    : by === 'algae' ? `Algae at the last check raise the level to ${L} risk.`
    : by === 'sample' ? `A recent EA sample over 900 E. coli raises the level to ${L} risk.`
    : by === 'water' ? `${day} E. coli estimate raises the level to ${L} risk.`
    : lifted ? `${recent ? 'Recent spills' : 'Spills right now'} raise today's level to ${L} risk.`
    : when !== 'right now' ? `${day} sewage spill risk raises the level to ${L} risk.`
    : recent ? `Recent spills raise the level to ${L} risk right now.` : `Spills right now raise the level to ${L} risk.`;
  // The E. coli tile at a water rated poor with a low figure names only what raises the level (ECOLI_POOR_SAID).
  if (kind === 'water' && x && poorLowEcoli(s, x)) return raiser;
  // A spills tile under a level set by spills on another day: the raiser says it all.
  return (kind === 'spill' && by === 'spill' ? '' : `On its own: ${t} risk. `) + raiser;
}
// ------------------------------------------------------------------------------ when it clears
// "When will it clear?": not known, and the page says so. Until 25 December 2026 it gave forecast.py's now.clears_at as a
// clock time ("should have passed and died off by Saturday 22:47"). Three things under that time do not hold it up:
//  - it moves water at 0.2 m/s on every river, a fitted setting. Measured, the speed could be anywhere from 0.13 to 1.42 m/s
//    (docs/ARRIVAL-TIME-SONDE-CHECK-2026-11.md: "consistent with 0.2 m/s, not measured");
//  - it is when the modelled risk falls under the low cut, not when bacteria are gone: 90% take 72 hours to die (T90_HOURS);
//  - a spill still running was taken to stop now. At a typical hour in 2024, 61% were still running 6 hours later.
// now.clears_at stays in the data, and still keeps a later low day from being offered before it (backToLow; preview/model.js,
// clearsDay). Said on the place's page and in the alerts (scripts/alerts.js writes it as `clears`), only while right now is
// raised (moderate or worse, and known: nowSpill) and the model has that water still to pass.
function clearWords(s, nowMs = Date.now()) {
  const n = (s && s.now) || {};
  if (!n.clears_at || rank(nowSpill(s)) < 1 || !(Date.parse(n.clears_at) > nowMs)) return '';
  const one = (n.discharging_upstream || 0) + (n.recent_upstream || 0) + (n.lost_upstream || 0) <= 1;
  return `It is not known when the water from the spill${one ? '' : 's'} upstream will have passed here.`;
}
// The spills right now's level counts that were given a start and no end (transport.lost_spill), most often because the
// monitor went offline while discharging. Counted from when each was last known to be running, as any other spill, so
// they are said apart from the spills that ended. Empty where there is none.
// noEndWords: the same said of one overflow (`no_end_since`, forecast.lost_since), after its status; `when` words the time.
const noEndWords = (c, when) => { const began = !c.no_end_since || c.status === 1 || (c.status === -3 && c.last_status === 1) ? '' : when(c.no_end_since);
  return !began ? '' : c.status === -1 ? `. It went offline during a spill that began ${began}` : `. No end was given for the spill that began ${began}`; };
function lostWords(s) {
  const n = ((s && s.now) || {}).lost_upstream || 0;
  return !n ? '' : n === 1 ? '1 spill upstream has no reported end, so it may have run on unseen. It still counts here.'
    : `${n} spills upstream have no reported end, so they may have run on unseen. They still count here.`;
}
// ------------------------------------------------------------------------------ how old the rain is
// forecast.py's assumptions.rain_issued_at and rain_age_h: when the oldest rain forecast behind the spot
// was fetched, and how long before the forecast's issue. Open-Meteo is asked every 2 hours; a cell it did
// not send, or one the day's limit of requests left out, is served from the cache up to a day old, and
// the level then rests on old rain. Over RAIN_OLD_H the answer says so under "Issued", in UK time, with
// the day by the forecast's today. Only a failed request blames Open-Meteo (rain_fallback "no answer");
// the daily limit is the site's own. rain_mixed: other cells are newer, so only part of the rain is old.
const RAIN_OLD_H = 6;
const UK_DATE = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' });
const UK_HM = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const UK_WEEKDAY = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', weekday: 'long' });
function rainAgeLine(s) {
  const a = (s && s.assumptions) || {}, t = new Date(a.rain_issued_at);
  if (!a.rain_issued_at || !(a.rain_age_h > RAIN_OLD_H) || Number.isNaN(t.getTime())) return '';
  const iso = UK_DATE.format(t);
  const day = iso === today() ? 'today' : iso === addDays(today(), -1) ? 'yesterday' : `on ${UK_WEEKDAY.format(t)}`;
  const what = `${a.rain_mixed ? 'Part of the rain forecast is' : 'Rain forecast'} from ${UK_HM.format(t)} ${day}`;
  return `${what}: ${a.rain_fallback === 'no answer' ? 'Open-Meteo did not send a newer one' : 'this update had none newer'}.`;
}
// The first day back at low after a raised day in the five days, for the sentence over them: "Back to
// low risk on Saturday." Raised is the day's own level (risk: a day's spills, its E. coli, a rating,
// algae, and today's right now). Empty where no day is raised, or none after the first raised day is low
// (a water rated poor never is).
// Not a day before the water from right now's spills has passed (clears_at, in UK time): Swale above Richmond
// Falls, 5 Nov 2026, said "Back to low risk tomorrow" beside "should have passed and died off by Saturday
// 13:02", since only today carries right now's level (risk). Then clearWords is said instead.
function backToLow(s, nowMs = Date.now()) {
  if (!daily(s)) return '';
  const ls = s.days.slice(0, 5).map(x => ({ x, l: hasData(x) ? risk(s, x).level : null }));
  const up = ls.findIndex(o => rank(o.l) >= 1);
  const back = up < 0 ? null : ls.slice(up + 1).find(o => o.l === 'low');
  if (!back) return '';
  const clears = clearWords(s, nowMs);
  if (clears && back.x.date < UK_DATE.format(new Date(s.now.clears_at))) return clears;
  return `Back to low risk ${dayWord(back.x.date)}.`;
}
// ------------------------------------------------------------------------------ what to do
// One line under the level saying what to do, as NSW Beachwatch gives an action with each of its
// forecasts. A level with no action left the swimmer to turn "Moderate risk" into a decision alone.
// The words are SwimSignal's own; each line rests on these, all read on 4 Oct 2026:
//  - NSW Beachwatch, "Is it safe to swim?" (https://www.beachwatch.nsw.gov.au/whatIsBeachwatch/safeToSwim):
//    "Pollution possible": caution, young children, the elderly and people with some health
//    conditions at more risk, consider waiting; "Pollution likely": "Avoid swimming today"; no
//    forecast: look for signs of pollution; inland waters: avoid swimming up to three days after heavy rain.
//  - Swim healthy, Environment Agency and UK Health Security Agency, updated 24 Jun 2019
//    (https://www.gov.uk/government/publications/swim-healthy-leaflet/swim-healthy): children are more
//    likely to swallow water, people with an impaired immune system catch infections more easily,
//    heavy rain washes bacteria from farms, towns and sewage into rivers; avoid higher-risk days;
//    try not to swallow water, cover cuts, wash hands before eating; keep out of algal blooms and
//    scum, since you cannot tell by looking whether they are harmful, and children and pet owners
//    take care with them.
//  - The Environment Agency's Swimfo help (https://environment.data.gov.uk/bwq/profiles/help-understanding-data.html):
//    a water rated poor has a sign advising against bathing, which is not a ban.
//  - Surfers Against Sewage, FAQs on the Safer Seas and Rivers Service
//    (https://www.sas.org.uk/water-quality/sewage-pollution-alerts/): a pollution risk forecast means
//    bathing is not advised; a poor rating means bathing is not advised; a sewage alert stays for 48
//    hours after a discharge stops, the period the water industry's own project proposes.
//  - NHS, Leptospirosis (https://www.nhs.uk/conditions/leptospirosis/): cover cuts and grazes with
//    waterproof plasters before river, canal or lake water.
// The groups named are Beachwatch's and Swim healthy's. Low is not "enjoy your swim", as on Beachwatch:
// nothing here says a spot is safe, and the page's caveat to check the signs stays beside it.
// Very high names its day (a level set by right now, today, tomorrow, or a picked day), since the
// headline's level may be tomorrow's while today is low; the others hold whichever day it is.
const ACTION = {
  low: 'Usual care: cover cuts, try not to swallow water and wash your hands before eating.',
  moderate: 'Take more care: young children, older people and anyone with a weakened immune system may want a lower-risk day or spot.',
  high: 'Better to choose a lower-risk day or spot. If you do swim, try not to swallow any water.',
};
const veryHighAction = when => `Avoid swimming here${when ? ' ' + when : ''}: choose a lower-risk day or spot.`;
// A water rated poor: advice against bathing in season, and still rated poor out of it.
const POOR_ACTION = 'Choose a spot with a better rating if you can.';
// Algae set the level: the bacteria advice would miss the point.
const ALGAE_ACTION = 'Stay out of any scum or bloom, and keep children and dogs away: toxic algae look like harmless ones.';
// No level (a plain level, or no forecast): rain is what there is to go by.
const PLAIN_ACTION = 'After heavy rain, wait a couple of days before swimming if you can.';
// The line for a risk ({level, by}, from risk()) on a day named by when ("today", "on Monday").
const actionFor = (r, when = '') => !r || ORDER[r.level] === undefined ? PLAIN_ACTION
  : r.by === 'record' ? POOR_ACTION : r.by === 'algae' ? ALGAE_ACTION
  : r.level === 'very high' ? veryHighAction(when) : ACTION[r.level];
// The line for the headline's level, by headParts' own steps.
function levelAction(s) {
  const l = level(s);
  if (ORDER[l] === undefined) return PLAIN_ACTION;
  if (!daily(s)) { const by = standingLevel(s).by; return actionFor({ level: l, by: by === 'rating' && advisedAgainst(s) ? 'record' : by }); }
  const [r, when] = worstNear(s);
  return actionFor(r, when);
}
// The line for a picked day (a date in s.days); where the forecast does not change from day to day, the spot's.
function dayAction(s, iso) {
  if (!daily(s)) return levelAction(s);
  const x = s.days.slice(0, 5).find(d => d.date === iso);
  return actionFor(x ? risk(s, x) : null, dayWord(iso));
}
// Where the five days go from the answer, as Apple's high and low: the day a raised level falls to low
// (or to its lowest), or the later day a low one rises. The search starts after where the level came
// from (worstNear's right now, today or tomorrow), not after the first day with the same level: a level
// set by right now (an overflow discharging) is on none of the days, so the search then starts at
// today, "Low risk later today", even when a later day happens to share it.
// A later day worse than the answer's level comes first: "Very high risk on Tuesday" under
// "Moderate risk today" matters more than where the level falls.
function weekNext(s) {
  if (advisedAgainst(s)) return 'At least high risk every day' + (laterWords(s) ? `; ${laterWords(s).charAt(0).toLowerCase()}${laterWords(s).slice(1)}` : '');
  if (!daily(s)) return '';
  const ds = s.days.slice(0, 5).map((x, i) => hasData(x) && { x, i, l: risk(s, x).level }).filter(o => o && o.l), l0 = level(s);
  if (!ds.length) return '';
  if (rank(l0) >= 1 && laterWords(s)) return laterWords(s);
  if (rank(l0) >= 1) {
    const at = ['right now', 'today', 'tomorrow'].indexOf(worstNear(s)[1]) - 1, after = ds.filter(o => o.i > at);   // -1, from right now: every day
    const to = after.find(o => o.l === 'low') || after.reduce((a, b) => rank(b.l) < rank(a ? a.l : l0) ? b : a, null);
    if (!to) return ds.every(o => o.l === l0) ? `${cap(l0)} risk on all five days` : '';
    const d = to.x.date;
    // Right now is part of today, so today's lower forecast is "later today".
    return `${cap(to.l)} risk ${d === today() ? (at < 0 ? 'later today' : 'today') : d === addDays(today(), 1) ? 'tomorrow' : 'by ' + dayName(d)}`;
  }
  const later = laterDay(s);
  return later ? `${cap(later[0].level)} risk ${dayWord(later[1].date)}` : '';
}

// The day with the most spots at low, among those with a forecast that changes from day to day:
// "lowest pollution risk this week" on the list and the Saved page. Null without such a spot.
// Ties go to the earlier day. A day with no level anywhere (no rain data) is skipped.
function bestDay(spots, dates) {
  const scored = spots.filter(daily);
  let best = null;
  for (const iso of dates) {
    const known = scored.filter(s => ORDER[dayLevel(s, iso)] !== undefined).length;
    if (!known) continue;
    const low = scored.filter(s => dayLevel(s, iso) === 'low').length;
    if (!best || low > best.low) best = { date: iso, low, known };
  }
  return best;
}
// The list's answer line ("Saturday: 64 of 105 spots at low risk"): the weekend's better day while the
// five days reach a Saturday or a Sunday, since that is when most people swim, and otherwise the week's
// best day. `n` is every listed spot, as the lede counts them ("forecasts for 105 spots"); a spot with
// no daily level is never counted low, so the line claims only what it counts. Null when no day has a
// level (bestDay). With a day picked (one of `dates`), that day's, so the line under "On Monday" is
// Monday's count. `weekend`: the day was chosen as the weekend's, with no day picked.
function lowAnswerDay(spots, dates, picked = null) {
  const weekend = dates.filter(iso => [0, 6].includes(new Date(iso + 'T12:00:00').getDay()));
  const one = picked && dates.includes(picked);
  const b = bestDay(spots, one ? [picked] : weekend.length ? weekend : dates);
  return b && { ...b, n: spots.length, weekend: !one && weekend.length > 0 };
}
// Under the list's "Today and tomorrow", a weekend day past tomorrow is said to be the weekend's: on the
// phone, 27 Oct 2026, "Saturday: 61 of 105 spots at low risk" under that filter read as a mismatch.
const lowAnswerWords = a => {
  const d = dayName(a.date), ahead = a.weekend && !['today', 'tomorrow'].includes(d);
  return `${ahead ? `This weekend, ${d}` : cap(d)}: ${a.low || 'none'} of ${a.n} spot${a.n === 1 ? '' : 's'} at low risk`;
};
// The line under it, when another of the five days has more spots at low risk: the same form, "Today:
// 43 of 105, the most this week". Without the count, under "Saturday: 19 of 105 spots at low risk",
// which never says it is the weekend's day, the two lines look to disagree.
const mostWords = a => `${cap(dayName(a.date))}: ${a.low} of ${a.n}, the most this week`;

// Saved spots with nothing upstream have no daily level, so a count of levelled spots can be lower
// than the saved total the page states ("your 4 spots", then "2 of your 3 spots"). Say which three.
const yoursLevelled = (d, spots) => d.known < spots.length ? ' with a daily level' : '';
// How the weekend looks, beside the week's best day, while the five days reach a Saturday or a
// Sunday: "Best this weekend: Saturday, 64 spots at low risk." On a Saturday the weekend is today
// and tomorrow. On a Tuesday Saturday is the fifth day and alone, so no "best": "This weekend: 64
// spots at low risk on Saturday." Equal days are said together. Empty on a Sunday, when the weekend is
// today and the list already shows it; without a weekend day that has a level; and when the week's best
// day is itself a weekend day: the best-day sentence names it already, and the line names a day once.
// `yours` counts the saved spots.
function weekendWords(spots, dates, yours = false) {
  const week = bestDay(spots, dates), weekend = iso => [0, 6].includes(new Date(iso + 'T12:00:00').getDay());
  const days = dates.filter(weekend).map(iso => bestDay(spots, [iso])).filter(Boolean);
  if (!week || !days.length || days.some(d => d.date === week.date) || new Date(today() + 'T12:00:00').getDay() === 0) return '';
  const n = d => yours ? `${d.low || 'none'} of your ${d.known} spots${yoursLevelled(d, spots)}` : `${d.low || 'no'} spot${d.low === 1 ? '' : 's'}`;
  const [a, b] = days;
  if (b && a.low !== b.low) { const w = b.low > a.low ? b : a; return `Best this weekend: ${dayName(w.date)}, ${n(w)} at low risk.`; }
  return `This weekend: ${n(a)} at low risk ${dayWord(a.date)}${b ? (a.low ? ' and ' : ' or ') + dayName(b.date) : ''}.`;
}

// ------------------------------------------------------------------------------ overflow names
// Overflow names that arrive in capitals ("LITTLE SALKELD WwTW") in normal case: words of four or more
// capitals, and of three in a name all in capitals ("BEN RHYDDING/STW" is "Ben Rhydding/STW", not "BEN
// Rhydding/STW"). Codes (KEEP_CAPS) and a reference that runs into a number ("DER096") stay as written.
const KEEP_CAPS = new Set(('STW WTW WRC WRW SPS SPST TPS IPS SWPS PS SP PSCSOEO PSCSO CEO SSO SSTO SSSO CSO CSOEO SO OV EO FEEO '
  + 'DWF XDWF FFT OOS NWL ESO EMO SWO HLR SCC SDC ICI RAF IOW').split(' '));
const nameCase = s => {
  const t = String(s ?? ''), shouty = !/[a-z]/.test(t.replace(/\b(?:WwTW|Wwtw|STWs|CSOs)\b/g, ''));
  return t.replace(/[A-Za-z']+/g, (w, i) => !/^[A-Z']+$/.test(w) || KEEP_CAPS.has(w) || /[0-9]/.test(t.charAt(i + w.length)) ? w
    : w.length >= 4 || (shouty && w.length === 3) ? w[0] + w.slice(1).toLowerCase() : w);
};
// An overflow's name in plain words, from the company's own: the place, then what the overflow is at.
// "Addingham/NO 1 SPS/Preliminary Treatment-STW/6Xdwf Overflow" is "Addingham sewage works overflow",
// "RIVADALE VIEW/CSO" "Rivadale View storm overflow". Pages show
// the company's name beside it (overflowNames), since that is the name to look it up by.
//  - The place is the first part, before "/", "_" or " - ", with the codes taken out; later parts are
//    added when they say something new: South West Water's town ("59 Barton Drive, Newton Abbot"),
//    Severn Trent's street ("Birmingham, Lionel Street"). Nothing is added that is not in the name.
//  - Codes, best first, because an overflow at a works or a pumping station is named for it:
//    STW, WwTW, WTW, WRC, WRW, "treatment works" => sewage works; SPS, PS, TPS, IPS, SP (Anglian),
//    CEO (Southern), PSCSOEO (South West) and "pumping station" => pumping station; SSO, SSTO =>
//    storm sewage overflow; CSO, SO, OV (Anglian) => storm overflow; EO => emergency overflow. What
//    each code stands for was checked against the asset types in the EA's 2025 annual returns
//    (data/processed/annual_returns.parquet): 331 of 356 CEOs and 234 of 239 SPs are at pumping stations.
//  - Technical tails go: "Preliminary Treatment", "6Xdwf Overflow", "Inlet", reference numbers. A storm
//    tank stays as words, because a works often has a tank overflow and another one, which would
//    otherwise read the same: "storm tank" for "Storm Tank", SSTO or SSO at a works, and Yorkshire's
//    3Xdwf (36 of its 40 are storm tanks; 26 of 29 6Xdwf are inlets). A number beside the code stays
//    at the end: "BOROUGHBRIDGE/NO 2 STW" is "Boroughbridge sewage works overflow 2".
//  - A name with no code, or no place left once the codes are out, is nameCase's: never a guess.
// src/dipcast/overflow_names.py is the same rules in Python, and tests/test_overflow_names.py checks the two
// agree on every name in tests/fixtures/overflow_names.txt.
const plainName = (() => {
  // [words, codes as written, phrases in any case], best first.
  const KINDS = [
    ['sewage works overflow', 'STW|STWs|WwTW|WWTW|Wwtw|WTW|WRC|WRW',
      'stw|(?:sewage |waste ?water |water )?treatment works|sewage (?:disposal )?works|water recycling centre'],
    ['pumping station overflow', 'SPS|SPST|TPS|IPS|SWPS|PS|SP|P\\.STN|PSCSOEO|PSCSO|CEO',
      '(?:sewage |terminal |storm water |surface water )?pumping station'],
    ['storm sewage overflow', 'SSO|SSTO|SSSO', 'storm sew(?:age|er) overflow'],   // SSSO: Scottish Water's settled storm sewage overflow
    ['storm overflow', 'CSO|CSOs|CSOEO|SO|OV', 'combined sew(?:er|age) overflow|storm overflow'],
    ['emergency overflow', 'EO|FEEO', 'emergency overflow'],
    ['overflow', 'OVERFLOW', 'overflow'],
  ];
  const WORKS = 0, PUMP = 1, SSO = 2, NONE = KINDS.length;
  // A code, with a number just before it ("NO 2 STW", "#2") or after it ("CSO 4", "CSO#2").
  const NUM = '(?:[Nn][Oo]\\.? ?|#)?(\\d+)';
  const coded = (alts, flags) => new RegExp(`(?:(?<!\\S)${NUM} )?\\b(${alts})\\b(?: ?(?:#|[Nn][Oo]\\.? ?)?(\\d+)\\b)?`, flags);
  const CODES = coded(KINDS.map(k => k[1]).join('|'), 'g'), PHRASES = coded(KINDS.map(k => k[2]).join('|'), 'gi');
  const kindOf = code => KINDS.findIndex(k => new RegExp(`^(?:${k[1]})$`).test(code) || new RegExp(`^(?:${k[2]})$`, 'i').test(code));
  const TECH = /\b[4-9] ?x? ?dwf\b(?: overflow)?|\bpreliminary treatment\b|\bsettled storm\b|\bstorm treatment\b|\binlet(?: works)?\b|\bwaste ?water network\b|\bFFT\b/gi;
  const TANK = /\bstorm tanks?\b|\b3 ?x? ?dwf\b(?: overflow)?/gi;
  // The companies' reference numbers: "- 115858", "(Site ID 272GZ)", "(MAC0122)", "DER096", "- NWL name".
  const IDS = /\s*\((?:site id[^)]*|[A-Z]{3} ?\d{2,4}|\d{3,}[A-Z0-9]*|OOS)\)|\s+[-–] \d{4,}$|\s+[-–] NWL name$|\b(?:DER|NTY|LAK) ?\d{2,4}\b/gi;
  const SMALL = new Set(['of', 'the', 'on', 'in', 'and', 'at', 'upon', 'under', 'by', 'for', 'le', 'de', 'to', 'with', 'next']);
  // A part in capitals, in normal case: "STOKE ON TRENT" is "Stoke on Trent"; "A509" stays.
  const titleCase = s => s.split(' ').map((w, i) => /\d/.test(w) ? w : w.toLowerCase().split('-')
    .map((p, j) => (i || j) && SMALL.has(p) ? p : p.replace(/[a-z]/, c => c.toUpperCase())).join('-')).join(' ');
  const EDGE = /^(?:(?:and|at|for|of|to)\b|[&,.)\-–])\s*|\s*(?:\b(?:and|at|for|of|to|sewage)|[&,(\-–])$/i;
  const trimEdges = s => { let t = s.replace(/\(\s*\)/g, ' ').replace(/\s+/g, ' ').replace(/ ,/g, ',').trim(), u;
    while ((u = t.replace(EDGE, '').trim()) !== t) t = u;
    return t; };
  const stem = w => w.toLowerCase().slice(0, 4);
  return raw => {
    const s = String(raw ?? '').replace(/\s+/g, ' ').trim();
    if (!s) return '';
    // A "/" in "O/S" (outside) or "95/97" is not a separator: it is held as "∕" until the end.
    const t = s.replace(IDS, '').replace(/\b([A-Za-z])\/(?=[A-Za-z]\b)|(\d)\/(?=\d)/g, '$1$2∕').trim();
    const shouty = !/[a-z]/.test(t.replace(/\b(?:WwTW|Wwtw|STWs|CSOs)\b/g, ''));
    // The parts, each with the separator before it: "/" stays "/", the others become ", ". A bracket
    // of codes alone, "(CSO)", is a part; one of words and codes, "(Bardsley PS)", is about something
    // else and goes; one of words alone, "(Blackley)", stays in its part.
    const parts = [], sep = /\s*[-–]\s+|\s+[-–]\s*|_|\//g;
    let from = 0, joint = '', m;
    const add = (p, j) => {
      const asides = [];
      const body = p.replace(/\(([^)]*)\)/g, (all, inner) => {
        const codes = new RegExp(CODES.source, 'g'), phrases = new RegExp(PHRASES.source, 'gi');
        if (!codes.test(inner) && !phrases.test(inner)) return all;
        if (!inner.replace(codes, '').replace(phrases, '').replace(/[&,\s]|\band\b/gi, '')) asides.push(inner);
        return ' '; });
      parts.push([body, j], ...asides.map(a => [a, ', ']));
    };
    while ((m = sep.exec(t))) { add(t.slice(from, m.index), joint); joint = m[0].trim() === '/' ? '/' : ', '; from = m.index + m[0].length; }
    add(t.slice(from), joint);
    let best = NONE, tag = null, tank = false, sso = false;
    const places = [];
    for (const [part, j] of parts) {
      const found = [];
      const take = (all, before, code, after) => { found.push([kindOf(code), before || after]); return ' '; };
      // Phrases before codes: "STORM OVERFLOW" in capitals is one phrase, not "STORM" and the code OVERFLOW.
      const rest = trimEdges(part.replace(TECH, ' ').replace(TANK, () => { tank = true; return ' '; })
        .replace(PHRASES, take).replace(CODES, take));
      for (const [k, n] of found) {
        if (k === SSO) sso = true;
        if (k < best) { best = k; tag = n || null; } else if (k === best && n && !tag) tag = n;
      }
      if (rest && !/^(?:[Nn][Oo]\.? ?|#)?\d+[A-Za-z]?$/.test(rest)) places.push([rest, j]);
    }
    if (best === WORKS && sso) tank = true;
    if ((best === NONE && !tank) || !places.length || /^x+$/i.test(places[0][0])) return nameCase(s);
    const cased = p => shouty ? titleCase(p) : nameCase(p);
    let place = cased(places[0][0]);
    for (const [p, j] of places.slice(1)) {
      const mine = place.split(/[^A-Za-z]+/).filter(Boolean), stems = new Set(mine.filter(w => w.length >= 4).map(stem));
      const had = w => w.length >= 4 ? stems.has(stem(w)) : mine.some(x => x.toLowerCase().startsWith(w.toLowerCase()));
      const words = p.split(/[^A-Za-z0-9]+/).filter(Boolean), extra = words.filter(w => !/^\d+$/.test(w) && !had(w));
      // A part that only repeats the place ("IVYBRIDGE STW_SSO_IVYBRIDGE 1") may still number it.
      if (!extra.length) { const n = words.find(w => /^\d+$/.test(w)); if (n && !tag) tag = n; continue; }
      place += j + cased(p);
    }
    if ((place.match(/\(/g) || []).length !== (place.match(/\)/g) || []).length) place = place.replace(/[()]/g, '').replace(/\s+/g, ' ').trim();
    place = place.charAt(0).toUpperCase() + place.slice(1);
    const words = best === NONE ? 'storm tank overflow' : !tank ? KINDS[best][0]
      : best <= PUMP ? KINDS[best][0].replace(/ overflow$/, ' storm tank overflow') : 'storm tank overflow';
    return `${place.replace(/∕/g, '/')} ${words}${tag ? ' ' + tag : ''}`;
  };
})();
// An overflow's two names for a page: the plain one, and the company's (in normal case) where it says
// something more. An overflow with no name is its id, alone.
const overflowNames = c => {
  if (!c.site_name) return { plain: String(c.site_id ?? ''), own: '' };
  const plain = plainName(c.site_name), own = nameCase(String(c.site_name).replace(/\s+/g, ' ').trim());
  return { plain, own: plain === own ? '' : own };
};
// A water company's name as a page writes it. The EA's annual returns spell Dŵr Cymru without its
// circumflex ("Dwr Cymru Welsh Water"), and the data keeps that spelling, which the build matches on;
// a page writes it through companyName, with the circumflex.
const companyName = name => String(name ?? '').replace(/\bDwr Cymru\b/g, 'Dŵr Cymru');
// Where an overflow is from the spot, along the water, in words: "6.0 km upstream". One that drains
// into the same lake is "across the lake": Glebe Road PS, in Bowness, would read "2.6 km upstream" of
// Millerground and "7.0 km upstream" of Waterhead, though Windermere drains south and Bowness is down
// the lake from both. The trace carries lake water at one slow speed whichever way it
// goes (config.LAKE_VELOCITY_MS), so the words say how far, not which way. One placed where its stream
// meets the river by a checked join (data/raw/overflow_joins.csv) says so, and one that joins at the
// spot says it is there to within the map's precision: Culham STW would read "0.0 km upstream" with 100%
// reach at Clifton Hampden, with nothing to say why. Any other under 0.1 km is "at the spot", not
// "0.0 km upstream". Plain text, its spaces before "km" unbroken.
const atSpot = c => (Number(c.distance_km) || 0) + (Number(c.lake_distance_km) || 0) < 0.1;
function overflowWhere(c) {
  const r = Number(c.distance_km) || 0, l = Number(c.lake_distance_km) || 0, k = `${(r + l).toFixed(1)} km`;
  const join = c.position_source === 'join';
  if (atSpot(c)) return join ? "at the spot: its stream joins the river here, to within the map's precision (checked on a map)" : 'at the spot';
  const where = l > 0 && r < 0.05 ? `${k} across the lake` : l > 0 ? `${k} upstream by river and lake` : `${k} upstream`;
  return join ? `${where}, where its stream joins the river (checked on a map)` : where;
}
// How long its water takes to get here, said after overflowWhere's words: ", about 5 hours away", with
// a longer time in its page's own words (`hours`). Under half an hour says so: Rivadale View CSO is
// 0.3 h above Ilkley, which "under an hour" overstates. One at the spot says nothing: its travel is 0.0 h.
const travelSaid = (c, hours) => atSpot(c) ? ''
  : `, ${c.travel_h < 0.5 ? 'under half an hour' : c.travel_h < 1 ? 'under an hour' : hours(c.travel_h)} away`;
// An overflow discharging without a break for longer than this is named as possibly a fault. YWS02298,
// with no name, no receiving water ("#N/A") and no annual return, reported discharging without a break
// from 6 Oct 2026 10:46 UTC to at least 11 Oct and set Greenholme's "Very high risk right now", the
// site's top alarm. A storm overflow spills while its sewer is overloaded; days on end in drying
// weather is more often a stuck sensor. It is not left out of the risk: the page cannot tell which it
// is, so it says both.
const SPILL_LONG_H = 48;
// The start of the spill an overflow is in now, as a time in ms, or null: its latest event has started
// and not ended.
const spillStart = c => { if (!c || c.status !== 1 || !c.latest_event_start) return null;
  const a = Date.parse(c.latest_event_start), b = c.latest_event_end ? Date.parse(c.latest_event_end) : NaN;
  return Number.isNaN(a) || b >= a ? null : a; };
const longSpill = (c, nowMs) => { const a = spillStart(c); return a !== null && (nowMs - a) / 36e5 > SPILL_LONG_H; };
const LONG_SPILL = 'A spill this long is unusual and may be a monitor fault. It still counts in the risk.';

// ------------------------------------------------------------------------- thunder, UV and the wind at a lake's shore
// Three lines from the daily weather the build already asks for (build_site.attach_weather; 7 Dec 2026), each said as a
// weather model's forecast for the whole day, as the wind is (docs/DESIGN.md, "Wind"). None is part of the pollution
// level and none is a verdict on the swim.
// Thunder: Open-Meteo's daily weather code is a thunderstorm (WMO 95, 96 or 99) some time in the day.
const thunderSaid = w => w && w.thunder === true ? { k: 'Thunder', v: 'Possible', note: 'forecast, some time in the day' } : null;
// UV: the day's highest UV index, from WHO's "high" band up (Global Solar UV Index, 2002: 6-7 high, 8-10 very high, 11+
// extreme). Low (0-2) and moderate (3-5) are not shown: moderate is most UK summer days, so a word on every one of
// them would stop being read.
const UV_BANDS = [[11, 'Extreme'], [8, 'Very high'], [6, 'High']];
function uvSaid(w) {
  if (!w || typeof w.uv !== 'number') return null;
  const b = UV_BANDS.find(([from]) => w.uv >= from);
  return b ? { k: 'UV', v: b[1], note: `forecast peak ${w.uv}` } : null;
}
// The wind at a lake's shore: its dominant direction for the day and how much water lies upwind of the spot that
// way (lake_shore.fetch_m, from the lake outline: build_site.lake_fetch). Geometry only: no wave height, since no lake
// wave measurement exists to check one against. Said from SHORE_WIND_KMH: below Beaufort 4 (20 km/h, 12 mph) the day's
// strongest wind is light and its averaged direction says little. Under SHORE_LEE_M of water upwind, the wind comes
// off the land at the spot. No shore is called sheltered (21 Dec 2026): a test on four lake buoys found that land upwind does
// not reliably mean less wind (docs/DESIGN.md, "No shore is called sheltered").
const SHORE_FROM = ['north', 'north east', 'east', 'south east', 'south', 'south west', 'west', 'north west'];
const SHORE_WIND_KMH = 20, SHORE_LEE_M = 100;
// The figure and its unit never split across lines (a no-break space).
const waterSaid = m => m < 1000 ? `${Math.max(100, Math.round(m / 50) * 50)}\u00a0m` : `${(m / 1000).toFixed(1)}\u00a0km`;
// `short`, for a small tile (outing.js): only what it means at the spot.
function shoreSaid(w, shore, short = false) {
  const f = shore && Array.isArray(shore.fetch_m) && shore.fetch_m.length === 8 ? shore.fetch_m : null;
  if (!f || !w || typeof w.wind_from !== 'number' || typeof w.wind_kmh !== 'number' || w.wind_kmh < SHORE_WIND_KMH) return '';
  const i = Math.round((((w.wind_from % 360) + 360) % 360) / 45) % 8, from = SHORE_FROM[i], m = f[i];
  if (short) return m < SHORE_LEE_M ? 'Wind off the land here' : `${waterSaid(m)} of water upwind`;
  return m < SHORE_LEE_M ? `Forecast wind from the ${from}, off the land here.`
    : `Forecast wind from the ${from}, across ${waterSaid(m)} of water to here.`;
}

if (typeof module === 'object' && module.exports) {
  module.exports = { nameCase, plainName, overflowNames, ORDER, atLeast, NOT_COVERED, NO_FORECAST, NO_OVERFLOWS, NO_RIVER, OTHER_RISKS, privateSewageHere, SPILL_CUTS, ECOLI_CUTS, spillLevel, shownRisk, tooFar, allUpstream, tooFarSaid, WEIGHT_SAID, setToday, today, dayWord, readerDay, fromDay, rank, risk, nowUnknown, nowUnknownWhy, nowFew, nowWatched, NOW_WATCHED_SHARE, oldSpills, oldSpillWords, LIVE_NONE, liveCover, liveHead, liveLine, liveParts, MODELLED_FROM, level, dayLevel, headParts, headline, levelScope, nowBecause, dayBecause, dayHeadline, tileLine, weekNext, laterWords, coverage, COVER, FOUND_NONE, ISOLATED_WHY, plainLevel, inBathingSeason, poorReason, poorAdvice, daily, ecoliBand, ecoliLevel, ecoliUntested, bestDay, weekendWords, yoursLevelled, lowAnswerDay, lowAnswerWords, mostWords, clearWords, lostWords, noEndWords, RAIN_OLD_H, rainAgeLine, backToLow,
    ACTION, POOR_ACTION, ALGAE_ACTION, PLAIN_ACTION, actionFor, levelAction, dayAction, HEAD_SCOPE, spillSet, worstNear,
    SAMPLE_LINE, SAMPLE_DAYS, sampleLevel, standingLevel, eaUnchecked, EA_UNCHECKED, walesShare, walesWords, trialWords, ecoliNotes,
    ECOLI_OFF, ECOLI_EXPERIMENTAL, ECOLI_FOLD, ECOLI_OFF_SAID, RIVER_USUAL, riverUsual, ECOLI_POOR_SAID, poorLowEcoli, riverUsualAt, RIVER_USUAL_WINTER, RIVER_USUAL_WINTER_SAID, RIVER_USUAL_WINTER_AHEAD, RIVER_USUAL_WINTER_AHEAD_SAID, riverUsualWinter, riverUsualWinterSaid, ecoliOffSaid, RAIN_USUAL, RAIN_USUAL_SAID, rainUsual, LAKE_ORDER, LAKE_ORDER_SAID, LAKE_ORDER_UP_SAID, lakeOrder, afterRainLine, lakeRange, LAKE_RANGE_BASIS, LAKE_RANGE_OFF, LAKE_RANGE_WITHHELD, lakeRangeRow,
    companyName, atSpot, overflowWhere, travelSaid, SPILL_LONG_H, spillStart, longSpill, LONG_SPILL, isolated,
    thunderSaid, UV_BANDS, uvSaid, SHORE_FROM, SHORE_WIND_KMH, SHORE_LEE_M, shoreSaid };
}
