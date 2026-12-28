"""Fixed stop/target computed from the limit price (what the app can show) vs relative to the actual fill."""
import numpy as np
import pandas as pd
from engine import arrays, panel, trend
from engine2 import split

p = panel(); T = trend(p); col = lambda n: p[n].to_numpy()
F = T & (col("vol_ratio50") >= 5) & (col("ret1_pct") >= 5) & (col("close_pos") >= 0.7) & (col("close") > col("high_52w_prior"))

def sim_fixed(mask, pb=3, valid=5, stop_atr=2.0, target_atr=1.5, max_hold=15, cost=0.25):
    a = arrays(); o, h, low, c, atr = a["open"], a["high"], a["low"], a["close"], a["atr14"]
    out = []
    for s, e in a["groups"]:
        free = s
        for k in np.flatnonzero(mask[s:e]):
            i = s + k
            if i < free or not np.isfinite(atr[i]) or atr[i] <= 0: continue
            limit = c[i] * (1 - pb / 100); stop = limit - stop_atr * atr[i]; target = limit + target_atr * atr[i]
            fj = None
            for j in range(i + 1, min(i + 1 + valid, e)):
                if low[j] <= limit * 0.999:
                    fj = j; break
            if fj is None: continue
            if o[fj] <= stop: free = fj + 1; continue  # gapped through the stop: skip
            fill = min(o[fj], limit); risk = fill - stop; ej = None
            for j in range(fj, e):
                if j > fj and o[j] <= stop: ej, ex = j, o[j]; break
                if j > fj and o[j] >= target: ej, ex = j, o[j]; break
                if low[j] <= stop: ej, ex = j, stop; break
                if h[j] >= target and not (j == fj and c[j] < target): ej, ex = j, target; break
                if j - fj + 1 >= max_hold: ej, ex = j, c[j]; break
            if ej is None: free = e; continue
            out.append((a["date"][i], a["symbol"][i], (ex - fill) / risk - fill * cost / 100 / risk, (ex / fill - 1) * 100, ej - fj + 1))
            free = ej + 1
    return pd.DataFrame(out, columns=["date", "symbol", "r", "ret_pct", "held"])

from engine2 import sim
rel = split(sim(F, entry="pullback", pb=3, valid=5, stop_atr=2.0, target_atr=1.5, max_hold=15))
fix = split(sim_fixed(F))
print(pd.DataFrame([{"levels": "relative to fill", **rel}, {"levels": "fixed from limit price", **fix}]).to_string(index=False))
