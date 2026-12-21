// Writes demo.html: the component for a few real places, and the same places with outages made by hand.
//   node prototypes/forecast-evidence-2026-12/demo.cjs <folder with spots.json, wales.json, since-last.json> record.json demo.html
// <folder> holds files downloaded from https://swimsignal.co.uk/data/.
const fs = require('fs'), path = require('path');
const site = path.join(__dirname, '../../src/dipcast/site/');
const B = require('./behind.js'), S = require(site + 'since.js');
const [dir, recordFile, out] = process.argv.slice(2);
const read = f => JSON.parse(fs.readFileSync(f, 'utf8'));
const data = read(path.join(dir, 'spots.json')), wales = read(path.join(dir, 'wales.json')), record = read(recordFile);
let last = null;
try { last = read(path.join(dir, 'since-last.json')); } catch (e) { /* no earlier update to compare with */ }
const at = data.generated_at, now = Date.parse(at) + 20 * 60000;
const changes = d => last && last.issued_at === at ? S.lastParts(last, (last.spots || {})[d.id] || null, S.seenRecord(d, at, now)) : null;
const spot = (d, extra = {}) => B.behindModel(d, { generatedAt: at, now, record, changes: changes(d), ...extra });

const spots = data.spots.filter(d => !d.error && (d.days || []).length);
const lead1 = d => (record.spots[d.id] || {})['1'] || {};
const first = (test, what) => { const d = spots.find(test); if (!d) console.warn(`no spot for: ${what}`); return d; };
const river = first(d => d.kind === 'river' && lead1(d).high_days >= 10 && lead1(d).other_days >= 10, 'river with counts')
  || first(d => d.kind === 'river' && lead1(d).high_days, 'river');
const cases = [
  ['River with enough High days to count', river],
  ['River with too few High days', first(d => d.kind === 'river' && lead1(d).high_days > 0 && lead1(d).high_days < 10, 'too few')],
  ['Lake', first(d => d.kind === 'lake' && d.source === 'designated', 'lake')],
  ['Scottish trial spot (SEPA)', first(d => d.source === 'sepa', 'sepa')],
  ['Spot with a kept official notice', first(d => (d.official || []).length, 'official notice')],
].filter(([, d]) => d).map(([title, d]) => [`${title}: ${d.name}`, spot(d)]);

const broken = JSON.parse(JSON.stringify(river)), total = broken.upstream_summary.overflows;
Object.assign(broken.now, { monitored_upstream: Math.max(0, total - 2), feed_down_upstream: Math.min(2, total), stale_upstream: 0,
  feed_down: [{ company: 'Yorkshire Water', overflows: Math.min(2, total) }] });
broken.days.forEach((x, i) => { if (i === 0) x.rain_missing_share = 0.3; if (i > 2) x.rain_48h_mm = null; });
delete broken.lab_sample;
cases.push([`Made-up outage (feed down, rain missing, no sample): ${broken.name}`, spot(broken, { changes: null })]);
cases.push([`Made-up outage (page 9 hours old, no record file): ${river.name}`, spot(river, { now: now + 9 * 36e5, record: null, changes: null })]);
cases.push([`Made-up outage (forecast failed): ${river.name}`, spot({ ...river, error: 'failed', days: [] }, { changes: null })]);
const w = wales.sites[0];
cases.push([`Official information only, coast or estuary (Wales): ${w.name}`, B.officialOnlyModel(w, { now, fetchedAt: wales.fetched_at, state: wales.state })]);

const css = `body{font:16px/1.5 system-ui,sans-serif;max-width:640px;margin:0 auto;padding:16px;background:#f6f4ee;color:#1b2328}
h1{font-size:20px}h2{font-size:15px;margin:28px 0 6px}h3{font-size:15px;margin:18px 0 4px}p{margin:4px 0}
.behind{background:#fff;border-radius:8px;padding:12px}summary{cursor:pointer}.b-title{font-weight:600;display:block}.b-sum,.b-kind,.b-when{display:block;font-size:13px;color:#5a6166}
table{width:100%;border-collapse:collapse;margin-top:8px}th,td{text-align:left;vertical-align:top;padding:8px 0;border-top:1px solid #e0dbd0;font-size:15px}th{width:38%;font-weight:600;padding-right:8px}.b-kind{font-weight:400}
.b-gap td{border-left:3px solid #676b6e;padding-left:8px}ul{padding-left:18px;margin:4px 0}a{color:#0f5a61}
.b-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}`;
fs.writeFileSync(out, `<!doctype html><html lang="en-GB"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>How reliable is this forecast? (prototype)</title><style>${css}</style>`
  + `<body><h1>How reliable is this forecast? (prototype)</h1><p>Built from the SwimSignal update of ${at.slice(0, 16).replace('T', ' ')} UTC. Cases marked "made-up" are altered by hand to show failures. <a href="https://swimsignal.co.uk/terms.html#data">Data credits and licences</a>.</p>`
  + cases.map(([t, m], i) => `<h2>${t.replace(/&/g, '&amp;').replace(/</g, '&lt;')}</h2>` + B.behindHTML(m).replace('<details class="behind">', `<details class="behind"${i === 0 ? ' open' : ''}>`)).join('') + '</body></html>');
console.log(cases.map(c => c[0]).join('\n'));
