"""Run the setups on the latest bar of every stock and save the day's signals."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .config import Config
from .data import load_all
from .features import MARKET_TREND_DAYS, build_features
from .indicators import sma
from .plan import plan_for, position_size
from .setups import evaluate, primary_setup, setup_label
from .universe import load_universe

SIGNAL_COLUMNS = [
    "date", "symbol", "company", "industry", "mcap_cr", "setups", "primary_setup", "pattern", "close",
    "entry_type", "entry", "stop", "target", "risk_pct", "valid_sessions", "max_hold_days", "qty",
    "position_value", "score", "rs_rank", "vol_ratio", "vol_ratio50", "vol_ratio_surge", "volume_lookback",
    "gain_pct", "base_range_pct",
    "atr_capped", "market_uptrend",
]  # fmt: skip


@dataclass
class ScanResult:
    date: pd.Timestamp
    market_uptrend: bool
    signals: pd.DataFrame
    scanned: int
    stale: list[str] = field(default_factory=list)


def scan_features(features: dict[str, pd.DataFrame], index_prices: pd.DataFrame, universe: pd.DataFrame, cfg: Config) -> ScanResult:
    """Signals for the most recent session. Stocks without a bar on that date are reported as stale."""
    date = index_prices.index[-1]
    index_close = index_prices["close"]
    market_uptrend = bool(index_close.iloc[-1] > sma(index_close, MARKET_TREND_DAYS).iloc[-1])
    names = universe.set_index("symbol")

    rows, stale = [], []
    for symbol, f in features.items():
        if f.index[-1] != date:
            stale.append(symbol)
            continue
        ev = evaluate(f, cfg).iloc[-1]
        if not ev["signal"]:
            continue
        bar = f.iloc[-1]
        setup = primary_setup(ev)
        plan = plan_for(setup, bar["high"], bar["low"], bar["close"], bar["atr14"], cfg)
        if plan is None:
            continue
        qty = position_size(plan.entry, plan.stop, cfg.account)
        rows.append(
            {
                "date": date.date().isoformat(),
                "symbol": symbol,
                "company": names["company"].get(symbol, ""),
                "industry": names["industry"].get(symbol, ""),
                "mcap_cr": names["mcap_cr"].get(symbol) if "mcap_cr" in names else None,
                "setups": setup_label(ev),
                "primary_setup": setup,
                "pattern": ev["pattern"],
                "close": round(float(bar["close"]), 2),
                "entry_type": plan.entry_type,
                "entry": plan.entry,
                "stop": plan.stop,
                "target": plan.target,
                "risk_pct": plan.risk_pct,
                "valid_sessions": plan.valid_sessions,
                "max_hold_days": plan.max_hold_days,
                "qty": qty,
                "position_value": round(qty * plan.entry, 2),
                "score": float(ev["score"]),
                "rs_rank": round(float(bar["rs_rank"]), 3) if pd.notna(bar["rs_rank"]) else None,
                "vol_ratio": round(float(bar["vol_ratio"]), 2),
                "vol_ratio50": round(float(bar["vol_ratio50"]), 2),
                "vol_ratio_surge": round(float(bar["vol_ratio_surge"]), 2),
                "volume_lookback": cfg.volume_surge.volume_lookback,
                "gain_pct": round(float(bar["gain_pct"]), 2),
                "base_range_pct": round(float(bar["base_range_pct"]), 1),
                "atr_capped": plan.atr_capped,
                "market_uptrend": market_uptrend,
            }
        )
    signals = pd.DataFrame(rows, columns=SIGNAL_COLUMNS)
    signals = signals.sort_values("score", ascending=False).reset_index(drop=True)
    return ScanResult(date, market_uptrend, signals, scanned=len(features) - len(stale), stale=sorted(stale))


def signals_dir(cfg: Config) -> Path:
    return cfg.data_dir / "signals"


def save_scan(cfg: Config, result: ScanResult) -> Path:
    out = signals_dir(cfg)
    out.mkdir(parents=True, exist_ok=True)
    day = result.date.date().isoformat()
    result.signals.to_csv(out / f"{day}.csv", index=False)
    meta = {"date": day, "market_uptrend": result.market_uptrend, "scanned": result.scanned, "stale": result.stale}
    (out / f"{day}.json").write_text(json.dumps(meta, indent=2))
    # Keep a rolling window so the saved-signal/backtest view always represents
    # the latest configured sessions without growing indefinitely.
    days = sorted((p.stem for p in out.glob("*.csv")), reverse=True)
    for old_day in days[cfg.data.scan_retention_sessions:]:
        (out / f"{old_day}.csv").unlink(missing_ok=True)
        (out / f"{old_day}.json").unlink(missing_ok=True)
    return out / f"{day}.csv"


def run_scan(cfg: Config) -> ScanResult:
    universe = load_universe(cfg)
    prices, index_prices = load_all(cfg, universe["symbol"].tolist())
    if index_prices is None or not prices:
        raise RuntimeError("No price data yet. Run `swing update` first.")
    features = build_features(prices, index_prices, cfg)
    result = scan_features(features, index_prices, universe, cfg)
    save_scan(cfg, result)
    return result


def signal_dates(cfg: Config) -> list[str]:
    """Dates (YYYY-MM-DD) with saved scans, newest first."""
    return sorted((p.stem for p in signals_dir(cfg).glob("*.csv")), reverse=True)


def load_scan(cfg: Config, day: str) -> tuple[dict, pd.DataFrame]:
    meta_path = signals_dir(cfg) / f"{day}.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {"date": day}
    # Older files may lack columns added since; they come back empty.
    signals = pd.read_csv(signals_dir(cfg) / f"{day}.csv")
    if "vol_ratio_surge" not in signals and "vol_ratio50" in signals:
        # Scans made before volume_lookback was configurable used 50 sessions.
        signals["vol_ratio_surge"] = signals["vol_ratio50"]
        signals["volume_lookback"] = 50
    signals = signals.reindex(columns=SIGNAL_COLUMNS)
    text_columns = ["company", "industry", "setups", "pattern", "entry_type"]
    signals[text_columns] = signals[text_columns].astype(object).fillna("")
    return meta, signals
