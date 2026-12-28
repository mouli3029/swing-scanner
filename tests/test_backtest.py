import numpy as np
import pandas as pd
import pytest
from conftest import breakout_series, flat_index

from swing_scanner.backtest import backtest_symbol, simulate_trade, summarize, track_saved_signals
from swing_scanner.data import save_prices
from swing_scanner.features import build_features
from swing_scanner.plan import LIMIT, make_plan
from swing_scanner.setups import evaluate


def sim(rows, entry=101.0, stop=99.0, target=105.0, valid=2, max_hold=20):
    a = np.array(rows, dtype=float).reshape(-1, 4)
    return simulate_trade(a[:, 0], a[:, 1], a[:, 2], a[:, 3], entry, stop, target, valid, max_hold)


def test_not_triggered_after_valid_sessions():
    assert sim([(100, 100.5, 99.5, 100), (100, 100.8, 99.6, 100)]).status == "not_triggered"


def test_pending_while_entry_window_is_open():
    assert sim([(100, 100.5, 99.5, 100)]).status == "pending"


def test_fill_then_target():
    out = sim([(100, 101.5, 99.8, 101.2), (101.5, 106, 101, 105.5)])
    assert (out.status, out.fill, out.exit, out.fill_offset, out.exit_offset) == ("target", 101.0, 105.0, 0, 1)
    assert out.r == pytest.approx(2.0)


def test_gap_above_entry_fills_at_open():
    out = sim([(102, 103, 101.5, 102.5), (102.5, 106, 102, 105)])
    assert out.fill == 102.0
    assert out.r == pytest.approx((105 - 102) / 3)


def test_gap_above_target_skips_trade():
    assert sim([(106, 107, 105.5, 106)]).status == "skipped_gap"


def test_stop_assumed_first_when_bar_hits_both():
    out = sim([(100, 101.5, 99.8, 101.2), (101, 106, 98, 104)])
    assert (out.status, out.exit) == ("stop", 99.0)
    assert out.r == pytest.approx(-1.0)


def test_gap_above_target_after_fill_exits_at_open():
    out = sim([(100, 101.5, 99.8, 101.2), (106, 107, 105, 106.5)])
    assert (out.status, out.exit) == ("target", 106.0)
    assert out.r == pytest.approx(2.5)


def lim(rows, entry=97.0, stop=93.0, target=101.0, valid=5, max_hold=15):
    a = np.array(rows, dtype=float).reshape(-1, 4)
    return simulate_trade(a[:, 0], a[:, 1], a[:, 2], a[:, 3], entry, stop, target, valid, max_hold, LIMIT)


def test_limit_needs_price_to_trade_through_the_entry():
    assert lim([(99, 100, 97.0, 99)], valid=1).status == "not_triggered"  # touched 97.00 only
    out = lim([(99, 100, 96.8, 99), (99, 102, 98, 101.5)])
    assert (out.status, out.fill, out.exit) == ("target", 97.0, 101.0)
    assert out.r == pytest.approx(1.0)  # (101 − 97) / (97 − 93)


def test_limit_gap_below_entry_fills_at_open():
    out = lim([(95, 96, 94, 95.5), (96, 102, 95.5, 100)])
    assert (out.fill, out.status) == (95.0, "target")


def test_limit_gap_below_stop_exits_at_once_without_gain_or_loss():
    out = lim([(90, 92, 89, 91)])
    assert (out.status, out.fill, out.exit, out.r) == ("stop", 90.0, 90.0, 0.0)


def test_limit_fill_bar_counts_target_only_if_close_is_above_it():
    assert lim([(99, 102, 96.5, 99), (99, 100, 98, 99)], max_hold=2).status == "time"
    assert lim([(99, 102, 96.5, 101.5)]).status == "target"


def test_limit_entry_ignores_open_above_target():
    assert lim([(103, 104, 96.5, 98), (98, 99, 97, 98.5)], max_hold=2).status == "time"


def test_track_saved_signals_uses_each_saved_plan(cfg):
    idx = pd.DatetimeIndex(pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-05"]), name="date")
    prices = pd.DataFrame(
        {"open": [100, 99, 99], "high": [101, 100, 102], "low": [99, 96.8, 98], "close": [100, 99, 101.5], "volume": 1.0},
        index=idx,
    )
    save_prices(cfg, "AAA", prices)
    folder = cfg.data_dir / "signals"
    folder.mkdir(parents=True)
    pd.DataFrame(
        [
            {"symbol": "AAA", "setups": "volume_surge", "entry_type": "limit", "entry": 97.0, "stop": 93.0,
             "target": 101.0, "valid_sessions": 5, "max_hold_days": 15},
            {"symbol": "AAA", "setups": "breakout", "entry": 101.5, "stop": 98.0, "target": 108.5},  # old file style
        ]
    ).to_csv(folder / "2026-01-01.csv", index=False)  # fmt: skip

    hist = track_saved_signals(cfg).set_index("setups")

    assert (hist.loc["volume_surge", "entry_type"], hist.loc["volume_surge", "status"]) == ("limit", "target")
    # Old file: buy-stop defaults. Fills at 101.5 on Jan 5 (high 102), whose low of 98 hits the stop.
    assert (hist.loc["breakout", "entry_type"], hist.loc["breakout", "status"]) == ("buy_stop", "stop")
    assert hist.loc["breakout", "fill"] == 101.5


def test_backtest_holds_one_trade_per_stock_and_subtracts_costs(cfg):
    df = breakout_series()
    signal_day = df.index[-1]
    after = pd.DataFrame(
        {
            "open": [162.0, 163.0], "high": [163.0, 175.0], "low": [161.0, 162.5],
            "close": [162.8, 174.0], "volume": [1e6, 3e6],
        },
        index=pd.bdate_range(signal_day + pd.offsets.BDay(), periods=2, name="date"),
    )  # fmt: skip
    f = build_features({"BRK": pd.concat([df, after])}, flat_index(pd.concat([df, after])), cfg)["BRK"]
    assert evaluate(f, cfg)["breakout"].iloc[-1]  # the exit day is a breakout too, but a trade is open

    trades = backtest_symbol("BRK", f, cfg, start=signal_day)  # the synthetic trend has earlier candle signals

    assert len(trades) == 1
    t = trades[0]
    plan = make_plan(162.0, 155.5, f.loc[signal_day, "atr14"], cfg.plan)
    assert (t["signal_date"], t["status"], t["fill"], t["exit"]) == (signal_day, "target", plan.entry, plan.target)
    cost_r = plan.entry * cfg.backtest.round_trip_cost_pct / 100 / (plan.entry - plan.stop)
    assert t["r"] == pytest.approx(t["r_gross"] - cost_r)


def test_gap_below_stop_exits_at_open():
    out = sim([(100, 101.5, 99.8, 101.2), (97, 98, 96, 97.5)])
    assert (out.status, out.exit) == ("stop", 97.0)
    assert out.r == pytest.approx(-2.0)


def test_time_exit_at_close():
    rows = [(100, 101.5, 99.8, 101.2), (101, 102, 100.5, 101.5), (101.5, 102.5, 101, 102)]
    out = sim(rows, max_hold=3)
    assert (out.status, out.exit, out.exit_offset) == ("time", 102.0, 2)


def test_open_when_data_ends():
    out = sim([(100, 101.5, 99.8, 101.2), (101, 102, 100.5, 102)])
    assert (out.status, out.exit) == ("open", 102.0)


def test_summarize_stats():
    trades = pd.DataFrame(
        {
            "status": ["target", "stop", "stop", "target", "not_triggered"],
            "r": [2.0, -1.0, -1.0, 2.0, None],
            "exit_date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", None]),
            "bars_held": [5, 2, 3, 6, None],
            "setup": ["breakout", "breakout", "candle", "momentum", "breakout"],
            "market_uptrend": [True, True, False, True, False],
        }
    )
    all_row = summarize(trades).set_index("group").loc["all"]
    assert all_row["signals"] == 5
    assert all_row["closed_trades"] == 4
    assert all_row["win_rate_pct"] == 50.0
    assert all_row["avg_r"] == 0.5
    assert all_row["profit_factor"] == 2.0
    assert all_row["max_drawdown_r"] == 2.0


@pytest.mark.parametrize("opening", [153.21, 150.0])
def test_fixed_stop_gap_charges_costs_on_planned_risk(default_cfg, opening):
    prices = breakout_series(breakout_volume=6e6)
    signal_day = prices.index[-1]
    prices.loc[signal_day + pd.offsets.BDay()] = [opening, opening + 1, opening - 1, opening, 1e6]
    f = build_features({"BRK": prices}, flat_index(prices), default_cfg)["BRK"]
    trade, = backtest_symbol("BRK", f, default_cfg, start=signal_day)
    assert (trade["entry"], trade["stop"], trade["status"]) == (157.14, 153.21, "stop")
    assert trade["r_gross"] == 0
    assert trade["r"] == pytest.approx(-opening * 0.0025 / 3.93)
