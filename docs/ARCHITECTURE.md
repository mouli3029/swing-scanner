# Architecture

What the system is, what it is made of, where data lives, and why it is built this way.
For the flows between parts see [HLD.md](HLD.md). For functions, columns and formulas see [LLD.md](LLD.md).

## Purpose and scope

An end-of-day (EOD) swing trade scanner for NSE stocks, run on one laptop by one person, at no cost.
After the market closes it downloads daily candles and finds stocks with a volume surge. That means
a sudden volume spike on a big up day at a new 52-week high ([FORMULA.md](FORMULA.md)). It shows
each one with an entry, stop, target, time exit and position size. Three older setups (breakout,
momentum pullback, candlestick at support) are in the code but off by default. The user places orders by hand in Zerodha Kite.

In scope: daily candles, setup rules, trade plans, a web app, a backtest, tracking of past signals.

Out of scope (not built, do not add without being asked): intraday or live data, automatic order
placement, multiple users or logins, a database server, scheduling (the user runs it or sets up
cron/launchd).

## System context

```mermaid
flowchart LR
    user([User]) -->|browser| app[Streamlit app<br/>app.py]
    user -->|terminal| cli[CLI<br/>swing ...]
    app --> pkg[swing_scanner package]
    cli --> pkg
    pkg -->|daily candles| yahoo[(Yahoo Finance<br/>via yfinance)]
    pkg -->|index lists, market caps,<br/>bhavcopy| nse[(NSE archives<br/>HTTPS CSV/ZIP)]
    pkg <-->|Parquet, CSV, JSON| disk[(data/ folder)]
    user -.->|places orders by hand| kite[Zerodha Kite]
```

## Technology

| Part | Choice | Version installed (Dec 2026) |
|---|---|---|
| Language | Python, managed by uv | 3.12 |
| Data frames | pandas, numpy | pandas 3.1, numpy 2.5 |
| Price download | yfinance | 1.8 |
| HTTP | requests | |
| Storage | Parquet (pyarrow), CSV, JSON files | |
| Web app | Streamlit, Plotly | Streamlit 1.68, Plotly 7.2 |
| Tests | pytest | |

## Layers

Code is split into four layers. A module may import from its own layer or the layers below it,
never above.

```mermaid
flowchart TB
    subgraph L4[Entry points]
        cli[cli.py]
        app[app.py]
    end
    subgraph L3[Orchestration]
        pipeline[pipeline.py<br/>update_all]
        runscan[scan.py<br/>run_scan, save/load]
        runbt[backtest.py<br/>run_backtest_from_disk,<br/>track_saved_signals]
    end
    subgraph L2[I/O: network and disk]
        data[data.py]
        universe[universe.py]
        bhav[bhavcopy.py]
    end
    subgraph L1[Pure computation: no network, no disk]
        ind[indicators.py]
        pat[patterns.py]
        feat[features.py]
        setups[setups.py]
        plan[plan.py]
        sim[backtest.py<br/>simulate_trade, summarize]
        scanf[scan.py<br/>scan_features]
    end
    config[config.py: used by every layer]
    L4 --> L3 --> L2
    L3 --> L1
    L4 --> L1
```

The rule that matters most: **layer 1 never reads files or the network.** It takes DataFrames
and a `Config`, and returns DataFrames or values. That is why it can be unit tested with synthetic
prices, and why the scan and the backtest use exactly the same rule code.

`scan.py` and `backtest.py` each hold both a pure part (layer 1) and a disk part (layer 3).

## Modules

| Module | Layer | Responsibility | Imports from the package |
|---|---|---|---|
| `config.py` | all | Settings dataclasses, `config.toml` loading and validation | none |
| `indicators.py` | 1 | SMA, EMA, RSI, ATR, Bollinger bandwidth | none |
| `patterns.py` | 1 | Bullish candlestick patterns | none |
| `features.py` | 1 | Indicator columns per stock, relative strength rank across stocks | config, indicators |
| `setups.py` | 1 | Trend filter, setup rules, score, labels | config, patterns |
| `plan.py` | 1 | NSE tick rounding, entry/stop/target, position size | config |
| `data.py` | 2 | Yahoo download, Parquet price store, incremental merge | config |
| `universe.py` | 2 | Stock list from NSE market cap file or index list | config, data |
| `bhavcopy.py` | 2 | NSE bhavcopy download, fill sessions Yahoo is missing | config, data, universe |
| `pipeline.py` | 3 | Daily update: universe, then Yahoo, then bhavcopy | bhavcopy, config, data, universe |
| `scan.py` | 1 + 3 | Signals for the latest session; save and load scans | config, data, features, indicators, plan, setups, universe |
| `backtest.py` | 1 + 3 | Trade simulation, backtest, stats, tracking saved signals | config, data, features, plan, scan, setups, universe |
| `cli.py` | 4 | `swing update / scan / daily / backtest` | backtest, config, pipeline, scan |
| `app.py` (repo root) | 4 | Streamlit web app | backtest, config, data, features, pipeline, plan, scan, setups |

## Repository layout

```
swing-scanner/
├── AGENTS.md              entry point for coding agents
├── README.md              user guide
├── config.toml            all settings (validated by config.py)
├── pyproject.toml, uv.lock
├── app.py                 Streamlit app
├── docs/                  FORMULA.md (the trading rules and their backtest), ARCHITECTURE.md, HLD.md, LLD.md
├── src/swing_scanner/     the package (modules above)
├── tests/                 pytest, synthetic data only, no network
├── research/              scripts behind FORMULA.md (own fast simulator; not imported by the package)
└── data/                  generated at runtime, git-ignored
```

## Storage (`data/`)

Everything the program writes goes to `data/` next to `config.toml`. Delete a subfolder to rebuild it.

| Path | Format | Written by | Content |
|---|---|---|---|
| `data/prices/{SYMBOL}.parquet` | Parquet | data.py, bhavcopy.py | Daily OHLCV for one stock; `NIFTY50.parquet` is the index |
| `data/universe_{name}.csv` | CSV | universe.py | Stock list; `name` is `mcap1000cr` or the index name. Refreshed after 7 days |
| `data/bhavcopy/{YYYY-MM-DD}.parquet` | Parquet | bhavcopy.py | One session's NSE bhavcopy, cached |
| `data/signals/{YYYY-MM-DD}.csv` | CSV | scan.py | That session's signals (may be empty, header only) |
| `data/signals/{YYYY-MM-DD}.json` | JSON | scan.py | Scan metadata: market trend, stocks scanned, stale symbols |
| `data/backtest/trades.csv`, `summary.csv` | CSV | backtest.py | Latest backtest output |
| `data/research/` | Parquet, CSV | research/ scripts | Feature table and search results |

Size with about 1,500 stocks and 10 years of history: about 125 MB, mostly prices.

## External sources

| Source | URL pattern | Used for | Available | If it fails |
|---|---|---|---|---|
| Yahoo Finance | via `yfinance.download`, tickers `{SYMBOL}.NS`, index `^NSEI` | Split- and dividend-adjusted daily OHLCV | Often a day late for NSE stocks | Symbol listed as failed; one single-threaded retry |
| NSE daily report bundle | `nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR{DDMMYY}.zip` (file `mcap*.csv` inside) | Market cap of every listed stock | Evening of each session | Tries today and the 9 days before; falls back to the cached universe |
| NSE bhavcopy | `nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{YYYYMMDD}_F_0000.csv.zip` | Official unadjusted OHLCV for a session | About 18:00 IST | That session is not filled; Yahoo fills it later |
| NSE index lists | `archives.nseindia.com/content/indices/ind_{name}list.csv` | Index members, company names, industries | Always | Names left blank; `index` source falls back to cache |

All NSE requests send a browser User-Agent (`universe.HTTP_HEADERS`). NSE rejects requests without one.

## Key decisions

| Decision | Why | Cost |
|---|---|---|
| End-of-day data only | Swing trades last days to weeks. EOD data is free and enough | Cannot react intraday |
| Yahoo first, NSE bhavcopy to fill the latest days | Yahoo gives adjusted long history in one call; the bhavcopy is official and on time | Two sources can disagree after splits and dividends; handled by the merge check |
| One Parquet file per stock, no database | Simple, fast, inspectable, nothing to run | Whole-file rewrite on each update (fine at this size) |
| Vectorised pandas rules over the full history | The same code serves the daily scan (last row) and the backtest (all rows) | Must avoid look-ahead by shifting "prior" columns |
| Own small simulator instead of a backtest library | Rules are simple; full control of fill and exit assumptions; fast with numpy | Fewer features (no portfolio-level limits) |
| Each trade plan carries its own entry type, validity and time exit | Setups can trade differently (volume surge buys a dip with a limit; old setups use a buy-stop) without the simulator knowing about setups | Saved scans need those columns; old files fall back to buy-stop defaults |
| Original formula chosen on 2017–2022, checked on 2023–2026 | Guards against overfitting the original search | The later volume lookback comparison used both periods and needs fresh forward validation |
| Streamlit for the UI | Python only, no front-end build | Single user, re-runs the script on every interaction |
| Strict TOML config | Every threshold changeable without code; unknown keys raise errors | A new setting needs a dataclass field |
| Tick rounding by NSE price band | Prices can be typed into Kite as shown | Bands are set from a periodic reference price, so stocks right at a band edge may differ |

## Known limits

- **Survivorship bias:** the backtest uses today's stock list for every past year.
- **Yahoo is unofficial:** it can rate-limit, change format or lag. The bhavcopy covers lag only.
- **Bhavcopy prices are unadjusted:** on a split or dividend day they differ from Yahoo's adjusted
  history until the next Yahoo update re-downloads that stock (see `data.merge_history`).
- **Only the latest session is scanned:** days the user skips get prices but no saved scan.
- **No portfolio limits in the backtest:** each stock is simulated on its own; drawdown ignores overlap.
