"""Persistent scan plans and outcomes. Price histories are temporary during scans."""
from __future__ import annotations

import json
import math
import os
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from .backtest import simulate_trade
from .config import Config
from .data import IST, download, drop_incomplete_bar, yahoo_ticker
from .pipeline import update_all
from .scan import ScanResult, load_scan, run_scan, signal_dates


class PostgresConnection:
    """Keep the ledger's parameterized SQL portable across both drivers."""

    def __init__(self, url: str):
        import psycopg
        self.connection = psycopg.connect(url, connect_timeout=15)

    def execute(self, sql, params=()):
        return self.connection.execute(sql.replace("?", "%s"), params)

    def executemany(self, sql, params):
        with self.connection.cursor() as cursor:
            cursor.executemany(sql.replace("?", "%s"), params)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc_type:
            self.connection.rollback()
        else:
            self.connection.commit()

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def connect(cfg: Config):
    url = os.getenv("DATABASE_URL", "")
    if url:
        if not url.startswith(("postgresql://", "postgres://")):
            raise ValueError("DATABASE_URL must be a PostgreSQL connection URL")
        db = PostgresConnection(url)
    else:
        cfg.data_dir.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(cfg.data_dir / "desk.sqlite3", timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS scans (day TEXT PRIMARY KEY, meta TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS plans (day TEXT NOT NULL, symbol TEXT NOT NULL, "
               "plan TEXT NOT NULL, outcome TEXT, PRIMARY KEY(day, symbol))")
    db.execute("CREATE TABLE IF NOT EXISTS closed_results (day TEXT NOT NULL, symbol TEXT NOT NULL, "
               "exit_month TEXT NOT NULL, net_return_pct DOUBLE PRECISION NOT NULL, "
               "net_r DOUBLE PRECISION NOT NULL, PRIMARY KEY(day, symbol))")
    db.commit()
    # Import existing saved plans once when moving from CSV storage. Leave the
    # original files untouched so the migration is recoverable.
    if not db.execute("SELECT 1 FROM scans LIMIT 1").fetchone():
        with db:
            for day in signal_dates(cfg)[:cfg.data.scan_retention_sessions]:
                meta, frame = load_scan(cfg, day)
                db.execute("INSERT INTO scans VALUES (?, ?) ON CONFLICT(day) DO NOTHING", (day, json.dumps(meta)))
                for plan in json.loads(frame.to_json(orient="records", date_format="iso")):
                    db.execute("INSERT INTO plans VALUES (?, ?, ?, NULL) ON CONFLICT(day, symbol) DO NOTHING",
                               (day, plan["symbol"], json.dumps(plan)))
    with db:
        archive_closed(db, cfg)
    return db


CLOSED_STATUSES = {"target", "stop", "time"}
FINAL_STATUSES = CLOSED_STATUSES | {"not_triggered", "skipped_gap"}


def archive_closed(db, cfg: Config) -> None:
    """Preserve compact completed results before scan details expire, without duplicates."""
    rows = db.execute("SELECT day, symbol, plan, outcome FROM plans WHERE outcome IS NOT NULL ORDER BY day, symbol").fetchall()
    for day, symbol, raw, outcome in rows:
        plan, state = json.loads(raw), json.loads(outcome)[1]
        if state.get("status") not in CLOSED_STATUSES or not state.get("exit_date"):
            continue
        fill, exit_price = state.get("fill"), state.get("last_or_exit")
        if fill is None or exit_price is None or not all(math.isfinite(float(v)) for v in (fill, exit_price)) or fill <= 0:
            continue
        risk = fill - plan["stop"] if fill > plan["stop"] else plan["entry"] - plan["stop"]
        if risk <= 0:
            continue
        net_return = 100 * (exit_price / fill - 1) - cfg.backtest.round_trip_cost_pct
        net_r = (exit_price-fill-fill*cfg.backtest.round_trip_cost_pct/100)/risk
        month = datetime.fromisoformat(state["exit_date"]).strftime("%Y-%m")
        db.execute("INSERT INTO closed_results VALUES (?, ?, ?, ?, ?) ON CONFLICT(day, symbol) "
                   "DO UPDATE SET exit_month = excluded.exit_month, net_return_pct = excluded.net_return_pct, "
                   "net_r = excluded.net_r", (day, symbol, month, net_return, net_r))


def prune_finished(db) -> None:
    """Remove finalized orphan plans, keeping unresolved plans eligible for refresh."""
    rows = db.execute("SELECT day, symbol, outcome FROM plans WHERE day NOT IN (SELECT day FROM scans)").fetchall()
    for day, symbol, outcome in rows:
        if outcome and json.loads(outcome)[1].get("status") in FINAL_STATUSES:
            db.execute("DELETE FROM plans WHERE day = ? AND symbol = ?", (day, symbol))


def monthly_history(cfg: Config) -> dict:
    """Net win/loss rates by exit month, retained independently of detailed scans."""
    with closing(connect(cfg)) as db:
        rows = db.execute("SELECT exit_month, net_return_pct, net_r FROM closed_results ORDER BY exit_month DESC").fetchall()
    groups = {}
    for month, ret, r in rows:
        groups.setdefault(month, []).append((ret, r))
    months = []
    for month, values in groups.items():
        returns = [v[0] for v in values]
        wins = [v for v in returns if v > 0]
        losses = [v for v in returns if v < 0]
        total = len(returns)
        months.append({"month": month, "closed_trades": total, "wins": len(wins), "losses": len(losses),
                       "breakeven": total-len(wins)-len(losses),
                       "win_rate_pct": round(100*len(wins)/total, 2),
                       "loss_rate_pct": round(100*len(losses)/total, 2),
                       "avg_win_pct": round(sum(wins)/len(wins), 3) if wins else None,
                       "avg_loss_pct": round(sum(losses)/len(losses), 3) if losses else None,
                       "avg_net_return_pct": round(sum(returns)/total, 3),
                       "total_r": round(sum(v[1] for v in values), 3)})
    return {"months": months, "retention_sessions": cfg.data.scan_retention_sessions,
            "round_trip_cost_pct": cfg.backtest.round_trip_cost_pct}


def save_result(cfg: Config, result: ScanResult) -> None:
    day = result.date.date().isoformat()
    meta = {"date": day, "market_uptrend": result.market_uptrend, "scanned": result.scanned, "stale": result.stale}
    with closing(connect(cfg)) as db, db:
        db.execute("INSERT INTO scans VALUES (?, ?) ON CONFLICT(day) DO UPDATE SET meta = excluded.meta", (day, json.dumps(meta)))
        # A repeat scan preserves outcomes for unchanged plans.
        prior = dict(db.execute("SELECT symbol, outcome FROM plans WHERE day = ?", (day,)))
        db.execute("DELETE FROM plans WHERE day = ?", (day,))
        for plan in json.loads(result.signals.to_json(orient="records", date_format="iso")):
            symbol = plan["symbol"]
            old = prior.get(symbol)
            if old:
                old_plan, old_outcome = json.loads(old)
                old = json.dumps([plan, old_outcome]) if old_plan == plan else None
            db.execute("INSERT INTO plans VALUES (?, ?, ?, ?)", (day, symbol, json.dumps(plan), old))
        expired = [r[0] for r in db.execute("SELECT day FROM scans ORDER BY day DESC",).fetchall()][cfg.data.scan_retention_sessions:]
        archive_closed(db, cfg)
        db.executemany("DELETE FROM scans WHERE day = ?", [(d,) for d in expired])
        prune_finished(db)


def scans(cfg: Config) -> list[dict]:
    with closing(connect(cfg)) as db:
        return [{"date": day, "meta": json.loads(meta), "signals": [json.loads(p) for (p,) in
                 db.execute("SELECT plan FROM plans WHERE day = ? ORDER BY symbol", (day,))]}
                for day, meta in db.execute("SELECT day, meta FROM scans ORDER BY day DESC").fetchall()]


def history(cfg: Config) -> list[dict]:
    with closing(connect(cfg)) as db:
        rows = db.execute("SELECT day, plan, outcome FROM plans WHERE day IN (SELECT day FROM scans) ORDER BY day DESC, symbol").fetchall()
    result = []
    for day, raw, outcome in rows:
        plan = json.loads(raw)
        state = json.loads(outcome)[1] if outcome else {"status": "pending", "r": None}
        result.append({**plan, **state, "date": day})
    return result


def temporary_scan(cfg: Config) -> str:
    # Two years supplies the 200-session trend and 52-week breakout windows.
    with TemporaryDirectory(prefix="swing-scan-") as directory:
        temp_cfg = replace(cfg, data_dir=Path(directory), data=replace(cfg.data, history_years=2))
        update_all(temp_cfg)
        result = run_scan(temp_cfg)
        save_result(cfg, result)
        return str(result.date.date())


def refresh_outcomes(cfg: Config) -> int:
    with closing(connect(cfg)) as db:
        candidates = db.execute("SELECT day, symbol, plan, outcome FROM plans").fetchall()
    final = FINAL_STATUSES
    rows = [(day, symbol, plan) for day, symbol, plan, outcome in candidates
            if not outcome or json.loads(outcome)[1]["status"] not in final]
    if not rows:
        return 0
    start = datetime.fromisoformat(min(day for day, _, _ in rows)).replace(tzinfo=IST) - timedelta(days=1)
    symbols = sorted({symbol for _, symbol, _ in rows})
    prices = {}
    for i in range(0, len(symbols), cfg.data.batch_size):
        chunk = symbols[i:i + cfg.data.batch_size]
        got = download([yahoo_ticker(s) for s in chunk], start)
        prices.update({s: got.get(yahoo_ticker(s)) for s in chunk})
    updated = 0
    with closing(connect(cfg)) as db, db:
        for day, symbol, raw in rows:
            frame = prices.get(symbol)
            if frame is None or frame.empty:
                continue
            frame = drop_incomplete_bar(frame, datetime.now(IST))
            future = frame[frame.index > pd.Timestamp(day)]
            if future.empty:
                continue
            p = json.loads(raw)
            out = simulate_trade(*(future[c].to_numpy(dtype=float) for c in ('open','high','low','close')),
                                 p['entry'], p['stop'], p['target'], int(p['valid_sessions']),
                                 int(p['max_hold_days']), p['entry_type'])
            state = {"status": out.status, "fill": out.fill, "last_or_exit": out.exit,
                     "r": round(out.r, 2) if out.r is not None else None,
                     "fill_date": str(future.index[out.fill_offset].date()) if out.fill_offset is not None else None,
                     "exit_date": str(future.index[out.exit_offset].date()) if out.exit_offset is not None else None}
            db.execute("UPDATE plans SET outcome = ? WHERE day = ? AND symbol = ? AND plan = ?",
                       (json.dumps([p, state]), day, symbol, raw))
            updated += 1
        archive_closed(db, cfg)
        prune_finished(db)
    return updated
