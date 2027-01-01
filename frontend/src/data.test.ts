import test from 'node:test';
import assert from 'node:assert/strict';
import { enrichHoldings, filterHoldings, sortRows } from './data.ts';

test('holdings totals and allocation use quantity and prices', () => {
  const rows = enrichHoldings(
    [
      { tradingsymbol: 'ABC', quantity: 2, average_price: 100, last_price: 120, pnl: 40 },
      { tradingsymbol: 'XYZ', quantity: 1, average_price: 100, last_price: 60, pnl: -40 },
    ],
    [{ symbol: 'ABC', cap_band: 'Large', market_cap_cr: 25000 }],
  );
  assert.equal(rows[0].value, 240);
  assert.equal(rows[0].weight, 80);
  assert.equal(rows[0].return_pct, 20);
  assert.equal(rows[1].cap_band, 'Unknown');
  assert.deepEqual(
    filterHoldings(rows, { cap: 'Large', performance: 'Gainers' }).map((r) => r.tradingsymbol),
    ['ABC'],
  );
  assert.deepEqual(
    filterHoldings(rows, { query: 'xyz', performance: 'Losers' }).map((r) => r.tradingsymbol),
    ['XYZ'],
  );
});

test('sorting keeps missing values last in either direction', () => {
  const rows = [{ v: null }, { v: 2 }, { v: 10 }];
  assert.deepEqual(
    sortRows(rows, 'v', 'asc').map((r) => r.v),
    [2, 10, null],
  );
  assert.deepEqual(
    sortRows(rows, 'v', 'desc').map((r) => r.v),
    [10, 2, null],
  );
  assert.equal(rows[0].v, null);
});

test('portfolio daily change is weighted by previous value', async () => {
  const { portfolioSummary } = await import('./data.ts');
  const rows = enrichHoldings(
    [
      {
        tradingsymbol: 'ABC',
        quantity: 2,
        average_price: 90,
        last_price: 110,
        close_price: 100,
        day_change: 10,
      },
      {
        tradingsymbol: 'XYZ',
        quantity: 1,
        average_price: 190,
        last_price: 180,
        close_price: 200,
        day_change: -20,
      },
    ],
    [],
  );
  const summary = portfolioSummary(rows);
  assert.equal(summary.invested, 370);
  assert.equal(summary.value, 400);
  assert.equal(summary.pnl, 30);
  assert.equal(summary.dayPnl, 0);
  assert.equal(summary.dayPct, 0);
  assert.equal(portfolioSummary([{ ...rows[0], close_price: null }]).dayPct, null);
});
