// node --test tests/field_guide_models.test.mjs   The sums, and every figure the pages say in words.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import vm from 'node:vm';
const ctx = { module: { exports: {} } }; vm.runInNewContext(readFileSync(new URL('../guides/field-guide/models.js', import.meta.url), 'utf8'), ctx); const M = ctx.module.exports;
const near = (a, b, tol, m) => assert.ok(Math.abs(a - b) <= tol, `${m || ''} ${a} is not within ${tol} of ${b}`);
const WET = ['dry', 'damp', 'soaked'], LAND = ['hills', 'chalk', 'town'];

test('river: water in is water out, and never more runs off than fell', () => {
  for (const land of LAND) for (const wet of WET) for (const rain of [0, 5, 25, 50]) { const r = M.river({ rain, wet, land }), base = r.steps[0].flow;
    assert.ok(r.ran <= rain); const out = r.steps.reduce((a, s) => a + (s.flow - base) / 13.9 * M.RIVER_STEP, 0); assert.ok(out <= r.ran + 1e-6); if (land !== 'chalk') near(out, r.ran, Math.max(.01, r.ran * .03), `${land} ${wet} ${rain}`); }
});
test('river: more rain, or wetter ground, never gives a lower peak', () => {
  for (const land of LAND) for (const wet of WET) { let p = -1; for (let rain = 0; rain <= 50; rain++) { const d = M.river({ rain, wet, land }).peak.flow; assert.ok(d >= p); p = d; } }
  for (const land of LAND) for (let rain = 1; rain <= 50; rain++) { const [a, b, c] = WET.map(wet => M.river({ rain, wet, land }).peak.flow); assert.ok(a < b && b < c); }
});
test('river: no rain leaves it still', () => { const r = M.river({ rain: 0, wet: 'damp', land: 'hills' }); assert.ok(r.steps.every(s => s.depth === r.start)); });
test('river page: 25 mm on soaked ground does about what 45 mm does on dry', () => near(M.river({ rain: 25, wet: 'soaked', land: 'hills' }).peak.flow, M.river({ rain: 45, wet: 'dry', land: 'hills' }).peak.flow, 2));
test('river page: it peaks after the rain and falls more slowly than it rose', () => { for (const wet of WET) { const r = M.river({ rain: 25, wet, land: 'hills' }), half = (r.start + r.peak.depth) / 2, over = r.steps.filter(s => s.depth > half); assert.ok(r.peak.t > M.RAIN_HOURS); assert.ok(over.at(-1).t - r.peak.t > r.peak.t - over[0].t); } });

const T = { rate: 5, hours: 4, share: 1, tank: 0 };
test('sewer: every litre goes to the works, the tank or the river', () => {
  for (const rate of [0, 2, 5, 12]) for (const tank of [0, 1000, 5000]) { const r = M.sewer({ ...T, rate, tank }), dt = M.SEWER_STEP * 3.6; let into = 0, works = 0, held = 0;
    for (const s of r.steps) { into += s.flow * dt; const over = Math.max(0, s.flow - M.PASS) * dt; works += s.flow * dt - over + Math.max(0, held - s.held); held = s.held; }
    near(into, works + held + r.spilled, into * 1e-6 + 1e-6, `${rate} ${tank}`); }
});
test('sewer: more rain spills more; a tank, or fewer roofs, spills less; a dry day spills nothing', () => {
  let p = -1; for (let rate = 0; rate <= 12; rate += .5) { const v = M.sewer({ ...T, rate }).spilled; assert.ok(v >= p); p = v; }
  const v = o => M.sewer({ ...T, ...o }).spilled; assert.ok(v({}) > v({ tank: 1000 }) && v({ tank: 1000 }) > v({ tank: 5000 })); assert.ok(v({}) > v({ share: .5 })); assert.equal(v({ share: 0, rate: 12 }), 0); assert.equal(v({ rate: 0 }), 0);
});
test('sewer page: the figures in its words', () => {
  const r = M.sewer(T), steady = r.steps.find(s => s.t > 3.5); near(steady.rain / M.SEWAGE, 18, .5, 'times as much rain'); near(M.SEWAGE * 86400 / 10000, 216, .01); near(r.sewage, .056, .003); near(M.PASS, 25 + 157.4, .1);
  const spill = r.steps.filter(s => s.spill > 0); assert.ok(spill[0].sewage > spill[Math.floor(spill.length / 2)].sewage, 'the first is the strongest'); assert.ok(r.last > T.hours, 'it goes on after the rain');
  const [lo, hi] = M.ecoli(.05, 100); near(lo, 500, 6); near(hi, 10000, 110); const [a, b] = M.ecoli(.05, 0); near(a, 5e4, 1); near(b, 1e6, 1);
});

test('lake: colder with depth in every month and wind, and never below 4', () => { for (let month = 0; month < 12; month++) for (const wind of ['still', 'breeze', 'gale']) { const t = M.lake({ month, wind }); for (let z = 0; z < 40; z += .25) { assert.ok(t(z + .25) <= t(z) + 1e-9, `${month} ${wind} ${z}`); assert.ok(t(z) >= 4); } } });
test('lake: a breeze gives the measured surface, and a gale makes no heat and loses none', () => {
  const heat = t => { let s = 0; for (let i = 0; i < 4000; i++) s += t((i + .5) / 100) / 100; return s; };
  for (let month = 0; month < 12; month++) { const b = M.lake({ month, wind: 'breeze' }), g = M.lake({ month, wind: 'gale' }); near(b(0), M.TOP[month], 1e-9); near(heat(b), heat(g), .1, `month ${month}`); assert.ok(g(0) <= b(0)); }
});
test('lake page: 1,000 litres at 20 degrees weigh about 1.8 kg less than at 4', () => { near(M.density(4) - M.density(20), 1.77, .03); near(M.density(4), 999.975, .001); near(M.density(20), 998.207, .002); });
