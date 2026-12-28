from dataclasses import replace

import pandas as pd
import pytest
from conftest import breakout_series, flat_index

from swing_scanner.features import add_indicators, build_features
from swing_scanner.setups import (
    evaluate,
    momentum_pullback,
    near_support,
    primary_setup,
    setup_label,
    setups_in_label,
    trend_filter,
)


def features_for(df, cfg):
    return build_features({"TEST": df}, flat_index(df), cfg)["TEST"]


def test_breakout_on_volume_out_of_tight_base(cfg):
    ev = evaluate(features_for(breakout_series(), cfg), cfg)
    last = ev.iloc[-1]
    assert last["breakout"]
    assert last["signal"]
    assert not ev["breakout"].iloc[:-1].any()


def test_breakout_needs_volume(cfg):
    ev = evaluate(features_for(breakout_series(breakout_volume=1.2e6), cfg), cfg)
    assert not ev["breakout"].iloc[-1]


def test_no_signals_in_downtrend(cfg):
    ev = evaluate(features_for(breakout_series(trend="down"), cfg), cfg)
    assert not ev["signal"].any()


def test_base_columns_exclude_the_current_bar(cfg):
    f = add_indicators(breakout_series(), cfg)
    assert f["prior_high"].iloc[-1] < f["high"].iloc[-1]
    assert f["vol_avg20"].iloc[-1] == 1e6
    assert f["vol_avg_surge"].iloc[-1] == 1e6


def test_market_filter_blocks_signals_when_enabled(cfg):
    strict = replace(cfg, universe=replace(cfg.universe, require_market_uptrend=True))
    f = features_for(breakout_series(), cfg)
    f["market_uptrend"] = False
    assert trend_filter(f, cfg).iloc[-1]
    assert not trend_filter(f, strict).iloc[-1]


def momentum_frame(rs_rank=0.9, rsi_values=(60, 55, 48, 44, 46, 49)):
    n = len(rsi_values)
    close = [100, 99, 98, 97, 98, 99.5][:n]
    return pd.DataFrame({"rs_rank": rs_rank, "rsi14": list(rsi_values), "close": close, "ema20": 98.0})


def test_momentum_pullback_detects_rsi_turn_in_leader(cfg):
    assert momentum_pullback(momentum_frame(), cfg).iloc[-1]


def test_momentum_pullback_needs_relative_strength(cfg):
    assert not momentum_pullback(momentum_frame(rs_rank=0.5), cfg).iloc[-1]


def test_momentum_pullback_rejects_too_deep_rsi_drop(cfg):
    assert not momentum_pullback(momentum_frame(rsi_values=(60, 50, 40, 35, 38, 42)), cfg).iloc[-1]


def test_momentum_pullback_rejects_price_far_above_ema(cfg):
    f = momentum_frame()
    f["ema20"] = 90.0
    assert not momentum_pullback(f, cfg).iloc[-1]


def test_near_support_when_low_tags_ema20(cfg):
    f = pd.DataFrame({"low": [99.5, 105], "close": [101, 106], "ema20": [100, 100], "ema50": [90, 90]})
    assert near_support(f, cfg).tolist() == [True, False]


def test_setup_label_lists_all_matches():
    row = pd.Series(
        {"volume_surge": False, "breakout": True, "momentum": False, "candle": True, "pattern": "nr7", "new_52w_high": True}
    )
    assert setup_label(row) == "breakout, candle (nr7), 52w high"


def test_volume_surge_on_5x_volume_big_up_day_at_52w_high(cfg):
    # breakout_series: last bar over 6% up, closes at its high, above the 52w high
    ev = evaluate(features_for(breakout_series(breakout_volume=6e6), cfg), cfg)  # 6× the 40-day average
    assert ev["volume_surge"].iloc[-1]
    assert primary_setup(ev.iloc[-1]) == "volume_surge"  # also a breakout; volume_surge has priority
    assert setup_label(ev.iloc[-1]) == "volume_surge, breakout, 52w high"


def test_volume_surge_needs_the_volume_multiple(cfg):
    ev = evaluate(features_for(breakout_series(breakout_volume=4e6), cfg), cfg)
    assert not ev["volume_surge"].iloc[-1]
    assert ev["breakout"].iloc[-1]


def test_configured_volume_lookback_changes_the_signal(default_cfg):
    prices = breakout_series(breakout_volume=6e6)
    # Higher volume 41–50 sessions ago should affect the 50-day average only.
    prices.loc[prices.index[-51:-41], "volume"] = 5e6
    cfg50 = replace(default_cfg, volume_surge=replace(default_cfg.volume_surge, volume_lookback=50))
    f40 = features_for(prices, default_cfg)
    f50 = features_for(prices, cfg50)

    assert f40["vol_avg_surge"].iloc[-1] == 1e6
    assert f50["vol_avg_surge"].iloc[-1] == 1.8e6
    assert f40["vol_ratio_surge"].iloc[-1] == 6.0
    assert f50["vol_ratio_surge"].iloc[-1] == pytest.approx(6 / 1.8)
    assert f40["vol_ratio50"].iloc[-1] == f50["vol_ratio_surge"].iloc[-1]
    assert f40["vol_avg_surge"].iloc[:40].isna().all()
    assert pd.notna(f40["vol_avg_surge"].iloc[40])
    pd.testing.assert_series_equal(f40["vol_ratio"], f50["vol_ratio"])
    assert evaluate(f40, default_cfg)["volume_surge"].iloc[-1]
    assert not evaluate(f50, cfg50)["volume_surge"].iloc[-1]


def test_volume_surge_needs_the_minimum_gain(cfg):
    strict = replace(cfg, volume_surge=replace(cfg.volume_surge, min_gain_pct=7))
    assert not evaluate(features_for(breakout_series(breakout_volume=6e6), strict), strict)["volume_surge"].iloc[-1]


def test_volume_surge_can_use_the_20_day_high_instead(cfg):
    f = features_for(breakout_series(breakout_volume=6e6), cfg)
    f.loc[f.index[-1], "high_52w_prior"] = 999.0  # pretend the 52-week high is far above
    assert not evaluate(f, cfg)["volume_surge"].iloc[-1]
    loose = replace(cfg, volume_surge=replace(cfg.volume_surge, require_52w_high=False))
    assert evaluate(f, loose)["volume_surge"].iloc[-1]


def test_disabled_setups_never_signal(default_cfg):
    assert default_cfg.setups.enabled == ("volume_surge",)
    ev = evaluate(features_for(breakout_series(), default_cfg), default_cfg)  # a breakout, but only 3× volume
    assert not ev["breakout"].any()
    assert not ev["candle"].any()
    assert not ev["signal"].iloc[-1]


def test_setups_in_label_ignores_pattern_and_52w_text():
    assert setups_in_label("breakout, candle (inside_bar), 52w high") == {"breakout", "candle"}
    assert setups_in_label("momentum") == {"momentum"}
    assert setups_in_label("") == set()


def test_score_formula_on_breakout_bar(cfg):
    f = features_for(breakout_series(), cfg)
    last = f.iloc[-1]
    vol = min(last["vol_ratio"], 3) / 3
    tight = 1 - min(last["base_range_pct"] / 30, 1)
    expected = round(100 * (0.5 * last["rs_rank"] + 0.3 * vol + 0.2 * tight), 1)  # weight 1.0: a breakout
    assert evaluate(f, cfg)["score"].iloc[-1] == pytest.approx(expected)


def test_balanced_signal_thresholds(default_cfg):
    f = features_for(breakout_series(breakout_volume=6e6), default_cfg)
    day = f.index[-1]
    f.loc[day, ["close", "gain_pct", "atr14"]] = [200, 6, 12]
    assert evaluate(f, default_cfg).loc[day, "volume_surge"]
    f.loc[day, "gain_pct"] = 5.99
    assert not evaluate(f, default_cfg).loc[day, "volume_surge"]
    f.loc[day, ["gain_pct", "atr14"]] = [6, 12.01]
    assert not evaluate(f, default_cfg).loc[day, "volume_surge"]
    relaxed = replace(default_cfg, volume_surge=replace(default_cfg.volume_surge, max_atr_pct=7))
    assert evaluate(f, relaxed).loc[day, "volume_surge"]
