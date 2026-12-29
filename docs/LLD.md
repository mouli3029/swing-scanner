# Low-level design

Function-level reference: signatures, columns, formulas, file formats, tests, and step-by-step
recipes for common changes. Each section stands on its own; read only the one you need.
Overview: [ARCHITECTURE.md](ARCHITECTURE.md). Flows: [HLD.md](HLD.md).

## Contents

1. [Conventions](#1-conventions)
2. [config.py: settings](#2-configpy-settings)
3. [indicators.py](#3-indicatorspy)
4. [patterns.py](#4-patternspy)
5. [features.py: feature columns](#5-featurespy-feature-columns)
6. [setups.py: rules and score](#6-setupspy-rules-and-score)
7. [plan.py: trade plan](#7-planpy-trade-plan)
8. [scan.py: signals](#8-scanpy-signals)
9. [backtest.py](#9-backtestpy)
10. [data.py: prices](#10-datapy-prices)
11. [bhavcopy.py](#11-bhavcopypy)
12. [universe.py: stock list](#12-universepy-stock-list)
13. [pipeline.py and cli.py](#13-pipelinepy-and-clipy)
14. [app.py](#14-apppy)
15. [Tests](#15-tests)
16. [Change recipes](#16-change-recipes)
17. [Pitfalls](#17-pitfalls)

## 1. Conventions

- **Units.** Prices in rupees. Names ending `_pct` hold percent (`1.0` = 1%). Names ending `_cr`
  hold rupees crore (1 Cr = 1e7 rupees). `rs_score` and `rs_rank` are fractions, not percent.
- **Frames.** Columns are lower case. The index is `date`: naive `datetime64`, normalised to
  midnight, sorted, unique, one row per session.
- **No look-ahead.** A value on row *t* may use rows ≤ *t* only. Never use `shift(-n)`. A column
  that describes "the days before today" is computed then `.shift(1)`.
- **Booleans.** Rule functions return a bool Series aligned to the input index, with no NaN.
  Comparisons with NaN give `False`, which is the intended result during warm-up periods.
- **Purity.** `indicators`, `patterns`, `features`, `setups`, `plan`, `scan.scan_features` and
  `backtest.simulate_trade / backtest_symbol / run_backtest / summarize` never touch disk or network.
- **Settings.** Setup thresholds, the trade plan, sizing and backtest exits are settings: frozen
  dataclasses in `config.py`, set in `config.toml` (§2). Some numbers are inline in the code and
  need a code change instead:
  - indicator periods: 14, 20, 50 and 200
  - the squeeze factor 1.1 and the 252-session 52-week window
  - the score weights and caps (§6)
  - the pattern ratios (§4)

  Named constants are module-level UPPER_CASE. New thresholds should be settings (R10).
- **Style.** `from __future__ import annotations`, type hints on public functions, short docstrings.

## 2. config.py: settings

`load_config(path=None) -> Config`. Path order: argument, `$SWING_CONFIG`, `./config.toml`.
A missing file gives all defaults. `cfg.data_dir` is the config file's folder + `data`.

`parse_config(raw: dict, data_dir: Path) -> Config` validates and raises `ValueError` for: an unknown
section, an unknown key, `universe.source` not in `UNIVERSE_SOURCES`, a pattern not in
`KNOWN_PATTERNS`, or `volume_surge.volume_lookback` not a positive integer. TOML lists become tuples.
The shared stop percentage must be numeric and strictly between 0 and 100.

| Key | Default | Unit | Used by |
|---|---|---|---|
| `account.capital` | 200000 | ₹ | `plan.position_size` |
| `account.risk_per_trade_pct` | 1.0 | % of capital | `plan.position_size` |
| `account.max_position_pct` | 25.0 | % of capital | `plan.position_size` |
| `universe.source` | `"market_cap"` | `market_cap` or `index` | `universe.fetch_universe` |
| `universe.min_market_cap_cr` | 1000 | ₹ Cr | `universe.build_mcap_universe` |
| `universe.index` | `"nifty500"` | NSE list name | `universe.fetch_universe` when source is `index` |
| `universe.min_price` | 50 | ₹ | `setups.trend_filter` |
| `universe.min_avg_traded_value_cr` | 10 | ₹ Cr | `setups.trend_filter` |
| `universe.require_market_uptrend` | false | bool | `setups.trend_filter` |
| `data.history_years` | 10 | years | `data.update_prices` |
| `data.scan_retention_sessions` | 100 | saved sessions | Ledger and CSV scan-detail retention |
| `data.batch_size` | 50 | tickers per request | `data.update_prices` |
| `setups.enabled` | `["volume_surge"]` | names from `KNOWN_SETUPS` | `setups.evaluate` |
| `volume_surge.volume_lookback` | 40 | previous sessions | `features.add_indicators` (`vol_avg_surge`) |
| `volume_surge.volume_multiple` | 5 | × configured average volume | `setups.volume_surge` |
| `volume_surge.max_atr_pct` | 6 | ATR(14) as % of close | `setups.volume_surge` |
| `volume_surge.min_gain_pct` | 6 | % vs previous close | `setups.volume_surge` |
| `volume_surge.close_in_top_pct` | 30 | % of day's range | `setups.volume_surge` |
| `volume_surge.require_52w_high` | true | bool (false: `prior_high`) | `setups.volume_surge` |
| `volume_surge.pullback_pct` | 3 (6 in config.toml) | % below signal close | `plan.make_pullback_plan` |
| `volume_surge.valid_sessions` | 5 | sessions | `plan.make_pullback_plan` |
| `volume_surge.target_atr` | 1.5 (1.4 in config.toml) | × ATR(14) | `plan.make_pullback_plan` |
| `volume_surge.max_hold_days` | 20 | sessions | `plan.make_pullback_plan` |
| `breakout.lookback` | 20 | sessions | `features.add_indicators` (`prior_high`, `prior_low`) |
| `breakout.volume_multiple` | 1.5 | × | `setups.breakout` |
| `breakout.close_in_top_pct` | 25 | % of day's range | `setups.breakout` |
| `breakout.max_base_range_pct` | 15 | % | `setups.breakout` |
| `breakout.squeeze_lookback` | 126 | sessions | `features.add_indicators` (`squeeze`) |
| `momentum.rs_top_pct` | 20 | % of universe | `setups.momentum_pullback` |
| `momentum.rsi_low`, `rsi_high` | 40, 50 | RSI | `setups.momentum_pullback` |
| `momentum.rsi_lookback` | 5 | sessions | `setups.momentum_pullback` |
| `momentum.max_above_ema20_pct`, `max_below_ema20_pct` | 4, 2 | % | `setups.momentum_pullback` |
| `candles.support_tolerance_pct` | 2 | % | `setups.near_support` |
| `candles.patterns` | all of `KNOWN_PATTERNS` | names | `setups.candle_pattern` |
| `plan.entry_buffer_pct` | 0.1 | % | `plan.make_plan` |
| `plan.stop_loss_pct` | 2.5 | % below planned entry | both plan builders |
| `plan.target_r` | 2.0 | × risk | `plan.make_plan` |
| `plan.valid_sessions` | 2 | sessions | `plan.make_plan` (old setups) |
| `backtest.max_hold_days` | 20 | sessions | `plan.plan_for` for the old setups (volume_surge has its own) |
| `backtest.round_trip_cost_pct` | 0.25 | % of fill price | `backtest._cost_r` |

Constants: `KNOWN_PATTERNS = ("morning_star", "bullish_engulfing", "hammer", "inside_bar", "nr7")`
(order = priority when several match), `UNIVERSE_SOURCES = ("market_cap", "index")`.
Setup names: `VOLUME_SURGE`, `BREAKOUT`, `MOMENTUM`, `CANDLE`, and
`KNOWN_SETUPS = (VOLUME_SURGE, BREAKOUT, MOMENTUM, CANDLE)` (order = priority for `primary_setup`).
They live in `config.py` so that `setups.py` and `plan.py` share one definition.
`parse_config` also rejects a name in `setups.enabled` that is not in `KNOWN_SETUPS`.

## 3. indicators.py

All take and return `pd.Series`. Values are NaN until the window is full.

| Function | Formula |
|---|---|
| `sma(series, period)` | `series.rolling(period, min_periods=period).mean()` |
| `ema(series, period)` | `series.ewm(span=period, adjust=False, min_periods=period).mean()` |
| `rsi(close, period=14)` | Wilder: average gain and loss with `ewm(alpha=1/period, adjust=False, min_periods=period)`; `100 - 100 / (1 + gain/loss)`. Loss 0 gives 100; gain and loss both 0 give 50 |
| `true_range(high, low, close)` | `max(high - low, abs(high - prev_close), abs(low - prev_close))` |
| `atr(high, low, close, period=14)` | Wilder `ewm(alpha=1/period, adjust=False, min_periods=period)` of true range |
| `bollinger_bandwidth(close, period=20, num_std=2.0)` | `2 * num_std * std(ddof=0) / sma` over `period` |

## 4. patterns.py

Each function takes a frame with `open, high, low, close` and returns a bool Series that is True on
the bar that completes the pattern. Terms: `body = abs(c - o)`, `range = h - l`,
`upper = h - max(o, c)`, `lower = min(o, c) - l`. Suffix 1 or 2 means 1 or 2 bars earlier.

| Function | True when |
|---|---|
| `bullish_engulfing` | `c1 < o1` and `c > o` and `o <= c1` and `c >= o1` and `(c - o) > (o1 - c1)` |
| `hammer` | `range > 0`, `body <= 0.35·range`, `lower >= 2·body`, `lower >= 0.6·range`, `upper <= 0.15·range` |
| `morning_star` | bar −2 red with `body2 >= 0.5·range2`; bar −1 `body1 <= 0.3·body2`; today green and `c > (o2 + c2) / 2` |
| `inside_bar` | `h < h1` and `l > l1` |
| `nr7` | today's range is the smallest of the last 7 sessions (including today) and `range > 0` |

`PATTERNS: dict[str, Callable]` maps each name in `KNOWN_PATTERNS` to its function.

## 5. features.py: feature columns

- `add_indicators(prices, cfg) -> DataFrame`: returns a copy with the per-stock columns below.
- `add_relative_strength(frames, index_close) -> dict`: adds the cross-stock columns. It uses
  the index dates as calendar.
- `build_features(prices, index_prices, cfg) -> dict[str, DataFrame]`: both of the above. Empty
  frames are dropped.

Constants: `RS_SHORT_DAYS = 63`, `RS_LONG_DAYS = 126`, `MARKET_TREND_DAYS = 50`.

| Column | Formula | Includes today? |
|---|---|---|
| `sma200` | `sma(close, 200)` | yes |
| `ema20`, `ema50` | `ema(close, 20)`, `ema(close, 50)` | yes |
| `rsi14` | `rsi(close, 14)` | yes |
| `atr14` | `atr(high, low, close, 14)` | yes |
| `vol_avg20` | mean volume of the previous 20 sessions | no (shift 1) |
| `vol_ratio` | `volume / vol_avg20` | today ÷ previous |
| `vol_avg50` | mean volume of the previous 50 sessions | no (shift 1) |
| `vol_ratio50` | `volume / vol_avg50` | today ÷ previous |
| `vol_avg_surge` | mean volume of the previous `volume_surge.volume_lookback` sessions | no (shift 1) |
| `vol_ratio_surge` | `volume / vol_avg_surge` | today ÷ previous |
| `gain_pct` | `(close / previous close - 1) × 100` | yes |
| `traded_value_cr` | 20-session mean of `close × volume`, ÷ 1e7 | yes |
| `prior_high` | max `high` of the previous `breakout.lookback` sessions | no (shift 1) |
| `prior_low` | min `low` of the previous `breakout.lookback` sessions | no (shift 1) |
| `base_range_pct` | `(prior_high / prior_low - 1) × 100` | no |
| `squeeze` | yesterday's Bollinger bandwidth ≤ 1.1 × its minimum over `breakout.squeeze_lookback` sessions (bool) | no |
| `high_52w_prior` | max `high` of the previous 252 sessions (needs 200) | no (shift 1) |
| `close_pos` | `(close - low) / (high - low)`; NaN when `high == low` | yes |
| `green` | `close > open` | yes |
| `rs_score` | mean of (63-session return − Nifty's 63-session return) and the same for 126 sessions; fractions | yes |
| `rs_rank` | percentile rank of `rs_score` across all stocks on that date, in (0, 1]; NaN when `rs_score` is NaN | yes |
| `market_uptrend` | Nifty close > Nifty SMA 50, forward-filled to the stock's dates (bool) | yes |

`rs_rank` depends on which stocks are loaded. Changing the universe changes ranks. With one stock
(tests) the rank is 1.0.

## 6. setups.py: rules and score

Constants: the setup names are imported from `config.py` (§2); `SETUPS = KNOWN_SETUPS`, that is
`(volume_surge, breakout, momentum, candle)` with order = priority; `CANDLE_ONLY_WEIGHT = 0.8`.
Every rule is `(f: DataFrame, cfg: Config) -> bool Series`, where `f` is a feature frame.

| Function | True when |
|---|---|
| `trend_filter` | `close > sma200` and `ema50 > sma200` and `close >= min_price` and `traded_value_cr >= min_avg_traded_value_cr`; and `market_uptrend` if `require_market_uptrend` |
| `volume_surge` | `vol_ratio_surge >= volume_multiple` and `gain_pct >= min_gain_pct` and `100 × atr14 / close <= max_atr_pct` and `close_pos >= 1 - close_in_top_pct/100` and `close > high_52w_prior` (or `> prior_high` when `require_52w_high` is false). Rationale and backtest: [FORMULA.md](FORMULA.md) |
| `breakout` | `close > prior_high` and `vol_ratio >= volume_multiple` and `close_pos >= 1 - close_in_top_pct/100` and (`base_range_pct <= max_base_range_pct` or `squeeze`) |
| `momentum_pullback` | `rs_rank >= 1 - rs_top_pct/100` and min `rsi14` over the last `rsi_lookback` sessions (incl. today) is between `rsi_low` and `rsi_high` (inclusive) and `rsi14` > yesterday's and `close` > yesterday's and `(close/ema20 - 1)·100` between `-max_below_ema20_pct` and `+max_above_ema20_pct` |
| `near_support` | for `ema20` or `ema50`: `low <= ema·(1 + tol)` and `close >= ema·(1 - tol)`, `tol = support_tolerance_pct/100` |
| `candle_pattern` (returns str Series) | name of the first enabled pattern that matches, in `KNOWN_PATTERNS` order; `""` if none |

`evaluate(f, cfg) -> DataFrame`, same index as `f`. A setup missing from `cfg.setups.enabled` is
all False (its rule is not even run). The column still exists, so callers never check.

| Column | Value |
|---|---|
| `volume_surge` | `trend_filter & volume_surge` |
| `breakout` | `trend_filter & breakout` |
| `momentum` | `trend_filter & momentum_pullback` |
| `candle` | `trend_filter & near_support & (candle_pattern != "")` |
| `pattern` | the pattern name where `candle` is True, else `""` |
| `new_52w_high` | `close > high_52w_prior` |
| `signal` | True if any of `volume_surge`, `breakout`, `momentum`, `candle` is True |
| `score` | see below |

Score: `round(100 × (0.5·rs + 0.3·vol + 0.2·tight) × weight, 1)`, where `rs = rs_rank`,
`vol = min(vol_ratio, 3) / 3`, `tight = 1 - clip(base_range_pct / 30, 0, 1)` (each NaN → 0), and
`weight = 1.0` if `volume_surge`, `breakout` or `momentum`, else `CANDLE_ONLY_WEIGHT`.

- `primary_setup(row) -> str`: the first name in `SETUPS` that is True for an `evaluate` row.
- `setup_label(row) -> str`: the True setups joined with `", "`. The candle entry is written
  `candle (pattern)`, and `52w high` is appended when `new_52w_high` is True and `breakout` or
  `volume_surge` is True. Example: `"volume_surge, breakout, 52w high"`.
- `setups_in_label(label) -> set[str]`: the reverse; it returns the `SETUPS` names found in a
  label. The app's setup filter uses it.

## 7. plan.py: trade plan

`TICK_BANDS` holds NSE tick sizes from 15 April 2025: below ₹250 the tick is 0.01; below ₹1,000,
0.05; below ₹5,000, 0.10; below ₹10,000, 0.50; below ₹20,000, 1.00; otherwise 5.00.

- `tick_size(price) -> float`: the tick of the first band where `price < upper`.
- `round_to_tick(price, mode) -> float`: `mode` is `"up"`, `"down"` or `"nearest"`. It uses the
  tick of the price being rounded, with a 1e-9 tolerance, and rounds the result to 2 dp.
- Entry types: `BUY_STOP = "buy_stop"` (buy when the price rises to the entry) and
  `LIMIT = "limit"` (buy when it falls to the entry).
- `TradePlan(entry, stop, target, risk_per_share, risk_pct, atr_capped, entry_type=BUY_STOP,
  valid_sessions=2, max_hold_days=20)` is a frozen dataclass. The last three travel with the plan into
  the saved scan, the backtest and Signal history.
- `plan_for(setup, high, low, close, atr, cfg) -> TradePlan | None` picks the plan from the primary
  setup. `volume_surge` gets `make_pullback_plan(close, atr, cfg.volume_surge, cfg.plan)`. Every other setup
  gets `make_plan(high, low, atr, cfg.plan, cfg.backtest.max_hold_days)`. The scan and the backtest
  both call `plan_for`.
- `make_pullback_plan(close, atr, vs: config.VolumeSurge, plan=Plan()) -> TradePlan | None`. Steps:
  1. Return None if any input is not finite or `atr <= 0`.
  2. `entry = round_to_tick(close × (1 - pullback_pct/100), "down")`. This is a limit buy, so rounding
     down never pays more than planned.
  3. `stop = round_to_tick(entry × (1 - plan.stop_loss_pct/100), "down")`
  4. `risk = round(entry - stop, 2)`. Return None if `risk <= 0` or `stop <= 0`.
  5. `target = round_to_tick(entry + target_atr × atr, "nearest")`
  6. `entry_type = LIMIT`; `valid_sessions` and `max_hold_days` come from `[volume_surge]`;
     `atr_capped = False`.
- `make_plan(high, low, atr, plan: config.Plan, max_hold_days=20) -> TradePlan | None` is the
  buy-stop plan of the old setups. Steps:
  1. Return None if any input is not finite or `atr <= 0`.
  2. `entry = round_to_tick(high × (1 + entry_buffer_pct/100), "up")`
  3. Use the same fixed percentage stop and risk checks as the limit plan.
  4. `target = round_to_tick(entry + target_r × risk, "nearest")` and
     `risk_pct = round(100 × risk / entry, 2)`.
  5. `entry_type = BUY_STOP`, `valid_sessions = plan.valid_sessions`, `max_hold_days` from the argument.

  Older configs may contain `volume_surge.stop_atr`, `plan.stop_buffer_pct` and `plan.max_stop_atr`.
  The parser accepts these for compatibility. Only `plan.stop_loss_pct` determines new stops.

  The 1e-9 tolerance in `round_to_tick` applies to `"up"` and `"down"` only. `"nearest"` uses
  Python's `round()`.
- `position_size(entry, stop, account: config.Account) -> int`:
  `floor(min(capital × risk_per_trade_pct/100 / (entry - stop), capital × max_position_pct/100 / entry))`.
  It returns 0 if `entry <= stop` or `entry <= 0`.

## 8. scan.py: signals

- `ScanResult(date: Timestamp, market_uptrend: bool, signals: DataFrame, scanned: int, stale: list[str])`.
- `scan_features(features, index_prices, universe, cfg) -> ScanResult` (pure). Steps:
  1. The scan date is the last index date. `market_uptrend` is Nifty's last close > its SMA 50.
  2. A stock whose last row is not the scan date goes to `stale`.
  3. Otherwise take `evaluate(f, cfg).iloc[-1]`. If `signal` is set, build
     `plan_for(primary_setup, high, low, close, atr14, cfg)` from the last bar and size it with
     `position_size(cfg.account)`.
  4. Skip the stock if the plan is None.
  5. Rows are sorted by `score`, descending.
- `run_scan(cfg)`: loads, builds features, calls `scan_features`, then `save_scan`. It raises
  `RuntimeError` if there is no data.
- `save_scan(cfg, result) -> Path`: writes `data/signals/{date}.csv` and `{date}.json`, with keys
  `date, market_uptrend, scanned, stale`.
- `signal_dates(cfg) -> list[str]`: dates of saved scans, newest first.
- `load_scan(cfg, day) -> (meta: dict, signals: DataFrame)`: reindexes to `SIGNAL_COLUMNS` so older
  files load. Before reindexing, if an older scan has `vol_ratio50` but lacks `vol_ratio_surge`,
  copy the fixed ratio into `vol_ratio_surge` and set `volume_lookback` to 50. Text columns
  (`company, industry, setups, pattern, entry_type`) get `""` instead of NaN.

`SIGNAL_COLUMNS`, in file order:

| Column | Meaning |
|---|---|
| `date` | scan date, `YYYY-MM-DD` |
| `symbol`, `company`, `industry`, `mcap_cr` | from the universe |
| `setups` | `setup_label` |
| `primary_setup` | `primary_setup` |
| `pattern` | candle pattern or `""` |
| `close` | last close, 2 dp |
| `entry_type`, `entry`, `stop`, `target`, `risk_pct`, `valid_sessions`, `max_hold_days` | from `TradePlan` |
| `qty`, `position_value` | sized with `config.toml` account values (the app recomputes `qty`) |
| `score` | from `evaluate` |
| `rs_rank` (3 dp), `vol_ratio`, `vol_ratio50`, `vol_ratio_surge` (2 dp) | feature values on the scan date; the 20- and 50-session ratios remain available for comparison |
| `volume_lookback` | number of previous sessions used for `vol_ratio_surge` at the time of the scan |
| `gain_pct` (2 dp), `base_range_pct` (1 dp) | feature values on the scan date |
| `atr_capped` | false for fixed stops, retained for historical scans |
| `market_uptrend` | Nifty above its 50-day average on the scan date |

`run_scan` overwrites the files for the latest session, and the Signal history tab tracks whatever
is in them.

## 9. backtest.py

Constants: `CLOSED = ("target", "stop", "time")`, `FILLED = CLOSED + ("open",)`, and
`LIMIT_TRADE_THROUGH = 0.001`.

`Outcome(status, fill_offset, exit_offset, fill, exit, r)`. Offsets count bars after the signal bar,
from 0. `r = (exit - fill) / (fill - stop)`, before costs.

`simulate_trade(o, h, low, c, entry, stop, target, valid_sessions, max_hold, entry_type=BUY_STOP)
-> Outcome`. The arrays are numpy arrays of the bars **after** the signal bar.

1. **Entry window**: bars `0 .. valid_sessions-1`.
   - `BUY_STOP`: if `open >= target`, return `skipped_gap`. If `high >= entry`, the trade fills at
     `max(open, entry)`.
   - `LIMIT`: if `low < entry × (1 - LIMIT_TRADE_THROUGH)`, the trade fills at `min(open, entry)`.
     A touch of the entry is not enough. If that fill is at or below the stop (a gap down), return
     `stop` at once, with exit = fill and `r = 0`.
2. **Not filled**: return `pending` if fewer than `valid_sessions` bars exist, else `not_triggered`.
3. **From the fill bar on**, check each bar in this order:
   1. On bars after the fill bar only: `open <= stop` exits at the open (`stop`), and
      `open >= target` exits at the open (`target`).
   2. `low <= stop` exits at the stop (`stop`). This is checked before the target, so a bar that
      touches both counts as a stop.
   3. `high >= target` exits at the target (`target`). On a `LIMIT` fill bar, this only counts if
      the close is also at or above the target. The day's high may have come before the dip that
      filled the order.
   4. If sessions held (`j - fill_i + 1`) reach `max_hold`, exit at the close (`time`).
4. **Data runs out**: return `open`, with `exit` = the last close.

| Status | Filled? | Counted in stats as closed? |
|---|---|---|
| `target`, `stop`, `time` | yes | yes |
| `open` | yes | no |
| `pending`, `not_triggered`, `skipped_gap` | no | no |

`backtest_symbol(symbol, f, cfg, start=None) -> list[dict]` looks at every bar where
`evaluate(...).signal` is True and `date >= start`. A candidate gets no row in two cases:
- an earlier filled trade in the same stock is still active (the next allowed index is
  `i + 1 + exit_offset + 1`)
- `plan_for` returns None

So the `signals` stat counts simulated candidates, not every signal bar. Each trade is grouped by
its primary setup. Tightening one setup therefore also changes the other setups' rows: a bar that
was breakout plus candle becomes a candle trade, and bars freed from earlier trades can become new
trades. Row keys:
- `symbol, signal_date, setup` (the primary setup), `entry_type, pattern, market_uptrend, status`
- `entry, stop, target, fill, exit, fill_date, exit_date, bars_held`
- `r_gross` and `r`, where `r = r_gross - fill × round_trip_cost_pct/100 / risk`. Risk is fill minus stop for normal fills. An immediate exit at or below the stop uses planned entry minus stop to charge costs

`run_backtest(features, cfg, start=None) -> DataFrame` is all stocks' rows combined.

`summarize(trades) -> DataFrame`, one row per group. The groups are `all`, `setup: <name>` for each
`SETUPS` entry, `market: Nifty above 50 DMA` and `market: Nifty below 50 DMA`; empty groups are
left out. Stats per group:

| Stat | Definition |
|---|---|
| `signals` | rows in the group |
| `triggered_pct` | % with status in `FILLED` |
| `closed_trades` | rows with status in `CLOSED` |
| `win_rate_pct` | % of closed trades with `r > 0` |
| `avg_r`, `total_r` | mean and sum of `r` (after costs) over closed trades |
| `profit_factor` | sum of positive `r` ÷ sum of negative `r` (absolute); None if there are no losses |
| `max_drawdown_r` | largest peak-to-trough fall of cumulative `r`, starting from 0, in exit-date order |
| `avg_bars_held` | mean `bars_held` of closed trades |

`run_backtest_from_disk(cfg, start=None)` loads data, runs the backtest, and writes
`data/backtest/trades.csv` and `summary.csv`.

`track_saved_signals(cfg) -> DataFrame` runs `simulate_trade` with each saved signal's own plan:
`entry_type`, `entry`, `stop`, `target`, `valid_sessions` and `max_hold_days`, on the stored
prices dated after the scan. Files saved before plans carried these columns fall back to
`BUY_STOP`, `plan.valid_sessions` and `backtest.max_hold_days`. Columns: `date, symbol, setups,
entry_type, entry, stop, target, status, fill, last_or_exit, r`, where `r` is before costs (2 dp),
unlike the backtest's `r`.

`app.py` imports `CLOSED` and `FILLED`; it does not repeat the status lists.

## 10. data.py: prices

Constants:
- `IST = ZoneInfo("Asia/Kolkata")`
- `INDEX_TICKER = "^NSEI"` and `INDEX_NAME = "NIFTY50"` (the index's file name)
- `DAY_FINAL_AFTER = 16:00`, `UPDATE_OVERLAP_DAYS = 14`, `ADJUSTMENT_TOLERANCE = 0.005`
- `COLUMNS = [open, high, low, close, volume]`

| Function | Behaviour |
|---|---|
| `yahoo_ticker(symbol)` | `"^NSEI"` for `NIFTY50`, else `"{symbol}.NS"` |
| `price_path(cfg, symbol)` | `data/prices/{symbol}.parquet`, with `/` replaced by `_` |
| `load_prices(cfg, symbol)` | DataFrame or None |
| `save_prices(cfg, symbol, df)` | writes Parquet, creating folders |
| `normalize(raw)` | lower-case columns; keep `COLUMNS`; drop rows with NaN OHLC; drop the time zone; normalise dates; dedupe (keep last); sort; volume NaN → 0; float. Missing columns give an empty frame |
| `drop_incomplete_bar(df, now)` | drops the last row if it is dated today (IST) and the time is before 16:00 |
| `merge_history(old, new) -> (df, needs_full_refresh)` | If overlapping closes differ by more than 0.5%, returns `(old, True)`. Otherwise keeps the old rows dated before `new`'s first date, then `new` |
| `download(tickers, start, threads=True)` | `yf.download(..., auto_adjust=True, group_by="ticker")` → `{ticker: normalized frame}` |
| `update_prices(cfg, symbols, full=False, now=None) -> UpdateReport` | see the algorithm below |
| `load_all(cfg, symbols) -> (prices dict, index frame or None)` | skips missing or empty files |

`UpdateReport(updated: int, full_refreshed: list, failed: list)`.

`update_prices` algorithm:
1. Prepend `NIFTY50` to the symbol list.
2. Unless `full`, symbols with a stored file are "incremental". The rest are "fresh".
3. Incremental: download everything from the oldest last date minus 14 days, in batches of
   `batch_size` with a 1 s sleep between batches. Retry empty results once, single-threaded.
   Pass each result through `drop_incomplete_bar`, then `merge_history`: save it, or queue the
   symbol for a full refresh.
4. Fresh plus queued: download `history_years` of history and save.

## 11. bhavcopy.py

Constants: `BHAVCOPY_URL` (takes `{day}` as `YYYYMMDD`), `SERIES = ("EQ", "BE")`, and
`MAX_FILL_SESSIONS = 10`. Columns are mapped as `TckrSymb→symbol`, `OpnPric→open`, `HghPric→high`,
`LwPric→low`, `ClsPric→close` and `TtlTradgVol→volume`.

| Function | Behaviour |
|---|---|
| `parse_bhavcopy(content)` | `content` is the zip bytes. Reads the first file in the zip; EQ/BE rows; frame indexed by `symbol` with OHLCV floats |
| `fetch_bhavcopy(cfg, day)` | reads the cache at `data/bhavcopy/{day}.parquet`, otherwise downloads and caches it. Returns None if the status is not 200 or the body is not a zip |
| `append_sessions(prices, rows)` | adds the rows; existing dates win on duplicates |
| `fill_recent_sessions(cfg, symbols, calendar) -> list[str]` | for the last 10 calendar dates, appends the sessions after each stock's last stored date. It does not fill gaps in the middle of history |

## 12. universe.py: stock list

Constants: `NSE_INDEX_URL`, `NSE_MCAP_URL` (takes `{ddmmyy}`),
`NAME_LISTS = (ind_niftytotalmarket_list.csv, ind_niftymicrocap250_list.csv)`,
`MCAP_SERIES = ("EQ", "BE")`, `MCAP_LOOKBACK_DAYS = 10`, `CACHE_MAX_AGE_SECONDS = 7 days`,
`HTTP_HEADERS` (a browser User-Agent), and `COLUMNS = [symbol, company, industry, mcap_cr]`.

| Function | Behaviour |
|---|---|
| `universe_path(cfg)` | `data/universe_mcap{N}cr.csv` or `data/universe_{index}.csv` |
| `parse_nse_list(text)` | NSE index CSV → `symbol, company, industry`; EQ series only |
| `parse_mcap_file(content)` | `content` is the zip bytes. Finds `mcap*.csv` in the daily report zip (raises `ValueError` if there is none); strips padding; EQ/BE rows; `mcap_cr = Market Cap(Rs.) / 1e7` |
| `build_mcap_universe(mcap, names, min_market_cap_cr)` | keeps `mcap_cr >= min_market_cap_cr`; company and industry from `names` when present, else the NSE security name and `""`; sorted by `mcap_cr` descending |
| `fetch_latest_mcap(today)` | tries the weekdays among today and the 9 days before, newest first; raises `ValueError` if none is found |
| `fetch_names()` | concatenates `NAME_LISTS`; lists that fail are skipped |
| `fetch_universe(cfg, today)` | the market cap or index source; returns `COLUMNS` |
| `load_universe(cfg, refresh=False)` | uses the cache if younger than 7 days; otherwise fetches and writes it. On `RequestException`/`ValueError` it falls back to the cache, or raises if there is none. `run_scan` and `run_backtest_from_disk` call it too, so they use the network once the cache is a week old |

## 13. pipeline.py and cli.py

`pipeline.update_all(cfg, full=False) -> (UpdateReport, filled_symbols)` runs `load_universe`,
then `update_prices`, then `fill_recent_sessions`, using the `NIFTY50` dates as the calendar.

CLI entry point `swing = swing_scanner.cli:main`. `--config PATH` goes before the command.

| Command | Does |
|---|---|
| `swing update [--full]` | `update_all`; `--full` re-downloads everything and refreshes the universe |
| `swing scan` | `run_scan` and prints the table |
| `swing daily` | update, then scan |
| `swing backtest [--start YYYY-MM-DD]` | `run_backtest_from_disk` and prints the summary |

Exit code 0 on success. Exit code 1 when a `RuntimeError` occurs (no data yet); the message goes to stderr.

## 14. app.py

Streamlit (1.68) script; it runs from the top on each interaction. Use `width="stretch"`; the older
`use_container_width` argument is deprecated.

| Function | Does |
|---|---|
| `sidebar(cfg) -> (Account, chosen_setups, min_score)` | Inputs for capital, risk and max position (defaults from config; the bounds widen to include the config value), the setup multiselect (`SETUPS`), and the minimum score slider |
| `price_chart(symbol, entry, stop, target)` | computes indicators on the full history, then shows the last `CHART_SESSIONS = 130` sessions: candles, EMA 20, EMA 50, SMA 200, dashed lines at entry/stop/target, and volume. The x axis is categorical, so there are no weekend gaps |
| `setups_tab(dates, account, chosen, min_score)` | Update prices and scan (`update_all` + `run_scan`) or rescan (`run_scan`), select the saved date, show scanned, matching, skipped and trend metrics, calculate target % from entry, allow filtered CSV export, filter rows (`setups.setups_in_label` on the `setups` label shares a name with the chosen setups, and `score >= min_score`); recompute `qty`, `position_value` and `max_loss` from the sidebar `Account`; show `entry_type` as "Limit" or "Buy-stop" (scans saved before plans had a type count as buy-stop); show the configured surge volume ratio with its saved `volume_lookback` in the table header; show the table (`column_order` and `column_config`); pick a symbol for the chart |
| `history_tab(dates)` | `track_saved_signals`, 4 metrics, a table |
| `backtest_tab()` | reads `data/backtest/summary.csv` and `trades.csv`, then shows the summary table and cumulative R by exit date |

## 15. Tests

`uv run pytest`. Fixtures and helpers are in `tests/conftest.py`:
- `cfg`: default settings **with every setup enabled**, so each rule can be tested, and `data_dir`
  under `tmp_path`.
- `default_cfg`: exactly the defaults (only `volume_surge` enabled).
- `bars(rows, volume)`: OHLC tuples → frame.
- `breakout_series(breakout_volume=3e6, trend="up")`: 291 rows. These are 260 sessions of trend
  (100 → 152, or 220 → 152 when `trend="down"`), a 30-session base between 152 and 156, then one
  breakout candle (high 162, low 155.5, close 162, over +6% on the day). With the defaults, the last
  bar is a breakout and also closes above `high_52w_prior` (about 157.6). Its volume is 3× the
  40-session average. Pass `breakout_volume=6e6` to make it a volume surge too. Earlier bars can
  give candle signals.
- `features_for(df, cfg)` in `test_setups.py`: `build_features` for one stock against `flat_index`.
  To test a rule or the score, start from `features_for(breakout_series(), cfg)` and override
  columns.
- `flat_index(like)`: a flat Nifty frame on the same dates.

| Test file | Covers |
|---|---|
| `test_indicators.py` | RSI bounds and edge cases, ATR with and without gaps, SMA/EMA warm-up, bandwidth |
| `test_daily_page.py` | configured entry and target, initial state, update, rescan, empty result and failure using Streamlit AppTest |
| `test_patterns.py` | each pattern positive and negative |
| `test_setups.py` | volume surge (configured lookback, volume, gain and ATR boundaries, 52-week vs 20-day high, priority over breakout), disabled setups never signal, breakout on and off, downtrend gives no signals, shifted base columns, market filter, momentum rule cases, near support, label and label parsing, score of a breakout bar |
| `test_plan.py` | tick bands, rounding, fixed stops across setups, percentage validation, pullback (limit) plan and its rounding, `plan_for` by setup, position size by risk / by value / zero |
| `test_backtest.py` | every `simulate_trade` status; gaps above entry, above target before and after the fill, below the stop; limit entries (trade-through, gap fill, gap below stop, fill-bar target, open above target); `track_saved_signals` with new and old files; `backtest_symbol` one trade per stock and costs; `summarize` stats for the `all` row |
| `test_data.py` | merge, re-adjust detection, incomplete bar, Yahoo MultiIndex normalising |
| `test_bhavcopy.py` | parsing, filling from a cached file, nothing to do |
| `test_universe.py` | market cap file parsing, floor and names, cache file name, source validation |
| `test_scan_and_config.py` | scan row and stale list, volume surge gets the limit plan, save/load round trip (including the saved volume lookback and older fixed-ratio files), config validation (keys, patterns, setups, positive volume lookback), NSE list parsing |

Not covered by tests:
- `run_backtest`, `run_backtest_from_disk`, `run_scan`
- the `summarize` groups other than `all`
- all download functions
- Live network updates in the dashboard

Rules for new tests: no network (write cached files into `cfg.data_dir` instead), small hand-made
frames, and one behaviour per test with a name that says it.

## 16. Change recipes

After every recipe, run `uv run pytest`. If you change a rule, the score, the trade plan or exits,
also compare backtests:
1. **Before editing code:** `uv run swing backtest`, then `cp data/backtest/summary.csv /tmp/before.csv`.
   Run the baseline yourself; an old `summary.csv` may come from older prices or an older stock list.
2. **After the change:** `uv run swing backtest`, then compare with `/tmp/before.csv`. Other setups'
   rows can move too (see §9).
3. **When done:** set `config.toml` to the values you are keeping and run `uv run swing backtest`
   once more. `data/backtest/` then matches the config.

`uv run swing scan` is optional. It shows today's signals under the new rules, but it overwrites
the latest saved scan.

### R1. Change a threshold

1. Edit the value in `config.toml`. Keys are in [§2](#2-configpy-settings).
2. Nothing else. Code reads the setting through `cfg`.

### R2. Change a setup rule

1. Edit the rule function in `src/swing_scanner/setups.py` (`volume_surge`, `breakout`,
   `momentum_pullback`, `near_support` or `trend_filter`). Combine conditions with `&` and `|`, and wrap each comparison
   in parentheses.
2. Use only columns listed in [§5](#5-featurespy-feature-columns). If you need a new column, do R3 first.
3. If you need a new number, do not hard-code it: add a setting (R10).
4. Add or adjust a test in `tests/test_setups.py`. For momentum-style rules, build a small frame
   like `momentum_frame()` there; for breakouts, use `breakout_series()`.

Example: an always-on extra condition (breakouts must also close above the previous 52-week high).
Add a line inside the `return (...)` expression of `breakout()`:
```python
        & (f["close"] > f["high_52w_prior"])
```

Example: an on/off condition. Add a bool setting (R10), then apply it with `if`, as
`trend_filter` does with `require_market_uptrend`. Assign the expression to a variable first:
```python
    ok = (f["close"] > f["prior_high"]) & ...   # the existing conditions
    if b.require_52w_high:                     # new bool field in the Breakout dataclass
        ok &= f["close"] > f["high_52w_prior"]
    return ok
```
`ok &= ...` is fine here, because both sides are pandas Series. Do not use `&=` on a numpy array
from `to_numpy()` (see §17).

### R3. Add an indicator column

1. If the maths is new, add a function to `indicators.py`: Series in, Series out, NaN until the
   window is full (`min_periods=window`). Test it in `test_indicators.py` on a series whose answer
   you can compute by hand.
2. Add the column in `features.add_indicators`, e.g. `df["sma50"] = sma(c, 50)`. If it describes
   the days before today, add `.shift(1)`.
3. If it needs all stocks at once (a rank, for example), add it in `add_relative_strength` instead.
4. Add a row to the table in [§5](#5-featurespy-feature-columns).

### R4. Add a candlestick pattern

1. Add a function to `patterns.py`: `def name(df) -> pd.Series`, True on the completing bar.
   Use `_parts(df)` for body, range and shadows. Use `.shift(1)` for previous bars.
2. Add it to the `PATTERNS` dict.
3. Add the name to `KNOWN_PATTERNS` in `config.py`. The position sets its priority when
   several patterns match.
4. Add the name to `candles.patterns` in `config.toml`. Without this it stays off, because the
   file lists patterns explicitly.
5. In `test_patterns.py`, add one positive and one negative test using `bars([...])`.
6. Add a row to the table in [§4](#4-patternspy), and update the `KNOWN_PATTERNS` line in
   [§2](#2-configpy-settings).

### R5. Add a setup

1. In `config.py`, add a constant `NAME = "name"` and insert it in `KNOWN_SETUPS`. The position
   sets its priority for `primary_setup` and the label order. Use a lower-case name with no `", "`
   or `" ("` in it; `setups_in_label` splits labels on those. Import the constant in `setups.py`.
2. Write `def name_rule(f, cfg) -> pd.Series` in `setups.py` (see R2 for the rules on columns and
   settings).
3. In `evaluate`:
   1. Add `is_name = gated(NAME, lambda: name_rule(f, cfg))`.
   2. Add `NAME: is_name` to the returned dict.
   3. Add `| is_name` to `signal`.
   4. Set its score weight. `weight` is
      `np.where(is_volume | is_breakout | is_momentum, 1.0, CANDLE_ONLY_WEIGHT)`, so add `| is_name`
      there for full weight; otherwise it gets 0.8.
4. Enable it: add the name to `[setups] enabled` in `config.toml`. Leaving it out keeps it off;
   tests use the `cfg` fixture, which enables every setup.
5. If it needs its own trade plan, add a `make_*_plan` function in `plan.py` and a branch in
   `plan_for` (see R7). Otherwise it gets the buy-stop plan.
6. The CLI, scan files, app filter, labels and backtest groups pick it up from `SETUPS` with no
   other change.
7. Add tests in `test_setups.py`, run the backtest, and read the `setup: name` row.

### R6. Change the score

1. Edit the score lines in `setups.evaluate`. Keep the result between 0 and 100, because the app
   shows it as a 0–100 bar.
2. Update `test_score_formula_on_breakout_bar` in `test_setups.py`. It builds the frame with
   `features_for(breakout_series(), cfg)`; override columns there for other cases.
3. Update the formula in [§6](#6-setupspy-rules-and-score).

### R7. Change the trade plan

1. Edit `plan.make_pullback_plan` (volume_surge) or `plan.make_plan` (old setups). `plan_for`
   chooses between them by setup. Keep the rounding directions: stop `"down"`, target `"nearest"`;
   buy-stop entry `"up"`, limit entry `"down"`.
2. New parameters go in the `Plan` dataclass and `[plan]` in `config.toml` (R10).
3. Update `tests/test_plan.py`. Its expected prices are worked out by hand, so recompute them for
   the new rule; don't copy whatever the code now returns.
4. The scan and the backtest both use `plan_for`. Saved scans keep their old values, including
   `entry_type`, `valid_sessions` and `max_hold_days`, which Signal history uses.

### R8. Change backtest exits

1. Edit `backtest.simulate_trade`. It serves both the backtest and the app's Signal history, and
   both entry types (`entry_type`). Check that `test_backtest.py` covers both.
2. A new exit type needs a new status string. Add it to `CLOSED` if it ends a trade (the app reads
   `CLOSED` and `FILLED`), and to the status table in [§9](#9-backtestpy).
3. If the exit needs indicator values (a trailing EMA, for example), add an array argument. Then
   update both callers:
   - `backtest_symbol` already has the feature frame.
   - `track_saved_signals` only loads prices. Run `features.add_indicators` on the full price
     history first, then take the rows after the scan date. Computing it on the sliced rows leaves
     the indicator NaN for its warm-up period.
4. Add tests in `test_backtest.py`. The `sim()` helper passes exactly 4 arrays (OHLC); extend it
   for the new argument.

### R9. Add a column to the signals

1. In `scan.scan_features`, add the key to the row dict.
2. Add the name to `SIGNAL_COLUMNS`. Old CSV files still load: `load_scan` reindexes them, so the
   new column is NaN there. If the column is text, add it to `text_columns` in `load_scan`.
3. To show it in the app, add it to `column_order` and `column_config` in `app.setups_tab`.
4. Extend `test_scan_returns_plan_for_latest_signal_and_reports_stale`.
5. Add a row to the table in [§8](#8-scanpy-signals).

### R10. Add a setting

1. Add a field with a default to the right dataclass in `config.py`.
2. Add the key with a short comment to `config.toml`.
3. Read it as `cfg.<section>.<key>`.
4. For a new section: create a frozen dataclass, add it to `_SECTIONS`, and add a field to `Config`.
5. Test it in `test_scan_and_config.py`, following the pattern of `test_config_reads_values`.
6. Add a row to the table in [§2](#2-configpy-settings).

### R11. Change the stock list

1. Without code: in `[universe]` set `source`, `min_market_cap_cr` or `index`, then run
   `uv run swing update`. The cache file name includes these settings, so the new list is fetched.
   `--full` also re-downloads 10 years of prices for every stock; it is only needed to repair data.
2. For a new source:
   1. Add its name to `UNIVERSE_SOURCES` in `config.py`.
   2. Add a branch in `universe.fetch_universe` that returns `COLUMNS`.
   3. Give it a cache name in `universe.universe_path`.
   4. Put the parsing in its own `parse_*` function, tested on an inline sample in `test_universe.py`.
   5. Update the "Updating prices for ..." message in `cli._update`, which assumes `market_cap` or `index`.

## 17. Pitfalls

1. **Look-ahead.** Using today's bar in "previous N days" columns, or any `shift(-n)`, makes the
   backtest look better than live trading can be.
2. **pandas 3.** Watch for these:
   - Copy-on-write is on, so chained assignment (`df["a"][i] = x`) does nothing; use `df.loc[...]`.
   - `Series.to_numpy()` can return a read-only array, so `arr &= ...` raises "output array is
     read-only". Write `arr = arr & ...` instead.
   - Text columns default to the `str` dtype.
   - Avoid `fillna` on object columns of booleans; use `.eq(True)`.
3. **NaN in rules.** `~series` on a column with NaN gives errors or wrong results. Keep rule outputs
   pure bool, and compare instead of negating where possible.
4. **Units.** `_pct` values are percent. Divide by 100 before multiplying a price.
5. **Rounding.** Never round an entry down or a stop up. Either one makes the risk smaller than the
   real one.
6. **One rule, two users.** `evaluate` and `make_plan` drive both the scan and the backtest, and
   `simulate_trade` drives both the backtest and Signal history. A change affects all of them.
7. **Universe changes ranks.** `rs_rank` is relative to the loaded stocks, so momentum results move
   when the universe changes.
8. **Working directory.** Commands find `config.toml` in the current folder. Run them from the
   project root, or pass `--config` / set `SWING_CONFIG`.
9. **No network in tests.** `update_prices`, `download`, `fetch_latest_mcap`, `fetch_names` and
   `fetch_universe` always use the network; never call them in tests. `load_universe` and
   `fetch_bhavcopy` are safe only when their cache file already exists in `cfg.data_dir`.
10. **`data/` is generated.** Don't edit it by hand or commit it. Delete a subfolder to rebuild it.

## Dashboard API and React portfolio

| Function or route | Does |
|---|---|
| `equity_metadata(symbols)` | Looks up up to 100 NSE symbols using Yahoo Finance, with an in-memory cache. Missing values remain unknown. |
| `cap_band(cap_cr)` | Returns indicative fixed bands of large ≥ ₹20,000 cr, mid ≥ ₹5,000 cr and small below that. These are not AMFI rank classifications. |
| `POST /api/portfolio/metadata` | Requires a Kite session and returns display metadata separately from holdings. |
| `news_matching.headline_mentions_symbol(title, symbol, company_name, exchange)` | Matches exchange-qualified tickers, contextual whole tickers and company names from the Kite instrument master. Unqualified tickers and company names require nearby financial context. |
| `instrument_names(exchange, api_key, token)` | Caches equity names from the Kite exchange instrument CSV for one day in memory. Failed lookups briefly fall back to contextual ticker matching. |
| `GET /api/history/prices` | Returns non-persisted latest prices for saved signals, preferring Kite LTP and falling back to delayed Yahoo intraday snapshots. |
| React `enrichHoldings`, `filterHoldings`, `sortRows` | Calculate holdings value, return and weight, and support the portfolio filters and sortable tables. |

## Personal Equity Manager portfolio overview

| Function or route | Does |
|---|---|
| `daily_movers(holdings)` | Ranks positive and negative holdings by Kite's daily percentage change. |
| `recent_mover_news(headlines, symbol, company, exchange)` | Locally matches the general market feed to holdings over the last 48 hours. No holding names are sent to the news provider. Headlines do not establish causation. |
| `GET /api/portfolio/movers` | Returns the top daily gainer and faller with recent related headlines. |
| React `portfolioSummary` | Totals invested value, current value and P&L. Daily P&L is quantity times daily price change, divided by the previous closing value for the percentage. Missing daily prices leave the daily total unavailable. |

## Stock detail view

| Function or route | Does |
|---|---|
| `chart_data(symbol, exchange)` | Downloads two years of daily OHLCV, verifies sessions against the exchange index, and fills recent NSE gaps from official bhavcopies cached only in memory. Returns previous_session, partial and source per candle plus warnings, repaired_sessions and missing_sessions. Computes EMA 20, EMA 50, SMA 200, RSI 14, ATR 14 and average volume after repair. |
| `fundamentals(symbol, exchange)` | Returns available valuation and financial metrics from Yahoo Finance, cached in memory for an hour. |
| `GET /api/stock/{symbol}/chart` and `/fundamentals` | Protected, on-demand equity data for NSE or BSE. Only the public ticker is sent to Yahoo. |
| React `StockDetail` | Displays daily candles, volume, moving averages, technicals and fundamentals. Saved simulation entry and exit dates independently highlight their candles locally. Candle tooltips show OHLC and volume, and volume bars have separate hover details. Zoom buttons, chart dragging, older/newer buttons and a history slider navigate the available two-year candle window. Price and volume percent changes require the expected previous trading session, including outside the visible window. Gaps and zero reference values display as unavailable. Full-day volume changes are suppressed for partial candles. Unresolved gaps and partial sessions are labelled in the chart. Broker holdings do not contain historical entry dates. |


## Consolidation breakout research

This comparison leaves the production scanner and its settings unchanged. The offline script
reads cached universe and prices directly, without refreshing NSE or Yahoo data. Results go to
research/results/consolidation rather than data/.

| Function or file | Does |
|---|---|
| research/consolidation.toml and research/consolidation_range14.toml | Declare the original 8% and requested 14% base-range experiments. Other momentum, volume, confirmation and execution settings are identical. |
| consolidation_signals(frame, cfg, settings) | Uses the completed prior base, prior momentum and current breakout close/volume. Future prices cannot change a historical signal. |
| simulate_candidate(symbol, frame, cfg, settings, target_mode, entry_mode) | Reuses the package execution simulator. Buys after confirmation, using the next-session buy-stop or next open. Nominal stop is 2.5%, with tick rounding and gap execution. |
| metrics(trades, variant, period) | Reports fill rate, after-cost win rate, average R, net percentage return, R profit factor and R drawdown. |
| research/compare_consolidation.py | Runs the baseline, candidates, exit and window checks, and repeats the package baseline to verify it is unchanged. The --settings argument selects an experiment TOML and --output keeps its results separate. |


## Staged-exit research

| Function or file | Does |
|---|---|
| research/staged_exits.toml | Defines +7%, +12%, +20% targets, original-quantity sale fractions 50%, 25%, 25%, and 2.5% stops. Main experiment has no time exit, with a separate 20-session control. |
| staged_trade(open, high, low, close, fill, initial_stop, settings) | Simulates partial exits and raises the remaining stop only on profit booking. Stops use actual booking prices, with tick rounding and gap execution. Unknown intrabar ordering uses stop-first handling. A labelled sensitivity assumes the low preceded an intraday target when the close stays above the newly raised stop. Gap-open stop changes still apply before the daily low. |
| staged_symbol(symbol, frame, cfg, base, exits, setup) | Preserves each setup's entry eligibility and one-open-trade-per-stock rule. The initial planned stop is unchanged and staged targets reference actual fill. Limit-fill-day targets require the closing price to confirm their reachability. |
| research/compare_staged_exits.py | Compares staged exits with prior 1.4 ATR exits on cached data for the current pullback and 14% consolidation. Exports trade legs, remaining fractions, closed results and open-position diagnostics. Rechecks the production baseline after experiments. |


## Entry-window research

| Function or file | Does |
|---|---|
| research/compare_entry_window.py | Compares 5- and 10-session limit-entry validity on the same cached prices. Entry remains 6% below the original surge close, stop 2.5%, target 1.4 ATR, holding limit 20 sessions after fill. |
| window_backtest(features, cfg, sessions) | Uses an isolated config copy and the production backtest, adding entry_delay_sessions for early-versus-late-fill diagnostics. Does not change live config or saved plans. |
| research/results/entry_window | Stores both trade sets, package summaries, period metrics, days-6-to-10 diagnostics and the unchanged-baseline check. |


## Scan retention and permanent monthly outcomes

| Function or table | Does |
|---|---|
| data.scan_retention_sessions | Keeps 100 saved trading sessions by default, including all signals in each session. |
| closed_results(day, symbol, exit_month, net_return_pct, net_r) | Compact permanent completed simulated outcomes, keyed by signal session and stock to prevent double counting. Contains no price history. |
| archive_closed(db, cfg) | Backfills completed retained plans on database access and records finalized outcomes before pruning. Repeated reads or rescans do not add duplicates. Corrected final outcomes replace the corresponding record. |
| prune_finished(db) | Removes finalized plans outside retained scans after archiving. Unresolved older plans remain hidden from the table and are still refreshed. |
| monthly_history(cfg) and GET /api/history/monthly | Report closed trades, wins, losses, breakeven, win/loss percentages, average winning/losing/net trade returns and total net R by exit month. Exclude unfilled/open trades and subtract configured round-trip costs. |
| React MonthlyPerformance | Sortable monthly history with year filtering and CSV export. Monthly statistics persist independently of the 100-session detailed view. |

Months without recorded closed trades have no row. The current month remains provisional.
Historical outcomes deleted before this feature cannot be restored automatically. Simulated
monthly trade averages are not actual broker portfolio performance or compounded account returns.
