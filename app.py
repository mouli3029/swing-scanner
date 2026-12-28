"""Web app for the swing scanner. Run: uv run streamlit run app.py"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from swing_scanner.backtest import CLOSED, FILLED, backtest_dir, track_saved_signals
from swing_scanner.config import Account, Config, load_config
from swing_scanner.data import IST, load_prices
from swing_scanner.features import add_indicators
from swing_scanner.pipeline import update_all
from swing_scanner.plan import BUY_STOP, LIMIT, position_size
from swing_scanner.scan import load_scan, run_scan, signal_dates
from swing_scanner.setups import SETUPS, setups_in_label
from swing_scanner.market import market_snapshot, mentioned_symbol, trending_news

CHART_SESSIONS = 130  # about 6 months

st.set_page_config(page_title="Daily NSE scanner", layout="wide", initial_sidebar_state="collapsed")
cfg = load_config()


def sidebar(cfg: Config) -> tuple[Account, list[str], float]:
    with st.sidebar:
        st.header("Position sizing")
        a = cfg.account
        # Bounds widen to include the config value, so an unusual config.toml never breaks the page.
        capital = st.number_input("Capital (₹)", float(min(1_000, a.capital)), None, float(a.capital), 10_000.0)
        risk = st.number_input(
            "Risk per trade (%)",
            float(min(0.1, a.risk_per_trade_pct)), float(max(5, a.risk_per_trade_pct)), float(a.risk_per_trade_pct), 0.1,
        )  # fmt: skip
        max_pos = st.number_input(
            "Max position (% of capital)",
            float(min(1, a.max_position_pct)), float(max(100, a.max_position_pct)), float(a.max_position_pct), 5.0,
        )  # fmt: skip
        st.header("Filters")
        setups = st.multiselect("Setups", SETUPS, default=list(SETUPS))
        min_score = st.slider("Minimum score", 0, 100, 0)
    account = replace(cfg.account, capital=capital, risk_per_trade_pct=risk, max_position_pct=max_pos)
    return account, setups, float(min_score)


def price_chart(symbol: str, entry: float, stop: float, target: float) -> None:
    prices = load_prices(cfg, symbol)
    if prices is None or prices.empty:
        st.warning(f"No stored prices for {symbol}.")
        return
    f = add_indicators(prices, cfg).iloc[-CHART_SESSIONS:]
    x = f.index.strftime("%d %b %y")
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.78, 0.22], vertical_spacing=0.03)
    fig.add_trace(
        go.Candlestick(x=x, open=f["open"], high=f["high"], low=f["low"], close=f["close"], name=symbol),
        row=1, col=1,
    )  # fmt: skip
    for col, name, color in (("ema20", "EMA 20", "#1f77b4"), ("ema50", "EMA 50", "#ff7f0e"), ("sma200", "SMA 200", "#7f7f7f")):
        fig.add_trace(go.Scatter(x=x, y=f[col], name=name, line={"width": 1.2, "color": color}), row=1, col=1)
    for level, label, color in ((target, "Target", "#2ca02c"), (entry, "Entry", "#1f77b4"), (stop, "Stop", "#d62728")):
        fig.add_hline(
            y=level, line_dash="dash", line_color=color, row=1, col=1,
            annotation_text=f"{label} {level:,.2f}", annotation_position="top left",
        )  # fmt: skip
    fig.add_trace(go.Bar(x=x, y=f["volume"], name="Volume", marker_color="#9aa5b1"), row=2, col=1)
    fig.update_layout(
        height=620, xaxis_rangeslider_visible=False, margin={"l": 10, "r": 10, "t": 30, "b": 10},
        legend={"orientation": "h", "y": 1.04},
    )  # fmt: skip
    fig.update_xaxes(type="category", nticks=12)
    st.plotly_chart(fig, width="stretch")


def setups_tab(dates: list[str], account: Account, chosen: list[str], min_score: float) -> None:
    refresh, rescan, date_picker = st.columns([2, 2, 2], vertical_alignment="bottom")
    update = refresh.button("Update prices and scan", type="primary", icon=":material/refresh:", width="stretch")
    stored = rescan.button("Scan stored prices", width="stretch")
    if update or stored:
        try:
            if update:
                with st.spinner("Updating prices from Yahoo Finance and NSE…"):
                    report, _ = update_all(cfg)
                if report.failed:
                    st.warning(f"Yahoo downloads failed for {len(report.failed)} symbols. Check the session date and skipped count.")
            with st.spinner("Checking each stock and saving the scan…"):
                result = run_scan(cfg)
            dates = signal_dates(cfg)
            st.session_state.scan_day = result.date.date().isoformat()
            st.success(f"Scan saved for {result.date:%d %b %Y}.")
        except Exception as err:
            st.error(f"Scan failed. {err}")
    if not dates:
        st.info("Select Update prices and scan to download the first price history. This can take several minutes.")
        return
    day = date_picker.selectbox("Trading session", dates, key="scan_day")
    meta, signals = load_scan(cfg, day)
    if day != dates[0]:
        st.info(f"Viewing a saved scan. The latest saved session is {dates[0]}.")
    elif day < datetime.now(IST).date().isoformat():
        st.info(f"Latest saved session is {day}. Refresh after the market closes. Weekends and holidays show the previous session.")
    wanted = set(chosen)
    signals = signals.loc[signals["setups"].map(lambda label: bool(setups_in_label(label) & wanted)).astype(bool)]
    signals = signals.loc[signals["score"] >= min_score].copy()
    trend = {True: "Above", False: "Below"}.get(meta.get("market_uptrend"), "—")
    metrics = st.columns(4)
    metrics[0].metric("Stocks scanned", f"{meta['scanned']:,}" if "scanned" in meta else "—")
    metrics[1].metric("Matching setups", len(signals))
    metrics[2].metric("Skipped", len(meta.get("stale", [])))
    metrics[3].metric("Nifty vs 50-day SMA", trend)
    if meta.get("stale"):
        with st.expander("Stocks missing this session"):
            st.write(", ".join(meta["stale"]))
    if signals.empty:
        st.info(f"No setups for {day} with the current filters.")
        return

    signals["qty"] = [position_size(e, s, account) for e, s in zip(signals["entry"], signals["stop"])]
    signals["position_value"] = (signals["qty"] * signals["entry"]).round(0)
    signals["max_loss"] = (signals["qty"] * (signals["entry"] - signals["stop"])).round(0)
    # Scans saved before plans had an order type were all buy-stops.
    signals["entry_type"] = signals["entry_type"].map({LIMIT: "Limit", BUY_STOP: "Buy-stop"}).fillna("Buy-stop")
    lookbacks = signals["volume_lookback"].dropna().unique()
    volume_label = f"Vol × {int(lookbacks[0])}d" if len(lookbacks) == 1 else "Vol × avg"

    signals["target_pct"] = 100 * (signals["target"] / signals["entry"] - 1)
    st.subheader("Trade plans")
    st.caption("Prices in ₹. Target and risk percentages use planned entry. Validity and holding limits count trading sessions.")
    st.dataframe(
        signals,
        hide_index=True,
        column_order=[
            "symbol", "close", "entry", "stop", "target", "target_pct", "risk_pct", "qty", "position_value",
            "max_loss", "score", "entry_type", "valid_sessions", "max_hold_days", "gain_pct", "vol_ratio_surge", "setups",
            "rs_rank", "mcap_cr", "industry",
        ],
        column_config={
            "symbol": "Symbol",
            "setups": "Setups",
            "score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%.0f"),
            "close": st.column_config.NumberColumn("Close", format="%.2f"),
            "entry_type": "Order",
            "entry": st.column_config.NumberColumn("Entry", format="%.2f"),
            "valid_sessions": st.column_config.NumberColumn("Valid", format="%d"),
            "max_hold_days": st.column_config.NumberColumn("Exit after", format="%d"),
            "gain_pct": st.column_config.NumberColumn("Day %", format="%.1f"),
            "vol_ratio_surge": st.column_config.NumberColumn(volume_label, format="%.1f"),
            "stop": st.column_config.NumberColumn("Stop", format="%.2f"),
            "target": st.column_config.NumberColumn("Target", format="%.2f"),
            "target_pct": st.column_config.NumberColumn("Target %", format="%.2f"),
            "risk_pct": st.column_config.NumberColumn("Risk %", format="%.2f"),
            "qty": st.column_config.NumberColumn("Qty", format="%d"),
            "position_value": st.column_config.NumberColumn("Value ₹", format="%.0f"),
            "max_loss": st.column_config.NumberColumn("Planned risk ₹", format="%.0f"),
            "rs_rank": st.column_config.NumberColumn("RS rank", format="%.2f"),
            "mcap_cr": st.column_config.NumberColumn("Mcap ₹ Cr", format="%.0f"),
            "industry": "Industry",
        },
    )  # fmt: skip
    if (signals["qty"] == 0).any():
        st.caption("Qty 0 means one share costs more than the max position size allows.")

    st.download_button("Download trade plans", signals.to_csv(index=False).encode("utf-8-sig"),
                       file_name=f"nse-setups-{day}.csv", mime="text/csv", icon=":material/download:")
    symbol = st.selectbox("Chart", signals["symbol"].tolist())
    row = signals[signals["symbol"] == symbol].iloc[0]
    st.markdown(f"**{symbol}** · {row['company']} · {row['setups']}")
    price_chart(symbol, row["entry"], row["stop"], row["target"])


def history_tab(dates: list[str]) -> None:
    if not dates:
        st.info("No saved scans yet.")
        return
    hist = track_saved_signals(cfg)
    if hist.empty:
        st.info("Saved scans had no setups.")
        return
    st.caption("How each saved signal has played out so far, using the same rules as the backtest.")
    closed = hist[hist["status"].isin(CLOSED)]
    cols = st.columns(4)
    cols[0].metric("Signals", len(hist))
    cols[1].metric("Triggered", int(hist["status"].isin(FILLED).sum()))
    cols[2].metric("Closed", len(closed))
    cols[3].metric("Avg R (closed, before costs)", f"{closed['r'].mean():.2f}" if len(closed) else "–")
    st.dataframe(hist, hide_index=True)


def backtest_tab() -> None:
    summary_path, trades_path = backtest_dir(cfg) / "summary.csv", backtest_dir(cfg) / "trades.csv"
    if not summary_path.exists():
        st.info("No backtest yet. Run `uv run swing backtest` in the project folder.")
        return
    st.caption(
        "R is profit in units of the trade's risk, after costs. Results use today's index members for past years, "
        "which flatters them (survivorship bias). Drawdown adds trades one after another and ignores overlap."
    )
    st.dataframe(pd.read_csv(summary_path), hide_index=True)
    trades = pd.read_csv(trades_path, parse_dates=["exit_date"])
    closed = trades[trades["status"].isin(CLOSED)].sort_values("exit_date")
    if not closed.empty:
        st.subheader("Cumulative R by exit date")
        st.line_chart(closed.set_index("exit_date")["r"].cumsum())


def market_tab() -> None:
    st.subheader("Market snapshot")
    refresh = st.button("Refresh market data", type="primary", width="stretch")
    if refresh:
        st.session_state.pop("market_snapshot", None)
        st.session_state.pop("market_news", None)
    if "market_snapshot" not in st.session_state:
        st.info("Click Refresh market data to load the latest quotes and headlines.")
        return
    with st.spinner("Loading market data…"):
        if refresh:
            st.session_state.market_snapshot = market_snapshot()
        snapshot = st.session_state.market_snapshot
    if snapshot["value"].notna().any():
        cols = st.columns(3)
        for i, row in snapshot.iterrows():
            with cols[i % 3]:
                if pd.isna(row["value"]):
                    st.metric(row["name"], "Unavailable")
                    continue
                delta = f"{row['change_pct']:+.2f}%"
                st.metric(row["name"], f"{row['value']:,.2f}", delta)
                stamp = pd.Timestamp(row["timestamp"]).strftime("%d %b %Y %H:%M") if row["timestamp"] is not None else "last close"
                st.caption(f"{stamp} · {'intraday' if row['live'] else 'previous close'}")
    else:
        st.warning("Market data is temporarily unavailable. Try Refresh market data again.")

    st.subheader("Trending India-market news")
    try:
        if "market_news" not in st.session_state:
            st.session_state.market_news = trending_news()
        news = st.session_state.market_news
        moves = {r["name"].upper(): r["change_pct"] for _, r in snapshot.iterrows() if pd.notna(r["change_pct"])}
        for item in news:
            symbol = mentioned_symbol(item["title"])
            badge = ""
            if symbol and symbol in moves:
                badge = f"  `{moves[symbol]:+.2f}%`"
            st.markdown(f"[{item['title']}]({item['link']}){badge}")
            st.caption(f"{item['source']} · {item['published']}")
    except Exception as err:
        st.warning(f"News is temporarily unavailable: {err}")


account, chosen, min_score = sidebar(cfg)
st.title("Daily NSE scanner")
v = cfg.volume_surge
st.caption(f"Volume surge  ·  Buy {v.pullback_pct:g}% below close  ·  Stop {cfg.plan.stop_loss_pct:g}% below entry  ·  "
           f"Target +{v.target_atr:g} ATR  ·  Valid for {v.valid_sessions} sessions  ·  Hold up to {v.max_hold_days} sessions")
dates = signal_dates(cfg)
# Run one stored-data scan when the hosted page is first opened. Streamlit
# reruns this script on interactions, so the session flag prevents duplicate
# scans during the same visit.
if dates and not st.session_state.get("initial_scan_complete"):
    with st.spinner("Running the latest scan…"):
        try:
            run_scan(cfg)
            dates = signal_dates(cfg)
            st.session_state.initial_scan_complete = True
        except Exception as err:
            st.warning(f"Automatic scan failed. Use 'Scan stored prices' to retry. {err}")
tab_setups, tab_history, tab_backtest, tab_market = st.tabs(["Daily scan", "Signal history", "Backtest", "Market & news"])
with tab_setups:
    setups_tab(dates, account, chosen, min_score)
with tab_history:
    history_tab(signal_dates(cfg))
with tab_backtest:
    backtest_tab()
with tab_market:
    market_tab()
