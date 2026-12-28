"""One change at a time against the chosen formula. Same exits on every row unless the row says otherwise."""

import numpy as np
import pandas as pd

from engine import panel, trend
from engine2 import sim, split

p = panel()
T = trend(p)
col = lambda n: p[n].to_numpy()  # noqa: E731
pd.set_option("display.width", 250)
EXIT = dict(entry="pullback", pb=3, valid=5, stop_atr=2.0, target_atr=1.5, max_hold=15)
SURGE = T & (col("vol_ratio50") >= 5) & (col("ret1_pct") >= 5) & (col("close_pos") >= 0.7) & (col("close") > col("high_52w_prior"))
old_breakout = T & (col("close") > col("prior_high")) & (col("vol_ratio") >= 1.5) & (col("close_pos") >= 0.75) \
    & ((col("base_range_pct") <= 15) | col("squeeze").astype(bool))
pocket = T & (col("close") > col("open")) & (col("ret1_pct") > 0) & (col("volume") > col("max_down_vol10")) \
    & (col("dist_ema20_pct") <= 5)

rows = [
    ("Chosen formula", SURGE, EXIT),
    ("Signal: any uptrend day (no volume or price condition)", T, EXIT),
    ("Signal: 20-day-high breakout, no volume condition", T & (col("close") > col("prior_high")), EXIT),
    ("Signal: volume >= 5x only", T & (col("vol_ratio50") >= 5), EXIT),
    ("Signal: old breakout rule", old_breakout, EXIT),
    ("Signal: pocket pivot", pocket, EXIT),
    ("Signal + Nifty above 50 DMA", SURGE & col("market_uptrend").astype(bool), EXIT),
    ("Signal + RS rank >= 0.8", SURGE & (col("rs_rank") >= 0.8), EXIT),
    ("Entry: buy-stop above signal high (2 sessions)", SURGE, {**EXIT, "entry": "stop", "valid": 2}),
    ("Entry: next open", SURGE, {**EXIT, "entry": "next_open"}),
    ("Target 4 ATR (= 2R)", SURGE, {**EXIT, "target_atr": 4.0}),
    ("Target 2 ATR (= 1R)", SURGE, {**EXIT, "target_atr": 2.0}),
    ("Target 1 ATR (= 0.5R)", SURGE, {**EXIT, "target_atr": 1.0}),
]
out = pd.DataFrame([{"change": name, **split(sim(np.asarray(m, dtype=bool), **x))} for name, m, x in rows])
cols = ["change", "tr_n", "tr_win%", "tr_avgR", "te_n", "te_win%", "te_avgR"]
print(out[cols].to_string(index=False))
