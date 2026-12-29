# Volume-surge formula study

The 2 ATR target earned more per closed trade than the production 1.4 ATR target in both validation and historical holdout. It also won less often. Neither extra entry filter improved validation expectancy. This supports forward-testing the exit change, not replacing the live rule on this evidence alone.

## Reproduce from the scanner root

```sh
PYTHONDONTWRITEBYTECODE=1 ~/personal/swing-scanner-old/.venv/bin/python research/formula_study/run_study.py ~/personal/swing-scanner-old/data
```

This reads the cached market-cap universe, its 1,512 stock files and Nifty 50. It runs this checkout's code and config, without refreshing prices or membership. `run.json` records the source revision, data fingerprint and config digest. The script overwrites this directory's `results.csv`, `trades.csv` and `run.json` only. The ledger includes unfilled signals; `full` is the separate unrestricted baseline run, so do not add the blocks together.

## Design

- Baseline: production volume-surge signal, 6% dip, 2.5% stop, 1.4 ATR target, five sessions to fill and 20 to exit. The unrestricted reproduction matches the documented 964 closed trades, 34.3% wins, +0.158R mean and 48.7R drawdown.
- Three single-change hypotheses, fixed before execution: require SMA200 above its level 21 sessions ago (trend template); require average daily `(high-low)/close` in the preceding 10 sessions below the preceding non-overlapping 40 (a simple pre-breakout contraction proxy); or allow winners a 2 ATR target. No grid search or combinations.
- Development: 2017–22. Select on 2023–24 validation: highest unrounded mean net R of candidates with at least 80 closed trades that beat the baseline; otherwise keep baseline. Only score baseline and selected rule in the 2025–11 Dec 2026 holdout. Holdings start flat each block. Indicators retain trailing history; no future bars enter the filters. Simulations cannot read execution bars beyond block end. Stop accepting signals 24 Nifty sessions before each block ends, allowing five sessions to enter and 19 more after the fill. This is why split counts need not sum to the unrestricted baseline.
- All variants rerun the production per-stock simulator, including tick rounding, conservative same-bar rules and suppression of overlapping trades. No filter is applied post hoc to a list of baseline trades. Costs are 0.25% round trip. Win means net R > 0. R uses actual fill-to-stop risk (planned risk for immediate gap exits); mean net percentage return is also provided.

## Outcomes

| Sample | Rule | Closed | Win % | Mean net R | Total net R | Max DD (R) |
|---|---|---:|---:|---:|---:|---:|
| Validation | Baseline | 358 | 31.6 | +0.027 | 9.7 | 47.2 |
| Validation | Rising SMA200 | 350 | 31.4 | +0.019 | 6.7 | 45.9 |
| Validation | Contraction | 125 | 31.2 | −0.021 | −2.7 | 20.9 |
| Validation | 2 ATR | 358 | 25.1 | +0.054 | 19.5 | 49.3 |
| Holdout | Baseline | 192 | 35.9 | +0.210 | 40.3 | 26.6 |
| Holdout | 2 ATR | 191 | 29.8 | +0.291 | 55.6 | 24.5 |

Heldout mean net percentage return rose from 0.505% to 0.728% per trade. Drawdown increased in validation and decreased in holdout. The contraction rule looked strongest per trade in development (+0.478R) but lost money on validation. Full counts and metrics for development and validation are in `results.csv`.

The holdout was reserved for this comparison only. The production baseline and 2 ATR alternative were already researched on overlapping history (`docs/FORMULA.md`), so this is not independent forward evidence. Today's universe excludes some failed or delisted stocks, and adjusted prices need not match historical quotes. Drawdown sums net R on trades ordered by exit date, ignores capital constraints, and can depend on the order of same-day exits. It is not portfolio drawdown. No confidence interval or claim of statistical significance.
