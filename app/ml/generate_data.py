"""
Synthetic training-data generator.

Produces 2 000 rows with realistic correlations between the 7 input features
and the binary label `missed_next`.  Run directly:

    python -m app.ml.generate_data

Output: data/training_data.csv
"""

from __future__ import annotations

import os
import pathlib

import numpy as np
import pandas as pd

from app.ml.model import FEATURE_COLS

OUTPUT_PATH = pathlib.Path("data/training_data.csv")
N_SAMPLES = 2_000
SEED = 42


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def generate(n: int = N_SAMPLES, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    # ── sample features ───────────────────────────────────────────────────────
    hour_of_day        = rng.integers(0, 24, size=n)
    day_of_week        = rng.integers(0, 7, size=n)
    prev_missed_doses  = rng.integers(0, 6, size=n)          # 0–5
    last_delay_minutes = rng.integers(0, 121, size=n)        # 0–120
    doses_per_day      = rng.integers(1, 5, size=n)          # 1–4
    adherence_pct      = rng.uniform(0, 100, size=n)
    stock_level        = rng.integers(0, 31, size=n)         # 0–30

    # ── compute miss probability via a logistic model ─────────────────────────
    # Each coefficient encodes a realistic relationship:
    #   • more previous misses        → higher risk
    #   • longer recent delay         → higher risk
    #   • lower adherence             → higher risk
    #   • very early (0–6) or late night (21–23) → higher risk
    #   • weekend (Sat/Sun)           → slightly higher risk
    #   • low stock (< 5)             → higher risk
    off_hours   = ((hour_of_day < 7) | (hour_of_day > 20)).astype(float)
    is_weekend  = (day_of_week >= 5).astype(float)
    low_stock   = (stock_level < 5).astype(float)

    logit = (
        -2.50
        + 0.55  * prev_missed_doses
        + 0.012 * last_delay_minutes
        - 0.030 * adherence_pct
        + 0.40  * off_hours
        + 0.30  * is_weekend
        + 0.60  * low_stock
        + 0.10  * (doses_per_day - 2)   # more doses/day → slightly harder to keep up
    )

    miss_prob = _sigmoid(logit)
    missed_next = rng.binomial(1, miss_prob).astype(int)

    # ── assemble DataFrame ────────────────────────────────────────────────────
    df = pd.DataFrame(
        {
            "hour_of_day":        hour_of_day,
            "day_of_week":        day_of_week,
            "prev_missed_doses":  prev_missed_doses,
            "last_delay_minutes": last_delay_minutes,
            "doses_per_day":      doses_per_day,
            "adherence_pct":      adherence_pct.round(2),
            "stock_level":        stock_level,
            "missed_next":        missed_next,
        }
    )

    # Sanity-check column order matches FEATURE_COLS
    assert list(df.columns[:-1]) == FEATURE_COLS, "Column order mismatch!"

    missed_rate = missed_next.mean() * 100
    print(f"Generated {n} samples — missed_next rate: {missed_rate:.1f}%")
    return df


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df = generate()
    df.to_csv(OUTPUT_PATH, index=False)
    print(f"Saved → {OUTPUT_PATH.resolve()}")


if __name__ == "__main__":
    main()
