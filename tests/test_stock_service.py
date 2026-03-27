"""
test_stock_service.py — StockService unit tests.
"""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.models.alert import Alert, AlertType
from app.models.medicine import Medicine
from app.models.patient import Patient
from app.models.schedule import Schedule
from app.models.stock_log import StockLog
from app.services.stock_service import StockService


class TestDeductStock:
    def test_reduces_quantity_by_one(self, db: Session, medicine: Medicine) -> None:
        initial = medicine.stock_quantity
        StockService(db).deduct_stock(medicine.id, qty=1)
        db.refresh(medicine)
        assert medicine.stock_quantity == initial - 1

    def test_reduces_quantity_by_given_amount(
        self, db: Session, medicine: Medicine
    ) -> None:
        StockService(db).deduct_stock(medicine.id, qty=5)
        db.refresh(medicine)
        assert medicine.stock_quantity == 15  # 20 - 5

    def test_does_not_go_below_zero(self, db: Session, medicine: Medicine) -> None:
        """Deducting more than available clamps to 0 with a warning (no exception)."""
        medicine.stock_quantity = 3
        db.flush()
        StockService(db).deduct_stock(medicine.id, qty=10)
        db.refresh(medicine)
        assert medicine.stock_quantity == 0

    def test_stock_log_written(self, db: Session, medicine: Medicine) -> None:
        StockService(db).deduct_stock(medicine.id, qty=2)
        log = (
            db.query(StockLog)
            .filter(StockLog.medicine_id == medicine.id)
            .first()
        )
        assert log is not None
        assert log.change_qty == -2
        assert log.reason == "dispense"

    def test_raises_for_unknown_medicine(self, db: Session) -> None:
        with pytest.raises(ValueError, match="not found"):
            StockService(db).deduct_stock(medicine_id=99999, qty=1)

    def test_multiple_deductions_stack(self, db: Session, medicine: Medicine) -> None:
        svc = StockService(db)
        svc.deduct_stock(medicine.id, qty=3)
        svc.deduct_stock(medicine.id, qty=3)
        db.refresh(medicine)
        assert medicine.stock_quantity == 14  # 20 - 3 - 3


class TestCheckLowStock:
    def _add_schedule(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> Schedule:
        s = Schedule(
            patient_id=patient.id,
            medicine_id=medicine.id,
            times_per_day=1,
            scheduled_times=["08:00"],
            is_active=True,
        )
        db.add(s)
        db.flush()
        return s

    def test_creates_alert_when_below_threshold(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        medicine.stock_quantity = 2      # below threshold of 5
        db.flush()
        self._add_schedule(db, patient, medicine)

        low = StockService(db).check_low_stock()

        assert medicine in low
        alert = (
            db.query(Alert)
            .filter(
                Alert.patient_id == patient.id,
                Alert.medicine_id == medicine.id,
                Alert.alert_type == AlertType.low_stock,
            )
            .first()
        )
        assert alert is not None
        assert alert.is_resolved is False

    def test_no_alert_when_above_threshold(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        # medicine.stock_quantity = 20, threshold = 5 → plenty of stock
        self._add_schedule(db, patient, medicine)

        low = StockService(db).check_low_stock()

        assert low == []
        assert db.query(Alert).count() == 0

    def test_duplicate_alert_not_created(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        medicine.stock_quantity = 1
        db.flush()
        self._add_schedule(db, patient, medicine)

        svc = StockService(db)
        svc.check_low_stock()  # first call creates alert
        svc.check_low_stock()  # second call should not duplicate

        count = (
            db.query(Alert)
            .filter(
                Alert.patient_id == patient.id,
                Alert.alert_type == AlertType.low_stock,
                Alert.is_resolved.is_(False),
            )
            .count()
        )
        assert count == 1

    def test_returns_empty_list_no_medicines(self, db: Session) -> None:
        low = StockService(db).check_low_stock()
        assert low == []

    def test_at_threshold_triggers_alert(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        medicine.stock_quantity = medicine.low_stock_threshold  # exactly at threshold
        db.flush()
        self._add_schedule(db, patient, medicine)

        low = StockService(db).check_low_stock()
        assert medicine in low


class TestGetStockStatus:
    def test_returns_correct_dict(self, db: Session, medicine: Medicine) -> None:
        status = StockService(db).get_stock_status(medicine.id)
        assert status["medicine_id"] == medicine.id
        assert status["name"] == medicine.name
        assert status["stock_quantity"] == medicine.stock_quantity
        assert status["low_stock_threshold"] == medicine.low_stock_threshold
        assert status["is_low_stock"] is False
        assert status["dosage_unit"] == medicine.dosage_unit

    def test_is_low_stock_true_when_below_threshold(
        self, db: Session, medicine: Medicine
    ) -> None:
        medicine.stock_quantity = 1
        db.flush()
        status = StockService(db).get_stock_status(medicine.id)
        assert status["is_low_stock"] is True

    def test_raises_for_unknown_medicine(self, db: Session) -> None:
        with pytest.raises(ValueError, match="not found"):
            StockService(db).get_stock_status(medicine_id=99999)
