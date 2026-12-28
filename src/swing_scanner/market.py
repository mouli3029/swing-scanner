"""Read-only market dashboard data from Yahoo Finance and Google News RSS."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import quote_plus

import pandas as pd
import requests
import yfinance as yf

INDEXES = {
    "Nifty 50": "^NSEI",
    "Nifty Next 50": "^NSMIDCP",
    "Nifty Midcap 250": "^NSEMDCP50",
    "Nifty Smallcap 250": "^CNXSC",
    "Gold": "GC=F",
    "Silver": "SI=F",
}


def market_snapshot() -> pd.DataFrame:
    """Return the latest available quote for each requested market series."""
    rows: list[dict[str, object]] = []
    for name, ticker in INDEXES.items():
        try:
            frame = yf.download(ticker, period="2d", interval="5m", auto_adjust=False, progress=False, threads=False)
            if frame.empty:
                frame = yf.download(ticker, period="5d", interval="1d", auto_adjust=False, progress=False, threads=False)
                live = False
            else:
                live = True
            if isinstance(frame.columns, pd.MultiIndex):
                frame = frame.xs(ticker, axis=1, level=-1)
            frame = frame.dropna(subset=["Close"])
            last = frame.iloc[-1]
            previous = frame["Close"].iloc[-2] if len(frame) > 1 else last["Open"]
            rows.append({"name": name, "ticker": ticker, "value": float(last["Close"]),
                         "change": float(last["Close"] - previous),
                         "change_pct": float((last["Close"] / previous - 1) * 100) if previous else 0.0,
                         "timestamp": frame.index[-1], "live": live})
        except Exception:
            rows.append({"name": name, "ticker": ticker, "value": None, "change": None,
                         "change_pct": None, "timestamp": None, "live": False})
    return pd.DataFrame(rows)


def trending_news(limit: int = 12) -> list[dict[str, str]]:
    """Fetch current India-market headlines from Google News RSS."""
    url = "https://news.google.com/rss/search?q=" + quote_plus("India stock market OR NSE OR Nifty") + "&hl=en-IN&gl=IN&ceid=IN:en"
    response = requests.get(url, timeout=15, headers={"User-Agent": "swing-scanner/1.0"})
    response.raise_for_status()
    root = ET.fromstring(response.content)
    result = []
    for item in root.findall("./channel/item")[:limit]:
        title = item.findtext("title", "").strip()
        result.append({"title": title, "link": item.findtext("link", ""),
                       "published": item.findtext("pubDate", ""),
                       "source": item.findtext("source", "India markets")})
    return result


def mentioned_symbol(title: str) -> str | None:
    """Best-effort extraction of a recognizable NSE-style uppercase symbol."""
    found = re.findall(r"\b[A-Z][A-Z0-9&.-]{2,9}\b", title)
    ignored = {"NSE", "NIFTY", "INDIA", "SENSEX", "ETF", "IPO", "FII", "DII"}
    return next((s for s in found if s not in ignored), None)


# Common company names for matching headlines that omit the trading symbol.
COMPANY_ALIASES = {
    "BEL": ("Bharat Electronics",),
    "TCS": ("Tata Consultancy Services",),
    "HDFCBANK": ("HDFC Bank",),
    "RELIANCE": ("Reliance Industries",),
    "INFY": ("Infosys",),
    "HAL": ("Hindustan Aeronautics",),
    "SBIN": ("State Bank of India",),
    "ICICIBANK": ("ICICI Bank",),
}


def headline_mentions_symbol(title: str, symbol: str) -> bool:
    """Match complete ticker tokens or known company names, avoiding substring hits."""
    if not symbol:
        return False
    # Tickers must retain their uppercase spelling. In particular BEL must not
    # match ordinary words such as 'Below' or 'believe'.
    if re.search(r"(?<![A-Za-z0-9&])" + re.escape(symbol) + r"(?![A-Za-z0-9&])", title):
        return True
    return any(re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", title, re.IGNORECASE)
               for alias in COMPANY_ALIASES.get(symbol, ()))
