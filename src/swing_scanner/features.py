"""Per-stock indicator columns and cross-sectional relative strength.

Every column for bar t uses data up to and including bar t only. Columns that describe the
"base" before a breakout are shifted by one bar so today's candle is not part of its own base.
"""

from __future__ import annotations

import pandas as pd

from .config import Config
from .indicators import atr, bollinger_bandwidth, ema, rsi, sma

RS_SHORT_DAYS = 63  # about 3 months of sessions
RS_LONG_DAYS = 126  # about 6 months
MARKET_TREND_DAYS = 50


def add_indicators(prices: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Return a copy of daily OHLCV prices with indicator columns added."""
    df = prices.copy()
    o, h, low, c, v = df["open"], df["high"], df["low"], df["close"], df["volume"]
    lookback = cfg.breakout.lookback

    df["sma200"] = sma(c, 200)
    df["ema20"] = ema(c, 20)
    df["ema50"] = ema(c, 50)
    df["rsi14"] = rsi(c, 14)
    df["atr14"] = atr(h, low, c, 14)

    df["vol_avg20"] = v.rolling(20, min_periods=20).mean().shift(1)
    df["vol_ratio"] = v / df["vol_avg20"]
    df["vol_avg50"] = v.rolling(50, min_periods=50).mean().shift(1)
    df["vol_ratio50"] = v / df["vol_avg50"]
    volume_lookback = cfg.volume_surge.volume_lookback
    df["vol_avg_surge"] = v.rolling(volume_lookback, min_periods=volume_lookback).mean().shift(1)
    df["vol_ratio_surge"] = v / df["vol_avg_surge"]
    df["gain_pct"] = (c / c.shift(1) - 1) * 100
    df["traded_value_cr"] = (c * v).rolling(20, min_periods=20).mean() / 1e7

    df["prior_high"] = h.rolling(lookback, min_periods=lookback).max().shift(1)
    df["prior_low"] = low.rolling(lookback, min_periods=lookback).min().shift(1)
    df["base_range_pct"] = (df["prior_high"] / df["prior_low"] - 1) * 100

    bbw_prev = bollinger_bandwidth(c).shift(1)
    squeeze_days = cfg.breakout.squeeze_lookback
    df["squeeze"] = bbw_prev <= 1.1 * bbw_prev.rolling(squeeze_days, min_periods=squeeze_days).min()

    df["high_52w_prior"] = h.rolling(252, min_periods=200).max().shift(1)
    day_range = (h - low).where(h > low)
    df["close_pos"] = (c - low) / day_range
    df["green"] = c > o
    return df


def add_relative_strength(frames: dict[str, pd.DataFrame], index_close: pd.Series) -> dict[str, pd.DataFrame]:
    """Add rs_rank (0..1, percentile across the universe each day) and market_uptrend.

    rs_score is the average of the 3- and 6-month return minus Nifty's return over the same window.
    The index's trading days are used as the calendar.
    """
    calendar = index_close.index
    closes = pd.DataFrame({sym: f["close"] for sym, f in frames.items()}).reindex(calendar)
    index_close = index_close.reindex(calendar)

    def excess(days: int) -> pd.DataFrame:
        stock_ret = closes / closes.shift(days) - 1
        index_ret = index_close / index_close.shift(days) - 1
        return stock_ret.sub(index_ret, axis=0)

    rs_score = (excess(RS_SHORT_DAYS) + excess(RS_LONG_DAYS)) / 2
    rs_rank = rs_score.rank(axis=1, pct=True)
    market_uptrend = index_close > sma(index_close, MARKET_TREND_DAYS)

    out: dict[str, pd.DataFrame] = {}
    for sym, f in frames.items():
        g = f.copy()
        g["rs_score"] = rs_score[sym].reindex(g.index)
        g["rs_rank"] = rs_rank[sym].reindex(g.index)
        g["market_uptrend"] = market_uptrend.reindex(g.index, method="ffill").eq(True)
        out[sym] = g
    return out


def build_features(prices: dict[str, pd.DataFrame], index_prices: pd.DataFrame, cfg: Config) -> dict[str, pd.DataFrame]:
    with_indicators = {sym: add_indicators(df, cfg) for sym, df in prices.items() if not df.empty}
    return add_relative_strength(with_indicators, index_prices["close"])
