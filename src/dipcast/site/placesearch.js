// Location search over the forecast spots, the official bathing waters outside the forecast, OS rivers and lakes,
// towns and postcodes (docs/LOCATION-SEARCH-2026-12.md). Plain functions, no document and no network: the caller reads
// the files the build already publishes and hands them in. Not yet used by any page.
//
// Ranking uses names, aliases and distance only. A level, a notice or a missing reading is never passed in, so a
// place with no pollution information can never rank as if its information were good.
(function () {
'use strict';

// ------------------------------------------------------------------------------ words
const norm = s => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  .replace(/['’`]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
const words = s => { const n = norm(s); return n ? n.split(' ') : []; };
// Words that name a kind of thing or join others. They help a match and are never needed for one, unless they are
// all that was typed ("Weir", "Bridge").
const GENERIC = new Set(['the', 'a', 'at', 'on', 'of', 'in', 'near', 'by', 'and', 'river', 'afon', 'lake', 'loch', 'lough',
  'water', 'beach', 'bay', 'pool', 'weir', 'bridge', 'falls', 'mere', 'tarn', 'reservoir']);
// Typed words that say why, not where. Removed before matching.
const FILLER = [/^(is|are) (.+?) (clean|safe|polluted|dirty)( today| now| at the moment)?$/, 2];
const INTENT = /\b(wild swimming|open water swimming|river swimming|sea swimming|swimming|swim|paddleboarding|paddle boarding|kayaking|canoeing|boating|sewage|pollution|water quality|water temperature|temperature|conditions|forecast|places to)\b/g;
const KINDS = { lake: 'lake', lakes: 'lake', loch: 'lake', lochs: 'lake', river: 'river', rivers: 'river', beach: 'sea', beaches: 'sea', sea: 'sea' };
// Other names people use. `say` replaces what was typed. `area` answers with that area's forecast places.
const ALIASES = {
  isis: { say: 'river thames' },
  'lake district': { area: 'Cumbria and the Lake District' },
  'peak district': { area: 'Peak District and Sheffield' },
  'yorkshire dales': { area: 'Yorkshire' },
  'norfolk broads': { area: 'East of England' },
  'hyde park': { say: 'serpentine' },
  'lady pond': { say: 'ladies pond' },
  'ladys pond': { say: 'ladies pond' },
  'bath weir': { say: 'warleigh weir' },
  'fell foot': { say: 'fellfoot' },
};
// data/places.json holds England's and Wales's places (scripts/make_places.py). These cities are added so that a
// search from Scotland or Ireland finds the bathing waters near them. City centres, to two decimal places.
const CITIES = [['Edinburgh', 55.95, -3.19], ['Glasgow', 55.86, -4.25], ['Aberdeen', 57.15, -2.09], ['Dundee', 56.46, -2.97],
  ['Inverness', 57.48, -4.22], ['Stirling', 56.12, -3.94], ['Perth', 56.40, -3.43], ['Belfast', 54.60, -5.93],
  ['Derry', 55.00, -7.31], ['Dublin', 53.35, -6.26], ['Cork', 51.90, -8.47], ['Galway', 53.27, -9.06],
  ['Limerick', 52.66, -8.63], ['Waterford', 52.26, -7.11], ['Sligo', 54.27, -8.47]];

const MILE_KM = 1.609344;
const NEAR_MILES = 30, NEAR_MIN = 3, NEAR_MAX = 12;
const kmBetween = (a, b) => { const r = Math.PI / 180, dla = (b.lat - a.lat) * r, dlo = (b.lon - a.lon) * r;
  const h = Math.sin(dla / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dlo / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };

// Letters to change, add, drop or swap with a neighbour to turn a into b; more than `max` is returned as max + 1.
function distance(a, b, max) {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let two = [], one = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const now = [i]; let least = i;
    for (let j = 1; j <= b.length; j++) {
      let d = Math.min(one[j] + 1, now[j - 1] + 1, one[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d = Math.min(d, two[j - 2] + 1);
      now.push(d); if (d < least) least = d;
    }
    if (least > max) return max + 1;
    two = one; one = now;
  }
  return Math.min(one[b.length], max + 1);
}
const budget = w => w.length < 4 ? 0 : w.length < 8 ? 1 : 2;

// ------------------------------------------------------------------------------ an index of words
// add(doc, text, weight) then build(); match(word) gives each doc the best weight × closeness it has for the word.
function wordIndex() {
  const post = new Map(); let sorted = [], byFirst = new Map();
  const put = (w, doc, weight) => { let m = post.get(w); if (!m) post.set(w, m = new Map()); if (!(m.get(doc) >= weight)) m.set(doc, weight); };
  return {
    add(doc, text, weight) {
      const ws = words(text);
      ws.forEach((w, i) => { put(w, doc, weight); if (i) put(ws[i - 1] + w, doc, weight * 0.95); });   // "derwentwater"
    },
    build() {
      sorted = [...post.keys()].sort(); byFirst = new Map();
      for (const w of sorted) { if (!byFirst.has(w[0])) byFirst.set(w[0], []); byFirst.get(w[0]).push(w); }
    },
    // fuzzy: allow misspellings. A doc's value is [score, how], how 3 exact, 2 the start of a word, 1 misspelt.
    match(word, fuzzy) {
      const out = new Map();
      const take = (w, close, how) => { for (const [doc, weight] of post.get(w)) { const s = close * weight, had = out.get(doc); if (!had || had[0] < s) out.set(doc, [s, how]); } };
      if (post.has(word)) take(word, 1, 3);
      if (word.length >= 1) {
        let lo = 0, hi = sorted.length;
        while (lo < hi) { const mid = (lo + hi) >> 1; if (sorted[mid] < word) lo = mid + 1; else hi = mid; }
        for (let i = lo; i < sorted.length && sorted[i].startsWith(word); i++) if (sorted[i] !== word) take(sorted[i], 0.6 + 0.3 * word.length / sorted[i].length, 2);
      }
      const max = fuzzy ? budget(word) || (fuzzy === 'all' && word.length === 3 ? 1 : 0) : 0;
      // 'any' also looks at words with another first letter ("indermere"), for words long enough not to be noise.
      const bucket = fuzzy === 'any' && word.length >= 6 ? sorted : byFirst.get(word[0]) || [];
      if (max) for (const w of bucket) {
        if (w === word || w.startsWith(word)) continue;
        const d = distance(word, w, max);
        if (d <= max) take(w, d === 1 ? 0.55 : 0.4, 1);
      }
      return out;
    },
  };
}

// Every word typed (generic ones aside) must be found in a doc. The doc's score is the mean of its words' scores, with
// a little for each generic word it also holds. `how` is its weakest word's.
function lookup(index, typed, fuzzy) {
  let need = typed.filter(w => !GENERIC.has(w)), extra = typed.filter(w => GENERIC.has(w));
  if (!need.length) { need = typed; extra = []; }
  if (!need.length) return new Map();
  // A word that is found as typed, or as the start of a word, is not also read as a misspelling.
  // 'all' (used when that finds nothing) reads every word both ways: "Lock Lomond", where "Lock" is a word too.
  const hits = need.map(w => { if (fuzzy === 'all' || fuzzy === 'any') return index.match(w, fuzzy);
    const plain = index.match(w, false); return plain.size || !fuzzy ? plain : index.match(w, true); });
  const out = new Map();
  for (const [doc, first] of hits[0]) {
    let sum = first[0], how = first[1], all = true;
    for (let i = 1; i < hits.length && all; i++) { const h = hits[i].get(doc); if (h) { sum += h[0]; how = Math.min(how, h[1]); } else all = false; }
    if (all) out.set(doc, { score: sum / need.length, how });
  }
  for (const w of extra) { const h = index.match(w, false); for (const [doc, v] of out) if (h.has(doc)) v.score += 0.04 * h.get(doc)[0]; }
  return out;
}

// ------------------------------------------------------------------------------ the engine
const waterName = w => String(w || '').replace(/\s*\([^)]*\)\s*$/, '');   // "Windermere (N Basin)" is Windermere
const CAPABILITY = { forecast: 'SwimSignal forecast', official: 'Official records only, no forecast',
  map: 'No listed place: forecast by tapping the water on the map', place: 'Town or postcode' };

function createSearch(data = {}) {
  const items = [], places = [], features = [];
  const itemIndex = wordIndex(), placeIndex = wordIndex(), featureIndex = wordIndex();
  let postcodes = null;

  // The rivers' and lakes' other names (OS: "River Wye", "Afon Gwy"), so a spot on one is found by either.
  const alternative = new Map();
  for (const f of data.features || []) if (f[1]) alternative.set(norm(f[0]), f[1]);

  const ids = new Set((data.spots || []).map(s => s.id));
  for (const s of data.spots || []) {
    const lat = Number(s.lat), lon = Number(s.lon), lake = waterName((s.location || {}).watercourse);
    items.push({ key: 'spot:' + s.id, type: 'forecast', id: s.id, name: s.name, kind: s.kind, lat, lon, river: s.river || '',
      group: s.river || lake || '', area: s.area || '' });
  }
  // A water that is a forecast place under its own id is that place (preview/model.js, outsideWaters).
  for (const w of data.waters || []) if (!ids.has(w[1]) && !ids.has('bw-' + w[1])) {
    items.push({ key: 'water:' + w[1], type: 'official', id: w[1], name: w[0], kind: w[5] || '', lat: w[3], lon: w[4], river: '', group: '', area: w[2] || '' });
  }
  items.forEach((x, i) => {
    itemIndex.add(i, x.name, 1);
    if (x.river) { itemIndex.add(i, x.river, 0.8); const alt = alternative.get(norm(x.river)); if (alt) itemIndex.add(i, alt, 0.8); }
    if (x.group && x.group !== x.river) itemIndex.add(i, x.group, 0.8);
    itemIndex.add(i, x.area, 0.45);
  });
  itemIndex.build();

  const addPlaces = (list, big) => { for (const [name, lat, lon] of list) {
    const bare = norm(name.split(',')[0]);
    places.push({ key: 'place:' + name, type: 'place', name, lat, lon, bare, full: norm(name), big });
  } };
  addPlaces(CITIES, true);
  addPlaces(data.places || [], false);
  places.forEach((p, i) => placeIndex.add(i, p.name.split(',')[0], 1));
  placeIndex.build();

  for (const [name, alt, kind, near, , , , , lat, lon, size] of data.features || []) {
    features.push({ key: 'map:' + norm(name), type: 'map', name, alt: alt || '', kind, near: near || '', lat, lon, size });
  }
  features.forEach((f, i) => { featureIndex.add(i, f.name, 1); if (f.alt) featureIndex.add(i, f.alt, 0.9); });
  featureIndex.build();
  postcodes = data.postcodes || null;

  const result = (x, extra = {}) => ({ key: x.key, type: x.type, id: x.id, name: x.name, kind: x.kind, lat: x.lat, lon: x.lon,
    group: x.group || '', area: x.area || '', capability: CAPABILITY[x.type], ...extra });

  function postcodeAt(q) {
    const m = /^\s*([a-z]{1,2}\d[a-z\d]?)(?:\s*(\d)([a-z]{2})?)?\s*$/i.exec(q);
    if (!m || !postcodes) return null;
    const district = m[1].toUpperCase(), sector = m[2] ? `${district} ${m[2]}` : null;
    const at = (sector && postcodes.sectors[sector]) || postcodes.districts[district];
    return at ? { name: sector && postcodes.sectors[sector] ? sector : district, lat: at[0], lon: at[1] } : null;
  }

  // The towns a phrase names: in full (every town of that name, biggest first: the file's order), else by its
  // start, else, where asked, misspelt.
  function townsFor(phrase, fuzzy) {
    const full = norm(phrase); if (full.length < 3) return [];
    let hit = places.filter(p => p.full === full);
    if (!hit.length || hit[0].full === hit[0].bare) {
      const same = places.filter(p => p.bare === full && !hit.includes(p)); hit = hit.concat(same);
    }
    if (hit.length) {   // a city added above and the file's own entry are one place
      const out = []; for (const p of hit) if (!out.some(o => kmBetween(o, p) < 8)) out.push(p);
      return out.slice(0, 3).map(p => ({ ...p, how: 3 }));
    }
    hit = places.filter(p => p.bare.startsWith(full + ' '));   // "Bowness", "Henley"
    if (!hit.length) hit = places.filter(p => p.bare.startsWith(full));
    if (hit.length) return hit.slice(0, 2).map(p => ({ ...p, how: 2 }));
    if (!fuzzy || full.length < 5) return [];
    const max = budget(full.replace(/ /g, '')); let best = [], least = max + 1;
    for (const p of places) { if (p.bare[0] !== full[0]) continue; const d = distance(full, p.bare, max);
      if (d < least) { least = d; best = [p]; } else if (d === least && d <= max) best.push(p); }
    return best.slice(0, 2).map(p => ({ ...p, how: 1 }));
  }

  // Items around a point, nearest first. With a kind, only that kind. Within `miles`, and where that holds fewer
  // than NEAR_MIN and no kind was asked, the nearest NEAR_MIN.
  function around(at, kind, miles = NEAR_MILES) {
    const all = items.filter(x => (!kind || x.kind === kind) && Number.isFinite(x.lat)).map(x => ({ x, km: kmBetween(at, x) })).sort((a, b) => a.km - b.km);
    let near = all.filter(o => o.km <= miles * MILE_KM);
    if (near.length < (kind ? 1 : NEAR_MIN)) near = all.slice(0, NEAR_MIN);   // each result says how far
    return near.slice(0, NEAR_MAX).map(o => result(o.x, { km: o.km, from: at.name, match: 'near' }));
  }

  function entities(typed, fuzzy, towards) {
    const found = [...lookup(itemIndex, typed, fuzzy)].map(([i, v]) => ({ x: items[i], ...v }));
    const phrase = typed.join(' '), squashed = typed.join('');
    for (const f of found) {
      const n = norm(f.x.name);
      if (n === phrase || n.replace(/ /g, '') === squashed) f.score += 0.3;
      else if (n.startsWith(phrase)) f.score += 0.1;
      f.km = towards ? kmBetween(towards, f.x) : null;
    }
    // Text first. Among equal text, the forecast places, then the nearer to the town named, then A to Z.
    return found.sort((a, b) => Math.round((b.score - a.score) * 20) || (a.x.type === 'official') - (b.x.type === 'official')
      || (a.km ?? 0) - (b.km ?? 0) || a.x.name.localeCompare(b.x.name));
  }
  const asResult = f => result(f.x, { match: f.how === 3 ? 'exact' : f.how === 2 ? 'starts' : 'spelling', ...(f.km === null ? {} : { km: f.km }) });

  // Rivers and lakes by name, the longest first among equals, for water with no listed place of its own.
  function mapWaters(typed, fuzzy, listed) {
    if (typed.join('').length < 3 || typed.every(w => GENERIC.has(w))) return [];
    const have = new Set(listed.map(f => norm(f.x.group)));
    return [...lookup(featureIndex, typed, fuzzy)].map(([i, v]) => ({ f: features[i], ...v }))
      .filter(o => !have.has(norm(waterName(o.f.name))))
      .sort((a, b) => b.how - a.how || (norm(b.f.name) === typed.join(' ')) - (norm(a.f.name) === typed.join(' ')) || b.score - a.score || b.f.size - a.f.size)
      .slice(0, 3).map(o => result(o.f, { match: o.how === 3 ? 'exact' : o.how === 2 ? 'starts' : 'spelling', from: o.f.near }));
  }

  const dedupe = list => { const seen = new Set(); return list.filter(r => !seen.has(r.key) && seen.add(r.key)); };
  // Turn and turn about, so two towns of one name are both near the top.
  const interleave = lists => { const out = []; for (let i = 0; lists.some(l => i < l.length); i++) for (const l of lists) if (i < l.length) out.push(l[i]); return out; };

  function search(q, opts = {}) {
    const limit = opts.limit || 8;
    let text = String(q ?? '').trim();
    const done = (intent, results, more = {}) => ({ query: String(q ?? ''), intent, ...more, results: dedupe(results).slice(0, limit) });
    if (norm(text).length < 2) return done('none', []);

    const pc = postcodeAt(text);
    if (pc) return done('postcode', around(pc), { place: pc });
    if (/^\s*[a-z]{1,2}\d[a-z\d]?(\s*\d([a-z]{2})?)?\s*$/i.test(text)) return done('postcode', []);

    let t = norm(text);
    const clean = FILLER[0].exec(t); if (clean) t = clean[FILLER[1]];
    // "lakes near me": answered around opts.here ({lat, lon}); without it the caller is told to ask for a position.
    const me = /^(.*?)\s*\b(?:near|around|close to|by)\s+me$/.exec(t);
    if (me) {
      const kindWord = words(me[1]).find(w => w in KINDS), kind = kindWord ? KINDS[kindWord] : null;
      return opts.here ? done('near', around({ ...opts.here, name: 'you' }, kind), { kind }) : done('need-location', [], { kind });
    }
    for (const [from, to] of Object.entries(ALIASES)) {
      if (!new RegExp(`(^| )${from}( |$)`).test(t)) continue;
      if (to.area) {
        const inArea = items.filter(x => x.type === 'forecast' && x.area === to.area).sort((a, b) => a.name.localeCompare(b.name));
        return done('area', inArea.map(x => result(x, { match: 'area' })), { area: to.area });
      }
      t = t.replace(from, to.say);
    }

    // The words as typed, when they name something outright ("Nidd at the Lido", "Sharrah Pool").
    const whole = words(t);
    const direct = entities(whole, false, null);
    const namedOutright = direct.some(f => f.how === 3 && norm(f.x.name).includes(t));

    // "lakes near Kendal", "swimming near NW1", "beaches in Tenby".
    const nl = !namedOutright && /^(.*?)\s*\b(near|around|close to|in|by)\b\s+(.+)$/.exec(t);
    if (nl) {
      const [, head, prep, tail] = nl;
      const kindWord = words(head).find(w => w in KINDS);
      const kind = /sea swimming/.test(head) ? 'sea' : /river swimming/.test(head) ? 'river' : kindWord ? KINDS[kindWord] : null;
      const what = words(head.replace(INTENT, ' ')).filter(w => !(w in KINDS));
      const at = postcodeAt(tail) || townsFor(tail, true)[0] || null;
      if (at && !what.length) return done('near', around(at, kind), { place: at, kind });
      // "River Thames near Oxford": the thing named, nearest the town first.
      if (at) { const named = entities(words(head.replace(INTENT, ' ')), true, at).sort((a, b) => a.km - b.km);
        if (named.length) return done('named-near', named.map(asResult), { place: at }); }
      if (prep === 'near' && !at) return done('near', [], { unknownPlace: tail });
    }

    // Words that say why, not where ("Coniston boating"), are dropped when something is left.
    const bare = namedOutright ? t : t.replace(INTENT, ' ').trim();
    const typed = words(bare).length ? words(bare) : [];
    if (!typed.length) return done('none', []);
    const phrase = typed.join(' ');

    let towns = townsFor(phrase, false);
    let named = bare === t ? direct : entities(typed, false, null);
    if (!named.length) named = entities(typed, true, towns[0] || null);
    else if (towns.length) for (const f of named) f.km = kmBetween(towns[0], f.x);
    if (towns.length && named.length) named = entities(typed, named[0].how === 1, towns[0]);
    if (!named.length && !towns.length) towns = townsFor(phrase, true);
    if (!named.length && !towns.length && typed.length > 1) named = entities(typed, 'all', null);
    if (!named.length && !towns.length) named = entities(typed, 'any', null);
    let map = mapWaters(typed, false, named);
    if (!map.length && !named.length && !towns.length && phrase.length >= 6) map = mapWaters(typed, true, named);

    // Names that hold what was typed come first. A name that only starts like a town typed in full ("York" in
    // "Yorkshire") or is only a guess at a spelling goes after the places around that town.
    // "Newquay" is not the Welsh "New Quay": two words run together do not count against a town typed in full.
    const says = x => [x.name, x.river, x.group].some(v => ` ${norm(v)} `.includes(` ${phrase} `)) || norm(x.name).startsWith(phrase);
    const strong = named.filter(f => !(towns.length && towns[0].how === 3) || says(f.x));
    const weak = named.filter(f => !strong.includes(f));
    // Where the names found are by one town of that name, another county's is left out: "Coniston" the lake's, not
    // the East Riding village with its beaches.
    const by = towns.filter(town => strong.some(f => Number.isFinite(f.x.lat) && kmBetween(town, f.x) <= NEAR_MILES * MILE_KM));
    if (by.length) towns = by;
    const nearTowns = interleave(towns.map(town => around(town, null)));
    // A river or lake typed in full with no listed place ("River Kennet") comes before places that merely share a word.
    const exactMap = map.filter(m => norm(m.name) === phrase && !strong.some(f => f.how === 3));
    const results = [...exactMap, ...strong.map(asResult), ...nearTowns, ...weak.map(asResult), ...map];
    return done(towns.length && !strong.length ? 'near' : 'name', results, towns.length ? { place: towns[0] } : {});
  }

  // The listed places nearest one result, for "also nearby". Distance only: it says nothing about their water.
  function nearby(key, n = 3) {
    const x = items.find(i => i.key === key);
    if (!x || !Number.isFinite(x.lat)) return [];
    return items.filter(o => o !== x && Number.isFinite(o.lat)).map(o => ({ o, km: kmBetween(x, o) })).sort((a, b) => a.km - b.km)
      .slice(0, n).map(({ o, km }) => result(o, { km, from: x.name, match: 'near' }));
  }

  return { search, nearby, size: { items: items.length, places: places.length, features: features.length } };
}

// ------------------------------------------------------------------------------ recent searches
// The last picks, newest first, kept in this browser only. storage: localStorage, or anything with its two methods.
const RECENT_KEY = 'dipcast.search.recent';
function recent(storage, max = 5) {
  const read = () => { try { const a = JSON.parse(storage.getItem(RECENT_KEY)); return Array.isArray(a) ? a.filter(r => r && typeof r.key === 'string' && typeof r.name === 'string') : []; } catch (e) { return []; } };
  const write = a => { try { storage.setItem(RECENT_KEY, JSON.stringify(a)); } catch (e) { /* storage refused: nothing is kept */ } };
  return { list: read, add(r) { write([{ key: r.key, name: r.name, type: r.type, id: r.id }, ...read().filter(x => x.key !== r.key)].slice(0, max)); }, clear() { write([]); } };
}

const api = { createSearch, recent, norm, distance, ALIASES, CITIES };
if (typeof module === 'object' && module.exports) module.exports = api;
else globalThis.PlaceSearch = api;
})();
