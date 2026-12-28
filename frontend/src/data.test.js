import test from 'node:test';
import assert from 'node:assert/strict';
import { enrichHoldings, filterHoldings, sortRows } from './data.js';

test('holdings totals and allocation use quantity and prices', () => {
  const rows = enrichHoldings([
    {tradingsymbol:'ABC',quantity:2,average_price:100,last_price:120,pnl:40},
    {tradingsymbol:'XYZ',quantity:1,average_price:100,last_price:60,pnl:-40}
  ], [{symbol:'ABC',cap_band:'Large',market_cap_cr:25000}]);
  assert.equal(rows[0].value, 240);
  assert.equal(rows[0].weight, 80);
  assert.equal(rows[0].return_pct, 20);
  assert.equal(rows[1].cap_band, 'Unknown');
  assert.deepEqual(filterHoldings(rows, {cap:'Large',performance:'Gainers'}).map(r => r.tradingsymbol), ['ABC']);
  assert.deepEqual(filterHoldings(rows, {query:'xyz',performance:'Losers'}).map(r => r.tradingsymbol), ['XYZ']);
});

test('sorting keeps missing values last in either direction', () => {
  const rows = [{v:null},{v:2},{v:10}];
  assert.deepEqual(sortRows(rows,'v','asc').map(r => r.v), [2,10,null]);
  assert.deepEqual(sortRows(rows,'v','desc').map(r => r.v), [10,2,null]);
  assert.equal(rows[0].v, null);
});
