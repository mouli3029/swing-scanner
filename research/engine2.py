"""Flexible trade simulator for research. Conservative intrabar rules: stop before target on the same bar.

Entry modes (from the signal bar i, orders valid for `valid` bars after it):
  next_open : buy at the open of bar i+1
  stop      : buy-stop at high_i * 1.001; fills at max(open, level)
  pullback  : limit at close_i * (1 - pb/100); fills at min(open, level)
Risk unit (1R) = stop_atr * ATR_i. Stop = fill - 1R. Target = fill + target_atr * ATR_i (None = no target).
stop_on_close: stop checked on the close, exit at the next open (EOD trader); else intraday.
Time exit at the close after max_hold bars held. Costs subtracted in R.
"""

import numpy as np
import pandas as pd

from engine import arrays

SPLIT = pd.Timestamp("2023-01-01")


def sim(mask, entry="next_open", valid=1, pb=0.0, stop_atr=2.0, target_atr=None, stop_on_close=False,
        max_hold=10, cost_pct=0.25, trail=None, one_at_a_time=True):
    a = arrays()
    o, h, low, c, atr = a["open"], a["high"], a["low"], a["close"], a["atr14"]
    trail_arr = a.get(trail) if trail else None
    mask = np.asarray(mask, dtype=bool)
    out = []
    for s, e in a["groups"]:
        idx = np.flatnonzero(mask[s:e])
        free = s
        for k in idx:
            i = s + k
            if i < free or not np.isfinite(atr[i]) or atr[i] <= 0:
                continue
            # entry
            fill_j = None
            if entry == "next_open":
                if i + 1 < e:
                    fill_j, fill = i + 1, o[i + 1]
            else:
                level = h[i] * 1.001 if entry == "stop" else c[i] * (1 - pb / 100)
                for j in range(i + 1, min(i + 1 + valid, e)):
                    if entry == "stop" and h[j] >= level:
                        fill_j, fill = j, max(o[j], level)
                        break
                    if entry == "pullback" and low[j] <= level * 0.999:  # must trade through the limit
                        fill_j, fill = j, min(o[j], level)
                        break
            if fill_j is None:
                continue
            risk = stop_atr * atr[i]
            stop = fill - risk
            target = fill + target_atr * atr[i] if target_atr else None
            exit_j, exit_p = None, None
            pending_close_exit = False
            for j in range(fill_j, e):
                if pending_close_exit:
                    exit_j, exit_p = j, o[j]
                    break
                if j > fill_j:
                    if not stop_on_close and o[j] <= stop:
                        exit_j, exit_p = j, o[j]
                        break
                    if target is not None and o[j] >= target:
                        exit_j, exit_p = j, o[j]
                        break
                if not stop_on_close and low[j] <= stop:
                    exit_j, exit_p = j, stop
                    break
                if target is not None and h[j] >= target:
                    # On a limit-entry fill bar the high may have come before the dip that filled us.
                    # Count it only if the close is at/above target (then the target was crossed after the low).
                    if not (j == fill_j and entry == "pullback" and c[j] < target):
                        exit_j, exit_p = j, target
                        break
                if stop_on_close and c[j] <= stop:
                    pending_close_exit = True
                    continue
                if trail_arr is not None and j > fill_j and c[j] < trail_arr[j]:
                    pending_close_exit = True
                    continue
                if j - fill_j + 1 >= max_hold:
                    exit_j, exit_p = j, c[j]
                    break
            if exit_j is None:  # open at data end: skip, and block the stock
                free = e
                continue
            r = (exit_p - fill) / risk - fill * cost_pct / 100 / risk
            out.append((a["date"][i], a["symbol"][i], r, (exit_p / fill - 1) * 100, exit_j - fill_j + 1))
            if one_at_a_time:
                free = exit_j + 1
    return pd.DataFrame(out, columns=["date", "symbol", "r", "ret_pct", "held"])


def stats(t):
    if len(t) == 0:
        return {"n": 0}
    r = t["r"]
    loss = -r[r < 0].sum()
    return {"n": len(t), "win%": round(100 * (r > 0).mean(), 1), "avgR": round(r.mean(), 3),
            "avgRet%": round(t["ret_pct"].mean(), 2), "PF": round(r[r > 0].sum() / loss, 2) if loss > 0 else None,
            "held": round(t["held"].mean(), 1)}


def split(t):
    d = {}
    for name, part in (("tr", t[t["date"] < SPLIT]), ("te", t[t["date"] >= SPLIT])):
        d |= {f"{name}_{k}": v for k, v in stats(part).items()}
    return d


def by_year(t):
    t = t.assign(year=pd.to_datetime(t["date"]).dt.year)
    return t.groupby("year").agg(n=("r", "size"), win=("r", lambda r: round(100 * (r > 0).mean(), 1)),
                                 avgR=("r", lambda r: round(r.mean(), 3)))
