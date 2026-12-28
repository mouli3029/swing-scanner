import test from 'node:test';
import assert from 'node:assert/strict';
import { tradeMarkers } from './chartData.js';

test('entry is shown without an exit', () => {
  assert.deepEqual(tradeMarkers({fill_date:'2026-12-11'}).map(m => m.label), ['Entry']);
  assert.equal(tradeMarkers({entry_date:'2026-12-11'})[0].date, '2026-12-11');
});
test('exit is independent and planned entry prices do not invent a fill date', () => {
  assert.deepEqual(tradeMarkers({exit_date:'2026-12-12'}).map(m => m.label), ['Exit']);
  assert.equal(tradeMarkers({entry:750,date:'2026-12-11'}).length, 0);
  assert.equal(tradeMarkers({fill_date:'2026-12-11',exit_date:'2026-12-12'}).length, 2);
});
