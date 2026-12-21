// "How reliable is this forecast?": how past forecasts did at this spot, what today's level rests on and what is
// missing. A prototype (docs/FORECAST-EVIDENCE-2026-12.md); nothing on the live site loads it.
//
// It adds to evidence.js rather than replacing it: the ages, the overflow and lab sample sentences are that
// file's own. New here: each row says what kind of thing it is (measured, reported, forecast, estimate),
// missing items keep their row, and the spot's own track record (scripts/forecast_evidence/record.py).
// No score or percentage of confidence is worked out, and no pooled figure stands in for a spot's own.
//
// In a page it needs levels.js, evidence.js and eatoday.js first; in Node it requires them.
(function (root) {
  const node = typeof module === 'object' && module.exports;
  const SITE = '../../src/dipcast/site/';
  const E = node ? require(SITE + 'evidence.js') : null;
  const O = node ? require(SITE + 'eatoday.js') : null;
  const age = (t, now) => (E ? E.evidenceAge : evidenceAge)(t, now);
  const sampleSaid = (s, now) => (E ? E.evidenceSample : evidenceSample)(s, now);
  const overflowsSaid = (d, at) => (E ? E.evidenceOverflows : evidenceOverflows)(d, at);
  const officialOf = d => (O ? O.eaTodayAdvice : eaTodayAdvice)(d);
  const officialSaid = o => `${o.line}. ${(O ? O.eaTodayChecked : eaTodayChecked)(o)}`;

  const OLD_FORECAST_H = 6;   // the site's own line for a feed that is out of date
  const nil = v => v === null || v === undefined || Number.isNaN(v);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const plain = s => String(s ?? '').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>');
  const day = iso => new Date(iso.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const many = (n, one, more) => `${n} ${n === 1 ? one : more || one + 's'}`;
  const https = u => /^https:\/\/[^\s"<>]+$/.test(u || '') ? u : null;
  // A row: key, label, kind, status (the words), when (age, or ''), gap (true where something is missing).
  const row = (key, label, kind, status, when = '', gap = false, link = null) => ({ key, label, kind, status, when, gap, link });

  function rainRow(d, now) {
    const days = (d.days || []).slice(0, 5), issued = (d.query || {}).issued_at;
    const none = days.filter(x => nil(x.rain_48h_mm)).length;
    const part = days.filter(x => !nil(x.rain_48h_mm) && x.rain_missing_share > 0);
    if (!days.length || none === days.length) return row('rain', 'Rain forecast', 'forecast', 'No rain forecast arrived', '', true);
    const worst = Math.round(100 * Math.max(0, ...part.map(x => x.rain_missing_share)));
    const status = none ? `Missing for ${many(none, 'day')} of ${days.length}`
      : part.length ? `Partly missing: up to ${worst < 1 ? 'under 1' : worst}% of the upstream weight had none` : `Arrived for all ${many(days.length, 'day')}`;
    return row('rain', 'Rain forecast', 'forecast', status, issued ? `read ${age(issued, now)}` : '', Boolean(none || part.length));
  }

  function monitorRows(d, now, at) {
    const total = (d.upstream_summary || {}).overflows || 0, n = d.now || {};
    if (!total) return [row('monitors', 'Upstream monitoring', 'reported', 'No monitored overflow upstream. Other sources are not modelled.', '', true)];
    const live = Math.min(total, n.monitored_upstream ?? 0), o = overflowsSaid(d, at);
    return [row('monitors', 'Upstream monitoring', 'reported', `${live} of ${total} reporting`, `read ${age(at, now)}`, live < total),
      row('spills', 'Discharges upstream', 'reported', plain(o.say), `read ${age(at, now)}`)];
  }

  function riverRow(d, now) {
    const r = d.river_state;
    if (d.kind !== 'river') return null;
    if (!r || nil(r.level_m) || !r.observed_at) return row('river', 'River level', 'measured', 'No gauge reading', '', true);
    const old = r.stale || now - Date.parse(r.observed_at) > OLD_FORECAST_H * 36e5;
    return row('river', 'River level', 'measured', `${Number(r.level_m).toFixed(2)} m at ${r.station}${old ? ', out of date' : ''}. Not used in the level.`, age(r.observed_at, now), old);
  }

  function waterRows(d, now) {
    const out = [], designated = d.source === 'designated' || Boolean(d.classification), s = d.lab_sample;
    const said = s ? plain(sampleSaid(s, now)) : '';
    out.push(said ? row('sample', 'Latest lab sample', 'measured', said, age(s.taken_at, now), (now - Date.parse(s.taken_at)) > 14 * 864e5)
      : row('sample', 'Latest lab sample', 'measured', designated ? 'None in this forecast’s data' : 'No lab samples here', '', true));
    const a = d.algae;
    if (a && a.date) out.push(row('algae', 'Algae check', 'measured', `${a.phrase[0].toUpperCase()}${a.phrase.slice(1)} (by eye, not a lab test)`, age(a.date, now), (now - Date.parse(a.date)) > 14 * 864e5));
    return out;
  }

  function officialRow(d) {
    const items = officialOf(d), url = https((d.classification || {}).url) || https((d.sepa || {}).page);
    if (items.length) return row('official', 'Official advice', 'reported', items.map(officialSaid).join(' '), '', items.some(o => o.state !== 'checked'), https(items[0].link));
    // Never "none": not having read a notice says nothing about whether there is one.
    return row('official', 'Official advice', 'reported', 'SwimSignal has not checked today’s. Check directly.', '', true, url);
  }

  function estimateRow(d) {
    const x = (d.days || [])[0];
    if (!x || nil(x.p_ecoli_gt900)) return null;
    const scope = d.ecoli_scope || {}, inside = scope.water_body_validated && x.in_validated_season;
    const why = inside ? 'Tested on river bathing waters, May to September.'
      : !scope.water_body_validated ? 'Not tested on this kind of water.' : 'Tested May to September only; this is outside those months.';
    return row('ecoli', 'Bacteria estimate', 'estimate', `A model estimate, not a sample. ${why}`);
  }

  // Missed days and false alarms are given only with this many days that turned out High risk, and as many that
  // did not: the site's existing line for giving a share (spot_scores.MIN_SPILLS). Below it, the sample sizes only.
  const MIN_EACH = 10;

  // The spot's own record at one lead (record.py). Returns { state, head, say: [sentences] }. record.py's
  // comparisons with simple averages are development results and are not said here.
  function trackRecord(d, record, lead = 1) {
    const total = (d.upstream_summary || {}).overflows || 0;
    if (!record || !record.spots) return { state: 'unavailable', head: 'Past forecasts could not be loaded.', say: [] };
    const r = ((record.spots || {})[d.id] || {})[String(lead)];
    if (!total || !r || !r.days_checked) return { state: 'none', head: 'No past forecast at this spot can be checked yet.', say: [] };
    const when = lead === 1 ? 'the day before' : lead === 0 ? 'on the day' : `${lead} days before`;
    const sample = `We could check ${r.days_checked} of ${many(r.days_forecast, 'forecast')} made ${when}, ${day(r.first_day)} to ${day(r.last_day)}.`;
    const limits = [r.days_checked < r.days_forecast ? 'Days that could not be checked are left out, so this record may not be typical.' : '',
      [r.first_day, r.last_day].every(x => Number(x.slice(5, 7)) < 5 || Number(x.slice(5, 7)) > 9) ? 'It has no days from May to September.' : '',
      'It is checked against spills the overflow monitors reported, not against water samples.'].filter(Boolean);
    const turned = r.high_days === 0 ? 'None of them turned out High risk.' : `${r.high_days} of them turned out High risk.`;
    if (r.high_days < MIN_EACH || r.other_days < MIN_EACH) return { state: 'too_few', head: 'Not enough past days to judge the forecast at this spot.',
      say: [sample, `${turned} That is too few to say how often it misses or raises a false alarm here.`, ...limits] };
    const said = r.hits + r.false_alarms;
    return { state: 'counts', head: `At this spot the forecast warned of ${r.hits} of ${r.high_days} High risk days.`,
      say: [sample, turned, `Warned: ${r.hits}. Missed: ${r.misses}.`,
        said ? `It forecast High risk ${many(said, 'time')}, and ${r.false_alarms === 0 ? 'none' : r.false_alarms} of those ${r.false_alarms === 1 ? 'was a false alarm' : 'were false alarms'}.` : 'It never forecast High risk, so there were no false alarms.',
        ...limits] };
  }

  function unknowns(d, rows, now) {
    const out = [], n = d.now || {}, total = (d.upstream_summary || {}).overflows || 0;
    const s = d.lab_sample;
    if (!s || now - Date.parse(s.taken_at) > 864e5) out.push('Today’s bacteria level has not been measured.');
    const dark = total - Math.min(total, n.monitored_upstream ?? 0);
    if (dark > 0) out.push(`${dark === total ? (total === 1 ? 'The one upstream monitor is' : `None of the ${total} upstream monitors is`) : `${many(dark, 'upstream monitor is', 'upstream monitors are')}`} ${dark === total && total > 1 ? 'reporting' : 'not reporting'}, so whether ${dark === 1 ? 'it is' : 'they are'} discharging is not known.`);
    if (rows.some(r => r.key === 'rain' && r.gap)) out.push('Some of the rain the forecast needs did not arrive.');
    if (rows.some(r => r.key === 'official' && r.gap)) out.push('Whether an official notice applies today has not been checked.');
    out.push('Farm runoff, wildlife and unmonitored sources are not in the spill forecast.');
    return out;
  }

  // A forecast spot (a spots.json entry). ctx: { generatedAt, now, record, changes (since.js lastParts) }.
  function behindModel(d, ctx) {
    const now = ctx.now, at = ctx.generatedAt;
    if (d.error || !(d.days || []).length) return { title: 'How reliable is this forecast?', warning: 'There is no forecast for this spot in this update.',
      rows: [officialRow(d), ...waterRows(d, now)], unknown: ['The sewage spill risk here today is not known.'], record: null, changes: null };
    const rows = [rainRow(d, now), ...monitorRows(d, now, at), riverRow(d, now), ...waterRows(d, now), officialRow(d), estimateRow(d)].filter(Boolean);
    const old = now - Date.parse(at) > OLD_FORECAST_H * 36e5;
    return { title: 'How reliable is this forecast?',
      warning: old ? `This forecast was made ${age(at, now)}. Monitor counts and rain are from then.` : '',
      rows, unknown: unknowns(d, rows, now), record: trackRecord(d, ctx.record), changes: ctx.changes || null };
  }

  // A place with official information and no forecast (a wales.json site). ctx: { now, fetchedAt, state }.
  function officialOnlyModel(site, ctx) {
    const now = ctx.now, s = site.sample || {}, url = https(site.profile);
    const failed = ctx.state && ctx.state !== 'ok';
    const rows = [row('forecast', 'Forecast', 'forecast', 'SwimSignal does not forecast here', '', true),
      s.taken_at && s.ecoli ? row('sample', 'Latest lab sample', 'measured', `${s.ecoli.qualifier === '<' ? 'Under ' : s.ecoli.qualifier === '>' ? 'Over ' : ''}${Math.round(s.ecoli.value)} E. coli per 100 ml`, age(s.taken_at, now), now - Date.parse(s.taken_at) > 14 * 864e5)
        : row('sample', 'Latest lab sample', 'measured', 'None in this data', '', true),
      site.rating && site.rating.value ? row('rating', 'Official rating', 'reported', `${site.rating.value}, from samples over several seasons`, String(site.rating.year || '')) : row('rating', 'Official rating', 'reported', 'No rating', '', true),
      row('official', 'Official advice', 'reported', 'SwimSignal has not checked today’s. Check directly.', '', true, url)];
    return { title: 'Behind this page',
      warning: failed ? `The last attempt to read the official source failed. These details were read ${age(ctx.fetchedAt, now)}.` : '',
      rows, unknown: ['Today’s bacteria level has not been measured.', 'Whether an official notice applies today has not been checked.'], record: null, changes: null };
  }

  // Closed, it says what is missing in one line; open, the table, the gaps, the changes and the record.
  function behindHTML(m) {
    const gaps = m.rows.filter(r => r.gap).map(r => r.label.toLowerCase());
    const summary = m.warning || [m.record && m.record.head, gaps.length ? `Missing, old or incomplete: ${gaps.join(', ')}.` : ''].filter(Boolean).join(' ')
      || 'What was measured, what is forecast and how old it is.';
    return `<details class="behind"><summary><span class="b-title">${esc(m.title)}</span><span class="b-sum">${esc(summary)}</span></summary>`
      + (m.record ? `<h3>Past forecasts at this spot</h3><p><b>${esc(m.record.head)}</b></p>${m.record.say.map(p => `<p>${esc(p)}</p>`).join('')}`
        + `<p><a href="https://swimsignal.co.uk/verification.html#spot-level">The record across all spots, not this one</a></p>` : '')
      + `<h3>What this forecast rests on</h3><table><caption class="b-sr">Evidence, its kind, status and age</caption><tbody>`
      + m.rows.map(r => `<tr${r.gap ? ' class="b-gap"' : ''}><th scope="row">${esc(r.label)}<span class="b-kind">${esc(r.kind)}</span></th><td>${esc(r.status)}`
        + (r.link ? ` <a href="${esc(r.link)}" rel="noopener">Official page</a>` : '') + (r.when ? `<span class="b-when">${esc(r.when)}</span>` : '') + '</td></tr>').join('')
      + '</tbody></table>'
      + `<h3>What we don’t know</h3><ul>${m.unknown.map(u => `<li>${esc(u)}</li>`).join('')}</ul>`
      + (m.changes ? `<h3>What changed</h3><p>${esc(m.changes.head)}</p>${m.changes.days.map(x => `<p>${x.day ? `<b>${esc(x.day)}</b>: ` : ''}${esc(x.text)}</p>`).join('')}` : '')
      + '</details>';
  }

  const api = { behindModel, officialOnlyModel, behindHTML, trackRecord };
  if (node) module.exports = api; else Object.assign(root, api);
})(typeof window === 'object' ? window : globalThis);
