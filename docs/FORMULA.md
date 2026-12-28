# Trading formula: volume surge, then buy the dip

This is the default setup (`volume_surge`). It replaced the earlier breakout, momentum and candle
setups, which lost money after costs in the backtest. They are still in the code, switched off.

Numbers below come from data up to 11 Dec 2026, about 1,500 NSE stocks above ₹1,000 Cr market
cap, and 0.25% round-trip costs. They change as new data arrives; see [Reproduce](#reproduce).

## The formula

Check after the close. A stock is a signal when all six are true:

| # | Condition | In numbers |
|---|---|---|
| 1 | Long-term uptrend, liquid | close > SMA(200), EMA(50) > SMA(200), close ≥ ₹50, 20-day average of close × volume ≥ ₹10 Cr |
| 2 | Sudden volume spike | volume ≥ 5 × average volume of the previous 40 sessions |
| 3 | Big up day | close ≥ 6% above the previous close |
| 4 | Strong close | (close − low) / (high − low) ≥ 0.70 |
| 5 | New 52-week high | close > highest high of the previous 252 sessions (minimum 200) |
| 6 | Volatility | 100 × ATR(14) / close ≤ 6 |

Trade plan:

| | Rule |
|---|---|
| Entry | Limit buy at close × 0.94 (6% below the signal day's close). If it hasn't filled within 5 sessions, cancel it and skip the trade |
| Stop | entry × 0.975, rounded down to a tick |
| Target | entry + 1.4 × ATR(14) using the signal day’s ATR |
| Time exit | Sell at the close of the 20th session in the trade if neither has been hit |
| Size | Risk 1% of capital: qty = capital × 1% ÷ (entry − stop), at most 25% of capital in one stock |

The same thing as a formula:

```
signal = close > SMA200  and  EMA50 > SMA200  and  close >= 50  and  mean20(close × volume) >= 10 Cr
         and volume >= 5 × mean(volume of the previous 40 sessions)
         and close  >= 1.06 × previous close
         and ATR14 <= 0.06 × close
         and (close − low) / (high − low) >= 0.70
         and close  >  max(high of the previous 252 sessions)

entry  = close × 0.94            limit buy, cancel after 5 sessions
stop   = entry × 0.975
target = entry + 1.4 × ATR14
exit   = stop, target, or the close of session 20
```

The fill session counts as session one. The stop uses the planned entry across all setups. Actual fills and gaps can change the realised loss.
The package rounds prices to the applicable tick and rounds the share count down.

## Backtest results

The balanced formula uses a 6% gain threshold, a 6% ATR cap and a 20-session holding limit.
The package backtest used the same rules as the scanner and a 0.25% round-trip cost.

| Signal period | Closed trades | Win rate | Average R | Profit factor | Total R | Max drawdown |
|---|---:|---:|---:|---:|---:|---:|
| 2017–2022 | 398 | 36.4% | +0.264 | 1.37 | 105.2 | 17.2R |
| 2023–11 Dec 2026 | 566 | 32.9% | +0.084 | 1.11 | 47.5 | 48.7R |
| All | 964 | 34.3% | +0.158 | 1.22 | 152.7 | 48.7R |

With the stop fixed at 2.5%, the previous 3% entry dip and 1.5 ATR target produced 1,715 closed
trades, 32.1% wins, +0.074R per trade, 127.6R total and 108R drawdown. The comparison covered
10 dips (1–10%) and 21 targets (11 ATR multiples and 10 percentages), followed by 33 combinations
around 5.5–6.5% dips. All variants retained the five-session entry window and 20-session time exit.

The 6% dip and 1.4 ATR target improved win rate and average R in both periods versus the previous
plan. The fill rate dropped from 67.0% to 36.9%. A 1.25 ATR target at the same dip won 36.8% overall
but averaged only +0.035R in the later period. A 2 ATR target averaged +0.220R overall but won 27.8%.
The chosen settings balance win rate, average R and drawdown. No tested combination with at least
50% wins earned a positive mean percentage return after costs over the full period.

The earlier 2 ATR stop produced 1,690 closed trades, 65.3% wins and +0.141R per trade.
The fixed stop run also corrects the cost calculation for immediate exits on fills at or below
the stop. Those trades incur fees measured against planned risk.

Both periods informed selection. The simulator uses today's stocks for past years and treats each
stock independently. Drawdown sums trades by exit date and ignores overlapping capital requirements.
See [the comparison study](FORMULA_RESEARCH.md) for cost sensitivity and alternatives.

## Historical baseline before the balanced update

The following results, yearly breakdown, trade statistics and caveats describe the earlier
40-session rule with a 5% gain threshold, unrestricted ATR and a 15-session hold.
The original research simulator used 50 sessions where indicated below.

| Period | Trades | Win rate | Avg R per trade | Profit factor | Max drawdown |
|---|---|---|---|---|---|
| 2017–2022 | 709 | 62.9% | +0.114 | 1.34 | 20.1R |
| 2023–Dec 2026 | 1,100 | 63.8% | +0.129 | 1.40 | 17.2R |
| All | 1,809 | 63.5% | +0.123 | 1.38 | 21.2R |

Both periods were inspected to select the updated 40-session volume lookback. The later period
was held out during the original 50-session formula search, and the updated rule needs fresh forward validation.

R is profit measured in units of the trade's risk, after costs.

**What a trade looks like:**
- The average stop distance is 8.6% of the actual fill price, because these are volatile stocks.
- The average result is +1.33% per trade before costs.
- The median holding time is 5 sessions.

**How trades end:**

| Exit | Share of trades | Average R |
|---|---|---|
| Target | 60% | +0.74R |
| Stop | 29% | −1.04R |
| Time | 11% | −0.22R |

A third of signals never fill, because the dip doesn't come. That is expected; those are the
stocks that kept running.

**In money,** with ₹2,00,000 capital and 1% risk (₹2,000 per trade), +0.123R is about +₹246 per
trade on average.

### By year

| Year | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|
| Trades | 44 | 37 | 18 | 76 | 378 | 156 | 300 | 433 | 120 | 247 |
| Win rate % | 63.6 | 64.9 | 55.6 | 73.7 | 64.8 | 53.2 | 67.3 | 61.2 | 65.0 | 63.6 |
| Avg R | +0.18 | +0.14 | −0.11 | +0.25 | +0.15 | −0.05 | +0.21 | +0.08 | +0.14 | +0.11 |

Two of the ten years lost money: 2019 and 2022. The number of signals swings with the market,
from 18 trades in 2019 to 433 in 2024.

### Before and after

Results after costs, for 2017 to Dec 2026, on the same stocks:

| Setup | Win rate | Avg R |
|---|---|---|
| Old breakout | 37.7% | −0.048 |
| Old momentum pullback | 37.7% | −0.025 |
| Old candle at support | 32.4% | −0.182 |
| Volume surge + dip buy (previous 50 sessions) | 62.9% | +0.114 |
| **Volume surge + dip buy (previous 40 sessions)** | **63.5%** | **+0.123** |

### Volume lookback and short-term trend comparison

The original search varied the volume multiple and kept the 50-session window fixed. The later
package backtest compared 12 rolling windows from 5 to 200 sessions using a 5× trigger, with the
same stock list, signal conditions, trade plans and costs. Selected results:

| Volume lookback | Trades | Win rate | Avg R | Profit factor | Total R | Max drawdown |
|---|---|---|---|---|---|---|
| 10 | 1,515 | 63.8% | +0.123 | 1.38 | 186.4 | 15.1R |
| 20 | 1,644 | 63.3% | +0.119 | 1.36 | 196.2 | 17.8R |
| **40** | **1,809** | **63.5%** | **+0.123** | **1.38** | **223.3** | **21.2R** |
| 50 | 1,883 | 62.9% | +0.114 | 1.34 | 215.2 | 22.6R |
| 100 | 2,103 | 63.2% | +0.117 | 1.35 | 246.4 | 26.0R |

The 40-session window improved per-trade results, total R and drawdown versus 50 sessions, while
preserving most of the trading opportunities. The 10-session window had lower drawdown and fewer trades.
At 40 sessions, requiring price above EMA20 gave identical signals. Also requiring EMA20 above EMA50
gave 1,806 closed trades, a 63.5% win rate, +0.124R per trade, 1.38 profit factor and 20.7R drawdown.
The extra filter is omitted because the improvement is marginal.

See [FORMULA_RESEARCH.md](FORMULA_RESEARCH.md) for the subsequent entry, exit and signal filter sensitivity study,
including the candidate formulas for higher win rates.

### Limitations of the earlier backtest

1. **Most of the win rate comes from the exits, not the signal.** The dip entry with a target
   smaller than the stop wins about 60% of the time on *any* stock in an uptrend (see the next
   table, from the original 50-session research). The original volume surge adds about 2–3 points of win rate and +0.03 to +0.05R per trade on top.
   That is a real but small edge.
2. **The margin of safety is thin.** Across all exits, a winning trade averages +0.71R and a losing
   one −0.90R, so the break-even win rate is 56%. The backtest shows 63.5%. A drop of roughly 7 points in live
   trading would wipe out the profit.
3. **Survivorship bias flatters the result.** The stock list is today's stocks above ₹1,000 Cr.
   Small caps that surged and then collapsed or were delisted are missing from the past years.
4. **Not every trade can be taken.** At 1% risk and a 9.0% average planned stop, each position is about 11% of
   capital, so about 9 fit at once. In busy months the backtest had up to 36 trades open together
   (median 3). The backtest does not model this limit.
5. **Limit fills are modelled cautiously but not perfectly.** A fill needs the price to trade 0.1%
   below the limit. On the fill day, the target counts only if the stock closes above it. Partial
   fills are not modelled.
6. **Costs matter.** At 0.5% round trip, the average falls to +0.094R. At 0.75%, it falls to +0.065R.
7. **Expect losing streaks.** The longest run of losses in the backtest was 14 trades in a row.

Paper trade it for a month or two with the app's Signal history tab before using real money.

## What each part adds

The original research simulator changes one thing at a time against the 50-session formula
(`research/exp8_compare.py`):

| Change | 2017–22 win | 2017–22 avg R | 2023–26 win | 2023–26 avg R |
|---|---|---|---|---|
| **Chosen formula** | **62.6%** | **+0.112** | **63.7%** | **+0.121** |
| Signal: any uptrend day (no volume or price condition) | 60.1% | +0.068 | 61.2% | +0.088 |
| Signal: 20-day-high breakout, no volume condition | 60.3% | +0.062 | 60.9% | +0.071 |
| Signal: volume ≥ 5× only | 57.3% | +0.025 | 59.5% | +0.059 |
| Signal: old breakout rule | 59.5% | +0.036 | 57.6% | +0.009 |
| Signal: pocket pivot (up-day volume above the largest down-day volume of 10 days) | 56.1% | −0.010 | 54.7% | −0.028 |
| Add: Nifty above its 50-day average | 60.5% | +0.075 | 63.5% | +0.116 |
| Add: relative strength rank ≥ 0.8 | 60.7% | +0.075 | 63.0% | +0.112 |
| Entry: buy-stop above the signal day's high | 52.1% | −0.091 | 54.9% | −0.047 |
| Entry: next day's open | 53.9% | −0.053 | 57.2% | −0.001 |
| Target 4 ATR (= 2R) | 45.2% | +0.073 | 48.3% | +0.153 |
| Target 2 ATR (= 1R) | 54.1% | +0.087 | 57.5% | +0.153 |
| Target 1 ATR (= 0.5R) | 69.3% | +0.045 | 72.5% | +0.080 |

What the table shows:
- **Entry.** Buying the dip instead of chasing is the single biggest improvement. Buying above the
  surge day's high (the old style) or at the next open loses money.
- **Market and relative strength filters.** Neither helped on 2017–2022, so they are off.
- **Target.** A larger target makes more per trade in the recent years (+0.153R with a 1R target)
  but wins less than 60% of the time. The default follows your 60% requirement. If you care more
  about total profit than win rate, set `target_atr = 2.0` and judge it in paper trading.

## How it was found

1. **Measured the old setups:** all lost money after costs (the "Before and after" table).
2. **Added volume surge signals with the old buy-stop entry:** they also lost money, with a 36–38%
   win rate.
3. **Searched in two stages**, choosing only on 2017–2022 data:
   - **Stage 1, entries and exits:** 144 combinations of pullback 2–5%, order validity 3 or 5
     sessions, stop 2–3 ATR, target 1–2 ATR and holding limit 10 or 15 sessions.
   - **Stage 2, signal:** 144 combinations of volume multiple 2/3/5, minimum gain 2/3/5%, 20-day or
     52-week high, relative strength floor, and market filter on or off.
   - **Selection rule:** among combinations with a win rate of at least 60% and at least 300
     trades in 2017–2022, take the highest average R. The 2023–2026 results were only looked at
     afterwards.
4. **Checked the neighbourhood:** 243 combinations around the choice (volume 4–6×, gain 4–6%,
   pullback 2–4%, stop 1.75–2.25 ATR, target 1.25–1.75 ATR).
   - All 243 made money in both periods.
   - Median average R: +0.089 in 2017–22 and +0.117 in 2023–26.
   - Win rate of at least 60%: 63% of the combinations in 2017–22 and 83% in 2023–26.

   So the result doesn't hinge on the exact numbers.
5. **Checked controls:** random uptrend days, any up day and any volume spike. They are in the table
   above and in `research/exp3_controls.py`.
6. **Checked the forward returns** (`research/exp4_excess.py`). Over 10 and 20 sessions, volume
   surge stocks beat the average uptrend stock on the same day by only about 0.3% in 2023–26, and
   by about 0% in 2017–22. The stronger effect in that test is relative strength: stocks in the top
   10% outperformed on both periods. This is why point 1 of "Read this before trading it" says the
   edge is small.
7. **Rechecked the lookback and EMA20.** The packaged backtest compared 5–200 prior volume sessions
   and four trend-filter combinations using both historical periods. The resulting 40-session rule
   became the baseline for the balanced update, with the original 50/200 trend filter retained.

## Settings

All of this lives in `config.toml`:

```toml
[setups]
enabled = ["volume_surge"]   # add "breakout", "momentum", "candle" to bring the old setups back

[volume_surge]
volume_lookback = 40
volume_multiple = 5
min_gain_pct = 6
max_atr_pct = 6
close_in_top_pct = 30
require_52w_high = true
pullback_pct = 6
valid_sessions = 5
target_atr = 1.4
max_hold_days = 20

[plan]
stop_loss_pct = 2.5
```

The old setups keep their own plan (`[plan]`, plus `[backtest] max_hold_days`). When a stock matches
several enabled setups, `volume_surge` takes priority and its plan is used.

## Reproduce

```sh
uv run swing backtest                      # the "Backtest results" numbers (writes data/backtest/)
uv run python research/build_panel.py      # one feature table for the research scripts (~10 s)
uv run python research/exp5_search.py      # the two-stage search
uv run python research/exp6_robust.py      # by year, costs, neighbourhood, by universe
uv run python research/exp8_compare.py     # "What each part adds"
uv run python research/final_stats.py      # trade shape, years, concurrency, streaks
```

The original search scripts keep the 50-session volume window for reproducibility. They use their
own faster simulator (`research/engine2.py`), which measures stop
and target from the actual fill. The package backtest measures them from the planned limit price.
`research/exp7_fixed.py` shows the difference is small: on 2017–22, 62.2% against 62.6%, and
+0.109R against +0.112R.
