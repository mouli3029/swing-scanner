"""Read-only latest price snapshots for saved NSE signals. No prices are persisted."""
from __future__ import annotations

import math
from datetime import datetime, timezone

import pandas as pd
import requests
import yfinance as yf

from .data import _extract, yahoo_ticker


def _price(value) -> float | None:
    try:
        value = float(value)
        return value if math.isfinite(value) and value > 0 else None
    except (TypeError, ValueError):
        return None


def kite_prices(symbols: list[str], api_key: str, token: str) -> dict:
    """Get LTP snapshots from Kite for NSE equities."""
    if not symbols or not api_key or not token:
        return {}
    try:
        response = requests.get(
            "https://api.kite.trade/quote/ltp",
            params=[("i", "NSE:" + s) for s in symbols],
            headers={"X-Kite-Version": "3", "Authorization": f"token {api_key}:{token}"},
            timeout=15,
        )
        response.raise_for_status()
        data = response.json().get("data", {})
        now = datetime.now(timezone.utc).isoformat()
        return {s: {"ltp": p, "source": "Kite", "as_of": now}
                for s in symbols if (p := _price(data.get("NSE:" + s, {}).get("last_price"))) is not None}
    except (requests.RequestException, ValueError, AttributeError):
        return {}


def yahoo_prices(symbols: list[str]) -> dict:
    """Use the latest available intraday close when Kite quotes are unavailable."""
    if not symbols:
        return {}
    tickers = [yahoo_ticker(s) for s in symbols]
    try:
        raw = yf.download(tickers, period="5d", interval="5m", auto_adjust=False,
                          group_by="ticker", threads=True, progress=False, timeout=15)
        if raw is None or raw.empty:
            return {}
        result = {}
        for symbol, ticker in zip(symbols, tickers):
            frame = _extract(raw, ticker)
            if "Close" not in frame:
                continue
            close = frame["Close"].dropna()
            if not close.empty and (price := _price(close.iloc[-1])) is not None:
                stamp = pd.Timestamp(close.index[-1])
                result[symbol] = {"ltp": price, "source": "Yahoo (delayed)", "as_of": stamp.isoformat()}
        return result
    except Exception:
        return {}


def latest_prices(symbols: list[str], api_key: str = "", token: str = "") -> dict:
    """Prefer Kite and fill missing quotes with delayed Yahoo snapshots."""
    symbols = sorted(set(s for s in symbols if isinstance(s, str) and s))
    result = {}
    for i in range(0, len(symbols), 100):
        chunk = symbols[i:i + 100]
        result.update(kite_prices(chunk, api_key, token))
        missing = [s for s in chunk if s not in result]
        result.update(yahoo_prices(missing))
    return {s: result.get(s, {"ltp": None, "source": None, "as_of": None}) for s in symbols}
