"""Win-probability predictor.

Uses a hand-tuned baseline that combines lane bias (the dominant signal in
boat racing — lane 1 wins ~55% of races), the racer's national win rate,
and the motor win rate. The baseline is well-calibrated enough to be useful
even before a learned model is trained, and `LearnedPredictor` upgrades to
multinomial logistic regression once enough labelled races are stored.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Iterable, List, Optional, Tuple

import numpy as np

from .parser import RaceCard, Racer
from .storage import Storage


# Empirical 1着 rate by inside lane in mainstream JLC data. Used as a prior.
LANE_PRIOR = {1: 0.55, 2: 0.17, 3: 0.12, 4: 0.09, 5: 0.05, 6: 0.02}


def _features(racer: Racer) -> List[float]:
    return [
        float(racer.lane),
        racer.win_rate_national if racer.win_rate_national is not None else 5.0,
        racer.win_rate_local if racer.win_rate_local is not None else 5.0,
        racer.motor_win_rate if racer.motor_win_rate is not None else 35.0,
        racer.boat_win_rate if racer.boat_win_rate is not None else 35.0,
        {"A1": 3.0, "A2": 2.0, "B1": 1.0, "B2": 0.0}.get(racer.rank or "", 1.0),
    ]


@dataclass
class PredictionResult:
    """Ordered list of (lane, win_probability), best first."""
    ranked: List[Tuple[int, float]]
    model: str


class HeuristicPredictor:
    """Lane-prior + linear racer/motor adjustment, normalised to a probability."""

    name = "heuristic-v1"

    def predict(self, card: RaceCard) -> PredictionResult:
        scores: dict[int, float] = {}
        for r in card.racers:
            prior = LANE_PRIOR.get(r.lane, 0.05)
            racer_term = (r.win_rate_national or 5.0) - 5.0
            motor_term = (r.motor_win_rate or 35.0) - 35.0
            rank_bonus = {"A1": 0.4, "A2": 0.15, "B1": 0.0, "B2": -0.2}.get(r.rank or "", 0.0)
            score = math.log(prior + 1e-6) + 0.18 * racer_term + 0.012 * motor_term + rank_bonus
            scores[r.lane] = score

        # Softmax over lanes seen in this card.
        if not scores:
            return PredictionResult(ranked=[], model=self.name)
        max_s = max(scores.values())
        exps = {lane: math.exp(s - max_s) for lane, s in scores.items()}
        total = sum(exps.values())
        probs = sorted(((lane, e / total) for lane, e in exps.items()), key=lambda x: -x[1])
        return PredictionResult(ranked=probs, model=self.name)


class LearnedPredictor:
    """Multinomial logistic regression trained on stored results.

    Falls back to the heuristic when there are too few labelled races
    or when sklearn is unavailable.
    """

    name = "logreg-v1"
    MIN_TRAINING_RACES = 80

    def __init__(self, storage: Storage) -> None:
        self.storage = storage
        self._model = None
        self._fallback = HeuristicPredictor()
        self._train()

    def _build_dataset(self) -> Tuple[np.ndarray, np.ndarray]:
        feats: list[list[float]] = []
        labels: list[int] = []
        for row in self.storage.iter_completed_races():
            racers_payload = json.loads(row["racers_json"])
            if len(racers_payload) != 6:
                continue
            row_feats: list[float] = []
            for racer in sorted(racers_payload, key=lambda r: r["lane"]):
                row_feats.extend(_features(Racer(**racer)))
            feats.append(row_feats)
            labels.append(int(row["winning_lane"]) - 1)
        if not feats:
            return np.empty((0, 0)), np.empty((0,), dtype=int)
        return np.asarray(feats, dtype=float), np.asarray(labels, dtype=int)

    def _train(self) -> None:
        X, y = self._build_dataset()
        if len(y) < self.MIN_TRAINING_RACES:
            return
        try:
            from sklearn.linear_model import LogisticRegression
            from sklearn.preprocessing import StandardScaler
            from sklearn.pipeline import make_pipeline
        except ImportError:
            return
        unique = np.unique(y)
        if len(unique) < 2:
            return
        model = make_pipeline(
            StandardScaler(),
            LogisticRegression(max_iter=500, multi_class="multinomial"),
        )
        model.fit(X, y)
        self._model = model

    def predict(self, card: RaceCard) -> PredictionResult:
        if self._model is None or len(card.racers) != 6:
            return self._fallback.predict(card)
        row_feats: list[float] = []
        for r in sorted(card.racers, key=lambda r: r.lane):
            row_feats.extend(_features(r))
        proba = self._model.predict_proba(np.asarray([row_feats]))[0]
        # Map class index back to lane (class i corresponds to lane i+1).
        pairs: list[tuple[int, float]] = []
        for cls_idx, p in enumerate(proba):
            lane = int(self._model.classes_[cls_idx]) + 1
            pairs.append((lane, float(p)))
        pairs.sort(key=lambda x: -x[1])
        return PredictionResult(ranked=pairs, model=self.name)


def choose_predictor(storage: Storage) -> "LearnedPredictor | HeuristicPredictor":
    learned = LearnedPredictor(storage)
    if learned._model is not None:
        return learned
    return HeuristicPredictor()
