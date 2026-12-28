"""On-demand public equity charts and fundamentals. No portfolio data is sent to the provider."""
from __future__ import annotations

import math
import re
import threading
import time

import pandas as pd
import yfinance as yf

from . import indicators
from .data import _extract

_SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9&.-]{0,24}")
_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()


def yahoo_symbol(symbol: str, exchange: str) -> str:
    if not _SYMBOL.fullmatch(symbol) or exchange not in {"NSE", "BSE"}:
        raise ValueError("Invalid equity symbol or exchange.")
    return symbol + (".NS" if exchange == "NSE" else ".BO")


def _finite(value):
    try:
        value = float(value)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def chart_data(symbol: str, exchange: str) -> dict:
    ticker = yahoo_symbol(symbol, exchange)
    raw = yf.download(ticker, period="2y", interval="1d", auto_adjust=False,
                      progress=False, threads=False, timeout=15)
    if raw is None or raw.empty:
        return {"candles": [], "technicals": {}}
    frame = _extract(raw, ticker).rename(columns=str.lower)
    required = ["open", "high", "low", "close", "volume"]
    if any(c not in frame for c in required):
        return {"candles": [], "technicals": {}}
    frame = frame[required].dropna(subset=required[:4]).sort_index()
    frame = frame[~frame.index.duplicated(keep="last")].copy()
    if frame.empty:
        return {"candles": [], "technicals": {}}
    close = frame["close"]
    frame["ema20"] = indicators.ema(close, 20)
    frame["ema50"] = indicators.ema(close, 50)
    frame["sma200"] = indicators.sma(close, 200)
    frame["rsi14"] = indicators.rsi(close)
    frame["atr14"] = indicators.atr(frame["high"], frame["low"], close)
    frame["volume20"] = indicators.sma(frame["volume"], 20)
    candles = [{"date": pd.Timestamp(day).date().isoformat(),
                **{key: _finite(row[key]) for key in required + ["ema20", "ema50", "sma200"]}}
               for day, row in frame.iterrows()]
    last = frame.iloc[-1]
    technicals = {key: _finite(last[key]) for key in ["ema20", "ema50", "sma200", "rsi14", "atr14", "volume20"]}
    return {"candles": candles, "technicals": technicals}


def fundamentals(symbol: str, exchange: str) -> dict:
    ticker = yahoo_symbol(symbol, exchange)
    now = time.time()
    with _lock:
        cached = _cache.get(ticker)
        if cached and cached[0] > now:
            return cached[1]
    info = yf.Ticker(ticker).get_info() or {}
    fields = {
        "name": info.get("longName") or info.get("shortName"),
        "sector": info.get("sector"), "industry": info.get("industry"),
        "market_cap_cr": (_finite(info.get("marketCap")) / 1e7 if _finite(info.get("marketCap")) is not None else None),
        "pe": _finite(info.get("trailingPE")), "pb": _finite(info.get("priceToBook")),
        "eps": _finite(info.get("trailingEps")), "roe": _finite(info.get("returnOnEquity")),
        "debt_equity_pct": _finite(info.get("debtToEquity")),
        "revenue_growth": _finite(info.get("revenueGrowth")),
    }
    with _lock:
        if len(_cache) >= 500:
            _cache.clear()
        _cache[ticker] = (now + (3600 if info else 300), fields)
    return fields
