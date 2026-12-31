import type { ReactNode } from 'react';
import type { Column, Direction, Row } from './types';
import React, { useMemo, useState } from 'react';
import { exportCsv, sortRows } from './data';

export function Badge({ children, kind = 'neutral' }: { children: ReactNode; kind?: string }) {
  return <span className={'badge ' + kind}>{children}</span>;
}

export function Table<T extends Row>({
  rows,
  columns,
  initialSort = '',
  initialDirection = 'desc',
  empty = 'No records yet.',
  onSymbol,
}: {
  rows: T[];
  columns: Column<T>[];
  initialSort?: string;
  initialDirection?: Direction;
  empty?: string;
  onSymbol?: (row: T) => void;
}) {
  const [sort, setSort] = useState(initialSort);
  const [direction, setDirection] = useState<Direction>(initialDirection);
  const ordered = useMemo(() => sortRows(rows, sort, direction), [rows, sort, direction]);
  function changeSort(key: string) {
    if (sort === key) setDirection(direction === 'asc' ? 'desc' : 'asc');
    else {
      setSort(key);
      setDirection('asc');
    }
  }
  if (!rows.length) return <div className="empty">{empty}</div>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th
                key={c.key}
                className={c.numeric ? 'numeric' : ''}
                aria-sort={
                  sort === c.key ? (direction === 'asc' ? 'ascending' : 'descending') : 'none'
                }
              >
                <button className="sort-button" onClick={() => changeSort(c.key)}>
                  {c.label}
                  <span aria-hidden="true">
                    {sort === c.key ? (direction === 'asc' ? ' ↑' : ' ↓') : ' ↕'}
                  </span>
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ordered.map((r, i) => (
            <tr key={r.id || (r.tradingsymbol || r.symbol || '') + ':' + i}>
              {columns.map((c) => (
                <td key={c.key} className={c.numeric ? 'numeric' : ''}>
                  {onSymbol &&
                  (!r.exchange || ['NSE', 'BSE'].includes(r.exchange)) &&
                  ['symbol', 'tradingsymbol'].includes(c.key) &&
                  r[c.key] ? (
                    <button className="symbol-link" onClick={() => onSymbol(r)}>
                      {r[c.key]}
                    </button>
                  ) : c.render ? (
                    c.render(r[c.key], r)
                  ) : (
                    (r[c.key] ?? '—')
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ExportButton<T extends Row>({
  rows,
  columns,
  name,
}: {
  rows: T[];
  columns: Column<T>[];
  name: string;
}) {
  return (
    <button disabled={!rows.length} onClick={() => exportCsv(rows, columns, name)}>
      Export CSV
    </button>
  );
}
export function Metric({
  label,
  value,
  detail,
  kind = '',
}: {
  label: string;
  value: ReactNode;
  detail?: ReactNode;
  kind?: string;
}) {
  return (
    <article className="metric">
      <span>{label}</span>
      <strong className={kind}>{value}</strong>
      {detail && <small>{detail}</small>}
    </article>
  );
}
export function Heading({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <div className="eyebrow">{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      <div className="actions">{children}</div>
    </div>
  );
}
