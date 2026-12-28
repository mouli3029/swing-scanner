"""Daily portfolio movers and locally matched market headlines."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from .news_matching import headline_mentions_symbol


def daily_movers(holdings: list[dict]) -> dict:
    """Rank positive and negative holding moves by Kite's daily percentage."""
    candidates = []
    for holding in holdings:
        pct = holding.get("day_change_percentage")
        if pct is None or (holding.get("quantity") or 0) <= 0:
            continue
        try:
            pct = float(pct)
        except (ValueError, TypeError):
            continue
        if math.isfinite(pct):
            candidates.append({**holding, "day_change_percentage": pct})
    gainers = [h for h in candidates if h["day_change_percentage"] > 0]
    losers = [h for h in candidates if h["day_change_percentage"] < 0]
    return {"gainer": max(gainers, key=lambda h: h["day_change_percentage"], default=None),
            "faller": min(losers, key=lambda h: h["day_change_percentage"], default=None)}


def recent_mover_news(headlines: list[dict], symbol: str, company: str, exchange: str,
                      now: datetime | None = None) -> list[dict]:
    """Match a general market feed locally. No holdings are sent to the feed provider."""
    now = now or datetime.now(timezone.utc)
    result = []
    for item in headlines:
        title = item.get("title", "")
        source = item.get("source", "")
        suffix = " - " + source
        clean = title[:-len(suffix)] if source and title.endswith(suffix) else title
        try:
            stamp = parsedate_to_datetime(item.get("published", ""))
            if stamp.tzinfo is None or not now - timedelta(hours=48) <= stamp <= now + timedelta(minutes=5):
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        if headline_mentions_symbol(clean, symbol, company, exchange):
            result.append({"title": clean, "source": source, "link": item.get("link", ""),
                           "published": stamp.isoformat()})
        if len(result) == 3:
            break
    return result
