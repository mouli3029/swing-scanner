# Swing scanner: guide for coding agents

End-of-day swing trade scanner for NSE stocks: a Python 3.12 package (`src/swing_scanner/`), a CLI
(`swing`) and a Streamlit app (`app.py`). It downloads daily prices, finds volume surge setups
(older breakout, momentum and candlestick setups are off by default), and shows entry, stop, target,
time exit and quantity. The trading rules and their backtest are in [docs/FORMULA.md](docs/FORMULA.md). Orders are placed by hand in
Zerodha; this code never places orders.

## Read first

Read only what your task needs:

| Task | Read |
|---|---|
| Any change | this file, then the matching recipe in [docs/LLD.md §16](docs/LLD.md#16-change-recipes) |
| Change an existing threshold | [LLD §2](docs/LLD.md#2-configpy-settings), then edit `config.toml` only |
| Add a new setting or on/off switch | [LLD R10](docs/LLD.md#r10-add-a-setting), plus [R2](docs/LLD.md#r2-change-a-setup-rule) for using it in a rule |
| Change or add a setup, pattern, indicator or score | [LLD §4–6](docs/LLD.md#4-patternspy) (patterns, feature columns, rules and score) |
| Change entry, stop, target or sizing | [LLD §7](docs/LLD.md#7-planpy-trade-plan) |
| Change backtest exits or stats | [LLD §9](docs/LLD.md#9-backtestpy) |
| Change downloads, the stock list or storage | [LLD §10–12](docs/LLD.md#10-datapy-prices), [HLD §1.1](docs/HLD.md#11-daily-update-swing-update-first-half-of-swing-daily-app-button) |
| Change the web app | [LLD §14](docs/LLD.md#14-apppy) |
| Understand or change the trading formula itself | [docs/FORMULA.md](docs/FORMULA.md), then `research/` to re-run the search |
| Understand the whole system | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), then [docs/HLD.md](docs/HLD.md) |

## Commands

Run from the project root.

```sh
uv sync                        # install
uv run pytest                  # all tests, < 1 s, no network
uv run swing backtest          # backtest stored data (~11 s), overwrites data/backtest/
uv run swing scan              # re-scan stored data (~10 s), overwrites the latest saved scan
uv run streamlit run app.py    # web app
uv run swing daily             # downloads from Yahoo and NSE (~2 min). Not needed for code changes
```

`scan` and `backtest` use stored prices, but they re-fetch the stock list from NSE once the cached
list is 7 or more days old. If NSE is unreachable they fall back to the cache.

## Rules

1. Do only what the task asks. No drive-by refactors, renames or new dependencies.
2. `indicators`, `patterns`, `features`, `setups`, `plan`, `scan.scan_features` and the simulation
   functions in `backtest` must not read files or call the network.
3. No look-ahead: a value on row *t* uses rows ≤ *t* only. Never `shift(-n)`. Columns about the
   days before today use `.shift(1)`.
4. No new hard-coded thresholds in rule code. Add a setting instead ([LLD R10](docs/LLD.md#r10-add-a-setting)).
5. Units: `_pct` is percent (1.0 = 1%), `_cr` is rupees crore, prices are rupees.
6. Every behaviour change gets a test in `tests/`. Tests use synthetic data from
   `tests/conftest.py` and never use the network.
7. Do not edit or commit anything in `data/`; it is generated.
8. When you change a column, formula, setting, file format or public function, update the matching
   table in `docs/LLD.md` in the same change.
9. Use `width="stretch"` in Streamlit calls, not `use_container_width`. With pandas 3, use `.loc`
   for assignment; chained assignment does nothing.

## Definition of done

1. `uv run pytest` passes.
2. If you changed a rule, the score, the trade plan or exits, follow the backtest comparison at the
   top of [LLD §16](docs/LLD.md#16-change-recipes): baseline before editing, compare after, and
   re-run with the final `config.toml`. Report the `all` row and every `setup:` row, before and
   after. Rows of setups you did not touch can move too.
3. The docs tables you touched are updated.
4. In the final message, list the files changed, the tests added, and the backtest numbers if any.
