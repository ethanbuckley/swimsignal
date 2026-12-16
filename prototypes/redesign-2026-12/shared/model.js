/* SwimSignal redesign prototypes: the shared words and rules.
 *
 * Every sentence a swimmer reads about a level comes from here, and the wording is the live site's own
 * (src/dipcast/site/levels.js), so the three directions differ in how they look, never in what they claim.
 * Rules kept from docs/DESIGN.md:
 *  - a level always carries the word "risk"; nothing is called safe or clean;
 *  - "No monitored overflow found upstream" is teal and never counted as low;
 *  - no forecast is grey and never reads as favourable;
 *  - the E. coli estimate is not given from October to April (validated May to September only);
 *  - a level is never colour alone: its word is always beside the mark.
 * Prototype only: not part of the site build.
 */
(function () {
  const D = window.SS_DATA;
  const ORDER = { low: 0, moderate: 1, high: 2, 'very high': 3 };
  const LEVELS = ['low', 'moderate', 'high', 'very high'];
  const NO_OVERFLOWS = 'no overflows';

  // levels.js, ACTION and friends
  const ACTION = {
    low: 'Usual care: cover cuts, try not to swallow water and wash your hands before eating.',
    moderate: 'Take more care: young children, older people and anyone with a weakened immune system may want a lower day or spot.',
    high: 'Better to choose a lower day or spot. If you do swim, try not to swallow any water.',
  };
  const veryHighAction = when => `Avoid swimming here${when ? ' ' + when : ''}: choose a lower day or spot.`;
  const POOR_ACTION = 'Choose a spot with a better rating if you can.';
  const ALGAE_ACTION = 'Stay out of any scum or bloom, and keep children and dogs away: toxic algae look like harmless ones.';
  const PLAIN_ACTION = 'After heavy rain, wait a couple of days before swimming if you can.';
  const OTHER_RISKS = 'Other risks apply: algae, wildlife, runoff and bathers. Check the signs at the water.';
  const FOUND_NONE = 'No monitored overflow found upstream';
  const NO_FORECAST = 'No forecast in this update';
  const CAVEAT = 'A forecast, not a water test: check the signs at the water before you swim.';
  const ECOLI_OFF = 'Out of season. The E. coli estimate is tested only for May to September, when the Environment Agency takes samples. From October to April it is experimental, so it is not given here and does not set the level.';
  const LIVE_NONE = 'Live sewage spill status unavailable';
  const WEIGHT_SAID = 'Weight: a modelled relative contribution weight, from 0 to 1 and shown as a percentage, for how much a spill there counts here. It is neither a measured bacterial concentration nor a calibrated chance of contamination.';

  // Colours are a direction's choice; these are only the semantic keys.
  const KEY = l => ORDER[l] !== undefined ? l.replace(' ', '-') : l === NO_OVERFLOWS ? 'none-upstream' : 'unknown';

  const TZ = 'Europe/London';
  const fmt = (o) => new Intl.DateTimeFormat('en-GB', Object.assign({ timeZone: TZ }, o));
  const F = {
    wd: fmt({ weekday: 'long' }), wds: fmt({ weekday: 'short' }), dm: fmt({ day: 'numeric', month: 'long' }),
    dms: fmt({ day: 'numeric', month: 'short' }), hm: fmt({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }),
    d: fmt({ day: 'numeric' }),
  };
  // The prototypes are fixed at the issue they were made from, so "now" is just after the issue, as a reader
  // opening the page that evening would see it. Each prototype can pass another time to show stale data.
  const ISSUED = new Date(D.issued_at.replace(' ', 'T'));
  let NOW = new Date(ISSUED.getTime() + 55 * 60 * 1000);
  const setNow = d => { NOW = d; };
  // ?stale shows the page as a reader would see it 31 hours after the issue, when the build has not run since;
  // ?stale=N shows it N hours after.
  { const m = location.search.match(/[?&]stale(?:=(\d+(?:\.\d+)?))?(?:&|$)/);
    if (m) NOW = new Date(ISSUED.getTime() + (m[1] ? +m[1] : 31) * 3600 * 1000); }
  // The gauge readings were fetched after the issue. Drop any reading later than "now" (readings are UTC),
  // so a page never shows a river level from after the moment it claims to be.
  if (window.SS_LEVELS) for (const g of Object.values(window.SS_LEVELS)) {
    if (g && g.readings) g.readings = g.readings.filter(r => new Date(r[0] + 'Z') <= NOW);
  }
  const iso = d => d.toISOString().slice(0, 10);
  const dateOf = s => new Date(s + 'T12:00:00Z');
  const TODAY = iso(ISSUED);
  // The reader's own date. Day words ("today", "tomorrow") count from it, not from the issue, so an old forecast
  // never calls a past day "today".
  const REAL_TODAY = iso(NOW);
  // Live overflow status is too old to use after six hours (DESIGN.md: a feed not updated within six hours).
  const LIVE_AT = new Date(String(D.overflows_at || D.issued_at).replace(' ', 'T').replace(/(\.\d+)?\+00:00$/, 'Z').replace(/([^Z])$/, '$1Z'));
  const liveAgeHours = () => (NOW - LIVE_AT) / 36e5;
  const liveFresh = () => liveAgeHours() <= 6;

  function dayWord(s, cap) {
    const t = Math.round((dateOf(s) - dateOf(REAL_TODAY)) / 864e5);
    const w = t === 0 ? 'today' : t === 1 ? 'tomorrow' : t === -1 ? 'yesterday' : 'on ' + F.wd.format(dateOf(s));
    return cap ? w[0].toUpperCase() + w.slice(1) : w;
  }
  function dayShort(s) {
    const t = Math.round((dateOf(s) - dateOf(REAL_TODAY)) / 864e5);
    return t === 0 ? 'Today' : F.wds.format(dateOf(s));
  }
  function ago(when, now = NOW) {
    const m = Math.round((now - when) / 60000);
    if (m < 1) return 'just now';
    if (m < 60) return `${m} min ago`;
    const h = Math.round(m / 60);
    if (h < 48) return `${h} h ago`;
    return `${Math.round(h / 24)} days ago`;
  }
  const clock = d => F.hm.format(d);
  const issuedLine = (now = NOW) => `Issued ${clock(ISSUED)}, ${ago(ISSUED, now)}`;
  // Data older than six hours is stale: say so in words, never quietly.
  const staleHours = (now = NOW) => (now - ISSUED) / 36e5;
  const isStale = (now = NOW) => staleHours(now) > 6;

  const places = D.places;
  const byId = Object.fromEntries(places.map(p => [p.id, p]));

  // The level a swimmer reads for a place, with its kind: a forecast level, the plain teal answer, or nothing.
  function level(p, dayIndex = null) {
    if (!p) return null;
    if (dayIndex === null) {
      if (p.level === undefined || p.level === null) return null;
      return p.level;
    }
    if (p.level === NO_OVERFLOWS) return NO_OVERFLOWS;
    const d = (p.days || [])[dayIndex];
    return d ? d.level : null;
  }
  const isForecast = l => ORDER[l] !== undefined;
  const levelWord = l => isForecast(l) ? (l[0].toUpperCase() + l.slice(1) + ' risk') : l === NO_OVERFLOWS ? FOUND_NONE : NO_FORECAST;
  const levelShort = l => isForecast(l) ? (l[0].toUpperCase() + l.slice(1)) : l === NO_OVERFLOWS ? 'Nothing upstream monitored' : 'No forecast';

  function why(p, dayIndex = 0) {
    const d = (p.days || [])[dayIndex];
    return d && d.by ? d.by : null;
  }
  // The headline as the site writes it: "Very high risk from sewage spills" where spills set it.
  function headline(p, dayIndex = 0) {
    const l = level(p, dayIndex);
    if (!isForecast(l)) return levelWord(l);
    const by = why(p, dayIndex);
    if (/sewage spills/.test(by || '')) return `${levelWord(l)} from sewage spills`;
    if (by === 'rated poor') return `${levelWord(l)}: rated poor`;
    return levelWord(l);
  }
  function action(p, dayIndex = 0) {
    if (p.official && p.official.restricts) return 'Follow the Environment Agency\'s advice against bathing here.';
    const l = level(p, dayIndex);
    if (!isForecast(l)) return PLAIN_ACTION;
    if (why(p, dayIndex) === 'rated poor') return POOR_ACTION;
    if (l === 'very high') return veryHighAction(dayWord(p.days[dayIndex].date));
    return ACTION[l];
  }
  // How much of the live picture is known. Ethan, 16 Dec 2026: when no monitor reports, the status is unknown, never
  // "none discharging"; with some monitors missing, say how many reported and how many did not.
  function liveCover(p) {
    const n = p && p.now;
    if (!n || !n.upstream) return null;
    const up = n.upstream;
    if (n.reporting == null || n.discharging == null) return { k: 'unknown', up, rep: 0, dis: 0, quiet: up };
    if (n.reporting <= 0) return { k: 'zero', up, rep: 0, dis: 0, quiet: up };
    const rep = Math.min(n.reporting, up);
    return { k: rep < up ? 'partial' : 'full', up, rep, dis: n.discharging || 0, quiet: up - rep };
  }
  const isAre = k => k === 1 ? 'is' : 'are';
  // Short form, for a table cell or a list row.
  function liveShort(c) {
    if (c.k === 'unknown') return 'Live status not available';
    if (c.k === 'zero') return `No monitors reporting (${c.up} upstream)`;
    const miss = c.quiet ? `; ${c.quiet} ${isAre(c.quiet)} not reporting` : '';
    if (c.dis) return c.k === 'full' ? `${c.dis} of ${c.up} discharging (all monitors reporting)`
      : `${c.dis} discharging; ${c.rep} of ${c.up} monitors reporting, ${c.quiet} not`;
    if (c.k === 'full') return c.up === 1 ? 'No discharge reported by its one monitor' : `No discharge reported by all ${c.up} monitors`;
    return `No discharge reported by the ${c.rep} of ${c.up} monitors reporting${miss}`;
  }
  // Live status before the level (DESIGN.md, 30 October 2026)
  function liveLine(p) {
    const c = liveCover(p);
    if (!c) return null;
    if (c.k === 'unknown') return `${LIVE_NONE}: the level below is modelled from rain and past spills.`;
    if (c.k === 'zero') return `No monitors reporting: none of the ${c.up} overflow${c.up === 1 ? '' : 's'} upstream sent a reading at the last poll, so any could be spilling unseen. The level below is modelled from rain and past spills.`;
    const unseen = c.quiet ? ` ${c.quiet} ${isAre(c.quiet)} not reporting, so ${c.quiet === 1 ? 'that overflow' : 'those overflows'} could be spilling unseen.` : '';
    if (c.dis) return `${c.dis} of the ${c.rep} monitor${c.rep === 1 ? '' : 's'} reporting upstream showed a discharge at the last poll.${unseen}`;
    return (c.k === 'full' ? `No discharge reported by ${c.up === 1 ? 'the one monitor' : `all ${c.up} monitors`} upstream at the last poll.`
      : `No discharge reported by the ${c.rep} of ${c.up} monitors reporting upstream at the last poll.`) + unseen;
  }
  function clearsLine(p) {
    const c = p.now && p.now.clears;
    if (!c) return null;
    const d = new Date(c);
    return `Spill water expected to have passed by ${F.wd.format(d)} ${clock(d)}`;
  }
  const ratingWord = p => p.rating ? p.rating.replace(/^(\w)/, m => m.toUpperCase()).replace(' 2026', ' (2026 rating)') : null;
  const kindWord = p => p.kind === 'lake' ? 'Lake' : p.kind === 'river' ? 'River' : 'Beach';
  const sourceWord = p => p.source === 'designated' ? 'Designated bathing water' : p.source === 'sepa' ? 'SEPA bathing water' : p.source === 'openstreetmap' ? 'Swim spot mapped on OpenStreetMap' : 'Swim spot';
  const waterTemp = (p, i = 0) => (p.wt && p.wt[i]) ? p.wt[i].c : null;
  const inSeason = (s = TODAY) => { const m = +s.slice(5, 7); return m >= 5 && m <= 9; };

  // Rank for lists: the swimmer's order, lowest risk first; no forecast and nothing-upstream sit apart.
  const rankOf = (p, i = 0) => { const l = level(p, i); return isForecast(l) ? ORDER[l] : l === NO_OVERFLOWS ? 0.5 : 9; };

  function distanceKm(a, b) {
    const R = 6371, r = Math.PI / 180;
    const dLat = (b.lat - a.lat) * r, dLon = (b.lon - a.lon) * r;
    const x = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(x));
  }
  const miles = km => km < 1.6 ? 'under a mile' : `${(km / 1.609).toFixed(km < 16 ? 1 : 0)} miles`;

  // Overflow names as the site words them (levels.js plainName, simplified): "Grassington sewage works overflow"
  const CODES = /\b(STW|WWTW|WTW|WRC|WRW|SPS|SPST|TPS|PS|SP|CSO|CSOEO|SSO|EO|SO|OV|STORM|OVERFLOW|PRELIMINARY|TREATMENT|NO\s*\d+|\d+XDWF)\b/gi;
  function plainName(n) {
    if (!n) return 'Unnamed overflow';
    const all = n.toUpperCase();
    const kind = /STW|WWTW|WTW|WRC|WRW|TREATMENT/.test(all) ? 'sewage works overflow' : /SPS|\bPS\b|PUMP/.test(all) ? 'pumping station overflow' : 'storm overflow';
    const first = n.split('/')[0].replace(/[-_]/g, ' ').replace(CODES, ' ').replace(/\(.*?\)/g, ' ').replace(/\s+/g, ' ').trim();
    const place = first.toLowerCase().replace(/\b\w/g, m => m.toUpperCase());
    return place ? `${place} ${kind}` : kind[0].toUpperCase() + kind.slice(1);
  }
  // The day's counts on the home page: "58 of the 142 places are at low risk today."
  function counts(dayIndex = 0) {
    const c = { low: 0, moderate: 0, high: 0, 'very high': 0, none: 0, unknown: 0 };
    for (const p of places) {
      const l = level(p, dayIndex);
      if (isForecast(l)) c[l]++; else if (l === NO_OVERFLOWS) c.none++; else c.unknown++;
    }
    return c;
  }
  const dates = (places.find(p => p.days && p.days.length === 5) || {}).days.map(d => d.date);
  // The first forecast day that is not already over: 0 for a fresh forecast, later for an old one.
  const firstDay = Math.max(0, dates.findIndex(d => d >= REAL_TODAY));
  const discharging = D.overflows.filter(o => o[2] === 1).length;
  const noReading = D.overflows.filter(o => o[2] === 3).length;

  // Saved places and "since you last looked", kept on the device only (as the live site does).
  const SAVE_KEY = 'ss-proto-saved', SEEN_KEY = 'ss-proto-seen';
  const DEFAULT_SAVED = ['wharfe-burnsall', 'bw-ukd1203-45625', 'lune-crook-o-lune'];
  function saved() {
    try { const v = JSON.parse(localStorage.getItem(SAVE_KEY)); if (Array.isArray(v)) return v.filter(id => byId[id]); } catch (e) {}
    return [];
  }
  function setSaved(ids) { try { localStorage.setItem(SAVE_KEY, JSON.stringify(ids)); } catch (e) {} }
  function toggleSaved(id) { const s = saved(); const i = s.indexOf(id); if (i < 0) s.push(id); else s.splice(i, 1); setSaved(s); return i < 0; }
  // A returning visitor's last look: the levels the history holds for the day before, so "since you last
  // looked" compares two real issues (14 Dec evening against 15 Dec evening).
  // The level a reader saw on a past day: that day's last issue, today's level as the headline gave it.
  function lastSeen(id) {
    const h = D.history[id];
    if (!h || h.length < 2) return null;
    const prev = h[h.length - 2];
    return { date: prev[0], level: prev[4] ?? prev[1], score: prev[2] };
  }
  function changeSince(id) {
    const p = byId[id], was = lastSeen(id);
    if (!p || !was) return null;
    const now = level(p, 0);
    const ago1 = Math.round((dateOf(REAL_TODAY) - dateOf(was.date)) / 864e5) === 1;
    const since = ago1 ? 'yesterday' : F.wd.format(dateOf(was.date)), when = ago1 ? 'yesterday' : 'on ' + since;
    if (was.level === now) return { same: true, text: `No change since ${since}: still ${levelWord(now).toLowerCase().replace('no monitored', 'no monitored')}`, was: was.level, now };
    if (!isForecast(now) || !isForecast(was.level)) return { same: false, up: null, text: `${levelWord(now)}; ${when} it read ${levelWord(was.level).toLowerCase()}`, was: was.level, now };
    const up = ORDER[now] > ORDER[was.level];
    return { same: false, up, text: `${up ? 'Up' : 'Down'} from ${levelWord(was.level).toLowerCase()} ${when}`, was: was.level, now };
  }
  // The returning-visitor view is shown with three saved places unless the reader saves their own.
  const demoSaved = () => saved().length ? saved() : DEFAULT_SAVED;

  window.SS = {
    D, places, byId, ORDER, LEVELS, NO_OVERFLOWS, KEY, ACTION, OTHER_RISKS, FOUND_NONE, NO_FORECAST, CAVEAT, ECOLI_OFF,
    LIVE_NONE, WEIGHT_SAID, PLAIN_ACTION, ISSUED, TODAY, REAL_TODAY, LIVE_AT, liveAgeHours, liveFresh, firstDay, get NOW() { return NOW; }, setNow, iso, dateOf, dayWord, dayShort, ago, clock,
    issuedLine, staleHours, isStale, level, isForecast, levelWord, levelShort, headline, action, why, liveCover, liveShort, liveLine, clearsLine,
    ratingWord, kindWord, sourceWord, waterTemp, inSeason, rankOf, distanceKm, miles, plainName, counts, dates,
    discharging, noReading, saved, setSaved, toggleSaved, lastSeen, changeSince, demoSaved, F,
  };
})();
