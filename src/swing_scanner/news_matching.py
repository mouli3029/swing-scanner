"""Conservative, exchange-aware matching of headlines to portfolio equities."""
from __future__ import annotations

import csv
import io
import re
import threading
import time

import requests

_master: dict[str, tuple[float, dict[str, str]]] = {}
_lock = threading.Lock()
_EXCHANGES = {"NSE", "BSE"}
_LEGAL_SUFFIXES = {"limited", "ltd", "ltd.", "corporation", "corp", "inc", "inc.", "plc"}
_FINANCIAL_WORDS = {
    "share", "shares", "stock", "stocks", "equity", "equities", "scrip", "scrips",
    "earnings", "results", "profit", "profits", "revenue", "revenues", "dividend",
    "dividends", "buyback", "bonus", "split", "order", "orders", "contract",
    "contracts", "quarter", "q1", "q2", "q3", "q4", "brokerage", "upgrade",
    "downgrade", "target", "ipo", "merger", "acquisition", "investors", "rally",
    "deal", "deals", "stake", "factory", "expansion", "appoints", "resigns", "sebi", "probe",
}


def parse_instrument_names(text: str, exchange: str) -> dict[str, str]:
    """Read equity names from a Kite exchange instrument CSV."""
    rows = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    return {
        row["tradingsymbol"].strip(): row["name"].strip()
        for row in rows
        if row.get("exchange") == exchange and row.get("instrument_type") == "EQ"
        and row.get("tradingsymbol") and row.get("name")
    }


def instrument_names(exchange: str, api_key: str, token: str) -> dict[str, str]:
    """Cache public instrument names for a day. Return an empty map on failure."""
    if exchange not in _EXCHANGES:
        return {}
    # Serialize refreshes so simultaneous requests do not download the dump repeatedly.
    with _lock:
        now = time.time()
        cached = _master.get(exchange)
        if cached and cached[0] > now:
            return cached[1]
        try:
            response = requests.get(
                f"https://api.kite.trade/instruments/{exchange}",
                headers={"X-Kite-Version": "3", "Authorization": f"token {api_key}:{token}"},
                timeout=20,
            )
            response.raise_for_status()
            names = parse_instrument_names(response.text, exchange)
            _master[exchange] = (now + 86400, names)
            return names
        except (requests.RequestException, ValueError, csv.Error):
            # Back off briefly. Matching can still use contextual ticker mentions.
            _master[exchange] = (now + 300, {})
            return {}


def _name_tokens(name: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", name.lower())
    while words and words[-1] in _LEGAL_SUFFIXES:
        words.pop()
    return words


def _near_financial_context(title: str, start: int, end: int) -> bool:
    before = re.findall(r"[a-z0-9]+", title[:start].lower())[-4:]
    after = re.findall(r"[a-z0-9]+", title[end:].lower())[:4]
    return bool(_FINANCIAL_WORDS.intersection(before + after))


def headline_mentions_symbol(title: str, symbol: str, company_name: str = "", exchange: str = "NSE") -> bool:
    """Match whole names or contextual ticker mentions. Never match substrings."""
    if not symbol or exchange not in _EXCHANGES:
        return False
    escaped = re.escape(symbol)
    # Exchange-qualified tickers are strong evidence even without surrounding words.
    if re.search(r"(?<![A-Za-z0-9])" + re.escape(exchange) + r"\s*:\s*" + escaped + r"(?![A-Za-z0-9&-])", title):
        return True
    # Case-sensitive tickers need nearby financial context to reduce ordinary-word matches.
    for match in re.finditer(r"(?<![A-Za-z0-9&-])" + escaped + r"(?![A-Za-z0-9&-])", title):
        prefix = re.search(r"(NSE|BSE)\s*:\s*$", title[:match.start()])
        if prefix and prefix.group(1) != exchange:
            continue
        if _near_financial_context(title, *match.span()):
            return True
    # Compare complete company-name tokens, ignoring punctuation and legal suffixes.
    words = _name_tokens(company_name)
    if not words:
        return False
    pattern = r"(?<![A-Za-z0-9])" + r"[^A-Za-z0-9]+".join(map(re.escape, words)) + r"(?![A-Za-z0-9])"
    for match in re.finditer(pattern, title, re.IGNORECASE):
        if _near_financial_context(title, *match.span()):
            return True
    return False
