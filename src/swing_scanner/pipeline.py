"""The daily update: stock list, Yahoo prices, then NSE bhavcopy for sessions Yahoo is missing."""

from __future__ import annotations

from .bhavcopy import fill_recent_sessions
from .config import Config
from .data import INDEX_NAME, UpdateReport, load_prices, update_prices
from .universe import load_universe


def update_all(cfg: Config, full: bool = False) -> tuple[UpdateReport, list[str]]:
    """Returns the Yahoo update report and the symbols whose latest sessions came from the bhavcopy."""
    symbols = load_universe(cfg, refresh=full)["symbol"].tolist()
    report = update_prices(cfg, symbols, full=full)
    index_prices = load_prices(cfg, INDEX_NAME)
    filled = fill_recent_sessions(cfg, symbols, index_prices.index) if index_prices is not None else []
    return report, filled
