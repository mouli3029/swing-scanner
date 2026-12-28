# Volume surge formula research

**This study predates the [fixed 2.5% stop](FORMULA.md).** Throughout this historical study, “Current” refers to the earlier 5% gain, 15-session baseline.

Research using the stored prices for 1,512 NSE stocks in the market-cap universe, through 11 December
2026. The current strategy uses a 40-session volume average and a 5× trigger.

## Method

- The stock list and prices were held fixed for every comparison. No prices were downloaded.
- The 2017–2022 and 2023–2026 periods are grouped by signal date. Only closed trades contribute to
  win rate, average R, profit factor and total R. Signal counts and fill rates also include pending
  and unfilled orders.
- Trade plans use the package's NSE tick rounding, ATR, limit trade-through, gap and same-candle
  assumptions, time exits and one-open-trade-per-stock rule. Costs are 0.25% per round trip unless
  stated otherwise.
- The broad study tested 216 scenarios, including one-at-a-time changes, a grid of 2–5% entry dips,
  1.5–3 ATR stops and 0.75–2 ATR targets, and 20 combinations selected from the earlier period.
  A further 42 follow-up comparisons explored holding period, order validity, minimum gain,
  volatility and selective candidates. Some follow-up scenarios repeat earlier comparisons.
- The research simulation matched the current package backtest trade by trade. The final candidates
  were also rerun through the ordinary package backtest and checked at higher transaction costs.

R is the profit or loss divided by initial filled-trade risk. Profit factor is the sum of positive R
divided by the magnitude of negative R. Drawdown adds trade R by exit date, without modelling the
capital required for overlapping positions.

## Current configuration

| Metric | Previous 50-session lookback | Current 40-session lookback |
|---|---:|---:|
| Signals | 2,826 | 2,743 |
| Closed trades | 1,883 | 1,809 |
| Win rate | 62.9% | 63.5% |
| Average R | +0.114 | +0.123 |
| Profit factor | 1.34 | 1.38 |
| Total R | 215.2 | 223.3 |
| Drawdown | 22.6R | 21.2R |

The 40-session lookback is now the default. The EMA50/SMA200 trend confirmation remains in place.
Price above EMA20 was satisfied by every qualifying signal, and adding EMA20 above EMA50 had only
a marginal effect. See [FORMULA.md](FORMULA.md) for the volume-lookback comparison and current rules.

## What to change first

### Entry and exit sensitivity

Each row below changes a single setting from the current 40-session baseline.

| Change | Trades | Win rate | Avg R | Profit factor | Total R | Max drawdown |
|---|---:|---:|---:|---:|---:|---:|
| Current | 1,809 | 63.5% | +0.123 | 1.38 | 223.3 | 21.2R |
| Target 0.75 ATR | 1,832 | 76.7% | +0.048 | 1.21 | 88.8 | 20.2R |
| Target 1.00 ATR | 1,824 | 71.3% | +0.070 | 1.26 | 127.2 | 18.5R |
| Target 1.25 ATR | 1,815 | 67.4% | +0.104 | 1.35 | 189.5 | 17.6R |
| Target 1.75 ATR | 1,803 | 59.5% | +0.131 | 1.37 | 235.5 | 26.5R |
| Stop 2.25 ATR | 1,805 | 65.5% | +0.128 | 1.44 | 230.6 | 22.0R |
| Stop 3 ATR | 1,802 | 68.1% | +0.111 | 1.53 | 200.4 | 17.3R |
| Buy 2% below close | 2,055 | 61.1% | +0.088 | 1.25 | 180.7 | 24.4R |
| Buy 5% below close | 1,264 | 63.4% | +0.140 | 1.44 | 177.5 | 19.2R |
| Hold 10 sessions | 1,813 | 61.1% | +0.116 | 1.38 | 210.3 | 17.0R |
| Hold 20 sessions | 1,808 | 64.8% | +0.132 | 1.39 | 237.9 | 19.9R |
| Hold 25 sessions | 1,808 | 65.3% | +0.132 | 1.38 | 239.3 | 20.6R |
| Entry valid for 10 sessions | 2,004 | 63.7% | +0.126 | 1.38 | 252.8 | 21.9R |

The 20-session holding limit is the most straightforward candidate. It keeps almost all trades;
the average hold increases only from 6.3 to 6.8 sessions. The 25-session limit adds another 0.5
percentage points of wins and slightly more total R, with higher drawdown than the 20-session rule.

Smaller targets raise the chance of a win and reduce average profit substantially. The highest win
rate in the plan grid was 81.7%, using a 5% dip, 3 ATR stop and 0.75 ATR target. Its reward-to-risk
ratio was 0.25 before tick rounding, its profit was +0.064R per trade and its total R was 81.4.
The current rule produces over twice its average R and nearly three times its total R.

### Signal filter sensitivity

| Filter | Trades | Win rate | Avg R | Profit factor | Total R | Max drawdown |
|---|---:|---:|---:|---:|---:|---:|
| Current | 1,809 | 63.5% | +0.123 | 1.38 | 223.3 | 21.2R |
| Volume ≥ 3× | 2,883 | 62.0% | +0.094 | 1.27 | 270.0 | 29.3R |
| Volume ≥ 7× | 1,216 | 63.8% | +0.129 | 1.40 | 157.0 | 15.5R |
| Volume ≥ 8× | 1,017 | 64.3% | +0.130 | 1.40 | 131.8 | 12.5R |
| Day gain ≥ 6% | 1,734 | 63.8% | +0.130 | 1.40 | 224.7 | 19.0R |
| Day gain ≥ 10% | 1,086 | 63.8% | +0.131 | 1.40 | 141.8 | 15.3R |
| Close in top 10% | 510 | 64.9% | +0.162 | 1.52 | 82.7 | 7.4R |
| ATR(14) ≤ 6% of close | 1,764 | 63.8% | +0.128 | 1.39 | 226.2 | 20.9R |
| ATR(14) ≤ 4% of close | 593 | 66.6% | +0.160 | 1.52 | 95.1 | 19.6R |
| Close ≥ 3% above prior 52-week high | 1,394 | 64.1% | +0.133 | 1.41 | 186.0 | 23.0R |
| RSI ≤ 80 | 1,131 | 64.3% | +0.137 | 1.43 | 155.0 | 18.7R |
| RSI ≤ 70 | 190 | 54.7% | −0.016 | 0.96 | −3.0 | 13.2R |
| Nifty above SMA50 | 1,450 | 62.8% | +0.108 | 1.32 | 156.3 | 20.8R |
| Nifty below SMA50 | 368 | 65.8% | +0.179 | 1.58 | 65.7 | 11.7R |
| RS percentile ≥ 0.8 | 1,240 | 62.2% | +0.102 | 1.30 | 126.4 | 16.0R |
| 20-day high instead of 52-week high | 2,532 | 62.4% | +0.105 | 1.31 | 265.4 | 37.9R |

A minimum 6% day gain and an ATR cap of 6% preserved most opportunities and modestly improved
expectancy in both periods. The stricter ATR cap of 4% had just 198 development trades and weaker
development-period expectancy (+0.075R compared with the baseline +0.114R), despite a high overall
win rate. The higher volume trigger and stricter closing strength filter reduce trade frequency
substantially. The Nifty-down result is interesting but is based on just 103 early-period trades.

## Combined candidates

Keep all current formula conditions unless a change is listed here.

| Setting | Current | Balanced | Selective breakout | Selective volume |
|---|---:|---:|---:|---:|
| Volume lookback | 40 | 40 | 40 | 40 |
| Volume multiple | 5× | 5× | 5× | 8× |
| Minimum day gain | 5% | 6% | 5% | 5% |
| Maximum ATR as % of close | — | 6% | — | — |
| Margin above previous 52-week high | 0% | 0% | 3% | 0% |
| Entry dip | 3% | 3% | 5% | 5% |
| Stop | 2 ATR | 2 ATR | 2 ATR | 2 ATR |
| Target | 1.5 ATR | 1.5 ATR | 1.25 ATR | 1.25 ATR |
| Entry validity | 5 sessions | 5 sessions | 5 sessions | 5 sessions |
| Maximum hold | 15 sessions | 20 sessions | 20 sessions | 20 sessions |

| Rule | Trades | Fill rate | Win rate | Avg R | Profit factor | Total R | Max drawdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| Current | 1,809 | 66.1% | 63.5% | +0.123 | 1.38 | 223.3 | 21.2R |
| Hold 20 only | 1,808 | 66.2% | 64.8% | +0.132 | 1.39 | 237.9 | 19.9R |
| **Balanced** | **1,690** | **66.8%** | **65.3%** | **+0.141** | **1.42** | **238.4** | **18.6R** |
| Balanced + entry valid 10 sessions | 1,869 | 74.4% | 65.3% | +0.141 | 1.42 | 262.9 | 24.0R |
| Selective breakout | 999 | 47.8% | 69.9% | +0.156 | 1.54 | 155.3 | 21.5R |
| Selective volume | 729 | 48.8% | 70.5% | +0.176 | 1.63 | 128.3 | 12.5R |

### Period comparison

| Rule | Early trades | 2017–22 win | 2017–22 avg R | Later trades | 2023–26 win | 2023–26 avg R |
|---|---:|---:|---:|---:|---:|---:|
| Current | 709 | 62.9% | +0.114 | 1,100 | 63.8% | +0.129 |
| Hold 20 only | 709 | 64.7% | +0.132 | 1,099 | 64.8% | +0.131 |
| Balanced | 659 | 65.9% | +0.152 | 1,031 | 65.0% | +0.134 |
| Balanced + validity 10 | 721 | 66.2% | +0.153 | 1,148 | 64.8% | +0.133 |
| Selective breakout | 423 | 70.9% | +0.158 | 576 | 69.1% | +0.154 |
| Selective volume | 275 | 72.7% | +0.193 | 454 | 69.2% | +0.165 |

The balanced rule had eight profitable calendar years out of ten, as did the current rule.
Its weakest calendar-year average was −0.019R, compared with −0.110R for the current rule.
The variants with 2017–2022 and 2023–2026 consistency are candidates for forward testing; the
later period has been examined repeatedly and is no longer an independent holdout.

### Cost sensitivity

Average R after costs, with identical simulated fills and exits.

| Rule | 0.25% round trip | 0.50% | 0.75% |
|---|---:|---:|---:|
| Current | +0.123 | +0.094 | +0.065 |
| Hold 20 only | +0.132 | +0.102 | +0.073 |
| Balanced | +0.141 | +0.112 | +0.083 |
| Selective breakout | +0.156 | +0.128 | +0.101 |
| Selective volume | +0.176 | +0.148 | +0.120 |
| 81.7% win-rate plan | +0.064 | +0.045 | +0.027 |

## Recommendation

The balanced candidate (6% minimum gain, ATR no greater than 6% of close, 20-session hold) improved
all reported headline performance metrics versus the current rule and retained 93% of closed trades.
The benefit appears in both periods and at higher costs. A max hold of 20 sessions alone also
improved outcomes and only requires an existing configuration change.

The selective rules achieved approximately 70% wins and higher return per trade but fewer than 60%
of the current rule's closed trades. The volume candidate had only 275 early-period trades, below
the 300-trade minimum used in the original research. These are candidates for a separate paper-trading
comparison, with the 40-session rule as the control. The study has not shown that their historical
advantages will persist. The balanced candidate was subsequently adopted as the default.

All profiles use today's stock universe for earlier periods and omit portfolio-level capital limits.
For example, the balanced variant had up to 37 concurrent positions; the capital and risk settings
may allow considerably fewer positions in practice. Fees, slippage, liquidity and partial fills can
also affect achievable performance.
