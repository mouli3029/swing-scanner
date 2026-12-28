"""NSE's official end-of-day file (bhavcopy), used to fill recent sessions Yahoo has not published yet.

Yahoo often lags a day for NSE stocks: the latest row has volume but no prices. The bhavcopy is
published by NSE after the close (usually by 18:00 IST). Its prices are not adjusted, which matches
Yahoo's adjusted prices for recent days unless a split or dividend happened. When that happens, the
next Yahoo update detects the mismatch and re-downloads the stock's full history.
"""

from __future__ import annotations

import io
import zipfile
from datetime import date

import pandas as pd
import requests

from .config import Config
from .data import load_prices, save_prices
from .universe import HTTP_HEADERS

BHAVCOPY_URL = "https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{day}_F_0000.csv.zip"
SERIES = ("EQ", "BE")
MAX_FILL_SESSIONS = 10
_COLUMN_MAP = {
    "TckrSymb": "symbol", "OpnPric": "open", "HghPric": "high", "LwPric": "low",
    "ClsPric": "close", "TtlTradgVol": "volume",
}  # fmt: skip


def parse_bhavcopy(content: bytes) -> pd.DataFrame:
    """Zip file bytes to a frame indexed by symbol with open, high, low, close, volume."""
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        raw = pd.read_csv(zf.open(zf.namelist()[0]))
    raw = raw[raw["SctySrs"].isin(SERIES)]
    df = raw[list(_COLUMN_MAP)].rename(columns=_COLUMN_MAP)
    df["symbol"] = df["symbol"].str.strip()
    df = df.drop_duplicates("symbol").set_index("symbol")
    return df.astype(float)


def fetch_bhavcopy(cfg: Config, day: date) -> pd.DataFrame | None:
    """The bhavcopy for one session, cached on disk. None if NSE has not published it."""
    cache = cfg.data_dir / "bhavcopy" / f"{day.isoformat()}.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    try:
        resp = requests.get(BHAVCOPY_URL.format(day=day.strftime("%Y%m%d")), headers=HTTP_HEADERS, timeout=30)
    except requests.RequestException:
        return None
    if resp.status_code != 200 or not resp.content.startswith(b"PK"):
        return None
    df = parse_bhavcopy(resp.content)
    cache.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache)
    return df


def append_sessions(prices: pd.DataFrame, rows: dict[pd.Timestamp, pd.Series]) -> pd.DataFrame:
    new = pd.DataFrame.from_dict(rows, orient="index")[prices.columns]
    new.index.name = prices.index.name
    new.index = new.index.astype(prices.index.dtype)
    merged = pd.concat([prices, new])
    return merged[~merged.index.duplicated(keep="first")].sort_index()


def fill_recent_sessions(cfg: Config, symbols: list[str], calendar: pd.DatetimeIndex) -> list[str]:
    """Append missing recent sessions (up to MAX_FILL_SESSIONS) from bhavcopies. Returns filled symbols."""
    recent = calendar[-MAX_FILL_SESSIONS:]
    stored = {s: df for s in symbols if (df := load_prices(cfg, s)) is not None and not df.empty}
    missing = {s: [d for d in recent if d > df.index[-1]] for s, df in stored.items()}
    missing = {s: days for s, days in missing.items() if days}
    if not missing:
        return []

    needed_days = sorted({d for days in missing.values() for d in days})
    copies = {d: fetch_bhavcopy(cfg, d.date()) for d in needed_days}

    filled = []
    for symbol, days in missing.items():
        rows = {d: copies[d].loc[symbol] for d in days if copies[d] is not None and symbol in copies[d].index}
        if rows:
            save_prices(cfg, symbol, append_sessions(stored[symbol], rows))
            filled.append(symbol)
    return filled
