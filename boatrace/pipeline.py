"""End-to-end fetch → parse → predict → store pipeline."""

from __future__ import annotations

import datetime as dt
import logging
from typing import Iterable, List

from dateutil import parser as date_parser

from .config import Config
from .fetcher import Fetcher
from .parser import (
    STADIUM_CODES,
    parse_race_index,
    parse_race_list,
    parse_race_result_first,
)
from .predictor import HeuristicPredictor, LearnedPredictor, choose_predictor
from .storage import Storage


log = logging.getLogger(__name__)

# Most race meetings have 12 races (1R..12R).
RACES_PER_DAY = 12


def daterange(start: str, end: str) -> List[str]:
    s = date_parser.parse(start).date()
    e = date_parser.parse(end).date()
    if e < s:
        raise ValueError(f"end ({end}) is before start ({start})")
    out: List[str] = []
    cur = s
    while cur <= e:
        out.append(cur.strftime("%Y%m%d"))
        cur += dt.timedelta(days=1)
    return out


def run(*, start: str, end: str, predict_only_future: bool = False) -> dict:
    config = Config.from_env()
    storage = Storage(config.db_path)
    fetcher = Fetcher(config)
    today = dt.date.today().strftime("%Y%m%d")

    stats = {"races_fetched": 0, "predictions": 0, "results": 0, "errors": 0}

    for date_str in daterange(start, end):
        try:
            index_html = fetcher.race_index(date_str)
        except Exception as exc:
            log.warning("index fetch failed for %s: %s", date_str, exc)
            stats["errors"] += 1
            continue

        jcd_codes = parse_race_index(index_html) or STADIUM_CODES
        log.info("date=%s jcd_count=%d", date_str, len(jcd_codes))

        for jcd in jcd_codes:
            for race_no in range(1, RACES_PER_DAY + 1):
                try:
                    list_html = fetcher.race_list(jcd=jcd, race_no=race_no, date_yyyymmdd=date_str)
                    card = parse_race_list(list_html, date=date_str, jcd=jcd, race_no=race_no)
                except Exception as exc:
                    log.debug("racelist skip %s/%s/%d: %s", date_str, jcd, race_no, exc)
                    continue
                if len(card.racers) < 4:
                    continue

                storage.save_card(card)
                stats["races_fetched"] += 1

                predictor = choose_predictor(storage)
                pred = predictor.predict(card)
                if pred.ranked:
                    storage.save_predictions(
                        date=date_str,
                        jcd=jcd,
                        race_no=race_no,
                        ranked_lanes=pred.ranked,
                        model=pred.model,
                    )
                    stats["predictions"] += 1

                if date_str <= today:
                    try:
                        result_html = fetcher.race_result(
                            jcd=jcd, race_no=race_no, date_yyyymmdd=date_str
                        )
                        winning_lane = parse_race_result_first(result_html)
                    except Exception:
                        winning_lane = None
                    if winning_lane:
                        storage.save_result(
                            date=date_str, jcd=jcd, race_no=race_no, winning_lane=winning_lane
                        )
                        stats["results"] += 1

    return stats
