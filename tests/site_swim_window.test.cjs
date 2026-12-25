// The hours that fit a swimmer's limits (site/preview/swimwindow.js): node --test tests/site_swim_window.test.cjs
const test = require('node:test'), assert = require('node:assert/strict'), path = require('path');
const W = require(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'swimwindow.js'));
const DAY = '2026-12-26', T0 = Date.parse('2026-12-26T00:00:00Z'), NOW = T0 - 6 * 36e5, L = W.DEFAULTS;
const hours = (over = () => ({}), n = 48) => Array.from({ length: n }, (_, i) => ({ t: T0 + i * 36e5, wind: 10, gust: 15, rain: 0, air: 8, waves: null, ...over(i) }));
const place = (over = {}) => ({ advice: 'none', levels: true, staleLevels: false, madeAt: NOW, hours: hours(), days: [{ date: DAY, level: 'low', sunrise: '08:30', sunset: '15:50' }], ...over });
const one = (p, limits = L, now = NOW) => W.find(p, limits, now).days[0];

test('the window is the daylight hours in a row within every limit', () => {
  const d = one(place());
  assert.deepEqual([d.state, d.from, d.to, d.announce], ['window', '09:00', '15:00', true]);
  assert.match(W.why(d), /low risk level, wind to 6 mph, no rain/);
  const windyAfternoon = one(place({ hours: hours(i => (i >= 12 ? { wind: 50 } : {})) }));
  assert.deepEqual([windyAfternoon.from, windyAfternoon.to], ['09:00', '12:00']);
});

test('one fitting hour is not a window, and rain is added up across the hours', () => {
  const d = one(place({ hours: hours(i => (i === 10 ? {} : { wind: 50 })) }));
  assert.equal(d.state, 'none'); assert.match(d.outside[0], /wind to 31 mph/);
  const rainy = one(place({ hours: hours(() => ({ rain: 0.4 })) }));
  assert.equal(rainy.state, 'window'); assert.equal(rainy.figures.rain, 0.8);
  assert.equal(one(place({ hours: hours(() => ({ rain: 0.4 })) }), { ...L, rain: 0 }).state, 'none');
});

test('a raised level, a restriction, unread advice and unchecked warnings', () => {
  assert.equal(one(place({ days: [{ date: DAY, level: 'high', sunrise: '08:30', sunset: '15:50' }] })).state, 'none');
  assert.equal(one(place({ advice: 'restricts' })).state, 'advised');
  const unread = one(place({ advice: 'unread' }));
  assert.deepEqual([unread.state, unread.announce, unread.from], ['cannot', false, '09:00']);
  const beach = one(place({ advice: 'unchecked', levels: false, hours: hours(() => ({ waves: 0.2 })) }));
  assert.deepEqual([beach.state, beach.announce], ['window', false]);
});

test('a missing figure claims nothing either way, unless a limit is broken in every hour anyway', () => {
  const beach = over => place({ advice: 'unchecked', levels: false, hours: hours(over) });
  assert.equal(one(beach(() => ({}))).state, 'cannot');
  assert.deepEqual(one(beach(() => ({}))).missing, ['waves']);
  assert.equal(one(beach(() => ({ wind: 50 }))).state, 'none');
  assert.equal(one(place({ staleLevels: true })).state, 'cannot');
  assert.equal(one(place({ madeAt: NOW - 30 * 36e5 })).state, 'cannot');
  assert.equal(one(place({ hours: [] })).state, 'cannot');
});

test('past hours are dropped, and the best day is the calmest one at the lowest level', () => {
  assert.equal(one(place(), L, T0 + 13.5 * 36e5).from, '13:00');
  const days = ['2026-12-26', '2026-12-27'].map(date => ({ date, level: 'low', sunrise: '08:30', sunset: '15:50' }));
  const p = place({ days, hours: hours(i => (i >= 24 ? { wind: 5 } : {})) });
  assert.equal(W.find(p, L, NOW).best.date, '2026-12-27');
  p.days[1].level = 'moderate';
  assert.equal(W.find(p, L, NOW).best.date, '2026-12-26');
});

test('the files become hours, with waves only as far as the page holds them', () => {
  const doc = { start: '2026-12-26T00:00Z', hours: 4, hourly: { wind: [1, 2, 3, 4], rain: [0, 0, 0, 0] } };
  const h = W.hoursFrom(doc, { start: T0 / 1000, hours: 2, h: [0.1, 0.2] });
  assert.deepEqual(h.map(x => x.waves), [0.1, 0.2, null, null]);
  assert.equal(h[0].gust, null);
});

test('somewhere else: nearest first, within reach, and only days that may be announced', () => {
  const spots = [{ id: 'a', lat: 54.4, lon: -3 }, { id: 'near', lat: 54.42, lon: -3 }, { id: 'unread', lat: 54.41, lon: -3 }, { id: 'far', lat: 55.4, lon: -3 }];
  const list = W.candidates(spots[0], spots);
  assert.deepEqual(list.map(o => o.spot.id), ['unread', 'near']);
  const fit = W.fitting(list.map(o => ({ ...o, place: place({ advice: o.spot.id === 'unread' ? 'unread' : 'none' }) })), L, NOW, DAY);
  assert.deepEqual(fit.map(o => o.spot.id), ['near']);
});

test('once the daylight has gone, today has no fit', () => {
  const d = one(place(), L, T0 + 17 * 36e5);
  assert.deepEqual([d.state, d.outside], ['none', ['no daylight left']]);
});
