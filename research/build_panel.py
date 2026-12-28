"""Build one feature panel for all stocks (cached) for fast research. Not part of the package."""

import time

import numpy as np
import pandas as pd

from swing_scanner.config import load_config
from swing_scanner.data import load_all
from swing_scanner.features import build_features
from swing_scanner.universe import load_universe
from paths import PANEL, CONFIG

t0 = time.time()
cfg = load_config(CONFIG)
universe = load_universe(cfg)
prices, index_prices = load_all(cfg, universe["symbol"].tolist())
features = build_features(prices, index_prices, cfg)
print(f"features built for {len(features)} stocks in {time.time() - t0:.0f}s")

frames = []
for sym, f in features.items():
    g = f.copy()
    c, v, o = g["close"], g["volume"], g["open"]
    prev_c = c.shift(1)
    g["vol_avg50"] = v.rolling(50, min_periods=50).mean().shift(1)
    g["vol_ratio50"] = v / g["vol_avg50"]
    g["ret1_pct"] = (c / prev_c - 1) * 100
    down_vol = v.where(c < prev_c, 0.0)
    g["max_down_vol10"] = down_vol.rolling(10, min_periods=10).max().shift(1)
    g["high_55_prior"] = g["high"].rolling(55, min_periods=55).max().shift(1)
    g["high_10_prior"] = g["high"].rolling(10, min_periods=10).max().shift(1)
    g["ema10"] = c.ewm(span=10, adjust=False, min_periods=10).mean()
    g["dist_ema20_pct"] = (c / g["ema20"] - 1) * 100
    g["dist_ema50_pct"] = (c / g["ema50"] - 1) * 100
    g["ret20_pct"] = (c / c.shift(20) - 1) * 100
    g["ret60_pct"] = (c / c.shift(60) - 1) * 100
    g["symbol"] = sym
    frames.append(g.reset_index())
panel = pd.concat(frames, ignore_index=True)
for col in panel.columns:
    if panel[col].dtype == np.float64:
        panel[col] = panel[col].astype(np.float32)
panel.to_parquet(PANEL)
print(panel.shape, f"{panel.memory_usage().sum() / 1e9:.2f} GB", f"total {time.time() - t0:.0f}s")
