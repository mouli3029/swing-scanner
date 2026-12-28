"""Shared paths for the research scripts. Run them from the project root, e.g.
`uv run python research/build_panel.py`. Output goes to data/research/ (git-ignored)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.toml"
OUT = ROOT / "data" / "research"
PANEL = OUT / "panel.parquet"
NIFTY500 = ROOT / "data" / "universe_nifty500.csv"
OUT.mkdir(parents=True, exist_ok=True)
