import io
import zipfile

import pandas as pd

from swing_scanner.bhavcopy import fill_recent_sessions, parse_bhavcopy
from swing_scanner.data import load_prices, save_prices

HEADER = "TradDt,SctySrs,TckrSymb,OpnPric,HghPric,LwPric,ClsPric,TtlTradgVol\n"


def zipped(csv: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("bhav.csv", csv)
    return buf.getvalue()


def test_parse_bhavcopy_keeps_equity_series():
    csv = HEADER + "2026-12-11,EQ,RELIANCE,1274,1291,1269,1284.7,13572546\n2026-12-11,GB,SGBJUN28,1,1,1,1,1\n"
    df = parse_bhavcopy(zipped(csv))
    assert df.index.tolist() == ["RELIANCE"]
    assert df.loc["RELIANCE", "close"] == 1284.7


def test_fill_recent_sessions_appends_missing_day_from_cached_bhavcopy(cfg):
    idx = pd.DatetimeIndex(pd.to_datetime(["2026-12-09", "2026-12-10"]), name="date").astype("datetime64[ms]")
    stored = pd.DataFrame({"open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 10.0}, index=idx)
    save_prices(cfg, "RELIANCE", stored)
    save_prices(cfg, "NOTINCOPY", stored)

    copy = pd.DataFrame(
        {"open": [1274.0], "high": [1291.0], "low": [1269.0], "close": [1284.7], "volume": [13572546.0]},
        index=pd.Index(["RELIANCE"], name="symbol"),
    )
    (cfg.data_dir / "bhavcopy").mkdir(parents=True)
    copy.to_parquet(cfg.data_dir / "bhavcopy" / "2026-12-11.parquet")
    calendar = pd.DatetimeIndex(pd.to_datetime(["2026-12-09", "2026-12-10", "2026-12-11"]))

    filled = fill_recent_sessions(cfg, ["RELIANCE", "NOTINCOPY"], calendar)

    assert filled == ["RELIANCE"]
    df = load_prices(cfg, "RELIANCE")
    assert df.index[-1] == pd.Timestamp("2026-12-11")
    assert df["close"].iloc[-1] == 1284.7
    assert len(load_prices(cfg, "NOTINCOPY")) == 2


def test_fill_recent_sessions_does_nothing_when_up_to_date(cfg):
    idx = pd.DatetimeIndex(pd.to_datetime(["2026-12-11"]), name="date")
    save_prices(cfg, "AAA", pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}, index=idx))
    assert fill_recent_sessions(cfg, ["AAA"], pd.DatetimeIndex(pd.to_datetime(["2026-12-11"]))) == []
