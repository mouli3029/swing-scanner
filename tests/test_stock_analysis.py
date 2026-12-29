import pandas as pd
import pytest

from swing_scanner import stock_analysis


@pytest.fixture(autouse=True)
def no_report_network(monkeypatch):
    monkeypatch.setattr(stock_analysis, "official_session", lambda day: None)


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


def test_missing_recent_session_recovered_from_nse(monkeypatch):
    from datetime import datetime
    from swing_scanner.data import IST
    today = pd.Timestamp(datetime.now(IST).date())
    days = pd.bdate_range(end=today-pd.Timedelta(days=1), periods=3)
    def bars(index):
        return pd.DataFrame({"Open":100., "High":110., "Low":95., "Close":105., "Volume":1000.}, index=index)
    original = bars(days.delete(1))
    reference = bars(days)
    monkeypatch.setattr(stock_analysis.yf, "download", lambda ticker, **kw: reference if ticker == "^NSEI" else original)
    report = pd.DataFrame({"open":[100.], "high":[110.], "low":[95.], "close":[106.], "volume":[1200.]}, index=["ABC"])
    monkeypatch.setattr(stock_analysis, "official_session", lambda day: report if day == days[1].date() else None)
    result = stock_analysis.chart_data("ABC", "NSE")
    assert result["repaired_sessions"] == [days[1].date().isoformat()]
    assert result["candles"][1]["close"] == 106
    assert result["candles"][2]["previous_session"] == days[1].date().isoformat()


def test_unrecoverable_gap_is_reported(monkeypatch):
    days = pd.to_datetime(["2026-12-24", "2026-12-28", "2026-12-29"])
    raw = pd.DataFrame({"Open":100., "High":110., "Low":95., "Close":105., "Volume":1000.}, index=days)
    monkeypatch.setattr(stock_analysis.yf, "download", lambda ticker, **kw: raw if ticker == "^NSEI" else raw.drop(days[1]))
    result = stock_analysis.chart_data("ABC", "NSE")
    assert "2026-12-28" in result["missing_sessions"]
    assert result["candles"][-1]["previous_session"] == "2026-12-28"
