"""Trade simulation on daily bars, used for the backtest and for tracking saved signals.

Rules, per signal (each trade plan carries its entry type, validity and holding limit):
- Buy-stop entry: fills when the high reaches the entry, at the entry or at the open if the stock gaps
  above it. A gap open at or above the target skips the trade.
- Limit entry: fills when the low trades at least 0.1% below the entry (a touch is not enough), at the
  entry or at the open if the stock gaps below it. If that open is at or below the stop, the trade
  exits at once at the open. On the fill bar, the target counts only if the close is at or above it,
  because the day's high may have come before the dip that filled the order.
- The entry order is cancelled after `valid_sessions` sessions.
- After the fill: exit at the stop, at the target, or at the close after `max_hold_days` sessions.
  A gap through the stop or target exits at the open.
- When a bar touches both stop and target, the stop is assumed to come first (conservative). This
  also applies on the fill bar.
- One open trade per stock; signals during an open trade are ignored.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import Config
from .data import load_all, load_prices
from .features import build_features
from .plan import BUY_STOP, LIMIT, plan_for
from .scan import load_scan, signal_dates
from .setups import SETUPS, evaluate, primary_setup
from .universe import load_universe

CLOSED = ("target", "stop", "time")
FILLED = (*CLOSED, "open")
LIMIT_TRADE_THROUGH = 0.001  # a limit buy fills only if the low goes 0.1% below it


@dataclass(frozen=True)
class Outcome:
    status: str  # pending | not_triggered | skipped_gap | open | target | stop | time
    fill_offset: int | None = None  # bars after the signal bar
    exit_offset: int | None = None
    fill: float | None = None
    exit: float | None = None
    r: float | None = None  # (exit - fill) / (fill - stop), before costs


def simulate_trade(
    o: np.ndarray, h: np.ndarray, low: np.ndarray, c: np.ndarray,
    entry: float, stop: float, target: float, valid_sessions: int, max_hold: int,
    entry_type: str = BUY_STOP,
) -> Outcome:  # fmt: skip
    """Simulate one trade on the bars that follow the signal bar."""
    n = len(o)
    fill_i, fill = None, None
    for i in range(min(valid_sessions, n)):
        if entry_type == LIMIT:
            if low[i] < entry * (1 - LIMIT_TRADE_THROUGH):
                fill_i, fill = i, float(min(o[i], entry))
                break
        else:
            if o[i] >= target:
                return Outcome("skipped_gap")
            if h[i] >= entry:
                fill_i, fill = i, float(max(o[i], entry))
                break
    if fill_i is None:
        return Outcome("pending" if n < valid_sessions else "not_triggered")
    if fill <= stop:  # a limit order filled on a gap below the stop: out at the open, no gain or loss
        return Outcome("stop", fill_i, fill_i, fill, fill, 0.0)

    risk = fill - stop

    def done(j: int, price: float, status: str) -> Outcome:
        return Outcome(status, fill_i, j, fill, float(price), (float(price) - fill) / risk)

    for j in range(fill_i, n):
        if j > fill_i:
            if o[j] <= stop:
                return done(j, o[j], "stop")
            if o[j] >= target:
                return done(j, o[j], "target")
        if low[j] <= stop:
            return done(j, stop, "stop")
        if h[j] >= target and not (entry_type == LIMIT and j == fill_i and c[j] < target):
            return done(j, target, "target")
        if j - fill_i + 1 >= max_hold:
            return done(j, c[j], "time")
    last = float(c[-1])
    return Outcome("open", fill_i, None, fill, last, (last - fill) / risk)


def _cost_r(fill: float, stop: float, planned_risk: float, cfg: Config) -> float:
    # Immediate gap exits have zero gross P&L and no positive fill-to-stop distance.
    risk = fill - stop if fill > stop else planned_risk
    return fill * cfg.backtest.round_trip_cost_pct / 100 / risk


def backtest_symbol(symbol: str, f: pd.DataFrame, cfg: Config, start: pd.Timestamp | None = None) -> list[dict]:
    ev = evaluate(f, cfg)
    o, h, low, c = (f[col].to_numpy(dtype=float) for col in ("open", "high", "low", "close"))
    atr = f["atr14"].to_numpy(dtype=float)
    dates = f.index
    mask = ev["signal"].to_numpy(dtype=bool)
    if start is not None:
        mask = mask & (dates >= start)  # not &=: pandas 3 returns read-only arrays from to_numpy()

    trades: list[dict] = []
    free_from = 0
    for i in np.flatnonzero(mask):
        if i < free_from:
            continue
        row = ev.iloc[i]
        setup = primary_setup(row)
        plan = plan_for(setup, h[i], low[i], c[i], atr[i], cfg)
        if plan is None:
            continue
        out = simulate_trade(
            o[i + 1 :], h[i + 1 :], low[i + 1 :], c[i + 1 :],
            plan.entry, plan.stop, plan.target, plan.valid_sessions, plan.max_hold_days, plan.entry_type,
        )  # fmt: skip
        trade = {
            "symbol": symbol,
            "signal_date": dates[i],
            "setup": setup,
            "entry_type": plan.entry_type,
            "pattern": row["pattern"],
            "market_uptrend": bool(f["market_uptrend"].iloc[i]),
            "status": out.status,
            "entry": plan.entry,
            "stop": plan.stop,
            "target": plan.target,
            "fill": out.fill,
            "exit": out.exit,
            "fill_date": dates[i + 1 + out.fill_offset] if out.fill_offset is not None else pd.NaT,
            "exit_date": dates[i + 1 + out.exit_offset] if out.exit_offset is not None else pd.NaT,
            "bars_held": out.exit_offset - out.fill_offset + 1 if out.exit_offset is not None else None,
            "r_gross": out.r,
            "r": out.r - _cost_r(out.fill, plan.stop, plan.risk_per_share, cfg) if out.r is not None else None,
        }
        trades.append(trade)
        if out.status in FILLED:
            exit_offset = out.exit_offset if out.exit_offset is not None else len(o)
            free_from = i + 1 + exit_offset + 1
    return trades


def run_backtest(features: dict[str, pd.DataFrame], cfg: Config, start: pd.Timestamp | None = None) -> pd.DataFrame:
    rows = [t for sym, f in features.items() for t in backtest_symbol(sym, f, cfg, start)]
    return pd.DataFrame(rows)


def _stats(trades: pd.DataFrame) -> dict:
    closed = trades[trades["status"].isin(CLOSED)].sort_values("exit_date")
    filled = trades["status"].isin(FILLED).sum()
    r = closed["r"].astype(float)
    wins, losses = r[r > 0].sum(), -r[r < 0].sum()
    equity = np.concatenate([[0.0], r.cumsum().to_numpy()])
    drawdown = float((np.maximum.accumulate(equity) - equity).max()) if len(equity) else 0.0
    return {
        "signals": len(trades),
        "triggered_pct": round(100 * filled / len(trades), 1) if len(trades) else 0.0,
        "closed_trades": len(closed),
        "win_rate_pct": round(100 * (r > 0).mean(), 1) if len(r) else None,
        "avg_r": round(r.mean(), 3) if len(r) else None,
        "total_r": round(r.sum(), 1),
        "profit_factor": round(wins / losses, 2) if losses > 0 else None,
        "max_drawdown_r": round(drawdown, 1),
        "avg_bars_held": round(closed["bars_held"].mean(), 1) if len(closed) else None,
    }


def summarize(trades: pd.DataFrame) -> pd.DataFrame:
    """Stats for all trades, per primary setup and per market regime. R is after costs.

    max_drawdown_r adds trades one after another by exit date, ignoring overlap between positions.
    """
    if trades.empty:
        return pd.DataFrame()
    groups = {"all": trades}
    groups |= {f"setup: {s}": trades[trades["setup"] == s] for s in SETUPS}
    groups |= {
        "market: Nifty above 50 DMA": trades[trades["market_uptrend"]],
        "market: Nifty below 50 DMA": trades[~trades["market_uptrend"]],
    }
    return pd.DataFrame([{"group": name, **_stats(t)} for name, t in groups.items() if not t.empty])


def backtest_dir(cfg: Config):
    return cfg.data_dir / "backtest"


def run_backtest_from_disk(cfg: Config, start: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    universe = load_universe(cfg)
    prices, index_prices = load_all(cfg, universe["symbol"].tolist())
    if index_prices is None or not prices:
        raise RuntimeError("No price data yet. Run `swing update` first.")
    features = build_features(prices, index_prices, cfg)
    trades = run_backtest(features, cfg, pd.Timestamp(start) if start else None)
    summary = summarize(trades)
    out = backtest_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    trades.to_csv(out / "trades.csv", index=False)
    summary.to_csv(out / "summary.csv", index=False)
    return trades, summary


def _saved(value, default):
    return default if value is None or value == "" or (isinstance(value, float) and np.isnan(value)) else value


def track_saved_signals(cfg: Config) -> pd.DataFrame:
    """Outcome so far of every saved signal, using the stored prices."""
    rows = []
    cache: dict[str, pd.DataFrame | None] = {}
    for day in signal_dates(cfg):
        _, signals = load_scan(cfg, day)
        for s in signals.to_dict("records"):
            symbol = s["symbol"]
            if symbol not in cache:
                cache[symbol] = load_prices(cfg, symbol)
            prices = cache[symbol]
            if prices is None:
                continue
            future = prices[prices.index > pd.Timestamp(day)]
            # Files saved before plans carried these columns use the buy-stop plan settings.
            entry_type = _saved(s.get("entry_type"), BUY_STOP)
            valid = int(_saved(s.get("valid_sessions"), cfg.plan.valid_sessions))
            max_hold = int(_saved(s.get("max_hold_days"), cfg.backtest.max_hold_days))
            out = simulate_trade(
                *(future[col].to_numpy(dtype=float) for col in ("open", "high", "low", "close")),
                s["entry"], s["stop"], s["target"], valid, max_hold, entry_type,
            )  # fmt: skip
            rows.append(
                {
                    "date": day, "symbol": symbol, "setups": s["setups"], "entry_type": entry_type,
                    "entry": s["entry"], "stop": s["stop"], "target": s["target"], "status": out.status,
                    "fill": out.fill, "last_or_exit": out.exit,
                    "r": round(out.r, 2) if out.r is not None else None,
                }
            )  # fmt: skip
    return pd.DataFrame(rows)
