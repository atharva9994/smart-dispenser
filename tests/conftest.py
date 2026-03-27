"""
Shared pytest fixtures.

* In-memory SQLite engine — no Postgres needed for tests.
* StaticPool keeps the same connection so all flush/query calls within one
  test share state without requiring a commit.
* Hardware is mocked at the get_hardware() import point so no GPIO / delays.
"""

from __future__ import annotations

import pathlib
import tempfile
from datetime import datetime, timezone
from typing import Generator
from unittest.mock import MagicMock, patch

import pytest
import torch
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Import the Base that carries all table metadata
from app.models import (  # noqa: F401 — side-effect imports register mappers
    Base,
    Caregiver,
    Medicine,
    Patient,
    PatientCaregiverMap,
    Schedule,
)


# ── database ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def db() -> Generator[Session, None, None]:
    """Fresh in-memory SQLite session per test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)


# ── common ORM objects ────────────────────────────────────────────────────────

@pytest.fixture
def patient(db: Session) -> Patient:
    p = Patient(name="Alice Test", contact="555-0100")
    db.add(p)
    db.flush()
    return p


@pytest.fixture
def medicine(db: Session) -> Medicine:
    m = Medicine(
        name="Aspirin",
        dosage_unit="tablet",
        stock_quantity=20,
        low_stock_threshold=5,
    )
    db.add(m)
    db.flush()
    return m


@pytest.fixture
def schedule(db: Session, patient: Patient, medicine: Medicine) -> Schedule:
    now_slot = datetime.now(timezone.utc).strftime("%H:%M")
    s = Schedule(
        patient_id=patient.id,
        medicine_id=medicine.id,
        times_per_day=2,
        scheduled_times=[now_slot, "23:59"],
        is_active=True,
    )
    db.add(s)
    db.flush()
    return s


# ── hardware mock ─────────────────────────────────────────────────────────────

@pytest.fixture
def mock_hw():
    """
    Patch app.hardware.get_hardware() for the duration of a test.
    dispense_medicine() is a no-op so tests run instantly.
    """
    hw = MagicMock()
    hw.dispense_medicine.return_value = None
    hw.set_indicator_light.return_value = None
    hw.read_button_state.return_value = False
    hw.get_sensor_reading.return_value = {
        "stock_count": 10, "tray_occupied": False, "temperature_c": 22.0
    }
    # Patch where the name is *used*, not where it is defined.
    # dispense_service.py does `from app.hardware import get_hardware`, so the
    # bound name lives in that module's namespace.
    with patch("app.services.dispense_service.get_hardware", return_value=hw):
        yield hw


# ── saved model helper (used by test_inference.py) ───────────────────────────

@pytest.fixture
def saved_model_path() -> Generator[str, None, None]:
    """
    Save a randomly-initialised MissedDosePredictor to a temp file so
    inference tests can load a real checkpoint without running training.
    """
    from app.ml.model import FEATURE_COLS, MissedDosePredictor

    model = MissedDosePredictor()
    n = len(FEATURE_COLS)
    mean = torch.zeros(n)
    std  = torch.ones(n)

    with tempfile.NamedTemporaryFile(suffix=".pt", delete=False) as f:
        tmp_path = f.name

    model.save(tmp_path, mean, std)
    yield tmp_path
    pathlib.Path(tmp_path).unlink(missing_ok=True)
