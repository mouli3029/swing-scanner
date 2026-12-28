"""Persistent scan plans and outcomes. Price histories are temporary during scans."""
from __future__ import annotations

import json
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
    return db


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
        db.executemany("DELETE FROM plans WHERE day = ?", [(d,) for d in expired])
        db.executemany("DELETE FROM scans WHERE day = ?", [(d,) for d in expired])


def scans(cfg: Config) -> list[dict]:
    with closing(connect(cfg)) as db:
        return [{"date": day, "meta": json.loads(meta), "signals": [json.loads(p) for (p,) in
                 db.execute("SELECT plan FROM plans WHERE day = ? ORDER BY symbol", (day,))]}
                for day, meta in db.execute("SELECT day, meta FROM scans ORDER BY day DESC").fetchall()]


def history(cfg: Config) -> list[dict]:
    with closing(connect(cfg)) as db:
        rows = db.execute("SELECT day, plan, outcome FROM plans ORDER BY day DESC, symbol").fetchall()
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
    final = {"target", "stop", "time", "not_triggered", "skipped_gap"}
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
    return updated
