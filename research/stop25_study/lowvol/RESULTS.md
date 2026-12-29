# Low-volatility swing study: results

**No setup qualified.** The EMA10 shelf was carried forward as a diagnostic only. It won more than 55% of trades in every split but lost money per trade after costs in validation and the final holdout. There is no candidate to promote under the frozen rule.

## Discovery and validation

Wins count strictly positive returns after 0.25% round-trip cost. R is the initial 2.5% risk on the actual entry price. The gate required at least 100 closed trades, >55% wins and positive mean net R **in each** of the first two periods. Cells show wins / closes, win rate and mean net R per trade.

| Setup (target) | Discovery: 2017–22 | Validation: 2023–24 | Why it failed |
|---|---:|---:|---|
| A: EMA20 rebound (2.00%) | 78/140 · 55.71% · −0.0558R | 81/128 · 63.28% · +0.0569R | Negative discovery expectancy |
| B: EMA10 shelf (1.75%) | 80/122 · 65.57% · +0.0645R | 105/169 · 62.13% · −0.0387R | Negative validation expectancy |
| C: quiet base breakout (2.00%) | 33/54 · 61.11% · −0.0038R | 37/62 · 59.68% · +0.0093R | Both samples below 100; negative discovery expectancy |
| D: inside-day release (1.50%) | 29/61 · 47.54% · −0.2602R | 49/78 · 62.82% · −0.0835R | Both samples below 100; negative expectancy |

## Locked diagnostic: EMA10 shelf

Among the two adequately sampled setups, B had the better worse-period mean (−0.0387R versus A's −0.0558R). Its pooled screening mean of +0.0046R was not an eligibility criterion. The diagnostic was locked before computing any holdout returns; no other setup was run on 2025+.

| Split | Closes | Base net wins | Base win % | Base mean net R | Stress net wins | Stress win % | Stress mean net R |
|---|---:|---:|---:|---:|---:|---:|---:|
| Discovery | 122 | 80 | 65.57% | +0.0645 | 80 | 65.57% | −0.0355 |
| Validation | 169 | 105 | 62.13% | −0.0387 | 104 | 61.54% | −0.1387 |
| 2025–cache end (2026-12-11) | 77 | 46 | 59.74% | −0.0377 | 46 | 59.74% | −0.1377 |

Stress doubles round-trip cost to 0.50% without changing fills. A 1.75% target earns +0.60R after base cost; a normal stopped trade loses −1.10R. Validation averaged +0.589R per win and −1.068R per loss, including four adverse gaps beyond the planned stop. That explains why 105 wins versus 64 losses still lost money. The holdout has only 77 closes, below 100. Its 77 fills came from 108 signals: 2 purged, 24 overlapping the same symbol, 5 outside the opening buy limit. Across the three periods the diagnostic ledger has 368 closed trades (231 wins); these are not independent portfolio observations.

## Audit and limits

The old Python 3.12.13 venv read 1,512 cached stock files and the NIFTY50 index from `~/personal/swing-scanner-old/data/prices/`; no network or production scanner command. The cache covers 2016-12-14 through 2026-12-11. Indicators warmed on past bars only. Discovery, validation and holdout started and ended flat. The last eligible signal dates were 2022-12-19, 2024-12-17 and 2026-11-30, respectively. All exits fit their split; no boundary liquidation was needed.

Ten synthetic checks passed. Separate audit code rechecked every selected signal with history physically truncated at its signal date, replayed all 368 entry/exit paths from raw quotes, and reconciled both sets of costs and all selected aggregate rows. No position overlap, boundary violation or unclosed position. One ambiguous selected bar stopped out; six selected trades lost more than the planned 2.5% before costs on opening gaps. The cache is not a point-in-time list of all NSE stocks and may omit delisted names. Cached adjusted-looking price levels and approximate turnover are not independently verified; daily OHLCV does not establish exact auction liquidity, queue priority or slippage. These metrics are per trade, not returns from a capital-constrained portfolio.

## Files and reproduction

- `PRESPEC.md`, `protocol.json`: frozen definitions and settings. `engine.py`: signals, opening orders and exit mechanics.
- `run_study.py`: chronological screen, selection lock, separate single-setup holdout. `screen.log` and `latest.log`: actual run logs.
- `results/metrics.csv`: four discovery rows, four validation rows, one holdout row, with counts, costs and order disposition. `results/selection.lock.json`: diagnostic decision and input/protocol hashes.
- `results/selected_trades.csv`: one dated row per close across all splits; `results/selected_screen.csv`: pre-holdout subset. `results/discovery_metrics.csv` and `results/validation_metrics.csv`: original screen outputs.
- `test_mechanics.py`, `mechanics.log`, `verify_study.py`, `results/verification.json`: checks and observed audit results. `results/cache_manifest.csv`, `results/calendar.csv`, `results/environment.json`: input hashes, sessions and versions.

Run from this directory using a fresh output name to leave the recorded results intact:

```sh
PY="$HOME/personal/swing-scanner-old/.venv/bin/python"
"$PY" -B -m unittest -v test_mechanics
"$PY" -B run_study.py screen --out replay
"$PY" -B run_study.py latest --out replay
"$PY" -B verify_study.py --out replay
```
