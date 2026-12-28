from conftest import bars

from swing_scanner.patterns import bullish_engulfing, hammer, inside_bar, morning_star, nr7


def test_bullish_engulfing_detects_green_body_covering_red_body():
    df = bars([(105, 106, 99, 100), (99, 107, 98.5, 106)])
    assert bullish_engulfing(df).iloc[-1]


def test_bullish_engulfing_rejects_partial_cover():
    df = bars([(105, 106, 99, 100), (101, 105, 100.5, 104)])
    assert not bullish_engulfing(df).iloc[-1]


def test_bullish_engulfing_needs_red_previous_candle():
    df = bars([(100, 106, 99, 105), (99, 107, 98.5, 106)])
    assert not bullish_engulfing(df).iloc[-1]


def test_hammer_detects_long_lower_shadow():
    assert hammer(bars([(100, 101, 94, 100.8)])).iloc[-1]


def test_hammer_rejects_shooting_star():
    assert not hammer(bars([(100, 107, 99.8, 100.5)])).iloc[-1]


def test_morning_star_detects_three_candle_reversal():
    df = bars([(110, 111, 99, 100), (99.5, 100.5, 98.5, 99.8), (100, 106.5, 99.8, 106)])
    assert morning_star(df).iloc[-1]


def test_morning_star_needs_close_above_first_body_midpoint():
    df = bars([(110, 111, 99, 100), (99.5, 100.5, 98.5, 99.8), (100, 104.5, 99.8, 104)])
    assert not morning_star(df).iloc[-1]


def test_inside_bar():
    df = bars([(100, 110, 90, 105), (104, 108, 95, 100), (100, 111, 95, 100)])
    assert inside_bar(df).tolist() == [False, True, False]


def test_nr7_is_true_only_for_narrowest_range_of_seven():
    rows = [(100, 100 + r, 100 - r, 100) for r in (5, 4, 6, 5, 3, 4, 1)]
    assert nr7(bars(rows)).iloc[-1]
    rows[-1] = (100, 104, 96, 100)
    assert not nr7(bars(rows)).iloc[-1]
