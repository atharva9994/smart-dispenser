"""
MissedDosePredictor — PyTorch binary classifier.

Architecture:  Linear(7,32) → ReLU → Dropout(0.2) → Linear(32,16) → ReLU → Linear(16,1) → Sigmoid

FEATURE_COLS defines the canonical feature order used by both train.py and
inference.py. Never change the order without retraining the model.
"""

from __future__ import annotations

import torch
import torch.nn as nn

# ── canonical feature order ───────────────────────────────────────────────────
FEATURE_COLS: list[str] = [
    "hour_of_day",        # 0–23
    "day_of_week",        # 0 (Mon) – 6 (Sun)
    "prev_missed_doses",  # count of missed doses in prior N doses
    "last_delay_minutes", # minutes the most-recent dose was delayed
    "doses_per_day",      # doses scheduled per day
    "adherence_pct",      # rolling adherence percentage 0–100
    "stock_level",        # current stock count
]

N_FEATURES = len(FEATURE_COLS)  # 7


class MissedDosePredictor(nn.Module):
    """Binary classifier that outputs P(missed_next=1)."""

    def __init__(self) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(N_FEATURES, 32),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)

    # ── persistence ───────────────────────────────────────────────────────────

    def save(
        self,
        path: str,
        feature_mean: torch.Tensor,
        feature_std: torch.Tensor,
    ) -> None:
        """
        Save model weights + normalisation statistics to *path*.
        Both tensors must cover FEATURE_COLS in order.
        """
        torch.save(
            {
                "model_state": self.state_dict(),
                "feature_mean": feature_mean,
                "feature_std": feature_std,
            },
            path,
        )

    @classmethod
    def load(
        cls,
        path: str,
        map_location: str | torch.device = "cpu",
    ) -> tuple["MissedDosePredictor", torch.Tensor, torch.Tensor]:
        """
        Load and return (model, feature_mean, feature_std).
        Model is put into eval mode automatically.
        """
        checkpoint = torch.load(path, map_location=map_location, weights_only=True)
        model = cls()
        model.load_state_dict(checkpoint["model_state"])
        model.eval()
        return model, checkpoint["feature_mean"], checkpoint["feature_std"]
