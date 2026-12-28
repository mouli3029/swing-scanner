"""Volume-surge breakout with different entries and exits. Train 2017-2022, test 2023-2026."""

import itertools

import pandas as pd

from engine import panel, trend
from engine2 import sim, split

p = panel()
T = trend(p)
surge = T & (p["vol_ratio50"] >= 3).to_numpy() & (p["ret1_pct"] >= 3).to_numpy() \
    & (p["close_pos"] >= 0.7).to_numpy() & (p["close"] > p["prior_high"]).to_numpy()
print("signal bars:", int(surge.sum()))

rows = []
variants = [
    dict(entry="next_open"),
    dict(entry="stop", valid=2),
    dict(entry="pullback", valid=5, pb=2),
    dict(entry="pullback", valid=5, pb=4),
]
exits = [
    dict(stop_atr=1.5, target_atr=1.5, max_hold=10),
    dict(stop_atr=2.0, target_atr=1.0, max_hold=10),
    dict(stop_atr=2.0, target_atr=2.0, max_hold=10),
    dict(stop_atr=3.0, target_atr=1.5, max_hold=10),
    dict(stop_atr=3.0, target_atr=None, max_hold=5),
    dict(stop_atr=3.0, target_atr=None, max_hold=10),
    dict(stop_atr=3.0, target_atr=None, max_hold=20),
    dict(stop_atr=2.0, target_atr=None, max_hold=40, trail="ema_trail"),
    dict(stop_atr=3.0, target_atr=1.5, max_hold=10, stop_on_close=True),
]
from engine import arrays  # noqa: E402

arrays()["ema_trail"] = p["ema20"].to_numpy(dtype=float)
for v, x in itertools.product(variants, exits):
    t = sim(surge, **v, **x)
    label = f"{v['entry']}{'' if v['entry'] != 'pullback' else '-' + str(v['pb'])}% | stop {x['stop_atr']}ATR tgt {x['target_atr']} hold {x['max_hold']}{' trailEMA20' if x.get('trail') else ''}{' closeStop' if x.get('stop_on_close') else ''}"
    rows.append({"variant": label, **split(t)})
df = pd.DataFrame(rows)
with pd.option_context("display.width", 250, "display.max_rows", 200):
    print(df[["variant", "tr_n", "tr_win%", "tr_avgR", "tr_avgRet%", "te_n", "te_win%", "te_avgR", "te_avgRet%"]].to_string(index=False))
