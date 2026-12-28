"""The list of stocks to scan, cached for a week.

Two sources (config `universe.source`):
- "market_cap": every NSE stock (EQ and BE series) with market cap ≥ `min_market_cap_cr`, from the
  market cap file in NSE's daily report bundle. REITs, InvITs and SME stocks are not included.
- "index": the members of an NSE index list such as nifty500.

Company names and industries come from NSE's Nifty Total Market and Microcap 250 lists when the
stock is in one of them.
"""

from __future__ import annotations

import io
import time
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

from .config import Config
from .data import IST

NSE_INDEX_URL = "https://archives.nseindia.com/content/indices/{file}"
NSE_MCAP_URL = "https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{ddmmyy}.zip"
NAME_LISTS = ("ind_niftytotalmarket_list.csv", "ind_niftymicrocap250_list.csv")
MCAP_SERIES = ("EQ", "BE")
MCAP_LOOKBACK_DAYS = 10
CACHE_MAX_AGE_SECONDS = 7 * 24 * 3600
HTTP_HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
COLUMNS = ["symbol", "company", "industry", "mcap_cr"]


def universe_path(cfg: Config) -> Path:
    u = cfg.universe
    name = f"mcap{u.min_market_cap_cr:g}cr" if u.source == "market_cap" else u.index
    return cfg.data_dir / f"universe_{name}.csv"


def parse_nse_list(text: str) -> pd.DataFrame:
    raw = pd.read_csv(io.StringIO(text))
    raw.columns = [c.strip() for c in raw.columns]
    df = raw.rename(columns={"Symbol": "symbol", "Company Name": "company", "Industry": "industry"})
    if "symbol" not in df.columns:
        raise ValueError("NSE list has no 'Symbol' column; the file format may have changed")
    if "Series" in df.columns:
        df = df[df["Series"].str.strip() == "EQ"]
    df["symbol"] = df["symbol"].str.strip()
    return df[["symbol", "company", "industry"]].drop_duplicates("symbol").reset_index(drop=True)


def parse_mcap_file(content: bytes) -> pd.DataFrame:
    """NSE daily report zip to columns symbol, company, mcap_cr (EQ and BE series only)."""
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        name = next((n for n in zf.namelist() if n.lower().startswith("mcap") and n.lower().endswith(".csv")), None)
        if name is None:
            raise ValueError("NSE report bundle has no mcap file; the format may have changed")
        raw = pd.read_csv(zf.open(name))
    raw.columns = [c.strip() for c in raw.columns]
    for col in ("Symbol", "Series", "Security Name"):
        raw[col] = raw[col].astype(str).str.strip()
    raw = raw[raw["Series"].isin(MCAP_SERIES)]
    return pd.DataFrame(
        {
            "symbol": raw["Symbol"],
            "company": raw["Security Name"],
            "mcap_cr": pd.to_numeric(raw["Market Cap(Rs.)"], errors="coerce") / 1e7,
        }
    ).drop_duplicates("symbol")


def build_mcap_universe(mcap: pd.DataFrame, names: pd.DataFrame, min_market_cap_cr: float) -> pd.DataFrame:
    """Stocks at or above the market cap floor, largest first, with names from the index lists."""
    df = mcap[mcap["mcap_cr"] >= min_market_cap_cr]
    df = df.merge(names, on="symbol", how="left", suffixes=("_nse", ""))
    df["company"] = df["company"].fillna(df["company_nse"])
    df["industry"] = df["industry"].fillna("")
    df["mcap_cr"] = df["mcap_cr"].round(0)
    return df[COLUMNS].sort_values("mcap_cr", ascending=False).reset_index(drop=True)


def _get(url: str) -> requests.Response:
    resp = requests.get(url, headers=HTTP_HEADERS, timeout=30)
    resp.raise_for_status()
    return resp


def fetch_latest_mcap(today: date) -> pd.DataFrame:
    """Market caps from the most recent NSE daily report within the last MCAP_LOOKBACK_DAYS days."""
    for back in range(MCAP_LOOKBACK_DAYS):
        day = today - timedelta(days=back)
        if day.weekday() >= 5:
            continue
        try:
            resp = requests.get(NSE_MCAP_URL.format(ddmmyy=day.strftime("%d%m%y")), headers=HTTP_HEADERS, timeout=30)
        except requests.RequestException:
            continue
        if resp.status_code == 200 and resp.content.startswith(b"PK"):
            return parse_mcap_file(resp.content)
    raise ValueError(f"No NSE market cap file found in the last {MCAP_LOOKBACK_DAYS} days")


def fetch_names() -> pd.DataFrame:
    """Company and industry from the broad index lists. Missing lists are skipped."""
    frames = []
    for file in NAME_LISTS:
        try:
            frames.append(parse_nse_list(_get(NSE_INDEX_URL.format(file=file)).text))
        except (requests.RequestException, ValueError):
            continue
    if not frames:
        return pd.DataFrame(columns=["symbol", "company", "industry"])
    return pd.concat(frames).drop_duplicates("symbol")


def fetch_universe(cfg: Config, today: date) -> pd.DataFrame:
    u = cfg.universe
    if u.source == "market_cap":
        return build_mcap_universe(fetch_latest_mcap(today), fetch_names(), u.min_market_cap_cr)
    df = parse_nse_list(_get(NSE_INDEX_URL.format(file=f"ind_{u.index}list.csv")).text)
    df["mcap_cr"] = float("nan")
    return df[COLUMNS]


def load_universe(cfg: Config, refresh: bool = False) -> pd.DataFrame:
    """Return columns symbol, company, industry, mcap_cr. Falls back to the cached list if NSE is unreachable."""
    path = universe_path(cfg)
    fresh = path.exists() and time.time() - path.stat().st_mtime < CACHE_MAX_AGE_SECONDS
    if fresh and not refresh:
        return pd.read_csv(path, keep_default_na=False, na_values=[""])
    try:
        df = fetch_universe(cfg, datetime.now(IST).date())
    except (requests.RequestException, ValueError):
        if path.exists():
            return pd.read_csv(path, keep_default_na=False, na_values=[""])
        raise
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df
