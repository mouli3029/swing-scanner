"""Copy a local ledger into PostgreSQL without overwriting existing rows."""
import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .config import load_config
from .ledger import connect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Existing desk.sqlite3 file")
    args = parser.parse_args()
    if not os.getenv("DATABASE_URL", "").startswith(("postgresql://", "postgres://")):
        parser.error("Set DATABASE_URL to the destination PostgreSQL URL first")
    if not args.source.is_file():
        parser.error("Source SQLite file does not exist")
    with closing(sqlite3.connect(args.source.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        scans = source.execute("SELECT day, meta FROM scans").fetchall()
        plans = source.execute("SELECT day, symbol, plan, outcome FROM plans").fetchall()
    with closing(connect(load_config())) as target, target:
        target.executemany("INSERT INTO scans VALUES (?, ?) ON CONFLICT(day) DO NOTHING", scans)
        target.executemany("INSERT INTO plans VALUES (?, ?, ?, ?) ON CONFLICT(day, symbol) DO NOTHING", plans)
    print(f"Processed {len(scans)} scans and {len(plans)} plans. Existing destination rows were preserved.")


if __name__ == "__main__":
    main()
