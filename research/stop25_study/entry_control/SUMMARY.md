# Does waiting for the 6% dip to reclaim improve the entry?

**In these two historical periods, waiting filled fewer orders and lowered mean net return.** On the same stock and signal date, the reclaim usually bought the rebound about two sessions after the limit fill. The limit orders that the reclaim missed did poorly, so dropping those trades alone does not explain the reclaim’s lower expectancy. This is a descriptive comparison of one fixed pair. No strategy was searched for or selected, and no 2025-or-later market observations were evaluated.

## Results with the same order-admission policy

The fill rate is fills / admitted orders. Win rate and expectancy use closed trades after the 0.25% round-trip fee. An eligible signal can be busy (an earlier idea already owns that symbol); it is not an admitted order. All fills closed, with no flat returns, missed opens or overdue exits.

| Signal period | Entry | Admitted | Filled / closed | Fill rate | Net wins / losses | Net win rate | Mean net return | Mean net R |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Discovery 2017–22 | Resting limit | 867 | 330 | 38.06% | 123 / 207 | 37.27% | +0.711% | +0.271 |
| Discovery 2017–22 | Reclaim, next open | 867 | 230 | 26.53% | 38 / 192 | 16.52% | −1.270% | −0.507 |
| Validation 2023–24 | Resting limit | 952 | 310 | 32.56% | 99 / 211 | 31.94% | +0.076% | +0.034 |
| Validation 2023–24 | Reclaim, next open | 950 | 178 | 18.74% | 45 / 133 | 25.28% | −0.633% | −0.253 |

Discovery had 992 raw signals, of which the common purge removed 25, leaving 967 eligible. Validation had 1,108 raw signals, of which the purge removed 37, leaving 1,071. Per **eligible signal**, 34.13% / 23.78% filled in discovery (limit / reclaim), and 28.94% / 16.62% in validation. Every exit was a stop or target; `metrics.csv` separates immediate limit stops from later opening exits and contains session-level concurrency counts.

## What changed on matching symbol + signal dates?

| Period | Admitted by both | Both filled | Limit only filled | Reclaim only filled | Neither filled | Both positions active in same session¹ | Reclaim dearer / equal / cheaper | Mean / median reclaim premium² |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Discovery | 866 | 221 | 109 | 9 | 628 | 93 | 213 / 0 / 8 | +4.63% / +3.93% |
| Validation | 949 | 173 | 137 | 5 | 756 | 78 | 167 / 0 / 6 | +4.69% / +3.99% |

¹ The four fill categories partition all eligible signal keys, including those blocked by an earlier idea. The overlap column uses inclusive holding dates, not assumed intraday simultaneity. On 126 discovery and 94 validation matches the limit had already **exited before** the reclaim entry date, including 55 and 39 limit targets, respectively. In the other direction, 2 and 1 reclaim positions exited before the limit entered. The A touch can qualify before the production limit’s stricter trade-through.

² Per matched pair: `100 × (actual reclaim fill / actual limit fill − 1)`. Median entry lag relative to the limit was +2 exchange sessions in both splits. Mean / median rupees paid above the actual limit fill were ₹28.47 / ₹10.81 discovery and ₹47.31 / ₹16.02 validation; percentage premiums are more comparable across stocks.

| Both-filled trades only | Limit win rate | Reclaim win rate | Limit mean net % | Reclaim mean net % | Paired change in mean net return | Paired change in mean net R |
|---|---:|---:|---:|---:|---:|---:|
| Discovery (221 pairs) | 48.87% | 15.84% | +1.810% | −1.330% | −3.140 percentage points | −1.245 |
| Validation (173 pairs) | 48.55% | 26.01% | +1.636% | −0.571% | −2.207 percentage points | −0.894 |

The 109 and 137 **limit-only** fills averaged −1.517% and −1.894% net. The 9 and 5 **reclaim-only** fills averaged +0.212% and −2.753%. Thus the reclaim avoided many losing limit fills, but on the signals both entries traded, paying for confirmation was associated with a lower win rate and expectancy. The matched cohort is conditional on both orders filling. These figures measure the whole entry policy (including its fill-day information and bracket anchor), not a causal effect of purchase price alone.

## Baseline reconciliation

Both arms above reserve the symbol through expiry or exit, inclusive, as in retest A. Production `backtest_symbol` can instead admit another signal during a limit order that eventually expires. We also ran the **actual package backtester** with its own admission behavior, on the same calendar, eligible signal dates, split resets and purge:

| Period | Package admitted | Filled | Fill rate | Net win rate | Mean net return | Mean net R | Orders admitted by both package and study limit; execution mismatches |
|---|---:|---:|---:|---:|---:|---:|---:|
| Discovery | 961 | 387 | 40.27% | 37.21% | +0.746% | +0.294 | 867; 0 |
| Validation | 1,064 | 358 | 33.65% | 31.56% | +0.067% | +0.027 | 951; 0 |

The package admitted 94 and 113 additional limit signals, yielding 57 and 48 additional fills. One validation order admitted only by the study limit expired. For common orders the script checked status, plan, fill/exit dates, prices and both net-return measures (price/return tolerance 1e−12). No no-print deadline adjustments were needed. Against package admission, the reclaim still matched exactly the same 221 and 173 fills and premiums; package-only fills versus reclaim were 166 and 185. See `package_audit.csv` and the dated `package_orders.csv`.

## Execution, scope and limitations

- `PROTOCOL.md` fixes the pair. Both start from the same enabled production `volume_surge` evaluated at S close. The signal-day ATR14 sets the **absolute** target distance of 1.4 ATR; the fixed stop distance is 2.5%; the time exit is the 20th held session including the fill. Later gaps exit at the open and ambiguous ranges stop first. R is after-fee P&L divided by actual fill minus rounded stop, except an immediate limit exit at/below stop uses planned risk and still incurs the fee.
- The resting limit uses the package planner and simulator, including its rounded 6% limit, strict 0.1% trade-through, opening price improvement, and fill-bar target only on a confirming close at/above target. Its bracket stays anchored to the **planned limit** even on a better fill. A uses its original unrounded 6% touch and reclaim on S+1…S+5; it fills only the next printed opening *on the scheduled session*. Its bracket starts at the **actual opening fill**, and that day’s full post-open range is available. Both use production tick rounding. No trade is filled at a confirmation close.
- Price and date reads are bounded at 2024-12-31. The union calendar includes four dates absent from Nifty. Of 1,512 cached current-universe symbols, 1,237 had any rows by cutoff. The 25-session purge gave last eligible signal dates 2022-11-25 and 2024-11-25. History before a split warms indicators only; orders do not cross splits.
- The current market-cap universe is not historical membership and omits many former stocks. These periods have informed prior research. Daily OHLCV does not establish queue priority, partial fills, liquidity at the open or execution slippage. There is no position sizing or portfolio capital limit. Peak stocks held at any point on the same session were 9 / 5 (limit / reclaim) in discovery and 15 / 9 in validation. Trade averages are not portfolio returns or forward estimates.

## Reproduce from `swing-scanner/`

```sh
D=research/stop25_study/entry_control
PY=../swing-scanner-old/.venv/bin/python
"$PY" -B "$D/run.py"                      # offline; --cache may point to an identical data directory
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src "$PY" -B -m pytest -q -p no:cacheprovider --basetemp="$D/.test-tmp" \
  "$D/test_control.py" tests/test_backtest.py tests/test_plan.py tests/test_setups.py
```

`orders.csv` records every raw signal in both arms, including the blocking signal for a busy order. `pairs.csv` has one row per eligible key. `metrics.csv`, `overlap.csv`, `fill_cohorts.csv` and `package_audit.csv` are the aggregate tables. `manifest.json` records the checkout, library versions, source and output hashes, and a digest of the bounded input OHLCV rows. `run.log` is the executed report. All generated files are local to this directory.

**Checks run:** 16 synthetic study cases plus 66 existing package backtest/plan/setup tests passed (`tests.log`). A separate full repository test run stopped during collection: the offline research venv lacks `fastapi` for `tests/test_api.py` (`repo_tests.log`). No production code, config, cache, installed packages or prior research outputs were changed.
