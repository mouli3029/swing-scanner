import math

import pytest

from swing_scanner.config import Account, Plan, VolumeSurge, parse_config
from swing_scanner.plan import (
    BUY_STOP,
    LIMIT,
    make_pullback_plan,
    make_plan,
    plan_for,
    position_size,
    round_to_tick,
    tick_size,
)


@pytest.mark.parametrize(
    ("price", "tick"),
    [(100, 0.01), (249.99, 0.01), (250, 0.05), (2_000, 0.10), (7_000, 0.50), (15_000, 1.00), (25_000, 5.00)],
)
def test_tick_size_by_price_band(price, tick):
    assert tick_size(price) == tick


def test_round_to_tick():
    assert round_to_tick(1234.56, "up") == 1234.6
    assert round_to_tick(1234.56, "down") == 1234.5
    assert round_to_tick(500.5, "up") == 500.5  # already on a tick


def test_plan_uses_signal_candle_when_stop_within_atr_cap():
    p = make_plan(high=500, low=480, atr=20, plan=Plan())
    assert (p.entry, p.stop, p.risk_per_share, p.target) == (500.5, 479.5, 21.0, 542.5)
    assert not p.atr_capped


def test_plan_caps_wide_stop_at_atr_multiple():
    p = make_plan(high=500, low=480, atr=10, plan=Plan())
    assert p.stop == 485.5
    assert p.atr_capped
    assert p.target == 530.5


def test_plan_rejects_missing_atr():
    assert make_plan(high=500, low=480, atr=math.nan, plan=Plan()) is None


def test_pullback_plan_is_a_limit_below_close_with_atr_stop_and_target():
    p = make_pullback_plan(close=1000, atr=30, vs=VolumeSurge())
    # entry 1000 × 0.97 = 970.00; stop 970 − 2 × 30 = 910.00; target 970 + 1.5 × 30 = 1015.00
    assert (p.entry, p.stop, p.target, p.risk_per_share) == (970.0, 910.0, 1015.0, 60.0)
    assert (p.entry_type, p.valid_sessions, p.max_hold_days) == (LIMIT, 5, 20)
    assert p.risk_pct == 6.19


def test_pullback_plan_rounds_the_limit_down_to_the_tick():
    assert make_pullback_plan(close=1234.56, atr=30, vs=VolumeSurge()).entry == 1197.5  # 1197.5232 → tick 0.10


def test_plan_for_picks_the_plan_by_setup(tmp_path):
    cfg = parse_config({}, tmp_path)
    surge = plan_for("volume_surge", high=1010, low=990, close=1000, atr=30, cfg=cfg)
    other = plan_for("breakout", high=500, low=480, atr=20, close=495, cfg=cfg)
    assert (surge.entry_type, surge.entry) == (LIMIT, 970.0)
    assert (other.entry_type, other.entry, other.valid_sessions, other.max_hold_days) == (BUY_STOP, 500.5, 2, 20)


def test_position_size_by_risk():
    assert position_size(500.5, 479.5, Account()) == 95  # ₹2,000 risk / ₹21


def test_position_size_capped_by_position_value():
    assert position_size(500.5, 498.5, Account()) == 99  # 25% of ₹2,00,000 / ₹500.5


def test_position_size_zero_when_one_share_is_too_expensive():
    assert position_size(60_000, 58_000, Account()) == 0
