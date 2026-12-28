import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const apiBase = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '');
async function api(path, options = {}) {
  const token = sessionStorage.getItem('kite_session');
  const key = sessionStorage.getItem('desk_key');
  const response = await fetch(apiBase + '/api' + path, { ...options, headers: {
    'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}), ...(key ? { 'X-Desk-Key': key } : {}), ...options.headers
  }});
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || 'Request failed');
  return data;
}
const number = v => v == null ? '—' : Number(v).toLocaleString('en-IN', { maximumFractionDigits: 2 });
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
function Table({ rows, columns }) {
  return rows.length ? <div className="table-wrap"><table><thead><tr>{columns.map(([key, label]) => <th key={key}>{label}</th>)}</tr></thead><tbody>{rows.map((row, i) => <tr key={i}>{columns.map(([key]) => <td key={key}>{typeof row[key] === 'number' ? number(row[key]) : row[key] ?? '—'}</td>)}</tr>)}</tbody></table></div> : <p className="muted">No records yet.</p>;
}
const planCols = [['symbol','Symbol'],['entry','Entry'],['stop','Stop'],['target','Target'],['risk_pct','Risk %'],['score','Score']];
function App() {
  const [access, setAccess] = useState(false), [password, setPassword] = useState('');
  const [tab, setTab] = useState('Overview');
  const [market, setMarket] = useState([]), [news, setNews] = useState([]), [scans, setScans] = useState([]), [history, setHistory] = useState([]), [portfolio, setPortfolio] = useState(null);
  const [busy, setBusy] = useState(''), [error, setError] = useState(''), [day, setDay] = useState('');
  const [portfolioNews, setPortfolioNews] = useState([]);
  useEffect(() => { if (portfolio) api('/portfolio/news').then(setPortfolioNews).catch(() => {}); }, [portfolio]);
  async function refresh() {
    setBusy('Loading dashboard'); setError('');
    const results = await Promise.allSettled([api('/market'), api('/news'), api('/scans'), api('/history')]);
    [setMarket, setNews, setScans, setHistory].forEach((set, i) => { if (results[i].status === 'fulfilled') set(results[i].value); });
    const failures = results.filter(r => r.status === 'rejected');
    if (failures.length) setError(failures.map(r => r.reason.message).join(' · '));
    setBusy('');
  }
  useEffect(() => {
    api('/access', { method: 'POST' }).then(() => setAccess(true)).catch(() => {});
  }, []);
  useEffect(() => {
    if (!access) return;
    async function initialize() {
      const code = new URLSearchParams(location.hash.slice(1)).get('kite_code');
      if (code) {
        historyReplace();
        try {
          const result = await api('/zerodha/exchange', { method: 'POST', body: JSON.stringify({ code }) });
          sessionStorage.setItem('kite_session', result.session);
        } catch (e) { setError(e.message); }
      }
      refresh(); api('/portfolio').then(setPortfolio).catch(() => {});
    }
    initialize();
  }, [access]);
  async function scan() {
    setBusy('Updating prices and scanning'); setError('');
    try {
      const { job } = await api('/scan', { method: 'POST' });
      while (true) { await pause(2500); const state = await api('/scan/' + job); if (state.status === 'error') throw new Error(state.message); if (state.status === 'done') break; }
      setDay(''); const [s,h] = await Promise.all([api('/scans'),api('/history')]); setScans(s); setHistory(h);
    } catch (e) { setError(e.message); } finally { setBusy(''); }
  }
  async function connect() {
    window.location.assign(apiBase + '/api/zerodha/start');
  }
  async function refreshOutcomes() {
    setBusy('Checking tracked prices'); setError('');
    try { await api('/history/refresh', { method: 'POST' }); setHistory(await api('/history')); }
    catch(e) { setError(e.message); } finally { setBusy(''); }
  }
  const selected = scans.find(s => s.date === day) || scans[0];
  if (!access) return <main><h1>Swing Desk</h1><form className="panel" onSubmit={async e => {
    e.preventDefault(); sessionStorage.setItem('desk_key', password);
    try { await api('/access', { method: 'POST' }); setAccess(true); setError(''); }
    catch(err) { setError(err.message); }
  }}><label>Dashboard password <input type="password" value={password} onChange={e => setPassword(e.target.value)} /></label><button className="primary">Open dashboard</button>{error && <p className="error">{error}</p>}</form></main>;
  return <><header><div className="brand"><span className="logo">S</span><div>Swing Desk<small>Market workspace</small></div></div><button onClick={refresh} disabled={!!busy}>Refresh</button></header>
    <main><nav>{['Overview','Daily scan','Backtest','Portfolio'].map(t => <button key={t} className={tab === t ? 'active' : ''} onClick={() => {setTab(t);setError('');}}>{t}</button>)}</nav>
    {busy && <div className="notice">◌ {busy}…</div>}{error && <div className="error">{error}</div>}
    {tab === 'Overview' && <><h1>Market overview</h1><p className="muted">Latest available quotes and market headlines</p><section className="cards">{market.map(m => <article key={m.name}><span>{m.name}</span><strong>{number(m.value)}</strong><b className={m.change_pct >= 0 ? 'positive' : 'negative'}>{m.change_pct == null ? 'Unavailable' : (m.change_pct > 0 ? '+' : '') + number(m.change_pct) + '%'}</b><small>{m.timestamp ? new Date(m.timestamp).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : 'No quote'}</small></article>)}</section>
      <h2>Market news</h2><div className="panel">{news.length ? news.map((n,i) => <div className="headline" key={i}><a href={n.link} target="_blank" rel="noreferrer">{n.title}</a><small>{n.source} · {n.published}</small></div>) : <p className="muted">No headlines available.</p>}</div></>}
    {tab === 'Daily scan' && <><div className="heading"><h1>Daily scan</h1><button className="primary" onClick={scan} disabled={!!busy}>Update and scan</button></div><p className="muted">Price updates may take several minutes.</p><div className="panel">{selected && <label>Session <select value={selected.date} onChange={e => setDay(e.target.value)}>{scans.map(s => <option key={s.date}>{s.date}</option>)}</select></label>}<Table rows={selected?.signals || []} columns={planCols}/></div></>}
    {tab === 'Backtest' && <><div className="heading"><h1>Recent signal outcomes</h1><button onClick={refreshOutcomes} disabled={!!busy}>Refresh outcomes</button></div><p className="muted">Rolling 20 saved trading sessions</p><div className="panel"><Table rows={history} columns={[[ 'date','Session'],...planCols,['status','Status'],['exit_date','Exit date'],['r','Result (R)']]}/></div></>}
    {tab === 'Portfolio' && <><div className="heading"><h1>Zerodha portfolio</h1><button className="primary" onClick={connect}>Connect Kite</button></div><p className="muted">Read-only holdings and positions</p>{portfolio ? <><div className="panel"><h2>Holdings</h2><Table rows={portfolio.holdings} columns={[[ 'tradingsymbol','Symbol'],['quantity','Qty'],['average_price','Average'],['last_price','Last price'],['pnl','P&L']]}/></div><div className="panel"><h2>Positions</h2><Table rows={portfolio.positions?.net || []} columns={[[ 'tradingsymbol','Symbol'],['quantity','Qty'],['last_price','Last price'],['pnl','P&L']]}/></div><h2>Portfolio news</h2><div className="panel">{portfolioNews.length ? portfolioNews.map((n,i) => <div className="headline" key={i}><b>{n.symbol} </b><b className={n.rating.toLowerCase()}>{n.rating}</b> {n.events.map(e => <b className="neutral" key={e}>{e} </b>)}<div><a href={n.link} target="_blank" rel="noreferrer">{n.title}</a></div><small>{n.published}</small></div>) : <p className="muted">No matching headlines in the current market feed.</p>}<small>Ratings use headline keywords and may be inaccurate.</small></div></> : <div className="panel">Connect your Kite account to view holdings.</div>}</>}
    </main></>;
}
function historyReplace() { window.history.replaceState(null, '', location.pathname + location.search); }
createRoot(document.getElementById('root')).render(<App/>);
