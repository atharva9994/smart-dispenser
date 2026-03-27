"""
Central configuration loaded from environment variables / .env file.
All modules import settings from here — never read os.environ directly elsewhere.
"""

from __future__ import annotations

import os
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


class Settings:
    # ── Database ──────────────────────────────────────────────────────────────
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
    DB_NAME: str = os.getenv("DB_NAME", "smart_dispenser")
    DB_USER: str = os.getenv("DB_USER", "postgres")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "postgres")

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    # ── FastAPI ───────────────────────────────────────────────────────────────
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", "8000"))
    API_BASE_URL: str = os.getenv("API_BASE_URL", "http://localhost:8000")

    # ── Hardware layer ────────────────────────────────────────────────────────
    # "simulated" → use SimulatedGPIO  |  "rpi" → use RaspberryPiGPIO
    HARDWARE_BACKEND: str = os.getenv("HARDWARE_BACKEND", "simulated")

    # ── Scheduler ─────────────────────────────────────────────────────────────
    # How often (seconds) the dispense scheduler polls pending schedules
    SCHEDULER_INTERVAL_SECONDS: int = int(os.getenv("SCHEDULER_INTERVAL_SECONDS", "10"))

    # ── ML model ──────────────────────────────────────────────────────────────
    MODEL_PATH: str = os.getenv("MODEL_PATH", "models_saved/missed_dose_model.pt")
    SYNTHETIC_DATA_PATH: str = os.getenv("SYNTHETIC_DATA_PATH", "data/synthetic_adherence.csv")

    # ── Alerts ────────────────────────────────────────────────────────────────
    LOW_STOCK_THRESHOLD: int = int(os.getenv("LOW_STOCK_THRESHOLD", "5"))

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
