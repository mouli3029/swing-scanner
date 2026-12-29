from dataclasses import replace
from unittest.mock import patch

import pandas as pd

from swing_scanner import ledger
from swing_scanner.scan import ScanResult


def test_rolling_database_and_outcomes(default_cfg):
    cfg = replace(default_cfg, data=replace(default_cfg.data, scan_retention_sessions=2))
    plan = {"symbol": "AAA", "entry": 100, "stop": 97.5, "target": 105,
            "entry_type": "limit", "valid_sessions": 5, "max_hold_days": 20}
    for day in pd.bdate_range("2026-01-01", periods=3):
        ledger.save_result(cfg, ScanResult(day, True, pd.DataFrame([plan]), 1))
    assert [s["date"] for s in ledger.scans(cfg)] == ["2026-01-05", "2026-01-02"]
    bars = pd.DataFrame({"open": [101., 101., 100.], "high": [103., 106., 106.],
                         "low": [99., 99., 99.], "close": [101., 105., 105.]},
                        index=pd.to_datetime(["2026-01-05", "2026-01-06", "2026-01-07"]))
    with patch.object(ledger, "download", return_value={"AAA.NS": bars}):
        assert ledger.refresh_outcomes(cfg) == 3  # includes the expired unresolved plan
    assert all(row["status"] == "target" for row in ledger.history(cfg))
    assert ledger.monthly_history(cfg)["months"][0]["closed_trades"] == 3
    ledger.save_result(cfg, ScanResult(pd.Timestamp("2026-01-05"), True, pd.DataFrame([plan]), 1))
    assert ledger.history(cfg)[0]["status"] == "target"


def test_scan_uses_temporary_price_directory(default_cfg):
    from pathlib import Path
    seen = []
    def update(cfg):
        seen.append(cfg.data_dir)
        assert cfg.data_dir != default_cfg.data_dir
    def scan(cfg):
        return ScanResult(pd.Timestamp("2026-01-05"), True, pd.DataFrame(columns=["symbol"]), 0)
    with patch.object(ledger, "update_all", side_effect=update), patch.object(ledger, "run_scan", side_effect=scan):
        ledger.temporary_scan(default_cfg)
    assert not Path(seen[0]).exists()
    assert len(ledger.scans(default_cfg)) == 1
