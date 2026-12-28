from datetime import datetime

import pandas as pd

from swing_scanner.data import IST, _extract, drop_incomplete_bar, merge_history, normalize


def frame(dates, closes):
    idx = pd.DatetimeIndex(pd.to_datetime(dates), name="date")
    c = pd.Series(closes, index=idx, dtype=float)
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1.0})


def test_merge_appends_new_bars():
    old = frame(["2024-01-01", "2024-01-02"], [10, 11])
    new = frame(["2024-01-02", "2024-01-03"], [11, 12])
    merged, refresh = merge_history(old, new)
    assert not refresh
    assert merged["close"].tolist() == [10, 11, 12]


def test_merge_requests_full_refresh_when_history_was_readjusted():
    old = frame(["2024-01-01", "2024-01-02"], [100, 110])
    new = frame(["2024-01-02", "2024-01-03"], [55, 56])  # 1:2 split adjusted the overlap
    _, refresh = merge_history(old, new)
    assert refresh


def test_drop_incomplete_bar_during_market_hours():
    df = frame(["2024-06-03", "2024-06-04"], [10, 11])
    assert len(drop_incomplete_bar(df, datetime(2024, 6, 4, 12, 0, tzinfo=IST))) == 1
    assert len(drop_incomplete_bar(df, datetime(2024, 6, 4, 17, 0, tzinfo=IST))) == 2
    assert len(drop_incomplete_bar(df, datetime(2024, 6, 5, 9, 0, tzinfo=IST))) == 2


def test_normalize_yahoo_multiindex_frame():
    idx = pd.DatetimeIndex(["2024-01-01 00:00", "2024-01-02 00:00"], tz="Asia/Kolkata")
    cols = pd.MultiIndex.from_product([["ABC.NS"], ["Open", "High", "Low", "Close", "Volume"]])
    raw = pd.DataFrame([[1, 2, 0.5, 1.5, 100], [None, None, None, None, None]], index=idx, columns=cols)
    df = normalize(_extract(raw, "ABC.NS"))
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert df.index.tz is None
    assert len(df) == 1
