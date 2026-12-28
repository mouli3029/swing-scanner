"""Research engine: run a signal mask through the package's own plan + trade simulation, split by period."""

from dataclasses import replace

import numpy as np
import pandas as pd

from swing_scanner.backtest import CLOSED, simulate_trade
from swing_scanner.config import Plan
from swing_scanner.plan import make_plan
from paths import PANEL

SPLIT = pd.Timestamp("2023-01-01")
_panel = None


def panel() -> pd.DataFrame:
    global _panel
    if _panel is None:
        p = pd.read_parquet(PANEL)
        p = p.sort_values(["symbol", "date"]).reset_index(drop=True)
        _panel = p
    return _panel


def _groups(p):
    sym = p["symbol"].to_numpy()
    starts = np.flatnonzero(np.r_[True, sym[1:] != sym[:-1]])
    ends = np.r_[starts[1:], len(sym)]
    return list(zip(starts, ends))


_cache = {}


def arrays():
    if not _cache:
        p = panel()
        _cache["groups"] = _groups(p)
        for c in ("open", "high", "low", "close", "atr14"):
            _cache[c] = p[c].to_numpy(dtype=float)
        _cache["date"] = p["date"].to_numpy()
        _cache["symbol"] = p["symbol"].to_numpy()
    return _cache


def run(mask, target_r=2.0, max_stop_atr=1.5, max_hold=20, valid=2, cost_pct=0.25, entry_buffer=0.1, stop_buffer=0.1):
    a = arrays()
    plan_cfg = replace(Plan(), target_r=target_r, max_stop_atr=max_stop_atr, valid_sessions=valid,
                       entry_buffer_pct=entry_buffer, stop_buffer_pct=stop_buffer)
    o, h, low, c, atr = a["open"], a["high"], a["low"], a["close"], a["atr14"]
    mask = np.asarray(mask, dtype=bool)
    rows = []
    for s, e in a["groups"]:
        idx = np.flatnonzero(mask[s:e])
        if len(idx) == 0:
            continue
        free = 0
        for k in idx:
            if k < free:
                continue
            i = s + k
            plan = make_plan(h[i], low[i], atr[i], plan_cfg)
            if plan is None:
                continue
            out = simulate_trade(o[i + 1:e], h[i + 1:e], low[i + 1:e], c[i + 1:e],
                                 plan.entry, plan.stop, plan.target, valid, max_hold)
            if out.status in ("target", "stop", "time", "open"):
                exit_off = out.exit_offset if out.exit_offset is not None else (e - i)
                free = k + 1 + exit_off + 1
            if out.status in CLOSED:
                r = out.r - out.fill * cost_pct / 100 / (out.fill - plan.stop)
                rows.append((a["date"][i], a["symbol"][i], out.status, r, out.exit_offset - out.fill_offset + 1))
    return pd.DataFrame(rows, columns=["date", "symbol", "status", "r", "held"])


def stats(t: pd.DataFrame) -> dict:
    if t.empty:
        return {"n": 0}
    r = t["r"]
    losses = -r[r < 0].sum()
    return {
        "n": len(t),
        "win%": round(100 * (r > 0).mean(), 1),
        "avgR": round(r.mean(), 3),
        "PF": round(r[r > 0].sum() / losses, 2) if losses > 0 else None,
        "held": round(t["held"].mean(), 1),
    }


def split_stats(t: pd.DataFrame) -> dict:
    train = t[t["date"] < SPLIT]
    test = t[t["date"] >= SPLIT]
    out = {}
    for name, part in (("tr", train), ("te", test)):
        for k, v in stats(part).items():
            out[f"{name}_{k}"] = v
    return out


def trend(p, min_tv=10):
    return ((p["close"] > p["sma200"]) & (p["ema50"] > p["sma200"]) & (p["close"] >= 50)
            & (p["traded_value_cr"] >= min_tv)).to_numpy()
