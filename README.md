# NSE Swing Scanner

After the market closes, the scanner checks NSE stocks for a high-volume breakout. It shows a limit entry, stop, target, time exit and share count for each qualifying stock. You review the chart and place any orders manually in Zerodha Kite.

[Trading formula](docs/FORMULA.md) · [Strategy comparisons](docs/FORMULA_RESEARCH.md) · [Configuration](config.toml)

## Quick start

Install Git and [uv](https://docs.astral.sh/uv/). With access to this private repository, run the following commands. If you already have a checkout, start with `uv sync` in the project root.

```sh
git clone https://github.com/mouli3029/swing-scanner.git
cd swing-scanner
uv sync --locked
uv run swing daily
uv run swing backtest
uv run streamlit run app.py
```

### Host the scanner

GitHub Pages is static hosting and cannot run this Python scanner or download
market data. The supported hosted option is Streamlit Community Cloud.

1. Open [share.streamlit.io](https://share.streamlit.io) and sign in with the
   GitHub account that owns `mouli3029/swing-scanner`.
2. Create an app from the private repository, branch `main`, with main file
   `app.py`.
3. Deploy. Streamlit installs the dependencies from `requirements.txt`.

When stored price data is present, opening the page runs one fresh scan and
shows a loader while it works. A new hosted instance has no generated `data/`
folder because that folder is intentionally excluded from Git. Use **Update
prices and scan** once after the first deployment to download the initial price
history. Subsequent page opens scan the stored history. Hosted instances can
restart, so treat generated data as a cache rather than permanent storage.

Open [localhost:8501](http://localhost:8501). **Daily scan** shows the latest scan, **Signal history** tracks saved signals, and **Backtest** shows the last simulation. Press Ctrl+C to stop the dashboard.

The first daily run downloads up to ten years of prices from Yahoo Finance and fills recent gaps from NSE daily reports. Allow several minutes and an internet connection. Generated files stay in `data/` on your machine.

## Daily use

On macOS, double-click `Daily Scanner.command` after setup to open [the daily page](http://127.0.0.1:8517). Keep its Terminal window open while using the app. Press Ctrl+C there to stop it.

Select **Update prices and scan** after 18:00 IST to run the same workflow as `uv run swing daily`. Check the trading session and skipped count before using the list. **Scan stored prices** reapplies the current settings to cached prices. Use the sidebar to change position sizing or filters and **Download trade plans** to save the visible rows as CSV.

Each scan saves only the latest session. Running it again for the same session replaces that scan.

| Command | Purpose |
|---|---|
| `uv run swing update` | Refresh the price history |
| `uv run swing scan` | Apply the rules to stored prices |
| `uv run swing backtest --start 2020-01-01` | Simulate signals from a chosen date |
| `uv run pytest` | Run the offline tests |

## Settings

All settings are in [config.toml](config.toml): capital, risk per trade, the stock list, and every
setup threshold. Unknown keys are rejected, so typos fail loudly. The web app's sidebar overrides
capital and risk for sizing without editing the file.

The stock list comes from the market cap file in NSE's daily report bundle (EQ and BE series;
REITs, InvITs and SME stocks are left out). It is refreshed weekly, or with `swing update --full`.
To scan an index instead, set `source = "index"` and `index = "nifty500"` (or any NSE index list).
Stocks listed for less than about 200 sessions never signal, because the trend filter needs the
200-day average.

## Balanced volume surge formula

All conditions must hold at the close. The default universe starts at ₹1,000 crore market capitalisation.

| Check | Rule |
|---|---|
| Trend | Close and 50-day EMA both exceed the 200-day SMA |
| Liquidity | Price ≥ ₹50 and 20-session average traded value ≥ ₹10 crore |
| Volume | At least 5× the average of the previous 40 sessions |
| Momentum | Gain ≥ 6% over the previous close and close in the top 30% of the daily range |
| Breakout | Close above the previous 52-week high |
| Volatility | 14-session average true range (ATR) ≤ 6% of the close |

The limit entry is 6% below the signal close and expires after five trading sessions. Every setup uses a stop 2.5% below planned entry (rounded down to a tick) and the target is 1.4 ATR above entry. The time exit is the close of the 20th session including the fill day. The default ₹2,00,000 account budgets up to 1% risk per trade, with a 25% position cap.

The historical simulation through 11 December 2026 produced **964 closed trades, 34.3% wins and +0.158R per trade** after costs. R measures the result in units of trade risk. Both historical periods informed strategy selection. See the [formula and assumptions](docs/FORMULA.md) for calculation details.

Prices are rounded to NSE's tick size for the price band (₹0.01 below ₹250, ₹0.05 to ₹1,000,
₹0.10 to ₹5,000, and so on), so they can be typed into Kite.

The older breakout, momentum pullback and candle-at-support setups are still available. They lost
money after costs in the backtest, so they are off. Turn them on with
`[setups] enabled = [...]` in `config.toml`. Their plan is a buy-stop above the signal day's high;
see [docs/LLD.md](docs/LLD.md) §6–7.

## Backtest

`swing backtest` simulates every past signal of the enabled setups with each signal's own trade plan.
- It holds one trade per stock at a time and subtracts 0.25% round-trip costs.
- When a day touches both the stop and the target, it assumes the stop came first.
- Limit buys fill only if the price trades 0.1% below the limit.

The results flatter the rules in one way. They use today's stock list for past years, so stocks
that fell below ₹1,000 Cr or were delisted are missing (survivorship bias). Paper trade with the
app's Signal history tab before risking money.

## Files

The trading formula: [FORMULA.md](docs/FORMULA.md). Design docs: [ARCHITECTURE.md](docs/ARCHITECTURE.md) (parts, storage, decisions),
[HLD.md](docs/HLD.md) (flows, data contracts, errors) and [LLD.md](docs/LLD.md) (functions,
columns, formulas, change recipes). Coding agents start at [AGENTS.md](AGENTS.md).

| Path | What |
|---|---|
| `src/swing_scanner/data.py` | Yahoo download, incremental updates, split re-download |
| `src/swing_scanner/bhavcopy.py` | NSE bhavcopy fill for sessions Yahoo has not published |
| `src/swing_scanner/features.py`, `indicators.py`, `patterns.py` | Indicators, relative strength, candlestick patterns |
| `src/swing_scanner/setups.py`, `plan.py` | Setup rules, entry/stop/target and sizing |
| `src/swing_scanner/scan.py`, `backtest.py` | Daily scan, backtest and signal tracking |
| `app.py` | Streamlit web app |
| `research/` | Scripts behind the formula search in FORMULA.md (own fast simulator) |
| `data/` | Downloaded prices, saved scans, backtest output (not in git) |
