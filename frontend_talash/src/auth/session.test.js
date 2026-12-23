import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';

import { endSession, getSession, parseSession, startSession, subscribe } from './session.js';

beforeEach(() => {
  const stored = new Map();
  globalThis.localStorage = {
    getItem: (key) => stored.get(key) ?? null,
    setItem: (key, value) => stored.set(key, value),
    removeItem: (key) => stored.delete(key),
  };
  globalThis.window = new EventTarget();
});

test('a session lasts until it expires', () => {
  startSession('staff', { access_token: 'abc', expires_in: 60 });
  const session = getSession();
  assert.deepEqual([session.username, session.token], ['staff', 'abc']);

  const text = JSON.stringify(session);
  assert.ok(parseSession(text, session.expiresAt - 1));
  assert.equal(parseSession(text, session.expiresAt), null);
});

test('missing or damaged data means signed out', () => {
  for (const text of [null, '', '{broken', '[]', '{}', '{"token":"abc"}', '{"expiresAt":9999999999999}']) {
    assert.equal(parseSession(text), null);
  }
});

test('subscribers hear about changes in this tab and in others', () => {
  let calls = 0;
  const unsubscribe = subscribe(() => { calls += 1; });
  startSession('staff', { access_token: 'abc', expires_in: 60 });
  endSession();
  assert.equal(getSession(), null);
  window.dispatchEvent(new Event('storage'));
  assert.equal(calls, 3);

  unsubscribe();
  endSession();
  window.dispatchEvent(new Event('storage'));
  assert.equal(calls, 3);
});
