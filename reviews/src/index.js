// SwimSignal reviews. A spot's page sends a review here: whether the swimmer would swim there again,
// the day they swam, what they wrote, a name to show and up to three photos. Every review waits
// until the operator publishes it on /moderate. It also takes quick notes on a visit, what a spot was
// like today or yesterday, which expire, and, when switched on, reports of illness after a swim, which
// are published only as counts, and files of partners' water-sample results, which are never published by the Worker
// (all three at the end of this file). The site's build fetches the published ones
// (GET /published) and their photos and serves them with the rest of the site, so a visitor who
// only reads reviews never contacts this Worker. README.md has the setup and the reasons.
//
// D1 (binding DB) holds the reviews, reports and rate-limit counts (migrations/); Workers KV
// (binding PHOTOS) the photos. ADMIN_TOKEN, a secret, opens the moderation queue.

import { BadImage, cleanJpeg } from './jpeg.js';
import { MODERATE_CSS, MODERATE_JS, moderatePage } from './moderate.js';
import { ILLNESS_DAYS_BACK, ILLNESS_KEEP_DAYS, ILLNESS_MIN, ILLNESS_PER_DAY, ILLNESS_SPOT_DAY, ILLNESS_SYMPTOMS, LIMITS, WATER_CLAIM, WILDLIFE_CHECK, MAX_NAME, MAX_PENDING,
  MAX_PENDING_PARTNER, MAX_PENDING_VISITS, MAX_PARTNER_CSV, MAX_PARTNER_EMAIL, MAX_PARTNER_MESSAGE, MAX_PARTNER_NAME, MAX_PARTNER_ORG,
  MAX_PARTNER_ROWS, MAX_PHOTOS, MAX_TEXT, MAX_VERIFIED, MAX_VISIT_TEXT, NOTES_NOW, ALL_AT_ONCE, DAY_PARTS, PARTNER_KEEP_DAYS, PHOTOS_PER_DAY,
  PHOTO_STORAGE_LIMIT, PHOTO_STORAGE_WARN, PUBLISHED_LISTED, PUBLISH_TICKS_AT_ONCE, REASONS, SAMPLE_COLUMNS, SAMPLE_COLUMNS_V1, SPOT_AT_ONCE, SPOT_NOTES_DAY, TEMP_MAX, VISIT_KINDS, VISIT_REASONS } from './rules.js';

const SPOT_ID = /^[A-Za-z0-9_-]{1,80}$/;   // the site's own rule for a spot's id (index.html PAGE_ID)
const REVIEW_ID = /^[0-9a-f]{20}$/;
const PHOTO_PATH = /^\/photos\/([0-9a-f]{20})-([0-2])(-t)?\.jpg$/;
const MAX_FORM = 6 * 1024 * 1024;      // a whole review, photos included
const MAX_VISIT_FORM = 2 * 1024 * 1024; // a note, its one photo included
const MAX_JSON = 8 * 1024;
const MAX_PHOTO = 1536 * 1024;          // one photo, which the page shrinks to 1280 px on its long side
const MAX_THUMB = 200 * 1024;           // its thumbnail, 240 px on its short side
const MAX_SIDE = 2048, MAX_THUMB_SIDE = 640;
const WEB_ADDRESS = /https?:\/\/|www\.|\b[a-z0-9-]+\.(com|co\.uk|org|net|uk|io|ly)\b/i;

export default {
  fetch: (request, env) => handleRequest(request, env),
  async scheduled(controller, env) { await forgetOldHits(env); await forgetEndedVisits(env); await cleanAbandonedPhotos(env); await forgetOldIllness(env);
    await forgetOldPartnerFiles(env); },
};

// ---- replies ----

class Invalid extends Error {}
class Refused extends Error { constructor(status, message) { super(message); this.status = status; } }
const check = (ok, reason) => { if (!ok) throw new Invalid(reason); };
const isObject = (v) => typeof v === 'object' && v !== null && !Array.isArray(v);
const SAFE = { 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'X-Robots-Tag': 'noindex' };
const reply = (status, text, headers = {}) =>
  new Response(text, { status, headers: { 'Content-Type': 'text/plain; charset=utf-8', ...SAFE, ...headers } });
const json = (status, data, headers = {}) =>
  new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', ...SAFE, ...headers } });
const nowISO = () => new Date().toISOString();

// ---- routes ----

// From the site's pages: browsers send Origin on these, and only the site's is accepted. With each,
// the status of a successful answer that carries a body.
const PUBLIC_POSTS = new Map([['/reviews', [submit, 201]], ['/reviews/status', [status, 200]], ['/reviews/delete', [removeOwn]],
  ['/reviews/report', [report]], ['/visits', [submitVisit, 201]], ['/visits/status', [visitStatus, 200]],
  ['/visits/delete', [removeOwnVisit]], ['/visits/confirm', [confirmVisit, 200]], ['/visits/report', [reportVisit]],
  ['/illness', [submitIllness, 201]], ['/illness/delete', [removeOwnIllness]],
  ['/partners/samples', [submitPartnerFile, 201]], ['/partners/samples/delete', [removeOwnPartnerFile]]]);
const PARTNER_FILE_PATH = /^\/admin\/partners\/([0-9a-f]{20})\.csv$/;

export async function handleRequest(request, env) {
  const url = new URL(request.url), path = url.pathname;
  try {
    if (PUBLIC_POSTS.has(path)) return await publicPost(request, env, PUBLIC_POSTS.get(path));
    if (request.method !== 'GET' && request.method !== 'POST') return reply(405, 'Method not allowed', { Allow: 'GET, POST' });
    if (request.method === 'GET') {
      if (path === '/published') return json(200, await published(env));
      if (path === '/visits/now') return await notesNow(env);
      const photo = PHOTO_PATH.exec(path);
      if (photo) return await servePhoto(request, env, photo[1], Number(photo[2]), Boolean(photo[3]));
      if (path === '/moderate') return moderateShell(env);
      if (path === '/moderate.js') return reply(200, MODERATE_JS, { 'Content-Type': 'text/javascript; charset=utf-8', 'Cache-Control': 'no-cache' });
      if (path === '/moderate.css') return reply(200, MODERATE_CSS, { 'Content-Type': 'text/css; charset=utf-8', 'Cache-Control': 'no-cache' });
      if (path === '/admin/queue') { await requireAdmin(request, env); return json(200, await queue(env)); }
      if (path === '/admin/summary') { await requireAdmin(request, env); return json(200, await summary(env)); }
      if (path === '/admin/illness.csv') { await requireAdmin(request, env); return await illnessCsv(env); }
      const partnerFile = PARTNER_FILE_PATH.exec(path);
      if (partnerFile) { await requireAdmin(request, env); return await servePartnerFile(env, partnerFile[1]); }
    }
    if (request.method === 'POST' && path === '/admin/decide') {
      await requireAdmin(request, env);
      await decide(await readJson(request), env);
      return new Response(null, { status: 204, headers: SAFE });
    }
    if (request.method === 'POST' && path === '/admin/partners/decide') {
      await requireAdmin(request, env);
      await decidePartnerFile(await readJson(request), env);
      return new Response(null, { status: 204, headers: SAFE });
    }
    if (request.method === 'POST' && path === '/admin/illness/delete') {
      await requireAdmin(request, env);
      return json(200, await deleteIllnessBatch(await readJson(request), env));
    }
    return reply(404, 'Not found');
  } catch (err) {
    if (err instanceof Invalid) return reply(400, err.message);
    if (err instanceof Refused) return reply(err.status, err.message);
    throw err;
  }
}

async function publicPost(request, env, [route, ok]) {
  if (request.method !== 'POST' && request.method !== 'OPTIONS') return reply(405, 'Method not allowed', { Allow: 'POST, OPTIONS' });
  if (!env.ALLOWED_ORIGIN || request.headers.get('Origin') !== env.ALLOWED_ORIGIN) return reply(403, 'Origin not allowed');
  const cors = { 'Access-Control-Allow-Origin': env.ALLOWED_ORIGIN, Vary: 'Origin' };
  if (request.method === 'OPTIONS') {
    return new Response(null, { status: 204, headers: {
      ...cors, ...SAFE,
      'Access-Control-Allow-Methods': 'POST',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Max-Age': '86400',
    } });
  }
  try {
    const out = await route(request, env);
    return out === undefined ? new Response(null, { status: 204, headers: { ...cors, ...SAFE } }) : json(ok, out, cors);
  } catch (err) {
    if (err instanceof Invalid) return reply(400, err.message, cors);
    if (err instanceof Refused) return reply(err.status, err.message, cors);
    // Anything else (a missing table, a used-up quota) still answers the page with its CORS header,
    // or the browser hides the answer and the page can only guess at the connection.
    console.error('reviews: unexpected error', err && err.stack ? err.stack : err);
    return reply(500, 'The review service had a problem', cors);
  }
}

// ---- helpers ----

const hex = (bytes) => Array.from(new Uint8Array(bytes), (b) => b.toString(16).padStart(2, '0')).join('');
const randomHex = (n) => hex(crypto.getRandomValues(new Uint8Array(n)));
const b64url = (bytes) => btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
export const sha256 = async (text) => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text)));
async function hmac(key, text) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(key), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return hex(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(text)));
}
// Equal strings, in a time that does not depend on where they differ: both are hashed first.
async function same(a, b) {
  const [x, y] = await Promise.all([sha256(String(a)), sha256(String(b))]);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x.charCodeAt(i) ^ y.charCodeAt(i);
  return diff === 0;
}

// Reads at most MAX_JSON bytes, so an oversized body is refused without buffering it.
async function readJson(request) {
  check(!(Number(request.headers.get('Content-Length')) > MAX_JSON), 'Body too large');
  const chunks = [];
  let size = 0;
  const reader = request.body?.getReader();
  while (reader) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > MAX_JSON) { await reader.cancel(); throw new Invalid('Body too large'); }
    chunks.push(value);
  }
  const all = new Uint8Array(size);
  let at = 0;
  for (const c of chunks) { all.set(c, at); at += c.byteLength; }
  try { return JSON.parse(new TextDecoder().decode(all)); } catch { throw new Invalid('Body is not JSON'); }
}

// Text as it will be shown: one form of each letter, no control or direction-changing characters,
// at most two line breaks in a row, no spaces at either end.
export function cleanText(value, max, oneLine = false) {
  check(value === null || value === undefined || typeof value === 'string', 'text must be a string');
  let t = String(value ?? '').normalize('NFC').replace(/\r\n?/g, '\n')
    .replace(/[\u0000-\u0009\u000b-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff]/g, (c) => (c === '\t' ? ' ' : ''));
  t = oneLine ? t.replace(/\s+/g, ' ') : t.replace(/[ \u00a0]+\n/g, '\n').replace(/\n{3,}/g, '\n\n');
  t = t.trim();
  check(t.length <= max, `at most ${max} characters`);
  return t;
}

export function checkDay(value, now = Date.now()) {
  check(typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value), 'the day you swam must be a date');
  const t = Date.parse(value + 'T12:00:00Z');
  check(!Number.isNaN(t) && new Date(t).toISOString().slice(0, 10) === value, 'the day you swam is not a real date');
  check(value >= '2000-01-01', 'the day you swam is too long ago');
  check(t <= now + 36 * 3600 * 1000, 'the day you swam is in the future');   // a day's grace for time zones
  return value;
}

const checkId = (id) => { check(typeof id === 'string' && REVIEW_ID.test(id), 'bad review id'); return id; };

// The connection to count: an IPv4 address whole, an IPv6 one by its first 64 bits, the block one
// home or phone is given, so that one host cannot count as millions of connections.
export function connectionOf(ip) {
  const a = String(ip || '').trim().toLowerCase();
  if (!a.includes(':')) return a || 'unknown';
  if (a.includes('.')) return a.slice(a.lastIndexOf(':') + 1);   // an IPv4 address written as IPv6
  const [head, tail] = a.split('::'), h = head ? head.split(':') : [], t = tail ? tail.split(':') : [];
  const groups = tail === undefined ? h : [...h, ...Array(Math.max(0, 8 - h.length - t.length)).fill('0'), ...t];
  return groups.slice(0, 4).map((g) => g.padStart(4, '0')).join(':') + '::/64';
}

// A connection's requests of one kind today. The key is a keyed hash of the connection, the kind and
// the day, so the table never holds an address, and yesterday's counts cannot be matched to today's.
async function overLimit(request, env, kind, limit = LIMITS[kind]) {
  const day = nowISO().slice(0, 10), ip = connectionOf(request.headers.get('CF-Connecting-IP'));
  const key = (await hmac(env.ADMIN_TOKEN || 'no admin token', `${kind}|${day}|${ip}`)).slice(0, 32);
  const row = await env.DB.prepare('INSERT INTO hits (key, day, n) VALUES (?, ?, 1) ON CONFLICT (key, day) DO UPDATE SET n = n + 1 RETURNING n')
    .bind(key, day).first();
  return row.n > limit;
}

export async function forgetOldHits(env, now = Date.now()) {
  const yesterday = new Date(now - 86400 * 1000).toISOString().slice(0, 10);
  await env.DB.prepare('DELETE FROM hits WHERE day < ?').bind(yesterday).run();
}

const photoKeys = (id, n) => [`p:${id}:${n}`, `t:${id}:${n}`];

// A review, or a note (table 'visits'), with its reports and photos.
async function deleteReview(env, id, photos, table = 'reviews') {
  const count = (() => { try { return JSON.parse(photos).length; } catch { return MAX_PHOTOS; } })();
  await env.DB.batch([
    env.DB.prepare('UPDATE photo_storage SET deleting = 1 WHERE id = ?').bind(id),
    env.DB.prepare('DELETE FROM reports WHERE review = ?').bind(id),
    env.DB.prepare(`DELETE FROM ${table === 'visits' ? 'visits' : 'reviews'} WHERE id = ?`).bind(id),
  ]);
  if (!(await deletePhotos(env, id, count))) {
    throw new Refused(503, `The ${table === 'visits' ? 'note' : 'review'} is removed. Its photos will be cleaned up automatically; try again later`);
  }
}

async function deletePhotos(env, id, count) {
  const removed = await Promise.allSettled(Array.from({ length: count }, (_, n) => photoKeys(id, n)).flat().map((k) => env.PHOTOS.delete(k)));
  if (removed.some(r => r.status === 'rejected')) return false;
  await env.DB.prepare('DELETE FROM photo_storage WHERE id = ?').bind(id).run();
  return true;
}

export async function cleanAbandonedPhotos(env, now = Date.now()) {
  const before = new Date(now - 3600_000).toISOString();
  // A bounded batch keeps the cron within its request budget. A live upload cannot be an hour old.
  const { results } = await env.DB.prepare(`SELECT id, photos FROM photo_storage WHERE deleting = 1
    OR (created_at < ? AND NOT EXISTS (SELECT 1 FROM reviews WHERE reviews.id = photo_storage.id)
    AND NOT EXISTS (SELECT 1 FROM visits WHERE visits.id = photo_storage.id)) LIMIT 5`).bind(before).all();
  for (const row of results) await deletePhotos(env, row.id, row.photos);
}

// ---- a review from the site ----

async function readPhoto(file, maxBytes, maxSide, what) {
  check(file && typeof file === 'object' && typeof file.arrayBuffer === 'function', `${what} is not a file`);
  check(file.size > 0 && file.size <= maxBytes, `${what} is too large`);
  try {
    const { bytes, width, height } = cleanJpeg(await file.arrayBuffer());
    check(width <= maxSide && height <= maxSide, `${what} is too large`);
    return { bytes, width, height };
  } catch (err) {
    if (err instanceof BadImage) throw new Invalid(`${what}: ${err.message}`);
    throw err;
  }
}

// Whether stars are asked for: REVIEW_STARS is "on" (wrangler.toml) and the sixth migration has been applied. Without
// either, reviews are taken as before, without stars, and the site shows the share who would swim there again.
async function hasStars(env) {
  if (env.REVIEW_STARS !== 'on') return false;
  try { await env.DB.prepare('SELECT stars FROM reviews LIMIT 1').first(); return true; } catch (err) {
    if (/no such column/i.test(String(err && err.message))) return false;
    throw err;
  }
}

async function submit(request, env) {
  const length = Number(request.headers.get('Content-Length'));
  check(length > 0, 'a review must say how long it is (Content-Length)');
  if (length > MAX_FORM) throw new Refused(413, 'The review and its photos are too large');
  check((request.headers.get('Content-Type') || '').startsWith('multipart/form-data'), 'a review is sent as a form');
  if (await overLimit(request, env, 'review')) throw new Refused(429, 'Too many reviews from this connection today');
  let form;
  try { form = await request.formData(); } catch { throw new Invalid('the form could not be read'); }
  const field = (name) => { const v = form.get(name); return typeof v === 'string' ? v : v === null ? '' : undefined; };
  // A field people never see (the page hides it): only a script fills it in. It is told it worked.
  if (field('website')) return { id: randomHex(10), token: b64url(crypto.getRandomValues(new Uint8Array(32))) };

  const spot = field('spot');
  check(typeof spot === 'string' && SPOT_ID.test(spot), 'bad spot id');
  check(['yes', 'no'].includes(field('again')), 'say whether you would swim here again');
  const again = field('again') === 'yes' ? 1 : 0;
  // Optional: a page kept offline from before stars sends none (migrations/0006_review_stars.sql).
  check(field('stars') === '' || /^[1-5]$/.test(field('stars') ?? 'x'), 'give the place one to five stars');
  const stars = field('stars') ? Number(field('stars')) : null;
  const swamOn = checkDay(field('swam_on'));
  const body = cleanText(field('text'), MAX_TEXT);
  const name = cleanText(field('name'), MAX_NAME, true);
  check(!WEB_ADDRESS.test(body) && !WEB_ADDRESS.test(name), 'leave out web addresses');

  const photos = [];
  for (let n = 0; n < MAX_PHOTOS; n++) {
    const full = form.get(`photo${n}`), thumb = form.get(`thumb${n}`);
    if (full === null && thumb === null) break;
    photos.push({ full: await readPhoto(full, MAX_PHOTO, MAX_SIDE, `photo ${n + 1}`), thumb: await readPhoto(thumb, MAX_THUMB, MAX_THUMB_SIDE, `photo ${n + 1}'s thumbnail`) });
  }
  check(form.get(`photo${photos.length}`) === null && form.get(`thumb${photos.length}`) === null, `at most ${MAX_PHOTOS} photos, numbered from 0`);
  check(!photos.length || field('consent') === 'yes', 'confirm that the photos are yours to share');
  // The caps for everyone together (rules.js): the queue waiting for the operator, and the day's photos.
  const waiting = await env.DB.prepare("SELECT count(*) AS n FROM reviews WHERE status = 'pending'").first();
  if (waiting.n >= MAX_PENDING) throw new Refused(503, 'The queue of reviews to check is full just now. Try again in a few days');

  const id = randomHex(10), token = b64url(crypto.getRandomValues(new Uint8Array(32)));
  const sizes = photos.map((p) => ({ w: p.full.width, h: p.full.height, tw: p.thumb.width, th: p.thumb.height }));
  await storeWithPhotos(env, id, photos, 'review', async () => {
    // Check and insert in one SQL statement: simultaneous submissions cannot both take the
    // last queue slot. If it filled while the photos were stored, the photos are removed again.
    const starred = await hasStars(env);
    const stored = await env.DB.prepare(`INSERT INTO reviews (id, spot, again, ${starred ? 'stars, ' : ''}swam_on, body, name, photos, created_at, token_hash) SELECT ?, ?, ?, ${starred ? '?, ' : ''}?, ?, ?, ?, ?, ? WHERE (SELECT count(*) FROM reviews WHERE status = 'pending') < ? RETURNING id`)
      .bind(id, spot, again, ...(starred ? [stars] : []), swamOn, body, name, JSON.stringify(sizes), nowISO(), await sha256(token), MAX_PENDING).first();
    if (!stored) throw new Refused(503, 'The queue of reviews to check is full just now. Try again in a few days');
  });
  return { id, token };
}

// The caps on photos for everyone together (rules.js), the day's count and room in the store, then the
// photos into KV, then `store`, which writes the row. If anything fails, the photos are removed again.
async function storeWithPhotos(env, id, photos, what, store) {
  if (photos.length) {
    const day = nowISO().slice(0, 10);
    const sent = await env.DB.prepare('INSERT INTO hits (key, day, n) VALUES (?, ?, ?) ON CONFLICT (key, day) DO UPDATE SET n = n + excluded.n WHERE n + excluded.n <= ? RETURNING n')
      .bind('photos', day, photos.length, PHOTOS_PER_DAY).first();
    if (!sent) throw new Refused(503, `No more photos can be taken today. Send the ${what} without them, or try again tomorrow`);
  }
  const keys = [];
  try {
    if (photos.length) {
      const bytes = photos.reduce((n, p) => n + p.full.bytes.byteLength + p.thumb.bytes.byteLength, 0);
      const reserved = await env.DB.prepare(`INSERT INTO photo_storage (id, photos, bytes, created_at)
        SELECT ?, ?, ?, ? WHERE COALESCE((SELECT sum(bytes) FROM photo_storage), 0) + ? <= ? RETURNING id`)
        .bind(id, photos.length, bytes, nowISO(), bytes, PHOTO_STORAGE_LIMIT).first();
      if (!reserved) throw new Refused(503, `There is no space for more photos just now. Send the ${what} without them`);
    }
    for (const [n, p] of photos.entries()) {
      const [fk, tk] = photoKeys(id, n);
      keys.push(fk, tk);
      await env.PHOTOS.put(fk, p.full.bytes);
      await env.PHOTOS.put(tk, p.thumb.bytes);
    }
    await store();
  } catch (err) {
    if (keys.length) {
      await env.DB.prepare('UPDATE photo_storage SET deleting = 1 WHERE id = ?').bind(id).run();
      await deletePhotos(env, id, photos.length);   // failed cleanup keeps its reservation for the cron
    } else {
      await env.DB.prepare('DELETE FROM photo_storage WHERE id = ?').bind(id).run();
    }
    throw err;
  }
}

// The sender's browser keeps the review's id and key, and can delete it at any time.
async function removeOwn(request, env) {
  const data = await readJson(request);
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  check(typeof data.token === 'string' && data.token.length <= 100, 'bad key');
  if (await overLimit(request, env, 'remove')) throw new Refused(429, 'Too many requests from this connection today');
  const row = await env.DB.prepare('SELECT token_hash, photos FROM reviews WHERE id = ?').bind(id).first();
  if (!row) return undefined;   // already gone: what was asked for is true
  if (!(await same(row.token_hash, await sha256(data.token)))) throw new Refused(403, 'That key does not open this review');
  await deleteReview(env, id, row.photos);
  return undefined;
}

// The sender's browser asks after its own reviews (or notes, table 'visits') that have not reached the site: still waiting,
// published (the site not rebuilt since), or gone (turned down, or deleted). An id alone is enough to
// ask: a waiting review's id is known only to the browser that sent it, and a published one is public.
async function status(request, env, table = 'reviews') {
  const data = await readJson(request);
  check(isObject(data) && Array.isArray(data.ids) && data.ids.length >= 1 && data.ids.length <= 20, 'ids must be a list of 1 to 20 ids');
  const ids = [...new Set(data.ids.map(checkId))];
  if (await overLimit(request, env, 'status')) throw new Refused(429, 'Too many requests from this connection today');
  const { results } = await env.DB.prepare(`SELECT id, status FROM ${table === 'visits' ? 'visits' : 'reviews'} WHERE id IN (${ids.map(() => '?').join(', ')})`).bind(...ids).all();
  const found = new Map(results.map((r) => [r.id, r.status]));
  return Object.fromEntries(ids.map((id) => [id, found.get(id) || 'gone']));
}

async function report(request, env) {
  const data = await readJson(request);
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  check(REASONS.includes(data.reason), 'bad reason');
  if (await overLimit(request, env, 'report')) throw new Refused(429, 'Too many reports from this connection today');
  const row = await env.DB.prepare('SELECT status, (SELECT count(*) FROM reports WHERE review = ?) AS n FROM reviews WHERE id = ?').bind(id, id).first();
  // Nothing to report, or the operator has 50 reports of it to read already.
  if (!row || row.status !== 'published' || row.n >= 50) return undefined;
  await env.DB.prepare('INSERT INTO reports (review, reason, created_at) VALUES (?, ?, ?)').bind(id, data.reason, nowISO()).run();
  return undefined;
}

// ---- for the site's build ----

const fromRow = (r) => ({
  id: r.id, spot: r.spot, again: r.again === 1, stars: r.stars ?? null, swam_on: r.swam_on, text: r.body, name: r.name,
  photos: (() => { try { return JSON.parse(r.photos); } catch { return []; } })(),
  created_at: r.created_at, published_at: r.published_at,
});

// Public: what the site shows anyway. Not when a review was sent, which it does not show.
// Notes are listed until their last day: the build and the page drop each tick as it ends.
async function published(env) {
  const { results } = await env.DB.prepare("SELECT * FROM reviews WHERE status = 'published' ORDER BY published_at, id").all();
  const visits = await publicVisits(env), today = await hasToday(env);
  const illness = await illnessPublished(env);
  return { generated_at: nowISO(), reviews: results.map((r) => { const { created_at, ...out } = fromRow(r); return out; }),
    visits,
    // The ticks this Worker takes, so the site offers a new one only once the Worker that accepts it is deployed.
    visit_kinds: Object.keys(VISIT_KINDS).filter((k) => today || !NEEDS_TODAY.has(k)),
    // Whether notes are to be read as they come (GET /visits/now), with the part of the day and a temperature.
    today_reports: today,
    // Whether a review's stars are kept, so the site asks for them only once this Worker and its table are up to date.
    review_stars: await hasStars(env), ...(illness ? { illness } : {}) };
}

async function servePhoto(request, env, id, n, thumb) {
  const admin = await isAdmin(request, env);
  if (!admin) {
    const row = await env.DB.prepare('SELECT status FROM reviews WHERE id = ? UNION ALL SELECT status FROM visits WHERE id = ?').bind(id, id).first();
    if (!row || row.status !== 'published') return reply(404, 'Not found');
  }
  const bytes = await env.PHOTOS.get(photoKeys(id, n)[thumb ? 1 : 0], 'arrayBuffer');
  if (!bytes) return reply(404, 'Not found');
  return new Response(bytes, { headers: { 'Content-Type': 'image/jpeg', 'Cache-Control': admin ? 'private, no-store' : 'public, max-age=3600', ...SAFE } });
}

// ---- moderation ----

async function isAdmin(request, env) {
  const auth = request.headers.get('Authorization') || '';
  return Boolean(env.ADMIN_TOKEN) && auth.startsWith('Bearer ') && (await same(auth.slice(7), env.ADMIN_TOKEN));
}

async function requireAdmin(request, env) {
  if (!env.ADMIN_TOKEN) throw new Refused(503, 'ADMIN_TOKEN is not set: npx wrangler secret put ADMIN_TOKEN');
  if (!(await isAdmin(request, env))) throw new Refused(401, 'Wrong or missing token');
}

async function queue(env) {
  const all = async (sql) => (await env.DB.prepare(sql).all()).results;
  const pending = await all(`SELECT * FROM reviews WHERE status = 'pending' ORDER BY created_at LIMIT ${MAX_PENDING}`);
  const reported = await all(`SELECT r.*, group_concat(p.reason) AS reasons, max(p.created_at) AS reported_at FROM reviews r
    JOIN reports p ON p.review = r.id GROUP BY r.id ORDER BY reported_at DESC LIMIT 200`);
  const recent = await all(`SELECT * FROM reviews WHERE status = 'published' ORDER BY published_at DESC LIMIT ${PUBLISHED_LISTED}`);
  const vPending = await all(`SELECT * FROM visits WHERE status = 'pending' ORDER BY created_at LIMIT ${MAX_PENDING_VISITS}`);
  const vReported = await all(`SELECT v.*, group_concat(p.reason) AS reasons, max(p.created_at) AS reported_at FROM visits v
    JOIN reports p ON p.review = v.id GROUP BY v.id ORDER BY reported_at DESC LIMIT 200`);
  const vRecent = await all(`SELECT * FROM visits WHERE status = 'published' ORDER BY published_at DESC LIMIT ${PUBLISHED_LISTED}`);
  const reasons = (r) => ({ reasons: String(r.reasons || '').split(',').filter(Boolean), reported_at: r.reported_at });
  return {
    summary: await summary(env),
    pending: pending.map(checkReview),
    reported: reported.map((r) => ({ ...fromRow(r), ...reasons(r) })),
    published: recent.map(fromRow),
    visits: { pending: vPending.map(checkWildlife), reported: vReported.map((v) => ({ ...fromVisit(v), ...reasons(v) })), published: vRecent.map(fromVisit) },
    illness: await illnessQueue(env),
    partners: await partnerQueue(env),
  };
}

async function summary(env) {
  const counts = await env.DB.prepare(`SELECT
    (SELECT count(*) FROM reviews WHERE status = 'pending') AS pending,
    (SELECT max(created_at) FROM reviews WHERE status = 'pending') AS latest_pending_at,
    (SELECT count(*) FROM reviews WHERE status = 'published') AS published,
    (SELECT count(DISTINCT review) FROM reports JOIN reviews ON reviews.id = reports.review WHERE reviews.status = 'published') AS reported,
    (SELECT max(reports.created_at) FROM reports JOIN reviews ON reviews.id = reports.review WHERE reviews.status = 'published') AS latest_report_at,
    (SELECT count(*) FROM visits WHERE status = 'pending') AS visits_pending,
    (SELECT max(created_at) FROM visits WHERE status = 'pending') AS latest_visit_pending_at,
    (SELECT count(*) FROM visits WHERE status = 'published') AS visits_published,
    (SELECT count(DISTINCT review) FROM reports JOIN visits ON visits.id = reports.review WHERE visits.status = 'published') AS visits_reported,
    (SELECT max(reports.created_at) FROM reports JOIN visits ON visits.id = reports.review WHERE visits.status = 'published') AS latest_visit_report_at`).first();
  const store = await env.DB.prepare(`SELECT COALESCE(sum(bytes), 0) AS bytes, COALESCE(sum(photos), 0) AS photos,
    COALESCE(sum(deleting), 0) AS cleanup_pending, COALESCE(sum(estimated), 0) AS estimated_reviews FROM photo_storage`).first();
  return { ...counts, storage: { ...store, limit_bytes: PHOTO_STORAGE_LIMIT, warn_bytes: PHOTO_STORAGE_WARN,
    level: store.bytes >= PHOTO_STORAGE_LIMIT ? 'full' : store.bytes >= PHOTO_STORAGE_LIMIT * 0.95 ? 'critical'
      : store.bytes >= PHOTO_STORAGE_WARN ? 'warning' : 'normal' } };
}

async function decide(data, env) {
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  check(['publish', 'keep', 'delete', 'verify'].includes(data.action), 'action must be publish, keep, delete or verify');
  const row = await env.DB.prepare('SELECT status, photos FROM reviews WHERE id = ?').bind(id).first();
  if (!row) return decideVisit(data, env, id);
  check(data.action !== 'verify', 'only a note of pollution or algae can be verified');
  if (data.action === 'delete') return deleteReview(env, id, row.photos);
  if (data.action === 'keep') return env.DB.prepare('DELETE FROM reports WHERE review = ?').bind(id).run();
  await env.DB.prepare("UPDATE reviews SET status = 'published', published_at = ? WHERE id = ? AND status = 'pending'").bind(nowISO(), id).run();
}

function moderateShell(env) {
  const site = new URL(env.SITE_URL || 'https://swimsignal.co.uk/');
  // The page's own script and style, the site's stylesheet and fonts, photos as blobs, and nothing else.
  const csp = [`default-src 'none'`, `script-src 'self'`, `style-src 'self' ${site.origin}`, `font-src ${site.origin}`,
    `img-src 'self' blob: ${site.origin}`, `connect-src 'self' ${site.origin}`, `base-uri 'none'`, `form-action 'none'`, `frame-ancestors 'none'`].join('; ');
  return new Response(moderatePage(site.href), { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Content-Security-Policy': csp, 'Cache-Control': 'no-cache', ...SAFE } });
}

// ---- quick notes on a visit ----
// What a spot was like today or yesterday: ticks from a fixed list (rules.js, VISIT_KINDS), up to 280
// characters and one photo. A review describes the place; a note describes a day, so each tick is shown
// for its own number of days and then ends, and the daily cron deletes a note once all its ticks have.
// Damage, closures and signs last longer, and another swimmer can say they are still so, which starts
// their days again; nothing a swimmer sends can end one early: "not like this any more" is a report the
// operator reads. Suspected pollution and algae stay what one swimmer saw until the operator verifies
// them against a named source. Notes never touch the forecast.

// Notes as anyone may read them. Not when one was sent, only the day and part of the day it is about.
// `gone`: how many swimmers have said it is not like this any more since it was last seen or confirmed, and the last
// day one did. It is shown beside the note and ends nothing: only the operator can take a warning down.
async function publicVisits(env, limit = -1) {
  const { results } = await env.DB.prepare(`SELECT v.*, count(p.created_at) AS gone_n, max(p.created_at) AS gone_at FROM visits v
    LEFT JOIN reports p ON p.review = v.id AND p.reason = 'not-now' AND substr(p.created_at, 1, 10) >= COALESCE(v.confirmed_on, v.seen_on)
    WHERE v.status = 'published' AND v.until >= ? GROUP BY v.id ORDER BY v.seen_on DESC, v.id DESC LIMIT ?`).bind(addDays(londonDay(), -1), limit).all();
  return results.map((v) => {
    const { created_at, ...out } = fromVisit(v);
    return v.gone_n ? { ...out, gone: { n: v.gone_n, on: londonDay(Date.parse(v.gone_at)) } } : out;
  }).reverse();
}

// On, and the table has its columns. Checked rather than assumed: a deploy before the migration must not refuse notes.
async function hasToday(env) {
  if (env.TODAY_REPORTS !== 'on') return false;
  try { await env.DB.prepare('SELECT part, temp FROM visits LIMIT 1').first(); return true; } catch (err) {
    if (/no such column/i.test(String(err && err.message))) return false;
    throw err;
  }
}

// Every note showing now, for a place's page to read when it opens. The request does not say which place, so the
// service never learns what a reader looked at. Kept a minute by the reader's browser.
async function notesNow(env) {
  if (!(await hasToday(env))) return reply(404, 'Not found');
  return json(200, { generated_at: nowISO(), visits: await publicVisits(env, NOTES_NOW) },
    { 'Cache-Control': 'public, max-age=60', 'Access-Control-Allow-Origin': env.ALLOWED_ORIGIN || 'null', Vary: 'Origin' });
}

const NEEDS_TODAY = new Set(['jellyfish', 'shallow', 'temp', 'swam', 'paddled', 'looked', 'murky']);   // the ticks that came with 0007 or after
const VISIT_FIELDS = new Set(Object.keys(VISIT_KINDS));
const VISIT_SHOWN = 6;   // most ticks on one note: a note of every tick says nothing

// The day in London, where the site's days are: British Summer Time runs from 01:00 UTC on the last
// Sunday of March to 01:00 UTC on the last Sunday of October.
export function londonDay(now = Date.now()) {
  const y = new Date(now).getUTCFullYear();
  const lastSunday = (m) => { const t = new Date(Date.UTC(y, m + 1, 0, 1)); t.setUTCDate(t.getUTCDate() - t.getUTCDay()); return t.getTime(); };
  return new Date(now + (now >= lastSunday(2) && now < lastSunday(9) ? 3600_000 : 0)).toISOString().slice(0, 10);
}
export const londonHour = (now = Date.now()) => Number(new Intl.DateTimeFormat('en-GB', { hour: '2-digit', hourCycle: 'h23', timeZone: 'Europe/London' }).format(now));
export const addDays = (iso, n) => new Date(Date.parse(iso + 'T12:00:00Z') + n * 86400_000).toISOString().slice(0, 10);

// The last day a note is shown: its longest-lasting tick, counted from the visit, or for a tick others
// can confirm, from the last confirmation.
export function visitUntil(kinds, seenOn, confirmedOn = null) {
  return kinds.map((k) => addDays(VISIT_KINDS[k].confirm && confirmedOn && confirmedOn > seenOn ? confirmedOn : seenOn, VISIT_KINDS[k].days))
    .reduce((a, b) => (b > a ? b : a));
}

const parseList = (text) => { try { const v = JSON.parse(text); return Array.isArray(v) ? v : []; } catch { return []; } };
// For the operator only: a review that seems to say the water was clean or safe, or that it made someone ill.
const checkReview = (r) => { const out = fromRow(r); return WATER_CLAIM.test(out.text) ? { ...out, check: true } : out; };
// For the operator only: a wildlife note whose words may point to a nest, den or roost, or a protected species.
const checkWildlife = (v) => { const out = fromVisit(v); return out.kinds.includes('wildlife') && WILDLIFE_CHECK.test(out.text || '') ? { ...out, check: true } : out; };
const fromVisit = (v) => ({
  id: v.id, spot: v.spot, seen_on: v.seen_on, kinds: parseList(v.kinds).filter((k) => VISIT_FIELDS.has(k)), text: v.body,
  photos: parseList(v.photo), confirmed_on: v.confirmed_on, confirmations: v.confirmations, verified: v.verified, until: v.until,
  ...(v.part ? { part: v.part } : {}), ...(typeof v.temp === 'number' ? { temp: v.temp } : {}),
  created_at: v.created_at, published_at: v.published_at,
});

async function submitVisit(request, env) {
  const length = Number(request.headers.get('Content-Length'));
  check(length > 0, 'a note must say how long it is (Content-Length)');
  if (length > MAX_VISIT_FORM) throw new Refused(413, 'The note and its photo are too large');
  check((request.headers.get('Content-Type') || '').startsWith('multipart/form-data'), 'a note is sent as a form');
  if (await overLimit(request, env, 'visit')) throw new Refused(429, 'Too many notes from this connection today');
  let form;
  try { form = await request.formData(); } catch { throw new Invalid('the form could not be read'); }
  const field = (name) => { const v = form.get(name); return typeof v === 'string' ? v : v === null ? '' : undefined; };
  if (field('website')) return { id: randomHex(10), token: b64url(crypto.getRandomValues(new Uint8Array(32))), published: false };

  const spot = field('spot');
  check(typeof spot === 'string' && SPOT_ID.test(spot), 'bad spot id');
  const kinds = [...new Set(form.getAll('kind'))];
  check(kinds.length >= 1, 'tick at least one thing you found');
  check(kinds.every((k) => typeof k === 'string' && VISIT_FIELDS.has(k)), 'not a thing on the list');
  check(kinds.length <= VISIT_SHOWN, `tick at most ${VISIT_SHOWN}`);
  const seenOn = field('seen_on'), today = londonDay();
  // Today or yesterday on the page; a day more allows for a note sent just after midnight.
  check(typeof seenOn === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(seenOn) && seenOn >= addDays(today, -2) && seenOn <= today,
    'say whether you were there today or yesterday');
  const asksToday = await hasToday(env);
  check(asksToday || !kinds.some((k) => NEEDS_TODAY.has(k)), 'not a thing on the list');
  const part = asksToday && field('part') ? field('part') : null;
  check(part === null || Object.hasOwn(DAY_PARTS, part), 'say whether it was the morning, the afternoon or the evening');
  check(part === null || seenOn !== today || londonHour() >= DAY_PARTS[part], 'that part of today has not come yet');
  const temp = kinds.includes('temp') ? Number(field('temp')) : null;
  check(temp === null || (/^\d{1,2}(\.\d)?$/.test(field('temp') || '')), 'give the temperature in degrees C, such as 6.5');
  check(temp === null || temp <= TEMP_MAX[Number(seenOn.slice(5, 7)) - 1], `${temp} °C is warmer than open water gets this month. Check the thermometer reads in °C`);
  const body = cleanText(field('text'), MAX_VISIT_TEXT);
  check(!WEB_ADDRESS.test(body), 'leave out web addresses');
  const photos = [];
  if (form.get('photo0') !== null || form.get('thumb0') !== null) {
    photos.push({ full: await readPhoto(form.get('photo0'), MAX_PHOTO, MAX_SIDE, 'the photo'),
      thumb: await readPhoto(form.get('thumb0'), MAX_THUMB, MAX_THUMB_SIDE, "the photo's thumbnail") });
  }
  check(form.get('photo1') === null && form.get('thumb1') === null, 'one photo at most');
  check(!photos.length || field('consent') === 'yes', 'confirm that the photo is yours to share');

  const waits = kinds.some((k) => VISIT_KINDS[k].waits);
  check(!kinds.includes('wildlife') || body, 'say what wildlife you saw');
  // A wildlife note stands alone, so its words go with it after a week: with a tick that lasts 30 days, or that "Still
  // like this" extends, the words would stay up without the wildlife tick and its caveat (review, 20 December 2026).
  check(!kinds.includes('wildlife') || kinds.length === 1, 'send wildlife as a note of its own');
  if (asksToday && await overLimit(request, env, `visit|${spot}`, SPOT_NOTES_DAY)) throw new Refused(429, 'Too many notes about this place from this connection today');
  const atOnce = PUBLISH_TICKS_AT_ONCE && !waits && !body && !photos.length && (!asksToday || await roomAtOnce(env, spot));
  if (!atOnce) {
    const waiting = await env.DB.prepare("SELECT count(*) AS n FROM visits WHERE status = 'pending'").first();
    if (waiting.n >= MAX_PENDING_VISITS) throw new Refused(503, waits ? 'Too many notes are waiting to be checked just now. Try again tomorrow' : 'Too many notes are waiting to be checked just now. Send the ticks alone, without words or a photo');
  }
  const id = randomHex(10), token = b64url(crypto.getRandomValues(new Uint8Array(32))), now = nowISO();
  const sizes = photos.map((p) => ({ w: p.full.width, h: p.full.height, tw: p.thumb.width, th: p.thumb.height }));
  await storeWithPhotos(env, id, photos, 'note', async () => {
    const stored = await env.DB.prepare(`INSERT INTO visits (id, spot, seen_on, kinds, body, photo, until, status, created_at, published_at, token_hash${asksToday ? ', part, temp' : ''})
      SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?${asksToday ? ', ?, ?' : ''} WHERE ? OR (SELECT count(*) FROM visits WHERE status = 'pending') < ? RETURNING id`)
      .bind(id, spot, seenOn, JSON.stringify(kinds), body, JSON.stringify(sizes), visitUntil(kinds, seenOn), atOnce ? 'published' : 'pending',
        now, atOnce ? now : null, await sha256(token), ...(asksToday ? [part, temp] : []), atOnce ? 1 : 0, MAX_PENDING_VISITS).first();
    if (!stored) throw new Refused(503, waits ? 'Too many notes are waiting to be checked just now. Try again tomorrow' : 'Too many notes are waiting to be checked just now. Send the ticks alone, without words or a photo');
  });
  return { id, token, published: atOnce };
}

// Whether a note of ticks can still go up unread today (rules.js, SPOT_AT_ONCE).
async function roomAtOnce(env, spot) {
  const n = await env.DB.prepare(`SELECT count(*) AS every, COALESCE(sum(spot = ?), 0) AS here FROM visits
    WHERE status = 'published' AND body = '' AND photo = '[]' AND created_at >= ?`).bind(spot, nowISO().slice(0, 10)).first();
  return n.here < SPOT_AT_ONCE && n.every < ALL_AT_ONCE;
}

function visitStatus(request, env) { return status(request, env, 'visits'); }

async function removeOwnVisit(request, env) {
  const data = await readJson(request);
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  check(typeof data.token === 'string' && data.token.length <= 100, 'bad key');
  if (await overLimit(request, env, 'remove')) throw new Refused(429, 'Too many requests from this connection today');
  const row = await env.DB.prepare('SELECT token_hash, photo FROM visits WHERE id = ?').bind(id).first();
  if (!row) return undefined;
  if (!(await same(row.token_hash, await sha256(data.token)))) throw new Refused(403, 'That key does not open this note');
  await deleteReview(env, id, row.photo, 'visits');
  return undefined;
}

// "Still like this": another swimmer, today, for a tick that lasts (damage, a closure, a sign). Its days
// start again from today. Once a day from one connection for one note; the page sends no more.
async function confirmVisit(request, env) {
  const data = await readJson(request);
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  if (await overLimit(request, env, 'confirm')) throw new Refused(429, 'Too many requests from this connection today');
  const row = await env.DB.prepare('SELECT * FROM visits WHERE id = ?').bind(id).first();
  const today = londonDay();
  if (!row || row.status !== 'published' || row.until < today) throw new Refused(404, 'That note has ended');
  const kinds = parseList(row.kinds).filter((k) => VISIT_FIELDS.has(k));
  check(kinds.some((k) => VISIT_KINDS[k].confirm && addDays(row.confirmed_on && row.confirmed_on > row.seen_on ? row.confirmed_on : row.seen_on, VISIT_KINDS[k].days) >= today),
    'nothing on that note can be confirmed');
  if (await overLimit(request, env, `confirm|${id}`, 1)) return { confirmed_on: row.confirmed_on, confirmations: row.confirmations, until: row.until };
  const until = visitUntil(kinds, row.seen_on, today);
  await env.DB.prepare('UPDATE visits SET confirmed_on = ?, confirmations = confirmations + 1, until = ? WHERE id = ?').bind(today, until, id).run();
  return { confirmed_on: today, confirmations: row.confirmations + 1, until };
}

async function reportVisit(request, env) {
  const data = await readJson(request);
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  check(VISIT_REASONS.includes(data.reason), 'bad reason');
  if (await overLimit(request, env, 'report')) throw new Refused(429, 'Too many reports from this connection today');
  const row = await env.DB.prepare('SELECT status, (SELECT count(*) FROM reports WHERE review = ?) AS n FROM visits WHERE id = ?').bind(id, id).first();
  if (!row || row.status !== 'published' || row.n >= 50) return undefined;
  // The page counts these (publicVisits), so one connection is counted once a day for a note.
  if (data.reason === 'not-now' && await overLimit(request, env, `not-now|${id}`, 1)) return undefined;
  await env.DB.prepare('INSERT INTO reports (review, reason, created_at) VALUES (?, ?, ?)').bind(id, data.reason, nowISO()).run();
  return undefined;
}

// The operator: publish, keep (clear its reports), delete, or verify a note of pollution or algae,
// naming the source that confirms it ("Environment Agency incident, 3 Oct"). Empty unverifies.
async function decideVisit(data, env, id) {
  const row = await env.DB.prepare('SELECT status, kinds, photo FROM visits WHERE id = ?').bind(id).first();
  if (!row) throw new Refused(404, 'No such review or note');
  if (data.action === 'delete') return deleteReview(env, id, row.photo, 'visits');
  if (data.action === 'keep') return env.DB.prepare('DELETE FROM reports WHERE review = ?').bind(id).run();
  if (data.action === 'verify') {
    check(parseList(row.kinds).some((k) => VISIT_KINDS[k]?.tone === 'observation'), 'only a note of pollution or algae can be verified');
    const source = cleanText(data.source, MAX_VERIFIED, true);
    return env.DB.prepare('UPDATE visits SET verified = ? WHERE id = ?').bind(source, id).run();
  }
  await env.DB.prepare("UPDATE visits SET status = 'published', published_at = ? WHERE id = ? AND status = 'pending'").bind(nowISO(), id).run();
}

// Daily: notes past their last day go, with their photos and reports. A few at a time, as the
// photo cleanup does; any left over go the next day.
export async function forgetEndedVisits(env, now = Date.now()) {
  const { results } = await env.DB.prepare('SELECT id, photo FROM visits WHERE until < ? LIMIT 50').bind(addDays(londonDay(now), -1)).all();
  for (const row of results) {
    try { await deleteReview(env, row.id, row.photo, 'visits'); } catch (err) { if (!(err instanceof Refused)) throw err; }
  }
}

// ---- reports of illness after a swim ----
// "I got ill after swimming here": the spot, the day of the swim (within ILLNESS_DAYS_BACK days), the kinds
// of symptom as ticks, the days to the first one, and whether they saw a doctor or called 111. That is
// information about health (UK GDPR Article 9), so a report holds nothing that names or finds the sender:
// no words, no time of day (only the day it arrived), and nothing that links it to the rate limits' counts.
// No one reads reports one by one, because no report is ever shown: /published gives only counts per
// spot, each from ILLNESS_MIN, and a report counts from the day after it arrives, which leaves the operator
// a day to delete a flood on /moderate before it shows. The operator also downloads counts per spot and
// day of swimming (/admin/illness.csv) to test the forecast against. Off until ILLNESS_REPORTS is "on".
// The sender's own delete, the operator's view and the daily deletion work either way, so switching
// reports off never strands what is held.

const illnessOn = (env) => env.ILLNESS_REPORTS === 'on';
const realDay = (v) => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v) && addDays(v, 0) === v;
const symptomCounts = () => ILLNESS_SYMPTOMS.map((s) => `sum(instr(symptoms, '"${s}"') > 0) AS ${s}`).join(', ');
// A missing table means migration 0004 is not applied yet: reviews and notes carry on regardless.
const noIllnessTable = (err) => /no such table: illness/.test(String(err && err.message));
async function withIllnessTable(run) {
  try { return await run(); } catch (err) {
    if (noIllnessTable(err)) throw new Refused(503, 'The illness table is missing: npx wrangler d1 migrations apply swimsignal-reviews --remote');
    throw err;
  }
}

async function submitIllness(request, env) {
  if (!illnessOn(env)) throw new Refused(404, 'Illness reports are not switched on');
  const data = await readJson(request);
  check(isObject(data), 'body must be a JSON object');
  if (await overLimit(request, env, 'illness')) throw new Refused(429, 'Too many reports from this connection today');
  if (data.website) return { id: randomHex(10), token: b64url(crypto.getRandomValues(new Uint8Array(32))) };   // the hidden field: a script
  check(typeof data.spot === 'string' && SPOT_ID.test(data.spot), 'bad spot id');
  check(data.consent === true, 'tick the box to agree that SwimSignal keeps this information about your health');
  const today = londonDay();
  // A day more than the page offers, for a report sent just after midnight.
  check(realDay(data.swam_on) && data.swam_on >= addDays(today, -(ILLNESS_DAYS_BACK + 1)) && data.swam_on <= today,
    `choose the day you swam, in the last ${ILLNESS_DAYS_BACK} days`);
  const ticked = Array.isArray(data.symptoms) ? data.symptoms : [];
  check(ticked.length >= 1 && ticked.length <= ILLNESS_SYMPTOMS.length && ticked.every((s) => ILLNESS_SYMPTOMS.includes(s)), 'tick at least one kind of symptom');
  check(Number.isInteger(data.onset) && data.onset >= 0 && data.onset <= 3, 'say when it started');
  check(addDays(data.swam_on, data.onset) <= today, 'it cannot have started after today');
  check(data.doctor === undefined || data.doctor === null || typeof data.doctor === 'boolean', 'answer yes or no about the doctor, or leave it out');
  const symptoms = ILLNESS_SYMPTOMS.filter((s) => ticked.includes(s));   // one order, so that equal reports look equal on /moderate
  const id = randomHex(10), token = b64url(crypto.getRandomValues(new Uint8Array(32)));
  // The day's caps checked in the statement that inserts, so simultaneous reports cannot pass them together.
  const stored = await env.DB.prepare(`INSERT INTO illness (id, spot, swam_on, symptoms, onset, doctor, received_on, token_hash)
    SELECT ?, ?, ?, ?, ?, ?, ?, ? WHERE (SELECT count(*) FROM illness WHERE received_on = ? AND spot = ?) < ?
    AND (SELECT count(*) FROM illness WHERE received_on = ?) < ? RETURNING id`)
    .bind(id, data.spot, data.swam_on, JSON.stringify(symptoms), data.onset, typeof data.doctor === 'boolean' ? Number(data.doctor) : null,
      today, await sha256(token), today, data.spot, ILLNESS_SPOT_DAY, today, ILLNESS_PER_DAY).first();
  if (!stored) throw new Refused(503, 'No more reports can be taken today. Try again tomorrow');
  return { id, token };
}

// The sender's browser keeps the report's id and key. Deleting the report withdraws their consent, so it
// works whether or not reports are switched on.
async function removeOwnIllness(request, env) {
  const data = await readJson(request);
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  check(typeof data.token === 'string' && data.token.length <= 100, 'bad key');
  if (await overLimit(request, env, 'remove')) throw new Refused(429, 'Too many requests from this connection today');
  const row = await env.DB.prepare('SELECT token_hash FROM illness WHERE id = ?').bind(id).first();
  if (!row) return undefined;   // already gone: what was asked for is true
  if (!(await same(row.token_hash, await sha256(data.token)))) throw new Refused(403, 'That key does not open this report');
  await env.DB.prepare('DELETE FROM illness WHERE id = ?').bind(id).run();
  return undefined;
}

// The counts the site may show: per spot, the reports that arrived in the 30 and the 365 days to yesterday
// (a report counts from the day after it arrives), each only when at least ILLNESS_MIN; a spot with fewer
// in 365 days is left out. Counted by the day a report arrived, not the day of the swim, so a window's
// edge moving on reveals no day that anyone swam.
export async function illnessCounts(env, now = Date.now()) {
  const today = londonDay(now), through = addDays(today, -1);
  const { results } = await env.DB.prepare(`SELECT spot, sum(received_on >= ?) AS d30, count(*) AS d365 FROM illness
    WHERE received_on >= ? AND received_on <= ? GROUP BY spot HAVING count(*) >= ? ORDER BY spot`)
    .bind(addDays(today, -30), addDays(today, -365), through, ILLNESS_MIN).all();
  return { on: true, min: ILLNESS_MIN, through,
    spots: Object.fromEntries(results.map((r) => [r.spot, { d30: r.d30 >= ILLNESS_MIN ? r.d30 : null, d365: r.d365 }])) };
}

// In /published: the counts when on; { on: false } when off but reports are still held, so the build keeps
// the privacy notice's section until the last one is deleted; nothing when off and none are held, or before
// the migration is applied.
async function illnessPublished(env) {
  try {
    if (illnessOn(env)) return await illnessCounts(env);
    const held = await env.DB.prepare('SELECT count(*) AS n FROM illness').first();
    return held.n ? { on: false } : null;
  } catch (err) {
    if (noIllnessTable(err)) return null;
    throw err;
  }
}

// For /moderate: the reports by spot and the day they arrived, over the last 30 days, with the mix of
// symptoms and how many differ (`kinds`), so that a flood, many alike for one spot on one day, stands out;
// the totals; and what the site shows. Null before the migration.
async function illnessQueue(env) {
  try {
    const today = londonDay();
    const { results } = await env.DB.prepare(`SELECT spot, received_on, count(*) AS n, count(DISTINCT swam_on) AS days,
      count(DISTINCT swam_on || symptoms || onset || coalesce(doctor, '-')) AS kinds, ${symptomCounts()}
      FROM illness WHERE received_on >= ? GROUP BY spot, received_on ORDER BY received_on DESC, n DESC LIMIT 300`).bind(addDays(today, -30)).all();
    const totals = await env.DB.prepare('SELECT count(*) AS held, coalesce(sum(received_on = ?), 0) AS arrived_today FROM illness').bind(today).first();
    return { on: illnessOn(env), min: ILLNESS_MIN, keep_days: ILLNESS_KEEP_DAYS, day: today, batches: results, ...totals, shown: (await illnessCounts(env)).spots };
  } catch (err) {
    if (noIllnessTable(err)) return null;
    throw err;
  }
}

// The operator deletes a batch: every report for one spot that arrived on one day.
async function deleteIllnessBatch(data, env) {
  check(isObject(data) && typeof data.spot === 'string' && SPOT_ID.test(data.spot) && realDay(data.received_on), 'say which spot and day');
  return withIllnessTable(async () => {
    const r = await env.DB.prepare('DELETE FROM illness WHERE spot = ? AND received_on = ?').bind(data.spot, data.received_on).run();
    return { deleted: r.meta.changes };
  });
}

// For testing the forecast: reports per spot and day of swimming, with the mix of symptoms, the days to
// the first one and the doctor answers. For the operator only: unlike the published counts, a row here can
// be one person. A later season joins it with the forecasts logged in forecast_points
// (src/dipcast/forecast_log.py) by spot and day.
async function illnessCsv(env) {
  return withIllnessTable(async () => {
    const { results } = await env.DB.prepare(`SELECT spot, swam_on, count(*) AS reports, ${symptomCounts()},
      sum(onset = 0) AS onset_0, sum(onset = 1) AS onset_1, sum(onset = 2) AS onset_2, sum(onset = 3) AS onset_3_or_more,
      sum(doctor = 1) AS doctor_yes, sum(doctor = 0) AS doctor_no
      FROM illness GROUP BY spot, swam_on ORDER BY swam_on, spot`).all();
    const cols = ['spot', 'swam_on', 'reports', ...ILLNESS_SYMPTOMS, 'onset_0', 'onset_1', 'onset_2', 'onset_3_or_more', 'doctor_yes', 'doctor_no'];
    const day = londonDay();
    const lines = [`# SwimSignal illness reports per spot and day of swimming, ${day}. Unverified reports. Private: a row can be one person's health.`,
      cols.join(','), ...results.map((r) => cols.map((c) => r[c] ?? 0).join(','))];
    return new Response(lines.join('\n') + '\n', { headers: { 'Content-Type': 'text/csv; charset=utf-8',
      'Content-Disposition': `attachment; filename="illness-${day}.csv"`, 'Cache-Control': 'private, no-store', ...SAFE } });
  });
}

// Daily: reports older than ILLNESS_KEEP_DAYS go. Before the migration there is nothing to delete.
export async function forgetOldIllness(env, now = Date.now()) {
  try {
    await env.DB.prepare('DELETE FROM illness WHERE received_on < ?').bind(addDays(londonDay(now), -ILLNESS_KEEP_DAYS)).run();
  } catch (err) { if (!noIllnessTable(err)) throw err; }
}

// ---- partners' water-sample files ----
// A group, club or lab that samples the water sends a file of results in the samples/ format (samples/README.md, version
// 2 for partners, docs/PARTNER-SAMPLES-CONTRACT-v1.md) from the partner page, with its name and an email address to
// reply to. It is the existing intake's format, not a new one: the operator takes a file from here into
// scripts/add_samples.py as it is. The Worker checks only the file's shape: the format's columns (rules.js,
// SAMPLE_COLUMNS, or version 1's), one supplier, between one and MAX_PARTNER_ROWS samples. It keeps the file whole,
// waiting for the operator, and never publishes it: no public route reads the table, and /published does not mention
// it. On /moderate the operator downloads the file, runs add_samples.py --dry-run on it, and agrees the permissions with
// the partner in writing before any result is used or shown; Accept then marks the file as taken, and Delete removes
// it. Every file, with the sender's contact details, is deleted PARTNER_KEEP_DAYS after it arrived. The sender's browser
// keeps a key that withdraws it at any time. Off until PARTNER_SAMPLES is "on"; the sender's delete, the operator's view
// and the daily deletion work either way, so switching it off never strands what is held.
// docs/PARTNER-PROGRAMME-2026-11.md has the rest.

const partnersOn = (env) => env.PARTNER_SAMPLES === 'on';
const EMAIL = /^[^\s@<>"]{1,64}@[^\s@<>"]+\.[^\s@<>".]{2,}$/;
const noPartnerTable = (err) => /no such table: partner_submissions/.test(String(err && err.message));
async function withPartnerTable(run) {
  try { return await run(); } catch (err) {
    if (noPartnerTable(err)) throw new Refused(503, 'The partner table is missing: npx wrangler d1 migrations apply swimsignal-reviews --remote');
    throw err;
  }
}

// A CSV file's rows, as RFC 4180 writes them: commas, quotes doubled inside quoted fields, line breaks inside quotes,
// CRLF or LF. A spreadsheet's byte-order mark is dropped. Blank lines are left out. Throws on an unclosed quote.
export function parseCsv(text) {
  const rows = [];
  let row = [], cell = '', quoted = false, i = 0;
  const t = text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
  const end = () => { row.push(cell); cell = ''; };
  const line = () => { end(); if (row.length > 1 || row[0] !== '') rows.push(row); row = []; };
  while (i < t.length) {
    const c = t[i];
    if (quoted) {
      if (c === '"' && t[i + 1] === '"') { cell += '"'; i += 2; continue; }
      if (c === '"') { quoted = false; i++; continue; }
      cell += c; i++; continue;
    }
    if (c === '"' && cell === '') { quoted = true; i++; continue; }
    if (c === ',') { end(); i++; continue; }
    if (c === '\r' && t[i + 1] === '\n') { line(); i += 2; continue; }
    if (c === '\n' || c === '\r') { line(); i++; continue; }
    cell += c; i++;
  }
  check(!quoted, 'the file has a quote that is never closed');
  if (cell !== '' || row.length) line();
  return rows;
}

// A sampling day as the format writes it, "2026-10-17 08:30" or "17/10/2026", as YYYY-MM-DD; null if neither.
const sampleDay = (v) => {
  const s = String(v || '').trim(), iso = /^(\d{4}-\d{2}-\d{2})/.exec(s), uk = /^(\d{2})\/(\d{2})\/(\d{4})/.exec(s);
  const day = iso ? iso[1] : uk ? `${uk[3]}-${uk[2]}-${uk[1]}` : null;
  return day && realDay(day) ? day : null;
};

// The shape the Worker checks: the format's columns, each once, in any order (version 2's, or version 1's); every row as
// long as the header; one supplier; one to MAX_PARTNER_ROWS samples. Returns the supplier, the row count and the first
// and last sampling day. Everything else is for scripts/add_samples.py, on the operator's computer.
export function partnerShape(text) {
  const rows = parseCsv(text);
  check(rows.length >= 2, 'the file needs the header row and at least one sample');
  const head = rows[0].map((h) => h.trim());
  const cols = head.length === SAMPLE_COLUMNS_V1.length ? SAMPLE_COLUMNS_V1 : SAMPLE_COLUMNS;
  const missing = cols.filter((c) => !head.includes(c)), extra = head.filter((h) => !cols.includes(h));
  check(!missing.length && !extra.length && new Set(head).size === head.length,
    `the columns are not the template's${missing.length ? `: missing ${missing.join(', ')}` : ''}${extra.length ? `; not in the template: ${extra.join(', ')}` : ''}`);
  const body = rows.slice(1);
  check(body.length <= MAX_PARTNER_ROWS, `at most ${MAX_PARTNER_ROWS} samples in one file; send the rest in another`);
  const bad = body.findIndex((r) => r.length !== head.length);
  check(bad < 0, `row ${bad + 2} has ${bad < 0 ? 0 : body[bad].length} cells, not ${head.length}`);
  const at = (name) => head.indexOf(name), names = new Set(body.map((r) => r[at('supplier')].trim()));
  check(names.size === 1, 'one supplier per file: every row needs the same supplier');
  const [supplier] = names;
  check(supplier && supplier.length <= 80, 'each row needs the supplier, the organisation the results are from');
  const days = body.map((r) => sampleDay(r[at('sampled_at')])).filter(Boolean).sort();
  return { supplier, rows: body.length, first: days[0] || null, last: days[days.length - 1] || null };
}

async function submitPartnerFile(request, env) {
  if (!partnersOn(env)) throw new Refused(404, 'Partner files are not switched on');
  const length = Number(request.headers.get('Content-Length'));
  check(length > 0, 'a file must say how long it is (Content-Length)');
  if (length > MAX_PARTNER_CSV + 16 * 1024) throw new Refused(413, 'The file is too large: send it by email');
  check((request.headers.get('Content-Type') || '').startsWith('multipart/form-data'), 'a file is sent as a form');
  if (await overLimit(request, env, 'partner')) throw new Refused(429, 'Too many files from this connection today');
  let form;
  try { form = await request.formData(); } catch { throw new Invalid('the form could not be read'); }
  const field = (name) => { const v = form.get(name); return typeof v === 'string' ? v : v === null ? '' : undefined; };
  if (field('website')) return { id: randomHex(10), token: b64url(crypto.getRandomValues(new Uint8Array(32))) };   // the hidden field: a script

  const organisation = cleanText(field('organisation'), MAX_PARTNER_ORG, true);
  check(organisation, 'say which group, club or lab the results are from');
  const contactName = cleanText(field('contact_name'), MAX_PARTNER_NAME, true);
  const email = cleanText(field('email'), MAX_PARTNER_EMAIL, true);
  check(EMAIL.test(email), 'give an email address SwimSignal can reply to');
  const message = cleanText(field('message'), MAX_PARTNER_MESSAGE);
  check(field('rights') === 'yes', 'confirm that these are your results, or that you may send them');
  const file = form.get('file');
  check(file && typeof file === 'object' && typeof file.arrayBuffer === 'function', 'attach the file of results');
  check(file.size > 0 && file.size <= MAX_PARTNER_CSV, `the file must be at most ${MAX_PARTNER_CSV / 1024} KB`);
  let text;
  try { text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()); } catch { throw new Invalid('save the file as CSV (UTF-8)'); }
  check(!/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(text), 'the file is not a CSV: save it as CSV (UTF-8)');
  const shape = partnerShape(text);
  const filename = cleanText(typeof file.name === 'string' ? file.name : '', 120, true) || 'results.csv';

  const id = randomHex(10), token = b64url(crypto.getRandomValues(new Uint8Array(32)));
  return withPartnerTable(async () => {
    // Check and insert in one statement, so simultaneous files cannot both take the last place in the queue.
    const stored = await env.DB.prepare(`INSERT INTO partner_submissions (id, organisation, contact_name, email, message, filename, csv, sha256,
      supplier, rows, first_day, last_day, status, created_at, token_hash)
      SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ? WHERE (SELECT count(*) FROM partner_submissions WHERE status = 'pending') < ? RETURNING id`)
      .bind(id, organisation, contactName, email, message, filename, text, await sha256(text), shape.supplier, shape.rows, shape.first, shape.last,
        nowISO(), await sha256(token), MAX_PENDING_PARTNER).first();
    if (!stored) throw new Refused(503, 'Too many files are waiting to be checked just now. Send it to hello@swimsignal.co.uk instead');
    return { id, token, rows: shape.rows };
  });
}

// The sender's browser keeps the file's id and key, and can withdraw it, contact details and all, at any time.
async function removeOwnPartnerFile(request, env) {
  const data = await readJson(request);
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  check(typeof data.token === 'string' && data.token.length <= 100, 'bad key');
  if (await overLimit(request, env, 'remove')) throw new Refused(429, 'Too many requests from this connection today');
  return withPartnerTable(async () => {
    const row = await env.DB.prepare('SELECT token_hash FROM partner_submissions WHERE id = ?').bind(id).first();
    if (!row) return undefined;   // already gone: what was asked for is true
    if (!(await same(row.token_hash, await sha256(data.token)))) throw new Refused(403, 'That key does not open this file');
    await env.DB.prepare('DELETE FROM partner_submissions WHERE id = ?').bind(id).run();
    return undefined;
  });
}

// For /moderate: every file held, without its text, newest first, with the switch's state. Null before the migration.
async function partnerQueue(env) {
  try {
    const { results } = await env.DB.prepare(`SELECT id, organisation, contact_name, email, message, filename, sha256, supplier, rows,
      first_day, last_day, status, created_at, decided_at FROM partner_submissions ORDER BY status = 'pending' DESC, created_at DESC LIMIT 100`).all();
    return { on: partnersOn(env), keep_days: PARTNER_KEEP_DAYS, pending: results.filter((r) => r.status === 'pending'),
      accepted: results.filter((r) => r.status === 'accepted') };
  } catch (err) {
    if (noPartnerTable(err)) return null;
    throw err;
  }
}

// A supplier's file name, as samples.py's slug: 'Example Swim Club' -> 'example-swim-club'.
const slugOf = (name) => String(name).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60) || 'partner';

// The file as sent, for the operator to check and keep. Never cached, never shown as a page.
async function servePartnerFile(env, id) {
  return withPartnerTable(async () => {
    const row = await env.DB.prepare('SELECT csv, supplier, created_at FROM partner_submissions WHERE id = ?').bind(id).first();
    if (!row) return reply(404, 'Not found');
    return new Response(row.csv, { headers: { 'Content-Type': 'text/csv; charset=utf-8', 'Cache-Control': 'private, no-store',
      'Content-Disposition': `attachment; filename="${slugOf(row.supplier)}-${row.created_at.slice(0, 10)}-${id}.csv"`, ...SAFE } });
  });
}

// Accept: the operator has checked the file and taken it to the private folder; it stays until its time to be deleted,
// so the sender can still withdraw it here. Delete: it goes now. Neither publishes anything.
async function decidePartnerFile(data, env) {
  check(isObject(data), 'body must be a JSON object');
  const id = checkId(data.id);
  check(['accept', 'delete'].includes(data.action), 'action must be accept or delete');
  return withPartnerTable(async () => {
    const row = await env.DB.prepare('SELECT status FROM partner_submissions WHERE id = ?').bind(id).first();
    if (!row) throw new Refused(404, 'No such file');
    if (data.action === 'delete') return env.DB.prepare('DELETE FROM partner_submissions WHERE id = ?').bind(id).run();
    await env.DB.prepare("UPDATE partner_submissions SET status = 'accepted', decided_at = ? WHERE id = ? AND status = 'pending'").bind(nowISO(), id).run();
  });
}

// Daily: files older than PARTNER_KEEP_DAYS go, with the sender's contact details. Before the migration there is nothing.
export async function forgetOldPartnerFiles(env, now = Date.now()) {
  try {
    await env.DB.prepare('DELETE FROM partner_submissions WHERE created_at < ?').bind(new Date(now - PARTNER_KEEP_DAYS * 86400_000).toISOString()).run();
  } catch (err) { if (!noPartnerTable(err)) throw err; }
}
