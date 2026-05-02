#!/usr/bin/env python3
"""Print the latest top-1 predictions and (where available) actual winners."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tabulate import tabulate

from boatrace.config import Config
from boatrace.storage import Storage


STADIUM_NAMES = {
    "01": "桐生", "02": "戸田", "03": "江戸川", "04": "平和島",
    "05": "多摩川", "06": "浜名湖", "07": "蒲郡", "08": "常滑",
    "09": "津", "10": "三国", "11": "びわこ", "12": "住之江",
    "13": "尼崎", "14": "鳴門", "15": "丸亀", "16": "児島",
    "17": "宮島", "18": "徳山", "19": "下関", "20": "若松",
    "21": "芦屋", "22": "福岡", "23": "唐津", "24": "大村",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args()

    config = Config.from_env()
    storage = Storage(config.db_path)
    rows = storage.latest_predictions(limit=args.limit)
    if not rows:
        print("No predictions stored yet. Run scripts/fetch_and_predict.py first.")
        return 0

    table = []
    hits = total = 0
    for r in rows:
        actual = r["winning_lane"]
        is_hit = actual is not None and int(actual) == int(r["lane"])
        if actual is not None:
            total += 1
            hits += int(is_hit)
        table.append(
            [
                r["date"],
                f"{r['jcd']} {STADIUM_NAMES.get(r['jcd'], '')}",
                f"{r['race_no']}R",
                r["lane"],
                f"{r['win_prob']:.1%}",
                "-" if actual is None else str(actual),
                "○" if is_hit else ("×" if actual is not None else ""),
                r["model"],
            ]
        )

    print(tabulate(
        table,
        headers=["date", "stadium", "race", "pick", "p(win)", "actual", "hit", "model"],
        tablefmt="github",
    ))
    if total:
        print(f"\nhit rate: {hits}/{total} = {hits / total:.1%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
