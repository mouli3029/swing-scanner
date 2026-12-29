# Can the scanner beat 55% wins with a fixed 2.5% stop?

**Decision: no live change.** Several low-volatility setups won more than 55% of their trades. None of the 11 new setups had both >55% net wins and positive mean net return in *each* of 2017–22 and 2023–24. The screening decisions were recorded before scoring one diagnostic per family on 2025–11 Dec 2026. All three diagnostics lost money on average in that later period. This rejects the tested formulas under their execution assumptions; it does not establish an upper bound on what is possible.

## Comparison

Cells are **win rate / mean net R per closed trade**. Win means strictly positive after 0.25% round-trip costs; no-fills are not losses or wins. R is return measured relative to initial trade risk. The ordinary risk is 2.5% of the fill for new setups (apart from tick rounding); production limits anchor to their planned levels. Dates refer to the local cache. Latest was already used in earlier scanner research and is not independent forward evidence. A dash means intentionally not run, not zero.

| Setup | Discovery 2017–22 | Validation 2023–24 (closes) | Latest 2025–cache end (closes) |
|---|---:|---:|---:|
| Current surge + 6% limit, earlier baseline¹ | 37.1% / +0.291 | 31.6% / +0.027 (358) | 35.9% / +0.210 (192) |
| Live surge signal + 6% dip, confirming up-close, buy next open² | 33.3% / −0.434 | 40.2% / −0.296 (179) | — |
| 20-day breakout + 6% dip, close above dip-bar high² | 43.1% / −0.248 | 35.2% / −0.395 (54) | — |
| 52-week breakout, retest and reclaim old high² | 45.1% / −0.193 | 46.5% / −0.159 (1,490) | — |
| Tight 20-day base breakout² | 43.8% / −0.212 | 51.5% / −0.071 (363) | 39.8% / −0.281 (241) |
| Oversold RSI(2) in uptrend, exit on recovery | 41.1% / −0.025 | 42.4% / +0.023 (9,095) | — |
| Three down closes, buy a further 1% dip | 52.0% / −0.272 | 54.7% / −0.222 (10,578) | 52.4% / −0.256 (8,103) |
| Undercut ten-session low and recover, buy next open | 49.6% / −0.188 | 50.0% / −0.161 (4,395) | — |
| Low volatility: rebound from EMA20, 2% target | 55.7% / −0.056 | 63.3% / +0.057 (128) | — |
| Low volatility: find support near EMA10, 1.75% target | 65.6% / +0.064 | 62.1% / −0.039 (169) | 59.7% / −0.038 (77) |
| Low volatility: eight-session quiet base, 2% target | 61.1% / −0.004 | 59.7% / +0.009 (62) | — |
| Low volatility: inside day then break above prior high, 1.5% target | 47.5% / −0.260 | 62.8% / −0.084 (78) | — |

¹ Earlier [production baseline](../formula_study/README.md), not another candidate or a risk-matched portfolio. The unrestricted run reproduced 331 net wins in 964 closes (34.3%), +0.158R. Split counts differ from unrestricted runs because of flat starts and end purges.

² The breakout family used a common 2.5% target and ten-session time exit. Its comparison to production changes both entries and exits. See the separate entry control below to avoid attributing its entire difference to the entry.

## Which assumptions survived?

**1. Wait to see a 6% dip recover before buying.** It is plausible that a confirming close filters failed breakouts. It actually did avoid a losing group: in validation the 137 fills the limit got and confirmation missed averaged −1.89% net. But on 173 identical stock/signal dates both entries traded, the confirming entry came a median two sessions later and cost 3.99% more. Its mean net return on those pairs was −0.571%, versus +1.636% for the limit. In 2017–22 the premium was 3.93% on 221 pairs and its return was 3.14 percentage points worse. The confirmation filtered bad fills but also gave up part of the recovery on good ones.

The [entry control](entry_control/SUMMARY.md) used the actual 1.4 signal-day ATR target distance and 20-session time exit for both arms, rather than the shorter breakout-family bracket. It used the same pending-order policy for both; the normal package backtest was also reconciled separately. Across *all* validation fills the limit won 99/310 (31.94%, +0.034R); confirmation won 45/178 (25.28%, −0.253R). The comparison is of two executable policies, not a claim that price alone caused the difference: the limit bracket anchors to the planned limit and the next-open bracket to the opening fill. Both keep the fixed planned stop. No latest dates were used for this control.

**2. Buy oversold stocks in an uptrend.** A corrective move can rebound without the executable trade capturing it. The RSI(2) adaptation bought the next open, sold the open after a close above SMA5 (or time/stop), and never credited the signal-to-open move. The effect was inconsistent: 42.4% wins and a small +0.023R in validation versus 41.1% and −0.025R in discovery. The three-down-close strategy generated plenty of trades, so lack of signals wasn't its problem: a normal target paid +1.25% net and a normal stop cost 2.75%, implying 68.75% wins to break even if those were the only outcomes. Actual latest was 52.4%. These results test the specific stopped NSE adaptations, not mean reversion in general.

**3. Use quieter stocks so a 2.5% stop leaves room.** This is the one family that consistently generated high *hit rates*. The EMA10 rule screened liquid uptrending stocks with ATR ≤1.9% of price, a rising market and a shallow pullback ending near the day's high. It capped the next opening bid at 0.5% above the signal close and targeted +1.75% from the actual fill. A normal net winner made +1.50% while a normal net loser lost 2.75%; that pair needs **64.7%** wins merely to break even. The rule managed 62.1% in validation and 59.7% in latest. This is not just theoretical: its validation wins actually averaged +0.589R and losses −1.068R. Even the positive discovery average turned negative at 0.50% costs. EMA20 rebound showed the reverse period pattern: strong validation but negative discovery. Quiet-base results were based on only 54 and 62 closes. No case supports promotion.

**4. Is 55% itself enough?** At 55% wins with a typical loss of 2.75% including costs, the average winner must exceed **2.25% net** (0.45 × 2.75 / 0.55) for positive expectancy. That is about 2.50% gross, before slippage. A system with smaller actual average losses could clear a lower hurdle; gaps can push it higher. Conversely, the existing scanner historically made money at a lower hit rate because winners were larger. Moving the target closer can raise the displayed win rate while lowering the amount earned.

## Reliability, loss risk, and what would change the decision

- The families used 1,512 cached stocks, completed daily-bar signals, dated fills, flat starts and end-of-window purges. Same-bar stop/target ambiguity was resolved against the long trade. Detailed execution, tradability screens, sample minimums, exchange-calendar handling, limit assumptions and tick rounding differ by family. Compare variants inside a protocol; do not pool their trades as independent bets. No family was selected based on its latest-period returns.
- A stop is an order trigger, not a guaranteed maximum. For example the latest tight-base diagnostic's worst trade (GRASIM) opened below the stop and lost **4.87% net**. Position sizing, slippage and funding overlapping trades matter; none of these studies claims a portfolio return. Historical membership, delistings and true auction liquidity are unavailable in this cache. It uses adjusted daily prices and a later market-cap universe.
- Latest EMA10 was 46/77 wins, with entries in only 9 calendar months. As an uncertainty check, the local `check_latest.py` script re-reads the latest diagnostic ledgers and draws 10,000 samples of the 24 calendar months with replacement, retaining all trades that entered together. Its middle 95% range for EMA10 is **45.2–75.0%** wins and **−0.279R to +0.198R** mean net. These are descriptive resampling ranges, not future-performance guarantees or corrections for strategy selection; market regimes can span months. The other two diagnostics' corresponding ranges for mean net R are entirely negative. The check used the locally generated trade ledgers.
- A better test from here is **new execution evidence**, not selecting a more favorable threshold on these dates. Freeze a candidate before collecting new data. For a retest entry that means recording both the live resting-limit outcome and a separately timestamped intraday reclaim in paper trading, without assuming the reversal was tradable at its low. Use actual quotes/spreads, gap losses, a capital limit, and report net win rate, mean win/loss, expectancy and drawdown. Historical intraday or fresh prospective data is needed; daily candles cannot answer that question. Do not widen the stop or ship a losing high-win formula to achieve the headline number.

## Sources for the hypotheses, not performance claims

- [StockCharts ChartSchool: Connors' RSI(2)](https://chartschool.stockcharts.com/table-of-contents/trading-strategies-and-models/trading-strategies/rsi-2) describes trend plus short-term oversold conditions and an exit on recovery. Our next-open timing, NSE universe, hard stop and time limit make the code a different strategy; the article's results cannot be imported.
- [John Bollinger: Bollinger Band Rules](https://www.bollingerbands.com/bollinger-band-rules), especially rules 6–9 and 18–19, distinguishes volatility compression from a standalone entry signal. The quiet-base and low-ATR rules are scanner adaptations, not reproductions of a Bollinger trading system.
- [Adam Grimes: *The Art and Science of Technical Analysis*, publisher's chapter excerpt](https://catalogimages.wiley.com/images/db/pdf/9781118115121.excerpt.pdf#page=20) motivates distinguishing an approach to resistance from one print above it. The numerical definitions here and their execution assumptions are ours, not book performance claims.

## Supporting reports and verification

This publication contains the reports and study protocols only. Reproduction commands and filenames in the appendices describe the original local research environment. The scripts, market data, logs and trade ledgers are not included in this publication.

| Study report (includes reproduction commands) | Audit |
|---|---|
| [Breakout/retest results and ledger verification](retest/SUMMARY.md) | 13 research execution tests; raw-price replay of 4,392 recorded trades |
| [Short-term mean reversion](reversion/REPORT.md) | 14 research tests; independent replay of 30,716 diagnostic trades |
| [Low-volatility pullback and breakout](lowvol/RESULTS.md) | 10 mechanics tests; raw-price replay of all 368 EMA10 trades |
| [Production-entry matched control](entry_control/SUMMARY.md) | 16 synthetic cases and 66 package tests; package parity on shared limit orders |

Only research files were added. The production formula, broker connection, old cache and live configuration were not changed. The old offline interpreter lacks FastAPI, so the full application suite did not run to completion.
