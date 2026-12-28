import pandas as pd
import pytest
from conftest import breakout_series, flat_index

from swing_scanner.config import parse_config
from swing_scanner.features import build_features
from swing_scanner.scan import SIGNAL_COLUMNS, load_scan, save_scan, scan_features, signal_dates
from swing_scanner.universe import parse_nse_list

UNIVERSE = pd.DataFrame({"symbol": ["BRK", "OLD"], "company": ["Breakout Ltd", "Old Ltd"], "industry": ["X", "Y"]})


def test_scan_returns_plan_for_latest_signal_and_reports_stale(cfg):
    brk = breakout_series()
    old = breakout_series().iloc[:-5]
    index_prices = flat_index(brk)
    features = build_features({"BRK": brk, "OLD": old}, index_prices, cfg)

    result = scan_features(features, index_prices, UNIVERSE, cfg)

    assert result.stale == ["OLD"]
    assert result.scanned == 1
    row = result.signals.iloc[0]
    assert row["symbol"] == "BRK"
    assert row["company"] == "Breakout Ltd"
    assert "breakout" in row["setups"]
    assert row["entry"] == 162.17  # 162 × 1.001, rounded up to the ₹0.01 tick
    assert row["stop"] < row["entry"] < row["target"]
    assert row["qty"] > 0


def test_scan_gives_volume_surge_its_limit_plan(default_cfg):
    brk = breakout_series(breakout_volume=6e6)
    index_prices = flat_index(brk)
    result = scan_features(build_features({"BRK": brk}, index_prices, default_cfg), index_prices, UNIVERSE, default_cfg)
    row = result.signals.iloc[0]
    assert row["primary_setup"] == "volume_surge"
    assert (row["entry_type"], row["valid_sessions"], row["max_hold_days"]) == ("limit", 5, 20)
    assert row["entry"] == 157.14  # 162 × 0.97
    assert row["vol_ratio50"] == 6.0
    assert row["vol_ratio_surge"] == 6.0
    assert row["volume_lookback"] == 40


def test_saved_scan_keeps_its_volume_lookback(tmp_path):
    cfg = parse_config({"volume_surge": {"volume_lookback": 20}}, tmp_path)
    brk = breakout_series(breakout_volume=6e6)
    brk.loc[brk.index[-51:-21], "volume"] = 5e6
    index_prices = flat_index(brk)
    result = scan_features(build_features({"BRK": brk}, index_prices, cfg), index_prices, UNIVERSE, cfg)
    save_scan(cfg, result)

    default_cfg = parse_config({}, tmp_path)
    _, signals = load_scan(default_cfg, result.date.date().isoformat())
    assert signals.loc[0, "volume_lookback"] == 20
    assert signals.loc[0, "vol_ratio_surge"] == 6.0
    assert signals.loc[0, "vol_ratio50"] == 1.76  # 6 / 3.4, still the fixed 50-day ratio


def test_config_rejects_unknown_setups(tmp_path):
    with pytest.raises(ValueError, match="Unknown setups"):
        parse_config({"setups": {"enabled": ["volume"]}}, tmp_path)


def test_saved_scan_round_trips_including_empty_day(cfg):
    brk = breakout_series(breakout_volume=1e6)
    index_prices = flat_index(brk)
    result = scan_features(build_features({"BRK": brk}, index_prices, cfg), index_prices, UNIVERSE, cfg)
    assert result.signals.empty

    save_scan(cfg, result)
    day = result.date.date().isoformat()
    assert signal_dates(cfg) == [day]
    meta, signals = load_scan(cfg, day)
    assert meta["scanned"] == 1
    assert signals.empty


def test_load_scan_tolerates_files_from_before_a_column_was_added(cfg):
    folder = cfg.data_dir / "signals"
    folder.mkdir(parents=True)
    pd.DataFrame([{"date": "2026-01-02", "symbol": "AAA", "setups": "breakout", "entry": 10.0}]).to_csv(
        folder / "2026-01-02.csv", index=False
    )
    _, signals = load_scan(cfg, "2026-01-02")
    assert list(signals.columns) == SIGNAL_COLUMNS
    assert signals.loc[0, "symbol"] == "AAA"
    assert signals.loc[0, "industry"] == ""
    assert pd.isna(signals.loc[0, "mcap_cr"])
    assert pd.isna(signals.loc[0, "volume_lookback"])


def test_load_scan_maps_the_old_fixed_volume_ratio(cfg):
    folder = cfg.data_dir / "signals"
    folder.mkdir(parents=True)
    pd.DataFrame([{"date": "2026-01-02", "symbol": "AAA", "vol_ratio50": 7.25}]).to_csv(
        folder / "2026-01-02.csv", index=False
    )
    _, signals = load_scan(cfg, "2026-01-02")
    assert signals.loc[0, "vol_ratio_surge"] == 7.25
    assert signals.loc[0, "volume_lookback"] == 50


def test_config_rejects_unknown_keys(tmp_path):
    with pytest.raises(ValueError, match="Unknown keys in \\[account\\]"):
        parse_config({"account": {"captial": 1}}, tmp_path)


def test_config_rejects_unknown_patterns(tmp_path):
    with pytest.raises(ValueError, match="Unknown candle patterns"):
        parse_config({"candles": {"patterns": ["doji"]}}, tmp_path)


def test_config_reads_values(tmp_path):
    cfg = parse_config(
        {"account": {"capital": 500000}, "candles": {"patterns": ["hammer"]}, "volume_surge": {"volume_lookback": 25}},
        tmp_path,
    )
    assert cfg.account.capital == 500000
    assert cfg.candles.patterns == ("hammer",)
    assert cfg.account.risk_per_trade_pct == 1.0
    assert cfg.volume_surge.volume_lookback == 25


@pytest.mark.parametrize("lookback", [0, -1, 1.5, True, "40"])
def test_config_rejects_invalid_volume_lookback(tmp_path, lookback):
    with pytest.raises(ValueError, match="volume_lookback must be a positive integer"):
        parse_config({"volume_surge": {"volume_lookback": lookback}}, tmp_path)


def test_parse_nse_list_keeps_eq_series():
    text = "Company Name,Industry,Symbol,Series,ISIN Code\nA Ltd,IT,AAA,EQ,X1\nB Ltd,IT,BBB,BE,X2\n"
    assert parse_nse_list(text)["symbol"].tolist() == ["AAA"]
