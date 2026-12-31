// Contracts for the scanner's existing Python API and reusable UI components.
import type { ReactNode } from 'react';

export type CellValue = string | number | boolean | null | undefined;
export interface Row {
  [key: string]: CellValue;
  id?: string | number;
  symbol?: string;
  tradingsymbol?: string;
  exchange?: string;
}
export interface Column<T extends Row = Row> {
  key: string;
  label: string;
  numeric?: boolean;
  render?: (value: CellValue, row: T) => ReactNode;
}
export type Direction = 'asc' | 'desc';
export type SymbolHandler = (row: Row, tracked?: boolean) => void;
export type Api = <T>(path: string, options?: RequestInit) => Promise<T>;
export interface Signal extends Row {
  symbol: string;
  date?: string;
  status?: string;
  fill_date?: string;
  entry_date?: string;
  exit_date?: string;
  fill?: number | null;
  last_or_exit?: number | null;
}
export interface Scan {
  date: string;
  signals: Signal[];
}
export interface Quote {
  ltp: number | null;
  source?: string;
  as_of?: string;
}
export interface MarketQuote {
  name: string;
  value: number | null;
  change_pct: number | null;
  timestamp?: string;
}
export interface Headline {
  title: string;
  link: string;
  source: string;
  published: string;
}
export interface PortfolioHeadline extends Headline {
  symbol: string;
  rating: string;
  events: string[];
}
export interface Holding extends Row {
  tradingsymbol: string;
  quantity: number;
  average_price: number;
  last_price: number;
  pnl?: number | null;
  close_price?: number | null;
  day_change?: number | null;
}
export interface Metadata extends Row {
  symbol: string;
  cap_band?: string;
  sector?: string;
  market_cap_cr?: number | null;
}
export interface EnrichedHolding extends Holding {
  invested: number;
  value: number;
  pnl: number;
  return_pct: number | null;
  cap_band: string;
  weight: number;
}
export interface PortfolioData {
  holdings: Holding[];
  positions?: { net?: Row[] };
}
export interface Mover {
  symbol: string;
  exchange: string;
  day_change_percentage: number;
  headlines: Headline[];
  news_available: boolean;
}
export interface Movers {
  gainer?: Mover | null;
  faller?: Mover | null;
}
export interface MonthlyRow extends Row {
  month: string;
}
export interface MonthlyData {
  months: MonthlyRow[];
  retention_sessions?: number;
  round_trip_cost_pct?: number;
}
export interface Selection {
  symbol: string;
  exchange: string;
  trade: Signal | null;
}
export interface Candle {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number | null;
  ema20?: number | null;
  ema50?: number | null;
  sma200?: number | null;
  previous_session?: string;
  partial?: boolean;
}
export interface ChartData {
  candles: Candle[];
  technicals?: Record<string, number | null>;
  warnings?: string[];
  repaired_sessions?: string[];
}
export interface Fundamentals {
  name?: string;
  sector?: string;
  market_cap_cr?: number | null;
  pe?: number | null;
  pb?: number | null;
  eps?: number | null;
  roe?: number | null;
  debt_equity_pct?: number | null;
  revenue_growth?: number | null;
}
export interface CandleWindow {
  start: number;
  end: number;
  count: number;
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
