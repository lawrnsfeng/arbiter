import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadDesign } from '../src/tokens.mjs';
import { paintSequence, sequenceTwin } from '../src/paint-sequence.mjs';

const design = loadDesign();
const s = {
  id: 'login',
  title: 'Login',
  actors: [
    { id: 'u', label: 'Browser' },
    { id: 'api', label: 'API' },
    { id: 'db', label: 'Database' },
  ],
  items: [
    { type: 'msg', from: 'u', to: 'api', label: 'POST /login', style: 'call' },
    { type: 'phase', label: 'Check password' },
    { type: 'msg', from: 'api', to: 'db', label: 'select user', style: 'call' },
    { type: 'msg', from: 'db', to: 'api', label: 'row', style: 'return' },
    { type: 'msg', from: 'api', to: 'u', label: 'set cookie', style: 'return' },
  ],
};

test('three actors and four messages give four message paths, returns dashed with open heads', () => {
  const svg = paintSequence(s, design);
  const msgs = svg.match(/<path class="msg[^"]*"[^>]*>/g);
  assert.equal(msgs.length, 4);
  assert.equal(msgs.filter((m) => m.includes('msg dashed')).length, 2);
  assert.ok(msgs.filter((m) => m.includes('msg dashed')).every((m) => m.includes('-ao)')));
  assert.ok(msgs.filter((m) => m.startsWith('<path class="msg"')).every((m) => m.includes('-af)')));
  assert.equal((svg.match(/class="lifeline"/g) || []).length, 3);
  assert.match(svg, /class="phase"/);
  assert.doesNotMatch(svg, /style=/);
});

test('an async message is a solid line with an open head; every message carries its ends, kind and number for selection', () => {
  const a = { ...s, items: [...s.items, { type: 'msg', from: 'api', to: 'db', label: 'audit', style: 'async' }] };
  const svg = paintSequence(a, design);
  assert.match(svg, /<g class="m" data-from="api" data-to="db" data-kind="async" data-n="5"><path class="hit"[^>]*\/><path class="msg" [^>]*-ao\)"/);
  assert.equal((svg.match(/<g class="m" /g) || []).length, 5);
  // the lifeline sits inside its actor, so selecting the actor highlights its lifeline too
  assert.match(svg, /<g class="actor" data-node="db"[^>]*><path class="lifeline"/);
});

test('the text twin keeps message order and marks returns', () => {
  assert.deepEqual(sequenceTwin(s), ['Browser → API: POST /login', '— Check password —', 'API → Database: select user', 'Database → API: row (return)', 'API → Browser: set cookie (return)']);
});
