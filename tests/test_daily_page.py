from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

from conftest import breakout_series, flat_index
from swing_scanner.config import load_config
from swing_scanner.data import UpdateReport
from swing_scanner.features import build_features
from swing_scanner.scan import save_scan, scan_features

ROOT = Path(__file__).resolve().parents[1]


def test_daily_page_runs_scan_and_shows_plan(tmp_path, monkeypatch):
    config = tmp_path / "config.toml"
    config.write_text((ROOT / "config.toml").read_text())
    monkeypatch.setenv("SWING_CONFIG", str(config))
    cfg = load_config(config)
    prices = breakout_series(breakout_volume=6e6)
    index = flat_index(prices)
    names = pd.DataFrame({"symbol": ["AAA"], "company": ["Example"], "industry": ["IT"]})
    result = scan_features(build_features({"AAA": prices}, index, cfg), index, names, cfg)
    row = result.signals.iloc[0]
    assert (row.entry, row.stop) == (152.28, 148.47)
    assert cfg.volume_surge.target_atr == 1.4
    app = AppTest.from_file(str(ROOT / "app.py")).run()
    assert not app.exception
    assert "first price history" in app.info[0].value

    def scan(settings):
        save_scan(settings, result)
        return result

    with patch("swing_scanner.pipeline.update_all", return_value=(UpdateReport(), [])) as update, \
            patch("swing_scanner.scan.run_scan", side_effect=scan) as run:
        app.button[0].click().run()
        assert not app.exception
        assert app.dataframe[0].value.symbol.tolist() == ["AAA"]
        assert app.dataframe[0].value.target_pct.iloc[0] > 0
        result.signals = result.signals.iloc[:0]
        app.button[1].click().run()
        assert not app.exception
        assert any("No setups" in msg.value for msg in app.info)
        assert run.call_count == 3
        update.assert_called_once_with(cfg)


def test_daily_page_reports_update_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("SWING_CONFIG", str(tmp_path / "config.toml"))
    with patch("swing_scanner.pipeline.update_all", side_effect=RuntimeError("Offline")):
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        app.button[0].click().run()
        assert not app.exception
        assert "Offline" in app.error[0].value
