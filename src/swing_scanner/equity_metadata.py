"""Best-effort equity metadata for display. Values are not used in trading rules."""
from __future__ import annotations

import math
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import yfinance as yf

_SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9&-]{0,19}")
_cache: dict[str, tuple[float, dict]] = {}
_lock = threading.Lock()
# Indicative fixed bands. AMFI classifications use relative market-cap ranks.
LARGE_CR = 20_000
MID_CR = 5_000


def cap_band(cap_cr: float | None) -> str:
    if cap_cr is None:
        return "Unknown"
    if cap_cr >= LARGE_CR:
        return "Large"
    if cap_cr >= MID_CR:
        return "Mid"
    return "Small"


def _lookup(symbol: str) -> dict:
    now = time.time()
    with _lock:
        cached = _cache.get(symbol)
        if cached and cached[0] > now:
            return cached[1]
    try:
        info = yf.Ticker(symbol + ".NS").get_info()
        raw = float(info.get("marketCap") or 0)
        cap = raw / 10_000_000 if math.isfinite(raw) and raw > 0 else None
        result = {"symbol": symbol, "market_cap_cr": cap, "cap_band": cap_band(cap),
                  "sector": info.get("sector") or None}
    except Exception:
        result = {"symbol": symbol, "market_cap_cr": None, "cap_band": "Unknown", "sector": None}
    with _lock:
        # Retry missing values sooner than successful lookups.
        _cache[symbol] = (now + (86400 if result["market_cap_cr"] else 900), result)
    return result


def equity_metadata(symbols: list[str]) -> list[dict]:
    """Look up a bounded list of NSE symbols without blocking holdings retrieval."""
    valid = list(dict.fromkeys(s for s in symbols if isinstance(s, str) and _SYMBOL.fullmatch(s)))[:100]
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(_lookup, valid))
