# Fixed-stop breakout/retest backtest

**No rule qualified.** All four had negative average net R and net percentage returns in both development and validation. The actual live 52-week breakout followed by a 6% dip and confirming close won 78/234 development trades and 72/179 validation trades. The separately named `breakout` rule is disabled in production; its stricter post-dip reclaim won 22/51 and 19/54. These tests change execution, not the live signal definition. They do not measure the unmodified live limit-entry strategy.

The frozen fallback ranked D, the tight-base breakout, closest (distance 5.769 vs 7.194 for the next count-qualified rule, C). **Only D** was evaluated from 2025 through cache end, as a diagnostic: 96 wins and 145 losses, −0.2813R and −0.7041% per trade. The latest result cannot promote or substitute a rule. No production file or cache was changed.

## Results after the fixed 0.25% round-trip cost

Dev = 2017–2022; Val = 2023–2024; Latest = 2025-01-01 through 2026-12-11. A = live surge breakout with 6% dip and up-close reclaim; B = production 20-day breakout with 6% dip and later close above the dip bar's high; C = 52-week breakout then close back at/above the frozen breakout level on a retest; D = 20-day breakout from a base no wider than 8%, entered next open. Full definitions: `PROTOCOL.md:7–22`.

| Rule | Split | Closed | Wins | Losses | Win % | Mean net R | Mean net % | Net-R PF |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | Dev | 234 | 78 | 156 | 33.33 | −0.4337 | −1.0862 | 0.4085 |
| A | Val | 179 | 72 | 107 | 40.22 | −0.2962 | −0.7415 | 0.5549 |
| B | Dev | 51 | 22 | 29 | 43.14 | −0.2478 | −0.6211 | 0.6017 |
| B | Val | 54 | 19 | 35 | 35.19 | −0.3950 | −0.9895 | 0.4498 |
| C | Dev | 1,451 | 655 | 796 | 45.14 | −0.1930 | −0.4835 | 0.6798 |
| C | Val | 1,490 | 693 | 797 | 46.51 | −0.1594 | −0.3990 | 0.7290 |
| D | Dev | 329 | 144 | 185 | 43.77 | −0.2119 | −0.5306 | 0.6496 |
| D | Val | 363 | 187 | 176 | 51.52 | −0.0707 | −0.1770 | 0.8635 |
| D | Latest, diagnostic only | 241 | 96 | 145 | 39.83 | −0.2813 | −0.7041 | 0.5547 |

Zero flat trades in every row. Wins are strictly positive after fees, independent of exit reason. A time exit can win or lose. R uses actual entry minus the tick-rounded stop as its denominator. PF is total positive net R divided by absolute total negative net R. These are unweighted per-trade statistics, not portfolio returns. Full precision: `fit_metrics.csv` and `latest_metrics.csv`.

### Losses and exits

| Rule | Split | Mean loss R | Worst loss R | Mean loss % | Worst loss % | Stops | Of stops: gap below | Targets | Time exits |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | Dev | −1.100 | −1.100 | −2.754 | −2.769 | 156 | 0 | 78 | 0 |
| A | Val | −1.113 | −2.264 | −2.787 | −5.667 | 107 | 3 | 72 | 0 |
| B | Dev | −1.094 | −1.423 | −2.742 | −3.559 | 28 | 1 | 21 | 2 |
| B | Val | −1.108 | −1.378 | −2.775 | −3.448 | 35 | 1 | 19 | 0 |
| C | Dev | −1.099 | −2.374 | −2.752 | −5.938 | 788 | 14 | 651 | 12 |
| C | Val | −1.099 | −2.087 | −2.753 | −5.237 | 788 | 20 | 686 | 16 |
| D | Dev | −1.075 | −1.753 | −2.693 | −4.389 | 177 | 6 | 141 | 11 |
| D | Val | −1.068 | −1.418 | −2.673 | −3.560 | 167 | 5 | 173 | 23 |
| D | Latest | −1.050 | −1.949 | −2.628 | −4.874 | 134 | 5 | 92 | 15 |

The stop is a trigger, not a maximum realized loss. For example, GRASIM signaled 2025-10-27, filled at the next open of ₹2,923.59 with a stop of ₹2,850.50, then exited on the 2025-11-06 gap open at ₹2,788.41: −4.874% net (`selected_trades.csv:803`). For an entry example, SOBHA triggered the 6% dip on 2017-10-10, confirmed on 2017-10-13, then bought the 2017-10-16 open at ₹429.89, **not** the dip level of ₹399.75 (`fit_trades.csv:9–10`). Prices are cache-adjusted.

## Timing, data and selection audit

- `config.toml:22–38` enables only `volume_surge`. A uses that actual predicate plus the shared trend/price/liquidity gate. B and D use the real, separately named `breakout` predicate in memory without changing the configured scanner. Production evaluator parity was asserted on stock histories. C deliberately loosens A's surge filter and tests the old high as a price level.
- Confirm after the close; buy only the very next session's open. The sole stop is 2.5% below the **actual opening fill**, rounded down. The common target is 2.5% above that fill, rounded to nearest tick. After entry, a later gap through either level uses the opening price. Ambiguous high/low bars take the stop first, even on the entry session; otherwise exit at the scheduled tenth close. No discretionary exit or target search. A plain target gains about 2.25% net versus a 2.75% net ordinary stop; before gaps/time exits the break-even rate is 55%.
- Offline current-cap universe: all 1,512 listed symbols had price files. Union calendar: 2,470 sessions, 2016-12-14 through 2026-12-11 (5 dates absent from the cached Nifty index). Pre-split rows warm indicators only; 2017 initially lacks a full SMA200. Daily stock observations drive features; exchange dates drive expiry and holdings. Missing/zero-volume entry sessions cancel the order. C had three such cancellations in validation; every other row had zero. No unresolved trade in any row.
- All rules dropped the final 15 signal sessions of **each** split, not just trades ultimately crossing the boundary. Last allowable signal dates: 2022-12-09, 2024-12-09 and 2026-11-19. No signal, confirmation, entry or exit carried across boundaries. First pending setup has priority per symbol per rule. Raw signals, purges, busy/expired ideas and closed counts are in `fit_flow.csv` and `latest_flow.csv`.
- Qualification required ≥100 development and ≥50 validation trades, **both** win rates >55%, positive mean net R **and** positive mean net % in each split. B also missed the development count floor. `selection.json` records the pre-latest decision and input/code/result hashes; `latest_run.json` records the matching decision hash and single rule evaluated. A–C have no latest performance estimates.
- The current stock list is survivorship-biased; prices are adjusted. The same cache informed earlier production research, so latest was held back for this experiment, not untouched by all prior work. OHLC cannot establish intrabar order or guarantee fills at an auction/price band. There is no spread, slippage, partial-fill, position-capital or cross-stock correlation adjustment beyond the stated fees and execution assumptions.

## Verification and reproduction

- `test_engine.py`: 13 synthetic cases passed (including parametrized gaps). Core production indicator/setup/plan/backtest tests: 74 passed. The full repository suite stopped during collection because the old venv lacks FastAPI (`repo_tests.log`); nothing was installed.
- `verify.py` rederived signal conditions, first qualifying close, next-session open, tick anchors, fees, returns and exits from raw bars for **all 4,392 saved experiment trades** (4,151 dev/val across rules; 241 latest for D). Some candidate trades overlap across rules; this is not a pooled portfolio. The independent package simulator matched all 4,388 trades with consecutive trading prints; the four latest trades containing a missing/no-print session matched the exchange-calendar replay. There were 194 fit and one latest entry-bar collisions; all took the stop. See `verification.json`.
- `selected_trades.csv` contains 933 dated D trades: rows 2–330 development, 331–693 validation, 694–934 latest. `fit_trades.csv` contains every candidate's development/validation trades with symbol, signal, touch, confirmation, entry and exit dates, levels, prices, reasons and net outcomes. The name `selected_trades.csv` denotes the one evaluated diagnostic here; **no trading strategy was selected**.

Run from `~/personal/swing-scanner` on the same checkout and cache. The fit and latest commands regenerate their research outputs in this directory; `verify.py` checks the saved evidence without selecting anything. No scanner CLI command is needed.

```sh
d=research/stop25_study/retest
py=../swing-scanner-old/.venv/bin/python
export PYTHONDONTWRITEBYTECODE=1
"$py" -B -m pytest -q -p no:cacheprovider "$d/test_engine.py" &&
"$py" -B "$d/run.py" fit &&
"$py" -B "$d/run.py" latest &&
"$py" -B "$d/verify.py"
```
