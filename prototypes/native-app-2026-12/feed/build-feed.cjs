#!/usr/bin/env node
// The app feed: SwimSignal's published files, turned into the two files a native app reads (feed/FEED.md has the contract).
//
//   node build-feed.cjs <folder of published data files> <folder to write>
//
// It decides nothing. A level, an official notice and every sentence about them come from the site's own rules
// (levels.js, eatoday.js, preview/model.js), so the app cannot say something the website does not. What is added here is
// the shape: one kind on every figure (official, measured, reported, estimate, forecast), one time, one source.
'use strict';
process.env.TZ = 'Europe/London';
const fs = require('fs'), path = require('path');
const SITE = path.join(__dirname, '../../../src/dipcast/site');
const SCHEMA = 'swimsignal.app-feed', VERSION = '0.1.0';

function load(nowMs) {
  const Real = globalThis.Date;                       // the site's rules read the clock for "today": it stands at the feed's time
  globalThis.Date = class extends Real { constructor(...a) { super(...(a.length ? a : [nowMs])); } static now() { return nowMs; } };
  Object.assign(globalThis, require(path.join(SITE, 'levels.js')), require(path.join(SITE, 'eatoday.js')));
  return { P: require(path.join(SITE, 'preview/model.js')), H: require(path.join(SITE, 'preview/howtoday.js')), R: require(path.join(SITE, 'reliability.js')) };
}
const nil = v => v === null || v === undefined || Number.isNaN(v);
const strip = h => String(h || '').replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').trim();
const clean = o => Object.fromEntries(Object.entries(o).filter(([, v]) => !nil(v) && v !== '' && !(Array.isArray(v) && !v.length)));
const hhmm = t => new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
const weekday = d => new Date(`${d}T12:00:00Z`).toLocaleDateString('en-GB', { weekday: 'long' });
const toMidnight = t => 24 - +new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit' }).slice(0, 2);   // hours left today, this one counted
const mph = k => Math.round(k * 0.621371);   // stored in km/h, said in mph, as on the site
const LEVELS = { low: 1, moderate: 2, high: 3, 'very high': 4 };

// "River Wharfe, Burnsall" is titled "Burnsall", on "River Wharfe". A name with no comma keeps the whole of it.
function titles(s) {
  const parts = s.name.split(', ');
  if (parts.length > 1 && /^(River|Loch|Windermere|Ullswater|Coniston|Rutland|Derwent ?water|Cotswold)/i.test(parts[0])) return { title: parts[1][0].toUpperCase() + parts[1].slice(1), sub: parts[0], full: s.name };
  return { title: s.name, sub: s.river && !s.name.includes(s.river) ? s.river : s.area, full: s.name };
}

// The gauge's last seven days, one reading an hour, in millimetres. A missing hour stays missing.
function gauge(s, folder, nowMs) {
  const r = s.river_state; if (!r || nil(r.level_m)) return null;
  const f = r.history && path.join(folder, r.history);
  const out = clean({ station: r.station, river: r.river, km: r.distance_km, m: r.level_m, at: r.observed_at, stale: !!r.stale, typical: nil(r.typical_low_m) ? null : [r.typical_low_m, r.typical_high_m],
    band: r.label, water: s.kind === 'lake' ? 'lake' : 'river', kind: 'measured',
    ahead: (r.ahead || []).filter(x => !nil(x.level_m)).map(x => ({ day: x.day, m: x.level_m, kind: 'forecast' })) });
  if (f && fs.existsSync(f)) {
    const h = JSON.parse(fs.readFileSync(f)), k = Math.round(60 / h.step_min), mm = [];
    for (let i = h.mm.length - 1; i >= 0; i -= k) mm.unshift(h.mm[i] ?? null);
    out.series = { end: new Date(Date.parse(h.t0) + (h.mm.length - 1) * h.step_min * 6e4).toISOString(), step_h: 1, mm };
    const day = mm[mm.length - 25], now = mm[mm.length - 1];
    if (!nil(day) && !nil(now)) out.change_24h_mm = now - day;
  }
  return out;
}

// A short briefing made by rules. Every sentence carries the claim it rests on: what kind it is, its figures, when and
// whose. No cause, no arrival time and no judgement of the water is ever written (Galileo contract v1.1, S11 to S17).
function briefing(s, a, g, compare, detail, hourly, nowMs) {
  const out = [], say = (id, text, relation, evidence, values) => out.push({ id, text, relation, evidence, values });
  if (g && !g.stale) {
    const c = g.change_24h_mm, name = g.water === 'lake' ? 'The lake' : 'The river';
    const move = nil(c) ? '' : Math.abs(c) < 20 ? ', within 2 cm of the same time yesterday' : `, ${Math.abs(Math.round(c / 10))} cm ${c > 0 ? 'higher' : 'lower'} than at the same time yesterday`;
    const L = compare.find(x => x.key === 'level');
    say('level', `${name} is at ${g.m.toFixed(2)} m on the ${g.station} gauge${move}.`, 'measured', { source: 'River level gauge', at: g.at, what: `${g.station}${g.km ? `, ${g.km} km from here` : ''}` }, clean({ m: g.m, change_24h_mm: c }));
    if (L) say('level-past', L.said.replace(/^(Within|Lower|Higher)/, m => `That is ${m.toLowerCase()}`), 'calculated', { source: 'The same gauge\'s past daily levels', at: g.at, what: `${L.years.length} years` }, { low_m: L.lo, high_m: L.hi });
  }
  const n = s.now || {};
  if (n.monitored_upstream) say('spills', n.discharging_upstream ? `${n.discharging_upstream} of the ${n.monitored_upstream} overflows upstream with a current feed ${n.discharging_upstream === 1 ? 'is' : 'are'} reported discharging.`
    : `${n.monitored_upstream === 1 ? 'The overflow upstream with a current feed is not' : `None of the ${n.monitored_upstream} overflows upstream with a current feed is`} reported discharging.`, 'reported',
  { source: 'Water companies\' live overflow feeds', at: ((n.quiet_by_feed || [])[0] || {}).updated_at || (detail.contributors || []).map(c => c.feed_updated_at).filter(Boolean).sort().pop() || null, what: (s.upstream_summary || {}).companies?.join(', ') }, { discharging: n.discharging_upstream, reporting: n.monitored_upstream });
  const rain = ((detail.rain_timeline || {}).days || []).filter(d => !nil(d.ahead));
  if (rain.length) {
    const top = rain.reduce((m, d) => (d.ahead > m.ahead ? d : m)), sum = rain.reduce((t, d) => t + d.ahead, 0);
    say('rain', sum < 1 ? 'Almost no rain is forecast here over the next five days.' : `${top.date === rain[0].date ? 'The rest of today' : weekday(top.date)} has the most rain in the forecast, about ${Math.round(top.ahead)} mm.`, 'forecast',
      { source: 'Met Office forecast, from Open-Meteo', at: detail.rain_timeline.fetched_at, what: 'At this place' }, { mm: top.ahead, five_days_mm: +sum.toFixed(1) });
  }
  if (hourly) {
    const t0 = Date.parse(hourly.start), from = Math.max(0, Math.floor((nowMs - t0) / 36e5)), G = hourly.hourly.gust.slice(from, from + toMidnight(nowMs) + 24), max = Math.max(...G.filter(v => !nil(v)));
    if (max >= 45) { const at = t0 + (from + G.indexOf(max)) * 36e5; say('gust', `Gusts reach ${mph(max)} mph ${new Date(at).toDateString() === new Date(nowMs).toDateString() ? 'today' : 'tomorrow'} at ${hhmm(at)}.`, 'forecast', { source: 'Met Office 2 km forecast, from Open-Meteo', at: hourly.runs.near, what: 'Strongest gust to the end of tomorrow' }, { kmh: max }); }
  }
  if (!g || g.stale) say('gap-level', s.kind === 'lake' ? 'No gauge measures this lake\'s level for SwimSignal.' : 'There is no current river level here.', 'unknown', { source: 'River level gauges', at: null, what: g ? 'Last reading too old' : 'None matched' }, {});
  return out;
}

function place(s, data, ctx) {
  const { P, H, R, folder, nowMs, hero, record, since } = ctx, days = P.dates(data);
  const file = (d, i = s.id) => { const f = path.join(folder, d, `${i}.json`); return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f)) : null; };
  const detail = file('spot') || {}, hourly = file('hourly'), past = file('past');
  const tabs = P.dayTabs(s, data), o = P.official(s), g = gauge(s, folder, nowMs), compare = H.htRows ? H.htRows(detail.how_today, nowMs) : [];
  const answers = days.map(d => P.answer(s, d, data, nowMs)), today = answers[0];
  const wt = s.water_temp && nowMs - Date.parse(s.water_temp.observed_at) < 864e5 ? { c: s.water_temp.temp_c, kind: 'measured', at: s.water_temp.observed_at, where: s.water_temp.where }
    : s.water_temp_est ? { c: s.water_temp_est.temp_c, kind: 'estimate', at: s.water_temp_est.date, within: s.water_temp_est.within_c } : null;
  const w = ((s.weather || {}).days || []);
  const head = clean({ id: s.id, ...titles(s), area: s.area, water_kind: s.kind, lat: s.lat, lon: s.lon, designated: s.source === 'designated', scottish_trial: s.trial === 'scotland',
    every_day: today.everyDay ? strip(today.head) : null,
    days: tabs.map(t => ({ date: t.date, level: LEVELS[t.level] ? t.level : null })),
    official: o ? { restricts: o.restricts, brief: o.brief } : null, water: wt, air: w[0] ? w[0].tmax : null, wind: w[0] ? w[0].wind_kmh : null,
    river: g && !g.stale ? clean({ m: g.m, change_24h_mm: g.change_24h_mm, band: g.band }) : null, discharging: (s.now || {}).discharging_upstream ?? null, photo: hero[s.id] ? s.id : null });
  if (!days.length) return { head };
  const up = (detail.contributors || []).map(c => ({ name: c.site_name, company: c.company, km: c.distance_km, status: P.statusSaid(c, nowMs), mark: P.markOf(c, nowMs), last_end: c.latest_event_end || null, feed_at: c.feed_updated_at || null, lat: +c.lat.toFixed(4), lon: +c.lon.toFixed(4), days: c.p_spill_days }))
    .sort((a, b) => (a.mark === 'spilling' ? 0 : 1) - (b.mark === 'spilling' ? 0 : 1) || a.km - b.km);
  const y = since[s.id], rel = record && record.spots[s.id] && R.reliabilityWanted(s) ? R.reliabilityWords(s, record) : null;
  const full = clean({
    schema: SCHEMA, version: VERSION, id: s.id, issued_at: data.generated_at, head,
    official: o ? { restricts: o.restricts, title: o.title, first: o.first, items: o.items } : null,
    days: answers.map((a, i) => clean({ date: a.date, level: LEVELS[a.level] ? a.level : null, head: strip(a.head), why: a.why.map(strip), act: strip(a.act), clears: strip(a.clears), notes: a.notes.map(strip), shore: strip(a.shore),
      conditions: a.conditions.map(c => ({ k: c.k, v: strip(c.v), note: strip(c.note) })),
      weather: w.find(x => x.date === a.date) ? (({ tmax, wind_kmh, gust_kmh, sunrise, sunset, uv }) => ({ tmax, wind_kmh, gust_kmh, sunrise, sunset, uv }))(w.find(x => x.date === a.date)) : null,
      rain_mm: (((detail.rain_timeline || {}).days || []).find(x => x.date === a.date) || {}).ahead ?? null,
      water: i === 0 ? wt : (() => { const d = ((s.water_temp_days || {}).days || []).find(x => x.date === a.date); return d ? { c: d.temp_c, kind: 'estimate', within: s.water_temp_days.give_or_take_c } : null; })() })),
    cold: today.cold, gauge: g,
    rain: detail.rain_timeline ? { fetched_at: detail.rain_timeline.fetched_at, days: detail.rain_timeline.days.map(d => clean({ date: d.date, fallen: d.fallen, ahead: d.ahead })) } : null,
    hourly: hourly ? { start: hourly.start, made_at: hourly.made_at, near: hourly.runs.near, coarse_from: hourly.coarse_from, light: hourly.light.map(l => ({ date: l.date, sunrise: l.sunrise, sunset: l.sunset, first: l.first, last: l.last })), ...hourly.hourly } : null,
    compare: compare.map(x => ({ key: x.key, name: x.name, fig: x.fig, head: x.head, said: x.said, v: x.v, lo: x.lo, hi: x.hi, years: x.years, unit: x.unit })),
    temp_history: past && past.temp ? { gauge: past.temp.gauge, visits: !!past.temp.visits, months: past.temp.months } : null,
    upstream: up, upstream_total: (s.upstream_summary || {}).overflows,
    seasonal: detail.seasonal ? { years: detail.seasonal.years, days: detail.seasonal.days, spill: detail.seasonal.spill } : null,
    briefing: briefing(s, today, g, compare, detail, hourly, nowMs),
    yesterday: y && y.today && y.today.was_in ? { level_was: y.today.was, level_now: y.today.now } : null,
    reliability: rel, satview: today.satview && today.satview.img ? { img: today.satview.img, w: today.satview.w, h: today.satview.h, caption: today.satview.caption } : null,
    lab: s.lab_sample ? { taken_at: s.lab_sample.taken_at, ecoli: s.lab_sample.ecoli, kind: 'measured' } : null, rating: s.classification ? { value: s.classification.class, year: s.classification.year } : s.sepa ? { value: s.sepa.rating.value, year: s.sepa.rating.year } : null,
    about: (detail.opening || {}).place || null, facts: ((detail.guide || {}).facts || []).slice(0, 5).map(f => ({ topic: f.topic, text: f.text, source: f.source_name, url: f.source })), access: s.access ? s.access.text : null,
    photo: hero[s.id] ? (({ credit, taken, caption, title, source, licence_name }) => ({ credit, taken, caption, title, source, licence: licence_name }))(hero[s.id]) : null,
  });
  return { head, full };
}

function build(folder, nowMs) {
  const read = f => { const p = path.join(folder, f); return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p)) : null; };
  const data = read('spots-lite.json'), now = nowMs || Date.parse(data.generated_at) + 5 * 6e4, mods = load(now);
  mods.P.prepare(data, now);
  const ctx = { ...mods, folder, nowMs: now, hero: read('hero.json') || {}, record: read('spot_record.json'), since: (read('since-yesterday.json') || { spots: {} }).spots };
  const places = data.spots.map(s => place(s, data, ctx));
  const index = { schema: SCHEMA, version: VERSION, issued_at: data.generated_at, read_at: new Date(now).toISOString(), dates: mods.P.dates(data), credits: data.credits.attribution, places: places.map(({ head, full: f }) => clean({ ...head, rating: f && f.rating, guide: !!(f && f.about) || null, measured_temps: !!(f && f.temp_history) || null, was: f && f.yesterday && f.yesterday.level_was !== f.yesterday.level_now ? f.yesterday.level_was : null })) };
  return { index, places: places.filter(p => p.full).map(p => p.full) };
}

// Every place's hours in one small file, for the map: wind, gust, direction, rain and air, from one shared start.
function hours(folder, index) {
  const out = { start: null, places: {} };
  for (const p of index.places) {
    const f = path.join(folder, 'hourly', `${p.id}.json`); if (!fs.existsSync(f)) continue;
    const h = JSON.parse(fs.readFileSync(f)); out.start = out.start || h.start; if (h.start !== out.start) continue;
    const n = Math.min(h.hours, 132);
    out.places[p.id] = Object.fromEntries(['wind', 'gust', 'from', 'rain', 'air'].map(k => [k, h.hourly[k].slice(0, n)]));
  }
  return out;
}

// Towns, villages and postcode districts, for search and for choosing where to start. It is read only when one is needed.
function find(folder) {
  const t = JSON.parse(fs.readFileSync(path.join(folder, 'places.json'))), c = JSON.parse(fs.readFileSync(path.join(folder, 'postcodes.json')));
  return { credit: t.credit, towns: t.places.map(([n, a, o]) => [n, a, o]), districts: c.districts };
}

module.exports = { build, hours, find, titles, briefing, SCHEMA, VERSION };
if (require.main === module) {
  const [from, to] = process.argv.slice(2);
  const { index, places } = build(from);
  fs.mkdirSync(path.join(to, 'place'), { recursive: true });
  fs.writeFileSync(path.join(to, 'index.json'), JSON.stringify(index));
  fs.writeFileSync(path.join(to, 'hours.json'), JSON.stringify(hours(from, index)));
  fs.writeFileSync(path.join(to, 'find.json'), JSON.stringify(find(from)));
  for (const p of places) fs.writeFileSync(path.join(to, 'place', `${p.id}.json`), JSON.stringify(p));
  console.log(`${index.places.length} places, ${places.length} files, issued ${index.issued_at}`);
}
