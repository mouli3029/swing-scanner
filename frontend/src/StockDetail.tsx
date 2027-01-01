import type { Api, Candle, ChartData, Fundamentals, Selection, Signal } from './types';
import type { PointerEvent } from 'react';
import { errorMessage } from './types';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { number, percent, rupees, tone } from './data';
import { candleWindow, dailyChanges, tradeMarkers, zoomWindow } from './chartData';

const ranges = { '1M': 22, '3M': 66, '6M': 132, '1Y': 252, '2Y': 504 } as const;
type Range = keyof typeof ranges;
const rangeOptions = Object.keys(ranges) as Range[];
const averages = [
  { key: 'ema20', label: 'EMA 20', color: '#087d73' },
  { key: 'ema50', label: 'EMA 50', color: '#d28b28' },
  { key: 'sma200', label: 'SMA 200', color: '#6974c8' },
] as const;

function CandleChart({
  candles,
  trade,
  range,
  showAverages,
}: {
  candles: Candle[];
  trade: Signal | null;
  range: Range;
  showAverages: boolean;
}) {
  const [viewport, setViewport] = useState(() => candleWindow(candles.length, ranges[range]));
  const [hover, setHover] = useState<{ index: number; kind: 'candle' | 'volume' } | null>(null);
  const drag = useRef<{ x: number; end: number; step: number } | null>(null);
  const window = candleWindow(candles.length, viewport.count, viewport.end);
  const visible = candles.slice(window.start, window.end);
  useEffect(() => {
    setViewport(candleWindow(candles.length, ranges[range]));
    setHover(null);
  }, [range, candles]);
  function zoom(factor: number) {
    setViewport((current) =>
      zoomWindow(candles.length, candleWindow(candles.length, current.count, current.end), factor),
    );
    setHover(null);
  }
  function pan(amount: number) {
    setViewport((current) => candleWindow(candles.length, current.count, current.end + amount));
    setHover(null);
  }
  function pointerDown(e: PointerEvent<SVGSVGElement>) {
    if (e.button !== 0) return;
    const bounds = e.currentTarget.getBoundingClientRect();
    drag.current = {
      x: e.clientX,
      end: window.end,
      step: (bounds.width * (816 / 900)) / window.count,
    };
    e.currentTarget.setPointerCapture(e.pointerId);
  }
  function pointerMove(e: PointerEvent<SVGSVGElement>) {
    if (!drag.current) return;
    const delta = Math.round((drag.current.x - e.clientX) / drag.current.step);
    setViewport(candleWindow(candles.length, window.count, drag.current.end + delta));
    setHover(null);
  }
  function pointerUp(e: PointerEvent<SVGSVGElement>) {
    drag.current = null;
    if (e.currentTarget.hasPointerCapture(e.pointerId))
      e.currentTarget.releasePointerCapture(e.pointerId);
  }
  const chart = useMemo(() => {
    if (!visible.length) return null;
    const W = 900,
      H = 350,
      left = 12,
      right = 72,
      top = 25,
      bottom = 270;
    const width = W - left - right,
      step = width / visible.length;
    const values = visible
      .flatMap((c) => [c.low, c.high, ...(showAverages ? averages.map((a) => c[a.key]) : [])])
      .filter((v): v is number => v != null && Number.isFinite(v));
    const low = Math.min(...values),
      high = Math.max(...values);
    const padding = (high - low || high * 0.01 || 1) * 0.08,
      min = low - padding,
      max = high + padding;
    const x = (i: number) => left + step * (i + 0.5),
      y = (v: number) => bottom - ((v - min) / (max - min)) * (bottom - top);
    const maxVol = Math.max(1, ...visible.map((c) => c.volume || 0));
    return { W, H, left, right, top, bottom, width, step, min, max, x, y, maxVol };
  }, [visible, showAverages]);
  if (!chart) return <p className="empty">No candles available.</p>;
  const { W, H, left, right, top, bottom, width, step, min, max, x, y, maxVol } = chart;
  const marks = tradeMarkers(trade);
  const selected = visible[hover?.index ?? visible.length - 1] || visible[visible.length - 1];
  const changes = dailyChanges(candles, window.start + (hover?.index ?? visible.length - 1));
  const bodyWidth = Math.max(1, Math.min(14, step * 0.62));
  return (
    <>
      <div className="chart-navigation">
        <div className="actions">
          <button
            onClick={() => zoom(0.7)}
            disabled={window.count <= Math.min(10, candles.length)}
            aria-label="Zoom in"
          >
            ＋ Zoom in
          </button>
          <button
            onClick={() => zoom(1.4)}
            disabled={window.count >= candles.length}
            aria-label="Zoom out"
          >
            − Zoom out
          </button>
          <button
            onClick={() => pan(-Math.max(1, Math.round(window.count / 3)))}
            disabled={window.start === 0}
          >
            ← Older
          </button>
          <button
            onClick={() => pan(Math.max(1, Math.round(window.count / 3)))}
            disabled={window.end === candles.length}
          >
            Newer →
          </button>
          <button
            onClick={() => {
              setViewport(candleWindow(candles.length, ranges[range]));
              setHover(null);
            }}
          >
            Reset view
          </button>
        </div>
        <small>
          {visible[0]?.date} – {visible[visible.length - 1]?.date} · {window.count} candles
        </small>
      </div>
      <div className="chart-readout">
        <b>
          {selected.date}
          {selected.partial ? ' · In progress' : ''}
        </b>{' '}
        <span>O {number(selected.open)}</span>
        <span>H {number(selected.high)}</span>
        <span>L {number(selected.low)}</span>
        <span>C {number(selected.close)}</span>
        <span className={tone(changes.pricePct)}>Price {percent(changes.pricePct)}</span>
        <span>Vol {number(selected.volume)}</span>
        <span className={tone(changes.volumePct)}>Volume {percent(changes.volumePct)}</span>
      </div>
      <div className="chart-container" onPointerLeave={() => setHover(null)}>
        <svg
          className="candle-chart pannable-chart"
          onPointerDown={pointerDown}
          onPointerMove={pointerMove}
          onPointerUp={pointerUp}
          onPointerCancel={pointerUp}
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label="Daily candlestick chart with volume and trade markers"
        >
          {[0, 1, 2, 3, 4].map((i) => {
            const v = min + ((max - min) * i) / 4,
              yy = y(v);
            return (
              <g key={i}>
                <line
                  x1={left}
                  x2={W - right + 4}
                  y1={yy}
                  y2={yy}
                  stroke="#dfe7eb"
                  strokeDasharray="3 4"
                />
                <text x={W - right + 9} y={yy + 4} className="chart-axis">
                  {number(v)}
                </text>
              </g>
            );
          })}
          {visible.map((c, i) => {
            const color = c.close >= c.open ? '#168575' : '#c25260';
            const yy = Math.min(y(c.open), y(c.close)),
              height = Math.max(1.5, Math.abs(y(c.open) - y(c.close)));
            const volHeight = ((c.volume || 0) / maxVol) * 42;
            return (
              <g key={c.date}>
                <line
                  x1={x(i)}
                  x2={x(i)}
                  y1={y(c.high)}
                  y2={y(c.low)}
                  stroke={color}
                  strokeWidth="1.3"
                />
                <rect
                  x={x(i) - bodyWidth / 2}
                  y={yy}
                  width={bodyWidth}
                  height={height}
                  fill={color}
                  rx=".6"
                />
                <rect
                  x={x(i) - bodyWidth / 2}
                  y={316 - volHeight}
                  width={bodyWidth}
                  height={volHeight}
                  fill={color}
                  opacity=".55"
                />
              </g>
            );
          })}
          {showAverages &&
            averages.map((a) => {
              let path = '',
                pen = false;
              visible.forEach((c, i) => {
                const value = c[a.key];
                if (value == null) {
                  pen = false;
                  return;
                }
                path += `${pen ? 'L' : 'M'}${x(i).toFixed(2)},${y(value).toFixed(2)} `;
                pen = true;
              });
              return (
                <path
                  key={a.key}
                  d={path}
                  stroke={a.color}
                  strokeWidth="1.6"
                  fill="none"
                  pointerEvents="none"
                />
              );
            })}
          {marks.map((m) => {
            if (!m.date) return null;
            const i = visible.findIndex((c) => c.date === m.date);
            if (i < 0) return null;
            const c = visible[i],
              yTop = y(c.high) - 5,
              h = Math.max(12, y(c.low) - y(c.high) + 10);
            return (
              <g key={m.label} pointerEvents="none">
                <rect
                  x={x(i) - Math.max(7, step * 0.45)}
                  y={yTop}
                  width={Math.max(14, step * 0.9)}
                  height={h}
                  fill="none"
                  stroke={m.color}
                  strokeWidth="2.3"
                  rx="2"
                />
                <text
                  x={Math.max(30, Math.min(W - right - 25, x(i)))}
                  y={Math.max(13, yTop - 5)}
                  textAnchor="middle"
                  fill={m.color}
                  fontSize="12"
                  fontWeight="700"
                >
                  {m.label}
                </text>
              </g>
            );
          })}
          {Array.from({ length: Math.min(5, visible.length) }, (_, j) => {
            const i = Math.round(
              (j * (visible.length - 1)) / Math.max(1, Math.min(5, visible.length) - 1),
            );
            return (
              <text
                key={j}
                x={x(i)}
                y={340}
                textAnchor={j === 0 ? 'start' : j === 4 ? 'end' : 'middle'}
                className="chart-axis"
              >
                {visible[i].date.slice(5)}
              </text>
            );
          })}
          <text x={left + 3} y={286} className="chart-axis" pointerEvents="none">
            Volume
          </text>
          {hover && (
            <line
              x1={x(hover.index)}
              x2={x(hover.index)}
              y1={top}
              y2={316}
              stroke="#7a91a2"
              strokeDasharray="3 3"
              pointerEvents="none"
            />
          )}
          {visible.map((c, i) => (
            <g key={'hover-' + c.date}>
              <rect
                x={x(i) - step / 2}
                y={top}
                width={step}
                height={bottom - top}
                fill="transparent"
                onPointerEnter={() => {
                  if (!drag.current) setHover({ index: i, kind: 'candle' });
                }}
                onPointerDown={() => setHover({ index: i, kind: 'candle' })}
              >
                <title>
                  {c.date +
                    ' · Open ' +
                    number(c.open) +
                    ' · High ' +
                    number(c.high) +
                    ' · Low ' +
                    number(c.low) +
                    ' · Close ' +
                    number(c.close)}
                </title>
              </rect>
              <rect
                x={x(i) - step / 2}
                y={bottom + 2}
                width={step}
                height={46}
                fill="transparent"
                onPointerEnter={() => {
                  if (!drag.current) setHover({ index: i, kind: 'volume' });
                }}
                onPointerDown={() => setHover({ index: i, kind: 'volume' })}
              >
                <title>{c.date + ' · Volume ' + number(c.volume)}</title>
              </rect>
            </g>
          ))}
        </svg>
        {hover && (
          <div
            className="chart-tooltip"
            role="tooltip"
            style={{
              left: (x(hover.index) / W) * 100 + '%',
              top: hover.kind === 'volume' ? 'auto' : '10px',
              bottom: hover.kind === 'volume' ? '44px' : 'auto',
              transform: hover.index > visible.length / 2 ? 'translateX(-100%)' : 'none',
            }}
          >
            <strong>
              {selected.date}
              {selected.partial ? ' · In progress' : ''} ·{' '}
              {hover.kind === 'volume' ? 'Volume' : 'Daily candle'}
            </strong>
            {hover.kind === 'volume' ? (
              <>
                <div>
                  Traded volume <b>{number(selected.volume)}</b>
                </div>
                <div>
                  Daily change{' '}
                  <b className={'change-' + tone(changes.volumePct)}>
                    {percent(changes.volumePct)}
                  </b>
                </div>
              </>
            ) : (
              <>
                {[
                  ['Open', selected.open],
                  ['High', selected.high],
                  ['Low', selected.low],
                  ['Close', selected.close],
                ].map(([label, value]) => (
                  <div key={label}>
                    {label}
                    <b>{rupees(value)}</b>
                  </div>
                ))}
                <div>
                  Price change
                  <b className={'change-' + tone(changes.pricePct)}>{percent(changes.pricePct)}</b>
                </div>
                <div>
                  Volume<b>{number(selected.volume)}</b>
                </div>
                <div>
                  Volume change
                  <b className={'change-' + tone(changes.volumePct)}>
                    {percent(changes.volumePct)}
                  </b>
                </div>
                {marks
                  .filter((m) => m.date === selected.date)
                  .map((m) => (
                    <div key={m.label}>
                      {m.label}
                      <b>{m.price == null ? 'Recorded' : rupees(m.price)}</b>
                    </div>
                  ))}
              </>
            )}
          </div>
        )}
      </div>
      <label className="chart-scroll">
        Scroll through candles
        <input
          type="range"
          aria-label="Scroll through candle history"
          min={window.count}
          max={candles.length}
          value={window.end}
          disabled={window.count >= candles.length}
          onChange={(e) => {
            setViewport(candleWindow(candles.length, window.count, Number(e.target.value)));
            setHover(null);
          }}
        />
      </label>
      <p className="hint">
        Drag the chart or use the slider to browse older candles. Price changes compare with the
        previous trading session. Volume changes compare completed sessions. Missing comparisons
        show —. Up to two years of available daily history.
      </p>
    </>
  );
}

export default function StockDetail({
  selection,
  api,
  close,
  availableTrades = [],
}: {
  selection: Selection;
  api: Api;
  close: () => void;
  availableTrades?: Signal[];
}) {
  const { symbol, exchange = 'NSE' } = selection;
  const [trade, setTrade] = useState<Signal | null>(selection.trade || availableTrades[0] || null);
  const [chart, setChart] = useState<ChartData | null>(null),
    [fund, setFund] = useState<Fundamentals | null>(null);
  const [chartError, setChartError] = useState(''),
    [fundError, setFundError] = useState('');
  const [range, setRange] = useState<Range>('3M'),
    [showAverages, setShowAverages] = useState(true);
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    let active = true;
    const base = '/stock/' + encodeURIComponent(symbol) + '/',
      query = '?exchange=' + encodeURIComponent(exchange);
    api<ChartData>(base + 'chart' + query)
      .then((v) => {
        if (active) setChart(v);
      })
      .catch((e) => {
        if (active) setChartError(errorMessage(e));
      });
    api<Fundamentals>(base + 'fundamentals' + query)
      .then((v) => {
        if (active) setFund(v);
      })
      .catch((e) => {
        if (active) setFundError(errorMessage(e));
      });
    return () => {
      active = false;
    };
  }, [symbol, exchange, api]);
  useEffect(() => {
    const previous = document.activeElement,
      overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    closeRef.current?.focus();
    function key(e: KeyboardEvent) {
      if (e.key === 'Escape') close();
      if (e.key === 'Tab') {
        const dialog = closeRef.current?.closest('[role="dialog"]');
        if (!dialog) return;
        const focusable = [
          ...dialog.querySelectorAll<HTMLElement>('button, select, input, a[href]'),
        ].filter((el) => !el.hasAttribute('disabled'));
        if (!focusable.length) return;
        const first = focusable[0],
          last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }
    window.addEventListener('keydown', key);
    return () => {
      window.removeEventListener('keydown', key);
      document.body.style.overflow = overflow;
      if (previous instanceof HTMLElement) previous.focus();
    };
  }, [close]);
  useEffect(() => {
    if (!chart || !trade) return;
    const dates = tradeMarkers(trade).flatMap((m) => (m.date ? [m.date] : []));
    if (!dates.length) return;
    const first = chart.candles.findIndex((c) => c.date >= dates.slice().sort()[0]);
    if (first < 0) return;
    const needed = chart.candles.length - first;
    setRange(rangeOptions.find((r) => ranges[r] >= needed) || '2Y');
  }, [chart, trade]);
  const t = chart?.technicals || {};
  const technicals = [
    ['EMA 20', rupees(t.ema20)],
    ['EMA 50', rupees(t.ema50)],
    ['SMA 200', rupees(t.sma200)],
    ['RSI 14', number(t.rsi14)],
    ['ATR 14', rupees(t.atr14)],
    ['Average volume 20D', number(t.volume20)],
  ];
  const pct = (v: number | null | undefined) => (v == null ? '—' : percent(v * 100));
  const fundamentals = [
    ['Market cap', fund?.market_cap_cr == null ? '—' : '₹' + number(fund.market_cap_cr) + ' cr'],
    ['P/E (trailing)', number(fund?.pe)],
    ['P/B', number(fund?.pb)],
    ['EPS (trailing)', rupees(fund?.eps)],
    ['Return on equity', pct(fund?.roe)],
    [
      'Debt / equity',
      fund?.debt_equity_pct == null ? '—' : number(fund.debt_equity_pct / 100) + '×',
    ],
    ['Revenue growth', pct(fund?.revenue_growth)],
  ];
  const marks = tradeMarkers(trade).map(
    (m) => 'Simulated ' + m.label.toLowerCase() + ': ' + m.date,
  );
  return (
    <div
      className="dialog-backdrop"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <section
        className="stock-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="stock-title"
      >
        <div className="dialog-head">
          <div>
            <div className="eyebrow">{exchange} · Equity details</div>
            <h1 id="stock-title">{symbol}</h1>
            {fund?.name && (
              <p className="muted">
                {fund.name} {fund.sector ? '· ' + fund.sector : ''}
              </p>
            )}
          </div>
          <button ref={closeRef} onClick={close} aria-label="Close stock details">
            ✕ Close
          </button>
        </div>
        <div className="chart-tools">
          <div className="range-buttons" aria-label="Chart range">
            {rangeOptions.map((r) => (
              <button
                key={r}
                className={range === r ? 'selected' : ''}
                aria-pressed={range === r}
                onClick={() => setRange(r)}
              >
                {r}
              </button>
            ))}
          </div>
          <label className="check-label">
            <input
              type="checkbox"
              checked={showAverages}
              onChange={(e) => setShowAverages(e.target.checked)}
            />{' '}
            Moving averages
          </label>
        </div>
        {availableTrades.length > 0 && (
          <label className="trade-select">
            Saved backtest simulation
            <select
              value={trade?.date || ''}
              onChange={(e) =>
                setTrade(availableTrades.find((r) => r.date === e.target.value) || null)
              }
            >
              <option value="">No trade overlay</option>
              {availableTrades.map((r) => (
                <option key={r.date} value={r.date}>
                  {r.date} · {r.status}
                </option>
              ))}
            </select>
          </label>
        )}
        {chartError ? (
          <p className="error">{chartError}</p>
        ) : !chart ? (
          <p role="status" className="hint">
            Loading candles…
          </p>
        ) : (
          <CandleChart
            candles={chart.candles}
            trade={trade}
            range={range}
            showAverages={showAverages}
          />
        )}
        {chart?.warnings?.map((message) => (
          <p className="notice" role="status" key={message}>
            {message}
          </p>
        ))}
        {!!chart?.repaired_sessions?.length && (
          <p className="hint">
            Recovered {chart.repaired_sessions.length} missing session(s) from NSE daily reports.
          </p>
        )}
        {showAverages && (
          <div className="chart-legend">
            {averages.map((a) => (
              <span key={a.key}>
                <i style={{ background: a.color }} />
                {a.label}
              </span>
            ))}
          </div>
        )}
        {marks.length ? (
          <p className="hint">
            {marks.join(' · ')}. Boxes mark the corresponding daily candles when visible.
          </p>
        ) : (
          <p className="hint">
            No saved entry or exit dates for this view. Open a backtest row with a recorded fill or
            exit to see its markers.
          </p>
        )}
        <div className="detail-grid">
          <section className="panel">
            <h2>Technicals</h2>
            <dl>
              {technicals.map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section className="panel">
            <h2>Fundamentals</h2>
            {fundError ? (
              <p className="error">{fundError}</p>
            ) : !fund ? (
              <p role="status" className="hint">
                Loading fundamentals…
              </p>
            ) : (
              <dl>
                {fundamentals.map(([k, v]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
            )}
          </section>
        </div>
        <p className="hint">
          Daily candles and fundamentals from Yahoo Finance via yfinance. Data may be delayed or
          unavailable. Historical prices can differ after corporate actions.
        </p>
      </section>
    </div>
  );
}
