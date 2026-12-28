export const number = value => value == null || !Number.isFinite(Number(value)) ? '—' : Number(value).toLocaleString('en-IN', { maximumFractionDigits: 2 });
export const rupees = value => value == null ? '—' : '₹' + number(value);
export const percent = value => value == null || !Number.isFinite(Number(value)) ? '—' : (Number(value) > 0 ? '+' : '') + number(value) + '%';
export const tone = value => value == null || Number(value) === 0 ? 'neutral' : Number(value) > 0 ? 'positive' : 'negative';

export function enrichHoldings(holdings, metadata) {
  const lookup = new Map(metadata.map(item => [item.symbol, item]));
  const rows = holdings.map(h => {
    const meta = lookup.get(h.tradingsymbol) || {};
    const invested = Number(h.quantity || 0) * Number(h.average_price || 0);
    const value = Number(h.quantity || 0) * Number(h.last_price || 0);
    const pnl = h.pnl == null ? value - invested : Number(h.pnl);
    return { ...h, ...meta, invested, value, pnl, return_pct: invested ? pnl / invested * 100 : null,
      cap_band: meta.cap_band || 'Unknown' };
  });
  const total = rows.reduce((sum, row) => sum + row.value, 0);
  return rows.map(row => ({ ...row, weight: total ? row.value / total * 100 : 0 }));
}

export function sortRows(rows, key, direction) {
  if (!key) return [...rows];
  return [...rows].sort((a, b) => {
    const x = a[key], y = b[key];
    if (x == null && y == null) return 0;
    if (x == null) return 1;
    if (y == null) return -1;
    const cmp = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), 'en', { numeric: true });
    return direction === 'asc' ? cmp : -cmp;
  });
}

export function filterHoldings(rows, { query = '', cap = 'All', performance = 'All' }) {
  const q = query.trim().toLowerCase();
  return rows.filter(r => (!q || [r.tradingsymbol, r.sector].some(v => String(v || '').toLowerCase().includes(q)))
    && (cap === 'All' || r.cap_band === cap)
    && (performance === 'All' || (performance === 'Gainers' ? r.pnl > 0 : performance === 'Losers' ? r.pnl < 0 : r.pnl === 0)));
}

export function exportCsv(rows, columns, filename) {
  const escape = v => {
    let s = String(v ?? '');
    if (typeof v === 'string' && /^[=+@\t\r-]/.test(s)) s = "'" + s;
    return '"' + s.replace(/"/g, '""') + '"';
  };
  const csv = [columns.map(c => escape(c.label)).join(','), ...rows.map(r => columns.map(c => escape(r[c.key])).join(','))].join('\r\n');
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a'); a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
