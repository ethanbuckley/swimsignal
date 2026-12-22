// Plain, testable evidence summaries. No invented measurements or confidence scores.
// The level rules (levels.js): the page loads them after this file, so they are looked up when a
// summary is made; Node requires them.
// A check's date as people write it, "3 Oct 2026", not "2026-10-03"; anything else as given.
const experienceWhen = (d => /^\d{4}-\d{2}-\d{2}$/.test(String(d)) ? new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric' }) : d);
const rules = () => typeof headParts === 'function'
  ? { coverage, FOUND_NONE, daily, dayLevel, dayHeadline, nowUnknown, nowUnknownWhy, nowFew, eaUnchecked, EA_UNCHECKED, rank, liveHead } : require('./levels.js');
const dayMonthYear = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', {day: 'numeric', month: 'short', year: 'numeric'});
// The latest lab sample in the words of a spot's "What the level rests on" (evidence.js, evidenceSample),
// as plain text; the page loads that file before this one, and Node requires it. Where there is none, it
// says so: none this season, none in this update (the build had no samples file), or none taken here.
const sampleWords = () => typeof evidenceSample === 'function' ? evidenceSample : require('./evidence.js').evidenceSample;
function waterSamples(s, now = Date.now()) {
  const cl = s.classification, said = sampleWords()(s.lab_sample, now);
  const page = cl?.url ? ' Check the Environment Agency’s page for every result and current advice.' : '';
  if (said) return said + page;
  if (s.source === 'sepa') return 'SEPA samples this loch in the bathing season. Its results are on SEPA’s page; SwimSignal does not republish them.';
  if (s.source !== 'designated' && !cl) return 'No lab samples here.';   // the rating row says it is not a bathing water
  return (s.lab_sample === null ? 'No lab sample this season.' : 'No lab sample in this update.') + page;
}
// The comparison's rows in plain text, for one spot on one day (iso), each a fact or what is not known.
// No "Forecast" or "Live spill feeds" row: the five days and Right now (compareRows) say both, and more.
function evidenceRows(s, iso, generatedAt = null, now = Date.now()) {
  const total = s.upstream_summary?.overflows || 0;
  const day = (s.days || []).find(x => x.date === iso), cl = s.classification;
  // The build's mark on the day, as the page goes by (ecoliUntested); a day without one (no forecast
  // that day, or one built before the mark) goes by the calendar month, May to September.
  const offSeason = day && typeof day.in_validated_season === 'boolean' ? !day.in_validated_season
    : ![5, 6, 7, 8, 9].includes(Number(iso.slice(5, 7)));
  const sr = (s.sepa || {}).rating;
  return [
    s.trial === 'scotland' && s.source !== 'sepa' ? ['SEPA rating', 'Not a SEPA designated bathing water. No bathing-water rating shown.'] :
    s.source === 'sepa' ? ['SEPA rating', sr?.value ? `${sr.value}${sr.year ? ' · ' + sr.year : ''}. SEPA's rating from its samples over up to four seasons; not today’s water quality.` : 'SEPA designated bathing water; no rating available in this update.'] :
    ['Environment Agency rating', cl?.class ? `${cl.class.charAt(0).toUpperCase() + cl.class.slice(1)}${cl.year ? ' · ' + cl.year : ''}. Based on up to four seasons of samples; not today’s water quality.`
      : s.source === 'designated' ? 'Designated bathing water; no rating available in this update.' : 'Not an Environment Agency designated bathing water. No bathing-water rating shown.'],
    ['Water samples', waterSamples(s, now)],
    ['Model limits', total && !s.error && s.location?.mode !== 'lake'
      ? (offSeason ? 'Outside May–September: the E. coli estimate is untested for this season.' : 'E. coli model tested on river bathing waters in May–September; it is not a test of this spot today.')
      : 'No validated daily E. coli estimate is shown here.'],
    ['Algae observation', s.algae?.date ? `${s.algae.phrase || 'Visual check'} · ${dayMonthYear(s.algae.date)}. A past visual observation, not a current algae warning.` : 'No algae observation in this update. This does not mean algae are absent.'],
    ['Local warnings', [...flowFacts(s, Date.now(), generatedAt).filter(f => f.flood).map(f => flowSentence(f)),
      floodUnchecked(s, Date.now(), generatedAt) ? floodUncheckedLine() : '',
      floodUnmatched(s, Date.now(), generatedAt) ? floodUnmatchedLine() : '',
      'Short-term pollution warnings are not fetched by this app. Check official advice and signs at the water.'].filter(Boolean).join(' ')]
  ];
}

// ------------------------------------------------------------------------------ the comparison
// Compare (Saved's "Compare your spots" and Plan a swim's "Compare these spots", for "which of these
// places should I look into further for Saturday?"). Up to three
// spots side by side (index.html, compareTable): the five days, then what each level rests on and what it
// leaves out. Every cell says something; where the data is missing it says it is not known, never nothing,
// which a reader takes for nothing wrong.
//
// The five days, a cell each, in the words a row of the list gives the day (levels.js, dayHeadline): a day
// without a forecast says so. A spot whose level is the same every day (no monitored overflow upstream, a
// forecast that failed, a standing rating) is `same`, and the table gives it one cell for the five.
function compareDays(s, dates) {
  const R = rules();
  return { same: !R.daily(s), days: dates.map(iso => ({ date: iso, level: R.dayLevel(s, iso), words: R.dayHeadline(s, iso) })) };
}
// The Saved page's day by day (index.html, savedGrid): a spot's row of cells, each the day's level in two
// words ("Moderate risk"), with the day's headline for a screen reader
// ("Moderate risk: sewage spills"), or "No forecast" for a day the forecast does not have. `rule`: the cell is
// a level, so it carries the level's 4 px rule; nothing else does. A spot whose level does not change from
// day to day has one cell for the five (same), in its headline's words: "No monitored overflow found
// upstream" is not a level and never reads as one.
function weekCells(s, dates) {
  const R = rules(), d = compareDays(s, dates), lv = l => R.rank(l) >= 0;
  if (d.same) { const x = d.days[0]; return { same: true, level: x.level, rule: lv(x.level), words: x.words, said: x.words, cells: [] }; }
  return { same: false, cells: d.days.map(x => ({ date: x.date, level: x.level, rule: lv(x.level), said: x.words,
    words: lv(x.level) ? `${x.level[0].toUpperCase()}${x.level.slice(1)} risk` : 'No forecast' })) };
}
// Right now: the overflows upstream as a spot's "What the level rests on" gives them (evidence.js,
// evidenceOverflows): discharging, stopped lately, how many report live, and why the others do not (offline,
// no live feed, a feed down or not updated). The page loads evidence.js first; Node requires it. Where right
// now is not known (levels.js, nowUnknown), it says so first, in the headline's words.
const overflowWords = () => typeof evidenceOverflows === 'function' ? evidenceOverflows : require('./evidence.js').evidenceOverflows;
function compareNow(s, generatedAt = null) {
  const R = rules(), total = s.upstream_summary?.overflows || 0, n = s.now || {};
  // No monitored overflow found upstream, whether the trace found none or the lake is isolated (the river network
  // draws nothing into it, so its forecast is an error with the same words, levels.js, coverage): one sentence, with
  // its caveat. Until 6 Nov 2026 Loughrigg Tarn's cell dropped "Other pollution sources" that Brothers Water's had.
  const none = `${R.FOUND_NONE}, so no spills to report. Other pollution sources may still affect this water.`;
  if (s.error) return R.coverage(s) === R.FOUND_NONE ? none : htmlText(`${R.coverage(s)}.`);
  if (!total) return none;
  if (n.monitored_upstream == null) return `Not known: this update has no live status for the ${total} overflow${total === 1 ? '' : 's'} upstream.`;
  // Where too few report (levels.js, nowFew), the row already leads with how many report and says the rest are not known.
  const mon = Math.min(total, n.monitored_upstream), few = R.nowFew(s);
  return (R.nowUnknown(s) && mon ? (few ? 'Right now not known here. ' : `${R.liveHead(s)}: right now not known here. `) : '') + overflowWords()(s, generatedAt).say
    + (mon < total && !few ? ' Missing reports do not mean no spills.' : '');
}
// Today's advice from the Environment Agency, against bathing after pollution or algae: the build and the
// page cannot read it (eatoday.js), so at a designated bathing water the cell says it was not checked and
// links to the EA's page, which has it. The EA gives none elsewhere.
const eaPageFor = () => typeof eaTodayPage === 'function' ? { eaTodayPage, eaTodayId, eaTodayAdvice: typeof eaTodayAdvice === 'function' ? eaTodayAdvice : () => [],
  eaTodayLead: typeof eaTodayLead === 'function' ? eaTodayLead : () => 'Official',
  eaTodayBrief: typeof eaTodayBrief === 'function' ? eaTodayBrief : () => '',
  eaTodayFirst: typeof eaTodayFirst === 'function' ? eaTodayFirst : () => 'Read the official notice first' } : require('./eatoday.js');
// A reviewed notice (spots.json `official`) is said in its compact form, with its publisher's page, in place
// of "could not be checked", as the spot page's coverage line does (eatoday.js, eaTodayCover).
function compareAdvice(s) {
  const R = rules(), E = eaPageFor(), o = E.eaTodayAdvice(s)[0];
  if (o) return `${E.eaTodayLead ? E.eaTodayLead(s) : 'Official'}: ${htmlText(E.eaTodayBrief(s))}. ${E.eaTodayFirst(s)}.`   // follow only a restricting notice
    + (/^https:\/\/[^\s"<>]+$/.test(o.link || '') ? ` <a href="${htmlText(o.link)}">The ${htmlText(o.publisher)}'s page</a> has the latest.` : '');
  if (R.eaUnchecked(s)) {
    const id = E.eaTodayId(s), url = /^https:\/\//.test(s.classification.url || '') ? s.classification.url : id ? E.eaTodayPage('', id) : '';
    return htmlText(R.EA_UNCHECKED) + (url ? ` <a href="${htmlText(url)}">The EA's page</a> has any advice against bathing there today.` : '');
  }
  if (s.source === 'designated') return 'Not known: this update has no Environment Agency page for this bathing water.';
  if (s.source === 'sepa') return 'Not checked: SEPA’s page and the sign at the water give any advice for today.';
  if (s.trial === 'scotland') return 'None: not a designated bathing water, so SEPA gives no bathing advice for it.';
  return 'None: not a designated bathing water, so the Environment Agency gives no bathing advice for it.';
}
// Access at the spot (access.py: a desk check of the authority's guidance, for the spots from OpenStreetMap
// and the curated ones in the Peak District): what it found, in its own words, and when. A plan's row gives the status in a few words (ACCESS_WORDS,
// index.html's planWhy). Then what the spot's practical guide covers, in the planner's words (dayplan.js,
// dpConditions): until 6 Nov 2026 the cell read only the permission check, so 52 of the 56 spots whose guide
// covers parking, the path or getting in said "No access information" under a plan row saying "Its guide covers
// parking, the path, getting in". The guide is in the spot's own file (index.html, spotDetail): until it comes the
// cell says so, and a file that did not come is not known, not none. A spot with neither says so.
const ACCESS_WORDS = { restricted_guidance: 'Park guidance restricts river swimming; not checked here.', unconfirmed: 'Permission to swim at this point is not confirmed.' };
const GUIDE_ACCESS = [['parking', 'parking'], ['path', 'the path'], ['entry', 'getting in'], ['exit', 'getting out'], ['launch', 'launching']];
function compareGuide(s) {
  if (s.detail_file && !s.detail_loaded && !s.detail_missing) return vTag('none', 'Loading its guide…');
  if (s.detail_missing) return vTag('none', 'Its guide could not be loaded');
  const g = s.guide, facts = g && Array.isArray(g.facts) ? g.facts : [];
  const has = GUIDE_ACCESS.filter(([k]) => facts.some(f => f && f.topic === k)).map(([, w]) => w);
  if (!has.length) return '';
  return `Its guide covers ${has.join(', ')}. ` + (g.checked ? vTag('measured', `Checked ${htmlText(experienceWhen(g.checked))}`) : vTag('none', 'Not known when it was checked'));
}
function compareAccess(s) {
  const a = s.access, guide = compareGuide(s);
  if (!a) return guide || vTag('none', 'No access information');
  // When it was checked is its kind and time; "signs at the water not inspected" is the row's note (compareRows).
  return htmlText(a.text || ACCESS_WORDS[a.status] || 'Not known whether swimming is allowed at this point.') + ' '
    + (a.checked_at ? vTag('measured', `Checked ${htmlText(experienceWhen(a.checked_at))}`) : vTag('none', 'Not known when it was checked'))
    + (/^https:\/\//.test(a.url || '') ? ` <a href="${htmlText(a.url)}">Authority guidance</a>` : '')
    + (guide ? ` ${guide}` : '');
}
// The rows under the five days, as [label, HTML, note], for one spot; iso is the day picked, whose E. coli
// model limits the last row gives. Short cells (2 Nov 2026): the caveat every column shares is the note, which the
// table says once under the row's label (index.html, compareTable); a cell keeps only what is its own. The spot's own
// "not confirmed", official advice and missing data stay in its cell.
const vTag = (kind, words) => typeof valueTag === 'function' ? valueTag(kind, words) : `<span class="vt vt-${kind}">${words}</span>`;
function compareRating(s) {
  const cl = s.classification, sr = (s.sepa || {}).rating;
  if (s.source === 'sepa') return sr?.value ? `${htmlText(sr.value)}${sr.year ? ', ' + htmlText(sr.year) : ''} (SEPA)` : vTag('none', 'No SEPA rating in this update');
  if (cl?.class) return `${htmlText(cl.class.charAt(0).toUpperCase() + cl.class.slice(1))}${cl.year ? ', ' + htmlText(cl.year) : ''}`;
  return s.source === 'designated' ? vTag('none', 'No rating in this update') : 'Not a designated bathing water';
}
function compareSample(s, now) {
  const said = sampleWords()(s.lab_sample, now);
  if (said) return htmlText(said);
  if (s.source === 'sepa') return 'SEPA’s page has its results';
  if (s.source !== 'designated' && !s.classification) return vTag('none', 'None taken here');
  return vTag('none', s.lab_sample === null ? 'None this season' : 'None in this update');
}
function compareAlgae(s) {
  const a = s.algae;
  const said = String(a?.phrase || 'Visual check');
  return a?.date ? `${htmlText(said.charAt(0).toUpperCase() + said.slice(1))} ${vTag('measured', `Seen ${dayMonthYear(a.date)}`)}` : vTag('none', 'None recorded in this update');
}
function compareWarnings(s, generatedAt, now) {
  const said = [...flowFacts(s, now, generatedAt).filter(f => f.flood).map(f => flowSentence(f)),
    floodUnchecked(s, now, generatedAt) ? floodUncheckedLine() : '', floodUnmatched(s, now, generatedAt) ? floodUnmatchedLine() : ''].filter(Boolean);
  if (said.length) return htmlText(said.join(' '));
  if (generatedAt && hoursAgo(generatedAt, now) > FLOW_MAX_H.build) return vTag('none', 'Not known') + ' ' + vTag('stale', 'This forecast is over a day old');
  return Array.isArray(s.flood_alerts) ? 'No flood alert matched to this spot' : vTag('none', 'Not known');
}
function compareRows(s, iso, generatedAt = null, now = Date.now()) {
  const f = Object.fromEntries(evidenceRows(s, iso, generatedAt, now));
  // Official advice first, as everywhere (2 Nov 2026).
  return [["Today's official advice", compareAdvice(s)], ['Right now', compareNow(s, generatedAt), 'Live spill reports from overflows upstream'],
    ['Bathing-water rating', compareRating(s), 'From up to four seasons of samples; not today’s water quality'],
    ['Latest lab sample', compareSample(s, now), 'E. coli on the day it was taken; the Environment Agency’s page has every result'],
    ['Algae', compareAlgae(s), 'A past visual check, not a current warning. None recorded does not mean none there'],
    ['Access', compareAccess(s), 'A desk check of published sources; signs at the water not inspected'],
    ['Flood warnings', compareWarnings(s, generatedAt, now), 'Short-term pollution warnings are not fetched here: check official advice and the signs at the water'],
    ['Model limits', htmlText(f['Model limits'])]];
}
// "Too high to swim" (build_site.attach_flow_state): the river high or rising fast at a gauge on the
// spot's own river, and the Environment Agency's flood alerts and warnings in force whose area's outline
// covers the spot's point on its water, or reaches its lake (build_site.attach_flow_state), the most
// severe first: "in force here", since the EA's outline says where an alert applies. A different hazard
// from pollution, so never part of the level. Each is said only
// while it can still be true when read: not from a gauge reading over a day old (flows.MAX_READING_AGE_H),
// a rise whose last reading is over six hours old, or a build over a day old. So a stale reading never
// shows "River high", whether the build found it stale or it went stale on a phone since.
const FLOW_MAX_H = { reading: 24, rise: 6, build: 24 };
const FLOOD_SERVICE = 'https://check-for-flooding.service.gov.uk/';
const hoursAgo = (iso, now) => { const t = Date.parse(iso); return Number.isNaN(t) ? Infinity : (now - t) / 36e5; };
const clockTime = iso => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London' });
function flowFacts(s, now = Date.now(), generatedAt = null) {
  if (generatedAt && hoursAgo(generatedAt, now) > FLOW_MAX_H.build) return [];
  const rs = s.river_state || {}, out = [];
  const current = !rs.stale && !!rs.station && hoursAgo(rs.observed_at, now) <= FLOW_MAX_H.reading;
  if (s.flow_state === 'high' && current) out.push({ lead: 'River high', say: `the gauge at ${rs.station} is above its usual range` });
  else if (s.flow_state === 'rising fast' && current && typeof rs.rise_6h_m === 'number' && hoursAgo(rs.rise_to, now) <= FLOW_MAX_H.rise)
    out.push({ lead: 'River rising fast', say: `the gauge at ${rs.station} rose ${rs.rise_6h_m.toFixed(2)} m between ${clockTime(rs.rise_from)} and ${clockTime(rs.rise_to)}` });
  const fl = (s.flood_alerts || []).filter(f => f && f.severity);
  if (fl.length) out.push({ flood: true, lead: `${fl[0].severity} in force here`, area: fl[0].area || '', url: fl[0].url || '', more: fl.length - 1 });
  return out;
}
// null is "the EA did not answer" (after one retry, build_site.attach_flow_state), which must not read
// as none in force ([]); a spot without the field (an unlisted point) says nothing. Said quietly, under
// the level tile, and not beside the answer: in bold above the five days it read like a hazard (48 of
// 105 pages, 16 Oct 2026). Not from a build over a day old, as flowFacts.
const floodUnchecked = (s, now = Date.now(), generatedAt = null) =>
  s.flood_alerts === null && !(generatedAt && hoursAgo(generatedAt, now) > FLOW_MAX_H.build);
const floodUncheckedLine = (html = false) => 'Flood warnings not checked for this forecast. '
  + (html ? `<a href="${FLOOD_SERVICE}">See the Environment Agency</a>.` : `See the Environment Agency: ${FLOOD_SERVICE}`);
// Alerts in force that could not be matched to this spot (flows.split_flood_alerts, "unknown": for its
// own river or lake but an area that does not cover it, or an area with no outline or no named water):
// said, neutrally, beside the unchecked line, never as a named warning and never as none. Alerts for
// other water (another river, the coast) are not this spot's and are not said (`flood_alerts_other`).
// Not from a build over a day old.
const floodUnmatched = (s, now = Date.now(), generatedAt = null) =>
  Array.isArray(s.flood_alerts) && s.flood_alerts_unmatched > 0 && !(generatedAt && hoursAgo(generatedAt, now) > FLOW_MAX_H.build);
const floodUnmatchedLine = (html = false) => 'A flood alert or warning is in force that could not be matched to this spot. '
  + (html ? `<a href="${FLOOD_SERVICE}">Check the Environment Agency's flood map</a>.` : `Check the Environment Agency's flood map: ${FLOOD_SERVICE}`);
// One fact as a sentence: plain text for the comparison, or HTML for the answer (escaped here, with
// the lead in bold and the flood area linked to the Environment Agency's page for it).
const htmlText = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c]);
function flowSentence(f, html = false) {
  const e = html ? htmlText : x => x, lead = html ? `<b>${e(f.lead)}</b>` : f.lead;
  if (!f.flood) return `${lead}: ${e(f.say)}.`;
  const area = !f.area ? '' : html && f.url ? `<a href="${e(f.url)}">${e(f.area)}</a>` : e(f.area);
  return `${lead} (Environment Agency)${area ? ': ' + area : ''}${f.more ? ` and ${f.more} more` : ''}.`;
}
// The Environment Agency's River Thames stream warnings (thames_stream.py, docs/THAMES-STREAM-WARNINGS-2026-11.md): the
// board for the spot's lock reach, or for the reaches either side of the lock it is beside, in the Agency's own words,
// with the time the Agency gave. Beside the river state, never part of the level, never a colour. A reading that
// failed, a reach the page did not list, or a page over THAMES_STALE_H hours old when read (the build's rule too) is
// "reading unavailable", never "no warning". The words decide whether it is a warning: anything but "No stream
// warnings" is one (thames_stream.NONE_WORDS).
const THAMES_PAGE = 'https://www.gov.uk/guidance/river-thames-current-river-conditions';
const THAMES_STALE_H = 30;   // the page's longest normal gap between updates, 29.9 h (docs/THAMES-STREAM-WARNINGS-2026-11.md)
const THAMES_NONE = /^\s*no stream warnings?\.?\s*$/i;
const thamesWhen = iso => new Date(iso).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London' });
function thamesStream(s, now = Date.now()) {
  const t = s && s.thames_stream, reaches = t && Array.isArray(t.reaches) ? t.reaches.filter(r => r && r.reach) : [];
  if (!reaches.length) return null;
  const age = t.updated_at ? hoursAgo(t.updated_at, now) : Infinity;
  const why = t.state === 'failed' || !t.updated_at || age === Infinity ? 'failed'
    : t.state === 'stale' || age > THAMES_STALE_H ? 'stale'
    : reaches.some(r => typeof r.status !== 'string' || !r.status.trim()) ? 'missing' : '';
  return { state: why ? 'unavailable' : reaches.some(r => !THAMES_NONE.test(r.status)) ? 'warning' : 'none', why, reaches,
    updatedAt: t.updated_at || null, lock: reaches.length > 1 ? t.lock || null : null };
}
// One sentence. html: escaped, the page linked; bold: the lead in bold (the answer's line, index.html flowLine); tail:
// false leaves off "not part of the pollution level", which the answer's line says once for all its hazards.
function thamesStreamLine(s, now = Date.now(), html = false, { bold = false, tail = true } = {}) {
  const x = thamesStream(s, now);
  if (!x) return '';
  const e = html ? htmlText : v => String(v);
  const lead = x.state === 'warning' ? 'Thames stream warning' : 'Thames stream warnings';
  const where = x.lock ? `either side of ${x.lock}` : x.reaches.map(r => r.reach).join(' and ');
  const page = html ? `<a href="${THAMES_PAGE}">the Environment Agency's River Thames conditions</a>` : `the Environment Agency's River Thames conditions (${THAMES_PAGE})`;
  const head = `${bold && html ? `<b>${lead}</b>` : lead} (Environment Agency), ${e(where)}:`;
  if (x.state === 'unavailable') {
    const why = x.why === 'stale' ? `The last update, ${thamesWhen(x.updatedAt)}, is too old to use.`
      : x.why === 'missing' ? 'The Agency\'s page did not list this reach in this update.' : 'The Agency\'s page could not be read for this forecast.';
    return `${head} reading unavailable. ${e(why)} This does not mean there is no warning: check ${page} or the boards at the lock.`;
  }
  const said = x.reaches.length > 1 ? x.reaches.map(r => `${e(r.reach)}, “${e(r.status.trim())}”`).join('; ') : `“${e(x.reaches[0].status.trim())}”`;
  const apart = !tail ? '' : x.state === 'warning' ? ' A separate hazard, not part of the pollution level.' : ' Not part of the pollution level.';
  return `${head} ${said}. Updated ${thamesWhen(x.updatedAt)}.${apart} Every reach is on ${page}.`;
}
// The river's cloudiness today at a river spot, from an Environment Agency turbidity sensor on its own river (`clarity`,
// build_site.attach_clarity; docs/SONDE-READINGS-CONTRACT-v1.md, version 1.1; docs/DESIGN.md, "River cloudiness in the
// conditions"). The build compares the reading with the same sensor's usual over 30 days and gives a word; the page only
// says it, with where the sensor is and when it read, while the reading is under a day old. Older, or none: no current
// reading, as the river level says. A sensor with no usual (quiet for weeks) gets nothing. A reading of the river now:
// never a forecast, never part of the level, and not a bacteria test.
const CLARITY_MAX_H = 24;
const CLARITY_WORDS = { cloudier: 'Cloudier than usual', clearer: 'Clearer than usual', usual: 'About as cloudy as usual' };
const CLARITY_NOT = 'Not a bacteria test.';
function clarityNow(s, now = Date.now()) {
  const c = s && s.kind !== 'lake' ? s.clarity : null;
  if (!c || !c.station) return null;
  const age = c.observed_at ? hoursAgo(c.observed_at, now) : Infinity;
  const fresh = !!c.word && CLARITY_WORDS[c.word] && age >= -1 && age <= CLARITY_MAX_H;
  if (!fresh && typeof c.usual_ntu !== 'number') return null;
  const km = typeof c.river_km === 'number' ? (c.river_km < 10 ? c.river_km.toFixed(1) : String(Math.round(c.river_km))) : null;
  const where = c.direction === 'at' || km === null ? 'EA sensor at the spot' : `EA sensor ${km} km upstream`;
  const day = t => new Date(t).toLocaleDateString('en-GB', { timeZone: 'Europe/London' });
  const when = c.observed_at && Number.isFinite(Date.parse(c.observed_at))
    ? (day(c.observed_at) === day(now) ? clockTime(c.observed_at)
      : new Date(c.observed_at).toLocaleString('en-GB', { weekday: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London' }).replace(',', ''))
    : '';
  return fresh ? { word: c.word, value: CLARITY_WORDS[c.word], where, when, ntu: c.ntu, usual: c.usual_ntu, url: c.url }
    : { word: null, value: 'No current reading', where, when, ntu: null, usual: c.usual_ntu, url: c.url };
}
// One line: "Cloudier than usual for this river today (EA sensor 7.5 km upstream, 08:15). Not a bacteria test."
function clarityLine(s, now = Date.now(), html = false) {
  const x = clarityNow(s, now);
  if (!x) return '';
  const e = html ? htmlText : v => String(v);
  if (!x.word) return `River cloudiness: no current reading (${e(x.where)}${x.when ? `, last read ${e(x.when)}` : ''}).`;
  return `${x.value} for this river today (${e(x.where)}, ${e(x.when)}). ${CLARITY_NOT}`;
}
// A list kept in localStorage (saved spots, the swim log), read back safely: anything but an array
// (a hand edit, another version's format, a broken write) reads as empty, and entries keep() turns
// down are dropped, so that the page cannot stop on them.
function storedList(text, keep = () => true) {
  let v; try { v = JSON.parse(text || '[]'); } catch (e) { return []; }
  return Array.isArray(v) ? v.filter(keep) : [];
}
function comparisonIds(ids, available) {
  const valid = new Set(available.map(s => s.id));
  return [...new Set(ids.filter(id => valid.has(id)))].slice(0,3);
}
if (typeof module === 'object' && module.exports) module.exports = {evidenceRows, compareDays, weekCells, compareNow, compareAdvice, compareAccess, compareRows, ACCESS_WORDS,
  comparisonIds, storedList, flowFacts, flowSentence, floodUnchecked, floodUncheckedLine, floodUnmatched, floodUnmatchedLine,
  thamesStream, thamesStreamLine, THAMES_PAGE, THAMES_STALE_H, clarityNow, clarityLine, CLARITY_MAX_H, CLARITY_WORDS};
