import type {
  Column,
  EnrichedHolding,
  Metadata,
  Movers,
  PortfolioData,
  PortfolioHeadline,
  SymbolHandler,
} from './types';
import React, { useMemo, useState } from 'react';
import { Badge, ExportButton, Heading, Metric, Table } from './components';
import {
  enrichHoldings,
  filterHoldings,
  number,
  percent,
  portfolioSummary,
  rupees,
  tone,
} from './data';

const columns: Column<EnrichedHolding>[] = [
  { key: 'tradingsymbol', label: 'Symbol', render: (v) => <strong>{v}</strong> },
  { key: 'cap_band', label: 'Market cap', render: (v) => <Badge>{v}</Badge> },
  { key: 'market_cap_cr', label: 'Cap (₹ cr)', numeric: true, render: number },
  { key: 'quantity', label: 'Qty', numeric: true, render: number },
  { key: 'average_price', label: 'Avg price', numeric: true, render: rupees },
  { key: 'last_price', label: 'Last price', numeric: true, render: rupees },
  { key: 'value', label: 'Value', numeric: true, render: rupees },
  {
    key: 'pnl',
    label: 'P&L',
    numeric: true,
    render: (v) => <span className={tone(v)}>{rupees(v)}</span>,
  },
  {
    key: 'return_pct',
    label: 'Return',
    numeric: true,
    render: (v) => <span className={tone(v)}>{percent(v)}</span>,
  },
  { key: 'weight', label: 'Weight', numeric: true, render: (v) => percent(v).replace(/^\+/, '') },
];

export default function Portfolio({
  portfolio,
  metadata,
  metadataLoading,
  metadataError,
  portfolioError,
  news,
  newsError,
  movers,
  moversError,
  connect,
  reload,
  onSymbol,
}: {
  portfolio: PortfolioData | null;
  metadata: Metadata[];
  metadataLoading: boolean;
  metadataError: boolean;
  portfolioError: string;
  news: PortfolioHeadline[];
  newsError: string;
  movers: Movers | null;
  moversError: string;
  connect: () => void;
  reload: () => void;
  onSymbol: SymbolHandler;
}) {
  const [query, setQuery] = useState(''),
    [cap, setCap] = useState('All'),
    [performance, setPerformance] = useState('All');
  const rows = useMemo(
    () => enrichHoldings(portfolio?.holdings || [], metadata),
    [portfolio, metadata],
  );
  const filtered = useMemo(
    () => filterHoldings(rows, { query, cap, performance }),
    [rows, query, cap, performance],
  );
  const { invested, value, pnl, returnPct, dayPnl, dayPct } = portfolioSummary(rows);
  const largest = [...rows].sort((a, b) => b.weight - a.weight)[0];
  function reset() {
    setQuery('');
    setCap('All');
    setPerformance('All');
  }
  return (
    <>
      <Heading
        eyebrow="Account"
        title="Portfolio"
        description="Your Zerodha holdings, allocation and related headlines."
      >
        {portfolio && <button onClick={reload}>Refresh holdings</button>}
        <button className={portfolio ? '' : 'primary'} onClick={connect}>
          {portfolio ? 'Reconnect Kite' : 'Connect Kite'}
        </button>
      </Heading>
      {!portfolio ? (
        <section className="panel connect-panel">
          <h2>Connect your Kite account</h2>
          <p>Sign in with Zerodha to view your read-only holdings and positions.</p>
          {portfolioError && <div className="error">{portfolioError}</div>}
        </section>
      ) : (
        <>
          {portfolioError && <div className="error">{portfolioError}</div>}
          <section className="metrics">
            <Metric
              label="Invested value"
              value={rupees(invested)}
              detail={rows.length + ' holdings'}
            />
            <Metric
              label="Current value"
              value={rupees(value)}
              detail={largest ? 'Largest: ' + largest.tradingsymbol : ''}
            />
            <Metric
              label="Total profit / loss"
              value={
                <>
                  {percent(returnPct)} <span className="metric-amount">({rupees(pnl)})</span>
                </>
              }
              detail="Since purchase"
              kind={tone(pnl)}
            />
            <Metric
              label="Today's change"
              value={
                <>
                  {percent(dayPct)}{' '}
                  {dayPnl != null && <span className="metric-amount">({rupees(dayPnl)})</span>}
                </>
              }
              detail={
                dayPnl == null ? 'Daily data unavailable' : 'Latest session vs previous close'
              }
              kind={tone(dayPct)}
            />
          </section>
          <section className="panel">
            <div className="section-head">
              <div>
                <h2>Today's portfolio movers</h2>
                <p>Ranked by daily price change across your holdings.</p>
              </div>
            </div>
            {moversError && <p className="error">{moversError}</p>}
            {!movers && !moversError ? (
              <p className="hint" role="status">
                Checking movers and recent news…
              </p>
            ) : (
              <div className="mover-grid">
                {(
                  [
                    ['gainer', 'Top gainer', 'positive'],
                    ['faller', 'Top faller', 'negative'],
                  ] as const
                ).map(([key, label, kind]) => {
                  const mover = movers?.[key];
                  return (
                    <article className="mover-card" key={key}>
                      <div className="mover-label">{label}</div>
                      {mover ? (
                        <>
                          <div className="mover-title">
                            <button
                              className="symbol-link"
                              onClick={() =>
                                onSymbol({ symbol: mover.symbol, exchange: mover.exchange })
                              }
                            >
                              {mover.symbol}
                            </button>
                            <Badge kind={kind}>{percent(mover.day_change_percentage)}</Badge>
                          </div>
                          <small>{mover.exchange} · Recent related news</small>
                          {mover.headlines.length ? (
                            mover.headlines.map((n, i) => (
                              <div className="headline" key={i}>
                                <a href={n.link} target="_blank" rel="noreferrer">
                                  {n.title}
                                </a>
                                <small>
                                  {n.source} ·{' '}
                                  {new Date(n.published).toLocaleString('en-IN', {
                                    timeZone: 'Asia/Kolkata',
                                  })}{' '}
                                  IST
                                </small>
                              </div>
                            ))
                          ) : (
                            <p className="hint">
                              {mover.news_available
                                ? 'No recent matching headline in the market feed.'
                                : 'Market news feed unavailable.'}
                            </p>
                          )}
                        </>
                      ) : (
                        <p className="hint">
                          No {key === 'gainer' ? 'gaining' : 'falling'} holding in the latest data.
                        </p>
                      )}
                    </article>
                  );
                })}
              </div>
            )}
            <p className="hint">
              Related headlines may help explain a move. They do not confirm its cause.
            </p>
          </section>
          <section className="panel">
            <div className="section-head">
              <div>
                <h2>Holdings</h2>
                <p>
                  {filtered.length} of {rows.length} holdings
                </p>
              </div>
              <ExportButton rows={filtered} columns={columns} name="kite-holdings.csv" />
            </div>
            <div className="filters">
              <label className="search">
                Search symbol or sector
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search holdings"
                />
              </label>
              <label>
                Market cap
                <select value={cap} onChange={(e) => setCap(e.target.value)}>
                  {['All', 'Large', 'Mid', 'Small', 'Unknown'].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              <label>
                Performance
                <select value={performance} onChange={(e) => setPerformance(e.target.value)}>
                  {['All', 'Gainers', 'Losers', 'Flat'].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              <button onClick={reset}>Clear filters</button>
            </div>
            <p className="hint">
              {metadataLoading ? 'Loading market-cap data… ' : ''}
              {metadataError ? 'Market-cap data unavailable. ' : ''}Indicative bands: large ≥
              ₹20,000 cr, mid ≥ ₹5,000 cr, small below ₹5,000 cr. Unknown values are excluded from
              named bands.
            </p>
            <Table
              rows={filtered}
              columns={columns}
              onSymbol={onSymbol}
              initialSort="value"
              empty="No holdings match your filters."
            />
          </section>
          <section className="panel">
            <div className="section-head">
              <div>
                <h2>Positions</h2>
                <p>Current net positions from Kite</p>
              </div>
            </div>
            <Table
              rows={portfolio.positions?.net || []}
              onSymbol={onSymbol}
              columns={[
                { key: 'tradingsymbol', label: 'Symbol' },
                { key: 'product', label: 'Product' },
                { key: 'quantity', label: 'Qty', numeric: true, render: number },
                { key: 'last_price', label: 'Last price', numeric: true, render: rupees },
                {
                  key: 'pnl',
                  label: 'P&L',
                  numeric: true,
                  render: (v) => <span className={tone(v)}>{rupees(v)}</span>,
                },
              ]}
              empty="No net positions."
            />
          </section>
          <section className="panel">
            <div className="section-head">
              <div>
                <h2>Portfolio news</h2>
                <p>Headlines matching your holdings</p>
              </div>
            </div>
            {newsError && <p className="error">{newsError}</p>}
            {news.length
              ? news.map((n, i) => (
                  <div className="headline" key={i}>
                    <div className="tags">
                      <Badge>{n.symbol}</Badge>
                      <Badge kind={n.rating.toLowerCase()}>{n.rating}</Badge>
                      {n.events.map((e) => (
                        <Badge key={e}>{e}</Badge>
                      ))}
                    </div>
                    <a href={n.link} target="_blank" rel="noreferrer">
                      {n.title}
                    </a>
                    <small>
                      {n.source} · {n.published}
                    </small>
                  </div>
                ))
              : !newsError && (
                  <div className="empty">No matching headlines in the current feed.</div>
                )}
            <p className="hint">Ratings are based on headline keywords and may be inaccurate.</p>
          </section>
        </>
      )}
    </>
  );
}
