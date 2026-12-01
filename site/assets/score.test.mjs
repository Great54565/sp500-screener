import { test } from 'node:test';
import assert from 'node:assert/strict';
import { combine, normalizeWeights, isStale, DEFAULT_WEIGHTS } from './score.js';

test('combine is a weighted mean', () => {
  assert.equal(combine({ v: 50, q: 100, d: 0 }, { v: 40, q: 40, d: 20 }), 60);
});

test('combine re-weights around a null factor', () => {
  assert.equal(combine({ v: null, q: 80, d: 20 }, { v: 40, q: 40, d: 20 }), 60);
});

test('combine of all-null is null', () => {
  assert.equal(combine({ v: null, q: null, d: null }, DEFAULT_WEIGHTS), null);
});

test('all-zero weights fall back to defaults', () => {
  assert.deepEqual(normalizeWeights({ v: 0, q: 0, d: 0 }), DEFAULT_WEIGHTS);
  assert.deepEqual(normalizeWeights({ v: 10, q: 0, d: 0 }), { v: 10, q: 0, d: 0 });
  assert.deepEqual(normalizeWeights(null), DEFAULT_WEIGHTS);
});

test('combine never divides by zero', () => {
  assert.equal(combine({ v: 70, q: null, d: null }, { v: 0, q: 0, d: 0 }), 70);
});

test('stale after more than 3 weekdays, counted on the New York calendar', () => {
  // 05:00 Tue in Bangkok = 17:00 Mon 30 Nov in New York
  const now = new Date('2026-12-01T05:00:00+07:00');
  assert.equal(isStale('2026-11-30', now), false);
  assert.equal(isStale('2026-11-25', now), false); // Thu, Fri, Mon missed = 3
  assert.equal(isStale('2026-11-24', now), true);  // 4 weekdays
  assert.equal(isStale(null, new Date('2026-12-01')), true);
});
