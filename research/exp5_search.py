"""Two-stage search, selection on TRAIN (2017-2022) only. Test (2023-2026) shown but never used to choose.

Stage 1: entry/exit grid on the base volume-surge signal.
Stage 2: signal filters (volume multiple, gain, breakout type, RS floor, market filter) with stage-1 exits.
Rule: among rows with train win% >= 60 and train n >= 300, pick the highest train avgR.
"""

import itertools

import numpy as np
import pandas as pd

from engine import panel, trend
from engine2 import sim, split
from paths import OUT

p = panel()
T = trend(p)
col = lambda n: p[n].to_numpy()  # noqa: E731
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 100)
COLS = ["name", "tr_n", "tr_win%", "tr_avgR", "tr_PF", "te_n", "te_win%", "te_avgR", "te_PF", "te_held"]


def pick(df):
    ok = df[(df["tr_win%"] >= 60) & (df["tr_n"] >= 300)]
    return ok.sort_values("tr_avgR", ascending=False)


base = T & (col("vol_ratio50") >= 3) & (col("ret1_pct") >= 3) & (col("close_pos") >= 0.7) & (col("close") > col("prior_high"))

rows = []
for pb, valid, stop_atr, tgt, hold in itertools.product((2, 3, 4, 5), (3, 5), (2.0, 2.5, 3.0), (1.0, 1.5, 2.0), (10, 15)):
    x = dict(entry="pullback", pb=pb, valid=valid, stop_atr=stop_atr, target_atr=tgt, max_hold=hold)
    rows.append({"name": f"pb{pb} v{valid} stop{stop_atr} tgt{tgt} hold{hold}", **x, **split(sim(base, **x))})
s1 = pd.DataFrame(rows)
print("STAGE 1 (exits) top 10 by train avgR with train win>=60%:")
print(pick(s1)[COLS].head(10).to_string(index=False))
best = pick(s1).iloc[0]
EXIT = {k: best[k] for k in ("entry", "pb", "valid", "stop_atr", "target_atr", "max_hold")}
EXIT = {k: (int(v) if k in ("pb", "valid", "max_hold") else (float(v) if k != "entry" else v)) for k, v in EXIT.items()}
print("chosen exits:", EXIT)

rows = []
for vm, g, brk, rs, mkt in itertools.product((2, 3, 5), (2, 3, 5), ("20d", "52w"), (0.0, 0.7, 0.8, 0.9), (False, True)):
    level = col("prior_high") if brk == "20d" else col("high_52w_prior")
    m = T & (col("vol_ratio50") >= vm) & (col("ret1_pct") >= g) & (col("close_pos") >= 0.7) & (col("close") > level)
    if rs:
        m &= col("rs_rank") >= rs
    if mkt:
        m &= col("market_uptrend").astype(bool)
    rows.append({"name": f"vol>={vm} gain>={g} {brk} rs>={rs} mkt={'on' if mkt else 'off'}", **split(sim(m, **EXIT))})
s2 = pd.DataFrame(rows)
print("\nSTAGE 2 (signal) top 15 by train avgR with train win>=60%, n>=300:")
print(pick(s2)[COLS].head(15).to_string(index=False))

print("\nCONTROLS with the chosen exits (no volume condition):")
rows = []
for rs in (0.0, 0.8, 0.9):
    m = T & (col("rs_rank") >= rs) if rs else T
    rows.append({"name": f"uptrend day, rs>={rs}", **split(sim(m, **EXIT))})
    m2 = m & (col("close") > col("prior_high"))
    rows.append({"name": f"20d-high breakout, rs>={rs}", **split(sim(m2, **EXIT))})
print(pd.DataFrame(rows)[COLS].to_string(index=False))
s1.to_csv(OUT / "stage1.csv", index=False)
s2.to_csv(OUT / "stage2.csv", index=False)
