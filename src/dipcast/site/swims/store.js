// What someone has swum, read from and written to their own browser. No page code here, so it can be tested alone.
// A swim with a day goes into the live site's own journal (dipcast.swims), in the same shape, so both show the same swims.
// "I have swum here, but not sure when" has no home in that journal, because it needs a day. It goes under swimsignal.been.
(function () {
const SWIMS = 'dipcast.swims', BEEN = 'swimsignal.been', MOST = 500, NOTE = 280;
const isDay = s => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && s >= '1900-01-01' && !Number.isNaN(Date.parse(s + 'T12:00:00Z')) && new Date(s + 'T12:00:00Z').toISOString().slice(0, 10) === s;
const isPart = s => s === '' || (typeof s === 'string' && /^\d{4}(-(0[1-9]|1[0-2]))?$/.test(s) && s >= '1900');
const RISKY = new Set(['high', 'very high']);
const parse = (s, k) => { try { const v = JSON.parse(s.getItem(k) || '[]'); return Array.isArray(v) ? v : []; } catch { return []; } };
const put = (s, k, v) => { try { s.setItem(k, JSON.stringify(v)); return true; } catch { return false; } };
const local = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

// Every swim, newest first, those with no day last. when: a day, a month, a year or ''.
function all(s) {
  const seen = new Set(), out = [];
  for (const e of parse(s, SWIMS)) { if (!e || typeof e.id !== 'string' || !isDay(e.date)) continue; const key = e.key || `${e.id}@${e.date}`; if (seen.has(key)) continue; seen.add(key);
    out.push({ key, id: e.id, name: e.name || '', when: e.date, note: e.note || '', risky: RISKY.has(e.seen ? e.seen.level : e.level) }); }
  for (const e of parse(s, BEEN)) if (e && typeof e.id === 'string' && isPart(e.when) && !seen.has(e.key)) { seen.add(e.key); out.push({ key: e.key, id: e.id, name: e.name || '', when: e.when, note: e.note || '', risky: false }); }
  return out.sort((a, b) => (a.when < b.when ? 1 : a.when > b.when ? -1 : 0));
}
function problem(d, today = local()) {
  if (!d.id) return 'Choose a place first.';
  if (isDay(d.when)) return d.when > today ? 'Choose the day you swam: today or before.' : d.when < '2000' ? 'For a swim before 2000, give the month or the year.' : '';   // the live journal drops days before 2000
  if (!isPart(d.when)) return 'Choose the day, month or year, or say that you are not sure.';
  return d.when && d.when > today.slice(0, d.when.length) ? 'That is in the future. Choose this month or before.' : '';
}
function add(s, d, now = new Date(), rand = Math.random) {
  const wrong = problem(d, local(now)); if (wrong) return { ok: false, say: wrong };
  const day = isDay(d.when), k = day ? SWIMS : BEEN, had = parse(s, k); if (had.length >= MOST) return { ok: false, say: `This browser keeps up to ${MOST} swims.` };
  if (!day && had.some(e => e.id === d.id && e.when === d.when)) return { ok: true, same: true };
  const key = `j${now.getTime().toString(36)}${Math.floor(rand() * 36 ** 4).toString(36).padStart(4, '0')}`, note = String(d.note || '').trim().slice(0, NOTE);
  const e = day ? { id: d.id, date: d.when, level: null, key, name: d.name || '', time: '', minutes: null, note, photos: 0, at: now.toISOString(), seen: null } : { id: d.id, when: d.when, key, name: d.name || '', note };
  return put(s, k, [...had, e]) ? { ok: true, key } : { ok: false, say: 'This browser could not keep it. Private browsing can cause this.' };
}
function remove(s, key) {
  let out = null; for (const k of [SWIMS, BEEN]) { const had = parse(s, k), left = had.filter(e => (e.key || `${e.id}@${e.date}`) !== key); if (left.length < had.length) { out = { k, e: had.find(e => (e.key || `${e.id}@${e.date}`) === key) }; put(s, k, left); } } return out;
}
const restore = (s, g) => put(s, g.k, [...parse(s, g.k), g.e]);

// Swims joined into waters: every place on one Lake District lake is that lake. at(id) gives { n, kind, E, N, lake } or null.
function waters(list, at, lakeName) {
  const m = new Map(); for (const e of list) { const p = at(e.id), lake = p && p.lake, id = lake || e.id; let w = m.get(id);
    if (!w) m.set(id, w = { id, lake: lake || '', n: lake ? lakeName(lake) : (p && p.n) || e.name || e.id, kind: p ? p.kind : '', E: p && p.E, N: p && p.N, swims: [] }); w.swims.push(e); }
  return [...m.values()];
}
// The challenge. A swim logged on a day SwimSignal forecast high or very high risk stays in the record but does not count, as on the live passport.
function challenge(ws, ins) {
  const by = new Map(ws.filter(w => w.lake).map(w => [w.lake, w]));
  return ins.map(l => { const w = by.get(l.id), good = w ? w.swims.filter(e => !e.risky) : []; return { ...l, done: good.length > 0, held: !!w && !good.length, first: good.map(e => e.when).filter(Boolean).sort()[0] || '' }; });
}
// First lake, river and sea swim, from swims whose day, month or year is known.
function firsts(ws) {
  return [['lake', 'First lake'], ['river', 'First river'], ['sea', 'First sea swim']].map(([k, t]) => { const x = ws.filter(w => w.kind === k).flatMap(w => w.swims.filter(e => e.when).map(e => ({ w, when: e.when }))).sort((a, b) => (a.when < b.when ? -1 : 1))[0]; return x && { t, n: x.w.n, id: x.w.id, when: x.when }; }).filter(Boolean);
}
// One year, from the same waters. fresh: places whose first swim in the record is this year. That needs an earlier year in the
// record to compare with, and a place with an undated swim is left out, because that swim may have been earlier.
const YEAR_FROM = 5;   // swims in a year before its summary is offered; a guess, not measured
function year(ws, y, now = new Date()) {
  y = String(y); const mine = ws.map(w => ({ ...w, swims: w.swims.filter(e => e.when.slice(0, 4) === y) })).filter(w => w.swims.length), months = Array(12).fill(0); let swims = 0, loose = 0;
  for (const w of mine) for (const e of w.swims) { swims++; if (e.when.length > 4) months[+e.when.slice(5, 7) - 1]++; else loose++; }
  const before = ws.some(w => w.swims.some(e => e.when && e.when.slice(0, 4) < y));
  const fresh = before ? mine.filter(w => ws.find(x => x.id === w.id).swims.every(e => e.when && e.when.slice(0, 4) >= y)).map(w => { const f = w.swims.map(e => e.when).sort((a, b) => (a.length > 4) === (b.length > 4) ? (a < b ? -1 : 1) : b.length - a.length)[0]; return { w, at: f, m: f.length > 4 ? M[f.slice(5, 7) - 1] : '' }; }).sort((a, b) => ((a.at.slice(5, 7) || '99') < (b.at.slice(5, 7) || '99') ? -1 : 1)) : [];
  return { y, swims, ws: mine.sort((a, b) => { const f = w => w.swims.map(e => e.when.slice(0, 7)).sort((p, q) => q.length - p.length || (p < q ? -1 : 1))[0]; return f(a) < f(b) ? -1 : f(a) > f(b) ? 1 : a.n < b.n ? -1 : 1; }), months, loose, fresh, open: y === local(now).slice(0, 4) && now.getMonth() < 11, enough: swims >= YEAR_FROM };
}
const years = ws => { const m = new Map(); for (const w of ws) for (const e of w.swims) if (e.when) m.set(e.when.slice(0, 4), (m.get(e.when.slice(0, 4)) || 0) + 1); return [...m].map(([y, n]) => ({ y, n })).sort((a, b) => b.y - a.y); };
// Undated swims for a copy, and back from one. The live journal reads the same file and passes over this part.
const been = s => parse(s, BEEN).filter(e => e && typeof e.id === 'string' && isPart(e.when));
function addBeen(s, list) {
  const had = parse(s, BEEN), keys = new Set(had.map(e => e.key)), more = (Array.isArray(list) ? list : []).filter(e => e && typeof e.id === 'string' && isPart(e.when) && typeof e.key === 'string' && e.key.length < 161 && !keys.has(e.key)).slice(0, Math.max(0, MOST - had.length))
    .map(e => ({ id: e.id.slice(0, 120), when: e.when, key: e.key, name: String(e.name || '').slice(0, 120), note: String(e.note || '').slice(0, NOTE) }));
  return more.length && !put(s, BEEN, [...had, ...more]) ? -1 : more.length;
}
const M = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const say = w => (!w ? 'day not noted' : w.length === 4 ? w : w.length === 7 ? `${M[w.slice(5) - 1]} ${w.slice(0, 4)}` : `${+w.slice(8)} ${M[w.slice(5, 7) - 1]} ${w.slice(0, 4)}`);
const A = { SWIMS, BEEN, all, problem, add, remove, restore, waters, challenge, firsts, year, years, YEAR_FROM, been, addBeen, say, local };
if (typeof window === 'object') window.STORE = A; if (typeof module === 'object') module.exports = A;
})();
