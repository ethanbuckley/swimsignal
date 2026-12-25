import { test } from 'node:test';
import assert from 'node:assert/strict';
import worker from '../src/index.js';
import { FOR_EVERYONE, PER_CONNECTION, connectionOf } from '../src/limit.js';
import { FakeKV, makeUserAgent } from './helpers.js';

const ORIGIN = 'https://swimsignal.co.uk';

// Just enough of D1 for the one statement limit.js runs.
const fakeDB = (rows = new Map()) => ({ rows, prepare: () => ({ bind: (key, day) => ({ first: async () => {
  const k = `${key}|${day}`; rows.set(k, (rows.get(k) || 0) + 1); return { n: rows.get(k) };
} }) }) });
const makeEnv = (db = fakeDB()) => ({ PUSH: new FakeKV(), DB: db, ALLOWED_ORIGIN: ORIGIN, VAPID_PRIVATE_KEY: 'test' });
const call = (env, path, body, ip = '192.0.2.1') => worker.fetch(new Request('https://w.example.workers.dev' + path, {
  method: 'POST', headers: { Origin: ORIGIN, 'CF-Connecting-IP': ip }, body: JSON.stringify(body) }), env);
const sub = (n) => makeUserAgent(`https://fcm.googleapis.com/fcm/send/${n}`).subscription;

test('one connection is refused past its daily limit, and nothing more is stored', async () => {
  const env = makeEnv();
  for (let i = 0; i < PER_CONNECTION; i++) assert.equal((await call(env, '/subscribe', { subscription: sub(i), spots: ['a'] })).status, 204);
  const res = await call(env, '/subscribe', { subscription: sub('more'), spots: ['a'] });
  assert.equal(res.status, 429);
  assert.equal(res.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.equal(env.PUSH.map.size, PER_CONNECTION);
  assert.equal((await call(env, '/subscribe', { subscription: sub('other'), spots: ['a'] }, '192.0.2.2')).status, 204);
});

test('everyone together is limited too, and alerts can still be turned off', async () => {
  const env = makeEnv();
  const first = sub('first');
  await call(env, '/subscribe', { subscription: first, spots: ['a'] });
  const all = [...env.DB.rows.keys()].find((k) => k.startsWith('push-all|'));
  env.DB.rows.set(all, FOR_EVERYONE);
  assert.equal((await call(env, '/subscribe', { subscription: sub('late'), spots: ['a'] }, '192.0.2.9')).status, 429);
  assert.equal((await call(env, '/unsubscribe', { endpoint: first.endpoint })).status, 204);
  assert.equal(env.PUSH.map.size, 0);
});

test('the table holds no address', async () => {
  const env = makeEnv();
  await call(env, '/subscribe', { subscription: sub(1), spots: ['a'] });
  assert.ok([...env.DB.rows.keys()].every((k) => !k.includes('192.0.2.1')));
});

test('a failing or missing database refuses nobody', async () => {
  for (const db of [undefined, { prepare: () => { throw new Error('no such table: hits'); } }]) {
    const env = { ...makeEnv(), DB: db };
    assert.equal((await call(env, '/subscribe', { subscription: sub(1), spots: ['a'] })).status, 204);
  }
});

test('an IPv6 address is counted by its first 64 bits', () => {
  assert.equal(connectionOf('2001:db8:1:2:aaaa::1'), connectionOf('2001:db8:1:2:bbbb::2'));
});
