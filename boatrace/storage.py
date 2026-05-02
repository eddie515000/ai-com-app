"""SQLite storage for race cards, predictions, and results."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, Iterator, List, Optional

from .parser import RaceCard


SCHEMA = """
CREATE TABLE IF NOT EXISTS race_cards (
    date TEXT NOT NULL,
    jcd TEXT NOT NULL,
    race_no INTEGER NOT NULL,
    racers_json TEXT NOT NULL,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (date, jcd, race_no)
);

CREATE TABLE IF NOT EXISTS predictions (
    date TEXT NOT NULL,
    jcd TEXT NOT NULL,
    race_no INTEGER NOT NULL,
    lane INTEGER NOT NULL,
    win_prob REAL NOT NULL,
    rank INTEGER NOT NULL,
    model TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (date, jcd, race_no, lane, model)
);

CREATE TABLE IF NOT EXISTS results (
    date TEXT NOT NULL,
    jcd TEXT NOT NULL,
    race_no INTEGER NOT NULL,
    winning_lane INTEGER,
    PRIMARY KEY (date, jcd, race_no)
);
"""


class Storage:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.executescript(SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()

    def save_card(self, card: RaceCard) -> None:
        racers_payload = [r.__dict__ for r in card.racers]
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO race_cards (date, jcd, race_no, racers_json) "
                "VALUES (?, ?, ?, ?)",
                (card.date, card.jcd, card.race_no, json.dumps(racers_payload, ensure_ascii=False)),
            )

    def save_predictions(
        self,
        *,
        date: str,
        jcd: str,
        race_no: int,
        ranked_lanes: List[tuple],
        model: str,
    ) -> None:
        rows = [
            (date, jcd, race_no, lane, prob, rank, model)
            for rank, (lane, prob) in enumerate(ranked_lanes, start=1)
        ]
        with self._connect() as con:
            con.executemany(
                "INSERT OR REPLACE INTO predictions "
                "(date, jcd, race_no, lane, win_prob, rank, model) VALUES (?, ?, ?, ?, ?, ?, ?)",
                rows,
            )

    def save_result(self, *, date: str, jcd: str, race_no: int, winning_lane: Optional[int]) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT OR REPLACE INTO results (date, jcd, race_no, winning_lane) VALUES (?, ?, ?, ?)",
                (date, jcd, race_no, winning_lane),
            )

    def latest_predictions(self, limit: int = 50) -> List[sqlite3.Row]:
        sql = """
        SELECT p.date, p.jcd, p.race_no, p.lane, p.win_prob, p.rank, p.model, r.winning_lane
        FROM predictions p
        LEFT JOIN results r
          ON p.date = r.date AND p.jcd = r.jcd AND p.race_no = r.race_no
        WHERE p.rank = 1
        ORDER BY p.date DESC, p.jcd ASC, p.race_no ASC
        LIMIT ?
        """
        with self._connect() as con:
            return list(con.execute(sql, (limit,)))

    def predictions_for_race(self, *, date: str, jcd: str, race_no: int) -> List[sqlite3.Row]:
        with self._connect() as con:
            return list(
                con.execute(
                    "SELECT lane, win_prob, rank, model FROM predictions "
                    "WHERE date = ? AND jcd = ? AND race_no = ? ORDER BY rank",
                    (date, jcd, race_no),
                )
            )

    def iter_completed_races(self) -> Iterable[sqlite3.Row]:
        sql = """
        SELECT c.date, c.jcd, c.race_no, c.racers_json, r.winning_lane
        FROM race_cards c
        JOIN results r
          ON c.date = r.date AND c.jcd = r.jcd AND c.race_no = r.race_no
        WHERE r.winning_lane IS NOT NULL
        """
        with self._connect() as con:
            yield from con.execute(sql)
