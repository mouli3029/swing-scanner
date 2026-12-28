"""Daily OHLCV prices from Yahoo Finance, stored as one Parquet file per symbol.

Prices are split- and dividend-adjusted (yfinance auto_adjust). Daily updates only download the
last few weeks. If the overlap with stored data disagrees (a split or dividend re-adjusted the
history), that symbol's full history is downloaded again.
"""

from __future__ import annotations

import time as time_mod
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf

from .config import Config

IST = ZoneInfo("Asia/Kolkata")
INDEX_TICKER = "^NSEI"
INDEX_NAME = "NIFTY50"
# Yahoo's daily candle for NSE is treated as final after this time (IST).
DAY_FINAL_AFTER = time(16, 0)
UPDATE_OVERLAP_DAYS = 14
ADJUSTMENT_TOLERANCE = 0.005  # 0.5% difference in overlapping closes means history was re-adjusted
COLUMNS = ["open", "high", "low", "close", "volume"]


def yahoo_ticker(symbol: str) -> str:
    return INDEX_TICKER if symbol == INDEX_NAME else f"{symbol}.NS"


def price_path(cfg: Config, symbol: str) -> Path:
    return cfg.data_dir / "prices" / f"{symbol.replace('/', '_')}.parquet"


def load_prices(cfg: Config, symbol: str) -> pd.DataFrame | None:
    path = price_path(cfg, symbol)
    return pd.read_parquet(path) if path.exists() else None


def save_prices(cfg: Config, symbol: str, df: pd.DataFrame) -> None:
    path = price_path(cfg, symbol)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)


def normalize(raw: pd.DataFrame) -> pd.DataFrame:
    """Lower-case OHLCV columns, naive date index, no empty rows."""
    df = raw.rename(columns=str.lower)
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        return pd.DataFrame(columns=COLUMNS, index=pd.DatetimeIndex([], name="date"))
    df = df[COLUMNS].dropna(subset=["open", "high", "low", "close"]).copy()
    idx = pd.DatetimeIndex(df.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    df.index = idx.normalize()
    df.index.name = "date"
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df["volume"] = df["volume"].fillna(0)
    return df.astype(float)


def drop_incomplete_bar(df: pd.DataFrame, now: datetime) -> pd.DataFrame:
    """Drop today's candle if the session's data is not final yet."""
    now_ist = now.astimezone(IST)
    if not df.empty and df.index[-1].date() == now_ist.date() and now_ist.time() < DAY_FINAL_AFTER:
        return df.iloc[:-1]
    return df


def merge_history(old: pd.DataFrame, new: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Append new bars. Returns (merged, needs_full_refresh)."""
    if new.empty:
        return old, False
    overlap = old.index.intersection(new.index)
    if len(overlap) > 0:
        diff = (old.loc[overlap, "close"] / new.loc[overlap, "close"] - 1).abs().max()
        if diff > ADJUSTMENT_TOLERANCE:
            return old, True
    merged = pd.concat([old[old.index < new.index[0]], new])
    return merged[~merged.index.duplicated(keep="last")].sort_index(), False


def _extract(raw: pd.DataFrame, ticker: str) -> pd.DataFrame:
    if isinstance(raw.columns, pd.MultiIndex):
        for level in range(raw.columns.nlevels):
            if ticker in raw.columns.get_level_values(level):
                return raw.xs(ticker, axis=1, level=level)
        return pd.DataFrame()
    return raw


def download(tickers: list[str], start: datetime, threads: bool = True) -> dict[str, pd.DataFrame]:
    raw = yf.download(
        tickers=tickers,
        start=start.strftime("%Y-%m-%d"),
        interval="1d",
        auto_adjust=True,
        group_by="ticker",
        threads=threads,
        progress=False,
    )
    if raw is None or raw.empty:
        return {}
    return {t: normalize(_extract(raw, t)) for t in tickers}


@dataclass
class UpdateReport:
    updated: int = 0
    full_refreshed: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def update_prices(cfg: Config, symbols: list[str], full: bool = False, now: datetime | None = None) -> UpdateReport:
    """Download new daily bars for the symbols and the Nifty 50 index."""
    now = now or datetime.now(IST)
    history_start = now - timedelta(days=365 * cfg.data.history_years)
    all_symbols = [INDEX_NAME, *symbols]
    report = UpdateReport()

    existing = {} if full else {s: df for s in all_symbols if (df := load_prices(cfg, s)) is not None and not df.empty}
    incremental = [s for s in all_symbols if s in existing]
    fresh = [s for s in all_symbols if s not in existing]

    def fetch(batch_symbols: list[str], start: datetime) -> dict[str, pd.DataFrame]:
        results: dict[str, pd.DataFrame] = {}
        size = cfg.data.batch_size
        for i in range(0, len(batch_symbols), size):
            chunk = batch_symbols[i : i + size]
            got = download([yahoo_ticker(s) for s in chunk], start)
            for s in chunk:
                df = got.get(yahoo_ticker(s))
                results[s] = drop_incomplete_bar(df, now) if df is not None else pd.DataFrame()
            if i + size < len(batch_symbols):
                time_mod.sleep(1)  # be gentle with Yahoo's rate limits
        # yfinance's threaded downloads sometimes fail on its own cache ("database is locked").
        # Retry the empty ones once, single-threaded.
        retry = [s for s, df in results.items() if df.empty]
        if retry:
            got = download([yahoo_ticker(s) for s in retry], start, threads=False)
            for s in retry:
                df = got.get(yahoo_ticker(s))
                if df is not None and not df.empty:
                    results[s] = drop_incomplete_bar(df, now)
        return results

    if incremental:
        last_dates = [existing[s].index[-1] for s in incremental]
        start = min(last_dates).to_pydatetime() - timedelta(days=UPDATE_OVERLAP_DAYS)
        for s, new in fetch(incremental, start).items():
            if new.empty:
                report.failed.append(s)
                continue
            merged, refresh = merge_history(existing[s], new)
            if refresh:
                report.full_refreshed.append(s)
            else:
                save_prices(cfg, s, merged)
                report.updated += 1

    to_download = fresh + report.full_refreshed
    if to_download:
        for s, df in fetch(to_download, history_start).items():
            if df.empty:
                report.failed.append(s)
            else:
                save_prices(cfg, s, df)
                report.updated += 1
    return report


def load_all(cfg: Config, symbols: list[str]) -> tuple[dict[str, pd.DataFrame], pd.DataFrame | None]:
    """Stored prices for the symbols, and the Nifty 50 index."""
    prices = {s: df for s in symbols if (df := load_prices(cfg, s)) is not None and not df.empty}
    return prices, load_prices(cfg, INDEX_NAME)
