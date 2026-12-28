"""Setup rules. Each rule works on a feature frame from `features.py` and returns a bool Series."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import BREAKOUT, CANDLE, KNOWN_PATTERNS, KNOWN_SETUPS, MOMENTUM, VOLUME_SURGE, Config
from .patterns import PATTERNS

__all__ = ["BREAKOUT", "CANDLE", "MOMENTUM", "SETUPS", "VOLUME_SURGE"]

SETUPS = KNOWN_SETUPS  # also the priority order for a stock's primary setup

CANDLE_ONLY_WEIGHT = 0.8  # candlestick-only signals are weaker, so they rank lower


def trend_filter(f: pd.DataFrame, cfg: Config) -> pd.Series:
    """Applied to every setup: long-term uptrend, price and liquidity floors, optional market filter."""
    u = cfg.universe
    ok = (
        (f["close"] > f["sma200"])
        & (f["ema50"] > f["sma200"])
        & (f["close"] >= u.min_price)
        & (f["traded_value_cr"] >= u.min_avg_traded_value_cr)
    )
    if u.require_market_uptrend:
        ok &= f["market_uptrend"]
    return ok


def breakout(f: pd.DataFrame, cfg: Config) -> pd.Series:
    """Close above the prior N-day high on high volume, closing near the day's high, out of a tight base."""
    b = cfg.breakout
    tight_base = (f["base_range_pct"] <= b.max_base_range_pct) | f["squeeze"]
    return (
        (f["close"] > f["prior_high"])
        & (f["vol_ratio"] >= b.volume_multiple)
        & (f["close_pos"] >= 1 - b.close_in_top_pct / 100)
        & tight_base
    )


def volume_surge(f: pd.DataFrame, cfg: Config) -> pd.Series:
    """A sudden volume spike on a big up day that closes near its high at a new high. See docs/FORMULA.md."""
    v = cfg.volume_surge
    level = f["high_52w_prior"] if v.require_52w_high else f["prior_high"]
    return (
        (f["vol_ratio_surge"] >= v.volume_multiple)
        & (f["gain_pct"] >= v.min_gain_pct)
        & (100 * f["atr14"] / f["close"] <= v.max_atr_pct)
        & (f["close_pos"] >= 1 - v.close_in_top_pct / 100)
        & (f["close"] > level)
    )


def momentum_pullback(f: pd.DataFrame, cfg: Config) -> pd.Series:
    """A relative-strength leader whose RSI dipped into the pullback zone and turned up near the 20 EMA."""
    m = cfg.momentum
    leader = f["rs_rank"] >= 1 - m.rs_top_pct / 100
    rsi_recent_low = f["rsi14"].rolling(m.rsi_lookback, min_periods=1).min()
    pulled_back = rsi_recent_low.between(m.rsi_low, m.rsi_high)
    turned_up = (f["rsi14"] > f["rsi14"].shift(1)) & (f["close"] > f["close"].shift(1))
    dist_pct = (f["close"] / f["ema20"] - 1) * 100
    near_ema = dist_pct.between(-m.max_below_ema20_pct, m.max_above_ema20_pct)
    return leader & pulled_back & turned_up & near_ema


def candle_pattern(f: pd.DataFrame, cfg: Config) -> pd.Series:
    """Name of the first enabled pattern on each bar (in KNOWN_PATTERNS order), or ''."""
    names = [p for p in KNOWN_PATTERNS if p in cfg.candles.patterns]
    if not names:
        return pd.Series("", index=f.index)
    conditions = [PATTERNS[name](f).fillna(False).to_numpy(dtype=bool) for name in names]
    return pd.Series(np.select(conditions, names, default=""), index=f.index)


def near_support(f: pd.DataFrame, cfg: Config) -> pd.Series:
    """The low reached the 20 or 50 EMA (within tolerance) and the close held near or above it."""
    tol = cfg.candles.support_tolerance_pct / 100

    def touched(level: pd.Series) -> pd.Series:
        return (f["low"] <= level * (1 + tol)) & (f["close"] >= level * (1 - tol))

    return touched(f["ema20"]) | touched(f["ema50"])


def evaluate(f: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Signal columns for every bar of one stock. Setups not in `setups.enabled` are all False."""
    enabled = set(cfg.setups.enabled)
    trend = trend_filter(f, cfg)
    off = pd.Series(False, index=f.index)

    def gated(name: str, rule) -> pd.Series:
        return trend & rule() if name in enabled else off

    pattern = candle_pattern(f, cfg)
    is_volume = gated(VOLUME_SURGE, lambda: volume_surge(f, cfg))
    is_breakout = gated(BREAKOUT, lambda: breakout(f, cfg))
    is_momentum = gated(MOMENTUM, lambda: momentum_pullback(f, cfg))
    is_candle = gated(CANDLE, lambda: near_support(f, cfg) & (pattern != ""))

    rs = f["rs_rank"].fillna(0)
    volume = (f["vol_ratio"].clip(upper=3) / 3).fillna(0)
    tightness = (1 - (f["base_range_pct"] / 30).clip(0, 1)).fillna(0)
    weight = np.where(is_volume | is_breakout | is_momentum, 1.0, CANDLE_ONLY_WEIGHT)
    score = (100 * (0.5 * rs + 0.3 * volume + 0.2 * tightness) * weight).round(1)

    return pd.DataFrame(
        {
            VOLUME_SURGE: is_volume,
            BREAKOUT: is_breakout,
            MOMENTUM: is_momentum,
            CANDLE: is_candle,
            "pattern": pattern.where(is_candle, ""),
            "new_52w_high": f["close"] > f["high_52w_prior"],
            "signal": is_volume | is_breakout | is_momentum | is_candle,
            "score": score,
        },
        index=f.index,
    )


def setups_in_label(label: str) -> set[str]:
    """Setup names in a `setup_label` string, e.g. 'breakout, candle (nr7), 52w high' -> {'breakout', 'candle'}."""
    return {part.split(" (")[0] for part in label.split(", ")} & set(SETUPS)


def primary_setup(row: pd.Series) -> str:
    return next((s for s in SETUPS if bool(row[s])), "")


def setup_label(row: pd.Series) -> str:
    parts = []
    for s in SETUPS:
        if bool(row[s]):
            parts.append(f"{s} ({row['pattern']})" if s == CANDLE else s)
    if bool(row.get("new_52w_high", False)) and (bool(row[BREAKOUT]) or bool(row[VOLUME_SURGE])):
        parts.append("52w high")
    return ", ".join(parts)
