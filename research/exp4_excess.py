"""Does a signal pick stocks that beat the average uptrend stock on the same date?

Forward return: buy at next open, sell at the close N sessions later. Benchmark: equal-weight mean of
the same forward return over every trend-filter stock on that date. Excess = signal - benchmark.
"""

import numpy as np
import pandas as pd

from engine import panel, trend

p = panel()
T = trend(p)
col = lambda n: p[n].to_numpy()  # noqa: E731
g = p.groupby("symbol", sort=False)
nxt_open = g["open"].shift(-1)
for n in (5, 10, 20):
    p[f"fwd{n}"] = (g["close"].shift(-n) / nxt_open - 1) * 100
p["trend_ok"] = T
bench = p[p["trend_ok"]].groupby("date")[["fwd5", "fwd10", "fwd20"]].mean()
SPLIT = pd.Timestamp("2023-01-01")


def report(name, m):
    s = p[m & T][["date", "fwd5", "fwd10", "fwd20"]].dropna()
    ex = s.set_index("date")[["fwd5", "fwd10", "fwd20"]] - bench.reindex(s["date"]).to_numpy()
    ex = ex.reset_index()
    row = {"name": name}
    for part, sub in (("tr", ex[ex["date"] < SPLIT]), ("te", ex[ex["date"] >= SPLIT])):
        row[f"{part}_n"] = len(sub)
        for n in (10, 20):
            x = sub[f"fwd{n}"]
            row[f"{part}_ex{n}"] = round(x.mean(), 2)
            row[f"{part}_t{n}"] = round(x.mean() / (x.std() / np.sqrt(len(x))), 1) if len(x) > 30 else None
    return row


rows = []
defs = {
    "surge vol>=3 +3% top30% 20dH": (col("vol_ratio50") >= 3) & (col("ret1_pct") >= 3) & (col("close_pos") >= 0.7) & (col("close") > col("prior_high")),
    "surge vol>=5 +3% top30% 20dH": (col("vol_ratio50") >= 5) & (col("ret1_pct") >= 3) & (col("close_pos") >= 0.7) & (col("close") > col("prior_high")),
    "surge vol>=3 +3% top30% 52wH": (col("vol_ratio50") >= 3) & (col("ret1_pct") >= 3) & (col("close_pos") >= 0.7) & (col("close") > col("high_52w_prior")),
    "volume>=3x (any)": col("vol_ratio50") >= 3,
    "volume>=3x up day": (col("vol_ratio50") >= 3) & (col("ret1_pct") > 0),
    "volume>=3x down day": (col("vol_ratio50") >= 3) & (col("ret1_pct") < 0),
    "up day >=3% (no vol)": col("ret1_pct") >= 3,
    "20d high breakout (no vol)": col("close") > col("prior_high"),
    "52w high (no vol)": col("close") > col("high_52w_prior"),
    "current breakout rule": (col("close") > col("prior_high")) & (col("vol_ratio") >= 1.5) & (col("close_pos") >= 0.75) & ((col("base_range_pct") <= 15) | col("squeeze").astype(bool)),
    "RS rank >= 0.9": col("rs_rank") >= 0.9,
    "RS rank <= 0.3": col("rs_rank") <= 0.3,
    "pocket pivot": (col("close") > col("open")) & (col("ret1_pct") > 0) & (col("volume") > col("max_down_vol10")) & (col("dist_ema20_pct") <= 5),
    "down day <= -3%": col("ret1_pct") <= -3,
    "extended >15% over EMA20": col("dist_ema20_pct") > 15,
    "RSI14 < 40 in uptrend": col("rsi14") < 40,
}
for name, m in defs.items():
    rows.append(report(name, np.asarray(m, dtype=bool)))
with pd.option_context("display.width", 250):
    print(pd.DataFrame(rows).to_string(index=False))
