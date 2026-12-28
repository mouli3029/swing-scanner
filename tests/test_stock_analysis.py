import pandas as pd
import pytest

from swing_scanner import stock_analysis


def test_symbol_validation():
    assert stock_analysis.yahoo_symbol("M&M", "NSE") == "M&M.NS"
    assert stock_analysis.yahoo_symbol("500325", "BSE") == "500325.BO"
    for symbol, exchange in [("../BAD", "NSE"), ("ABC", "NFO"), ("abc", "NSE")]:
        with pytest.raises(ValueError):
            stock_analysis.yahoo_symbol(symbol, exchange)


def test_chart_indicators_use_full_history(monkeypatch):
    dates = pd.bdate_range("2025-01-01", periods=220)
    close = pd.Series(range(100, 320), index=dates, dtype=float)
    raw = pd.DataFrame({"Open": close, "High": close+2, "Low": close-2, "Close": close, "Volume": 1000})
    monkeypatch.setattr(stock_analysis.yf, "download", lambda *a, **kw: raw)
    data = stock_analysis.chart_data("ABC", "NSE")
    assert len(data["candles"]) == 220
    assert data["candles"][0]["sma200"] is None
    assert data["technicals"]["sma200"] == pytest.approx(close.iloc[-200:].mean())
    assert data["technicals"]["rsi14"] == pytest.approx(100)


def test_fundamental_units_and_missing_values(monkeypatch):
    class Ticker:
        def get_info(self):
            return {"marketCap": 2e11, "returnOnEquity": .18, "trailingPE": 20}

    stock_analysis._cache.clear()
    monkeypatch.setattr(stock_analysis.yf, "Ticker", lambda ticker: Ticker())
    data = stock_analysis.fundamentals("ABC", "NSE")
    assert data["market_cap_cr"] == 20000
    assert data["roe"] == .18
    assert data["pb"] is None
    stock_analysis._cache.clear()
