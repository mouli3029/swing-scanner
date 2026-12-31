import type {
  Column,
  Headline,
  MarketQuote,
  Metadata,
  MonthlyData,
  Movers,
  PortfolioData,
  PortfolioHeadline,
  Quote,
  Row,
  Scan,
  Selection,
  Signal,
  SymbolHandler,
} from './types';
import { errorMessage } from './types';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import Portfolio from './Portfolio';
import StockDetail from './StockDetail';
import MonthlyPerformance from './MonthlyPerformance';
import { Badge, ExportButton, Heading, Metric, Table } from './components';
import { number, percent, rupees, tone } from './data';
import { api, apiBase } from './api';
import './style.css';

const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const planColumns: Column<Signal>[] = [
  { key: 'symbol', label: 'Symbol', render: (v) => <strong>{v}</strong> },
  ...[
    ['entry', 'Entry'],
    ['stop', 'Stop'],
    ['target', 'Target'],
  ].map(([key, label]) => ({ key, label, numeric: true, render: rupees })),
  { key: 'risk_pct', label: 'Risk %', numeric: true, render: percent },
  { key: 'score', label: 'Score', numeric: true, render: number },
];
const historyColumns: Column<Signal>[] = [
  { key: 'date', label: 'Session' },
  ...planColumns.slice(0, 1),
  {
    key: 'ltp',
    label: 'LTP',
    numeric: true,
    render: (v, r) => (
      <span title={[r.ltp_source, r.ltp_as_of].filter(Boolean).join(' · ')}>
        {rupees(v)}
        {v != null && <small>{r.ltp_source}</small>}
      </span>
    ),
  },
  ...planColumns.slice(1),
  { key: 'status', label: 'Status', render: (v) => <Badge>{v}</Badge> },
  { key: 'exit_date', label: 'Exit date' },
  { key: 'r', label: 'Result (R)', numeric: true, render: number },
];
const pages = ['Overview', 'Daily scan', 'Backtest', 'Portfolio'];
const icons = ['◫', '⌕', '▤', '◉'];

function RecordsView({
  history = false,
  rows,
  onAction,
  busy,
  selected,
  setDay,
  scans,
  priceStatus,
  refreshPrices,
  onSymbol,
  monthlyData,
}: {
  history?: boolean;
  rows: Signal[];
  onAction: () => void;
  busy: string;
  selected?: Scan;
  setDay?: (day: string) => void;
  scans?: Scan[];
  priceStatus?: string;
  refreshPrices?: () => void;
  onSymbol: SymbolHandler;
  monthlyData?: MonthlyData | null;
}) {
  const [query, setQuery] = useState(''),
    [status, setStatus] = useState('All');
  const statuses = [...new Set(rows.map((r) => r.status).filter(Boolean))].sort();
  const filtered = rows.filter(
    (r) =>
      String(r.symbol || '')
        .toLowerCase()
        .includes(query.toLowerCase().trim()) &&
      (status === 'All' || r.status === status),
  );
  const cols = history ? historyColumns : planColumns;
  return (
    <>
      <Heading
        eyebrow="Trade research"
        title={history ? 'Backtest outcomes' : 'Daily scan'}
        description={
          history
            ? 'Track outcomes across the latest ' +
              (monthlyData?.retention_sessions || 100) +
              ' saved trading sessions.'
            : 'Review saved setups and their planned entry, stop and target.'
        }
      >
        {history && <button onClick={refreshPrices}>Refresh prices</button>}
        <button className="primary" onClick={onAction} disabled={!!busy}>
          {history ? 'Refresh outcomes' : 'Update and scan'}
        </button>
      </Heading>
      {history && <MonthlyPerformance data={monthlyData} />}
      <section className="panel">
        <div className="section-head">
          <div>
            <h2>{history ? 'Tracked signals' : 'Scan results'}</h2>
            <p>{filtered.length} records</p>
          </div>
          <ExportButton
            rows={filtered}
            columns={cols}
            name={history ? 'signal-outcomes.csv' : 'scan-results.csv'}
          />
        </div>
        <div className="filters">
          {!history && (scans?.length ?? 0) > 0 && (
            <label>
              Session
              <select value={selected?.date || ''} onChange={(e) => setDay?.(e.target.value)}>
                {scans?.map((s) => (
                  <option key={s.date}>{s.date}</option>
                ))}
              </select>
            </label>
          )}
          <label className="search">
            Symbol
            <input
              placeholder="Search symbol"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          {history && (
            <label>
              Status
              <select value={status} onChange={(e) => setStatus(e.target.value)}>
                {['All', ...statuses].map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </label>
          )}
        </div>
        {history && (
          <p className="hint" role="status">
            {priceStatus}
          </p>
        )}
        {!history && <p className="hint">Updating prices and scanning may take several minutes.</p>}
        <Table
          rows={filtered}
          columns={cols}
          onSymbol={(r) => onSymbol(r, history)}
          initialSort={history ? 'date' : 'score'}
          empty="No matching records."
        />
      </section>
    </>
  );
}
function Overview({ market, news }: { market: MarketQuote[]; news: Headline[] }) {
  return (
    <>
      <Heading
        eyebrow="Market workspace"
        title="Market overview"
        description="Latest available index quotes and market headlines."
      />
      <section className="market-grid">
        {market.map((m) => (
          <article className="market-card" key={m.name}>
            <div className="market-name">{m.name}</div>
            <strong>{number(m.value)}</strong>
            <Badge kind={tone(m.change_pct)}>{percent(m.change_pct)}</Badge>
            <small>
              {m.timestamp
                ? new Date(m.timestamp).toLocaleString('en-IN', {
                    timeZone: 'Asia/Kolkata',
                    dateStyle: 'medium',
                    timeStyle: 'short',
                  }) + ' IST'
                : 'Quote unavailable'}
            </small>
          </article>
        ))}
      </section>
      <section className="panel">
        <div className="section-head">
          <div>
            <h2>Market news</h2>
            <p>Latest headlines from the market feed</p>
          </div>
        </div>
        {news.length ? (
          news.map((n, i) => (
            <div className="headline" key={i}>
              <a href={n.link} target="_blank" rel="noreferrer">
                {n.title}
              </a>
              <small>
                {n.source} · {n.published}
              </small>
            </div>
          ))
        ) : (
          <div className="empty">No headlines available.</div>
        )}
      </section>
    </>
  );
}
function App() {
  const [stock, setStock] = useState<Selection | null>(null);
  const closeStock = useCallback(() => setStock(null), []);
  const openStock = useCallback((row: Row, tracked = false) => {
    const exchange = row.exchange || 'NSE';
    if (!['NSE', 'BSE'].includes(exchange)) return;
    const symbol = row.symbol || row.tradingsymbol;
    if (!symbol) return;
    setStock({ symbol, exchange, trade: tracked ? { ...row, symbol } : null });
  }, []);
  const [access, setAccess] = useState(false),
    [password, setPassword] = useState('');
  const [tab, setTab] = useState('Overview'),
    [market, setMarket] = useState<MarketQuote[]>([]),
    [news, setNews] = useState<Headline[]>([]);
  const [monthlyData, setMonthlyData] = useState<MonthlyData | null>(null);
  const [scans, setScans] = useState<Scan[]>([]),
    [history, setHistory] = useState<Signal[]>([]),
    [day, setDay] = useState('');
  const [portfolio, setPortfolio] = useState<PortfolioData | null>(null),
    [portfolioError, setPortfolioError] = useState('');
  const [metadata, setMetadata] = useState<Metadata[]>([]),
    [metadataLoading, setMetadataLoading] = useState(false),
    [metadataError, setMetadataError] = useState(false);
  const [prices, setPrices] = useState<Record<string, Quote>>({}),
    [priceStatus, setPriceStatus] = useState('');
  const [movers, setMovers] = useState<Movers | null>(null),
    [moversError, setMoversError] = useState('');
  const [portfolioNews, setPortfolioNews] = useState<PortfolioHeadline[]>([]),
    [newsError, setNewsError] = useState('');
  const [busy, setBusy] = useState(''),
    [error, setError] = useState('');
  const refresh = useCallback(async () => {
    setBusy('Refreshing dashboard');
    setError('');
    // Independent requests allow available sections to refresh even if one feed fails.
    const results = await Promise.allSettled([
      api<MarketQuote[]>('/market'),
      api<Headline[]>('/news'),
      api<Scan[]>('/scans'),
      api<Signal[]>('/history'),
      api<MonthlyData>('/history/monthly'),
    ] as const);
    const [marketResult, newsResult, scansResult, historyResult, monthlyResult] = results;
    if (marketResult.status === 'fulfilled') setMarket(marketResult.value);
    if (newsResult.status === 'fulfilled') setNews(newsResult.value);
    if (scansResult.status === 'fulfilled') setScans(scansResult.value);
    if (historyResult.status === 'fulfilled') setHistory(historyResult.value);
    if (monthlyResult.status === 'fulfilled') setMonthlyData(monthlyResult.value);
    const failures = results.filter((r) => r.status === 'rejected');
    if (failures.length) setError(failures.map((r) => errorMessage(r.reason)).join(' · '));
    setBusy('');
  }, []);
  const loadPortfolio = useCallback(async () => {
    if (!sessionStorage.getItem('kite_session')) {
      setPortfolio(null);
      return;
    }
    setPortfolioError('');
    setMetadata([]);
    setMetadataError(false);
    setPortfolioNews([]);
    setNewsError('');
    try {
      const data = await api<PortfolioData>('/portfolio');
      setPortfolio(data);
      setMovers(null);
      setMoversError('');
      api<Movers>('/portfolio/movers')
        .then(setMovers)
        .catch((e) => setMoversError(errorMessage(e)));
      const symbols = [...new Set((data.holdings || []).map((h) => h.tradingsymbol))].slice(0, 100);
      if (symbols.length) {
        setMetadataLoading(true);
        api<Metadata[]>('/portfolio/metadata', {
          method: 'POST',
          body: JSON.stringify({ symbols }),
        })
          .then(setMetadata)
          .catch(() => setMetadataError(true))
          .finally(() => setMetadataLoading(false));
      }
      api<PortfolioHeadline[]>('/portfolio/news')
        .then(setPortfolioNews)
        .catch((e) => setNewsError(errorMessage(e)));
    } catch (e) {
      setPortfolioError(errorMessage(e));
      setPortfolio(null);
    }
  }, []);
  useEffect(() => {
    api('/access', { method: 'POST' })
      .then(() => setAccess(true))
      .catch(() => {});
  }, []);
  useEffect(() => {
    if (!access) return;
    async function initialize() {
      const code = new URLSearchParams(location.hash.slice(1)).get('kite_code');
      if (code) {
        window.history.replaceState(null, '', location.pathname + location.search);
        try {
          const result = await api<{ session: string }>('/zerodha/exchange', {
            method: 'POST',
            body: JSON.stringify({ code }),
          });
          sessionStorage.setItem('kite_session', result.session);
          setTab('Portfolio');
        } catch (e) {
          setPortfolioError(errorMessage(e));
        }
      }
      refresh();
      loadPortfolio();
    }
    initialize();
  }, [access, refresh, loadPortfolio]);
  async function scan() {
    setBusy('Updating prices and scanning');
    setError('');
    try {
      const { job } = await api<{ job: string }>('/scan', { method: 'POST' });
      while (true) {
        await pause(2500);
        const state = await api<{ status: string; message?: string }>('/scan/' + job);
        if (state.status === 'error') throw new Error(state.message);
        if (state.status === 'done') break;
      }
      setDay('');
      const [s, h, m] = await Promise.all([
        api<Scan[]>('/scans'),
        api<Signal[]>('/history'),
        api<MonthlyData>('/history/monthly'),
      ]);
      setScans(s);
      setHistory(h);
      setMonthlyData(m);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy('');
    }
  }
  const refreshPrices = useCallback(async () => {
    setPriceStatus('Loading latest prices…');
    try {
      const data = await api<Record<string, Quote>>('/history/prices');
      setPrices(data);
      setPriceStatus(
        'Prices refreshed ' +
          new Date().toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata' }) +
          ' IST. Kite when connected, otherwise delayed Yahoo data.',
      );
    } catch (e) {
      setPriceStatus('Price refresh failed: ' + errorMessage(e));
    }
  }, []);
  useEffect(() => {
    if (access && tab === 'Backtest') refreshPrices();
  }, [access, tab, refreshPrices]);
  async function refreshOutcomes() {
    setBusy('Checking tracked prices');
    setError('');
    try {
      await api('/history/refresh', { method: 'POST' });
      const [h, m] = await Promise.all([
        api<Signal[]>('/history'),
        api<MonthlyData>('/history/monthly'),
      ]);
      setHistory(h);
      setMonthlyData(m);
      await refreshPrices();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy('');
    }
  }
  const pricedHistory = useMemo(
    () =>
      history.map((r) => ({
        ...r,
        ltp: prices[r.symbol]?.ltp ?? null,
        ltp_source: prices[r.symbol]?.source,
        ltp_as_of: prices[r.symbol]?.as_of,
      })),
    [history, prices],
  );
  const selected = scans.find((s) => s.date === day) || scans[0];
  if (!access)
    return (
      <main className="login">
        <form
          className="panel"
          onSubmit={async (e) => {
            e.preventDefault();
            sessionStorage.setItem('desk_key', password);
            try {
              await api('/access', { method: 'POST' });
              setAccess(true);
              setError('');
            } catch (err) {
              setError(errorMessage(err));
            }
          }}
        >
          <div className="eyebrow">Market workspace</div>
          <h1>Personal Equity Manager</h1>
          <p>Enter your dashboard password to continue.</p>
          <label>
            Dashboard password
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <button className="primary">Open dashboard</button>
          {error && <p className="error">{error}</p>}
        </form>
      </main>
    );
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="logo">P</span>
          <div>
            Personal Equity Manager<small>Market workspace</small>
          </div>
        </div>
        <div className="nav-label">Workspace</div>
        <nav aria-label="Main navigation">
          {pages.map((p, i) => (
            <button
              key={p}
              className={tab === p ? 'nav-item active' : 'nav-item'}
              aria-current={tab === p ? 'page' : undefined}
              onClick={() => {
                setTab(p);
                setError('');
              }}
            >
              <span aria-hidden="true">{icons[i]}</span>
              {p}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">Read-only workspace</div>
      </aside>
      <div className="content">
        <div className="topbar">
          <span>
            Workspace <b>/</b> {tab}
          </span>
          <button onClick={refresh} disabled={!!busy}>
            ↻ Refresh data
          </button>
        </div>
        <main>
          {busy && (
            <div role="status" className="notice">
              {busy}…
            </div>
          )}
          {error && (
            <div role="alert" className="error">
              {error}
            </div>
          )}
          {tab === 'Overview' && <Overview market={market} news={news} />}
          {tab === 'Daily scan' && (
            <RecordsView
              onSymbol={openStock}
              rows={selected?.signals || []}
              onAction={scan}
              busy={busy}
              selected={selected}
              setDay={setDay}
              scans={scans}
            />
          )}
          {tab === 'Backtest' && (
            <RecordsView
              history
              monthlyData={monthlyData}
              onSymbol={openStock}
              rows={pricedHistory}
              onAction={refreshOutcomes}
              busy={busy}
              priceStatus={priceStatus}
              refreshPrices={refreshPrices}
            />
          )}
          {tab === 'Portfolio' && (
            <Portfolio
              onSymbol={openStock}
              portfolio={portfolio}
              metadata={metadata}
              metadataLoading={metadataLoading}
              metadataError={metadataError}
              portfolioError={portfolioError}
              movers={movers}
              moversError={moversError}
              news={portfolioNews}
              newsError={newsError}
              reload={loadPortfolio}
              connect={() => window.location.assign(apiBase + '/api/zerodha/start')}
            />
          )}
        </main>
      </div>
      {stock && (
        <StockDetail
          key={stock.symbol + stock.exchange}
          selection={stock}
          api={api}
          close={closeStock}
          availableTrades={
            stock.exchange === 'NSE' ? history.filter((r) => r.symbol === stock.symbol) : []
          }
        />
      )}
    </div>
  );
}
createRoot(document.getElementById('root')!).render(<App />);
