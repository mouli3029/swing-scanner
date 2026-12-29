# Fixed 2.5% stop: short-term mean reversion on the cached NSE universe

**No setup qualified.** The staircase limit had the highest minimum win rate across discovery and validation, but lost money in both. It was frozen as a **NON-passing diagnostic** before latest. On 8,103 latest trades through 2026-12-11 it won 52.41%, lost 0.641% per trade after costs (−0.256R), and had a net profit factor of 0.504. There is no winner to promote.

## Performance at 0.25% round-trip cost

These are per-trade statistics. A win is strictly positive after costs; 1R is 2.5% of the actual entry. PF divides net gains by absolute net losses. Mean loss is conditional on a losing trade; worst is a single trade. Counts are closed fills, not signals.

| Window | Setup | Trades | Net wins | Win rate | Mean net % | Mean net R | Net PF | Mean loss % | Worst % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Discovery 2017–22 | RSI(2) flush | 10,194 | 4,188 | 41.08% | −0.063 | −0.025 | 0.961 | −2.702 | −17.825 |
| Discovery 2017–22 | Staircase limit | 12,035 | 6,252 | 51.95% | −0.680 | −0.272 | 0.487 | −2.757 | −14.099 |
| Discovery 2017–22 | Undercut and reclaim | 4,619 | 2,293 | 49.64% | −0.470 | −0.188 | 0.637 | −2.570 | −10.146 |
| Validation 2023–24 | RSI(2) flush | 9,095 | 3,856 | 42.40% | +0.058 | +0.023 | 1.038 | −2.655 | −15.958 |
| Validation 2023–24 | Staircase limit | 10,578 | 5,782 | 54.66% | −0.554 | −0.222 | 0.551 | −2.721 | −11.801 |
| Validation 2023–24 | Undercut and reclaim | 4,395 | 2,197 | 49.99% | −0.403 | −0.161 | 0.674 | −2.472 | −5.752 |
| Latest 2025–2026-12-11 | Staircase limit only | 8,103 | 4,247 | 52.41% | −0.641 | −0.256 | 0.504 | −2.714 | −10.453 |

All three met the count and breadth gates (≥200 discovery trades, ≥100 validation trades, ≥30 entry dates per period, no unresolved positions). None exceeded 55% net wins in either period. Only RSI(2) had positive validation expectancy; its discovery expectancy was negative. A staircase target earns +1.25% net at base cost while an ordinary stop loses −2.75%. If those were the only exits, breakeven would require 68.75% wins. Actual results above also include time exits and gaps.

## Doubled cost: same staircase fills, no reselection

| Window | Trades | Net wins | Win rate | Mean net % | Mean net R | Net PF | Mean loss % | Worst % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Discovery | 12,035 | 6,226 | 51.73% | −0.930 | −0.372 | 0.356 | −2.994 | −14.349 |
| Validation | 10,578 | 5,766 | 54.51% | −0.804 | −0.322 | 0.403 | −2.961 | −12.051 |
| Latest | 8,103 | 4,233 | 52.24% | −0.891 | −0.356 | 0.369 | −2.954 | −10.703 |

## What was traded

- `PREDECLARATION.md` freezes the three setups, windows, execution and ranking. The development runner restricted Parquet rows to dates through 2024-12-31. It fingerprinted the entire input files as opaque bytes. The separate latest stage verified those hashes and the saved selection before running **only** the diagnostic. No other agents or saved research results were used for selection.
- Signals used the 1,512 names in the old cache's market-cap universe. On the signal close: close > SMA200, EMA50 > SMA200, close ≥ ₹50, trailing 20-bar mean(close × volume) ≥ ₹10 crore; no market filter. The production volume-surge-specific gates do not apply. The replay also used the live code's pure indicator and trend-filter functions for comparison, without invoking a scanner or update command.
- RSI(2) < 5 bought the next open; a held close above SMA5 sold the **following** open, with a five-session time limit. Three down closes posted a one-day buy limit at 99% of the signal close, a 1.5% target off the actual fill and a four-session time limit. The third setup bought a failed breakdown of the prior ten-bar low with a strong recovery close, at the next open, with a 2% target and a three-session time limit. A time limit sells at the open after the stated number of held sessions.
- Every trade armed the fixed stop at 97.5% of the actual entry, including gap-improved limit fills. Costs and returns start at the fill, never at the signal close. An opening gap below a live stop sold at the open. For an ambiguous intraday range the stop won; an intraday limit fill required 0.1% penetration and could hit its same-session target only if the close confirmed it. No rounding in adjusted-price units.
- Each window started flat; earlier bars only warmed indicators. The final H+1 index sessions were ineligible for new signals regardless of outcome. For staircase, discovery/validation/latest respectively purged 55/277/186 raw signals, skipped 6,190/5,575/4,344 while occupied, and submitted 21,346/19,258/14,118 orders. Of those, 2/9/6 had no executable entry bar and 9,309/8,671/6,009 limits expired unfilled. No position remained open at a boundary.

## Verification and limits

`test_study.py` passed 14 offline tests, including a next-open rebound that excludes the signal-to-entry gap, target/stop ambiguity, missing-session expiry, loss arithmetic, prefix invariance, the end purge and production screen parity. A separate per-session order-book replay (`verify.py`, no simulator import) checked all 1,512 symbols, all 30,716 selected trades, skipped/expired orders and all six cost/period metric rows. It rehashed all 1,514 inputs. `reproduction.json` records byte-identical metrics, audits and compressed ledger hashes from a fresh two-stage run.

Two cached examples (prices below rounded for display; exact values and OHLC in `verification.json`):

- **360ONE**, signal 2024-01-23, intraday fill 2024-01-24 at 589.7683. That bar covered the 598.6148 target and the 575.0241 stop. The stop filled: **−2.75% net**.
- **63MOONS**, signal 2017-11-09, next-open limit fill on 2017-11-10 at 116.0027, below its planned limit. The resulting stop was 113.1026. On 2017-11-13 the stock opened at 110.2138; the sale at the open lost **5.24% net**. A fixed stop is not a cap on realized loss.

The universe is a later market-cap snapshot, not historical membership. Delistings and historical names outside it are missing. Prices are the cached adjusted series; historical nominal price/turnover cutoffs need not match point-in-time cutoffs. The Nifty index supplies session dates and starts 2016-12-14, so the 200-bar warm-up reduces early discovery coverage. Relative to using raw stock rows, we excluded 4,632 off-index rows and 93 malformed rows across the full cache; 23,825 valid zero-volume bars could warm indicators but not signal or execute. Daily OHLC cannot establish queue priority, partial fills, circuit-lock exits or actual slippage. Overlapping stock positions are unconstrained; the numbers are not portfolio returns or independent observations.

## Reproduce and inspect

Run from `~/personal/swing-scanner/research/stop25_study/reversion/`, using the old checkout's Python. No network, installs or live config edits are needed. Use a new, empty output directory to retain the sealed original.

```sh
PY="$HOME/personal/swing-scanner-old/.venv/bin/python"
"$PY" -B -m unittest -v test_study
"$PY" -B study.py develop --out replay
"$PY" -B study.py latest --out replay
"$PY" -B verify.py --out replay
# Or compare a temporary full rerun with the original manifest on this machine:
"$PY" -B reproduce.py
```

| Artifact | Contents |
|---|---|
| `PREDECLARATION.md`, `study.py` | Frozen protocol and executable experiment |
| `outputs/selection.json`, `outputs/manifest.json`, `outputs/inputs.csv.gz` | Timestamped cutoff, rank, choice, code and output hashes, runtime and all per-file input hashes |
| `outputs/development.csv`, `outputs/selected_metrics.csv` | Exact per-window metrics, count reconciliation, loss magnitude in % and R, and cost sensitivity |
| `outputs/development_audit.json`, `outputs/latest_audit.json` | Date coverage and input quality, including indicator warm-up |
| `outputs/selected_trades.csv.gz` | Complete selected ledger (30,716 rows); symbol, signal/entry/exit dates, prices, cause, costs and net R. `outputs/selected_dev.csv.gz` is the pre-latest checkpoint. Both are local, compressed, ignored by Git and reproducible. |
| `test_study.py`, `unit_tests.log`, `verify.py`, `verification.json`, `reproduce.py`, `reproduction.json` | Tests, independent reconciliation, cached examples and rerun evidence |
