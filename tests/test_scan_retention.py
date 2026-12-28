from datetime import date

import pandas as pd

from swing_scanner.scan import ScanResult, save_scan, signal_dates


def test_saved_scans_keep_latest_configured_sessions(default_cfg):
    cfg = default_cfg
    cfg = cfg.__class__(**{**cfg.__dict__, "data": cfg.data.__class__(**{**cfg.data.__dict__, "scan_retention_sessions": 2})})
    for day in pd.bdate_range("2026-01-01", periods=3):
        save_scan(cfg, ScanResult(day, True, pd.DataFrame(), 1))
    assert signal_dates(cfg) == ["2026-01-05", "2026-01-02"]
