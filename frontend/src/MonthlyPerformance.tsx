import type { Column, MonthlyData, MonthlyRow } from './types';
import React, { useState } from 'react';
import { ExportButton, Table } from './components';
import { number, percent, tone } from './data';

const columns: Column<MonthlyRow>[] = [
  { key: 'month', label: 'Exit month' },
  { key: 'closed_trades', label: 'Closed trades', numeric: true, render: number },
  { key: 'wins', label: 'Wins', numeric: true, render: number },
  { key: 'losses', label: 'Losses', numeric: true, render: number },
  { key: 'breakeven', label: 'Breakeven', numeric: true, render: number },
  { key: 'win_rate_pct', label: 'Win %', numeric: true, render: (v) => number(v) + '%' },
  { key: 'loss_rate_pct', label: 'Loss %', numeric: true, render: (v) => number(v) + '%' },
  { key: 'avg_win_pct', label: 'Avg profit', numeric: true, render: percent },
  { key: 'avg_loss_pct', label: 'Avg loss', numeric: true, render: percent },
  {
    key: 'avg_net_return_pct',
    label: 'Avg trade return',
    numeric: true,
    render: (v) => <span className={tone(v)}>{percent(v)}</span>,
  },
  { key: 'total_r', label: 'Total net R', numeric: true, render: number },
];
export default function MonthlyPerformance({ data }: { data?: MonthlyData | null }) {
  const [year, setYear] = useState('All');
  const months = data?.months || [];
  const years = [...new Set(months.map((m) => m.month.slice(0, 4)))].sort().reverse();
  const filtered = months.filter((m) => year === 'All' || m.month.startsWith(year));
  return (
    <section className="panel">
      <div className="section-head">
        <div>
          <h2>Monthly performance</h2>
          <p>Recorded simulated outcomes, grouped by the month each trade closed.</p>
        </div>
        <ExportButton rows={filtered} columns={columns} name="monthly-performance.csv" />
      </div>
      <div className="filters">
        <label>
          Year
          <select value={year} onChange={(e) => setYear(e.target.value)}>
            {['All', ...years].map((y) => (
              <option key={y}>{y}</option>
            ))}
          </select>
        </label>
      </div>
      <Table
        rows={filtered}
        columns={columns}
        initialSort="month"
        empty={
          data ? 'Monthly records appear once tracked trades close.' : 'Loading monthly records…'
        }
      />
      <p className="hint">
        Win and loss rates use completed trades after {number(data?.round_trip_cost_pct ?? 0.25)}%
        assumed round-trip costs. Pending, unfilled and open trades are excluded. Average trade
        return is not your portfolio return. Monthly records remain when older scan details expire.
      </p>
    </section>
  );
}
