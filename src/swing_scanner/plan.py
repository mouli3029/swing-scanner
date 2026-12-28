"""Entry, stop, target and position size for a signal."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .config import VOLUME_SURGE, Account, Config, Plan, VolumeSurge

# NSE cash-segment tick sizes by price band, effective 15 April 2025. NSE sets a stock's band from a
# periodic reference price, so a stock trading right at a band edge may use the neighbouring tick.
TICK_BANDS: tuple[tuple[float, float], ...] = (
    (250, 0.01),
    (1_000, 0.05),
    (5_000, 0.10),
    (10_000, 0.50),
    (20_000, 1.00),
    (math.inf, 5.00),
)


def tick_size(price: float) -> float:
    return next(tick for upper, tick in TICK_BANDS if price < upper)


def round_to_tick(price: float, mode: str) -> float:
    """Round to the stock's tick. mode: 'up', 'down' or 'nearest'."""
    tick = tick_size(price)
    steps = price / tick
    if mode == "up":
        n = math.ceil(steps - 1e-9)
    elif mode == "down":
        n = math.floor(steps + 1e-9)
    else:
        n = round(steps)
    return round(n * tick, 2)


BUY_STOP = "buy_stop"  # buy when the price rises to `entry`
LIMIT = "limit"  # buy when the price falls to `entry`


@dataclass(frozen=True)
class TradePlan:
    entry: float
    stop: float
    target: float
    risk_per_share: float
    risk_pct: float  # (entry - stop) / entry, in percent
    atr_capped: bool  # True when the stop was pulled in to max_stop_atr × ATR
    entry_type: str = BUY_STOP  # BUY_STOP or LIMIT
    valid_sessions: int = 2  # cancel the entry order if not filled within this many sessions
    max_hold_days: int = 20  # exit at the close after this many sessions in the trade


def make_plan(high: float, low: float, atr: float, plan: Plan, max_hold_days: int = 20) -> TradePlan | None:
    """Buy-stop above the signal day's high, stop below its low (capped by ATR), target at N × risk."""
    if not all(map(math.isfinite, (high, low, atr))) or atr <= 0:
        return None
    entry = round_to_tick(high * (1 + plan.entry_buffer_pct / 100), "up")
    stop = round_to_tick(low * (1 - plan.stop_buffer_pct / 100), "down")
    capped = entry - stop > plan.max_stop_atr * atr
    if capped:
        stop = round_to_tick(entry - plan.max_stop_atr * atr, "down")
    risk = round(entry - stop, 2)
    if risk <= 0 or stop <= 0:
        return None
    target = round_to_tick(entry + plan.target_r * risk, "nearest")
    return TradePlan(
        entry, stop, target, risk, round(100 * risk / entry, 2), capped,
        BUY_STOP, plan.valid_sessions, max_hold_days,
    )  # fmt: skip


def make_pullback_plan(close: float, atr: float, vs: VolumeSurge) -> TradePlan | None:
    """Limit buy `pullback_pct` below the signal day's close; stop and target in ATR(14) from the entry."""
    if not all(map(math.isfinite, (close, atr))) or atr <= 0:
        return None
    entry = round_to_tick(close * (1 - vs.pullback_pct / 100), "down")
    stop = round_to_tick(entry - vs.stop_atr * atr, "down")
    risk = round(entry - stop, 2)
    if risk <= 0 or stop <= 0:
        return None
    target = round_to_tick(entry + vs.target_atr * atr, "nearest")
    return TradePlan(
        entry, stop, target, risk, round(100 * risk / entry, 2), False,
        LIMIT, vs.valid_sessions, vs.max_hold_days,
    )  # fmt: skip


def plan_for(setup: str, high: float, low: float, close: float, atr: float, cfg: Config) -> TradePlan | None:
    """The trade plan for a signal bar, chosen by the stock's primary setup."""
    if setup == VOLUME_SURGE:
        return make_pullback_plan(close, atr, cfg.volume_surge)
    return make_plan(high, low, atr, cfg.plan, cfg.backtest.max_hold_days)


def position_size(entry: float, stop: float, account: Account) -> int:
    """Shares so that hitting the stop loses risk_per_trade_pct of capital, capped by max_position_pct."""
    risk = entry - stop
    if risk <= 0 or entry <= 0:
        return 0
    by_risk = account.capital * account.risk_per_trade_pct / 100 / risk
    by_value = account.capital * account.max_position_pct / 100 / entry
    return max(0, math.floor(min(by_risk, by_value)))
