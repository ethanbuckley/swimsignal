// Situations a release has to handle, made from the same real reading. Each says what it changes, and the app labels the
// made-up ones on screen. The live feed files are never altered: a scene edits a copy in memory.
'use strict';
const Scenes = (() => {
  const LIST = [['live', 'Today as it is', 'The forecast issued at 14:07 on 22 December.'], ['returning', 'Back after a day', 'You last looked yesterday. The changes are the real ones between the two forecasts.'], ['warning', 'Official warning', 'Frensham Great Pond, which has real council and Environment Agency advice, is your first water.'], ['missing', 'Missing forecast', 'Made up: Burnsall has no level from Thursday, no hourly weather and no gauge reading.'], ['stale', 'Old information', 'Made up: 31 hours have passed and nothing newer has arrived.'], ['slow', 'Poor signal', 'Made up: every place takes three seconds to arrive.'], ['offline', 'No signal', 'Made up: only what the phone has kept can be opened.']];
  let raw = null, on = 'live'; const GONE = 'wharfe-burnsall', isDay = d => d >= C.iso(NOW());
  const old = p => { const q = { ...p, days: p.days.filter(d => isDay(d.date)), discharging: null, was: null, river: null, water: p.water && p.water.kind === 'measured' ? null : p.water, stale: true }; return q; };
  // A place's own file, as the scene has it.
  function full(p) {
    if (on === 'missing' && p.id === GONE) return { ...p, head: head(p.id), days: p.days.map((d, i) => (i < 2 ? d : { ...d, level: null, head: 'No forecast', why: ['The rain forecast for this day did not arrive, so no level was made.'], act: 'Check again later, and look at the water before you get in.', clears: null })), hourly: null, gauge: null, briefing: [...p.briefing.filter(b => !['level', 'level-past', 'gust'].includes(b.id)), { id: 'gap-level', text: 'The river gauge has sent no reading since 03:15 today.', relation: 'unknown', evidence: { source: 'River level gauge', at: null, what: 'Made up for this example' }, values: {} }, { id: 'gap-wx', text: 'The hourly weather forecast has not arrived.', relation: 'unknown', evidence: { source: 'Met Office 2 km forecast, from Open-Meteo', at: null, what: 'Made up for this example' }, values: {} }] };
    if (on === 'stale') return { ...p, head: head(p.id), days: p.days.filter(d => isDay(d.date)), gauge: p.gauge ? { ...p.gauge, stale: true, ahead: p.gauge.ahead } : p.gauge, upstream: p.upstream && p.upstream.map(u => ({ ...u, mark: 'unknown', status: 'no current feed' })), briefing: [{ id: 'old', text: 'The gauge and overflow readings on this phone are more than a day old, so they are not described as now.', relation: 'unknown', evidence: { source: 'This phone', at: FEED.ix.read_at, what: 'Last update received' }, values: {} }, ...p.briefing.filter(b => b.id === 'rain')] };
    return p.head === head(p.id) ? p : { ...p, head: head(p.id) };
  }
  function set(name) {
    raw = raw || { places: FEED.ix.places, dates: FEED.ix.dates }; on = name; FEED.skew = name === 'stale' ? 31 : 0; FEED.offline = name === 'offline'; FEED.slow = name === 'slow' ? 3000 : 0; FEED.scene = name;
    let ps = raw.places; if (name === 'stale') ps = ps.map(old); if (name === 'missing') ps = ps.map(p => (p.id === GONE ? { ...p, days: p.days.map((d, i) => (i < 2 ? d : { ...d, level: null })), river: null, was: null } : p));
    FEED.ix.places = ps; FEED.ix.dates = raw.dates.filter(isDay); FEED.by = new Map(ps.map(p => [p.id, p])); FEED.full.clear();
    if (name === 'offline') Store.s.saved.forEach(id => { FEED.offline = false; placeFile(id).catch(() => {}); FEED.offline = true; });
    FEED.seen = name === 'returning' ? { at: Date.parse(raw.dates[0]) - 864e5 + 18.4 * 36e5, levels: Object.fromEntries(ps.map(p => [p.id, { [raw.dates[0]]: p.was || p.days[0].level }])), river: Object.fromEntries(ps.filter(p => p.river).map(p => [p.id, p.river.m - (p.river.change_24h_mm || 0) / 1000])) } : FEED.kept;
  }
  return { LIST, set, full, get on() { return on; } };
})();

// What moved between the last time the app was open and now, at the saved waters only. Figures, never reasons.
function since() {
  const s = FEED.seen; if (!s || NOW() - s.at < 36e5) return null; const out = [];
  for (const p of saved()) { for (const d of p.days) { const was = (s.levels[p.id] || {})[d.date]; if (was && d.level && was !== d.level) out.push({ id: p.id, k: 'forecast', t: `${p.title}: ${dayIn(d.date)} was forecast ${was} risk. It is now ${d.level}.` }); } const r = (s.river || {})[p.id]; if (!C.nil(r) && p.river) { const c = Math.round((p.river.m - r) * 100); if (Math.abs(c) >= 5) out.push({ id: p.id, k: 'measured', t: `${p.title}: the ${p.water_kind} is ${Math.abs(c)} cm ${c > 0 ? 'higher' : 'lower'}, at ${p.river.m.toFixed(2)} m.` }); } }
  return { at: s.at, out };
}
const remember = () => { if (FEED.scene && FEED.scene !== 'live') return; try { localStorage.setItem('swimsignal.app.seen', JSON.stringify({ at: NOW(), levels: Object.fromEntries(saved().map(p => [p.id, Object.fromEntries(p.days.map(d => [d.date, d.level]))])), river: Object.fromEntries(saved().filter(p => p.river).map(p => [p.id, p.river.m])) })); } catch {} };
const ageHours = () => (NOW() - Date.parse(FEED.ix.issued_at)) / 36e5;
const staleLine = () => (ageHours() > 6 ? `<p class="offline">${ic('off')}This forecast is ${Math.round(ageHours())} hours old. Nothing newer has reached the phone.</p>` : FEED.offline ? `<p class="offline">${ic('off')}No signal. Showing the forecast issued ${stamp(FEED.ix.issued_at)}.</p>` : '');
