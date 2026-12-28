// data/weekend.json for "Your weekend on the water" (push/src/weekend.js): for each listed river or lake, what its page
// would give the best-hours rule (preview/swimwindow.js) for the coming Saturday and Sunday. The level, the official advice
// and whether it could be read come from the page's own functions (preview/model.js, levels.js), run here in Node, so a
// message and the page start from the same facts. Written by scripts/build_site.py, only with DIPCAST_PUSH_WEEKEND set.
//
//   node scripts/weekend.js site/data/spots.json site/data/hourly site/data/weekend.json https://example.org/
//
// Beaches are not in it: no pollution forecast is made for them and their warnings are in no file a page reads.
const fs = require('fs');
const path = require('path');
const SITE = path.join(__dirname, '..', 'src', 'dipcast', 'site');
const L = require(path.join(SITE, 'levels.js'));
// In the page these files' names are globals, and model.js looks for them there.
Object.assign(globalThis, L, require(path.join(SITE, 'eatoday.js')));
const P = require(path.join(SITE, 'preview', 'model.js'));
const { weekendDays } = require(path.join(SITE, 'preview', 'weekend.js'));

const [src, hourly, out, root] = process.argv.slice(2);
if (!src || !hourly || !out || !root || !root.endsWith('/')) {
  console.error('usage: node scripts/weekend.js <spots.json> <hourly folder> <weekend.json> <site root ending in />');
  process.exit(2);
}
const data = JSON.parse(fs.readFileSync(src, 'utf8'));
const HOUR = 36e5, ms = Date.parse(data.generated_at);
const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' }).format(ms);
L.setToday(today);
const PAGE_ID = /^[A-Za-z0-9_-]+$/;   // as in scripts/alerts.js
const docOf = id => { const f = path.join(hourly, `${id}.json`); return PAGE_ID.test(id) && fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : null; };
const docs = new Map(data.spots.map(s => [s.id, docOf(s.id)]));
const sun = (doc, date) => { const x = doc && (doc.light || []).find(d => d.date === date); return x && x.sunrise && x.sunset ? [x.sunrise, x.sunset] : null; };

// Each day's hours, from an hour before the earliest sunrise of any place to an hour after the latest sunset, in UTC. UK
// time is UTC or an hour ahead, so an hour more is kept at the start.
const spans = weekendDays(today).map(date => {
  const lights = [...docs.values()].map(d => sun(d, date)).filter(Boolean);
  const from = lights.length ? Math.min(...lights.map(l => +l[0].slice(0, 2))) - 1 : 0, to = lights.length ? Math.max(...lights.map(l => +l[1].slice(0, 2))) + 1 : 24;
  return { date, start: new Date(Date.parse(`${date}T00:00:00Z`) + from * HOUR).toISOString(), hours: to - from };
});
// The day's figures, no longer than the forecast reaches.
const figures = (doc, span) => { const k = Math.round((Date.parse(span.start) - Date.parse(doc.start)) / HOUR), n = Math.max(0, Math.min(span.hours, doc.hours - k));
  return Object.fromEntries(['wind', 'gust', 'rain', 'air'].map(name => [name, Array.from({ length: n }, (_, i) => { const v = (doc.hourly[name] || [])[k + i]; return v === undefined ? null : v; })])); };

const places = {}, made = [...docs.values()].filter(Boolean).map(d => d.made_at).filter(Boolean).sort();
for (const s of data.spots) {
  const doc = docs.get(s.id), o = P.official(s), tabs = P.dayTabs(s, data);
  places[s.id] = { name: s.name, lat: s.lat, lon: s.lon, url: PAGE_ID.test(s.id) ? `${root}spot/${s.id}/` : `${root}?spot=${encodeURIComponent(s.id)}`,
    ...(o && o.restricts ? { restricts: true } : {}), ...(L.eaUnchecked(s) ? { unread: true } : {}),
    levels: spans.map(({ date }) => { const t = tabs.find(x => x.date === date); return t ? t.level : null; }), light: spans.map(({ date }) => sun(doc, date)),
    ...(doc && doc.hourly ? { h: spans.map(x => figures(doc, x)) } : {}) };
}
// made_at: the oldest of the hourly files, which one build writes from one answer.
fs.writeFileSync(out, JSON.stringify({ generated_at: data.generated_at, ...(data.credits ? { credits: data.credits } : {}), made_at: made[0] || null, spans, places }));
