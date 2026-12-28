"""Bullish candlestick patterns. Each function takes OHLC columns and returns a bool Series
that is True on the bar that completes the pattern."""

from __future__ import annotations

import pandas as pd


def _parts(df: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    body = (df["close"] - df["open"]).abs()
    rng = df["high"] - df["low"]
    upper = df["high"] - df[["open", "close"]].max(axis=1)
    lower = df[["open", "close"]].min(axis=1) - df["low"]
    return body, rng, upper, lower


def bullish_engulfing(df: pd.DataFrame) -> pd.Series:
    """A green body that fully covers the previous red body."""
    o, c = df["open"], df["close"]
    o1, c1 = o.shift(1), c.shift(1)
    return (c1 < o1) & (c > o) & (o <= c1) & (c >= o1) & ((c - o) > (o1 - c1))


def hammer(df: pd.DataFrame) -> pd.Series:
    """Small body near the top, lower shadow at least twice the body and 60% of the range."""
    body, rng, upper, lower = _parts(df)
    return (rng > 0) & (body <= 0.35 * rng) & (lower >= 2 * body) & (lower >= 0.6 * rng) & (upper <= 0.15 * rng)


def morning_star(df: pd.DataFrame) -> pd.Series:
    """Big red candle, then a small-bodied candle, then a green close above the first body's midpoint."""
    body, rng, _, _ = _parts(df)
    o, c = df["open"], df["close"]
    first_red = (c.shift(2) < o.shift(2)) & (body.shift(2) >= 0.5 * rng.shift(2))
    small_middle = body.shift(1) <= 0.3 * body.shift(2)
    midpoint = (o.shift(2) + c.shift(2)) / 2
    return first_red & small_middle & (c > o) & (c > midpoint)


def inside_bar(df: pd.DataFrame) -> pd.Series:
    """Today's range sits inside yesterday's range."""
    return (df["high"] < df["high"].shift(1)) & (df["low"] > df["low"].shift(1))


def nr7(df: pd.DataFrame) -> pd.Series:
    """Today's range is the narrowest of the last 7 sessions."""
    rng = df["high"] - df["low"]
    return (rng <= rng.rolling(7, min_periods=7).min()) & (rng > 0)


PATTERNS = {
    "morning_star": morning_star,
    "bullish_engulfing": bullish_engulfing,
    "hammer": hammer,
    "inside_bar": inside_bar,
    "nr7": nr7,
}
