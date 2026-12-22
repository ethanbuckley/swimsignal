// What a swimmer does, step by step. Each journey returns nothing when it works and throws with what went wrong.
// They work on the source pages (with the made-up scenarios) and, where they need no fixture, on the live site.
import assert from 'node:assert/strict';
import { settled } from './harness.mjs';

const text = async (page, sel = 'main') => (await page.locator(sel).first().innerText()).replace(/\s+/g, ' ');
const go = async (page, url) => { await page.goto(url, { waitUntil: 'domcontentloaded' }); await settled(page); };
const h1 = page => page.locator('main h1').first().innerText();
// The five days of a place: columns in the Waterline look, a row of cells in the look before it, tabs in the earliest.
const DAYS = '.w-col[data-day], .nx-cell[data-day], .daytabs [data-day]';
const MARKED = '.w-col[aria-current], .nx-cell[aria-current], .daytabs [aria-current], .daytabs [aria-pressed="true"]';

// ctx: { base, home ("preview/" for the source pages, "" for the site), spots: the published list, today }
export const JOURNEYS = [
  { id: 'first-visit-search-open', title: 'First visit: search a place, open it, go back', async run(page, c) {
    await go(page, c.base + c.home);
    assert.equal(await h1(page), 'Where do you swim?');
    const spot = c.pick;
    await page.locator('#q').fill(spot.river);
    await page.waitForSelector('#results a[href*="spot/"]', { timeout: 5000 });
    const link = page.locator('#results a[href*="spot/"]').first(), name = (await link.innerText()).split('\n')[0];
    await link.click(); await settled(page);
    assert.ok(name.includes(await h1(page)) || (await h1(page)).length > 0, 'the place page has a name');
    assert.match(page.url(), /spot\/[\w-]+\//);
    await page.goBack(); await settled(page);
    assert.equal(await page.locator('#q').inputValue(), spot.river, 'Back keeps what was typed');
  } },

  { id: 'search-kinds', title: 'Search a river, a town, a postcode-like and nonsense', async run(page, c) {
    await go(page, c.base + c.home);
    for (const [q, want] of [[c.pick.river, /match/], ['Henley', /match|Near/], ['zzzqqq', /Nothing found/]]) {
      await page.locator('#q').fill(q);
      await page.waitForFunction(re => new RegExp(re).test(document.getElementById('results')?.innerText || ''), want.source, { timeout: 6000 })
        .catch(async () => { throw new Error(`searching "${q}" showed: ${(await text(page, '#results')).slice(0, 160)}`); });
    }
  } },

  { id: 'search-box-in-view', title: 'On a phone, the box tapped to search is not moved under the header', phone: true, async run(page, c) {
    for (const [address, box] of [[c.home, '#q'], [c.home + '?view=plan', '#from']]) {
      await go(page, c.base + address);
      await page.locator(box).tap(); await page.waitForTimeout(700);
      const under = await page.locator(box).evaluate(e => { const r = e.getBoundingClientRect(), at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return at === e ? '' : (at?.closest('header') ? 'the header' : at?.tagName || 'the screen edge'); });
      assert.equal(under, '', `after a tap on ${box} the box is under ${under}`);
    }
  } },

  { id: 'save-remove', title: 'Save a place, see it on Saved after a reload, remove it', async run(page, c) {
    await go(page, `${c.base}${c.home}spot/${c.pick.id}/`);
    const save = page.getByRole('button', { name: /^Save/ }).first();
    await save.click();
    await page.waitForTimeout(300);
    assert.ok(await page.evaluate(id => (localStorage.getItem('dipcast.saved') || '').includes(id), c.pick.id), 'the place is kept');
    await go(page, `${c.base}${c.home}?view=saved`);
    assert.ok((await text(page)).includes(c.pick.name), 'Saved lists the place');
    await page.reload(); await settled(page);
    assert.ok((await text(page)).includes(c.pick.name), 'Saved still lists it after a reload');
    await go(page, `${c.base}${c.home}spot/${c.pick.id}/`);
    await page.getByRole('button', { name: /^(Saved|Remove)/ }).first().click();
    await page.waitForTimeout(300);
    assert.ok(!(await page.evaluate(id => (localStorage.getItem('dipcast.saved') || '').includes(id), c.pick.id)), 'the place is removed');
  } },

  // docs/SWIM-JOURNEY-2026-12.md: one day and one hour, from choosing to leaving. The hourly weather is made up here.
  { id: 'whole-swim', fixtures: true, title: 'Plan, compare, watch, open, change the hour, share, and come back, on one day and hour', async run(page, c) {
    const s = c.pick; await go(page, c.base + c.home); let wind = 14;
    const day = await page.evaluate(() => window.PV.dates(window.DATA)[3]);
    await page.route('**/data/hourly/*.json', async r => { const at = await page.evaluate(() => Date.now()), start = Math.floor(at / 36e5) * 36e5, fill = v => Array(144).fill(v);
      await r.fulfill({ json: { schema: 'swimsignal.hourly-weather', id: new URL(r.request().url()).pathname.split('/').pop().replace('.json', ''), made_at: new Date(at).toISOString(), start: new Date(start).toISOString(), hours: 144, coarse_from: 48,
        runs: { near: new Date(start).toISOString(), later: new Date(start).toISOString() }, light: [], hourly: { wind: fill(wind), from: fill(270), gust: fill(25), rain: fill(0), chance: fill(0), air: fill(9), cloud: fill(50), uv: fill(0) } } }); });
    const plan = `${c.base}${c.home}?view=plan#day=${day}&from=Here&at=${s.lat},${s.lon}&within=0`;
    await go(page, plan); await page.selectOption('#plan-when', '09'); await page.waitForTimeout(300);
    assert.match(page.url(), /when=09/); assert.match(await text(page, '#answer'), /at 09:00/);
    assert.match(await text(page, '.nx-best .jw-wx'), /^09:00 Wind 14 km\/h/);
    // Another day keeps the hour.
    await page.locator('.nx-days [data-day]').nth(2).click(); await page.waitForTimeout(200); assert.match(page.url(), /when=09/); await page.locator('.nx-days [data-day]').nth(3).click(); await page.waitForTimeout(200);
    await page.locator('[data-do="plan-compare"]').click(); await page.waitForTimeout(300);
    assert.match(page.url(), /compare=/); const table = await text(page, '#plan-cmp table'); assert.match(table, /never for one hour/); assert.match(table, /Weather at 09:00/);
    await page.goBack(); await page.waitForTimeout(300); assert.equal(await page.locator('#plan-cmp').count(), 0, 'Back shuts the comparison'); assert.match(page.url(), /when=09/);
    await page.locator('.nx-best [data-do="plan-watch"]').click(); await page.waitForTimeout(300);
    assert.match(await text(page, '.jw-swim'), /Watching .* at 09:00/);
    const w = await page.evaluate(() => JSON.parse(localStorage.getItem('dipcast.watch'))[0]); assert.equal(w.day, day); assert.equal(w.hour, '09'); assert.equal(w.wx.wind, 14);
    await page.locator('.nx-best .nx-cta').click(); await settled(page);
    assert.match(page.url(), new RegExp(`day=${day}&hour=09`)); assert.match(await text(page, '.sw-when'), /09:00/);
    await page.locator('#hours-slot [data-step="1"]').click(); await page.waitForTimeout(300);
    assert.match(page.url(), /hour=10/); assert.equal(await page.locator('#ret-hour').inputValue(), '10'); assert.equal(await page.evaluate(() => document.activeElement.dataset.step), '1', 'focus stays on the button');
    await page.selectOption('#ret-hour', '09'); await page.waitForTimeout(200);
    await page.locator('.tools .tool').first().click(); await settled(page);
    assert.match(page.url(), /at=/); assert.match(page.url(), /when=09/); assert.match(await text(page, '.nx-best'), /Your choice/);
    // Later: the wind is up. The place and Home both say so.
    wind = 40; await go(page, `${c.base}${c.home}spot/${w.id}/?day=${day}&hour=09`);
    assert.match(await text(page, '.ret-on'), /wind 40 km\/h, was 14/);
    await go(page, c.base + c.home); assert.match(await text(page, '.ret-watched'), /at 09:00/);
  } },

  { id: 'nothing-near', fixtures: true, title: 'A plan with no forecast place in reach says so and how to reach one', async run(page, c) {
    await go(page, c.base + c.home); const day = await page.evaluate(() => window.PV.dates(window.DATA)[1]);
    await go(page, `${c.base}${c.home}?view=plan#day=${day}&from=Far&at=58.6,-3.5&within=5&when=09`);
    assert.match(await text(page, '#answer'), /No forecast place within 5 miles of Far/); assert.equal(await page.locator('.nx-days .nx-share').count(), 0, 'no share of places is drawn where there are none');
    await page.locator('#answer [data-do="plan-within"]').click(); await page.waitForTimeout(300); assert.equal(await page.locator('.nx-best').count(), 1);
  } },

  { id: 'days', title: 'Each day tab shows that day, and a shared address reopens it', async run(page, c) {
    await go(page, `${c.base}${c.home}spot/${c.pick.id}/`);
    const tabs = page.locator(DAYS);
    const n = await tabs.count();
    assert.equal(n, 5, `five day tabs, not ${n}`);
    let last = '';
    for (let i = 0; i < n; i++) {
      const day = await tabs.nth(i).getAttribute('data-day');
      await tabs.nth(i).click(); await page.waitForTimeout(150);
      const current = await page.locator(MARKED).first().getAttribute('data-day');
      assert.equal(current, day, 'the tab pressed is the one marked');
      if (i) assert.ok(page.url().includes(`day=${day}`), `the address names ${day}: ${page.url()}`);
      last = day;
    }
    const url = page.url();
    await go(page, url);
    assert.equal(await page.locator(MARKED).first().getAttribute('data-day'), last, 'the shared address opens the same day');
  } },

  { id: 'history', title: 'Home, Map, Saved, Plan and Back through them', async run(page, c) {
    await go(page, c.base + c.home);
    const seen = [await h1(page)];
    for (const view of ['map', 'saved', 'plan']) {
      await page.locator(`nav a[href*="view=${view}"]:visible, nav a[href$="${view}/"]:visible`).first().click();
      await settled(page);
      seen.push(await h1(page).catch(() => ''));
    }
    for (let i = 2; i >= 0; i--) { await page.goBack(); await settled(page); assert.equal(await h1(page).catch(() => ''), seen[i], `Back returns to "${seen[i]}"`); }
    await page.goForward(); await settled(page);
    assert.equal(await h1(page).catch(() => ''), seen[1], 'Forward goes on again');
  } },

  { id: 'map-mark', title: 'The map draws its places and a tap on a mark opens a card', async run(page, c) {
    await go(page, c.base + c.home + '?view=map');
    await page.waitForSelector('.leaflet-container', { timeout: 10000 });
    await page.waitForSelector('.leaflet-marker-icon, .leaflet-interactive', { timeout: 10000 });
    await page.waitForTimeout(800);
    // The first mark that is not covered by another mark or a control, tapped where it is.
    const tappable = () => page.evaluate(() => { for (const m of document.querySelectorAll('.leaflet-marker-icon, path.leaflet-interactive')) { const r = m.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
      if (x > 0 && y > 0 && x < innerWidth && y < innerHeight && document.elementFromPoint(x, y) === m) return { x, y }; } return null; });
    let at = await tappable();
    // Every mark under a control on the first view: move the map as a reader would, by zooming out once.
    if (!at) { await page.locator('.leaflet-control-zoom-out').click(); await page.waitForTimeout(800); at = await tappable(); }
    assert.ok(at, 'no mark on the map can be tapped, even after zooming out');
    const before = await page.locator('main a[href*="spot/"]:visible').count();
    await page.mouse.click(at.x, at.y); await page.waitForTimeout(600);
    const after = await page.locator('a[href*="spot/"]:visible, a[href*="water/"]:visible').count();
    assert.ok(after >= before && after > 0, 'the tap opened nothing to follow');
  } },

  { id: 'restriction-wins', fixtures: true, title: 'A place under official restriction is never offered as a low-risk choice', async run(page, c) {
    await go(page, `${c.base}${c.home}spot/qa-restricted/`);
    const t = await text(page);
    assert.match(t, /Advice against bathing: pollution incident/);
    assert.ok(t.indexOf('Advice against bathing') < t.indexOf('Low risk'), 'the notice is above the level');
    await go(page, `${c.base}${c.home}?view=plan#day=${c.today}&from=Henley&at=51.538%2C-0.9&within=10`);
    const plan = await text(page), [offered, advised] = plan.split(/Under official advice/i);
    assert.ok(!offered.includes('QA restricted'), 'Plan offers the restricted place as a choice');
    assert.ok(advised && advised.includes('QA restricted'), 'Plan does not list the restricted place under official advice');
  } },

  { id: 'saved-restriction', fixtures: true, title: 'A saved restricted place shows its notice on Home and Saved', seed: { 'dipcast.saved': JSON.stringify(['qa-restricted']) }, async run(page, c) {
    for (const view of ['', '?view=saved']) {
      await go(page, c.base + c.home + view);
      const t = await text(page);
      assert.ok(t.includes('QA restricted'), `${view || 'Home'} lists the saved place`);
      assert.match(t, /advice|Advice/, `${view || 'Home'} shows no word of the official advice: ${t.slice(0, 300)}`);
    }
  } },

  { id: 'restriction-everywhere', fixtures: true, title: 'The restriction is carried by the embed card and the organisers\' pages', async run(page, c) {
    for (const u of [`embed.html?spot=qa-restricted`, `organisers.html#spot=qa-restricted&date=${c.today}`, `sites.html#spots=qa-restricted,thames-henley&name=QA`,
      `record.html#spot=qa-restricted&day=${c.today}`, `event.html#spot=qa-restricted&day=${c.today}&time=10:00`]) {
      await page.goto(c.base + u); await page.waitForFunction(() => /made-up test notice/.test(document.body.innerText), null, { timeout: 8000 })
        .catch(() => { throw new Error(`${u.split(/[?#]/)[0]} does not show the official notice`); });
    }
  } },

  { id: 'late-high-everywhere', fixtures: true, title: 'A very high later day is not hidden by missing early days, on the embed card or the organisers\' pages', async run(page, c) {
    const fourth = new Date(Date.parse(c.today + 'T12:00:00Z') + 4 * 86400e3).toISOString().slice(0, 10);
    for (const u of [`embed.html?spot=qa-late-high`, `sites.html#spots=qa-late-high,thames-henley&name=QA`, `event.html#spot=qa-late-high&day=${fourth}&time=10:00`, `organisers.html#spot=qa-late-high&date=${fourth}`]) {
      await page.goto(c.base + u); await page.waitForFunction(() => /very high/i.test(document.body.innerText), null, { timeout: 8000 })
        .catch(() => { throw new Error(`${u.split(/[?#]/)[0]} does not show the very high day`); });
    }
  } },

  { id: 'failed-forecast', title: 'The forecast file fails: the page says so, and does not show an empty list', fail: u => u.pathname.endsWith('/data/spots-lite.json') ? 500 : 0, async run(page, c) {
    await go(page, c.base + c.home);
    assert.match(await page.locator('body').innerText(), /could not be read/i);
  } },

  { id: 'failed-details', title: 'A place\'s own files fail: the level is still shown', fail: u => /\/data\/(spot|upstream)\//.test(u.pathname) ? 500 : 0, async run(page, c) {
    await go(page, `${c.base}${c.home}spot/${c.pick.id}/`);
    assert.equal(await h1(page), c.pick.name);
    assert.equal(await page.locator(DAYS).count(), 5);
  } },

  { id: 'old-forecast', title: 'A forecast two days old says it is old', later: 48 * 3600e3, async run(page, c) {
    await go(page, `${c.base}${c.home}spot/${c.pick.id}/`);
    assert.match(await page.locator('body').innerText(), /older than usual|days? old|out of date|hours old/i);
  } },

  { id: 'early-save', title: 'Save pressed before the forecast has arrived is not lost', built: true, delay: u => u.pathname.endsWith('/data/spots-lite.json') ? 5000 : 0, async run(page, c) {
    await page.goto(`${c.base}${c.home}spot/${c.pick.id}/`, { waitUntil: 'commit' });
    const save = page.getByRole('button', { name: /^Save/ }).first();
    await save.waitFor({ timeout: 8000 });
    await page.waitForLoadState('domcontentloaded');   // the scripts have run and are waiting for the forecast
    await save.click();
    await page.waitForTimeout(6000);
    assert.ok(await page.evaluate(id => (localStorage.getItem('dipcast.saved') || '').includes(id), c.pick.id), 'Save was pressed and nothing was kept, with no message');
  } },
];

// Offline and back. Needs the service worker, which only the built site starts, and Playwright drives it only in Chromium.
export const OFFLINE = { id: 'offline', title: 'Open offline after a visit, then come back online', live: true, chromium: true, async run(page, c, context) {
  await go(page, `${c.base}spot/${c.pick.id}/`);
  await page.evaluate(() => navigator.serviceWorker && navigator.serviceWorker.ready);
  await page.waitForTimeout(2500);
  await page.reload(); await settled(page);
  await context.setOffline(true);
  await page.reload(); await settled(page);
  assert.equal(await h1(page), c.pick.name, 'the place opens offline');
  assert.match(await page.locator('body').innerText(), /offline|no connection|kept|stored|old/i, 'nothing says this is a kept copy');
  await page.goto(c.base, { waitUntil: 'domcontentloaded' }); await settled(page);
  assert.equal(await h1(page), 'Where do you swim?', 'the home page opens offline');
  await context.setOffline(false);
  await page.reload(); await settled(page);
  assert.equal(await h1(page), 'Where do you swim?');
} };
