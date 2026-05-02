"""Smoke tests that don't require network access."""

from __future__ import annotations

from boatrace.parser import (
    RaceCard,
    Racer,
    parse_race_index,
    parse_race_list,
    parse_race_result_first,
)
from boatrace.predictor import HeuristicPredictor


def test_heuristic_prefers_lane_one_with_strong_a1():
    card = RaceCard(date="20260501", jcd="12", race_no=1)
    card.racers = [
        Racer(lane=1, rank="A1", win_rate_national=7.5, motor_win_rate=45.0),
        Racer(lane=2, rank="A2", win_rate_national=6.0, motor_win_rate=35.0),
        Racer(lane=3, rank="B1", win_rate_national=5.0, motor_win_rate=33.0),
        Racer(lane=4, rank="B1", win_rate_national=4.8, motor_win_rate=32.0),
        Racer(lane=5, rank="B2", win_rate_national=4.0, motor_win_rate=28.0),
        Racer(lane=6, rank="B2", win_rate_national=3.8, motor_win_rate=27.0),
    ]
    pred = HeuristicPredictor().predict(card)
    top_lane, top_prob = pred.ranked[0]
    assert top_lane == 1
    assert 0.5 < top_prob < 0.95
    assert abs(sum(p for _, p in pred.ranked) - 1.0) < 1e-6


def test_parse_race_index_extracts_jcd_codes():
    html = """
    <html><body>
      <a href="/owpc/pc/race/racelist?rno=1&jcd=12&hd=20260501">住之江</a>
      <a href="/owpc/pc/race/racelist?rno=1&jcd=24&hd=20260501">大村</a>
      <a href="/owpc/pc/race/racelist?rno=1&jcd=12&hd=20260501">duplicate</a>
    </body></html>
    """
    codes = parse_race_index(html)
    assert codes == ["12", "24"]


def test_parse_race_result_first_handles_missing_data():
    assert parse_race_result_first("<html></html>") is None


def test_parse_race_list_tolerates_unknown_markup():
    # Empty / unknown HTML should yield zero racers, not raise.
    card = parse_race_list("<html></html>", date="20260501", jcd="12", race_no=1)
    assert card.racers == []
    assert card.race_no == 1
