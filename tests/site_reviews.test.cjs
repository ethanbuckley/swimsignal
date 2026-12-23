// Swimmers' reviews on a spot's page (src/dipcast/site/reviews.js): the parts that need no page.
// node --test tests/site_reviews.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const r = require('../src/dipcast/site/reviews.js');

const id = n => n.toString(16).padStart(20, '0');
const pub = (n, again = true, extra = {}) => ({ id: id(n), again, swam_on: '2026-09-14', text: `Review ${n}`, name: '', photos: [], ...extra });

test('the score is the share who would swim here again, from three reviews', () => {
  assert.deepEqual(r.reviewScore([]), { n: 0, yes: 0, pct: null });
  assert.deepEqual(r.reviewScore([pub(1), pub(2, false)]), { n: 2, yes: 1, pct: null });
  assert.deepEqual(r.reviewScore([pub(1), pub(2), pub(3, false)]), { n: 3, yes: 2, pct: 67 });
  assert.equal(r.reviewLine(r.reviewScore([])), '');
  assert.equal(r.reviewLine(r.reviewScore([pub(1)])), '1 review');
  assert.equal(r.reviewLine(r.reviewScore([pub(1), pub(2)])), '2 reviews');
  assert.equal(r.reviewLine(r.reviewScore([pub(1), pub(2), pub(3, false)])), '67% would swim here again');
});

test('the sentence says what the reviews say, in words', () => {
  const say = list => r.reviewSentence(r.reviewScore(list));
  assert.equal(say([]), 'No reviews yet.');
  assert.equal(say([pub(1)]), 'One swimmer has reviewed it so far, and would swim here again.');
  assert.equal(say([pub(1, false)]), 'One swimmer has reviewed it so far, and would not swim here again.');
  assert.equal(say([pub(1), pub(2)]), 'Both swimmers who have reviewed it would swim here again.');
  assert.equal(say([pub(1), pub(2, false)]), 'One of the two swimmers who have reviewed it would swim here again.');
  assert.equal(say([pub(1, false), pub(2, false)]), 'Neither of the two swimmers who have reviewed it would swim here again.');
  assert.equal(say([pub(1), pub(2), pub(3, false), pub(4)]), '3 of 4 swimmers would swim here again.');
});

test('photos shrink to 1280 px on the long side, thumbnails to 240 on the short side, never larger', () => {
  assert.deepEqual(r.reviewFit(4032, 3024, 1280), [1280, 960]);
  assert.deepEqual(r.reviewFit(3024, 4032, 1280), [960, 1280]);
  assert.deepEqual(r.reviewFit(800, 600, 1280), [800, 600]);
  assert.deepEqual(r.reviewThumb(4032, 3024), [320, 240]);
  assert.deepEqual(r.reviewThumb(200, 150), [200, 150]);
  assert.deepEqual(r.reviewThumb(8000, 1000), [640, 80], 'a panorama keeps under the service\'s 640 px');
});

test('the form says what is wrong before the service does', () => {
  const ok = { again: 'yes', swam_on: '2026-10-02', text: 'Lovely', name: 'Sam', photos: 0, consent: false };
  const today = '2026-10-03';
  assert.equal(r.reviewProblem(ok, today), '');
  assert.match(r.reviewProblem({ ...ok, again: '' }, today), /would swim here again/);
  assert.match(r.reviewProblem({ ...ok, swam_on: '2026-10-04' }, today), /today or before/);
  assert.match(r.reviewProblem({ ...ok, swam_on: '' }, today), /today or before/);
  assert.match(r.reviewProblem({ ...ok, text: 'x'.repeat(1501) }, today), /1500 characters/);
  assert.match(r.reviewProblem({ ...ok, text: 'see www.example.com' }, today), /web addresses/);
  assert.match(r.reviewProblem({ ...ok, name: 'riverswims.co.uk' }, today), /web addresses/);
  assert.match(r.reviewProblem({ ...ok, photos: 2 }, today), /photos are yours/);
  assert.equal(r.reviewProblem({ ...ok, photos: 2, consent: true }, today), '');
});

test('this browser\'s own reviews: read back safely, waiting ones first, deleted ones gone', () => {
  assert.deepEqual(r.reviewsMine('not json'), []);
  assert.deepEqual(r.reviewsMine('{"id":"x"}'), []);
  const mine = r.reviewsMine(JSON.stringify([
    { id: id(1), token: 'k1', spot: 'a', again: true, swam_on: '2026-09-14', text: 'Mine, published', photos: 0, sent_at: '2026-09-14T10:00:00Z' },
    { id: id(9), token: 'k9', spot: 'a', again: false, swam_on: '2026-10-01', text: 'Mine, waiting', photos: 2, sent_at: '2026-10-01T10:00:00Z' },
    { id: id(2), spot: 'a', gone: true },
    { id: id(8), token: 'k8', spot: 'b', again: true, swam_on: '2026-10-01', photos: 0, sent_at: '2026-10-01T09:00:00Z' },
    { id: 'short', token: 'k', spot: 'a', swam_on: '2026-10-01' },
  ]));
  assert.equal(mine.length, 4);
  const rows = r.reviewRows([pub(3), pub(1), pub(2)], mine, 'a');
  assert.deepEqual(rows.map(x => x.id), [id(9), id(3), id(1)]);
  assert.equal(rows[0].waiting, true);
  assert.equal(rows[2].mine, true);
  assert.equal(rows[1].mine, undefined);
  // The score counts the published ones the page shows, not the waiting one or the deleted one.
  assert.deepEqual(r.reviewScore(rows.filter(x => !x.waiting)), { n: 2, yes: 2, pct: null });
  // Once the site has dropped a deleted review, this browser forgets it too.
  assert.deepEqual(r.reviewsTidy(mine, { spots: { a: [pub(2)] } }).map(x => x.id), [id(1), id(9), id(2), id(8)]);
  assert.deepEqual(r.reviewsTidy(mine, { spots: { a: [pub(1)] } }).map(x => x.id), [id(1), id(9), id(8)]);
});

test('a review is listed as text, never markup, with its photos as buttons', () => {
  const html = r.reviewItem({ ...pub(4, false), name: '<img src=x onerror=alert(1)>', text: 'Fine & "dandy"\n<b>no</b>',
    photos: [{ n: 0, w: 1280, h: 960, tw: 320, th: 240 }] }, false);
  assert.ok(!html.includes('<img src=x') && html.includes('&lt;img src=x onerror=alert(1)&gt;'));
  assert.ok(html.includes('Fine &amp; &quot;dandy&quot;\n&lt;b&gt;no&lt;/b&gt;'));
  assert.ok(html.includes('Would not swim here again') && html.includes('swam 14 Sept 2026'));
  assert.ok(html.includes(`src="reviews/photos/${id(4)}-0-t.jpg"`) && html.includes(`data-photo="${id(4)}-0"`));
  assert.ok(html.includes('data-report=') && !html.includes('data-delete='));
  const mine = r.reviewItem({ ...pub(5), mine: true, waiting: true, photos: 2, token: 'k' }, true);
  assert.ok(mine.includes(' hidden') && mine.includes('Your review') && mine.includes('waiting to be checked, with 2 photos'));
  assert.ok(mine.includes('data-delete=') && !mine.includes('<ul class="rv-pics">'));
});

test('only a listed spot has reviews, never a point clicked off the list', () => {
  assert.equal(r.reviewable({ id: 'wharfe-burnsall', name: 'Burnsall' }), true);
  assert.equal(r.reviewable({ id: 'point-54.12345,-2.12345', unlisted: true }), false);
  assert.equal(r.reviewable({ id: 'Bad Id' }), false);   // an id the site gives no page of its own
  assert.equal(r.reviewable(null), false);
});

test('a review of yours the service has published says it is on its way to the site', () => {
  const html = r.reviewItem({ ...pub(6), mine: true, waiting: true, photos: 0, token: 'k', state: 'published' }, false);
  assert.ok(html.includes('published: on the site at its next update') && !html.includes('waiting to be checked'));
});

// Stars for the place (docs/DESIGN.md, "Reviews with stars").
const star = (n, stars, again = true, extra = {}) => pub(n, again, { ...(stars ? { stars } : {}), ...extra });
test('the star score is the average of the reviews that gave stars, from three, and each star is counted', () => {
  assert.deepEqual(r.reviewStars([star(1, 5), star(2, 4)]), { n: 2, avg: null, counts: [1, 1, 0, 0, 0] });
  assert.deepEqual(r.reviewStars([star(1, 5), star(2, 4), star(3, 4), star(4)]), { n: 3, avg: 4.3, counts: [1, 2, 0, 0, 0] });
  assert.equal(r.reviewStars([star(1, 9), star(2, '5'), star(3, 0), star(4, 2.5)]).n, 0, 'only whole stars from one to five count');
});

test('the line after the forecast says the stars are visitors\' experience, and names no score it does not have', () => {
  const text = h => h.replace(/<[^>]*>/g, '');
  assert.equal(text(r.reviewHeadline([star(1, 5), star(2, 4), star(3, 4)], true)), '4.3 out of 5 stars, 3 visitor reviewsAccess, facilities and overall experience');
  assert.equal(text(r.reviewHeadline([star(1, 5), star(2, 4), star(3, 4), star(4)], true)), '4.3 out of 5 stars, 3 of 4 visitor reviewsAccess, facilities and overall experience', 'the score never claims a review without stars');
  assert.equal(text(r.reviewHeadline([star(1, 5)], true)), '1 visitor reviewAccess, facilities and overall experience');
  assert.equal(text(r.reviewHeadline([star(1), star(2), star(3, 0, false)], true)), '67% would swim here again 3 visitor reviewsAccess, facilities and overall experience', 'with stars off');
  assert.equal(text(r.reviewHeadline([], true)), 'No visitor reviews yet. Be the first');
  assert.equal(r.reviewHeadline([], false), '', 'nothing where none can be sent');
});

test('sorting by stars keeps the newest swim first among equals, one without stars last, and your waiting one first', () => {
  const rows = [star(9, 1, true, { waiting: true }), star(1, 3), star(2, 5), star(3), star(4, 3)], ids = by => r.reviewSorted(rows, by).map(x => Number(x.id));
  assert.deepEqual(ids('new'), [9, 1, 2, 3, 4]); assert.deepEqual(ids('high'), [9, 2, 1, 4, 3]); assert.deepEqual(ids('low'), [9, 1, 4, 2, 3]);
});

test('the form asks for stars only when told to, and for the tick that the swim was real', () => {
  const ok = { again: 'yes', swam_on: '2026-10-02', text: '', name: '', photos: 0, consent: false };
  assert.equal(r.reviewProblem({ ...ok, asksStars: true, stars: 4, honest: true }, '2026-10-03'), '');
  assert.match(r.reviewProblem({ ...ok, asksStars: true, stars: null, honest: true }, '2026-10-03'), /one to five stars/);
  assert.equal(r.reviewProblem({ ...ok, asksStars: false, stars: null, honest: true }, '2026-10-03'), '');
  assert.match(r.reviewProblem({ ...ok, honest: false }, '2026-10-03'), /nobody paid you/);
});

test('words that say the water was clean, or made someone ill, are answered in the form, by the service\'s own rule', async () => {
  const { WATER_CLAIM } = await import('../reviews/src/rules.js');
  assert.equal(String(r.REVIEW_CLAIM), String(WATER_CLAIM));
  assert.match(r.reviewCare('The water is clean and safe'), /Nobody can tell from a swim/);
  assert.match(r.reviewCare('I was sick the day after'), /call 111/);
  assert.equal(r.reviewCare('Shingle first, then it drops off. Car park full by ten.'), '');
});

test('a review\'s stars are drawn and said, and one without them says nothing of stars', () => {
  assert.match(r.reviewItem(star(1, 4), false), /<span class="sr">4 of 5 stars\. <\/span>/);
  assert.doesNotMatch(r.reviewItem(star(1), false), /stars/);
});

test('a field the keyboard covers is scrolled clear of it, and its top never goes under the bar', () => {
  const view = { offsetTop: 0, height: 450 };
  assert.equal(r.fieldScroll({ top: 200, bottom: 320 }, view), 0, 'in view: left alone');
  assert.equal(r.fieldScroll({ top: 500, bottom: 620 }, view), 186, 'its foot 16 px above the keyboard');
  assert.equal(r.fieldScroll({ top: 300, bottom: 900 }, view), 228, 'taller than the room: its top under the bar');
  assert.equal(r.fieldScroll({ top: 500, bottom: 620 }, { offsetTop: 180, height: 450 }), 6, 'the window already moved');
  assert.equal(r.fieldScroll({ top: 40, bottom: 460 }, view), 0, 'never scrolls back up');
});

test('a field Safari jumps away from is brought back clear of the tabs, until a finger moves the page', t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const heard = {}, real = { window: globalThis.window, document: globalThis.document, add: globalThis.addEventListener, off: globalThis.removeEventListener };
  const view = { pageTop: 0, height: 760, addEventListener: (k, f) => { heard[k] = f; }, removeEventListener: k => { delete heard[k]; } };
  const field = { top: 640, matches: () => true, getBoundingClientRect() { return { top: this.top, bottom: this.top + 46 }; } };
  const form = { isConnected: true, contains: el => el === field, addEventListener: (k, f) => { heard[k] = f; } };
  globalThis.window = { visualViewport: view, scrollY: 0, scrollBy: (x, y) => { field.top -= y; } };
  globalThis.document = { activeElement: field, querySelector: () => ({ offsetHeight: 65 }) };
  globalThis.addEventListener = (k, f) => { heard[k] = f; }; globalThis.removeEventListener = k => { delete heard[k]; };
  const clear = 410 - 65 - 16 - 46;
  try {
    r.keepFieldsSeen(form);
    heard.focusin(); view.height = 410; heard.resize();
    t.mock.timers.tick(200); assert.equal(field.top, 640, 'it waits for the page to be still');
    heard.scroll(); t.mock.timers.tick(200); assert.equal(field.top, 640);
    t.mock.timers.tick(60); assert.equal(field.top, clear, 'clear of the tabs, though they may come up later');
    field.top = 640; heard.scroll(); t.mock.timers.tick(260); assert.equal(field.top, clear, 'a jump back is undone');
    field.top = 640; heard.scroll(); heard.touchmove(); view.height = 440; heard.resize(); t.mock.timers.tick(260);
    assert.equal(field.top, 640, 'a swimmer dragging the page is left to it, though Safari says its height changed');
    heard.focusin(); t.mock.timers.tick(260); assert.equal(field.top, clear + 30, 'the next field asks afresh');
    form.isConnected = false; heard.scroll(); delete heard.focusin; assert.deepEqual(Object.keys(heard), [], 'a closed form leaves nothing listening');
  } finally { globalThis.window = real.window; globalThis.document = real.document; globalThis.addEventListener = real.add; globalThis.removeEventListener = real.off; }
});

test('where swimming is advised against, nobody is asked for the first review, and one can still be sent', () => {
  const draw = restricts => { const sec = { setAttribute() {}, removeAttribute() {}, querySelector: () => null }; globalThis.eaTodayRestricts = () => restricts; globalThis.localStorage = { getItem: () => null, setItem() {} };
    try { r.drawReviewsOwn(sec, { id: 'x' }, { on: true, submit: 'https://r.example/', review_stars: true, complete: true, spots: {} }, ''); } finally { delete globalThis.eaTodayRestricts; delete globalThis.localStorage; }
    return sec.innerHTML; };
  const advised = draw(true), other = draw(false);
  assert.match(other, /Yours would be the first review/); assert.match(other, /data-first="5"/);
  assert.doesNotMatch(advised, /first review|data-first|rv-first/); assert.match(advised, /No reviews yet\./);
  assert.match(advised, /<button type="button" class="btn" id="rv-open">Write a review<\/button>/); assert.match(advised, /A person reads every review/);
});

test('a bathing water\'s page takes reviews: the score after the advice, and no invitation where swimming is advised against', async () => {
  const src = require('node:fs').readFileSync(require.resolve('../src/dipcast/site/reviews.js'), 'utf8');
  const draw = async (restricted, spots) => {
    const el = () => ({ innerHTML: '', kids: [], append(x) { this.kids.push(x); }, setAttribute() {}, removeAttribute() {}, querySelector: () => null, classList: { add() {}, contains: () => true }, isConnected: true });
    const by = { 'reviews-slot': el(), 'rate-line': el() };
    const doc = { getElementById: id => by[id] || null, querySelector: () => null, createElement: el };
    const index = { on: true, submit: 'https://x/', complete: true, review_stars: true, spots };
    const mount = new Function('document', 'localStorage', 'fetch', 'module', `${src}; return mountReviews;`)(doc, { getItem: () => null, setItem() {} }, async () => ({ ok: true, json: async () => index }), undefined);
    await mount({ id: 'ukk4305-25700', sea: true, restricted });
    return { line: by['rate-line'].innerHTML, head: by['reviews-slot'].innerHTML, body: by['reviews-slot'].kids[0].innerHTML };
  };
  const none = await draw(false, {});
  assert.match(none.line, /Be the first/); assert.match(none.body, /Yours would be the first review/); assert.match(none.head, /not a test of the water/);
  const advised = await draw(true, {});
  assert.equal(advised.line, ''); assert.match(advised.head, /Read the official advice/); assert.doesNotMatch(advised.body, /first review|primary/);
  assert.match((await draw(false, { 'ukk4305-25700': [star(1, 4), star(2, 5), star(3, 3)] })).line, /<b>4\.0<\/b>.*3 visitor reviews/);
});

test('"Show all" works on a page that has no showRest of its own', () => {
  const rows = [{ hidden: true, focus() { this.on = true; } }, { hidden: true }]; let gone = false;
  r.reviewRest(rows, { remove() { gone = true; } });
  assert.deepEqual([rows.map(x => x.hidden), rows[0].on, gone], [[false, false], true, true]);
});
