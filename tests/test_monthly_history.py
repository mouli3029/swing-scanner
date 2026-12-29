from contextlib import closing
from dataclasses import replace
import json
from unittest.mock import patch

import pandas as pd
import pytest

from swing_scanner import ledger
from swing_scanner.scan import ScanResult


def plan(symbol='AAA'):
    return {'symbol':symbol,'entry':100.,'stop':97.5,'target':105.,'entry_type':'limit',
            'valid_sessions':5,'max_hold_days':20}


def save(cfg,day,plans):
    ledger.save_result(cfg,ScanResult(pd.Timestamp(day),True,pd.DataFrame(plans),len(plans)))


def complete(cfg, day, symbol, exit_date, exit_price, status='target'):
    with closing(ledger.connect(cfg)) as db, db:
        p=json.loads(db.execute('SELECT plan FROM plans WHERE day = ? AND symbol = ?', (day,symbol)).fetchone()[0])
        state={'status':status,'fill':100.,'last_or_exit':exit_price,'exit_date':exit_date,'r':(exit_price-100)/2.5}
        db.execute('UPDATE plans SET outcome = ? WHERE day = ? AND symbol = ?', (json.dumps([p,state]),day,symbol))


def test_monthly_uses_exit_month_net_results_and_is_idempotent(default_cfg):
    save(default_cfg,'2026-01-05',[plan('AAA'),plan('BBB'),plan('CCC')])
    complete(default_cfg,'2026-01-05','AAA','2026-02-02',105.)
    complete(default_cfg,'2026-01-05','BBB','2026-02-03',97.5,'stop')
    first=ledger.monthly_history(default_cfg)
    assert first==ledger.monthly_history(default_cfg)
    row=first['months'][0]
    assert row['month']=='2026-02'
    assert row['closed_trades']==2
    assert row['win_rate_pct']==row['loss_rate_pct']==50
    assert row['avg_win_pct']==pytest.approx(4.75)
    assert row['avg_loss_pct']==pytest.approx(-2.75)
    assert row['avg_net_return_pct']==1
    assert row['total_r']==pytest.approx(.8)


def test_archive_survives_pruning_and_rescan(default_cfg):
    cfg=replace(default_cfg,data=replace(default_cfg.data,scan_retention_sessions=1))
    save(cfg,'2026-01-05',[plan()])
    complete(cfg,'2026-01-05','AAA','2026-01-06',105.)
    initial=ledger.monthly_history(cfg)
    save(cfg,'2026-01-05',[plan()])
    assert ledger.monthly_history(cfg)==initial
    save(cfg,'2026-01-07',[plan('BBB')])
    assert ledger.monthly_history(cfg)==initial
    assert [r['symbol'] for r in ledger.history(cfg)]==['BBB']
    with closing(ledger.connect(cfg)) as db:
        assert db.execute("SELECT COUNT(*) FROM plans WHERE symbol = 'AAA'").fetchone()[0]==0


def test_unresolved_expired_plan_is_later_recorded(default_cfg):
    cfg=replace(default_cfg,data=replace(default_cfg.data,scan_retention_sessions=1))
    save(cfg,'2026-01-05',[plan()])
    save(cfg,'2026-01-06',[])
    assert ledger.history(cfg)==[]
    bars=pd.DataFrame({'open':[101.,101.], 'high':[102.,106.], 'low':[99.,99.], 'close':[101.,105.]},
                      index=pd.to_datetime(['2026-01-06','2026-01-07']))
    with patch.object(ledger,'download',return_value={'AAA.NS':bars}):
        assert ledger.refresh_outcomes(cfg)==1
        assert ledger.refresh_outcomes(cfg)==0
    row=ledger.monthly_history(cfg)['months'][0]
    assert row['closed_trades']==1 and row['wins']==1
    assert ledger.history(cfg)==[]


def test_default_history_keeps_one_hundred_sessions(default_cfg):
    assert default_cfg.data.scan_retention_sessions==100
    for day in pd.bdate_range('2025-01-01',periods=101):
        save(default_cfg,day,[plan()])
    assert len(ledger.scans(default_cfg))==100
    assert len(ledger.history(default_cfg))==100


def test_corrected_close_replaces_prior_month_without_duplicates(default_cfg):
    save(default_cfg,'2026-01-05',[plan()])
    complete(default_cfg,'2026-01-05','AAA','2026-01-06',105.)
    assert ledger.monthly_history(default_cfg)['months'][0]['wins']==1
    complete(default_cfg,'2026-01-05','AAA','2026-02-06',97.5,'stop')
    rows=ledger.monthly_history(default_cfg)['months']
    assert len(rows)==1 and rows[0]['month']=='2026-02' and rows[0]['losses']==1


def test_monthly_archive_postgres_adapter(default_cfg, monkeypatch, tmp_path):
    from test_postgres_ledger import Connection
    monkeypatch.setenv('DATABASE_URL','postgresql://example.invalid/test')
    with patch('psycopg.connect',side_effect=lambda *a,**kw: Connection(tmp_path/'monthly-postgres.sqlite')):
        save(default_cfg,'2026-01-05',[plan()])
        complete(default_cfg,'2026-01-05','AAA','2026-01-07',105.)
        assert ledger.monthly_history(default_cfg)['months'][0]['win_rate_pct']==100
        assert ledger.monthly_history(default_cfg)['months'][0]['closed_trades']==1
