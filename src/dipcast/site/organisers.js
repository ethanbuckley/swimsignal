// The organisers' page (organisers.html): an event organiser picks a listed spot and the day of the
// event. Within the five days the page gives that day's level, why and how sure, by the site's own
// rules (levels.js, so it never disagrees with the spot's page, the embed or an alert); further ahead
// it says when the forecast for that day first appears and what is known now. Always: the storm
// overflows upstream, from the spot's forecast (contributors and upstream_summary in spots.json, and
// every one of them from data/upstream/<id>.json where there are more), as a table and as a CSV file
// that carries the credits. The checklist and the print layout are in the page.
// Nothing is stored or sent: the spot and the day are after the # in the address.
//
// A plain script, as embed.js: organisers.html loads levels.js first, and this file finds its names
// there; Node requires both for the tests (tests/site_organisers.test.cjs). Everything sits inside
// `Organisers`, so no name here can clash with one of levels.js's.
const Organisers = (() => {
  const R = typeof module === 'object' && module.exports ? require('./levels.js')
    : { ORDER, COVER, NO_FORECAST, NO_OVERFLOWS, NO_RIVER, OTHER_RISKS, setToday, today, readerDay, fromDay, rank, risk, level, dayHeadline, daily, ecoliBand, poorLowEcoli, ECOLI_POOR_SAID, ecoliUntested, ECOLI_OFF_SAID, poorAdvice,
      overflowNames, overflowWhere, companyName, allUpstream, tooFarSaid, WEIGHT_SAID };   // levels.js's globals
  // The reader's day, as the swimmer pages take it (levels.js, readerDay and fromDay): with the build's date, between
  // midnight and the next build this page called yesterday "Today" (docs/RELIABILITY-CHECKS-2026-11.md, "Midnight";
  // these pages were left on the build's day then, and moved on 11 December 2026). Each row keeps its own date.
  const readerSet = (data, now) => { const built = String(data.generated_at).slice(0, 10), day = R.readerDay(data.generated_at, now);
    R.setToday(day); for (const x of data.spots || []) R.fromDay(x, day, built); };
  const PAGE_ID = /^[A-Za-z0-9_-]+$/;   // the app and build_site.py use the same rule
  // spotdate.js: the calendar file and the alerts for a date, shared with a plan's outing (outing.js). Asked
  // for when used, so the sites view and the decision record, which load this file for its words, need not load it.
  const SD = () => typeof module === 'object' && module.exports ? require('./spotdate.js') : SpotDate;
  // Reviewed official advice, in the compact form the app's rows use (eatoday.js, eaTodayBrief), above the
  // day's level and apart from it. Without eatoday.js loaded, none.
  const brief = typeof module === 'object' && module.exports ? require('./eatoday.js').eaTodayBrief
    : typeof eaTodayBrief === 'function' ? eaTodayBrief : () => '';
  // "Follow it first" only for a notice that restricts swimming (eatoday.js, eaTodayFirst); an older eatoday.js, read it.
  const first = typeof module === 'object' && module.exports ? require('./eatoday.js').eaTodayFirst
    : typeof eaTodayFirst === 'function' ? eaTodayFirst : () => 'Read the official notice first';
  const label = typeof module === 'object' && module.exports ? require('./eatoday.js').eaTodayLabel
    : typeof eaTodayLabel === 'function' ? eaTodayLabel : () => 'Official notice';   // "Official advice" only where it restricts swimming
  const official = s => { const o = brief(s); return o ? `<p class="o-tag"><b>${label(s)}:</b> ${esc(o)}. Not part of the level below; ${first(s).toLowerCase()}.</p>` : ''; };
  const DAYS = 5, AHEAD = DAYS - 1;      // the forecast's days: the day it is issued for and the four after it
  const STALE_MIN = 8 * 60;              // the app's "Stale" notice waits as long (index.html, STALE_MIN)
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  const nil = v => v === null || v === undefined;
  const localISO = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
  const addDays = (iso, n) => { const d = new Date(iso + 'T12:00:00'); d.setDate(d.getDate() + n); return localISO(d); };
  const longDate = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
  const pct = p => p > 0 && p < 0.005 ? 'under 1%' : Math.round(p * 100) + '%';
  const hoursAway = h => h < 1 ? 'under an hour' : `about ${Math.round(h)} h`;
  const ago = m => { const t = Math.max(0, Math.round(m)); return t < 60 ? `${t} min` : t % 60 ? `${Math.floor(t / 60)} h ${t % 60} min` : `${t / 60} h`; };
  const tone = l => l === R.NO_OVERFLOWS || l === R.NO_RIVER ? 'clear' : R.ORDER[l] === undefined ? 'na' : l.replace(' ', '');   // index.html's
  const isolated = s => R.level(s) === R.NO_RIVER;
  const spotHref = id => PAGE_ID.test(id) ? `spot/${id}/` : `./?spot=${encodeURIComponent(id)}`;

  // How many of the overflows upstream are expected to spill on a day, as a clause, and how good a
  // forecast this far ahead has been: index.html's spilling() and howSure(), word for word, so that a
  // day reads here as it does in the spot's own day detail. This record gives howSure()'s figure in
  // view; the spot's page puts it in words and folds the figure (#504). tests/site_organisers.test.cjs
  // checks that index.html still has the same words.
  const spilling = (x, total) => { const e = x.expected_spilling_overflows; if (nil(e)) return '';
    const k = Math.round(e);
    return k >= total ? (total === 1 ? 'the overflow upstream is expected to spill' : `all ${total} overflows upstream are expected to spill`)
      : k >= 1 ? `about ${k} of the ${total} overflows upstream ${k === 1 ? 'is' : 'are'} expected to spill`
      : R.ORDER[x.label] ? 'a spill from a nearby overflow upstream is possible'
      : `a spill from ${total === 1 ? 'the overflow' : `one of the ${total} overflows`} upstream is possible, not expected`; };
  const r5 = x => Math.round(x * 20) * 5 + '%';
  const howSure = (k, j, water) => `In tests on past years, spill forecasts this far ahead were about ${r5(k.spill[j])} as good as same-day ones`
    + (water ? `, and water-quality ones about ${r5(k.water[j])}` : '') + '.';
  // An overflow's chance of a spill on day j, and the three that count most that day (chance times
  // model weight), as index.html's dayOverflows() picks them.
  const spillOn = (c, j) => c.p_spill_days ? c.p_spill_days[j] : j === 0 ? c.p_spill_today : j === 1 ? c.p_spill_tomorrow : undefined;
  const topOn = (s, j) => (s.contributors || []).map(c => [c, spillOn(c, j)]).filter(([c, p]) => !nil(p) && c.weight * p >= 0.001)
    .sort((a, b) => b[0].weight * b[1] - a[0].weight * a[1]).slice(0, 3);

  // ------------------------------------------------------------------ the event day
  // Where the day (iso) falls against the forecast: 'past', 'in' one of its five days (x, the day's
  // forecast, null for a spot that has none; j, days ahead), or 'later', with the day its forecast
  // first appears.
  function when(s, iso) {
    const t = R.today();
    if (iso < t) return { state: 'past' };
    if (iso > addDays(t, AHEAD)) return { state: 'later', from: addDays(iso, -AHEAD) };
    const days = (s.days || []).slice(0, DAYS), x = days.find(d => d.date === iso) || null;
    return { state: 'in', x, j: x ? days.indexOf(x) : Math.round((Date.parse(iso) - Date.parse(t)) / 864e5) };
  }
  const row = (label, body) => body ? `<dt>${label}</dt><dd>${body}</dd>` : '';
  // The Environment Agency's rating, on the event day: advice against bathing is named as levels.js
  // words it for that day (poorAdvice), in or out of the bathing season.
  function rating(s, iso) {
    const sr = (s.sepa || {}).rating;
    if (s.source === 'sepa') return row('SEPA rating', sr?.value ? `${esc(sr.value)}, for ${esc(sr.year)}. SEPA's page has its samples and any advice against bathing, which SwimSignal does not include.` : 'A SEPA designated bathing water; no rating in this update.');
    if (s.trial === 'scotland') return row('Bathing water', 'Not a designated bathing water, so SEPA does not test it for bathing.');
    const cl = s.classification; if (!cl) return s.source === 'designated' ? '' : row('Bathing water', 'Not a designated bathing water, so the Environment Agency does not test it for bathing.');
    const page = cl.url ? ` <a href="${esc(cl.url)}">The Environment Agency's page</a> has its samples and any advice against bathing after pollution or algae, which SwimSignal does not include.` : '';
    if (!cl.class) return row('Environment Agency rating', `A designated bathing water too new to have a rating.${page}`);
    const c = String(cl.class).toLowerCase();
    return row(`Environment Agency rating, ${esc(cl.year)}`, `${c === 'poor' ? R.poorAdvice(iso) : `${cap(c)}, from its samples over up to four seasons.`}${page}`);
  }
  // A day inside the forecast: the level with "risk" and what set it (levels.js, dayHeadline), then
  // the rows of the spot's day detail: the spills, the water, the rain, how far ahead, the rating.
  function within(s, iso, w, data) {
    const total = (s.upstream_summary || {}).overflows || 0, x = w.x, head = R.dayHeadline(s, iso);
    const lv = !R.daily(s) ? R.level(s) : x ? R.risk(s, x).level : null;
    let h = `<p class="ev-level ${tone(lv)}">${esc(head)}</p>`;
    if (lv === R.NO_OVERFLOWS || lv === R.NO_RIVER) h += `<p class="ev-say">${esc(R.OTHER_RISKS)}</p>`;
    const rows = [];
    if (R.daily(s) && x) {
      if (nil(x.risk)) rows.push(row('Sewage spills upstream', 'The rainfall forecast for this day has not arrived, so there is no figure.'));
      else { const i = x.risk * 100, top = topOn(s, w.j);
        rows.push(row('Sewage spills upstream', `${cap(x.label)} risk: ${spilling(x, total)}. Sewage spill risk <b>${i > 0 && i < 0.5 ? 'under 1' : Math.round(i)}</b> of 100, after travel time, die-off and dilution.`
          + (top.length ? ` Counting most that day: ${top.map(([c, p]) => `${esc(R.overflowNames(c).plain)} (spill chance ${pct(p)}, weight ${pct(c.weight)})`).join('; ')}.` : ''))); }
      // What the overflows upstream are doing at the issue time, whatever day is picked: a release can change things
      // quickly, and its water takes hours to days to arrive (30 Oct 2026, from an event organiser's comment). The ones
      // not reporting are said as unknown, never as dry; the forecast's own issue time is under the rows.
      if (total) rows.push(row('Spills at the last update', orgNow(s.now || {}, total)));
      const band = R.ecoliBand(s, x);
      // Out of season no figure: the words the spot's page gives in its place (levels.js, ECOLI_OFF).
      if (band && R.ecoliUntested(x)) rows.push(row('Water quality', esc(R.ECOLI_OFF_SAID)));
      else if (band) rows.push(row('Water quality', `Chance a water sample would show E. coli over 900 per 100 ml: <b>${Math.round(x.p_ecoli_gt900 * 100)}%</b>. ${R.poorLowEcoli(s, x) ? R.ECOLI_POOR_SAID : `${cap(band)} risk.`}`));
      else if ((s.location || {}).mode === 'lake') rows.push(row('Water quality', 'Not estimated: the E. coli model showed no skill on lakes.'));
      if (!nil(x.rain_48h_mm)) rows.push(row('Rain here', `${Math.round(x.rain_48h_mm)} mm in the 2 days to midday.`));
    } else if (R.daily(s)) rows.push(row('Sewage spills upstream', 'No forecast for this day in this update.'));
    if (s.algae && /algae/.test(head)) rows.push(row('Algae at the last check', `The Environment Agency's sampler saw ${esc(s.algae.phrase)} on ${esc(s.algae.date)}. Some algae are toxic; the check cannot tell which.`));
    rows.push(rating(s, iso));
    if (R.daily(s)) rows.push(row('How far ahead', w.j === 0 ? 'The day this forecast was issued for.'
      : `${w.j} day${w.j === 1 ? '' : 's'}. ${data.lead_skill ? howSure(data.lead_skill, w.j, x && !nil(R.ecoliBand(s, x))) + ' ' : ''}The rain forecast behind it can still change.`));
    return h + `<dl class="fields">${rows.join('')}</dl>`;
  }
  // ------------------------------------------------------------------ the event week
  // For a day beyond the forecast (docs/MARKETS-2026-10.md, T4): the three laboratory tests British
  // Triathlon's water quality guidance (2025, p. 9) suggests for a one-off event, a month, two weeks
  // and a week before; the day the forecast first covers the event; and the event. The checklist in
  // organisers.html words the same guidance. A month before is the same day of the month before,
  // or its last day where that month is shorter (31 March: 28 February).
  const realDate = iso => { if (!ISO.test(String(iso))) return false; const d = new Date(iso + 'T00:00:00Z'); return !isNaN(d) && d.toISOString().slice(0, 10) === iso; };
  function monthBefore(iso) {
    const [y, m, d] = iso.split('-').map(Number), py = m === 1 ? y - 1 : y, pm = m === 1 ? 12 : m - 1;
    const last = new Date(Date.UTC(py, pm, 0)).getUTCDate();
    return `${py}-${String(pm).padStart(2, '0')}-${String(Math.min(d, last)).padStart(2, '0')}`;
  }
  // [{date, kind, what, summary}] in date order, or null for a date that is not one.
  function eventDates(iso) {
    if (!realDate(iso)) return null;
    const test = (date, n, when) => ({ date, kind: `test${n}`, what: `Laboratory test, ${when}`, summary: `Laboratory water test, ${when.replace(/^about /, '')} the event` });
    return [test(monthBefore(iso), 1, 'about a month before'), test(addDays(iso, -14), 2, 'two weeks before'),
      { ...test(addDays(iso, -7), 3, 'a week before'), what: 'Laboratory test, a week before: the last in time to change plans' },
      { date: addDays(iso, -AHEAD), kind: 'forecast', what: 'The forecast first covers the event day', summary: 'The forecast first covers the event' },
      { date: iso, kind: 'event', what: 'The event', summary: 'Event day' }];
  }
  // A date in words, with its year when that is not this one: an event can be booked a year ahead.
  const dateWords = iso => longDate(iso) + (iso.slice(0, 4) === R.today().slice(0, 4) ? '' : ' ' + iso.slice(0, 4));
  const TESTS_SAY = 'For a one-off event, British Triathlon\'s water quality guidance suggests laboratory tests a month, two weeks and a week before. '
    + 'A sample shows the water when it was taken, and the result takes at least 48 hours.';
  function eventWeek(s, iso) {
    const t = R.today();
    const rows = eventDates(iso).map(d => row(esc(dateWords(d.date)), d.what + (d.date < t ? '. This date has passed.' : '')));
    return `<h3 id="dates-h">Dates to plan for</h3><p>${TESTS_SAY}</p><dl class="fields">${rows.join('')}</dl>`
      + '<p class="actions screen-only"><button type="button" class="btn" id="ics">Add these dates to your calendar</button></p>'
      + '<p class="small muted screen-only">A calendar file for Apple Calendar, Google Calendar or Outlook, made in this browser: nothing is sent.</p>';
  }

  // The dates as an iCalendar file (RFC 5545; the lines, folding and escapes are spotdate.js's): all-day
  // events, the tests that have not passed, the day the forecast first covers the event, and the event. A
  // UID per event and spot, so importing the file again updates the calendar's copies rather than adding more.
  const icsFold = line => SD().icsFold(line);
  function ics(s, iso, base, now = Date.now()) {
    const { icsEsc, icsDay, icsStamp: stamp, icsCalendar } = SD();
    const t = R.today(), link = `${base}organisers.html${toHash(s.id, iso)}`, host = new URL(base).hostname;
    const say = {
      test: `${TESTS_SAY} Ask a UKAS-accredited laboratory what is worth doing. The event is on ${dateWords(iso)}.`,
      forecast: `SwimSignal's pollution risk forecast for ${dateWords(iso)} first appears today, as the last of its five days, and is updated several times a day. A forecast, not a water test.`,
      event: 'A forecast, not a water test: check the signs at the water before you swim.' };
    const events = eventDates(iso).filter(d => d.date >= t).map(d => ['BEGIN:VEVENT', `UID:${iso}-${d.kind}-${s.id}@${host}`, `DTSTAMP:${stamp(now)}`,
      `DTSTART;VALUE=DATE:${icsDay(d.date)}`, `DTEND;VALUE=DATE:${icsDay(addDays(d.date, 1))}`, `SUMMARY:${icsEsc(`${d.summary}: ${s.name}`)}`,
      `DESCRIPTION:${icsEsc(`${say[d.kind.replace(/\d$/, '')]} ${link}`)}`, `URL:${link}`, 'TRANSP:TRANSPARENT', 'END:VEVENT']);
    return icsCalendar('-//SwimSignal//Event dates//EN', events);
  }

  // ------------------------------------------------------------------ alerts for the date
  // "Alert me about this date" (push/README.md, "Alerts for a date"): the push Worker tells this
  // browser when the day's forecast first appears, and after that when it moves to or from high risk or the official
  // notice changes (the Worker's dates.js says when). Shown only
  // where the site's alerts are on and the build says the Worker takes dates (spots.json's
  // push.dates, set by the repository variable DIPCAST_PUSH_DATES),
  // and only in a browser that has alerts on already: turning them on, and its consent, is the Saved
  // page's. The list, its cap, what is kept in this browser and the request are spotdate.js's, which a
  // plan's outing (outing.js) shares, so the two add to and stop from one list of up to MAX_DATES.
  const MAX_DATES = 10;   // SpotDate.MAX_DATES (the Worker's cap, push/src/dates.js), a test checks they agree
  const dateAlertsOn = data => SD().dateAlertsOn(data);
  const keptDates = (raw, endpoint, t) => SD().keptDates(raw, endpoint, t);
  const hasDate = (list, spot, date) => SD().hasDate(list, spot, date);
  const withDate = (list, spot, date, on) => SD().withDate(list, spot, date, on);
  // What the control says: sub, whether this browser has alerts on; list, the dates it has asked for.
  function dateAlert(sub, list, spot, iso, from) { return '<h3 id="alert-h">Alerts for this date</h3>' + dateAlertBody(sub, list, spot, iso, from); }
  function dateAlertBody(sub, list, spot, iso, from) {
    const later = 'its risk moves to or from high or very high, or an official notice changes';
    const when = ' Risk changes are sent once a day, from about 6pm. A rise for today or tomorrow, or a notice change, does not wait.';
    const what = (from ? `A notification when the forecast for this day first appears, on ${dateWords(from)}. After that, only if ${later}.`
      : `A notification only if ${later.replace('its risk', 'this day\'s risk')}.`) + when;
    if (!sub) return '<p class="small">First turn on alerts in this browser, from the <a href="saved/">Saved page</a>.</p>';
    if (hasDate(list, spot, iso)) return `<p class="ev-say"><b>Alerts are on for this date.</b> ${what}</p>`
      + '<p class="actions"><button type="button" class="btn" id="date-alert-btn" data-on="1">Stop alerts for this date</button></p>';
    if (list.length >= MAX_DATES) return `<p class="small">You have alerts for ${MAX_DATES} dates, the most there can be. Stop one of them to add this one.</p>`;
    return `<p class="ev-say">${what}</p><details class="fold"><summary>What asking sends</summary><p class="small">Asking sends this spot and this date, with your browser's push address, `
      + `to SwimSignal's alert service, and nothing else about you. It keeps up to ${MAX_DATES} dates and forgets each one after it has passed. `
      + 'Turning alerts off on the Saved page deletes them all. An alert can be late or not come at all, so no alert does not mean the water is clean. '
      + '<a href="privacy.html">Privacy notice</a>.</p></details>'
      + '<p class="actions"><button type="button" class="btn" id="date-alert-btn">Alert me about this date</button></p>';
  }
  const alertSlot = (data, w) => dateAlertsOn(data) && w.state !== 'past'
    ? `<div class="screen-only" id="date-alert" data-from="${w.state === 'later' ? esc(w.from) : ''}"></div><p class="small muted screen-only" id="date-alert-msg" aria-live="polite"></p>` : '';

  // A day beyond the forecast: when its forecast first appears, and what is known now.
  function later(s, iso, from) {
    const total = (s.upstream_summary || {}).overflows || 0, km = (s.assumptions || {}).max_upstream_km || 60;
    let h = `<p>The forecast for ${dateWords(iso)} first appears on <b>${dateWords(from)}</b>, as the last of its five days, and is updated several times a day after that.</p>`;
    const rows = [];
    if (isolated(s)) rows.push(row('Storm overflows', `The river network links no monitored storm overflow to this lake, so there is no sewage spill score here. ${esc(R.OTHER_RISKS)}`));
    else if (s.error) rows.push(row('Forecast', esc(R.COVER[R.level(s)] || 'No forecast in this update')));
    else if (!total) rows.push(row('Storm overflows', `None monitored within ${km} km upstream, so there is no sewage spill score here. ${esc(R.OTHER_RISKS)}`));
    else rows.push(row('Storm overflows', `${total} monitored upstream, listed below with how often each spills in a year.${R.tooFarSaid(s) ? ' ' + esc(R.tooFarSaid(s)) : ''}`));
    rows.push(rating(s, iso));
    return h + `<p class="ev-say">What is known now:</p><dl class="fields">${rows.join('')}</dl>`;
  }
  function forecast(s, iso, data, now) {
    const w = when(s, iso), age = (now - Date.parse(data.generated_at)) / 60000;
    const issued = new Date(data.generated_at).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    let h = `<h3 id="day-h">${w.state === 'later' ? dateWords(iso) : longDate(iso)}</h3>`;
    if (w.state === 'past') return h + '<p>That day has passed. Pick the day of your event.</p>';
    h += official(s);
    if (w.state === 'later') return h + later(s, iso, w.from) + eventWeek(s, iso) + alertSlot(data, w);
    if (age > STALE_MIN) h += `<p class="notice" role="alert"><b>Stale.</b> This forecast is ${ago(age)} old: the automatic update has not run since. Treat it as out of date.</p>`;
    return h + within(s, iso, w, data)
      + `<p class="check">A forecast, not a water test: check the signs at the water before you swim. Issued ${esc(issued)}; it is updated several times a day, so look again the evening before and on the morning of the event.</p>`
      + `<p class="ev-links"><a href="record.html#spot=${esc(encodeURIComponent(s.id))}&amp;day=${iso}">Print a decision record for this day</a></p>`   // record.js
      + alertSlot(data, w);
  }

  // ------------------------------------------------------------------ the overflows upstream
  // The spot's overflows, most reach first. The forecast file keeps the ten with the most reach and
  // spill chance this week (build_site.KEEP_CONTRIBUTORS); where there are more, the page loads every
  // one from data/upstream/<id>.json (build_site.write_upstream) and passes them as `full`: an array,
  // or 'loading' or 'failed' while it has not got them. An event weeks away is better ordered by reach
  // alone, which does not change with the weather.
  // How many overflows the table shows before the fold, as the overflow history page does (profile.SHOWN).
  const OVERFLOWS_SHOWN = 10;
  const listOf = (s, full) => Array.isArray(full) && full.length ? full : (s.contributors || []);
  // Each overflow's plain name first (levels.js, plainName: "Grassington sewage works overflow"), then the
  // company's, which is the one to look it up by: under it in the table, beside it in the CSV.
  function overflowRows(s, full) {
    return listOf(s, full).slice().sort((a, b) => b.weight - a.weight).map(c => ({ ...R.overflowNames(c),
      site_id: c.site_id, site_name: c.site_name ?? c.site_id, company: R.companyName(c.company || ''), into: c.receiving_watercourse || '',
      km: Math.round(((c.distance_km || 0) + (c.lake_distance_km || 0)) * 10) / 10, travel_h: c.travel_h, reach: c.weight,
      // One in the same lake (no river between) is across it, not upstream; where is levels.js's overflowWhere.
      in_lake: (c.lake_distance_km || 0) > 0 && (c.distance_km || 0) < 0.05, where: R.overflowWhere(c),
      spills: c.lta_spills, spill_hours: c.spill_hours, live: !!c.has_live, lat: c.lat, lon: c.lon }));
  }
  const num = (v, d = 0) => nil(v) || Number.isNaN(Number(v)) ? '–' : Number(v).toFixed(d);
  // A feed's name escaped, and free to break after its _, / or &, and nowhere else inside a word:
  // "North_CSO_Princetown" and "WEIR BROOK&TRIB OF WEIR BROOK" widened the table past its column.
  const brk = s => esc(s).replace(/(_|\/|&amp;)(?=\S)/g, '$1<wbr>');
  function overflows(s, full) {
    const u = s.upstream_summary || {}, total = u.overflows || 0, all = R.allUpstream(s), km = (s.assumptions || {}).max_upstream_km || 60, list = overflowRows(s, full);
    let h = '<h3 id="ov-h">Storm overflows upstream</h3>';
    if (isolated(s)) return h + '<p>The river network links no monitored storm overflow to this lake.</p>';
    if (s.error) return h + '<p>This spot has no forecast in this update, so its overflows are not listed.</p>';
    if (!total) return h + `<p>No monitored storm overflow is within ${km} km upstream along the river network.</p>`;
    h += `<p>${total === 1 ? 'One monitored storm overflow is' : `${total} monitored storm overflows are`} within ${km} km upstream along the river network`
      // with_live_feed is what reported live when the forecast was made (forecast.py, monitored_upstream), so the rest
      // includes monitors that were offline in a feed: Henley's one "had no live feed" here while its history page
      // and the spot's page said it was in Thames Water's feed and gave no reading (5 Nov 2026).
      + (u.without_live_feed ? `: at the last update ${u.with_live_feed} reported ${u.with_live_feed === 1 ? 'its' : 'their'} status live and ${u.without_live_feed} gave no live reading, so SwimSignal forecasts ${u.without_live_feed === 1 ? 'it' : 'them'} from rain and ${u.without_live_feed === 1 ? 'its' : 'their'} yearly record alone`
        : total === 1 ? ', reporting live at the last update' : ', all reporting live at the last update') + '.'
      + (u.max_travel_h ? ` Sewage from the farthest takes ${hoursAway(u.max_travel_h)} to arrive.` : '') + (R.tooFarSaid(s) ? ' ' + esc(R.tooFarSaid(s)) : '') + '</p>';
    if (list.length < all) h += full === 'loading' ? `<p>The table lists the ${list.length} that matter most in the current forecast while the other ${all - list.length} load.</p>`
      : `<p>The table lists the ${list.length} that matter most in the current forecast: the full list of ${all} could not be loaded. Try again later.</p>`;
    const cell = (l, v, cls = '') => `<td${cls ? ` class="${cls}"` : ''} data-l="${l}">${v}</td>`;
    const table = rows => '<div class="tw"><table class="ovt"><thead><tr><th scope="col">Overflow</th><th scope="col">Company</th><th scope="col">Discharges into</th>'
      + '<th scope="col" class="num">Distance</th><th scope="col" class="num">Travel</th><th scope="col" class="num">Weight</th>'
      + '<th scope="col" class="num">Spills a year</th><th scope="col" class="num">Hours spilling</th><th scope="col">Live feed</th></tr></thead><tbody>'
      + rows.map(o => `<tr><th scope="row" class="ov">${brk(o.plain)}${o.own ? ` <span class="own">${brk(o.own)}</span>` : ''}</th>${cell('Company', esc(o.company))}${cell('Into', brk(o.into))}`
        + cell('Distance', `${num(o.km, 1)} km${o.in_lake ? ' across the lake' : ''}`, 'num') + cell('Travel', o.travel_h < 1 ? 'under 1 h' : `${num(o.travel_h)} h`, 'num')
        + cell('Weight', o.reach > 0 && o.reach < 0.005 ? '&lt;1%' : pct(o.reach), 'num')   // "under 1%" widened the column
        + cell('Spills a year', num(o.spills), 'num') + cell('Hours spilling', num(o.spill_hours), 'num')
        + cell('Live feed', o.live ? 'Yes' : 'No') + '</tr>').join('') + '</tbody></table></div>';
    // The ten with the most weight, then the rest in a fold (5 Nov 2026): a long table pushed the checklist out of
    // reach on a phone. Opening the fold shows them all, in the same order.
    h += table(list.slice(0, OVERFLOWS_SHOWN));
    if (list.length > OVERFLOWS_SHOWN) h += `<details class="fold"><summary>The other ${list.length - OVERFLOWS_SHOWN} overflows</summary>${table(list.slice(OVERFLOWS_SHOWN))}</details>`;
    if (PAGE_ID.test(s.id)) h += `<p><a href="spot/${esc(s.id)}/profile/">Overflow history, 2021 to 2025</a>: each overflow's spills and spill hours a year.</p>`;   // build_site.write_profiles
    return h + '<p class="small muted"><b>Distance</b>: upstream along the river network, through any lake on the way; "across the lake" for one that drains into the same lake. '
      + '<b>Travel</b>: how long sewage takes to arrive, at the model\'s river speed, and across a lake at its slower lake speed. '
      + `<b>Weight</b>: ${R.WEIGHT_SAID.replace(/^Weight: /, '')} `
      + '<b>Spills a year</b>: its long-term average, from the Environment Agency\'s annual returns. <b>Hours spilling</b>: the total in its latest annual return. '
      + '<b>Live feed</b>: whether its water company reports its status as it happens.</p>';
  }

  // The table as a CSV file: one row an overflow, under comment lines that say what it is and carry
  // the credits, as data/verification_live.csv does (the water companies' data is CC BY 4.0, the
  // Environment Agency's OGL v3.0; build_site.data_credits). base is the site's address.
  const COLS = ['site_id', 'site_name', 'plain_name', 'company', 'receiving_watercourse', 'km_upstream', 'travel_hours', 'reach', 'spills_a_year', 'spill_hours_latest_return', 'live_feed', 'lat', 'lon'];
  // A field a spreadsheet could read as a formula is prefixed with ' (a name from a feed is not trusted).
  const field = v => { let t = nil(v) ? '' : String(v); if (typeof v === 'string' && /^[=+\-@\t\r]/.test(t)) t = "'" + t;
    return /[",\n\r]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
  function csv(s, data, base, full) {
    const u = s.upstream_summary || {}, list = overflowRows(s, full), cr = data.credits || {}, km = (s.assumptions || {}).max_upstream_km || 60;
    const lic = Object.entries(cr.licences || {}).map(([k, v]) => `${k} ${v}`).join('; ');
    const notes = [
      `SwimSignal: storm overflows upstream of ${s.name} (${s.id}), from the forecast issued ${data.generated_at}. ${base}${spotHref(s.id)}`,
      `${u.overflows || 0} monitored overflows within ${km} km upstream along the river network` + (list.length < (u.overflows || 0) ? `; these are the ${list.length} that matter most in that forecast.` : '.'),
      'Columns: site_id and site_name, the water company\'s id and name for the overflow; plain_name, SwimSignal\'s plain words for that name;',
      'company; receiving_watercourse, as the company names it;',
      'km_upstream, along the river network and through any lake, or across the lake for one in the same lake;',
      'travel_hours, at the model\'s river speed and its slower lake speed; reach (the column keeps its name), 0 to 1, the model\'s relative',
      'contribution weight for the spot, from its travel time, die-off and dilution assumptions: neither a measured bacterial concentration',
      'nor a calibrated chance of contamination;',
      'spills_a_year, its long-term average from the Environment Agency\'s annual returns; spill_hours_latest_return, the hours it spilled in its',
      'latest annual return; live_feed, 1 if its water company reports its status live; lat, lon.',
      'Lines that start with # are notes: skip them when reading (pandas: comment=\'#\'; R: comment.char=\'#\').',
      ...(cr.attribution ? [`Credits: ${cr.attribution}`] : []), ...(cr.modified ? [cr.modified] : []),
      ...(s.source === 'openstreetmap' && cr.spot_locations ? [cr.spot_locations] : []),
      `${lic ? `Licences: ${lic}. ` : ''}Full credits: ${cr.full || base + 'terms.html#data'}`,
    ];
    const rows = list.map(o => [o.site_id, o.site_name, o.plain, o.company, o.into, o.km, o.travel_h, o.reach, o.spills, o.spill_hours, o.live ? 1 : 0, o.lat, o.lon].map(field).join(','));
    return notes.map(n => `# ${n.replace(/[\r\n]+/g, ' ')}\n`).join('') + COLS.join(',') + '\n' + rows.map(r => r + '\n').join('');
  }

  // ------------------------------------------------------------------ the page
  // A spot and, if chosen, the event day (iso): the forecast for the day, then the overflows.
  function view(s, iso, data, base, now = Date.now(), full) {
    readerSet(data, now);
    const loc = s.location || {}, page = spotHref(s.id), own = PAGE_ID.test(s.id);
    const meta = [cap(s.kind || 'river'), s.source === 'designated' ? 'Environment Agency designated bathing water' : s.source === 'sepa' ? 'SEPA designated bathing water' : null, loc.watercourse ? esc(loc.watercourse) : null].filter(Boolean);
    const links = [`<a href="${esc(page)}">The spot's forecast</a>`, ...(own ? [`<a href="spot/${esc(s.id)}/sign/">A sign to print</a>`] : []),
      `<a href="embed.html?spot=${esc(encodeURIComponent(s.id))}&amp;screen">A live sign for a screen</a>`];
    const total = (s.upstream_summary || {}).overflows || 0, n = (s.contributors || []).length;
    return `<h2 class="ev-name" id="ev-name">${esc(s.name)}</h2><p class="ev-meta">${meta.join(' · ')}</p><p class="ev-links">${links.join(' · ')}</p>`
      + (iso ? forecast(s, iso, data, now) : '<p class="ev-say">Pick the day of your event for its forecast.</p>')
      + overflows(s, full)
      + `<p class="actions screen-only">${n && !s.error && total ? '<button type="button" class="btn" id="csv">Download the overflows as CSV</button>' : ''}<button type="button" class="btn" id="print">Print this page</button></p>`
      + `<p class="print-only small muted">Printed from ${esc(base)}organisers.html. Look at ${esc(base)}${esc(page)} for the latest forecast.</p>`;
  }
  // The address after the #: spot=<id>&date=<yyyy-mm-dd>.
  const fromHash = h => { const p = new URLSearchParams(String(h || '').replace(/^#/, ''));
    const date = p.get('date'); return { spot: p.get('spot') || null, date: date && ISO.test(date) ? date : null }; };
  const toHash = (id, iso) => { const p = new URLSearchParams(); if (id) p.set('spot', id); if (iso) p.set('date', iso); const q = p.toString(); return q ? '#' + q : ''; };

  // The control for alerts about the date, once this browser's push address is known. Nothing is
  // sent until the button is pressed.
  const canPush = () => typeof navigator === 'object' && 'serviceWorker' in navigator && typeof PushManager !== 'undefined' && typeof Notification !== 'undefined';
  async function pushSubNow() {
    if (Notification.permission !== 'granted') return null;
    const reg = await navigator.serviceWorker.getRegistration();
    return reg && reg.pushManager ? reg.pushManager.getSubscription() : null;
  }
  async function bindDateAlert(el, s, iso, data) {
    const msg = document.getElementById('date-alert-msg');
    if (!canPush()) { el.remove(); if (msg) msg.remove(); return; }   // no notifications in this browser: nothing to offer
    const t = R.today(), from = el.dataset.from || '';
    let sub = null, mem = null;
    try { sub = await pushSubNow(); } catch (e) { sub = null; }
    if (!el.isConnected) return;   // the page was drawn again meanwhile
    const read = () => { if (mem) return mem; try { return keptDates(localStorage.getItem(SD().DATES_KEY), sub && sub.endpoint, t); } catch (e) { return []; } };
    const paint = () => {
      el.innerHTML = dateAlert(sub, read(), s.id, iso, from);
      const b = document.getElementById('date-alert-btn'); if (!b) return;
      b.addEventListener('click', async () => {
        const on = !b.dataset.on, dates = withDate(read(), s.id, iso, on);
        b.disabled = true; msg.textContent = '';
        try {
          await SD().sendDates(data.push.url, sub, dates);
          mem = dates; SD().storeDates(sub, dates);
          paint(); msg.textContent = on ? 'Alerts are on for this date.' : 'Alerts for this date are off.';
        } catch (e) { b.disabled = false; msg.textContent = `Could not change alerts for this date: ${e.message}.`; }
      });
    };
    paint();
  }

  // In the page: fill the spot list, read the spot and the day from the address, and redraw when
  // either changes. The forecast is fetched once (no-cache: the server is asked, as the app does).
  async function start() {
    const sel = document.getElementById('spot'), date = document.getElementById('date'), out = document.getElementById('event');
    const base = new URL('./', location.href).href;
    let data;
    try {
      const res = await fetch('data/spots.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      data = await res.json();
    } catch (e) { sel.innerHTML = '<option value="">The spots could not be loaded</option>'; out.innerHTML = '<p class="notice">The forecasts could not be loaded. Try again later.</p>'; return; }
    readerSet(data, Date.now());
    const spots = (data.spots || []).slice().sort((a, b) => a.name.localeCompare(b.name, 'en-GB'));
    sel.innerHTML = '<option value="">Choose a spot</option>' + spots.map(s => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('');
    sel.disabled = false; date.min = R.today();
    const st = fromHash(location.hash);
    if (st.spot && spots.some(s => s.id === st.spot)) sel.value = st.spot;
    if (st.date) date.value = st.date;
    // Every overflow upstream of a spot, by id: asked for once, when the spot has more than the forecast
    // file lists, then the page is drawn again.
    const FULL = {};
    const fullOf = s => {
      if (!s || s.error || !PAGE_ID.test(s.id) || R.allUpstream(s) <= (s.contributors || []).length) return undefined;
      if (FULL[s.id] === undefined) {
        FULL[s.id] = 'loading';
        fetch(`data/upstream/${encodeURIComponent(s.id)}.json`, { cache: 'no-cache' })
          .then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
          .then(j => { FULL[s.id] = Array.isArray(j.overflows) && j.overflows.length ? j.overflows : 'failed'; })
          .catch(() => { FULL[s.id] = 'failed'; })
          .then(() => { if (sel.value === s.id) draw(); });
      }
      return FULL[s.id];
    };
    const draw = () => {
      const s = spots.find(x => x.id === sel.value), iso = ISO.test(date.value) ? date.value : null;
      const addr = location.pathname + location.search + toHash(s ? s.id : null, iso);
      if (addr !== location.pathname + location.search + location.hash) history.replaceState(null, '', addr);
      const full = fullOf(s);
      out.innerHTML = s ? view(s, iso, data, base, Date.now(), full) : '';
      const dl = document.getElementById('csv');
      if (dl) dl.addEventListener('click', () => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([csv(s, data, base, full)], { type: 'text/csv;charset=utf-8' }));
        a.download = `swimsignal-overflows-${s.id}.csv`; document.body.append(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      });
      const pr = document.getElementById('print'); if (pr) pr.addEventListener('click', () => window.print());
      const ic = document.getElementById('ics');
      if (ic) ic.addEventListener('click', () => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([ics(s, iso, base)], { type: 'text/calendar;charset=utf-8' }));
        a.download = `swimsignal-${s.id}-${iso}.ics`; document.body.append(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      });
      const da = document.getElementById('date-alert'); if (da) bindDateAlert(da, s, iso, data);
    };
    sel.addEventListener('change', draw); date.addEventListener('change', draw);
    document.getElementById('pick').addEventListener('submit', e => { e.preventDefault(); draw(); });
    draw();
  }

  // The overflows upstream at the forecast's issue time, from the live feeds: how many of those reporting are discharging,
  // and how many give no reading, which could be spilling unseen. What a monitor reports is under "Not known" on the spot's page.
  function orgNow(now, total) {
    const mon = Math.min(total, now.monitored_upstream ?? total), k = Math.min(mon, now.discharging_upstream || 0), off = total - mon;
    if (!mon) return `None of the ${total} report live, so whether they are spilling is not known.`;
    const f = now.old_spills || [], old = f.reduce((a, x) => a + x.overflows, 0);
    if (old) return `${f.map(x => x.company).join(' and ')}'s live feed has stopped updating: ${old} of the ${total} ${old === 1 ? 'was' : 'were'} discharging at its last update, and whether ${old === 1 ? 'it is' : 'they are'} now is not known.`;
    return `${k ? `<b>${k}</b> of the ${mon} that report live ${k === 1 ? 'was' : 'were'} discharging` : `None of the ${mon} that report live was discharging`}`
      + `${off ? `; ${off} ${off === 1 ? 'gives' : 'give'} no live reading, so could be spilling unseen` : ''}. A spill's water takes hours to days to arrive, so look again the evening before and on the morning.`;
  }

  return { orgNow, when, view, forecast, overflows, overflowRows, csv, field, fromHash, toHash, spilling, howSure, start, STALE_MIN,
    realDate, monthBefore, eventDates, dateWords, ics, icsFold, dateAlert, keptDates, withDate, MAX_DATES };
})();

if (typeof module === 'object' && module.exports) module.exports = Organisers;
else if (document.getElementById('event')) Organisers.start();   // the sites view and the decision record load it for its words
