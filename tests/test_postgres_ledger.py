"""Exercise the PostgreSQL adapter's SQL with a local stand-in driver."""
import sqlite3
from contextlib import contextmanager
from unittest.mock import patch

import pandas as pd

from swing_scanner import ledger
from swing_scanner.scan import ScanResult


class Connection:
    def __init__(self, path):
        self.db = sqlite3.connect(path)

    def execute(self, sql, params=()):
        return self.db.execute(sql.replace('%s', '?'), params)

    @contextmanager
    def cursor(self):
        yield self

    def executemany(self, sql, params):
        self.db.executemany(sql.replace('%s', '?'), params)

    def commit(self):
        self.db.commit()

    def rollback(self):
        self.db.rollback()

    def close(self):
        self.db.close()


def test_postgres_sql_path(default_cfg, monkeypatch, tmp_path):
    monkeypatch.setenv('DATABASE_URL', 'postgresql://example.invalid/test')
    with patch('psycopg.connect', side_effect=lambda *a, **kw: Connection(tmp_path / 'standin.sqlite')):
        plans = pd.DataFrame([{'symbol': 'AAA', 'entry': 100}])
        result = ScanResult(pd.Timestamp('2026-01-05'), True, plans, 1)
        ledger.save_result(default_cfg, result)
        ledger.save_result(default_cfg, result)
        assert ledger.scans(default_cfg)[0]['signals'][0]['symbol'] == 'AAA'
        assert ledger.history(default_cfg)[0]['status'] == 'pending'
