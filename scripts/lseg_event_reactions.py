#!/usr/bin/env python3
"""Print LSEG daily-close reactions for filing Accepted times in a CSV file."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READER = ROOT / "skills" / "filing-valuation-worksheet" / "scripts" / "market_data_reader.py"
SPEC = importlib.util.spec_from_file_location("market_data_reader", READER)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)
lseg_history = MODULE.lseg_history
rows_from_history = MODULE.rows_from_history


def before_after(rows: list[dict], accepted: dt.datetime):
    before_cutoff = accepted.date() if accepted.time() > dt.time(16, 0) else accepted.date() - dt.timedelta(days=1)
    after_cutoff = accepted.date() + dt.timedelta(days=1) if accepted.time() > dt.time(16, 0) else accepted.date()
    before = [row for row in rows if row["date"] <= before_cutoff.isoformat()]
    after = [row for row in rows if row["date"] >= after_cutoff.isoformat()]
    return (before[-1] if before else None, after[0] if after else None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ticker", required=True)
    parser.add_argument("--events", required=True, type=Path, help="CSV with accepted_time_eastern column")
    args = parser.parse_args()
    events = list(csv.DictReader(args.events.open(encoding="utf-8")))
    accepted = [dt.datetime.strptime(row["accepted_time_eastern"], "%Y-%m-%d %H:%M:%S") for row in events]
    if not accepted:
        raise ValueError("events CSV has no rows")
    start = min(value.date() for value in accepted) - dt.timedelta(days=7)
    end = max(value.date() for value in accepted) + dt.timedelta(days=7)
    ric, history = lseg_history(args.ticker, start.isoformat(), end.isoformat())
    rows = sorted(rows_from_history(history), key=lambda row: row["date"])
    print("ticker | ric | accepted time (Eastern) | close before | close after | reaction")
    for value in accepted:
        before, after = before_after(rows, value)
        if not before or not after:
            reaction = "not available"
        else:
            change = (after["close"] / before["close"] - 1) * 100
            reaction = f"{change:.2f}%"
        print(f"{args.ticker.upper()} | {ric} | {value:%Y-%m-%d %H:%M:%S} | {before or 'not available'} | {after or 'not available'} | {reaction}")


if __name__ == "__main__":
    main()
