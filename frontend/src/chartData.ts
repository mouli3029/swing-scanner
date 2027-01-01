import type { Candle, CandleWindow, Signal } from './types';

export function tradeMarkers(trade: Partial<Signal> | null) {
  return [
    {
      date: trade?.fill_date || trade?.entry_date,
      label: 'Entry',
      color: '#087d73',
      price: trade?.fill,
    },
    { date: trade?.exit_date, label: 'Exit', color: '#b33d4d', price: trade?.last_or_exit },
  ].filter((marker) => Boolean(marker.date));
}

export function candleWindow(total: number, count: number, end = total): CandleWindow {
  const size = Math.min(total, Math.max(Math.min(10, total), Math.round(count)));
  const last = Math.min(total, Math.max(size, Math.round(end)));
  return { start: last - size, end: last, count: size };
}

export function zoomWindow(total: number, current: CandleWindow, factor: number) {
  const next = candleWindow(total, current.count * factor, current.end);
  if (current.end === total) return next;
  const center = (current.start + current.end) / 2;
  return candleWindow(total, next.count, center + next.count / 2);
}

// Missing sessions and partial volumes must not produce misleading percentage changes.
export function dailyChanges(
  candles: Pick<Candle, 'date' | 'close' | 'volume' | 'previous_session' | 'partial'>[],
  index: number,
) {
  const current = candles[index],
    previous = candles[index - 1];
  const change = (value: number | null | undefined, prior: number | null | undefined) =>
    value != null && prior != null && Number.isFinite(value) && Number.isFinite(prior) && prior > 0
      ? (value / prior - 1) * 100
      : null;
  const day = (date: string) => new Date(date + 'T00:00:00Z');
  let next = previous?.date ? day(previous.date) : null;
  if (next) {
    next.setUTCDate(next.getUTCDate() + 1);
    while ([0, 6].includes(next.getUTCDay())) next.setUTCDate(next.getUTCDate() + 1);
  }
  const adjacent = Boolean(
    previous &&
    current &&
    (current.previous_session
      ? current.previous_session === previous.date
      : next && next.toISOString().slice(0, 10) === current.date),
  );
  return {
    pricePct: adjacent ? change(current?.close, previous?.close) : null,
    volumePct:
      adjacent && !current?.partial && !previous?.partial
        ? change(current?.volume, previous?.volume)
        : null,
  };
}
