import React, { useEffect, useMemo, useRef, useState } from 'react';
import { number, percent, rupees } from './data';

const ranges = { '1M': 22, '3M': 66, '6M': 132, '1Y': 252, '2Y': 504 };
const averages = [{key:'ema20',label:'EMA 20',color:'#087d73'}, {key:'ema50',label:'EMA 50',color:'#d28b28'},
  {key:'sma200',label:'SMA 200',color:'#6974c8'}];

function CandleChart({ candles, trade, range, showAverages }) {
  const visible = candles.slice(-ranges[range]);
  const [hover, setHover] = useState(null);
  useEffect(() => setHover(null), [range, candles]);
  const chart = useMemo(() => {
    if (!visible.length) return null;
    const W = 900, H = 350, left = 12, right = 72, top = 25, bottom = 270;
    const width = W - left - right, step = width / visible.length;
    const values = visible.flatMap(c => [c.low,c.high,...(showAverages ? averages.map(a => c[a.key]) : [])]).filter(v => v != null && Number.isFinite(v));
    const low = Math.min(...values), high = Math.max(...values);
    const padding = (high-low || high*.01 || 1) * .08, min = low-padding, max = high+padding;
    const x = i => left + step*(i+.5), y = v => bottom - (v-min)/(max-min)*(bottom-top);
    const maxVol = Math.max(1,...visible.map(c => c.volume || 0));
    return {W,H,left,right,top,bottom,width,step,min,max,x,y,maxVol};
  }, [visible, showAverages]);
  if (!chart) return <p className="empty">No candles available.</p>;
  const {W,H,left,right,top,bottom,width,step,min,max,x,y,maxVol} = chart;
  const marks = [{date:trade?.fill_date,label:'Entry',color:'#087d73'}, {date:trade?.exit_date,label:'Exit',color:'#b33d4d'}];
  const selected = visible[hover ?? visible.length-1] || visible[visible.length-1];
  const bodyWidth = Math.max(1, Math.min(14, step*.62));
  return <>
    <div className="chart-readout"><b>{selected.date}</b> <span>O {number(selected.open)}</span><span>H {number(selected.high)}</span>
      <span>L {number(selected.low)}</span><span>C {number(selected.close)}</span><span>Vol {number(selected.volume)}</span></div>
    <svg className="candle-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Daily candlestick chart with volume and trade markers">
      {[0,1,2,3,4].map(i => {
        const v = min + (max-min)*i/4, yy = y(v);
        return <g key={i}><line x1={left} x2={W-right+4} y1={yy} y2={yy} stroke="#dfe7eb" strokeDasharray="3 4"/>
          <text x={W-right+9} y={yy+4} className="chart-axis">{number(v)}</text></g>;
      })}
      {visible.map((c,i) => {
        const color = c.close >= c.open ? '#168575' : '#c25260';
        const yy = Math.min(y(c.open),y(c.close)), height = Math.max(1.5,Math.abs(y(c.open)-y(c.close)));
        const volHeight = (c.volume || 0)/maxVol*42;
        return <g key={c.date}>
          <line x1={x(i)} x2={x(i)} y1={y(c.high)} y2={y(c.low)} stroke={color} strokeWidth="1.3"/>
          <rect x={x(i)-bodyWidth/2} y={yy} width={bodyWidth} height={height} fill={color} rx=".6"/>
          <rect x={x(i)-bodyWidth/2} y={316-volHeight} width={bodyWidth} height={volHeight} fill={color} opacity=".55"/>
          <rect x={x(i)-step/2} y={top} width={step} height={296} fill="transparent" onPointerEnter={() => setHover(i)}/>
        </g>;
      })}
      {showAverages && averages.map(a => {
        let path = '', pen = false;
        visible.forEach((c,i) => {
          if (c[a.key] == null) { pen = false; return; }
          path += `${pen ? 'L' : 'M'}${x(i).toFixed(2)},${y(c[a.key]).toFixed(2)} `; pen = true;
        });
        return <path key={a.key} d={path} stroke={a.color} strokeWidth="1.6" fill="none" pointerEvents="none"/>;
      })}
      {marks.map(m => {
        if (!m.date) return null;
        const i = visible.findIndex(c => c.date === m.date);
        if (i < 0) return null;
        const c = visible[i], yTop = y(c.high)-5, h = Math.max(12,y(c.low)-y(c.high)+10);
        return <g key={m.label} pointerEvents="none">
          <rect x={x(i)-Math.max(7,step*.45)} y={yTop} width={Math.max(14,step*.9)} height={h} fill="none" stroke={m.color} strokeWidth="2.3" rx="2"/>
          <text x={Math.max(30,Math.min(W-right-25,x(i)))} y={Math.max(13,yTop-5)} textAnchor="middle" fill={m.color} fontSize="12" fontWeight="700">{m.label}</text>
        </g>;
      })}
      {Array.from({length:Math.min(5,visible.length)},(_,j) => {
        const i = Math.round(j*(visible.length-1)/Math.max(1,Math.min(5,visible.length)-1));
        return <text key={j} x={x(i)} y={340} textAnchor={j === 0 ? 'start' : j === 4 ? 'end' : 'middle'} className="chart-axis">{visible[i].date.slice(5)}</text>;
      })}
      <text x={left+3} y={286} className="chart-axis">Volume</text>
    </svg>
  </>;
}

export default function StockDetail({ selection, api, close, availableTrades = [] }) {
  const {symbol, exchange = 'NSE'} = selection;
  const [trade, setTrade] = useState(selection.trade || availableTrades[0] || null);
  const [chart, setChart] = useState(null), [fund, setFund] = useState(null);
  const [chartError, setChartError] = useState(''), [fundError, setFundError] = useState('');
  const [range, setRange] = useState('3M'), [showAverages, setShowAverages] = useState(true);
  const closeRef = useRef(null);
  useEffect(() => {
    let active = true;
    const base = '/stock/' + encodeURIComponent(symbol) + '/', query = '?exchange=' + encodeURIComponent(exchange);
    api(base+'chart'+query).then(v => { if (active) setChart(v); }).catch(e => { if (active) setChartError(e.message); });
    api(base+'fundamentals'+query).then(v => { if (active) setFund(v); }).catch(e => { if (active) setFundError(e.message); });
    return () => { active = false; };
  }, [symbol, exchange, api]);
  useEffect(() => {
    const previous = document.activeElement, overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden'; closeRef.current?.focus();
    function key(e) {
      if (e.key === 'Escape') close();
      if (e.key === 'Tab') {
        const focusable = [...closeRef.current.closest('[role="dialog"]').querySelectorAll('button, select, input, a[href]')].filter(el => !el.disabled);
        const first = focusable[0], last = focusable[focusable.length-1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    }
    window.addEventListener('keydown', key);
    return () => { window.removeEventListener('keydown', key); document.body.style.overflow = overflow; previous?.focus(); };
  }, [close]);
  useEffect(() => {
    if (!chart || !trade) return;
    const dates = [trade.fill_date, trade.exit_date].filter(Boolean);
    if (!dates.length) return;
    const first = chart.candles.findIndex(c => c.date >= dates.slice().sort()[0]);
    if (first < 0) return;
    const needed = chart.candles.length - first;
    setRange(Object.keys(ranges).find(r => ranges[r] >= needed) || '2Y');
  }, [chart, trade]);
  const t = chart?.technicals || {};
  const technicals = [['EMA 20',rupees(t.ema20)],['EMA 50',rupees(t.ema50)],['SMA 200',rupees(t.sma200)],
    ['RSI 14',number(t.rsi14)],['ATR 14',rupees(t.atr14)],['Average volume 20D',number(t.volume20)]];
  const pct = v => v == null ? '—' : percent(v*100);
  const fundamentals = [['Market cap',fund?.market_cap_cr == null ? '—' : '₹'+number(fund.market_cap_cr)+' cr'],
    ['P/E (trailing)',number(fund?.pe)],['P/B',number(fund?.pb)],['EPS (trailing)',rupees(fund?.eps)],
    ['Return on equity',pct(fund?.roe)],['Debt / equity',fund?.debt_equity_pct == null ? '—' : number(fund.debt_equity_pct/100)+'×'],
    ['Revenue growth',pct(fund?.revenue_growth)]];
  const marks = [trade?.fill_date && 'Simulated entry: '+trade.fill_date, trade?.exit_date && 'Simulated exit: '+trade.exit_date].filter(Boolean);
  return <div className="dialog-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) close(); }}>
    <section className="stock-dialog" role="dialog" aria-modal="true" aria-labelledby="stock-title">
      <div className="dialog-head"><div><div className="eyebrow">{exchange} · Equity details</div><h1 id="stock-title">{symbol}</h1>
        {fund?.name && <p className="muted">{fund.name} {fund.sector ? '· '+fund.sector : ''}</p>}</div>
        <button ref={closeRef} onClick={close} aria-label="Close stock details">✕ Close</button></div>
      <div className="chart-tools"><div className="range-buttons" aria-label="Chart range">{Object.keys(ranges).map(r =>
        <button key={r} className={range === r ? 'selected' : ''} aria-pressed={range === r} onClick={() => setRange(r)}>{r}</button>)}</div>
        <label className="check-label"><input type="checkbox" checked={showAverages} onChange={e => setShowAverages(e.target.checked)}/> Moving averages</label></div>
      {availableTrades.length > 0 && <label className="trade-select">Saved backtest simulation
        <select value={trade?.date || ''} onChange={e => setTrade(availableTrades.find(r => r.date === e.target.value) || null)}>
          <option value="">No trade overlay</option>
          {availableTrades.map(r => <option key={r.date} value={r.date}>{r.date} · {r.status}</option>)}
        </select>
      </label>}
      {chartError ? <p className="error">{chartError}</p> : !chart ? <p role="status" className="hint">Loading candles…</p> :
        <CandleChart candles={chart.candles} trade={trade} range={range} showAverages={showAverages}/>}
      {showAverages && <div className="chart-legend">{averages.map(a => <span key={a.key}><i style={{background:a.color}}/>{a.label}</span>)}</div>}
      {marks.length ? <p className="hint">{marks.join(' · ')}. Boxes mark the corresponding daily candles when visible.</p> :
        <p className="hint">No saved entry or exit dates for this view. Open a backtest row with a recorded fill or exit to see its markers.</p>}
      <div className="detail-grid">
        <section className="panel"><h2>Technicals</h2><dl>{technicals.map(([k,v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></section>
        <section className="panel"><h2>Fundamentals</h2>{fundError ? <p className="error">{fundError}</p> : !fund ? <p role="status" className="hint">Loading fundamentals…</p> :
          <dl>{fundamentals.map(([k,v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>}</section>
      </div>
      <p className="hint">Daily candles and fundamentals from Yahoo Finance via yfinance. Data may be delayed or unavailable. Historical prices can differ after corporate actions.</p>
    </section>
  </div>;
}
