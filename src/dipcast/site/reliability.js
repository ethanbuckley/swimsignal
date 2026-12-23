// "How reliable is this forecast?": one section on a spot's page, saying how the forecast made the day before has
// done at this spot, from data/spot_record.json (src/dipcast/spot_record.py). Each count is of days at this one
// spot. Nothing is pooled across spots, and no score or percentage of confidence is worked out.
//
// Missed days and false alarms are given only where the file has them (spot_record.MIN_EACH days that turned out
// High risk and as many that did not). Below that it gives the sample sizes and says they are too few.
//
// Not on a point clicked on the map, a spot whose forecast failed, or a spot with no monitored overflow upstream.
//
// A plain script, like evidence.js: in the page its names are globals (each begins reliability or RELIABILITY),
// and in Node the last lines export them (tests/site_reliability.test.cjs).

const RELIABILITY_FILE = 'data/spot_record.json';
const RELIABILITY_TITLE = 'How reliable is this forecast?';
const reliabilityEsc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const reliabilityDate = iso => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const reliabilityWanted = d => !!d && !d.unlisted && !d.error && ((d.upstream_summary || {}).overflows || 0) > 0;

// What the section says for one spot: { head, say: [sentences] }. data is the file, or null when it did not load.
function reliabilityWords(d, data) {
  if (!data || !data.spots) return { head: 'Past forecasts could not be loaded.', say: [] };
  const r = data.spots[d.id];
  if (!r || !r.days_checked) return { head: 'No past forecast at this spot can be checked yet.', say: [] };
  const sample = `We could check ${r.days_checked} of ${r.days_forecast} ${r.days_forecast === 1 ? 'forecast' : 'forecasts'} made the day before, `
    + `${reliabilityDate(r.first_day)} to ${reliabilityDate(r.last_day)}.`;
  const turned = r.high_days === 0 ? 'None of those days turned out High risk.' : `${r.high_days} of those days turned out High risk.`;
  const limits = [r.days_checked < r.days_forecast ? 'Days that could not be checked are left out, so this record may not be typical.' : '',
    r.summer_days === 0 ? 'It has no days from May to September.' : '',
    data.held_back ? 'It leaves out May to September 2027, which is kept back for a planned test.' : '',
    'It is checked against spills the overflow monitors reported, not against water samples.'].filter(Boolean);
  if (r.hits === undefined) return { head: 'Not enough past days to judge the forecast at this spot.',
    say: [sample, turned, 'That is too few to say how often it misses or raises a false alarm here.', ...limits] };
  const warned = r.hits + r.false_alarms;
  const alarms = !warned ? 'It never forecast High risk, so there were no false alarms.'
    : `It forecast High risk on ${warned} ${warned === 1 ? 'day' : 'days'}, and ${r.false_alarms || 'none'} of those ${r.false_alarms > 1 ? 'were false alarms' : 'was a false alarm'}.`;
  return { head: `At this spot the forecast warned of ${r.hits} of ${r.high_days} High risk days.`,
    say: [sample, turned, `Warned: ${r.hits}. Missed: ${r.misses}.`, alarms, ...limits] };
}

// The file, once a visit. RELIABILITY is undefined until the answer is in, then the file or null.
let RELIABILITY, RELIABILITY_LOADING = null;
const reliabilityLoad = () => RELIABILITY_LOADING || (RELIABILITY_LOADING = fetch(RELIABILITY_FILE, { cache: 'no-cache' })
  .then(r => (r.ok ? r.json() : null)).catch(() => null).then(d => (RELIABILITY = d)));

const reliabilitySaid = d => RELIABILITY === undefined ? 'Reading past forecasts…' : reliabilityEsc(reliabilityWords(d, RELIABILITY).head);
function reliabilityBody(d, data) {
  if (data === undefined) return '<p class="meta">Reading past forecasts…</p>';
  const w = reliabilityWords(d, data);
  return `<p><b>${reliabilityEsc(w.head)}</b></p>${w.say.map(p => `<p>${reliabilityEsc(p)}</p>`).join('')}`
    + '<p><a href="verification.html#spot-level">The record across all spots, not this one</a> · <a href="scorecard.html">Every place, day by day</a></p>';
}
// The section as the page draws it; '' where it is not wanted.
const reliabilityHtml = d => !reliabilityWanted(d) ? ''
  : `<section class="reliability" id="reliability" data-id="${reliabilityEsc(d.id)}" aria-labelledby="reliability-h"><h2 id="reliability-h">${RELIABILITY_TITLE}</h2>`
    + `<div id="reliability-body">${reliabilityBody(d, RELIABILITY)}</div></section>`;

// Fills the drawn section once the file is in, unless another spot has been opened meanwhile.
function reliabilityMount(d) {
  if (!reliabilityWanted(d) || RELIABILITY !== undefined || typeof fetch !== 'function') return;
  reliabilityLoad().then(data => {
    const el = document.getElementById('reliability');
    if (!el || el.dataset.id !== String(d.id)) return;
    el.querySelector('#reliability-body').innerHTML = reliabilityBody(d, data);
    const said = el.querySelector(':scope > .sec-said'); if (said) said.textContent = reliabilityWords(d, data).head;
  });
}

if (typeof module === 'object' && module.exports) {
  module.exports = { reliabilityWords, reliabilityWanted, reliabilityHtml, reliabilityBody };
}
