// Location-search benchmark: queries.tsv against the live site's search (baseline) and placesearch.js.
//   node tests/search/evaluate.cjs            the report
//   node tests/search/evaluate.cjs --misses   with each new-engine miss
// Expected answers are worked out here from names and positions alone, never from either search.
'use strict';
const fs = require('node:fs'), path = require('node:path'), zlib = require('node:zlib');
const ROOT = path.join(__dirname, '../..'), SITE = path.join(ROOT, 'src/dipcast/site');
const json = f => JSON.parse(fs.readFileSync(f, 'utf8'));
const snap = json(path.join(__dirname, 'snapshot.json'));
const places = json(path.join(ROOT, 'data/raw/places.json'));
const features = json(path.join(ROOT, 'data/raw/waters.json'));
const postcodes = json(path.join(ROOT, 'data/raw/postcodes.json'));
const scotland = json(path.join(ROOT, 'data/raw/places_scotland.json'));   // the new module's only

const norm = s => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/['’`]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
const km = (a, b) => { const r = Math.PI / 180, dla = (b.lat - a.lat) * r, dlo = (b.lon - a.lon) * r;
  const h = Math.sin(dla / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dlo / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };
const MILE = 1.609344;

// ---------------------------------------------------------------- what a query should find
const spotIds = new Set(snap.spots.map(s => s.id));
const ITEMS = [
  ...snap.spots.map(s => ({ key: 'spot:' + s.id, type: 'spot', name: s.name, river: s.river, lake: `${s.name} ${s.location.watercourse || ''}`, area: s.area, kind: s.kind, lat: s.lat, lon: s.lon })),
  ...snap.waters.filter(w => !spotIds.has(w[1]) && !spotIds.has('bw-' + w[1]))
    .map(w => ({ key: 'water:' + w[1], type: 'water', name: w[0], river: '', lake: w[0], area: '', kind: w[5] || '', lat: w[3], lon: w[4] })),
];
function point(spec) {
  if (spec.startsWith('pc:')) { const k = spec.slice(3), p = postcodes.sectors[k] || postcodes.districts[k]; if (!p) throw new Error('no postcode ' + k); return { lat: p[0], lon: p[1] }; }
  if (spec.startsWith('geo:')) { const [lat, lon] = spec.slice(4).split('/').map(Number); return { lat, lon }; }
  const p = places.places.find(x => x[0] === spec) || places.places.find(x => x[0].split(',')[0] === spec);
  if (!p) throw new Error('no place ' + spec);
  return { lat: p[1], lon: p[2] };
}
function resolve(spec) {
  if (spec === 'nothing') return new Set();
  const out = new Set(), add = xs => xs.forEach(x => out.add(x.key));
  for (const alt of spec.split('|')) {
    const [tag, ...rest] = alt.split(':'), v = rest.join(':');
    const has = (text, terms) => terms.split('+').every(t => norm(text).includes(norm(t)));
    if (tag === 'name') add(ITEMS.filter(x => has(x.name, v)));
    else if (tag === 'spot') add(ITEMS.filter(x => x.type === 'spot' && has(x.name, v)));
    else if (tag === 'water') add(ITEMS.filter(x => x.type === 'water' && has(x.name, v)));
    else if (tag === 'river') add(ITEMS.filter(x => x.river && norm(x.river) === norm(v)));
    else if (tag === 'lake') add(ITEMS.filter(x => x.type === 'spot' && has(x.lake, v)));
    else if (tag === 'area') add(ITEMS.filter(x => x.area === v));
    else if (tag === 'feature') out.add('map:' + norm(v));
    else if (tag === 'near') {
      const [where, miles, kind = 'any'] = v.split(','), at = point(where);
      add(ITEMS.filter(x => x.lat !== undefined && km(at, x) <= +miles * MILE && (kind === 'any' || x.kind === kind)));
    } else if (tag === 'rivernear') {
      const [river, where] = v.split('@'), at = point(where);
      add(ITEMS.filter(x => norm(x.river) === norm(river)).sort((a, b) => km(at, a) - km(at, b)).slice(0, 3));
    } else throw new Error('unknown expectation ' + alt);
  }
  if (!out.size) throw new Error('nothing satisfies ' + spec);
  return out;
}

// ---------------------------------------------------------------- the live home page's search, as app.js resultsHtml orders it
function baseline() {
  const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
  Object.assign(globalThis, L, EA);
  const M = require(path.join(SITE, 'preview/model.js'));
  const waters = M.outsideWaters(snap.waters, snap.spots);
  const nearest = (spots, at, n) => spots.map(p => ({ id: p.id, km: km(at, p) })).sort((a, b) => a.km - b.km).slice(0, n);
  return q => {
    q = q.trim(); if (q.length < 2) return [];
    const hits = M.rankSpots(M.findSpots(snap.spots, q, M.townNamed(places.places, q)), q).slice(0, 8);
    const pc = M.postcodeKeys(q); let points = [];
    if (pc) { const at = (pc.sector && postcodes.sectors[pc.sector]) || postcodes.districts[pc.district];
      if (at) points.push({ name: pc.district, lat: at[0], lon: at[1] }); }
    if (!points.length) points = M.findTowns(places.places, q);
    const shown = new Set(hits.map(p => p.id));
    const near = points.flatMap(t => nearest(snap.spots.filter(p => !shown.has(p.id)), t, 5).map(x => 'spot:' + x.id));
    const outside = pc ? [] : M.findWaters(waters, q);
    for (const t of points) for (const w of M.watersNear(waters, t)) if (outside.length < 8 && !outside.some(o => o.id === w.id)) outside.push({ ...w, from: t.name });
    const least = l => Math.min(Infinity, ...l.map(x => x.km).filter(Number.isFinite));
    const first = points.length && least(outside.filter(w => !w.from || w.from === points[0].name)) < least(nearest(snap.spots, points[0], 1));
    const out = outside.map(w => 'water:' + w.id);
    return [...new Set([...hits.map(p => 'spot:' + p.id), ...(first ? [...out, ...near] : [...near, ...out])])];
  };
}

// ---------------------------------------------------------------- the new module
function engine() {
  const S = require(path.join(SITE, 'placesearch.js'));
  const e = S.createSearch({ spots: snap.spots, waters: snap.waters, places: places.places.concat(scotland.places), features: features.waters, postcodes });
  return q => e.search(q, { limit: 20 }).results.map(r => r.key);
}

// ---------------------------------------------------------------- scoring
const split = q => { let h = 2166136261; for (const c of norm(q)) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0; return h % 3 === 0 ? 'held' : 'dev'; };
const queries = () => fs.readFileSync(path.join(__dirname, 'queries.tsv'), 'utf8').split('\n').filter(l => l && !l.startsWith('#'))
  .map(l => { const [category, q, spec] = l.split('\t'); return { category, q, spec, want: resolve(spec), split: split(q) }; });

function run(search, list) {
  return list.map(x => {
    const t = process.hrtime.bigint(), got = search(x.q), ms = Number(process.hrtime.bigint() - t) / 1e6;
    const rank = x.spec === 'nothing' ? (got.length ? 0 : 1) : got.findIndex(k => x.want.has(k)) + 1;
    return { ...x, got, ms, rank };
  });
}
function score(rows) {
  const n = rows.length, at = k => rows.filter(r => r.rank >= 1 && r.rank <= k).length / n;
  return { n, top1: at(1), top3: at(3), top5: at(5), empty: rows.filter(r => r.spec !== 'nothing' && !r.got.length).length / Math.max(1, rows.filter(r => r.spec !== 'nothing').length) };
}
const pct = x => (100 * x).toFixed(0).padStart(3) + '%';
const line = (label, s) => `${label.padEnd(22)}${String(s.n).padStart(4)}  top1 ${pct(s.top1)}  top3 ${pct(s.top3)}  top5 ${pct(s.top5)}  no results ${pct(s.empty)}`;

// ---------------------------------------------------------------- queries no one chose: made from every listed name
function rng(seed) { let a = seed; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
// One slip in the longest word of each name: a letter left out, two swapped, one doubled or one wrong, anywhere,
// the first letter included.
function typoQueries(seed = 20261221) {
  const r = rng(seed), letters = 'abcdefghijklmnopqrstuvwxyz';
  return ITEMS.flatMap(x => {
    const ws = norm(x.name).split(' '), i = ws.reduce((b, w, j) => w.length > ws[b].length ? j : b, 0), w = ws[i];
    if (w.length < 5) return [];
    const at = Math.floor(r() * (w.length - 1)), kind = Math.floor(r() * 4), c = letters[Math.floor(r() * 26)];
    const bad = [w.slice(0, at) + w.slice(at + 1), w.slice(0, at) + w[at + 1] + w[at] + w.slice(at + 2), w.slice(0, at) + w[at] + w.slice(at),
      w.slice(0, at) + c + w.slice(at + 1)][kind];
    if (bad === w) return [];
    return [{ category: x.type, q: [...ws.slice(0, i), bad, ...ws.slice(i + 1)].join(' '), spec: x.name, want: new Set(ITEMS.filter(o => norm(o.name) === norm(x.name)).map(o => o.key)) }];
  });
}
// Typing a name letter by letter: the letters needed before it is in the first five.
function typing(search) {
  const need = snap.spots.map(s => { const n = s.name.toLowerCase(), key = 'spot:' + s.id;
    for (let k = 2; k <= n.length; k++) if (search(n.slice(0, k)).slice(0, 5).includes(key)) return k / n.length;
    return null; });
  const got = need.filter(x => x !== null).sort((a, b) => a - b);
  return { found: got.length, of: need.length, median: got[Math.floor(got.length / 2)] };
}

function payload() {
  const size = f => { const b = fs.readFileSync(f); return `${(b.length / 1024).toFixed(0).padStart(5)} KB, ${(zlib.gzipSync(b).length / 1024).toFixed(0).padStart(4)} KB gzipped`; };
  return [['placesearch.js (new)', path.join(SITE, 'placesearch.js')], ['places.json', path.join(ROOT, 'data/raw/places.json')], ['waters.json', path.join(ROOT, 'data/raw/waters.json')],
    ['places_scotland.json', path.join(ROOT, 'data/raw/places_scotland.json')],
    ['postcodes.json', path.join(ROOT, 'data/raw/postcodes.json')]].map(([n, f]) => `  ${n.padEnd(22)}${size(f)}`).join('\n');
}

module.exports = { typoQueries, typing, queries, run, score, baseline, engine, ITEMS, km, norm, snap };

if (require.main === module) {
  if (process.argv.includes('--typos')) {
    const list = typoQueries();
    for (const [label, make] of [['current', baseline], ['new', engine]]) {
      const search = make(), rows = run(search, list), t = typing(search);
      console.log(`\n== ${label} search`); console.log(line('one-slip names', score(rows)));
      for (const c of ['spot', 'water']) console.log(line(`  ${c}`, score(rows.filter(r => r.category === c))));
      console.log(`typing forecast places' names: ${t.found}/${t.of} reach the first five, the median after ${pct(t.median).trim()} of the name`);
    }
    console.log('\npayload'); console.log(payload());
    let t0 = process.hrtime.bigint(); engine(); console.log(`index build: ${(Number(process.hrtime.bigint() - t0) / 1e6).toFixed(0)} ms`);
    return;
  }
  const list = queries(), only = process.argv.includes('--baseline');
  // As the site runs it (preview/app.js): the current search, and the new one only where that finds nothing.
  const site = () => { const a = baseline(), b = engine(); return q => { const got = a(q); return got.length ? got : b(q); }; };
  for (const [label, make] of [['current', baseline], ...(only ? [] : [['new', engine], ['as wired into the site', site]])]) {
    const search = make(), rows = run(search, list);
    console.log(`\n== ${label} search`);
    console.log(line('all', score(rows)));
    console.log(line('all but "natural"', score(rows.filter(r => r.category !== 'natural'))));
    for (const s of ['dev', 'held']) console.log(line(`split: ${s}`, score(rows.filter(r => r.split === s))));
    for (const c of [...new Set(list.map(x => x.category))]) console.log(line(`  ${c}`, score(rows.filter(r => r.category === c))));
    const ms = rows.map(r => r.ms).sort((a, b) => a - b), q = p => ms[Math.min(ms.length - 1, Math.floor(p * ms.length))].toFixed(1);
    console.log(`latency per query: median ${q(.5)} ms, 95th ${q(.95)} ms, worst ${q(1)} ms (first includes warm-up)`);
    if (process.argv.includes('--misses') && label === 'new') for (const r of rows.filter(r => !(r.rank >= 1 && r.rank <= 3) && (r.split === 'dev' || process.argv.includes('--held'))))
      console.log(`MISS [${r.split}/${r.category}] ${r.q} rank=${r.rank} got ${r.got.slice(0, 4).join(' ')}`);
  }
}
