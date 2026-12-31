// The moderation page, /moderate: every review waiting to be published, every reported one, and
// the latest published, each with Publish, Keep or Delete; then the same for quick notes on a visit,
// where a note of suspected pollution or algae can also be verified; then, once the illness table exists,
// reports of illness as batches (one spot, one day), which can be deleted whole, and the reports per spot
// and day of swimming to download; then, once their table exists, partners' files of water-sample results, to
// download, accept or delete, never to publish. It is served by the Worker, so the
// queue it reads (/admin/queue) is on its own origin; it borrows the site's stylesheet and fonts
// for its look. The admin token is pasted once and kept in this browser's local storage. Review
// text is only ever set as text (textContent), never as markup, and the Content-Security-Policy
// (index.js, moderateShell) allows no inline script, so a review cannot run code on this page.

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
const MARK = '<svg viewBox="0 0 512 512" aria-hidden="true"><rect width="512" height="512" fill="#0f5a61"/>'
  + '<path d="M430-20C330 110 470 230 300 290S110 380 190 540" fill="none" stroke="#5CC2B5" stroke-width="70" stroke-linecap="round"/>'
  + '<circle cx="318" cy="138" r="38" fill="#F08A4B"/><circle cx="165" cy="358" r="46" fill="none" stroke="#fff" stroke-width="22"/></svg>';

export function moderatePage(site) {
  const s = esc(site);
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Reviews to check · SwimSignal</title>
<meta name="robots" content="noindex">
<meta name="theme-color" content="#3d5b5d">
<link rel="stylesheet" href="${s}page.css">
<link rel="stylesheet" href="/moderate.css">
</head><body data-site="${s}">
<header class="top"><a class="brand" href="${s}">${MARK}SwimSignal</a><nav aria-label="Site"><a href="/moderate" aria-current="page">Reviews</a></nav></header>
<main class="doc">
<h1>Reviews to check</h1>
<p class="lead">Each review waits here until you publish it. A published review reaches the site at its next build.</p>
<details class="fold"><summary>What to publish</summary>
<ul>
<li>Publish a review that says what it was like to swim at the spot, good or bad.</li>
<li>Delete one about something else, or one that is abusive, advertises, or names or identifies another person.</li>
<li>Delete one that accuses a named person or business of something, a crime or a pollution incident say: that is for the Environment Agency or the police, not a review.</li>
<li>Delete one with a photo in which someone can be recognised, unless it is plainly the sender, and any in which a child can be.</li>
<li>Stars rate the place, never the water. Delete a review that tells people the water is clean or safe, or that it made someone ill: one swimmer cannot know either. The ones that may say so are marked.</li>
<li>Never turn a review down for being critical or for giving few stars. The site says it does not.</li>
<li>Delete one you have good reason to think is fake, paid for, or written by someone with an interest in the place. Several alike in a day for one spot is a sign.</li>
<li>A review is published or deleted whole: there is no editing.</li>
</ul></details>
<details class="fold"><summary>Notes on a visit</summary>
<ul>
<li>A note of ticks alone is published as it arrives. One with words or a photo waits here. Each ends by itself after a few days, or two weeks for closures and a month for damage and signs, unless someone confirms it.</li>
<li>Publish words that say what the spot was like that day. Delete words that blame a named person or business: the tick says what was seen, and that is enough.</li>
<li>"Not like this any more" is a report: delete the note if you can tell it is out of date, otherwise keep it and let it end.</li>
<li>Verify suspected pollution or algae only when an official source confirms it, an Environment Agency notice or a sign by the local council say, and name that source. Until then the page calls it what one swimmer saw.</li>
</ul></details>
<details class="fold" id="illness-rules" hidden><summary>Illness reports</summary>
<ul>
<li>No report is shown on its own, so none waits for you: the site shows only a spot's counts, from five, and a report counts from the day after it arrives. Today's are listed here before anyone else can see them.</li>
<li>Delete a batch, every report for one spot on one day, when it looks like one person or a script: many for one spot in one day, most of them alike, with nothing in the forecast or the news to explain it.</li>
<li>The CSV has the reports per spot and day of swimming, to test the forecast against. A row in it can be one person's health: keep it on this computer, and delete it when the test is done.</li>
<li>Each report is deleted 400 days after it arrived. Reports hold no name, words, time of day or address, so you cannot tell who sent one; someone who asks to have theirs deleted can give the spot and the day they swam.</li>
</ul></details>
<details class="fold" id="partner-rules" hidden><summary>Partner files</summary>
<ul>
<li>Nothing here is published, by you or by the Worker. A file waits until you download it, check it and agree the permissions with the partner in writing.</li>
<li>Check it on your computer with the samples intake: <code>uv run python scripts/add_samples.py --supplier NAME --received DAY --dry-run FILE.csv</code> (samples/README.md). Every error must be fixed by the partner, not by you: reply with its lines.</li>
<li>Before any result is used: confirm by email what the file's <code>publish</code>, <code>evaluate</code> and <code>evaluate_use</code> say, row by row. A <code>holdout</code> result needs an agreement dated before it was sampled; anything else is <code>exploratory</code>.</li>
<li>Accept once add_samples.py has kept it in the private folder. Every file, with the sender's name and email, is deleted 90 days after it arrived, accepted or not; delete one sooner when it is done with.</li>
<li>The email address is personal data. Use it to reply about this file, and for nothing else.</li>
</ul></details>
<form id="signin" class="panel" hidden>
<label for="token">Admin token</label>
<input id="token" type="password" autocomplete="current-password" required>
<p class="hint">The ADMIN_TOKEN secret set with wrangler. This browser keeps it until you choose to forget it.</p>
<div class="actions"><button class="btn primary" type="submit">Open the queue</button></div>
</form>
<p id="msg" role="status"></p>
<div id="queue" hidden>
<p id="storage" role="status"></p>
<h2>Waiting <span class="muted" id="n-pending"></span></h2><ol class="mq-list" id="pending"></ol>
<h2>Reported <span class="muted" id="n-reported"></span></h2><ol class="mq-list" id="reported"></ol>
<h2>Published <span class="muted" id="n-published"></span></h2>
<label for="find">Find one, to delete it on request</label>
<input type="search" id="find" placeholder="A spot, a name or words from it" autocomplete="off">
<p class="hint">The newest 500 are listed. README.md says how to delete an older one by its id.</p>
<ol class="mq-list" id="published"></ol>
<h2>Notes waiting <span class="muted" id="n-vpending"></span></h2><ol class="mq-list" id="vpending"></ol>
<h2>Notes reported <span class="muted" id="n-vreported"></span></h2><ol class="mq-list" id="vreported"></ol>
<h2>Notes published <span class="muted" id="n-vpublished"></span></h2><ol class="mq-list" id="vpublished"></ol>
<section id="illness" hidden>
<h2>Illness reports <span class="muted" id="n-illness"></span></h2>
<p id="illness-state"></p>
<ol class="mq-list" id="illness-batches"></ol>
<div class="actions"><button type="button" class="btn" id="illness-csv">Download the reports per spot and day of swimming (CSV)</button></div>
</section>
<section id="partners" hidden>
<h2>Partner files <span class="muted" id="n-partners"></span></h2>
<p id="partners-state"></p>
<ol class="mq-list" id="partner-files"></ol>
</section>
<div class="actions"><button type="button" class="btn" id="reload">Check again</button><button type="button" class="btn" id="signout">Forget the token on this device</button></div>
</div>
</main>
<script src="/moderate.js"></script>
</body></html>
`;
}

export const MODERATE_CSS = `/* The moderation page, on the site's own page.css (tokens, header, prose, buttons). */
ol.mq-list { list-style: none; padding: 0; margin: 0; }
.mq { margin: 12px 0 0; }
.mq-head { margin: 0; font: 600 var(--fs-head)/1.25 var(--font-display); }
.mq-v { margin: 6px 0 0; font-weight: 700; }
.mq-meta { margin: 2px 0 0; font-size: var(--fs-note); color: var(--muted); }
.mq-text { margin: 10px 0 0; white-space: pre-line; overflow-wrap: anywhere; }
.mq-pics { display: flex; flex-wrap: wrap; gap: 8px; margin: 12px 0 0; }
.mq-pic { padding: 0; border: 0; background: none; border-radius: var(--radius); cursor: zoom-in; }
.mq-pic img { display: block; width: 120px; height: 120px; object-fit: cover; border-radius: var(--radius); }
.mq-full { display: block; max-width: 100%; height: auto; border-radius: var(--radius); }
.mq-reports { margin: 10px 0 0; font-size: var(--fs-note); font-weight: 600; }
.mq-verify { display: flex; flex-wrap: wrap; gap: 8px; align-items: end; margin: 12px 0 0; }
.mq-verify label { flex-basis: 100%; }
.mq-verify input { flex: 1 1 240px; }
#illness-state { margin: 12px 0 0; }
#msg:empty { display: none; }
`;

// The page's script. A plain string: it runs in the browser, not in the Worker. No template
// placeholders inside it, so it is the same text whatever the Worker's settings.
export const MODERATE_JS = String.raw`'use strict';
const KEY = 'swimsignal.reviews.admin';
const SITE = document.body.dataset.site;
const $ = (id) => document.getElementById(id);
const REASONS = { 'not-about-spot': 'not about this spot', rude: 'rude or hateful', person: 'shows or names someone', spam: 'spam or advertising', other: 'something else',
  'not-now': 'not like this any more' };
// The ticks, as the site words them (src/dipcast/site/visits.js).
const KINDS = { pollution: 'Suspected pollution', algae: 'Suspected algae', steps: 'Entry steps or path damaged', access: 'Way in closed or blocked',
  rough: 'Rough or fast water', sign: 'New warning sign', 'parking-closed': 'Car park closed', 'parking-full': 'Car park full', busy: 'Very busy',
  jellyfish: 'Jellyfish', shallow: 'Too shallow to swim', temp: 'Temperature measured', swam: 'Swam', paddled: 'Paddled', looked: 'Visited, did not get in', murky: 'Water looked brown or murky',
  quiet: 'Quiet', clear: 'Water looked clear', good: 'Good swim, no problems', wildlife: 'Wildlife seen' };
// The kinds of symptom, short (src/dipcast/site/illness.js has the form's words).
const SYMPTOMS = { gut: 'stomach or gut', ear: 'ear', eye: 'eye', skin: 'skin', other: 'other' };
const names = {};
let token = '';
try { token = localStorage.getItem(KEY) || ''; } catch (e) { token = ''; }

const say = (text) => { $('msg').textContent = text; };
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text !== undefined) n.textContent = text; return n; };
const day = (iso) => new Date(iso.length === 10 ? iso + 'T12:00:00' : iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });

function forget(message) {
  token = '';
  try { localStorage.removeItem(KEY); } catch (e) { /* nothing kept */ }
  $('queue').hidden = true; $('signin').hidden = false; say(message || '');
}

async function api(path, init) {
  init = init || {};
  const res = await fetch(path, Object.assign({}, init, { headers: Object.assign({ Authorization: 'Bearer ' + token }, init.headers || {}) }));
  if (res.status === 401) { forget('That token was not accepted. Paste it again.'); throw new Error('not signed in'); }
  if (!res.ok) throw new Error(res.status + ' ' + (await res.text()));
  return res;
}

async function photo(r, n, box) {
  const slot = el('span'); box.append(slot);
  try {
    const thumb = URL.createObjectURL(await (await api('/photos/' + r.id + '-' + n + '-t.jpg')).blob());
    const b = el('button', 'mq-pic'); b.type = 'button'; b.title = 'Show at full size';
    const img = el('img'); img.src = thumb; img.alt = 'Photo ' + (n + 1); b.append(img);
    b.addEventListener('click', async () => {
      const full = el('img', 'mq-full'); full.alt = 'Photo ' + (n + 1) + ', full size';
      full.src = URL.createObjectURL(await (await api('/photos/' + r.id + '-' + n + '.jpg')).blob());
      b.replaceWith(full);
    });
    slot.replaceWith(b);
  } catch (e) { slot.replaceWith(el('span', 'mq-meta', 'Photo ' + (n + 1) + ' could not be loaded.')); }
}

async function act(r, action, li, b, extra) {
  if (action === 'delete' && !confirm('Delete this ' + (r.kinds ? 'note' : 'review') + ' and its photos for good?')) return;
  b.disabled = true;
  try {
    await api('/admin/decide', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.assign({ id: r.id, action: action }, extra || {})) });
    li.replaceChildren(el('p', 'mq-meta', action === 'publish' ? 'Published. It reaches the site at its next build.'
      : action === 'keep' ? 'Kept, and its reports cleared.' : action === 'verify' ? (extra.source ? 'Verified: ' + extra.source + '. The site says so at its next build.'
      : 'No longer verified.') : 'Deleted, with its photos.'));
  } catch (e) { b.disabled = false; say('Not done: ' + e.message); }
}

// A note on a visit: its ticks, the day, its words and photo, and for pollution or algae a box to verify it.
function vcard(v, kind) {
  const li = el('li', 'panel mq');
  const head = el('p', 'mq-head'), a = el('a', null, names[v.spot] || v.spot);
  a.href = SITE + 'spot/' + encodeURIComponent(v.spot) + '/'; a.target = '_blank'; a.rel = 'noopener';
  head.append(a); li.append(head);
  li.append(el('p', 'mq-v', v.kinds.map((k) => k === 'temp' ? v.temp + ' °C measured' : KINDS[k] || k).join(' · ')));
  li.append(el('p', 'mq-meta', 'Seen ' + day(v.seen_on) + (v.part ? ' (' + v.part + ')' : '') + ' · sent ' + day(v.created_at) + ' · shown until ' + day(v.until)
    + (v.confirmations ? ' · confirmed ' + v.confirmations + (v.confirmations === 1 ? ' time' : ' times') + ', last ' + day(v.confirmed_on) : '')
    + (v.verified ? ' · verified: ' + v.verified : '')));
  if (v.text) li.append(el('p', 'mq-text', v.text));
  if (v.photos.length) { const box = el('div', 'mq-pics'); li.append(box); photo(v, 0, box); }
  // A wildlife note always waits for you (rules.js, VISIT_KINDS.wildlife). Publish it only if it gives no nest, den, holt,
  // sett or roost, no breeding site, and nothing that would send people looking for a protected species.
  if (v.kinds.includes('wildlife')) li.append(el('p', v.check ? 'mq-reports' : 'mq-meta', v.check
    ? 'Check before publishing: these words may point to a nest, den or roost, or to a protected species. Delete it if they do.'
    : 'Wildlife note: publish only if it gives no nest, den or roost and sends no one looking for a protected species.'));
  if (kind === 'reported') li.append(el('p', 'mq-reports', 'Reported as ' + v.reasons.map((x) => REASONS[x] || x).join(', ')));
  const acts = el('div', 'actions');
  const button = (label, action, primary) => {
    const b = el('button', 'btn' + (primary ? ' primary' : ''), label); b.type = 'button';
    b.addEventListener('click', () => act(v, action, li, b)); acts.append(b);
  };
  if (kind === 'pending') { button('Publish', 'publish', true); button('Delete', 'delete'); }
  else if (kind === 'reported') { button('Keep it', 'keep', true); button('Delete', 'delete'); }
  else button('Delete', 'delete');
  li.append(acts);
  if (kind !== 'pending' && v.kinds.some((k) => k === 'pollution' || k === 'algae')) {
    const f = el('form', 'mq-verify'), id = 'verify-' + v.id;
    const lab = el('label', null, v.verified ? 'Verified by (empty it to unverify)' : 'Verify it: the official source that confirms it'); lab.htmlFor = id;
    const input = el('input'); input.id = id; input.type = 'text'; input.maxLength = 120; input.value = v.verified || '';
    input.placeholder = 'Environment Agency notice, 3 Oct';
    const b = el('button', 'btn', v.verified ? 'Save' : 'Verify'); b.type = 'submit';
    f.append(lab, input, b);
    f.addEventListener('submit', (e) => { e.preventDefault(); act(v, 'verify', li, b, { source: input.value.trim() }); });
    li.append(f);
  }
  return li;
}

function card(r, kind) {
  const li = el('li', 'panel mq');
  const head = el('p', 'mq-head'), a = el('a', null, names[r.spot] || r.spot);
  a.href = SITE + 'spot/' + encodeURIComponent(r.spot) + '/'; a.target = '_blank'; a.rel = 'noopener';
  head.append(a); li.append(head);
  li.append(el('p', 'mq-v', (r.stars ? r.stars + ' of 5 stars for the place · ' : '') + (r.again ? 'Would swim here again' : 'Would not swim here again')));
  li.append(el('p', 'mq-meta', (r.name ? 'Shown as ' + r.name : 'No name given') + ' · swam ' + day(r.swam_on) + ' · sent ' + day(r.created_at)
    + (r.published_at ? ' · published ' + day(r.published_at) : '')));
  li.append(r.text ? el('p', 'mq-text', r.text) : el('p', 'mq-meta', 'No words.'));
  if (r.photos.length) { const box = el('div', 'mq-pics'); li.append(box); r.photos.forEach((_, n) => photo(r, n, box)); }
  if (r.check) li.append(el('p', 'mq-reports', 'May say the water was clean or safe, or made someone ill: read it for that before publishing.'));
  if (kind === 'reported') li.append(el('p', 'mq-reports', 'Reported as ' + r.reasons.map((x) => REASONS[x] || x).join(', ')));
  const acts = el('div', 'actions');
  const button = (label, action, primary) => {
    const b = el('button', 'btn' + (primary ? ' primary' : ''), label); b.type = 'button';
    b.addEventListener('click', () => act(r, action, li, b)); acts.append(b);
  };
  if (kind === 'pending') { button('Publish', 'publish', true); button('Delete', 'delete'); }
  else if (kind === 'reported') { button('Keep it', 'keep', true); button('Delete', 'delete'); }
  else button('Delete', 'delete');
  li.append(acts);
  return li;
}

// Illness reports: one card a batch, the reports for one spot that arrived on one day, with the mix of
// symptoms and how many of them differ, and a button to delete the batch whole.
function illcard(b, today) {
  const li = el('li', 'panel mq');
  const head = el('p', 'mq-head'), a = el('a', null, names[b.spot] || b.spot);
  a.href = SITE + 'spot/' + encodeURIComponent(b.spot) + '/'; a.target = '_blank'; a.rel = 'noopener';
  head.append(a); li.append(head);
  li.append(el('p', 'mq-v', b.n + (b.n === 1 ? ' report' : ' reports') + ', arrived ' + day(b.received_on)
    + (b.received_on === today ? ': not counted on the site until tomorrow' : '')));
  const mix = Object.keys(SYMPTOMS).filter((k) => b[k]).map((k) => SYMPTOMS[k] + ' ' + b[k]).join(', ');
  li.append(el('p', 'mq-meta', 'Symptoms: ' + mix + (b.n === 1 ? '' : ' · swims on ' + b.days + (b.days === 1 ? ' day' : ' different days')
    + ' · ' + (b.kinds === 1 ? 'all alike' : b.kinds + ' different reports'))));
  const acts = el('div', 'actions'), btn = el('button', 'btn', b.n === 1 ? 'Delete it' : 'Delete these ' + b.n);
  btn.type = 'button';
  btn.addEventListener('click', async () => {
    if (!confirm('Delete the ' + b.n + (b.n === 1 ? ' report' : ' reports') + ' for ' + (names[b.spot] || b.spot) + ' that arrived on ' + day(b.received_on) + ', for good?')) return;
    btn.disabled = true;
    try {
      const r = await (await api('/admin/illness/delete', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ spot: b.spot, received_on: b.received_on }) })).json();
      li.replaceChildren(el('p', 'mq-meta', 'Deleted ' + r.deleted + (r.deleted === 1 ? ' report.' : ' reports.') + ' The counts change at the next build.'));
    } catch (e) { btn.disabled = false; say('Not done: ' + e.message); }
  });
  acts.append(btn); li.append(acts);
  return li;
}

// The state, what the site shows, and the batches of the last 30 days. Hidden before the migration.
function fillIllness(ill) {
  $('illness').hidden = !ill; $('illness-rules').hidden = !ill;
  if (!ill) return;
  const shown = Object.entries(ill.shown || {});
  $('n-illness').textContent = '(' + ill.held + ' held)';
  $('illness-state').textContent = (ill.on ? 'On. ' : 'Off: the site has no form. ') + ill.held + (ill.held === 1 ? ' report is' : ' reports are')
    + ' held, ' + ill.arrived_today + ' of them from today. '
    + (shown.length ? 'The site shows counts for ' + shown.map(([id, c]) => (names[id] || id) + ' ('
      + (c.d30 === null ? 'fewer than ' + ill.min : c.d30) + ' in 30 days, ' + c.d365 + ' in 12 months)').join(', ') + '.'
      : 'No spot has ' + ill.min + ' reports in 12 months, so the site shows no counts.');
  $('illness-batches').replaceChildren(...(ill.batches.length ? ill.batches.map((b) => illcard(b, ill.day))
    : [el('li', 'mq-meta', 'No reports in the last 30 days.')]));
}

// The CSV, fetched with the token and handed to the browser as a download: a plain link could not send it.
$('illness-csv').addEventListener('click', async () => {
  try {
    const res = await api('/admin/illness.csv'), url = URL.createObjectURL(await res.blob());
    const a = el('a');
    a.href = url; a.download = (/filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') || '') || [])[1] || 'illness.csv';
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (e) { say('The CSV could not be downloaded: ' + e.message); }
});

// A partner's file: who sent it and how to reply, what it holds, and Download, Accept and Delete. The sender's
// words are text only, as a review's are.
function partnerCard(f) {
  const li = el('li', 'panel mq');
  li.append(el('p', 'mq-head', f.organisation));
  li.append(el('p', 'mq-v', f.rows + (f.rows === 1 ? ' sample' : ' samples') + ' from ' + f.supplier
    + (f.first_day ? ', sampled ' + day(f.first_day) + (f.last_day && f.last_day !== f.first_day ? ' to ' + day(f.last_day) : '') : '')));
  li.append(el('p', 'mq-meta', (f.contact_name ? f.contact_name + ', ' : '') + f.email + ' · ' + f.filename + ' · arrived ' + day(f.created_at)
    + (f.status === 'accepted' ? ' · accepted ' + day(f.decided_at) : '') + ' · SHA-256 ' + f.sha256.slice(0, 12)));
  if (f.message) li.append(el('p', 'mq-text', f.message));
  const acts = el('div', 'actions');
  const button = (label, run) => { const b = el('button', 'btn', label); b.type = 'button'; b.addEventListener('click', () => run(b)); acts.append(b); };
  button('Download the file', async () => {
    try {
      const res = await api('/admin/partners/' + f.id + '.csv'), url = URL.createObjectURL(await res.blob());
      const a = el('a');
      a.href = url; a.download = (/filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') || '') || [])[1] || 'partner.csv';
      document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { say('The file could not be downloaded: ' + e.message); }
  });
  const decide = async (b, action) => {
    if (action === 'delete' && !confirm('Delete this file, and the sender\'s name and email with it, for good?')) return;
    b.disabled = true;
    try {
      await api('/admin/partners/decide', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: f.id, action: action }) });
      li.replaceChildren(el('p', 'mq-meta', action === 'accept' ? 'Accepted. It is deleted here ' + PARTNER_DAYS + ' days after it arrived.' : 'Deleted.'));
    } catch (e) { b.disabled = false; say('Not done: ' + e.message); }
  };
  if (f.status === 'pending') button('Accept: checked and kept privately', (b) => decide(b, 'accept'));
  button('Delete', (b) => decide(b, 'delete'));
  li.append(acts);
  return li;
}
let PARTNER_DAYS = 90;
function fillPartners(p) {
  $('partners').hidden = !p; $('partner-rules').hidden = !p;
  if (!p) return;
  PARTNER_DAYS = p.keep_days;
  const all = p.pending.concat(p.accepted);
  $('n-partners').textContent = '(' + p.pending.length + ' waiting, ' + p.accepted.length + ' accepted)';
  $('partners-state').textContent = (p.on ? 'On: the partner page takes files. ' : 'Off: the partner page takes no files. ')
    + 'Each file is deleted ' + p.keep_days + ' days after it arrived.';
  $('partner-files').replaceChildren(...(all.length ? all.map(partnerCard) : [el('li', 'mq-meta', 'No files held.')]));
}

function fill(id, list, kind, empty, make) {
  $('n-' + id).textContent = '(' + list.length + ')';
  $(id).replaceChildren(...(list.length ? list.map((r) => (make || card)(r, kind)) : [el('li', 'mq-meta', empty)]));
}

async function load() {
  $('signin').hidden = true; say('Loading…');
  try {
    const q = await (await api('/admin/queue')).json();
    const s = q.summary.storage;
    $('storage').textContent = 'Photos: ' + (s.bytes / 1e6).toFixed(1) + ' MB of the ' + (s.limit_bytes / 1e6).toFixed(0) + ' MB budget.'
      + (s.level === 'normal' ? '' : ' Storage is getting full. Make room before accepting more photos.')
      + (s.cleanup_pending ? ' ' + s.cleanup_pending + ' photo batches are waiting for automatic cleanup.' : '')
      + (s.estimated_reviews ? ' Older photos are counted at their maximum size.' : '');
    const todo = q.summary.pending + q.summary.reported + (q.summary.visits_pending || 0) + (q.summary.visits_reported || 0)
      + (q.partners ? q.partners.pending.length : 0);
    document.title = (todo ? '(' + todo + ') ' : '') + 'Reviews to check · SwimSignal';
    fill('pending', q.pending, 'pending', 'Nothing waiting.');
    fill('reported', q.reported, 'reported', 'Nothing reported.');
    fill('published', q.published, 'published', 'Nothing published yet.');
    const v = q.visits || { pending: [], reported: [], published: [] };
    fill('vpending', v.pending, 'pending', 'No notes waiting.', vcard);
    fill('vreported', v.reported, 'reported', 'No notes reported.', vcard);
    fill('vpublished', v.published, 'published', 'No notes showing.', vcard);
    fillIllness(q.illness || null);
    fillPartners(q.partners || null);
    $('find').value = '';
    $('queue').hidden = false; say('');
  } catch (e) { if (token) say('The queue could not be loaded: ' + e.message); }
}

$('signin').addEventListener('submit', (e) => {
  e.preventDefault(); token = $('token').value.trim(); if (!token) return;
  try { localStorage.setItem(KEY, token); } catch (e2) { /* kept for this visit only */ }
  $('token').value = ''; load();
});
$('signout').addEventListener('click', () => forget('The token is forgotten on this device.'));
$('reload').addEventListener('click', load);
// The published list, narrowed to the cards whose words include what is typed.
$('find').addEventListener('input', () => {
  const q = $('find').value.trim().toLowerCase();
  for (const li of $('published').children) li.hidden = Boolean(q) && !li.textContent.toLowerCase().includes(q);
});
// The spots' names, from the site's alerts file (small: a name and a level a spot); ids without.
fetch(SITE + 'data/alerts.json').then((r) => r.json()).then((d) => { for (const [id, s] of Object.entries(d.spots || {})) names[id] = s.name; })
  .catch(() => {}).finally(() => { if (token) load(); else forget(''); });
`;
