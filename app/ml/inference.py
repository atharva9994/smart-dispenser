"""
MissedDoseInference — loads the trained model once and exposes a predict()
method for use by the FastAPI prediction endpoint.

Usage:
    from app.ml.inference import MissedDoseInference

    inf = MissedDoseInference()          # loads model from settings.MODEL_PATH
    result = inf.predict({
        "hour_of_day": 8,
        "day_of_week": 1,
        "prev_missed_doses": 0,
        "last_delay_minutes": 5,
        "doses_per_day": 2,
        "adherence_pct": 85.0,
        "stock_level": 12,
    })
    # {"probability": 0.14, "risk_label": "low", "confidence": 0.72}
"""

from __future__ import annotations

import logging
from functools import cached_property
from typing import Literal

import torch

from app.config import settings
from app.ml.model import FEATURE_COLS, MissedDosePredictor

logger = logging.getLogger(__name__)

RiskLabel = Literal["low", "medium", "high"]


def _risk_label(prob: float) -> RiskLabel:
    if prob < 0.30:
        return "low"
    if prob < 0.60:
        return "medium"
    return "high"


def _confidence(prob: float) -> float:
    """Distance from the decision boundary (0.5), scaled to [0, 1]."""
    return round(2.0 * abs(prob - 0.5), 4)


class MissedDoseInference:
    """
    Thin wrapper around MissedDosePredictor for production inference.

    The model and normalization stats are loaded lazily on first use and
    cached for the lifetime of the instance — safe to keep as a module-level
    singleton in the FastAPI app.
    """

    def __init__(self, model_path: str | None = None) -> None:
        self._model_path = model_path or settings.MODEL_PATH

    # ── lazy-load ──────────────────────────────────────────────────────────────

    @cached_property
    def _checkpoint(
        self,
    ) -> tuple[MissedDosePredictor, torch.Tensor, torch.Tensor]:
        logger.info("Loading MissedDosePredictor from '%s'.", self._model_path)
        try:
            model, mean, std = MissedDosePredictor.load(self._model_path)
        except FileNotFoundError as exc:
            raise RuntimeError(
                f"Model file not found at '{self._model_path}'. "
                "Run `python -m app.ml.train` to generate it."
            ) from exc
        return model, mean, std

    # ── public API ─────────────────────────────────────────────────────────────

    def predict(self, features: dict[str, float]) -> dict:
        """
        Args:
            features: dict with keys matching FEATURE_COLS (order-independent).

        Returns:
            {
                "probability": float,   # P(missed_next=1), 0–1
                "risk_label":  str,     # "low" | "medium" | "high"
                "confidence":  float,   # 0–1, distance from decision boundary
            }

        Raises:
            ValueError:  if any expected feature key is missing.
            RuntimeError: if the model file has not been trained yet.
        """
        missing = [k for k in FEATURE_COLS if k not in features]
        if missing:
            raise ValueError(f"Missing feature(s): {missing}")

        model, feat_mean, feat_std = self._checkpoint

        # Build tensor in canonical column order
        raw = torch.tensor(
            [float(features[k]) for k in FEATURE_COLS],
            dtype=torch.float32,
        )
        normalised = (raw - feat_mean) / feat_std
        x = normalised.unsqueeze(0)   # shape [1, 7]

        with torch.no_grad():
            prob = float(model(x).squeeze())

        prob = round(prob, 4)
        return {
            "probability": prob,
            "risk_label":  _risk_label(prob),
            "confidence":  _confidence(prob),
        }

    def is_model_available(self) -> bool:
        """Return True if the model file exists on disk."""
        import pathlib
        return pathlib.Path(self._model_path).exists()


# ── module-level singleton (imported by the FastAPI prediction route) ─────────
predictor = MissedDoseInference()
