"""On-demand public equity charts and fundamentals. No portfolio data is sent to the provider."""
from __future__ import annotations

import math
import re
import threading
import time
from datetime import datetime, timedelta
import zipfile

import requests

import pandas as pd
import yfinance as yf

from . import indicators
from .data import IST, _extract
from .bhavcopy import BHAVCOPY_URL, parse_bhavcopy
from .universe import HTTP_HEADERS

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


_daily_copies: dict[str, tuple[float, pd.DataFrame | None]] = {}


def official_session(day) -> pd.DataFrame | None:
    """Recover a recent NSE session from its official report, with memory-only caching."""
    key = day.isoformat()
    with _lock:
        cached = _daily_copies.get(key)
        if cached and cached[0] > time.time():
            return cached[1]
    result = None
    try:
        response = requests.get(BHAVCOPY_URL.format(day=day.strftime("%Y%m%d")),
                                headers=HTTP_HEADERS, timeout=15)
        if response.status_code == 200 and response.content.startswith(b"PK"):
            result = parse_bhavcopy(response.content)
    except (requests.RequestException, ValueError, KeyError, zipfile.BadZipFile):
        pass
    with _lock:
        if len(_daily_copies) >= 30:
            _daily_copies.clear()
        _daily_copies[key] = (time.time() + (86400 if result is not None else 300), result)
    return result


def daily_frame(raw, ticker):
    columns = ["open", "high", "low", "close", "volume"]
    if raw is None or raw.empty:
        return pd.DataFrame(columns=columns, index=pd.DatetimeIndex([]))
    frame = _extract(raw, ticker).rename(columns=str.lower).copy()
    if any(c not in frame for c in columns):
        return pd.DataFrame(columns=columns, index=pd.DatetimeIndex([]))
    index = pd.DatetimeIndex(frame.index)
    if index.tz is not None:
        index = index.tz_convert(IST).tz_localize(None)
    frame.index = index.normalize()
    frame = frame[columns].apply(pd.to_numeric, errors="coerce")
    frame = frame.dropna(subset=columns[:4])
    frame = frame[(frame[columns[:4]] > 0).all(axis=1)]
    return frame[~frame.index.duplicated(keep="last")].sort_index()


def chart_data(symbol: str, exchange: str) -> dict:
    ticker = yahoo_symbol(symbol, exchange)
    raw = yf.download(ticker, period="2y", interval="1d", auto_adjust=False,
                      progress=False, threads=False, timeout=15)
    frame = daily_frame(raw, ticker)
    now = datetime.now(IST)
    today = pd.Timestamp(now.date())
    expected = set(frame.index)
    calendar_ok = False
    try:
        reference = "^NSEI" if exchange == "NSE" else "^BSESN"
        calendar = daily_frame(yf.download(reference, period="2y", interval="1d",
                              auto_adjust=False, progress=False, threads=False, timeout=15), reference)
        if not calendar.empty:
            expected.update(calendar.index)
            calendar_ok = True
    except Exception:
        pass
    repaired = []
    # Check gaps inside the series and missing latest sessions. Weekday candidates
    # are only accepted when an official report actually contains this stock.
    candidates = pd.bdate_range(today - timedelta(days=14), today - timedelta(days=1))
    for day in candidates:
        if exchange != "NSE" or day in frame.index:
            continue
        report = official_session(day.date())
        if report is not None:
            expected.add(day)
            if symbol in report.index:
                row = daily_frame(pd.DataFrame([report.loc[symbol]], index=[day]), ticker)
                if not row.empty:
                    frame = pd.concat([frame, row]).sort_index()
                    repaired.append(day.date().isoformat())
    if frame.empty:
        return {"candles": [], "technicals": {}, "warnings": ["No valid daily candles available."]}
    expected = sorted(d for d in expected if frame.index[0] <= d <= max(today, frame.index[-1]))
    missing = [d.date().isoformat() for d in expected if d not in frame.index]
    close = frame["close"]
    frame["ema20"] = indicators.ema(close, 20)
    frame["ema50"] = indicators.ema(close, 50)
    frame["sma200"] = indicators.sma(close, 200)
    frame["rsi14"] = indicators.rsi(close)
    frame["atr14"] = indicators.atr(frame["high"], frame["low"], close)
    frame["volume20"] = indicators.sma(frame["volume"], 20)
    candles = []
    for day, row in frame.iterrows():
        position = expected.index(day)
        prior = expected[position-1] if position else None
        partial = day == today and now.hour * 60 + now.minute < 16 * 60
        candles.append({"date": day.date().isoformat(),
            **{key: _finite(row[key]) for key in ["open", "high", "low", "close", "volume", "ema20", "ema50", "sma200"]},
            "previous_session": prior.date().isoformat() if prior is not None and calendar_ok else None,
            "partial": partial, "source": "NSE bhavcopy" if day.date().isoformat() in repaired else "Yahoo"})
    last = frame.iloc[-1]
    technicals = {key: _finite(last[key]) for key in ["ema20", "ema50", "sma200", "rsi14", "atr14", "volume20"]}
    warnings = []
    if missing:
        warnings.append("Missing trading sessions: " + ", ".join(missing[-10:]) + ". Daily comparisons across these gaps are unavailable.")
    if not calendar_ok:
        warnings.append("Trading calendar could not be verified. Comparisons across date gaps are unavailable.")
    if candles[-1]["partial"]:
        warnings.append("Latest candle is in progress. Full-day volume change is unavailable until the session is complete.")
    return {"candles": candles, "technicals": technicals, "warnings": warnings,
            "repaired_sessions": repaired, "missing_sessions": missing}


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
