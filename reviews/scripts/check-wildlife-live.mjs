// A live check of wildlife notes after `npx wrangler deploy` (README, "Wildlife notes"). Run from this folder:
//
//   node scripts/check-wildlife-live.mjs
//
// It sends one note, clearly marked as a test, to a spot id no page uses (`swimsignal-test-check`), so even a mistaken
// publish would show on no page. It checks that the Worker lists the wildlife tick, refuses a wildlife tick with no
// words, holds the test note (not in /published), then deletes it with the note's own key, as a sender would.
// Between the hold and the delete it waits for you to look at /moderate, unless you pass --no-pause: the test card
// should carry "Check before publishing" (its words name a kingfisher nest). Do not publish it.
//
// It needs no secret: it uses only the public routes the site's form uses. If REVIEWS_ADMIN_TOKEN is already set in
// your shell (the token you use on /moderate), it also reads the moderation queue and checks the test card's flag
// itself; the token is sent only to the Worker and never printed.
import { createInterface } from 'node:readline/promises';

const BASE = process.env.REVIEWS_URL || 'https://swimsignal-reviews.swimsignal-push.workers.dev';
const ORIGIN = 'https://swimsignal.co.uk';
const SPOT = 'swimsignal-test-check';
const TEXT = 'SWIMSIGNAL TEST, an automated check: do not publish, delete. Saw a kingfisher nest.';
const pause = !process.argv.includes('--no-pause');

const london = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London' }).format(new Date());
const fail = (msg) => { console.error(`FAIL: ${msg}`); process.exitCode = 1; };
const ok = (msg) => console.log(`ok: ${msg}`);

async function published() {
  const r = await fetch(`${BASE}/published`);
  if (!r.ok) throw new Error(`/published answered ${r.status}`);
  return r.json();
}

function form(text) {
  const f = new FormData();
  f.append('spot', SPOT);
  f.append('kind', 'wildlife');
  f.append('seen_on', london());
  if (text) f.append('text', text);
  return f;
}

async function send(text) {
  const r = await fetch(`${BASE}/visits`, { method: 'POST', headers: { Origin: ORIGIN }, body: form(text) });
  return { status: r.status, body: await r.json().catch(() => null) };
}

const before = await published();
if (!(before.visit_kinds || []).includes('wildlife')) {
  fail('/published does not list "wildlife" in visit_kinds: the new Worker is not deployed');
  process.exit();
}
ok('/published lists the wildlife tick');

const bare = await send('');
if (bare.status === 400) ok('a wildlife tick with no words is refused (400)');
else fail(`a wildlife tick with no words answered ${bare.status}`);

const sent = await send(TEXT);
if (sent.status !== 201 || !sent.body || !sent.body.id || !sent.body.token) {
  fail(`the test note answered ${sent.status} ${JSON.stringify(sent.body)}`);
  process.exit();
}
const { id, token } = sent.body;
console.log(`test note id ${id} (spot ${SPOT})`);
try {
  if (sent.body.published === false) ok('the test note is held, not published');
  else fail('the test note says it was published');

  const during = await published();
  if ((during.visits || []).some((v) => v.id === id || v.spot === SPOT)) fail('the test note is in /published');
  else ok('the test note is not in /published');
  if (JSON.stringify(during).includes('"check"')) fail('/published carries a moderation flag');
  else ok('/published carries no moderation flag');

  const admin = process.env.REVIEWS_ADMIN_TOKEN;
  if (admin) {
    const q = await fetch(`${BASE}/admin/queue`, { headers: { Authorization: `Bearer ${admin}` } });
    const card = q.ok ? ((await q.json()).visits?.pending || []).find((v) => v.id === id) : null;
    if (!q.ok) fail(`/admin/queue answered ${q.status}`);
    else if (!card) fail('the test note is not in the moderation queue');
    else if (card.check === true) ok('the moderation queue holds the test note with its "Check before publishing" flag');
    else fail('the test note is in the queue without its flag');
  }

  if (pause) {
    const rl = createInterface({ input: process.stdin, output: process.stdout });
    await rl.question(`Open ${BASE}/moderate: the card for ${SPOT} should say "Check before publishing". Do not publish it. Press Enter to delete it. `);
    rl.close();
  }
} finally {
  // Always, even if a check above throws: the test note never stays waiting.
  const del = await fetch(`${BASE}/visits/delete`, { method: 'POST', headers: { Origin: ORIGIN, 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, token }) });
  if (del.status === 204) ok('the test note is deleted with its own key');
  else fail(`deleting the test note answered ${del.status}: delete it on /moderate (id ${id})`);
}

const st = await fetch(`${BASE}/visits/status`, { method: 'POST', headers: { Origin: ORIGIN, 'Content-Type': 'application/json' },
  body: JSON.stringify({ ids: [id] }) }).then((r) => r.json()).catch(() => null);
console.log(`status after delete: ${JSON.stringify(st)}`);
console.log(process.exitCode ? 'Some checks FAILED.' : 'All checks passed.');
