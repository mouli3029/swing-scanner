import test from 'node:test';
import assert from 'node:assert/strict';
import { tradeMarkers } from './chartData.ts';

test('entry is shown without an exit', () => {
  assert.deepEqual(
    tradeMarkers({ fill_date: '2026-12-11' }).map((m) => m.label),
    ['Entry'],
  );
  assert.equal(tradeMarkers({ entry_date: '2026-12-11' })[0].date, '2026-12-11');
});
test('exit is independent and planned entry prices do not invent a fill date', () => {
  assert.deepEqual(
    tradeMarkers({ exit_date: '2026-12-12' }).map((m) => m.label),
    ['Exit'],
  );
  assert.equal(tradeMarkers({ entry: 750, date: '2026-12-11' }).length, 0);
  assert.equal(tradeMarkers({ fill_date: '2026-12-11', exit_date: '2026-12-12' }).length, 2);
});

test('viewport zoom and pan stay within available history', async () => {
  const { candleWindow, zoomWindow } = await import('./chartData.ts');
  const initial = candleWindow(500, 66);
  assert.deepEqual(initial, { start: 434, end: 500, count: 66 });
  assert.equal(zoomWindow(500, initial, 0.7).end, 500);
  assert.equal(candleWindow(500, 66, -100).start, 0);
  assert.equal(candleWindow(500, 66, 900).end, 500);
  const earlier = candleWindow(500, 66, 200);
  const zoomed = zoomWindow(500, earlier, 0.7);
  assert.ok(Math.abs((zoomed.start + zoomed.end) / 2 - 167) <= 1);
  assert.deepEqual(candleWindow(5, 66), { start: 0, end: 5, count: 5 });
});

test('daily price and volume changes use previous trading candle', async () => {
  const { dailyChanges } = await import('./chartData.ts');
  const candles = [
    { date: '2026-12-11', close: 100, volume: 1000 },
    { date: '2026-12-14', close: 102.5, volume: 500 },
  ];
  const result = dailyChanges(candles, 1);
  assert.ok(Math.abs((result.pricePct ?? NaN) - 2.5) < 1e-10);
  assert.equal(result.volumePct, -50);
  assert.deepEqual(dailyChanges(candles, 0), { pricePct: null, volumePct: null });
  assert.equal(
    dailyChanges([{ date: '2026-12-11', close: 0, volume: 0 }, candles[1]], 1).volumePct,
    null,
  );
});

test('daily changes reject missing sessions and partial volume', async () => {
  const { dailyChanges } = await import('./chartData.ts');
  const bars = [
    { date: '2026-12-24', close: 100, volume: 1000 },
    { date: '2026-12-29', close: 110, volume: 100, previous_session: '2026-12-28', partial: true },
  ];
  assert.deepEqual(dailyChanges(bars, 1), { pricePct: null, volumePct: null });
  assert.deepEqual(
    dailyChanges(
      bars.map(({ previous_session, ...r }) => r),
      1,
    ),
    { pricePct: null, volumePct: null },
  );
  bars[1].previous_session = '2026-12-24';
  assert.ok(Math.abs((dailyChanges(bars, 1).pricePct ?? NaN) - 10) < 1e-10);
  assert.equal(dailyChanges(bars, 1).volumePct, null);
});
