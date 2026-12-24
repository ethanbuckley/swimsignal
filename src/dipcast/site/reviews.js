// Swimmers' reviews on a spot's page: one to five stars for the place, would they swim there again, when they swam, what it was like,
// and up to three photos. The service that takes them in is reviews/, a Cloudflare Worker (its README
// has the setup and the reasons). The build fetches the published reviews and their photos and writes
// them into the site, reviews/index.json and reviews/photos/, so reading reviews asks nothing of anyone
// but this site. Writing one sends it to the service, whose address is in that file; it waits there
// until the operator publishes it, and this browser keeps its id and a key to delete it with.
//
// A plain script, like levels.js: in the page its names are globals (each begins rv, review or REVIEW,
// clear of the page's own), and in Node the last lines export the parts that need no page
// (tests/site_reviews.test.cjs).

const REVIEW_KEY = 'dipcast.reviews';   // this browser's own reviews: id, key, what was sent
const REVIEW_MIN = 3;                   // reviews before a spot has a score
const REVIEW_SHOW = 3;                  // reviews listed before "Show all"
const REVIEW_LIMITS = { photos: 3, text: 1500, name: 40, side: 1280, thumb: 240, file: 40 * 1024 * 1024 };
const REVIEW_REASONS = [['not-about-spot', 'It is not about this spot'], ['rude', 'It is rude or hateful'],
  ['person', 'It shows or names someone'], ['spam', 'It is spam or advertising'], ['other', 'Something else']];
// The service's own rule (reviews/src/index.js), so the form says it before the service does.
const REVIEW_WEB = /https?:\/\/|www\.|\b[a-z0-9-]+\.(com|co\.uk|org|net|uk|io|ly)\b/i;
// Words that may say the water was clean or safe, or made someone ill (reviews/src/rules.js, WATER_CLAIM; a test keeps
// the two the same). The form says what a review cannot show; nothing is refused for it.
const REVIEW_CLAIM = /\b(safe|clean|unpolluted|not polluted|no sewage|no pollution|pollution.?free|fine to drink|won.?t get (ill|sick)|(got|was|were|made (me|us)) (ill|sick|unwell)|stomach (bug|upset)|diarrh\w*|vomit\w*)\b/i;
const REVIEW_ILL = /\b(ill|sick|unwell|stomach (bug|upset)|diarrh\w*|vomit\w*)\b/i;
const rvIcon = d => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
const REVIEW_ICON = rvIcon('<path d="M4.5 4.5h15a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H11l-4.5 3.5v-3.5h-2a1 1 0 0 1-1-1v-10a1 1 0 0 1 1-1Z"/><path d="M8 9h8M8 12.5h5"/>');
const REVIEW_CLOSE = rvIcon('<path d="M6 6l12 12M18 6 6 18"/>');

const rvEsc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const rvDay = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
const rvToday = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

// ------------------------------------------------------------------------------ no page needed

// A spot's score from its published reviews: the share that would swim there again, from three.
function reviewScore(list) {
  const n = list.length, yes = list.filter(r => r.again).length;
  return { n, yes, pct: n >= REVIEW_MIN ? Math.round(100 * yes / n) : null };
}
function reviewSentence({ n, yes }) {
  if (!n) return 'No reviews yet.';
  if (n === 1) return `One swimmer has reviewed it so far, and ${yes ? 'would' : 'would not'} swim here again.`;
  if (n === 2) return yes === 2 ? 'Both swimmers who have reviewed it would swim here again.'
    : yes ? 'One of the two swimmers who have reviewed it would swim here again.' : 'Neither of the two swimmers who have reviewed it would swim here again.';
  return `${yes} of ${n} swimmers would swim here again.`;
}
// Under the spot's name: the score, or how many reviews until it has one; nothing without any.
function reviewLine({ n, pct }) {
  return !n ? '' : pct !== null ? `${pct}% would swim here again` : `${n} review${n === 1 ? '' : 's'}`;
}

// The stars, from the reviews that gave them: how many, their average from three, and how many of each, five first.
const rvStars = r => (Number.isInteger(r.stars) && r.stars >= 1 && r.stars <= 5 ? r.stars : 0);
function reviewStars(list) {
  const given = list.map(rvStars).filter(Boolean), n = given.length;
  return { n, avg: n >= REVIEW_MIN ? Math.round(10 * given.reduce((a, b) => a + b, 0) / n) / 10 : null,
    counts: [5, 4, 3, 2, 1].map(s => given.filter(x => x === s).length) };
}
// Stars drawn, in the site's teal and never a level's colour, the last one filled in part. Decoration: the words beside them
// or the label say the figure.
const REVIEW_STAR = 'M12 2.6l2.9 6 6.6.9-4.8 4.6 1.2 6.5-5.9-3.2-5.9 3.2 1.2-6.5L2.5 9.5l6.6-.9z';
function starsHtml(v, size = 18) {
  const row = k => `<svg class="${k}" width="${size * 5}" height="${size}" viewBox="0 0 120 24" aria-hidden="true" focusable="false">${[0, 1, 2, 3, 4].map(i => `<path transform="translate(${24 * i})" d="${REVIEW_STAR}"/>`).join('')}</svg>`;
  return `<span class="rv-stars" style="width:${size * 5}px">${row('off')}<span class="rv-stars-on" style="width:${Math.max(0, Math.min(100, v * 20))}%">${row('on')}</span></span>`;
}
// The line after a place's forecast: the stars from three, else what there is, else the way to be the first. It says
// what visitors score, so that stars on a page with a level are not read as the water's. '' where there is nothing to say.
function reviewHeadline(published, canWrite) {
  const st = reviewStars(published), sc = reviewScore(published), n = sc.n, many = `${n} visitor review${n === 1 ? '' : 's'}`, of = '<small>Access, facilities and overall experience</small>';
  if (st.avg !== null) return `<b>${st.avg.toFixed(1)}</b>${starsHtml(st.avg)}<span class="sr"> out of 5 stars, </span><u>${st.n < n ? `${st.n} of ` : ''}${many}</u>${of}`;
  if (sc.pct !== null) return `<b>${sc.pct}%</b> would swim here again <u>${many}</u>${of}`;
  if (n) return `<u>${many}</u>${of}`;
  return canWrite ? '<u>No visitor reviews yet. Be the first</u>' : '';
}
// The order the reader picks. Among equal stars the newest swim is first; a review without stars goes last.
function reviewSorted(rows, by) {
  if (by !== 'high' && by !== 'low') return rows;
  const key = r => (!rvStars(r) ? 9 : by === 'high' ? 5 - rvStars(r) : rvStars(r));
  return [...rows].sort((a, b) => Number(Boolean(b.waiting)) - Number(Boolean(a.waiting)) || key(a) - key(b));
}
// What a draft may be claiming that a review cannot show, in the form's words, or ''.
function reviewCare(text) {
  if (!REVIEW_CLAIM.test(text || '')) return '';
  return REVIEW_ILL.test(text) ? 'If you are unwell after a swim, call 111 and say you swam in open water. A review cannot show what made someone ill, so keep this to what the place was like.'
    : 'Nobody can tell from a swim whether water is clean or safe. Say what the place was like instead: getting in, parking, how busy it was.';
}

// w x h shrunk until its long side (or, short = true, its short side) is at most `side`. Never enlarged.
function reviewFit(w, h, side, short = false) {
  const k = Math.min(1, side / (short ? Math.min(w, h) : Math.max(w, h)));
  return [Math.max(1, Math.round(w * k)), Math.max(1, Math.round(h * k))];
}
// A thumbnail: 240 px on its short side, so that it fills a square; a panorama's long side kept to
// 640 px, the most the service takes.
function reviewThumb(w, h) {
  const t = reviewFit(w, h, REVIEW_LIMITS.thumb, true);
  return Math.max(...t) > 640 ? reviewFit(w, h, 640) : t;
}

// The first thing wrong with a draft, in the words the form shows, or ''.
function reviewProblem(d, today = rvToday()) {
  if (d.asksStars && !rvStars(d)) return 'Give the place one to five stars.';
  if (d.again !== 'yes' && d.again !== 'no') return 'Say whether you would swim here again.';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d.swam_on || '') || d.swam_on > today || d.swam_on < '2000-01-01') return 'Choose the day you swam: today or before.';
  if ((d.text || '').length > REVIEW_LIMITS.text) return `Keep the review to ${REVIEW_LIMITS.text} characters.`;
  if ((d.name || '').length > REVIEW_LIMITS.name) return `Keep the name to ${REVIEW_LIMITS.name} characters.`;
  if (REVIEW_WEB.test(d.text || '') || REVIEW_WEB.test(d.name || '')) return 'Leave out web addresses.';
  if (d.photos > 0 && !d.consent) return 'Tick the box to say the photos are yours to share.';
  if (d.honest === false) return 'Tick the box to say you swam here and nobody paid you for this.';
  return '';
}

// This browser's own reviews, read back safely: anything that is not one is dropped, so that the page
// cannot stop on a hand edit or a broken write. A deleted one keeps its id (gone) until the site drops it.
function reviewsMine(text) {
  let v; try { v = JSON.parse(text || '[]'); } catch (e) { return []; }
  return Array.isArray(v) ? v.filter(r => r && typeof r === 'object' && typeof r.id === 'string' && /^[0-9a-f]{20}$/.test(r.id)
    && typeof r.spot === 'string' && (r.gone === true || (typeof r.token === 'string' && typeof r.swam_on === 'string'))) : [];
}

// A spot's reviews as the tile lists them: this browser's own still waiting first, newest sent first,
// then the published ones as the build ordered them (newest swim first), this browser's own marked
// and the ones it has deleted left out. `entry` is the spot's list from reviews/index.json.
function reviewRows(entry, mine, spot) {
  const published = Array.isArray(entry) ? entry : [], ids = new Set(published.map(r => r.id));
  const own = mine.filter(r => r.spot === spot), gone = new Set(own.filter(r => r.gone).map(r => r.id));
  const keys = new Set(own.filter(r => !r.gone).map(r => r.id));
  const waiting = own.filter(r => !r.gone && !ids.has(r.id)).sort((a, b) => String(b.sent_at).localeCompare(String(a.sent_at)))
    .map(r => ({ ...r, waiting: true, mine: true }));
  return [...waiting, ...published.filter(r => !gone.has(r.id)).map(r => (keys.has(r.id) ? { ...r, mine: true } : r))];
}

// Only a listed spot has reviews: a point clicked off the list (unlisted) is nowhere a swimmer could
// review, and the service takes only the site's own spot ids.
const reviewable = d => Boolean(d) && !d.unlisted && /^[A-Za-z0-9_-]{1,80}$/.test(String(d.id));

// Nothing for the tile to list: no review, this browser's own waiting ones counted, the reviews up to
// date (a file that could not be updated says so in a tile of its own), and a way to write one.
const reviewsEmpty = (index, spot, mine) => Boolean(index) && index.complete !== false && Boolean(index.submit)
  && !reviewRows((index.spots || {})[spot], mine, spot).length;

// Forget what the site no longer needs remembered: a deleted review once the site has dropped it too.
function reviewsTidy(mine, index) {
  const live = new Set(Object.values((index && index.spots) || {}).flat().map(r => r.id));
  return mine.filter(r => !r.gone || live.has(r.id));
}

// ------------------------------------------------------------------------------ the page

let REVIEWS = null, reviewsLoading = null, reviewTurn = 0, reviewViewer = null;
// What the service said of this browser's own reviews missing from the site, asked once a visit:
// 'pending', 'published' (the site not rebuilt since) or 'gone' (turned down, or removed).
const reviewAsked = new Map();
async function reviewsAsk(data, ids) {
  const want = ids.filter(id => !reviewAsked.has(id)).slice(0, 20);
  if (want.length && data.submit) {
    let out = {};
    try {
      const res = await fetch(data.submit + 'reviews/status', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ids: want }) });
      if (res.ok) out = await res.json();
    } catch (e) { /* asked again on the next visit */ }
    for (const id of want) if (['pending', 'published', 'gone'].includes(out[id])) reviewAsked.set(id, out[id]);
  }
  return ids.filter(id => reviewAsked.has(id)).map(id => [id, reviewAsked.get(id)]);
}
// Once a visit. no-cache: asked of the server, as the forecast is (the offline copy keeps the last one).
const reviewsLoad = () => reviewsLoading || (reviewsLoading = fetch('reviews/index.json', { cache: 'no-cache' })
  .then(r => (r.ok ? r.json() : null)).catch(() => null).then(d => (REVIEWS = d && typeof d === 'object' ? d : null)));
const reviewsNow = () => { try { return reviewsMine(localStorage.getItem(REVIEW_KEY)); } catch (e) { return []; } };
const reviewsKeep = list => { try { localStorage.setItem(REVIEW_KEY, JSON.stringify(list.slice(-100))); return true; } catch (e) { return false; } };

// Called by the page each time it draws a spot (index.html, render): the tile after the others, and
// the score under the spot's name. Nothing while the file loads, nothing if reviews are off, and
// nothing if another spot has been opened meanwhile.
const reviewsOwn = () => Boolean(document.querySelector('#result [data-reviews="own"]'));
async function mountReviews(d) {
  const turn = ++reviewTurn;
  if (!reviewable(d)) return;
  const data = await reviewsLoad();
  if (turn !== reviewTurn || !data || !data.on) return;
  const slot = document.getElementById('reviews-slot');   // a bathing water's page (water_tiles.py), which has none of the rest
  const after = slot || document.querySelector('#result .stack #guide')
    || document.querySelector('#result .stack .tiles');   // after the practical guide (guide.js), or at the end of a phone's "At the water" (index.html, phoneFolds)
  if (!after || document.getElementById('reviews')) return;
  const mine = reviewsNow(), tidy = reviewsTidy(mine, data);
  if (tidy.length < mine.length) reviewsKeep(tidy);
  // No reviews: a line in the shared "Know this spot?" tile (guide.js), whose button opens this tile's form.
  // Not where the page gives reviews a part of their own (data-reviews, preview/app.js), which asks for the first itself.
  const own = Boolean(slot) || reviewsOwn();
  if (!own && reviewsEmpty(data, d.id, reviewsNow()) && typeof knowAdd === 'function' && knowAdd('reviews', d, () => {
    const s = reviewSection(); if (!document.getElementById('reviews') && knowOpen('reviews', s)) { drawReviews(s, d, data); reviewOpenForm(s, d, data); } })) return;
  const sec = reviewSection();
  if (own) sec.classList.add('rv-own');
  if (slot) reviewsBeach(slot, sec, d, data); else (!own && document.getElementById('visits') || after).after(sec);   // after the notes on a visit (visits.js), if they are up
  drawReviews(sec, d, data);
  // A review of yours that is not on the site yet: ask the service whether it is still waiting. One
  // turned down or removed is forgotten here, once, with a line to say so.
  const waiting = reviewRows((data.spots || {})[d.id], reviewsNow(), d.id).filter(r => r.waiting).map(r => r.id);
  if (!waiting.length) return;
  const states = await reviewsAsk(data, waiting);
  if (turn !== reviewTurn || !sec.isConnected) return;
  const gone = new Set(states.filter(([, st]) => st === 'gone').map(([id]) => id));
  if (gone.size) reviewsKeep(reviewsNow().map(x => (gone.has(x.id) ? { id: x.id, spot: x.spot, gone: true } : x)));
  if (gone.size || states.some(([, st]) => st === 'published')) drawReviews(sec, d, data, !gone.size ? ''
    : gone.size === 1 ? 'A review you sent was not published, or has since been removed.' : 'Reviews you sent were not published, or have since been removed.');
}

// On a bathing water's page: the heading and what a review cannot say, then the reviews; and the score after the advice.
function reviewsBeach(slot, sec, d, data) {
  slot.innerHTML = `<h2 id="reviews-h">Reviews</h2><p class="rv-limit">${reviewAdvised(d) ? '<b>Read the official advice at the top of this page first. Good reviews do not change it.</b> ' : ''}`
    + 'Reviews say what a place is like. They are not a test of the water.</p>';
  slot.append(sec);
  const line = document.getElementById('rate-line'); if (!line) return;
  const said = reviewHeadline(reviewRows((data.spots || {})[d.id], reviewsNow(), d.id).filter(r => !r.waiting), Boolean(data.submit) && !reviewAdvised(d));
  line.innerHTML = said ? `<a href="#reviews-slot">${said}</a>` : '';
  // The page has a <base>, so a bare # would leave it.
  line.onclick = e => { if (!e.target.closest('a')) return; e.preventDefault(); slot.scrollIntoView({ block: 'start' }); sec.focus({ preventScroll: true }); };
}
const reviewAdvised = d => d.restricted === true || (typeof eaTodayRestricts === 'function' && eaTodayRestricts(d));
// "Show all": the page's own (guide.js, preview/host.js), or the same here where it has none.
function reviewRest(rows, button) {
  if (typeof showRest === 'function') return showRest(rows, button);
  rows.forEach(x => { x.hidden = false; }); button.remove();
  if (rows[0]) { rows[0].tabIndex = -1; rows[0].focus(); }
}

function reviewSection() {
  const sec = document.createElement('section');
  sec.className = 'tile rv-tile'; sec.id = 'reviews'; sec.tabIndex = -1; sec.setAttribute('aria-labelledby', 'rv-h');
  return sec;
}

function reviewItem(r, extra) {
  const who = r.mine ? 'Your review' : rvEsc(r.name || 'A swimmer');
  const n = Array.isArray(r.photos) ? r.photos.length : Number(r.photos) || 0;
  const state = r.waiting && r.state === 'published' ? 'published: on the site at its next update' : r.waiting ? 'waiting to be checked' : '';
  const meta = [who, `swam ${rvDay(r.swam_on)}`, state ? `${state}${n ? `, with ${n} photo${n === 1 ? '' : 's'}` : ''}` : ''].filter(Boolean).join(' · ');
  const of = r.mine ? 'your review' : `${rvEsc(r.name || 'a swimmer')}'s review`;
  const pics = r.waiting || !n ? '' : `<ul class="rv-pics">${r.photos.map((p, k) => `<li><button type="button" class="rv-pic" data-photo="${rvEsc(r.id)}-${Number(p.n)}"`
    + ` data-w="${Number(p.w)}" data-h="${Number(p.h)}" aria-label="Photo ${k + 1} of ${n} from ${of}"><img src="reviews/photos/${rvEsc(r.id)}-${Number(p.n)}-t.jpg"`
    + ` width="${Number(p.tw)}" height="${Number(p.th)}" alt="" loading="lazy" decoding="async"></button></li>`).join('')}</ul>`;
  const given = rvStars(r), stars = given ? `<span class="rv-given">${starsHtml(given, 16)}<span class="sr">${given} of 5 stars. </span></span>` : '';
  return `<li class="rv"${extra ? ' hidden' : ''} data-id="${rvEsc(r.id)}"><p class="rv-v">${stars}${r.again ? 'Would swim here again' : 'Would not swim here again'}</p>`
    + `<p class="rv-meta">${meta}</p>${r.text ? `<p class="rv-text">${rvEsc(r.text)}</p>` : ''}${pics}<div class="rv-acts">`
    + (r.mine ? `<button type="button" class="linkbtn small" data-delete="${rvEsc(r.id)}">Delete</button>` : `<button type="button" class="linkbtn small" data-report="${rvEsc(r.id)}">Report</button>`)
    + '</div></li>';
}

// The tile: the label, the score as its figure with the share drawn, one sentence, the reviews, and
// the way to write one. `say` is a line to show where the button was (after sending or deleting).
function drawReviews(sec, d, data, say = '') {
  if (!sec.isConnected) return;   // another spot was opened while this waited on the network
  if (sec.classList.contains('rv-own')) return drawReviewsOwn(sec, d, data, say);
  const rows = reviewRows((data.spots || {})[d.id], reviewsNow(), d.id).map(r => (r.waiting ? { ...r, state: reviewAsked.get(r.id) } : r));
  const score = reviewScore(rows.filter(r => !r.waiting));
  let h = `<h2 class="t-lab" id="rv-h">${REVIEW_ICON}<span>Swimmers' reviews</span></h2>`;
  if (score.pct !== null) h += `<p class="t-fig">${score.pct}%<small>would swim here again</small></p>`
    + `<div class="rv-bar" role="img" aria-label="${score.yes} of ${score.n} would swim here again"><i style="width:${score.pct}%"></i></div>`;
  else if (score.n) h += `<p class="t-fig">${score.n}<small>${score.n === 1 ? 'review' : 'reviews'}</small></p>`;
  h += `<p class="t-say">${reviewSentence(score)}${data.complete === false ? ' The reviews could not be updated this time, so the newest may be missing.' : ''}</p>`;
  if (rows.length) h += `<ol class="rv-list">${rows.map((r, i) => reviewItem(r, i >= REVIEW_SHOW)).join('')}</ol>`
    + (rows.length > REVIEW_SHOW ? `<button type="button" class="btn quiet" id="rv-all" aria-expanded="false">Show all ${rows.length}</button>` : '');
  h += `<div class="rv-write" id="rv-write">${say ? `<p class="rv-said" id="rv-said" tabindex="-1">${say}</p>` : ''}`
    + (data.submit ? '<button type="button" class="btn primary" id="rv-open">Write a review</button>' : '')
    + '<p class="t-key">Reviews are checked before they appear.</p></div>'
    + '<details class="t-more"><summary><span class="sr">Swimmers\' reviews: what this means</span></summary><p>Each swimmer says whether they would swim here again, '
    + 'and can say what it was like and add photos. The figure is the share who would, once three have reviewed. A review is one swimmer\'s day: it is not a water '
    + 'test, it does not change the forecast, and the water can be different when you go. Reviews are checked before they appear.</p></details>';
  sec.innerHTML = h;
  reviewKind(score);
  sec.onclick = e => reviewClick(e, sec, d, data);
}

// Reviews in a part of the page of their own (docs/DESIGN.md, "Reviews with stars"): the page has the heading and the
// line on what a review cannot say. The score and how the stars fall, the button, then the reviews. With none yet, the
// first is asked for, and a star pressed there opens the form with it chosen.
let reviewBy = 'new';
function drawReviewsOwn(sec, d, data, say) {
  const rows = reviewRows((data.spots || {})[d.id], reviewsNow(), d.id).map(r => (r.waiting ? { ...r, state: reviewAsked.get(r.id) } : r));
  const published = rows.filter(r => !r.waiting), score = reviewScore(published), st = reviewStars(published), late = data.complete === false;
  sec.removeAttribute('aria-labelledby');   // the part of the page round it has the heading's name; two regions of one name read as a repeat
  const said = say ? `<p class="rv-said" id="rv-said" tabindex="-1">${say}</p>` : '', advised = reviewAdvised(d);
  // Where swimming is advised against or not permitted, a review can still be sent, but nobody is asked for the first.
  const open = `<button type="button" class="btn${advised ? '' : ' primary'}" id="rv-open">Write a review</button>`;
  const checked = '<p class="t-key">A person reads every review before it appears. <a href="terms.html#reviews">The review rules</a></p>';
  let h = '';
  if (!rows.length && advised && data.submit) {
    h = `<p class="t-say">${late ? 'The reviews could not be read just now.' : 'No reviews yet.'}</p><div class="rv-write" id="rv-write">${said}${open}${checked}</div>`;
  } else if (!rows.length) {
    h = data.submit ? `<div class="rv-write rv-first" id="rv-write">${said}<h3>${late ? 'The reviews could not be read just now.' : 'Swum here? Yours would be the first review.'}</h3>`
      + '<ul><li>How do you get in and out?</li><li>When is it quiet?</li><li>What do you wish you had known?</li></ul>'
      + (data.review_stars ? `<div class="rv-start" role="group" aria-label="Start a review with your stars for the place">${[1, 2, 3, 4, 5].map(i =>
        `<button type="button" data-first="${i}" aria-label="${i} star${i === 1 ? '' : 's'}"><svg width="34" height="34" viewBox="0 0 24 24" aria-hidden="true"><path d="${REVIEW_STAR}"/></svg></button>`).join('')}</div>` : open)
      + `<p class="t-key">No account needed. A person reads it before it appears. <a href="terms.html#reviews">The review rules</a></p></div>` : '<p class="t-say">No reviews yet.</p>';
  } else {
    const sum = st.avg !== null ? `<div class="rv-big"><p class="t-fig">${st.avg.toFixed(1)}<small class="sr"> out of 5 stars</small></p>${starsHtml(st.avg, 20)}<p class="rv-meta">${st.n} review${st.n === 1 ? '' : 's'}${st.n < score.n ? ' with stars' : ''}</p></div>`
      + `<ul class="rv-bars">${st.counts.map((n, i) => `<li><span aria-hidden="true">${5 - i}</span><span class="rv-bar" aria-hidden="true"><i style="width:${100 * n / st.n}%"></i></span><span aria-hidden="true">${n}</span><span class="sr">${5 - i} star${i === 4 ? '' : 's'}: ${n}</span></li>`).join('')}</ul>` : '';
    h = `<div class="rv-sum${sum ? ' has-stars' : ''}">${sum}<div class="rv-again"><p class="t-say">${score.n ? reviewSentence(score) : 'No published reviews yet.'}${late ? ' The reviews could not be updated this time, so the newest may be missing.' : ''}</p>`
      + `${score.n && st.avg === null && data.review_stars ? `<p class="rv-meta">A star score shows once ${REVIEW_MIN} reviews have given one.</p>` : ''}</div></div>`
      + `<div class="rv-write" id="rv-write">${said}${data.submit ? open : ''}${checked}</div>`
      + (st.n && published.length > REVIEW_SHOW ? `<p class="rv-sort"><label for="rv-by">Sort by</label> <select id="rv-by">${[['new', 'Newest swim'], ['high', 'Highest stars'], ['low', 'Lowest stars']].map(([v, l]) =>
        `<option value="${v}"${v === reviewBy ? ' selected' : ''}>${l}</option>`).join('')}</select></p>` : '')
      + `<div id="rv-rows">${reviewListHtml(rows)}</div>`;
  }
  sec.innerHTML = h;
  sec.onclick = e => reviewClick(e, sec, d, data);
  // Only the list is drawn again, so a review being written stays.
  const by = sec.querySelector('#rv-by'); if (by) by.onchange = () => { reviewBy = by.value; sec.querySelector('#rv-rows').innerHTML = reviewListHtml(rows); };
}
const reviewListHtml = rows => `<ol class="rv-list">${reviewSorted(rows, reviewBy).map((r, i) => reviewItem(r, i >= REVIEW_SHOW)).join('')}</ol>`
  + (rows.length > REVIEW_SHOW ? `<button type="button" class="btn quiet" id="rv-all" aria-expanded="false">Show all ${rows.length}</button>` : '');

// The score under the spot's name, as a link to the tile. Redrawn with the tile.
function reviewKind(score) {
  const kind = document.querySelector('#result .answer .kind'); if (!kind) return;
  kind.querySelectorAll('.rv-kind').forEach(x => x.remove());
  const line = reviewLine(score); if (!line) return;
  kind.insertAdjacentHTML('beforeend', `<span class="rv-kind">${kind.textContent.trim() ? ' · ' : ''}<a href="#reviews">${line}</a></span>`);
}

function reviewClick(e, sec, d, data) {
  const t = e.target.closest('button'); if (!t || !sec.contains(t)) return;
  if (t.id === 'rv-all') { reviewRest(sec.querySelectorAll('.rv[hidden]'), t); return; }
  if (t.id === 'rv-open') return reviewOpenForm(sec, d, data);
  if (t.dataset.first) return reviewOpenForm(sec, d, data, Number(t.dataset.first));
  if (t.classList.contains('rv-pic')) return reviewShow(t);
  if (t.dataset.report) return reviewReportForm(t, data);
  if (t.dataset.delete) {
    const p = t.parentElement;
    p.innerHTML = `<span class="rv-sure">Delete your review for good?</span> <button type="button" class="linkbtn small" data-sure="${rvEsc(t.dataset.delete)}">Delete it</button> <button type="button" class="linkbtn small" data-keep="1">Keep it</button>`;
    p.querySelector('[data-sure]').focus();
    return;
  }
  if (t.dataset.keep) return drawReviews(sec, d, data);
  if (t.dataset.sure) return reviewDelete(t, sec, d, data);
}

async function reviewDelete(t, sec, d, data) {
  const mine = reviewsNow(), r = mine.find(x => x.id === t.dataset.sure); if (!r) return;
  t.disabled = true;
  const say = (msg) => { const p = t.closest('.rv-acts'); if (p) p.textContent = msg; };
  try {
    const res = await fetch(data.submit + 'reviews/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: r.id, token: r.token }) });
    if (!res.ok) return say(res.status === 403 ? 'The review service did not accept this browser\'s key. Email hello@swimsignal.co.uk to have it deleted.' : 'It could not be deleted just now. Try again later.');
  } catch (err) { return say('It could not be deleted: check your connection and try again.'); }
  reviewsKeep(mine.map(x => (x.id === r.id ? { id: r.id, spot: r.spot, gone: true } : x)));
  drawReviews(sec, d, data, 'Your review is deleted. It leaves the site at its next update, within a few hours.');
  document.getElementById('rv-said')?.focus();
}

function reviewReportForm(t, data) {
  const p = t.parentElement, id = t.dataset.report, sel = `rv-why-${id}`;
  p.innerHTML = `<form class="rv-report"><label class="rv-q" for="${sel}">What is wrong with it?</label><select id="${sel}">`
    + REVIEW_REASONS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('') + '</select>'
    + '<span class="rv-send"><button type="submit" class="btn">Send report</button><button type="button" class="btn" data-keep="1">Cancel</button></span></form>';
  const f = p.querySelector('form'); f.querySelector('select').focus();
  f.onsubmit = async e => {
    e.preventDefault(); f.querySelector('[type=submit]').disabled = true;
    let ok = false;
    try { ok = (await fetch(data.submit + 'reviews/report', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, reason: f.querySelector('select').value }) })).ok; } catch (err) { ok = false; }
    p.textContent = ok ? 'Thanks. The review will be checked again.' : 'The report could not be sent. Email hello@swimsignal.co.uk instead.';
  };
}

// A photo at full size, over the page. One dialog, made the first time; Escape, the close button or a
// tap beside the photo closes it.
function reviewShow(b) {
  const src = `reviews/photos/${b.dataset.photo}.jpg`;
  if (!window.HTMLDialogElement) { window.open(src, '_blank', 'noopener'); return; }
  if (!reviewViewer) {
    reviewViewer = document.createElement('dialog'); reviewViewer.className = 'rv-view';
    reviewViewer.innerHTML = `<button type="button" class="rv-close" aria-label="Close the photo">${REVIEW_CLOSE}</button><figure><img alt=""><figcaption></figcaption></figure>`;
    reviewViewer.addEventListener('click', e => { if (e.target === reviewViewer || e.target.closest('.rv-close')) reviewViewer.close(); });
    reviewViewer.addEventListener('close', () => { reviewViewer.querySelector('img').removeAttribute('src'); });
    document.body.append(reviewViewer);
  }
  const img = reviewViewer.querySelector('img'), li = b.closest('.rv');
  img.width = Number(b.dataset.w) || 0; img.height = Number(b.dataset.h) || 0; img.src = src; img.alt = b.getAttribute('aria-label');
  reviewViewer.querySelector('figcaption').textContent = li ? li.querySelector('.rv-meta').textContent : '';
  reviewViewer.showModal();
}

// ------------------------------------------------------------------------------ writing one

function reviewFormHtml(asksStars) {
  const today = rvToday(), L = REVIEW_LIMITS;
  // data-keep-page: the page does not reload itself to fetch a newer forecast while this is open (index.html).
  return `<form class="rv-form" id="rv-form" novalidate data-keep-page>`
    + (asksStars ? '<fieldset class="rv-pick"><legend class="rv-q">How many stars for the place?</legend>'
      + '<p class="rv-hint" id="rv-pick-h">For access, facilities and your overall experience. Not for how clean the water was.</p><div class="rv-pick-row">'
      + [1, 2, 3, 4, 5].map(i => `<label><input type="radio" name="stars" value="${i}" aria-describedby="rv-pick-h"><svg width="36" height="36" viewBox="0 0 24 24" aria-hidden="true"><path d="${REVIEW_STAR}"/></svg><span class="sr">${i} star${i === 1 ? '' : 's'}</span></label>`).join('')
      + '<output id="rv-pick-n" aria-hidden="true"></output></div></fieldset>' : '')
    + '<fieldset><legend class="rv-q">Would you swim here again?</legend><div class="rv-choice">'
    + '<label><input type="radio" name="again" value="yes"><span>Yes</span></label><label><input type="radio" name="again" value="no"><span>No</span></label></div></fieldset>'
    + `<label class="rv-q" for="rv-swam">When did you swim here?</label><input type="date" id="rv-swam" name="swam_on" value="${today}" min="2000-01-01" max="${today}">`
    + `<label class="rv-q" for="rv-text">What was it like? <span class="rv-opt">Optional</span></label>`
    + `<textarea id="rv-text" name="text" rows="4" maxlength="${L.text}" placeholder="Getting in, parking, when it is quiet"></textarea><p class="rv-care" id="rv-care" role="status"></p>`
    + `<p class="rv-q" id="rv-ph">Photos <span class="rv-opt">Up to ${L.photos}, optional</span></p><ul class="rv-previews" id="rv-previews" aria-labelledby="rv-ph"></ul>`
    + '<label class="btn rv-add" id="rv-add"><input type="file" class="rv-file" id="rv-file" accept="image/*" multiple>Add photos</label>'
    + '<label class="rv-consent" id="rv-consent" hidden><input type="checkbox" name="consent" value="yes"><span>I took these photos, and anyone who can be recognised in them is happy for them to be online.</span></label>'
    + `<label class="rv-q" for="rv-name">Name to show <span class="rv-opt">Optional</span></label><input type="text" id="rv-name" name="name" maxlength="${L.name}" autocomplete="nickname" placeholder="A swimmer">`
    + '<div class="rv-hp" aria-hidden="true"><label>Leave this empty <input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>'
    + '<label class="rv-consent"><input type="checkbox" name="honest" value="yes"><span>I swam here myself, and nobody paid me or gave me anything for this review.</span></label>'
    + '<p class="rv-hint">Say what it was like to swim here, and leave out other people\'s names. Each review is checked before it appears: '
    + '<a href="terms.html#reviews">the review rules</a> · <a href="privacy.html#reviews">what happens to it</a>.</p>'
    + '<div class="rv-send"><button type="submit" class="btn primary">Send review</button><button type="button" class="btn" id="rv-cancel">Cancel</button></div>'
    + '<p class="rv-msg" id="rv-msg" role="status"></p></form>';
}

function reviewOpenForm(sec, d, data, first = 0) {
  const box = sec.querySelector('#rv-write'), asksStars = data.review_stars === true; box.innerHTML = reviewFormHtml(asksStars); box.classList.remove('rv-first');
  const f = box.querySelector('form'), msg = f.querySelector('#rv-msg'), file = f.querySelector('#rv-file'), list = f.querySelector('#rv-previews');
  const send = f.querySelector('[type=submit]'), photos = [];
  let busy = 0;
  const say = (text, bad = false) => { msg.textContent = text; msg.classList.toggle('bad', bad); };
  const drawPreviews = () => {
    list.innerHTML = photos.map((p, i) => `<li><img src="${p.url}" alt="Photo ${i + 1}"><button type="button" class="linkbtn small" data-drop="${i}">Remove</button></li>`).join('');
    f.querySelector('#rv-consent').hidden = !photos.length;
    f.querySelector('#rv-add').hidden = photos.length >= REVIEW_LIMITS.photos;
  };
  list.addEventListener('click', e => { const b = e.target.closest('[data-drop]'); if (!b) return;
    const [p] = photos.splice(Number(b.dataset.drop), 1); URL.revokeObjectURL(p.url); drawPreviews(); f.querySelector('#rv-file').focus(); });
  file.addEventListener('change', async () => {
    const files = [...file.files]; file.value = '';
    busy++; send.disabled = true; say('Getting the photos ready…');
    let note = '';
    for (const x of files) {
      if (photos.length >= REVIEW_LIMITS.photos) { note = `Up to ${REVIEW_LIMITS.photos} photos.`; break; }
      if (x.size > REVIEW_LIMITS.file) { note = 'A photo was too large to use.'; continue; }
      try { photos.push(await reviewShrink(x)); drawPreviews(); } catch (err) { note = 'A photo could not be read here. A JPEG or a PNG works anywhere.'; }
    }
    busy--; send.disabled = busy > 0; say(note, Boolean(note));
  });
  f.querySelector('#rv-cancel').addEventListener('click', () => { photos.forEach(p => URL.revokeObjectURL(p.url)); drawReviews(sec, d, data); sec.querySelector('#rv-open')?.focus(); });
  f.addEventListener('submit', async e => {
    e.preventDefault(); if (busy) return;
    const field = sel => f.querySelector(sel);
    const draft = { asksStars, stars: Number((field('input[name=stars]:checked') || {}).value) || null, honest: field('input[name=honest]').checked,
      again: (field('input[name=again]:checked') || {}).value, swam_on: field('#rv-swam').value, text: field('#rv-text').value.trim(),
      name: field('#rv-name').value.trim(), photos: photos.length, consent: field('input[name=consent]').checked };
    const problem = reviewProblem(draft);
    if (problem) { say(problem, true); return; }
    send.disabled = true; say('Sending…');
    const body = new FormData();
    for (const k of ['again', 'swam_on', 'text', 'name']) body.append(k, draft[k]);
    if (draft.stars) body.append('stars', draft.stars);
    body.append('spot', d.id); body.append('website', field('input[name=website]').value);
    if (photos.length) body.append('consent', 'yes');
    photos.forEach((p, n) => { body.append(`photo${n}`, p.full, `photo${n}.jpg`); body.append(`thumb${n}`, p.thumb, `thumb${n}.jpg`); });
    let res;
    try { res = await fetch(data.submit + 'reviews', { method: 'POST', body }); } catch (err) { res = null; }
    if (!res || !res.ok) {
      const why = !res ? 'Your review could not be sent. Check your connection and try again.'
        : res.status === 429 ? 'Too many reviews from this connection today. Try again tomorrow.'
        : res.status === 413 ? 'The photos are too large together. Try fewer.'
        : res.status === 400 || res.status === 503 ? (t => `${t.charAt(0).toUpperCase()}${t.slice(1)}.`)((await res.text()).trim())
        : 'The review service did not answer. Try again later.';
      send.disabled = false; say(why, true); return;
    }
    const { id, token } = await res.json();
    const kept = reviewsKeep([...reviewsNow(), { id, token, spot: d.id, ...(draft.stars ? { stars: draft.stars } : {}), again: draft.again === 'yes', swam_on: draft.swam_on, text: draft.text,
      name: draft.name, photos: photos.length, sent_at: new Date().toISOString() }]);
    photos.forEach(p => URL.revokeObjectURL(p.url));
    if (typeof draftForget === 'function') draftForget(f, d.id);
    drawReviews(sec, d, data, kept ? 'Thanks. Your review appears here once it has been checked, usually within a day or two.'
      : 'Thanks. Your review appears here once it has been checked. This browser is not keeping site data, so it cannot show you the review while it waits.');
    document.getElementById('rv-said')?.focus();
  });
  if (typeof draftTrack === 'function') draftTrack(f, d.id);
  keepFieldsSeen(f);
  const pick = [...f.querySelectorAll('input[name=stars]')], n = f.querySelector('#rv-pick-n'), text = f.querySelector('#rv-text'), care = f.querySelector('#rv-care');
  if (first && pick[first - 1]) pick[first - 1].checked = true;
  const drawPick = () => { const on = pick.find(x => x.checked); if (n) n.textContent = on ? `${on.value} of 5` : ''; };
  const drawCare = () => { const said = reviewCare(text.value); if (care.textContent !== said) care.textContent = said; };
  pick.forEach(x => x.addEventListener('change', drawPick)); text.addEventListener('input', drawCare); drawPick(); drawCare();
  (pick.find(x => x.checked) || pick[0] || f.querySelector('input[name=again]')).focus();
}

// How far to scroll so that a field stands clear of a phone's keyboard: its foot 16 px above it, but its top never under
// the bar. In Safari on an iPhone the keyboard covered "What was it like?" until something was typed (22 December 2026).
// `rect` and `view` are both measured from the same top. 0 where it is in view already.
function fieldScroll(rect, view, bar = 72) {
  const over = rect.bottom + 16 - (view.offsetTop + view.height);
  return over > 0 ? Math.round(Math.max(0, Math.min(over, rect.top - view.offsetTop - bar))) : 0;
}
// Safari jumps the page about while its keyboard opens, and slides the site's tabs above it late or not at all. So this waits
// until the page has been still for a moment, always leaves room for the tabs, and stops once a finger moves the page.
function keepFieldsSeen(form) {
  const view = window.visualViewport; if (!view) return;
  let wait = 0, left = 3, tall = view.height;
  const see = () => { const el = document.activeElement;
    if (!left || !form.contains(el) || !el.matches('textarea, input[type=text]')) return;
    const tabs = document.querySelector('.tabbar, .phone-nav');
    // Where the visible part starts in a rect's own measure: 0 in Safari, which measures from it already.
    const by = fieldScroll(el.getBoundingClientRect(), { offsetTop: view.pageTop - window.scrollY, height: view.height - (tabs ? tabs.offsetHeight : 0) });
    if (by) { left--; window.scrollBy(0, by); } };
  const soon = () => { clearTimeout(wait); if (left) wait = setTimeout(see, 250); };
  const leave = () => { left = 0; clearTimeout(wait); };
  const on = () => {
    if (!form.isConnected) { clearTimeout(wait); ['resize', 'scroll'].forEach(k => view.removeEventListener(k, on)); removeEventListener('touchmove', leave); return; }
    if (Math.abs(view.height - tall) > 100) { tall = view.height; left = 3; }   // a keyboard, not the browser's own bar
    soon(); };
  ['resize', 'scroll'].forEach(k => view.addEventListener(k, on));
  form.addEventListener('focusin', () => { left = 3; soon(); });
  addEventListener('touchmove', leave, { passive: true });
}

// A photo made ready on the device: decoded the right way up, shrunk to 1280 px on its long side and
// a 240 px thumbnail, and saved again as JPEG from a canvas, which leaves out the camera's location
// and every other detail it recorded. The service strips any that a different client sends.
async function reviewShrink(file) {
  const src = await reviewDecode(file);
  let big, small;
  try { big = reviewCanvas(src, ...reviewFit(...rvSize(src), REVIEW_LIMITS.side)); } finally { if (src.close) src.close(); }
  try {
    small = reviewCanvas(big, ...reviewThumb(big.width, big.height));
    const full = await reviewBlob(big, 0.82), thumb = await reviewBlob(small, 0.78);
    return { full, thumb, url: URL.createObjectURL(thumb) };
  } finally { rvFree(big); rvFree(small); }
}
const rvFree = c => { if (c) { c.width = 0; c.height = 0; } };   // Safari keeps a canvas's memory until it shrinks
const reviewBlob = (c, quality) => new Promise((ok, no) => c.toBlob(b => (b ? ok(b) : no(new Error('the photo could not be saved'))), 'image/jpeg', quality));
const rvSize = src => [src.naturalWidth || src.width, src.naturalHeight || src.height];   // an <img>, or an ImageBitmap
async function reviewDecode(file) {
  if (window.createImageBitmap) { try { return await createImageBitmap(file, { imageOrientation: 'from-image' }); } catch (e) { /* the <img> below */ } }
  const url = URL.createObjectURL(file), img = new Image();
  try { img.src = url; await img.decode(); return img; } finally { setTimeout(() => URL.revokeObjectURL(url), 0); }
}
// Halving until within twice the size, then the last step: a single big step looks jagged in Safari.
// Each step's canvas is let go once the next is drawn, so at most two are held.
function reviewCanvas(src, w, h) {
  let cur = src, [cw, ch] = rvSize(src);
  while (cw / 2 >= w && ch / 2 >= h) {
    const c = document.createElement('canvas'); c.width = Math.round(cw / 2); c.height = Math.round(ch / 2);
    c.getContext('2d').drawImage(cur, 0, 0, c.width, c.height);
    if (cur !== src) rvFree(cur);
    cur = c; cw = c.width; ch = c.height;
  }
  const out = document.createElement('canvas'); out.width = w; out.height = h;
  const g = out.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(cur, 0, 0, w, h);
  if (cur !== src) rvFree(cur);
  return out;
}

if (typeof module === 'object' && module.exports) {
  module.exports = { REVIEW_MIN, REVIEW_LIMITS, REVIEW_CLAIM, reviewStars, starsHtml, reviewHeadline, reviewSorted, reviewCare, fieldScroll, keepFieldsSeen, reviewRest, reviewScore, reviewSentence, reviewLine, reviewFit, reviewThumb, reviewProblem, reviewsMine, reviewRows, drawReviewsOwn, reviewsTidy, reviewsEmpty, reviewItem, reviewable, rvToday };
}
