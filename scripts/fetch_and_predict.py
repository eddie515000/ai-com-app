#!/usr/bin/env python3
"""Fetch boat race programs for a date range, predict winners, store results."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from boatrace.pipeline import run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", required=True, help="End date (YYYY-MM-DD, inclusive)")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    stats = run(start=args.start, end=args.end)
    print(
        "done: races_fetched={races_fetched} predictions={predictions} "
        "results={results} errors={errors}".format(**stats)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
