# High-level design

How the parts work together: the main flows, the data passed between stages, errors, and where
to extend. Parts and storage are in [ARCHITECTURE.md](ARCHITECTURE.md). Exact columns, formulas and
function signatures are in [LLD.md](LLD.md).

## Contents

1. [Flows](#1-flows): daily update, scan, backtest, signal tracking, web app
2. [Data contracts](#2-data-contracts): the DataFrames passed between stages
3. [Calendar and time](#3-calendar-and-time)
4. [Errors and fallbacks](#4-errors-and-fallbacks)
5. [Performance](#5-performance)
6. [Extension points](#6-extension-points)
7. [Testing strategy](#7-testing-strategy)

## 1. Flows

### 1.1 Daily update (`swing update`, first half of `swing daily`, app button)

Entry: `pipeline.update_all(cfg, full=False)`.

```mermaid
sequenceDiagram
    participant P as pipeline.update_all
    participant U as universe.load_universe
    participant D as data.update_prices
    participant B as bhavcopy.fill_recent_sessions
    participant NSE
    participant Y as Yahoo
    participant FS as data/
    P->>U: stock list
    U->>FS: cached CSV younger than 7 days?
    alt stale or --full
        U->>NSE: market cap file (or index list) + name lists
        U->>FS: write universe CSV
    end
    P->>D: symbols (+ NIFTY50)
    D->>FS: read existing Parquet files
    D->>Y: stocks with files: from (oldest last date - 14 days)
    D->>Y: new stocks and re-adjusted ones: full 10 years
    D->>FS: write merged Parquet per stock
    P->>B: symbols, Nifty dates as calendar
    B->>NSE: bhavcopy for each recent session a stock is missing (cached)
    B->>FS: append those sessions to the stock's Parquet
```

Steps:
1. Load the stock list (cached for 7 days; `--full` forces a refresh).
2. Yahoo, incremental: for every stock that already has a file, download from 14 days before the
   oldest last date. Compare overlapping closes with the stored ones. More than 0.5% apart means
   Yahoo re-adjusted history (split or dividend), so that stock goes to step 3.
3. Yahoo, full: stocks with no file, plus those from step 2, get 10 years of history.
4. Drop today's candle if it is before 16:00 IST (the session is not final yet).
5. Bhavcopy: Nifty's dates are the trading calendar. For each stock whose last stored date is before
   one of the last 10 calendar dates, append those sessions from NSE's bhavcopy.

### 1.2 Scan (`swing scan`, second half of `swing daily`, app button)

Entry: `scan.run_scan(cfg)`.

1. Load the stock list and every stored price file, plus `NIFTY50`. Loading the stock list goes
   through `load_universe`, so a scan contacts NSE when the cached list is 7 or more days old. It
   falls back to the cache if NSE is unreachable.
2. `features.build_features`: add indicator columns to each stock, then the relative strength rank
   across all stocks for each date, and the Nifty trend flag.
3. `scan.scan_features`: the scan date is Nifty's last date. A stock without a bar on that date is
   **stale** and skipped. For each other stock, run `setups.evaluate` and take the last row.
   If it is a signal, build the trade plan for its primary setup (`plan.plan_for`: a limit buy
   for `volume_surge`, a buy-stop for the others) and size it (`plan.position_size`).
4. Sort by score, highest first. Save `data/signals/{date}.csv` and `{date}.json`. An empty CSV is
   still saved, so the app can show "no setups" for that date.

### 1.3 Backtest (`swing backtest [--start YYYY-MM-DD]`)

Entry: `backtest.run_backtest_from_disk(cfg, start)`.

1. Same loading and `build_features` as the scan, including the weekly stock list refresh. A
   refreshed list changes `rs_rank`. Before/after comparisons should use the same stock list, so
   run both on the same day.
2. Per stock, `setups.evaluate` over all rows; every row with `signal == True` is a candidate.
3. For each candidate in date order: skip it if a trade in this stock is still open. Otherwise build
   the plan from that bar with `plan_for` (skip it if there is no valid plan). Then call
   `simulate_trade` on the bars after it, with the plan's entry type, validity and time exit.
4. Collect one row per simulated candidate, filled or not. Subtract costs in R.
5. `summarize`: stats for all trades, per primary setup, per market trend. Write
   `data/backtest/trades.csv` and `summary.csv`.

### 1.4 Signal tracking (app, "Signal history" tab)

Entry: `backtest.track_saved_signals(cfg)`. For every saved scan and every signal in it, take the
stored entry, stop and target, and run `simulate_trade` on the stored prices after the scan date.
The fill and exit rules are the same as the backtest's, and each signal uses the plan saved with
it (entry type, validity, time exit). One difference: R here is before costs.

### 1.5 Web app (`uv run streamlit run app.py`)

Streamlit re-runs `app.py` from the top on every interaction.

| Area | Does | Reads |
|---|---|---|
| Sidebar | Capital, risk %, max position %, setup filter, minimum score | `config.toml` defaults |
| Daily scan tab | Update prices and scan or rescan stored prices, select session, view market and coverage metrics, export filtered CSV; table of signals; quantity recomputed from sidebar values; candlestick chart with EMA 20/50, SMA 200, entry/stop/target lines, volume | `data/signals/`, `data/prices/` |
| Signal history tab | Outcome so far of every saved signal | `data/signals/`, `data/prices/` |
| Backtest tab | Summary table and cumulative R chart | `data/backtest/` |

The app never changes rules. Sidebar values only change the quantity and value columns on screen.

## 2. Data contracts

The flows pass these DataFrames. Column lists and formulas are in LLD.

| Name | Produced by | Index | Main columns | Consumed by |
|---|---|---|---|---|
| Universe | `universe.load_universe` | row number | `symbol, company, industry, mcap_cr` | pipeline, scan, backtest |
| Price frame | `data.load_prices` | `date` (naive datetime, one row per session) | `open, high, low, close, volume` (float) | features, app chart, signal tracking |
| Feature frame | `features.build_features` | same as price frame | price columns + indicators + `rs_rank`, `market_uptrend` | setups, plan, scan, backtest |
| Evaluation frame | `setups.evaluate` | same | `volume_surge, breakout, momentum, candle, pattern, new_52w_high, signal, score` (disabled setups all False) | scan, backtest |
| Signals CSV | `scan.save_scan` | none | `scan.SIGNAL_COLUMNS` | app, signal tracking |
| Trades frame | `backtest.run_backtest` | none | one row per candidate signal with status and R | `summarize`, app |
| Summary frame | `backtest.summarize` | none | `group` + stats | app, CLI |

Invariants every stage relies on:
- Column names are lower case. Prices are rupees. `*_pct` columns are percent (1.0 means 1%).
  `*_cr` columns are rupees crore.
- Values on row *t* use data up to and including row *t* only. Columns about the period before a
  breakout (`prior_high`, `vol_avg20`, ...) are shifted one row so row *t* is not part of its own base.
- Rule functions return boolean Series with no NaN (comparisons with NaN give False).

## 3. Calendar and time

- All times are IST (`data.IST`). Dates are stored without time zone.
- The Nifty 50 index (`NIFTY50.parquet`) defines trading days: the scan date, the bhavcopy fill
  calendar and the relative strength calendar.
- A Yahoo candle dated today is dropped before 16:00 IST. The bhavcopy is usually out by 18:00 IST,
  so the daily run should be after 18:00.
- Holidays need no special handling: they are simply missing from the Nifty dates.

## 4. Errors and fallbacks

| Failure | Behaviour |
|---|---|
| NSE unreachable when refreshing the universe | Use the cached CSV; raise only if there is none |
| No market cap file today | Try earlier weekdays: today and the 9 days before |
| Name lists unreachable | Company names come from the market cap file; industry blank |
| Yahoo returns nothing for a symbol | One retry single-threaded (works around yfinance's "database is locked"); then listed in `UpdateReport.failed` |
| Yahoo history re-adjusted | Full history re-downloaded for that stock (`UpdateReport.full_refreshed`) |
| Bhavcopy not published yet | Session skipped; filled by Yahoo or a later run |
| No price data at all | `run_scan` / `run_backtest_from_disk` raise `RuntimeError`; CLI prints it and exits 1 |
| Stock missing the latest session | Listed as stale in the scan JSON, not scanned |
| Plan impossible (NaN ATR, stop ≤ 0) | Signal dropped |
| Exception during the app's update button | Shown as an error in the app; the run stops |

## 5. Performance

Measured in Dec 2026 on an Apple Silicon Mac with about 1,500 stocks:

| Operation | Time |
|---|---|
| First download (10 years, 1,500 stocks) | a few minutes |
| Daily update + scan | about 2 minutes, mostly waiting on Yahoo (1 s pause between 50-stock batches) |
| Scan only | about 10 s |
| Backtest, all signals since 2017 | about 11 s |

## 6. Extension points

| Want to | Change | Recipe |
|---|---|---|
| Tune a threshold | `config.toml` only | LLD [R1](LLD.md#r1-change-a-threshold) |
| Change a setup's logic | One function in `setups.py` | LLD [R2](LLD.md#r2-change-a-setup-rule) |
| Add an indicator | `indicators.py` (if new maths) and `features.add_indicators` | LLD [R3](LLD.md#r3-add-an-indicator-column) |
| Add a candlestick pattern | `patterns.py`, `config.KNOWN_PATTERNS`, `candles.patterns` in `config.toml` | LLD [R4](LLD.md#r4-add-a-candlestick-pattern) |
| Add a setup | `config.KNOWN_SETUPS`, `setups.py` (rule, `evaluate`), `[setups] enabled`; optionally `plan.plan_for` | LLD [R5](LLD.md#r5-add-a-setup) |
| Change the score | `setups.evaluate` | LLD [R6](LLD.md#r6-change-the-score) |
| Change entry/stop/target | `[volume_surge]` or `[plan]` config; code in `plan.make_pullback_plan` / `plan.make_plan` | LLD [R7](LLD.md#r7-change-the-trade-plan) |
| Change exits in the backtest | `backtest.simulate_trade` | LLD [R8](LLD.md#r8-change-backtest-exits) |
| Show a new column in the app | `scan.SIGNAL_COLUMNS`, `scan_features`, `app.setups_tab` | LLD [R9](LLD.md#r9-add-a-column-to-the-signals) |
| Add a setting | dataclass in `config.py`, `config.toml` | LLD [R10](LLD.md#r10-add-a-setting) |
| Change which stocks are scanned | `[universe]` config, or `universe.py` for a new source | LLD [R11](LLD.md#r11-change-the-stock-list) |
| Place orders through Zerodha | New layer-2 module using Kite Connect; needs a static IP for API orders | Not designed yet |

## 7. Testing strategy

- `uv run pytest` runs everything in under a second. Tests use synthetic prices built in
  `tests/conftest.py` and never touch the network. Network code is tested through its parsing
  functions (`parse_mcap_file`, `parse_bhavcopy`, `parse_nse_list`, `normalize`) and through
  cached files written into `tmp_path`.
- Layer-1 modules get direct unit tests on small hand-made frames.
- End-to-end checks are manual: `uv run swing daily`, `uv run swing backtest`, then open the app.
  `streamlit.testing.v1.AppTest` can run the app headless to catch exceptions.
- When rules change, the backtest summary is the check of whether the change helped. Tests only
  check that the rule does what it says.
