// What the app keeps, on the phone only: saved waters, watched swims, the journal and settings. One small object, read back
// field by field, so a damaged or older copy never breaks the app.
'use strict';
const Store = (() => {
  const KEY = 'swimsignal.app.v2', START = { saved: ['wharfe-burnsall', 'bw-ukd1203-45650', 'grasmere', 'avon-warleigh-weir', 'thames-port-meadow'], watched: null, swims: null, look: 'auto', map: 'dark', start: { name: 'Ambleside', lat: 54.432, lon: -2.962 }, miles: 25, suits: { gust: 25, air: 0 }, mute: [],
    notes: { advice: true, eve: true, watched: true, level: true, spill: false, quiet: true }, examples: true };
  let s; const ok = Array.isArray, subs = [];
  try { const j = JSON.parse(localStorage.getItem(KEY) || '{}'); s = { ...START, ...j, notes: { ...START.notes, ...j.notes }, suits: { ...START.suits, ...j.suits } }; if (!ok(s.saved)) s.saved = START.saved; if (!ok(s.mute)) s.mute = []; if (!ok(s.watched)) s.watched = null; } catch { s = structuredClone(START); }
  const keep = () => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch {} subs.forEach(f => f(s)); };
  return { get s() { return s; }, set(o) { Object.assign(s, o); keep(); }, on: f => subs.push(f), reset() { s = structuredClone(START); keep(); }, has: id => s.saved.includes(id),
    toggle(id) { const on = !s.saved.includes(id); s.saved = on ? [...s.saved, id] : s.saved.filter(x => x !== id); keep(); return on; } };
})();
