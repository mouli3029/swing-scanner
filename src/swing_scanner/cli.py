"""Command line: swing update | scan | daily | backtest."""

from __future__ import annotations

import argparse
import sys

import pandas as pd

from .backtest import run_backtest_from_disk
from .config import load_config
from .pipeline import update_all
from .scan import ScanResult, run_scan


def _update(cfg, full: bool) -> None:
    u = cfg.universe
    which = f"stocks above ₹{u.min_market_cap_cr:,.0f} Cr market cap" if u.source == "market_cap" else u.index
    print(f"Updating prices for {which} from Yahoo Finance...")
    report, filled = update_all(cfg, full=full)
    print(f"Updated {report.updated} files.")
    if report.full_refreshed:
        print(f"Re-downloaded full history (split or dividend adjustment): {', '.join(report.full_refreshed)}")
    if report.failed:
        print(f"No data for {len(report.failed)}: {', '.join(report.failed[:20])}{' ...' if len(report.failed) > 20 else ''}")
    if filled:
        print(f"Filled the latest session from the NSE bhavcopy for {len(filled)} stocks (Yahoo had not published it).")


def _print_scan(result: ScanResult) -> None:
    regime = "above" if result.market_uptrend else "BELOW"
    print(f"Scan for {result.date.date()}: {result.scanned} stocks scanned, Nifty is {regime} its 50-day average.")
    if result.stale:
        print(f"Skipped {len(result.stale)} stocks with no bar for that date.")
    if result.signals.empty:
        print("No setups today.")
        return
    cols = ["symbol", "setups", "close", "entry", "stop", "target", "risk_pct", "qty", "score"]
    with pd.option_context("display.width", 200, "display.max_rows", 100):
        print(result.signals[cols].to_string(index=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="swing", description="End-of-day swing trade scanner for NSE")
    parser.add_argument("--config", help="path to config.toml (default: ./config.toml or $SWING_CONFIG)")
    sub = parser.add_subparsers(dest="command", required=True)
    up = sub.add_parser("update", help="download new daily prices")
    up.add_argument("--full", action="store_true", help="re-download full history and the stock list")
    sub.add_parser("scan", help="find setups on the latest session")
    sub.add_parser("daily", help="update, then scan")
    bt = sub.add_parser("backtest", help="simulate every past signal")
    bt.add_argument("--start", help="only signals on or after this date (YYYY-MM-DD)")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    try:
        if args.command in ("update", "daily"):
            _update(cfg, full=getattr(args, "full", False))
        if args.command in ("scan", "daily"):
            _print_scan(run_scan(cfg))
        if args.command == "backtest":
            print("Running backtest...")
            _, summary = run_backtest_from_disk(cfg, args.start)
            with pd.option_context("display.width", 200):
                print(summary.to_string(index=False) if not summary.empty else "No trades.")
            print(f"Saved trades and summary to {cfg.data_dir / 'backtest'}")
    except RuntimeError as err:
        print(err, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
