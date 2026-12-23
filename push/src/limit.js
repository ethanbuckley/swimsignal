// Daily limits on POST /subscribe. Each accepted request writes to KV, whose free allowance (1,000 writes a
// day) the account's other Workers share, and the Origin check can be forged outside a browser. The counts
// are kept in D1, not KV, so that counting does not spend the allowance it protects: the reviews service's
// database and its `hits` table (reviews/migrations/0001_reviews.sql), whose daily cron deletes old days.
export const PER_CONNECTION = 60;   // subscribes a day from one connection; phones on one mobile network can share it
export const FOR_EVERYONE = 300;    // and from all of them together, which leaves the rest of the KV writes

// An IPv4 address whole, an IPv6 one by its first 64 bits (the block one home or phone is given).
// The same rule as reviews/src/index.js, connectionOf.
export function connectionOf(ip) {
  const a = String(ip || '').trim().toLowerCase();
  if (!a.includes(':')) return a || 'unknown';
  if (a.includes('.')) return a.slice(a.lastIndexOf(':') + 1);
  const [head, tail] = a.split('::'), h = head ? head.split(':') : [], t = tail ? tail.split(':') : [];
  const groups = tail === undefined ? h : [...h, ...Array(Math.max(0, 8 - h.length - t.length)).fill('0'), ...t];
  return groups.slice(0, 4).map((g) => g.padStart(4, '0')).join(':') + '::/64';
}

// A keyed hash of the connection and the day, so the table never holds an address.
async function hashed(secret, text) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const mac = new Uint8Array(await crypto.subtle.sign('HMAC', key, enc.encode(text)));
  return Array.from(mac.slice(0, 16), (b) => b.toString(16).padStart(2, '0')).join('');
}

async function count(db, key, day) {
  const row = await db.prepare('INSERT INTO hits (key, day, n) VALUES (?, ?, 1) ON CONFLICT (key, day) DO UPDATE SET n = n + 1 RETURNING n')
    .bind(key, day).first();
  return row.n;
}

// True when this request is over a limit. With no database bound, or one that fails, nothing is refused:
// a fault in the counting must not stop people turning alerts on.
export async function overSignupLimit(request, env, now, log = console.log) {
  if (!env.DB) return false;
  try {
    const day = new Date(now).toISOString().slice(0, 10);
    const ip = connectionOf(request.headers.get('CF-Connecting-IP'));
    const mine = await hashed(env.VAPID_PRIVATE_KEY || 'no key', `push|${day}|${ip}`);
    if (await count(env.DB, mine, day) > PER_CONNECTION) return true;   // before the total, so one caller cannot fill it
    return await count(env.DB, 'push-all', day) > FOR_EVERYONE;
  } catch (err) {
    log(`limit: not counted: ${err?.message}`);
    return false;
  }
}
