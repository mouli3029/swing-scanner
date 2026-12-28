"""Is the volume surge the edge, or is it the dip-buy entry? Controls, variants and neighbourhood."""

import numpy as np
import pandas as pd

from engine import arrays, panel, trend
from engine2 import sim, split

p = panel()
T = trend(p)
col = lambda name: p[name].to_numpy()  # noqa: E731
EXIT = dict(entry="pullback", valid=5, pb=4, stop_atr=3.0, target_atr=1.5, max_hold=10, stop_on_close=True)


def show(rows, cols=("tr_n", "tr_win%", "tr_avgR", "te_n", "te_win%", "te_avgR")):
    df = pd.DataFrame(rows)
    with pd.option_context("display.width", 250, "display.max_rows", 300):
        print(df[["name", *cols]].to_string(index=False))
    print()


surge = T & (col("vol_ratio50") >= 3) & (col("ret1_pct") >= 3) & (col("close_pos") >= 0.7) & (col("close") > col("prior_high"))
rng = np.random.default_rng(7)
rows = []
for name, m in [
    ("SURGE (vol>=3x, +3%, top 30%, 20d high)", surge),
    ("control: any uptrend day", T),
    ("control: random 3% of uptrend days", T & (rng.random(len(T)) < 0.03)),
    ("control: up day >=3% no volume cond", T & (col("ret1_pct") >= 3) & (col("close_pos") >= 0.7)),
    ("control: 20d-high breakout no volume cond", T & (col("close") > col("prior_high"))),
    ("control: volume>=3x any direction", T & (col("vol_ratio50") >= 3)),
    ("control: down day <= -3%", T & (col("ret1_pct") <= -3)),
]:
    rows.append({"name": name, **split(sim(m, **EXIT))})
show(rows)

# Variants of the surge definition (train decides; test shown for information)
rows = []
for vm in (2, 3, 5):
    for g in (2, 3, 5):
        for cp in (0.5, 0.7):
            m = T & (col("vol_ratio50") >= vm) & (col("ret1_pct") >= g) & (col("close_pos") >= cp) & (col("close") > col("prior_high"))
            rows.append({"name": f"vol>={vm} gain>={g} close_pos>={cp}", **split(sim(m, **EXIT))})
for extra_name, extra in [
    ("+RS rank>=0.7", col("rs_rank") >= 0.7),
    ("+market uptrend", col("market_uptrend").astype(bool)),
    ("+52w high", col("close") > col("high_52w_prior")),
    ("+not extended (<=10% over EMA20)", col("dist_ema20_pct") <= 10),
    ("+extended (>10% over EMA20)", col("dist_ema20_pct") > 10),
]:
    rows.append({"name": "SURGE " + extra_name, **split(sim(surge & extra, **EXIT))})
pocket = T & (col("close") > col("open")) & (col("ret1_pct") > 0) & (col("volume") > col("max_down_vol10")) \
    & (col("close") > col("ema50")) & (col("dist_ema20_pct") <= 5)
rows.append({"name": "pocket pivot (up vol > max down vol 10d, near EMA20)", **split(sim(pocket, **EXIT))})
show(rows)
