import numpy as np
import pandas as pd

from swing_scanner.indicators import atr, bollinger_bandwidth, ema, rsi, sma


def test_rsi_is_100_when_price_only_rises():
    close = pd.Series(np.arange(1.0, 41.0))
    out = rsi(close, 14)
    assert out.iloc[:14].isna().all()
    assert (out.iloc[14:] == 100).all()


def test_rsi_is_0_when_price_only_falls():
    close = pd.Series(np.arange(40.0, 0.0, -1.0))
    assert (rsi(close, 14).iloc[14:] == 0).all()


def test_rsi_is_50_when_price_is_flat():
    assert (rsi(pd.Series([10.0] * 30), 14).iloc[14:] == 50).all()


def test_rsi_stays_within_bounds_on_random_walk():
    close = pd.Series(100 + np.random.default_rng(1).normal(0, 1, 500).cumsum())
    out = rsi(close).dropna()
    assert out.between(0, 100).all()


def test_atr_equals_range_when_bars_do_not_gap():
    high = pd.Series([11.0] * 30)
    low = pd.Series([9.0] * 30)
    close = pd.Series([10.0] * 30)
    out = atr(high, low, close, 14)
    assert out.iloc[:13].isna().all()
    assert np.allclose(out.iloc[13:], 2.0)


def test_atr_counts_gaps_from_previous_close():
    high = pd.Series([10.0, 21.0])
    low = pd.Series([9.0, 20.0])
    close = pd.Series([10.0, 20.5])
    assert atr(high, low, close, 1).iloc[1] == 11.0


def test_sma_and_ema_need_a_full_window():
    s = pd.Series([1.0, 2.0, 3.0, 4.0])
    assert sma(s, 3).tolist()[2:] == [2.0, 3.0]
    assert ema(s, 3).iloc[:2].isna().all()


def test_bandwidth_is_zero_for_constant_price():
    assert (bollinger_bandwidth(pd.Series([50.0] * 25)).dropna() == 0).all()
