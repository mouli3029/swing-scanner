"""Settings loaded from config.toml, with defaults for every value."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

KNOWN_PATTERNS = ("morning_star", "bullish_engulfing", "hammer", "inside_bar", "nr7")
VOLUME_SURGE = "volume_surge"
BREAKOUT = "breakout"
MOMENTUM = "momentum"
CANDLE = "candle"
# Order = priority when a stock matches several setups (its primary setup picks the trade plan).
KNOWN_SETUPS = (VOLUME_SURGE, BREAKOUT, MOMENTUM, CANDLE)


@dataclass(frozen=True)
class Account:
    capital: float = 200_000
    risk_per_trade_pct: float = 1.0
    max_position_pct: float = 25.0


UNIVERSE_SOURCES = ("market_cap", "index")


@dataclass(frozen=True)
class Universe:
    source: str = "market_cap"
    min_market_cap_cr: float = 1000
    index: str = "nifty500"
    min_price: float = 50
    min_avg_traded_value_cr: float = 10
    require_market_uptrend: bool = False


@dataclass(frozen=True)
class Data:
    history_years: int = 10
    batch_size: int = 50
    scan_retention_sessions: int = 100


@dataclass(frozen=True)
class Setups:
    # Only volume_surge passed the backtest (docs/FORMULA.md); the others are off by default.
    enabled: tuple[str, ...] = ("volume_surge",)


@dataclass(frozen=True)
class VolumeSurge:
    """Signal and trade plan for the volume surge setup. See docs/FORMULA.md."""

    volume_multiple: float = 5  # volume vs the average over volume_lookback
    min_gain_pct: float = 6  # close vs previous close
    close_in_top_pct: float = 30  # close in the top X% of the day's range
    require_52w_high: bool = True  # close above the previous 52-week high; false: previous `breakout.lookback` high
    pullback_pct: float = 3  # limit buy this far below the signal day's close
    valid_sessions: int = 5  # cancel the limit order if not filled within this many sessions
    stop_atr: float = 2.0  # legacy config compatibility only
    target_atr: float = 1.5  # target = entry + target_atr × ATR(14)
    max_hold_days: int = 20  # exit at the close after this many sessions
    max_atr_pct: float = 6  # ATR(14) as a percentage of close
    volume_lookback: int = 40  # previous sessions used for average volume


@dataclass(frozen=True)
class Breakout:
    lookback: int = 20
    volume_multiple: float = 1.5
    close_in_top_pct: float = 25
    max_base_range_pct: float = 15
    squeeze_lookback: int = 126


@dataclass(frozen=True)
class Momentum:
    rs_top_pct: float = 20
    rsi_low: float = 40
    rsi_high: float = 50
    rsi_lookback: int = 5
    max_above_ema20_pct: float = 4
    max_below_ema20_pct: float = 2


@dataclass(frozen=True)
class Candles:
    support_tolerance_pct: float = 2
    patterns: tuple[str, ...] = KNOWN_PATTERNS


@dataclass(frozen=True)
class Plan:
    entry_buffer_pct: float = 0.1
    stop_buffer_pct: float = 0.1  # legacy config compatibility only
    max_stop_atr: float = 1.5  # legacy config compatibility only
    target_r: float = 2.0
    valid_sessions: int = 2
    stop_loss_pct: float = 2.5  # below planned entry for every setup


@dataclass(frozen=True)
class Backtest:
    max_hold_days: int = 20
    round_trip_cost_pct: float = 0.25


@dataclass(frozen=True)
class Config:
    data_dir: Path
    account: Account = field(default_factory=Account)
    universe: Universe = field(default_factory=Universe)
    data: Data = field(default_factory=Data)
    setups: Setups = field(default_factory=Setups)
    volume_surge: VolumeSurge = field(default_factory=VolumeSurge)
    breakout: Breakout = field(default_factory=Breakout)
    momentum: Momentum = field(default_factory=Momentum)
    candles: Candles = field(default_factory=Candles)
    plan: Plan = field(default_factory=Plan)
    backtest: Backtest = field(default_factory=Backtest)


_SECTIONS = {
    "account": Account,
    "universe": Universe,
    "data": Data,
    "setups": Setups,
    "volume_surge": VolumeSurge,
    "breakout": Breakout,
    "momentum": Momentum,
    "candles": Candles,
    "plan": Plan,
    "backtest": Backtest,
}


def _build_section(name: str, cls: type, raw: dict[str, Any]) -> Any:
    allowed = {f.name for f in fields(cls)}
    unknown = set(raw) - allowed
    if unknown:
        raise ValueError(f"Unknown keys in [{name}]: {', '.join(sorted(unknown))}")
    values = {k: tuple(v) if isinstance(v, list) else v for k, v in raw.items()}
    return cls(**values)


def parse_config(raw: dict[str, Any], data_dir: Path) -> Config:
    unknown = set(raw) - set(_SECTIONS)
    if unknown:
        raise ValueError(f"Unknown sections in config: {', '.join(sorted(unknown))}")
    sections = {name: _build_section(name, cls, raw.get(name, {})) for name, cls in _SECTIONS.items()}
    if sections["universe"].source not in UNIVERSE_SOURCES:
        raise ValueError(f"universe.source must be one of: {', '.join(UNIVERSE_SOURCES)}")
    stop_pct = sections["plan"].stop_loss_pct
    if type(stop_pct) not in (int, float) or not 0 < stop_pct < 100:
        raise ValueError("plan.stop_loss_pct must be between 0 and 100 exclusive")
    volume_lookback = sections["volume_surge"].volume_lookback
    if type(volume_lookback) is not int or volume_lookback < 1:
        raise ValueError("volume_surge.volume_lookback must be a positive integer")
    if type(sections["data"].scan_retention_sessions) is not int or sections["data"].scan_retention_sessions < 1:
        raise ValueError("data.scan_retention_sessions must be a positive integer")
    bad_setups = set(sections["setups"].enabled) - set(KNOWN_SETUPS)
    if bad_setups:
        raise ValueError(f"Unknown setups: {', '.join(sorted(bad_setups))}. Known: {', '.join(KNOWN_SETUPS)}")
    bad = set(sections["candles"].patterns) - set(KNOWN_PATTERNS)
    if bad:
        raise ValueError(f"Unknown candle patterns: {', '.join(sorted(bad))}. Known: {', '.join(KNOWN_PATTERNS)}")
    return Config(data_dir=data_dir, **sections)


def load_config(path: str | Path | None = None) -> Config:
    """Load settings. Data files live in a `data/` folder next to the config file."""
    config_path = Path(path or os.environ.get("SWING_CONFIG", "config.toml")).resolve()
    raw = tomllib.loads(config_path.read_text()) if config_path.exists() else {}
    return parse_config(raw, data_dir=Path(os.environ.get("SWING_DATA_DIR", config_path.parent / "data")).resolve())
