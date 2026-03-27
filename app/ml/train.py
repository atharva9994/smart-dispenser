"""
Training script for MissedDosePredictor.

Usage:
    # 1. Generate data first (if not already done):
    python -m app.ml.generate_data

    # 2. Train:
    python -m app.ml.train

Outputs:
    models_saved/missed_dose_model.pt  — best checkpoint (lowest val loss)
"""

from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from app.ml.model import FEATURE_COLS, MissedDosePredictor

# ── paths ─────────────────────────────────────────────────────────────────────
DATA_PATH  = pathlib.Path("data/training_data.csv")
MODEL_DIR  = pathlib.Path("models_saved")
MODEL_PATH = MODEL_DIR / "missed_dose_model.pt"

# ── hyper-parameters ──────────────────────────────────────────────────────────
VAL_SPLIT   = 0.20
BATCH_SIZE  = 64
EPOCHS      = 50
LR          = 1e-3
SEED        = 42


def _split(X: np.ndarray, y: np.ndarray, val_frac: float, seed: int):
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(X))
    n_val = int(len(X) * val_frac)
    val_idx, train_idx = idx[:n_val], idx[n_val:]
    return X[train_idx], X[val_idx], y[train_idx], y[val_idx]


def _make_loader(X: torch.Tensor, y: torch.Tensor, shuffle: bool) -> DataLoader:
    return DataLoader(
        TensorDataset(X, y),
        batch_size=BATCH_SIZE,
        shuffle=shuffle,
    )


def train() -> None:
    torch.manual_seed(SEED)

    # ── load & validate data ──────────────────────────────────────────────────
    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"{DATA_PATH} not found. Run `python -m app.ml.generate_data` first."
        )
    df = pd.read_csv(DATA_PATH)
    missing = [c for c in FEATURE_COLS + ["missed_next"] if c not in df.columns]
    if missing:
        raise ValueError(f"CSV is missing columns: {missing}")

    X_raw = df[FEATURE_COLS].to_numpy(dtype=np.float32)
    y_raw = df["missed_next"].to_numpy(dtype=np.float32).reshape(-1, 1)

    # ── normalise (z-score) ───────────────────────────────────────────────────
    feat_mean = X_raw.mean(axis=0)
    feat_std  = X_raw.std(axis=0)
    feat_std  = np.where(feat_std == 0, 1.0, feat_std)   # avoid div-by-zero
    X_norm    = (X_raw - feat_mean) / feat_std

    # ── train / val split ────────────────────────────────────────────────────
    X_tr, X_val, y_tr, y_val = _split(X_norm, y_raw, VAL_SPLIT, SEED)

    t_mean = torch.tensor(feat_mean, dtype=torch.float32)
    t_std  = torch.tensor(feat_std,  dtype=torch.float32)

    train_loader = _make_loader(
        torch.tensor(X_tr), torch.tensor(y_tr), shuffle=True
    )
    val_loader = _make_loader(
        torch.tensor(X_val), torch.tensor(y_val), shuffle=False
    )

    print(
        f"Train: {len(X_tr)} samples  |  Val: {len(X_val)} samples  |  "
        f"Pos-rate: {y_raw.mean()*100:.1f}%"
    )

    # ── model, loss, optimiser ────────────────────────────────────────────────
    model     = MissedDosePredictor()
    criterion = nn.BCELoss()
    optimiser = torch.optim.Adam(model.parameters(), lr=LR)

    # ── training loop ─────────────────────────────────────────────────────────
    best_val_loss  = float("inf")
    best_val_epoch = 0
    col_w = len(str(EPOCHS))

    print(f"\n{'Epoch':>{col_w}}  {'Train Loss':>10}  {'Val Loss':>10}  {'Val Acc':>8}")
    print("-" * (col_w + 35))

    for epoch in range(1, EPOCHS + 1):
        # train
        model.train()
        train_loss = 0.0
        for X_b, y_b in train_loader:
            optimiser.zero_grad()
            loss = criterion(model(X_b), y_b)
            loss.backward()
            optimiser.step()
            train_loss += loss.item() * len(X_b)
        train_loss /= len(X_tr)

        # validate
        model.eval()
        val_loss  = 0.0
        correct   = 0
        with torch.no_grad():
            for X_b, y_b in val_loader:
                preds     = model(X_b)
                val_loss += criterion(preds, y_b).item() * len(X_b)
                correct  += ((preds >= 0.5) == y_b.bool()).sum().item()
        val_loss /= len(X_val)
        val_acc   = correct / len(X_val) * 100

        marker = "  ✓ best" if val_loss < best_val_loss else ""
        print(
            f"{epoch:>{col_w}}  {train_loss:>10.4f}  {val_loss:>10.4f}  "
            f"{val_acc:>7.2f}%{marker}"
        )

        if val_loss < best_val_loss:
            best_val_loss  = val_loss
            best_val_epoch = epoch
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            model.save(str(MODEL_PATH), t_mean, t_std)

    print(
        f"\nTraining complete. Best val loss: {best_val_loss:.4f} "
        f"(epoch {best_val_epoch})\n"
        f"Model saved → {MODEL_PATH.resolve()}"
    )


if __name__ == "__main__":
    train()
