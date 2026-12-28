"""Robustness of the chosen formula."""

import itertools

import numpy as np
import pandas as pd

from engine import panel, trend
from engine2 import by_year, sim, split
from paths import NIFTY500

p = panel()
T = trend(p)
col = lambda n: p[n].to_numpy()  # noqa: E731
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 200)
COLS = ["name", "tr_n", "tr_win%", "tr_avgR", "tr_avgRet%", "te_n", "te_win%", "te_avgR", "te_avgRet%"]
EXIT = dict(entry="pullback", pb=3, valid=5, stop_atr=2.0, target_atr=1.5, max_hold=15)


def surge(vm=5, g=5, cp=0.7, level="high_52w_prior"):
    return T & (col("vol_ratio50") >= vm) & (col("ret1_pct") >= g) & (col("close_pos") >= cp) & (col("close") > col(level))


F = surge()
t = sim(F, **EXIT)
print("CHOSEN by year:")
print(by_year(t).T.to_string())
t["month"] = pd.to_datetime(t["date"]).dt.to_period("M")
print("\ntrades per month: median", t.groupby("month").size().median(), " max", t.groupby("month").size().max())
print("avg return per trade %:", round(t["ret_pct"].mean(), 2), " median holding sessions:", t["held"].median())

rows = []
for cost in (0.25, 0.5, 0.75):
    rows.append({"name": f"cost {cost}%", **split(sim(F, **{**EXIT, 'cost_pct': cost}))})
print("\nCOST sensitivity:")
print(pd.DataFrame(rows)[COLS].to_string(index=False))

rows = []
for vm, g, pb, sa, ta in itertools.product((4, 5, 6), (4, 5, 6), (2, 3, 4), (1.75, 2.0, 2.25), (1.25, 1.5, 1.75)):
    x = {**EXIT, "pb": pb, "stop_atr": sa, "target_atr": ta}
    rows.append({"name": f"vol{vm} g{g} pb{pb} s{sa} t{ta}", **split(sim(surge(vm, g), **x))})
nb = pd.DataFrame(rows)
print("\nNEIGHBOURHOOD (243 combos around the choice):")
for part in ("tr", "te"):
    print(f"  {part}: win% min {nb[f'{part}_win%'].min()} median {nb[f'{part}_win%'].median()} max {nb[f'{part}_win%'].max()} | "
          f"avgR min {nb[f'{part}_avgR'].min()} median {nb[f'{part}_avgR'].median()} | share avgR>0: {(nb[f'{part}_avgR'] > 0).mean():.0%} | share win>=60: {(nb[f'{part}_win%'] >= 60).mean():.0%}")

print("\nOLD SETUPS with the NEW exits:")
brk = T & (col("close") > col("prior_high")) & (col("vol_ratio") >= 1.5) & (col("close_pos") >= 0.75) & ((col("base_range_pct") <= 15) | col("squeeze").astype(bool))
rows = [{"name": "old breakout rule", **split(sim(brk, **EXIT))}]
print(pd.DataFrame(rows)[COLS].to_string(index=False))

nifty500 = set(pd.read_csv(NIFTY500)["symbol"])
t["n500"] = t["symbol"].isin(nifty500)
print("\nBY UNIVERSE (all years):")
print(t.groupby("n500").agg(n=("r", "size"), win=("r", lambda r: round(100 * (r > 0).mean(), 1)), avgR=("r", lambda r: round(r.mean(), 3))).to_string())
