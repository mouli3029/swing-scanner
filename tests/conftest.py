from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from swing_scanner.config import KNOWN_SETUPS, Config, parse_config


@pytest.fixture
def cfg(tmp_path: Path) -> Config:
    """Default settings with every setup enabled, so each rule can be tested."""
    return parse_config({"setups": {"enabled": list(KNOWN_SETUPS)}}, data_dir=tmp_path / "data")


@pytest.fixture
def default_cfg(tmp_path: Path) -> Config:
    """Exactly the defaults (only the setups enabled by default)."""
    return parse_config({}, data_dir=tmp_path / "data")


def bars(rows: list[tuple[float, float, float, float]], volume: float = 1e6) -> pd.DataFrame:
    """OHLC tuples to a daily frame on business days."""
    idx = pd.bdate_range("2024-01-01", periods=len(rows), name="date")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    df["volume"] = volume
    return df


def breakout_series(breakout_volume: float = 3e6, trend: str = "up") -> pd.DataFrame:
    """~260 sessions of trend, a 30-session tight base near 152-156, then a breakout candle."""
    n_trend, n_base = 260, 30
    if trend == "up":
        trend_close = np.linspace(100, 152, n_trend)
    else:
        trend_close = np.linspace(220, 152, n_trend)
    base_close = 154 + 2 * np.sin(np.arange(n_base))
    close = np.concatenate([trend_close, base_close])
    df = pd.DataFrame(
        {"open": close * 0.998, "high": close * 1.01, "low": close * 0.99, "close": close, "volume": 1e6},
        index=pd.bdate_range("2023-01-02", periods=len(close), name="date"),
    )
    last = pd.DataFrame(
        {"open": [156.0], "high": [162.0], "low": [155.5], "close": [162.0], "volume": [breakout_volume]},
        index=pd.bdate_range(df.index[-1] + pd.offsets.BDay(), periods=1, name="date"),
    )
    return pd.concat([df, last])


def flat_index(like: pd.DataFrame) -> pd.DataFrame:
    close = pd.Series(20_000.0, index=like.index)
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 0.0})
