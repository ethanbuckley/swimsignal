// choose/places.json: every place on "Choose where to swim" with its figures for the next five days, made only from
// what this build has just written, so it asks no provider for anything and cannot differ from the places' own pages.
//
//   node scripts/choose_map.cjs site/            (writes site/choose/places.json, prints its counts)
//
// The levels are levels.js's, the advice eatoday.js's, and which places are never offered Plan a swim's own rules
// (plan.js, planAdvised and planClosed). Without those two it stops: a map that cannot tell where swimming is advised
// against, or closed, must not be written. scripts/build_site.py (write_choose_map) runs it while DIPCAST_CHOOSE_MAP is on.
const fs = require('fs'), path = require('path');
const SRC = path.join(__dirname, '..', 'src', 'dipcast', 'site');
const FROM = 9, TO = 16, DAYS = 5;   // a day's rain, wind and gusts are read from 9am to 4pm, UK time
const BANDS = ['low', 'normal', 'high', 'very high'], KMH = 1.609344;

const UK = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' });
function ukTime(ms) { const p = Object.fromEntries(UK.formatToParts(ms).map(x => [x.type, x.value])); return { day: `${p.year}-${p.month}-${p.day}`, hour: +p.hour }; }
const addDay = (day, n) => new Date(Date.parse(`${day}T12:00:00Z`) + n * 864e5).toISOString().slice(0, 10);
const round = (v, n) => Math.round(v * 10 ** n) / 10 ** n;
// A Poor rating carries advice against bathing through the bathing season: the longest of the four nations' (15 May to
// 30 September), so a Poor water is not offered on those days. Outside them it is, with its rating said on it.
const POOR_LINE = /^Advice against bathing applies here while the rating is Poor, from /;
const poorAdvice = (rating, day) => !!rating && /poor/i.test(rating[0]) && day.slice(5) >= '05-15' && day.slice(5) <= '09-30';
const https = u => /^https:\/\/[^\s"<>]+$/.test(u || '') ? u : null;

// [rain mm, lowest wind mph, highest wind mph, highest gust mph, highest wave m] a day; null for a figure that is not
// held for every one of the hours, and the whole of it null where a place has none at all. On the day of issue the hours
// already gone are left out, so the figures are for the rest of it.
function sums(hourly, days, wave, made) {
  const first = ukTime(made), hours = day => TO - Math.max(FROM, day === first.day ? first.hour : 0);
  const start = hourly ? Date.parse(hourly.start) : NaN, at = {};
  if (Number.isFinite(start)) for (let i = 0; i < hourly.hours; i++) { const t = ukTime(start + i * 36e5);
    if (t.hour >= FROM && t.hour < TO && !(t.day === first.day && t.hour < first.hour)) (at[t.day] = at[t.day] || []).push(i); }
  const mph = v => Math.round(v / KMH);
  const rows = days.map(day => {
    const read = name => { const list = (hourly && hourly.hourly && hourly.hourly[name]) || [], v = (at[day] || []).map(i => list[i]);
      return v.length && v.length === hours(day) && v.every(x => typeof x === 'number') ? v : null; };
    const rain = read('rain'), wind = read('wind'), gust = read('gust');
    return [rain && round(rain.reduce((a, b) => a + b, 0), 2), wind && mph(Math.min(...wind)), wind && mph(Math.max(...wind)), gust && mph(Math.max(...gust)), wave(day)];
  });
  return rows.some(r => r.some(v => v !== null)) ? rows : null;
}

// The hours behind "swim hours" (choose/hours.json, only while DIPCAST_SWIM_WINDOW is on): for each place and day the
// daylight hours still to come, as [first hour (hours since 1970), wind km/h, gust km/h, rain mm, wave m]. The page
// gives them to preview/swimwindow.js, the one rule for which hours fit a swimmer's limits. Daylight and weather come
// from the place's own hourly file, a beach's waves from the hours on its own page.
const minutes = c => +c.slice(0, 2) * 60 + +c.slice(3, 5);
function wavesOn(site, id) {
  try { const m = /data-co="([^"]*)"/.exec(fs.readFileSync(path.join(site, 'water', id, 'index.html'), 'utf8'));
    const co = JSON.parse(m[1].replace(/&quot;/g, '"').replace(/&amp;/g, '&')); return Array.isArray(co.h) ? co : null; } catch (e) { return null; }
}
function hoursOf(doc, days, co, made) {
  const start = doc && doc.hourly ? Date.parse(doc.start) : NaN; if (!Number.isFinite(start)) return null;
  const H = doc.hourly, light = new Map((doc.light || []).map(x => [x.date, x])), by = {};
  const num = (v, n) => typeof v === 'number' ? round(v, n) : null;
  for (let i = 0; i < doc.hours; i++) {
    const t = start + i * 36e5, u = ukTime(t), sun = light.get(u.day);
    if (!days.includes(u.day) || !sun || !sun.sunrise || !sun.sunset || t + 36e5 <= made) continue;
    if (u.hour * 60 < minutes(sun.sunrise) || u.hour * 60 + 60 > minutes(sun.sunset)) continue;
    const k = co ? Math.round((t / 1000 - co.start) / 3600) : -1, at = name => (H[name] || [])[i];
    const row = by[u.day] || (by[u.day] = [t / 36e5, [], [], [], []]);
    row[1].push(num(at('wind'), 0)); row[2].push(num(at('gust'), 0)); row[3].push(num(at('rain'), 1)); row[4].push(co && k >= 0 && k < co.h.length ? num(co.h[k], 1) : null);
  }
  return Object.keys(by).length ? by : null;
}
function hoursData(site, data) {
  const made = Date.parse(data.made), places = {};
  for (const p of data.places) {
    let doc; try { doc = JSON.parse(fs.readFileSync(path.join(site, p.listed ? `data/hourly/${p.id}.json` : `water/hours/${p.id}.json`), 'utf8')); } catch (e) { continue; }
    const got = hoursOf(doc, data.days, p.kind === 'sea' ? wavesOn(site, p.id) : null, made); if (got) places[p.id] = got;
  }
  return { schema: 'swimsignal-choose-hours/v1', made: data.made, places };
}

function chooseData(site, rules = {}) {
  const L = rules.levels || require(path.join(SRC, 'levels.js')), E = rules.eatoday || require(path.join(SRC, 'eatoday.js')), P = rules.plan || require(path.join(SRC, 'plan.js'));
  for (const f of ['planAdvised', 'planClosed']) if (typeof P[f] !== 'function') throw new Error(`plan.js has no ${f}, so places not to offer cannot be told`);
  const need = f => JSON.parse(fs.readFileSync(path.join(site, f), 'utf8'));
  const may = f => { try { return need(f); } catch (e) { return null; } };
  const lite = need('data/spots-lite.json'), index = need('water/index.json');
  const quick = may('water/quick.json') || { waters: {} }, photos = may('preview/hero-photos.json') || {}, map = may('preview/map.json') || {};
  const made = Date.parse(lite.generated_at); if (!Number.isFinite(made)) throw new Error('data/spots-lite.json has no issue time');
  const today = ukTime(made).day, days = Array.from({ length: DAYS }, (_, i) => addDay(today, i)), waves = index.waves || { days: [], waters: {} };
  L.setToday(today);
  const waveAt = id => day => { const k = waves.days.indexOf(day), w = waves.waters[id]; return k >= 0 && w && typeof w[k] === 'number' ? w[k] : null; };
  const because = (s, d) => (/: (.+)$/.exec(L.dayHeadline(s, d) || '') || [])[1];   // what set the day's level, in the site's words
  const places = [];
  const leaveOut = (p, why) => { const off = Object.fromEntries(days.map(d => [d, why(d) || (poorAdvice(p.rating, d) ? 'advice' : null)]).filter(x => x[1])); if (Object.keys(off).length) p.off = off; };

  for (const s of lite.spots) {
    if (!/^[A-Za-z0-9_-]+$/.test(String(s.id))) continue;
    const p = { id: s.id, name: L.plainName(s.name), kind: s.kind, lat: round(s.lat, 4), lon: round(s.lon, 4), where: s.area || '', url: `spot/${s.id}/`, listed: 1 };
    if (L.daily(s)) { const dated = days.filter(d => (s.days || []).some(x => x.date === d));
      p.levels = Object.fromEntries(dated.map(d => [d, L.dayLevel(s, d)]).filter(x => L.ORDER[x[1]] !== undefined));
      p.why = Object.fromEntries(dated.map(d => [d, because(s, d)]).filter(x => x[1]));
      // Overflows running now raise the level of the reader's own today and of no other day (levels.js). Between midnight
      // and the next build that is a later day than the one this file was made on, so such a day carries its own answer,
      // which the page takes when the day comes (rules.js, turnTo). Without it this page would say less than Map does.
      const turned = {};
      for (const d of dated.slice(1)) { L.setToday(d); const l = L.dayLevel(s, d); if (L.ORDER[l] !== undefined && l !== p.levels[d]) turned[d] = [l, because(s, d) || null]; }
      L.setToday(today); if (Object.keys(turned).length) p.turned = turned; }

    // what must be read first
    const items = E.eaTodayAdvice(s), advised = P.planAdvised(s);
    if (items.length) { const o = items[0]; p.notice = { short: o.local ? o.brief : E.eaTodayBrief(s), title: E.eaTodayTitle(s), line: o.line, by: o.publisher, link: https(o.link), checked: E.eaTodayChecked(o) }; }
    if (s.flood_alerts && s.flood_alerts.length) p.flood = s.flood_alerts.map(a => [a.severity, a.area, https(a.url)]);
    if (s.season && Array.isArray(s.season.says)) p.season = s.season.says.map(x => ({ text: x.text, source: x.source || null }));
    const detail = s.detail_file && !String(s.detail_file).includes('..') ? may(path.join('data', s.detail_file)) : null;
    const named = ((detail && detail.guide && detail.guide.facts) || s.guide && s.guide.facts || []).find(f => f.danger);   // a danger in the water the guide names
    if (named) p.danger = { short: named.danger, text: named.text, source: named.source_name || null, link: https(named.source) };

    const r = s.river_state;
    if (r) { const river = Object.fromEntries((r.ahead || []).map(a => [a.day, a.band]).filter(x => days.includes(x[0]) && BANDS.includes(x[1])));
      if (!r.stale && BANDS.includes(r.label)) river[today] = r.label;
      if (Object.keys(river).length) p.river = river; }
    const t = s.water_temp_est, more = s.water_temp_days || {};
    if (t && t.temp_c != null) p.temp = { off: more.give_or_take_c || t.within_c || null, days: { [t.date]: t.temp_c, ...Object.fromEntries((more.days || []).map(d => [d.date, d.temp_c])) } };
    const c = s.classification; if (c && c.class) p.rating = [c.class[0].toUpperCase() + c.class.slice(1), c.year];
    leaveOut(p, d => advised ? 'advice' : P.planClosed(s, d) ? 'closed' : null);
    const wx = sums(may(`data/hourly/${s.id}.json`), days, () => null, made); if (wx) p.sums = wx;
    places.push(p);
  }

  const have = new Set(places.map(p => p.id));
  for (const [name, id, where, lat, lon, kind] of index.waters) {
    if (!/^[A-Za-z0-9_-]+$/.test(String(id)) || have.has(id) || have.has(`bw-${id}`) || typeof lat !== 'number' || typeof lon !== 'number') continue;
    const p = { id, name, kind, lat: round(lat, 4), lon: round(lon, 4), where: where || '', url: `water/${id}/` }, q = quick.waters[id] || {};
    if (q.r) p.rating = q.r;
    // The advice its own page keeps above its figures, in the page's words. The line that goes with a Poor rating has its
    // own dates (poorAdvice); any other is taken as in force on every day.
    const said = q.a && !POOR_LINE.test(q.a);
    if (q.a) p.official = q.a;
    leaveOut(p, () => said ? 'advice' : null);
    if (q.s) p.near = q.s;                           // [reported spilling, monitors reporting, overflows, when]
    if (q.t) p.temp = { sea: 1, days: q.t };
    const wx = sums(kind === 'sea' ? may(`water/hours/${id}.json`) : null, days, waveAt(id), made); if (wx) p.sums = wx;
    places.push(p);
  }
  // a photo's credit goes with it: [file, held small, who, when, its page, licence, the licence's page]
  for (const p of places) { const h = photos[p.id]; if (h && https(h.source) && h.credit) p.photo = [h.file, h.sm ? 1 : 0, h.credit, String(h.taken || '').slice(0, 4), h.source, h.licence_name || '', https(h.licence)]; }
  return { schema: 'swimsignal-choose/v1', made: lite.generated_at, from: FROM, to: TO, days, picture: map.sat ? map.sat.credit || '' : '', places };
}

if (require.main === module) {
  const site = process.argv[2], d = chooseData(site), n = f => d.places.filter(f).length;
  fs.mkdirSync(path.join(site, 'choose'), { recursive: true });
  let timed = 0;
  if (process.env.DIPCAST_SWIM_WINDOW === '1') { const h = hoursData(site, d); timed = Object.keys(h.places).length;
    if (timed) { fs.writeFileSync(path.join(site, 'choose', 'hours.json'), JSON.stringify(h)); d.hours = 1; } }
  fs.writeFileSync(path.join(site, 'choose', 'places.json'), JSON.stringify(d));
  console.log(JSON.stringify({ places: d.places.length, listed: n(p => p.listed), levels: n(p => p.levels), weather: n(p => p.sums && p.sums.some(r => r[0] !== null)), waves: n(p => p.sums && p.sums.some(r => r[4] !== null)),
    temperature: n(p => p.temp), timed, advised: n(p => p.off && p.off[d.days[0]] === 'advice'), closed: n(p => p.off && p.off[d.days[0]] === 'closed') }));
}
module.exports = { chooseData, hoursData, hoursOf, sums, ukTime, poorAdvice };
