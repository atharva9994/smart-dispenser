"""
test_dispense_service.py — DispenseService unit tests.

Hardware is mocked so no GPIO / servo delays occur.
All DB operations use the in-memory SQLite session from conftest.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import Session

from app.models.adherence_log import AdherenceLog
from app.models.dispense_event import DispenseEvent, DispenseStatus
from app.models.medicine import Medicine
from app.models.patient import Patient
from app.models.schedule import Schedule
from app.models.stock_log import StockLog
from app.services.dispense_service import DispenseService


class TestTriggerDispense:
    def test_creates_dispense_event(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        svc = DispenseService(db)
        event = svc.trigger_dispense(
            schedule_id=None,
            patient_id=patient.id,
            medicine_id=medicine.id,
            triggered_by="test_runner",
        )

        assert event.id is not None
        assert event.patient_id == patient.id
        assert event.medicine_id == medicine.id
        assert event.triggered_by == "test_runner"
        assert event.status == DispenseStatus.taken

    def test_hardware_called_once(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        DispenseService(db).trigger_dispense(
            schedule_id=None,
            patient_id=patient.id,
            medicine_id=medicine.id,
        )
        mock_hw.dispense_medicine.assert_called_once()

    def test_stock_deducted_after_dispense(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        initial_stock = medicine.stock_quantity  # 20
        DispenseService(db).trigger_dispense(
            schedule_id=None,
            patient_id=patient.id,
            medicine_id=medicine.id,
        )
        db.refresh(medicine)
        assert medicine.stock_quantity == initial_stock - 1

    def test_stock_log_written(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        DispenseService(db).trigger_dispense(
            schedule_id=None,
            patient_id=patient.id,
            medicine_id=medicine.id,
        )
        log = (
            db.query(StockLog)
            .filter(StockLog.medicine_id == medicine.id)
            .first()
        )
        assert log is not None
        assert log.change_qty == -1
        assert log.reason == "dispense"

    def test_adherence_log_created(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        DispenseService(db).trigger_dispense(
            schedule_id=None,
            patient_id=patient.id,
            medicine_id=medicine.id,
        )
        # _upsert_adherence does db.add() but no db.flush().  With autoflush=False
        # the pending AdherenceLog is invisible to subsequent queries until we
        # flush explicitly.
        db.flush()
        adh = (
            db.query(AdherenceLog)
            .filter(
                AdherenceLog.patient_id == patient.id,
                AdherenceLog.date == date.today(),
            )
            .first()
        )
        assert adh is not None
        assert adh.taken_doses >= 1
        assert 0 < adh.adherence_pct <= 100

    def test_second_dispense_increments_adherence(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        schedule: Schedule,
        mock_hw: MagicMock,
    ) -> None:
        svc = DispenseService(db)
        # First dispense as `manual` — excluded from the `status == taken`
        # count, so the taken baseline stays at 0.
        svc.trigger_dispense(
            schedule_id=schedule.id,
            patient_id=patient.id,
            medicine_id=medicine.id,
            status=DispenseStatus.manual,
        )
        # Flush so the AdherenceLog row (taken_doses=1) is written to SQLite
        # and is visible to the second call's _upsert_adherence query.
        db.flush()

        # Second dispense as `taken` — count finds 1 flushed taken event,
        # adds the service's +1, and updates taken_doses to 2.
        svc.trigger_dispense(
            schedule_id=schedule.id,
            patient_id=patient.id,
            medicine_id=medicine.id,
            status=DispenseStatus.taken,
        )
        db.flush()
        adh = (
            db.query(AdherenceLog)
            .filter(
                AdherenceLog.patient_id == patient.id,
                AdherenceLog.date == date.today(),
            )
            .first()
        )
        assert adh.taken_doses == 2

    def test_dispense_with_manual_status(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        event = DispenseService(db).trigger_dispense(
            schedule_id=None,
            patient_id=patient.id,
            medicine_id=medicine.id,
            status=DispenseStatus.manual,
            triggered_by="manual_button",
        )
        assert event.status == DispenseStatus.manual


class TestGetDispenseHistory:
    def test_returns_events_in_desc_order(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        svc = DispenseService(db)
        svc.trigger_dispense(
            schedule_id=None, patient_id=patient.id, medicine_id=medicine.id
        )
        svc.trigger_dispense(
            schedule_id=None, patient_id=patient.id, medicine_id=medicine.id
        )

        history = svc.get_dispense_history(patient.id, limit=10)
        assert len(history) == 2
        # Most recent first
        assert history[0].dispensed_at >= history[1].dispensed_at

    def test_limit_respected(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        svc = DispenseService(db)
        for _ in range(5):
            svc.trigger_dispense(
                schedule_id=None, patient_id=patient.id, medicine_id=medicine.id
            )

        history = svc.get_dispense_history(patient.id, limit=3)
        assert len(history) == 3

    def test_only_returns_events_for_patient(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        mock_hw: MagicMock,
    ) -> None:
        other = Patient(name="Other Patient")
        db.add(other)
        db.flush()

        svc = DispenseService(db)
        svc.trigger_dispense(
            schedule_id=None, patient_id=patient.id, medicine_id=medicine.id
        )
        svc.trigger_dispense(
            schedule_id=None, patient_id=other.id, medicine_id=medicine.id
        )

        history = svc.get_dispense_history(patient.id)
        assert all(e.patient_id == patient.id for e in history)
        assert len(history) == 1

    def test_empty_history_for_new_patient(self, db: Session, patient: Patient) -> None:
        history = DispenseService(db).get_dispense_history(patient.id)
        assert history == []
