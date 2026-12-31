# NSE Swing Scanner

After the market closes, the scanner checks NSE stocks for a high-volume breakout. It shows a limit entry, stop, target, time exit and share count for each qualifying stock. You review the chart and place any orders manually in Zerodha Kite.

[Trading formula](docs/FORMULA.md) · [Strategy comparisons](docs/FORMULA_RESEARCH.md) · [Configuration](config.toml)

## Swing Desk dashboard

The dashboard uses React, Vite and FastAPI. The Python scanner and CLI remain available. The Streamlit app has been removed.

```sh
uv sync --locked
npm ci --prefix frontend
uv run uvicorn swing_scanner.api:app --reload --port 8000
```

In another terminal run `npm run dev --prefix frontend` and open `http://localhost:5173`.
For local Kite login set `COOKIE_SECURE=false`, `FRONTEND_ORIGIN=http://localhost:5173`, `KITE_API_KEY` and `KITE_API_SECRET` in your server environment. Register the backend callback URL with Kite. Keep secrets out of Git.

### Hosting

For GitHub Pages + Railway + Neon, deploy this repository as a Railway service
using `railway.json`. Set `DATABASE_URL`, `KITE_API_KEY`, `KITE_API_SECRET`,
`DASHBOARD_PASSWORD` to a long unique password,
`FRONTEND_ORIGIN=https://mouli3029.github.io` and
`FRONTEND_URL=https://mouli3029.github.io/swing-scanner/` in Railway variables.
Register `https://YOUR-RAILWAY-HOST/api/zerodha/callback` as the Kite redirect URL.
Generate a public HTTPS domain for the Railway service.

In GitHub repository settings, select **Pages → GitHub Actions** as the source.
Set the repository Actions variable `VITE_API_BASE` to the Railway HTTPS origin
and run the **Deploy dashboard to GitHub Pages** workflow. Private repository
Pages availability depends on your GitHub plan. The published frontend is public.
Kite uses a short-lived one-time handoff and a server-side session, with the
dashboard session kept in browser session storage. Restarting Railway requires
reconnecting Kite. Railway requires `DASHBOARD_PASSWORD` for scan, history and
portfolio endpoints. Enter it in the dashboard when opening the page.

Both `render.yaml` and `railway.json` build the React app and serve it from FastAPI on one origin. Set `FRONTEND_ORIGIN` to the deployed HTTPS origin and register `https://YOUR-HOST/api/zerodha/callback` in the Kite developer console. Set Kite credentials as server environment secrets. Login sessions are held in memory and require reconnecting after restarts. Kite tokens expire daily.

Render offers free web services with idle sleep and an ephemeral filesystem. Railway offers a free plan with a monthly resource allowance and sleeping services. See [Render free services](https://render.com/docs/free) and [Railway pricing](https://docs.railway.com/pricing). Large scans may exceed free memory or runtime allowances. For durable 100-session history configure persistent storage and set `SWING_DATA_DIR` to its mounted directory. Free instances may lack persistent disks. The initial price download can take minutes.

Portfolio news matches the public market feed locally against holdings. Headlines are rated using keywords and may be neutral or misclassified. The feed may miss relevant stories. No holding symbols are sent to the news provider.

### Scan storage

Dashboard scans download two years of prices into a temporary directory, calculate signals, save plans and scan metadata in `desk.sqlite3`, then remove the temporary directory. The two-year window supplies the indicator lookbacks, although EMA values can differ slightly from the ten-year CLI calculation. The CLI research workflow still uses its configured price cache.

The database keeps the latest 100 scan sessions. Backtest also shows permanent monthly simulated win/loss records, grouped by exit month and calculated after configured transaction costs. Completed results survive scan pruning, and unresolved older plans continue tracking outside the visible history. Monthly averages are per-trade statistics, not portfolio returns. Previously deleted outcomes cannot be reconstructed automatically. **Backtest → Refresh outcomes** downloads daily bars for unresolved plans and records simulated fills, stops, targets and time exits. A latest quote alone cannot establish whether a stop or target was touched earlier. Current-day incomplete bars are excluded, so outcomes update after the daily bar is finalized. When both levels are touched in one daily bar, the simulation assumes the stop came first.

Set `SWING_DATA_DIR` to a persistent volume directory on the host. SQLite files on an ephemeral filesystem disappear on restart. Existing CSV scan plans are imported when the database is first opened, and the original files are left in place.

### Neon PostgreSQL

Create a project at [Neon](https://console.neon.tech/), then copy its PostgreSQL connection string from the Connect dialog. Set `DATABASE_URL` in the Render or Railway service's secret environment variables. Use the URL supplied by Neon with SSL enabled. The dashboard automatically uses PostgreSQL when this variable is set and uses local SQLite when it is absent. Never commit the connection string.

To copy an existing local SQLite ledger, set `DATABASE_URL` securely in your local environment and run the following from the project root.

```sh
uv run python -m swing_scanner.migrate_ledger data/desk.sqlite3
```

The import preserves existing destination rows and leaves the source file untouched. PostgreSQL stores only scan plans and outcomes. Temporary price downloads still use local scratch space during each scan.

## CLI and historical research

Install Git and [uv](https://docs.astral.sh/uv/). With access to this private repository, run the following commands. If you already have a checkout, start with `uv sync` in the project root.

```sh
git clone https://github.com/mouli3029/swing-scanner.git
cd swing-scanner
uv sync --locked
uv run swing daily
uv run swing backtest
```

The first daily run can download ten years of prices and take several minutes.
Use **Daily scan → Update and scan** after the close. The latest 100 saved sessions appear in Backtest.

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

## Dashboard frontend development

The React dashboard in `frontend/` uses strict TypeScript. The existing Python
API and trading engine remain separate.

```sh
cd frontend
npm ci
npm run dev
npm run check    # Type checking, unit tests and formatting
npm run format   # Format source code
npm run build    # Type check and build production assets
```

Use Node.js 22.18 or later to run the TypeScript unit tests. API contracts live in
`src/types.ts`, HTTP transport in `src/api.ts`, and pure portfolio and chart
calculations in `src/data.ts` and `src/chartData.ts`. React views and shared
components use `.tsx` files. Vite builds the source for deployment; the repository
stores readable source rather than generated bundles.
