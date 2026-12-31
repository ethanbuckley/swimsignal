// Each spot's level, headline and what to do, for the alerts service (push/): written beside
// spots.json by scripts/build_site.py. The rules are the page's own (src/dipcast/site/levels.js),
// run here in Node, so an alert says what the page says.
//
//   node scripts/alerts.js site/data/spots.json site/data/alerts.json https://example.org/swim/
const fs = require('fs');
const path = require('path');
const L = require(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'levels.js'));
// Reviewed official advice (spots.json `official`, eatoday.js): never a clean "Low risk… Usual care" in an
// alert. The level, its rank and so when an alert is sent are unchanged; while a notice shows, what to do
// (`action`, and each day's) is the notice, so every message that gives the headline gives it too, and
// `official` holds the compact form for whoever reads the file.
const EA = require(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'eatoday.js'));
const officialAction = s => { const b = EA.eaTodayBrief(s);
  return b ? `${EA.eaTodayLead(s)}: ${b}. ${EA.eaTodayFirst(s)}; the level is SwimSignal's sewage forecast only.` : ''; };   // follow only a restricting notice

const [src, out, root] = process.argv.slice(2);
if (!src || !out || !root || !root.endsWith('/')) {
  console.error('usage: node scripts/alerts.js <spots.json> <alerts.json> <site root ending in />');
  process.exit(2);
}
const data = JSON.parse(fs.readFileSync(src, 'utf8'));
L.setToday(data.generated_at.slice(0, 10));
// A build that runs across midnight dates its file the new day but starts the spots worked out before midnight on
// the old one. The pages move those spots to the new day (levels.js, fromDay), so the alerts do too: otherwise a
// spot's level, headline and next days here were yesterday's until the next build.
for (const s of data.spots || []) L.fromDay(s, L.today(), L.today());
const PAGE_ID = /^[A-Za-z0-9_-]+$/;   // the page and build_site.py use the same rule
// The lowest level of the four days after today and the days that have it, for the weekly note
// (push/src/weekly.js), in the page's words: "Saturday, low risk", "tomorrow and Sunday, moderate
// risk", "low risk every day from tomorrow to Monday". Only where the level changes from day to day.
// A water rated poor is at least high every day, which is what its note says.
const dayName = x => L.dayWord(x.date).replace(/^on /, '');
const andList = ws => ws.length < 2 ? ws[0] : `${ws.slice(0, -1).join(', ')} and ${ws.at(-1)}`;
function best(s) {
  if (!L.daily(s)) return null;
  const ahead = s.days.slice(1, 5), days = ahead.map(x => ({ x, l: L.dayLevel(s, x.date) })).filter(d => L.ORDER[d.l] !== undefined);
  if (!days.length) return null;
  const level = days.reduce((low, d) => L.rank(d.l) < L.rank(low) ? d.l : low, days[0].l), at = days.filter(d => d.l === level);
  const words = L.risk(s, at[0].x).by === 'record' ? 'at least high risk every day'
    : at.length === ahead.length && at.length > 1 ? `${level} risk every day from ${dayName(ahead[0])} to ${dayName(ahead.at(-1))}`
    : `${andList(at.map(d => dayName(d.x)))}, ${level} risk`;
  return { date: at[0].x.date, level, words };
}
// The forecast's five days (`dates`), and at each spot whose level changes from day to day each
// day's level, headline and what to do, as a picked day shows them, for alerts about a date
// (push/src/dates.js): "tell me when 14 June enters the forecast, and again if it goes to or from high risk".
// Compact, since the alert service reads this file every 2 minutes on a 10 ms budget: `days` follows
// `dates`, each day [level, headline, action] with the two sentences as places in `words`, or null
// for a day with no level (no rain forecast yet). Elsewhere the level is the spot's own on every
// day, and the alerts use the spot's headline and action.
const addDays = (iso, n) => { const d = new Date(iso + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const dates = [0, 1, 2, 3, 4].map(n => addDays(L.today(), n)), words = [], at = new Map();
const word = w => { if (!at.has(w)) { at.set(w, words.length); words.push(w); } return at.get(w); };
const daysOf = s => dates.map(iso => { const l = L.dayLevel(s, iso);
  return L.ORDER[l] === undefined ? null : [l, word(L.dayHeadline(s, iso)), word(officialAction(s) || L.dayAction(s, iso))]; });
// Days that suit you (push/src/suits.js), only in a build that turned it on (spots.json push.suits, DIPCAST_PUSH_SUITS), so
// the file is unchanged until then: each day's sunrise and sunset (`light`, [sunrise, sunset] in UK time, Open-Meteo's,
// as the page shows them) and, where the page shows one for the days ahead, the water estimate (`water`: {pm, c}, the
// river figures of water_temp_days with their give-or-take, preview/model.js waterTemp). Both follow `dates`; null
// where the day has none. Today's water figure is left out: the alert never names today.
const suitsOn = !!(data.push && data.push.suits === true);
const lightOf = s => { const ds = (s.weather && Array.isArray(s.weather.days)) ? s.weather.days : [];
  const out = dates.map(iso => { const d = ds.find(x => x && x.date === iso);
    return d && /^\d\d:\d\d$/.test(d.sunrise) && /^\d\d:\d\d$/.test(d.sunset) ? [d.sunrise, d.sunset] : null; });
  return out.some(Boolean) ? out : null; };
const waterOf = s => { const w = s.water_temp_days;
  if (s.kind !== 'river' || !w || !Array.isArray(w.days) || typeof w.give_or_take_c !== 'number') return null;
  const c = dates.map((iso, j) => { const d = j > 0 && w.days.find(x => x && x.date === iso); return d && typeof d.temp_c === 'number' ? d.temp_c : null; });
  return c.some(x => x !== null) ? { pm: w.give_or_take_c, c } : null; };
const spots = {};
for (const s of data.spots) {
  const level = L.level(s), b = best(s);
  const clears = L.clearWords(s);   // "It is not known when the water from the spills upstream will have passed here."
  // `official` is an official notice only: a change in it sends a message (push/src/index.js, newAdvice), and local advice,
  // which stands all year, is no news. It still leads `action`, and still stops a "back to low" message.
  const official = EA.eaTodayBrief({ official: s.official }), la = { local_advice: s.local_advice }, local = EA.eaTodayBrief(la) && `${EA.eaTodayLead(la)}: ${EA.eaTodayBrief(la)}`;
  // at_least: rain data is missing for today or tomorrow, so the level may be lower than it would be with it (levels.js).
  spots[s.id] = { name: s.name, rank: L.rank(level), ...(L.atLeast(s) ? { at_least: true } : {}), level, headline: L.headline(s), action: officialAction(s) || L.levelAction(s), ...(clears ? { clears } : {}),
    ...(official ? { official } : {}), ...(local ? { local_advice: local } : {}), ...(EA.eaTodayRestricts(s) ? { official_restricts: true } : {}),
    url: PAGE_ID.test(s.id) ? `${root}spot/${s.id}/` : `${root}?spot=${encodeURIComponent(s.id)}`, ...(b ? { best: b } : {}),
    ...(L.daily(s) ? { days: daysOf(s) } : {}) };
  if (suitsOn && L.daily(s)) { const light = lightOf(s), water = waterOf(s);
    if (light) spots[s.id].light = light;
    if (water) spots[s.id].water = water; }
}
// The data credits travel with every published data file (build_site.data_credits). advice_alerts: the build
// turned on saved-spot alerts for official advice (spots.json push.advice, DIPCAST_PUSH_ADVICE), so the Worker
// sends them only in the same build that changes the Alerts tile and the privacy notice to say so.
fs.writeFileSync(out, JSON.stringify({ generated_at: data.generated_at, ...(data.credits ? { credits: data.credits } : {}),
  // worse_alerts: this build's pages say that a spot going from high to very high within a day is told of once more, so
  // the Worker sends that second alert only while they do.
  worse_alerts: true,
  ...(data.push && data.push.advice === true ? { advice_alerts: true } : {}),
  // clear_alerts: the build turned on "back to low risk" (spots.json push.clears, DIPCAST_PUSH_CLEARS), so the Worker
  // sends one only in the same build that offers it on the page and says it in the privacy notice (push/src/clears.js).
  ...(data.push && data.push.clears === true ? { clear_alerts: true } : {}),
  // suit_alerts: the build turned on days that suit you (spots.json push.suits, DIPCAST_PUSH_SUITS), with the same rule.
  ...(suitsOn ? { suit_alerts: true } : {}),
  // watch_alerts: the build turned on Watch my swims (spots.json push.watch, DIPCAST_PUSH_WATCH), with the same rule.
  ...(data.push && data.push.watch === true ? { watch_alerts: true } : {}), dates, words, spots }));
