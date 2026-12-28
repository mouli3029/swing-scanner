"""Final statistics for FORMULA.md, from the package's own backtest (not the research engine)."""

from dataclasses import replace

import numpy as np
import pandas as pd

from swing_scanner.backtest import CLOSED, run_backtest
from swing_scanner.config import load_config
from swing_scanner.data import load_all
from swing_scanner.features import build_features
from swing_scanner.universe import load_universe
from paths import CONFIG, NIFTY500

cfg = load_config(CONFIG)
u = load_universe(cfg)
prices, idx = load_all(cfg, u["symbol"].tolist())
feats = build_features(prices, idx, cfg)


def stats(c):
    r = c["r"]
    loss = -r[r < 0].sum()
    eq = np.concatenate([[0], r.cumsum().to_numpy()])
    dd = (np.maximum.accumulate(eq) - eq).max()
    return dict(trades=len(c), win=round(100 * (r > 0).mean(), 1), avgR=round(r.mean(), 3),
                PF=round(r[r > 0].sum() / loss, 2), maxDD_R=round(dd, 1))


t = run_backtest(feats, cfg)
t["signal_date"] = pd.to_datetime(t["signal_date"])
c = t[t.status.isin(CLOSED)].sort_values("exit_date").copy()
c["ret_pct"] = (c["exit"] / c["fill"] - 1) * 100
print("ALL", stats(c), "avg ret% before costs", round(c.ret_pct.mean(), 2), "median hold", c.bars_held.median(),
      "avg hold", round(c.bars_held.mean(), 1), "avg risk%", round((100 * (c.fill - c.stop) / c.fill).mean(), 2))
print("status counts", t.status.value_counts().to_dict())
print("TRAIN", stats(c[c.signal_date < "2023-01-01"]))
print("TEST ", stats(c[c.signal_date >= "2023-01-01"]))
c["year"] = c.signal_date.dt.year
print(c.groupby("year").apply(lambda g: pd.Series(stats(g)), include_groups=False).to_string())
print("market up", stats(c[c.market_uptrend]))
print("market down", stats(c[~c.market_uptrend]))
n500 = set(pd.read_csv(NIFTY500).symbol)
print("nifty500", stats(c[c.symbol.isin(n500)]))
print("others", stats(c[~c.symbol.isin(n500)]))
print("exit reasons %", (c.status.value_counts(normalize=True) * 100).round(1).to_dict())
print("avg R by exit", c.groupby("status").r.mean().round(2).to_dict())
days = pd.Series(idx.index)
days = days[days >= t.signal_date.min()]
per_day = t.groupby("signal_date").size().reindex(days, fill_value=0)
print("signals/yr", round(len(t) / (len(days) / 250)), " % days with a signal", round((per_day > 0).mean() * 100, 1),
      " max/day", per_day.max())
open_counts = pd.Series(0, index=pd.DatetimeIndex(days))
for row in c.itertuples():
    open_counts[(open_counts.index >= row.fill_date) & (open_counts.index <= row.exit_date)] += 1
print("concurrent positions: median", open_counts.median(), " 95th pct", open_counts.quantile(0.95), " max", open_counts.max())
for cost in (0.5, 0.75):
    tc = run_backtest(feats, replace(cfg, backtest=replace(cfg.backtest, round_trip_cost_pct=cost)))
    print(f"cost {cost}%", stats(tc[tc.status.isin(CLOSED)].sort_values("exit_date")))
longest = cur = 0
for win in (c.r > 0).to_numpy():
    cur = 0 if win else cur + 1
    longest = max(longest, cur)
print("longest losing streak", longest)
