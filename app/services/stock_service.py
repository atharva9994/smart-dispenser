"""
Stock service — deducts stock, checks thresholds, and raises low-stock alerts.
"""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.db.session import db_session
from app.models.alert import AlertType
from app.models.medicine import Medicine
from app.models.stock_log import StockLog

logger = logging.getLogger(__name__)


class StockService:
    def __init__(self, db: Optional[Session] = None) -> None:
        self._db = db

    # ── public API ────────────────────────────────────────────────────────────

    def deduct_stock(self, medicine_id: int, qty: int = 1) -> Medicine:
        """
        Subtract *qty* from medicine.stock_quantity, write a StockLog row,
        and return the updated Medicine.
        """
        if self._db is not None:
            return self._deduct(self._db, medicine_id, qty)
        with db_session() as db:
            return self._deduct(db, medicine_id, qty)

    def check_low_stock(self) -> list[Medicine]:
        """
        Return all medicines at or below their low_stock_threshold and create
        an unresolved low_stock alert for each (per patient on active schedules).
        """
        if self._db is not None:
            return self._check(self._db)
        with db_session() as db:
            return self._check(db)

    def get_stock_status(self, medicine_id: int) -> dict:
        """Return a status dict for *medicine_id*."""
        if self._db is not None:
            return self._status(self._db, medicine_id)
        with db_session() as db:
            return self._status(db, medicine_id)

    # ── internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _deduct(db: Session, medicine_id: int, qty: int) -> Medicine:
        med = db.get(Medicine, medicine_id)
        if med is None:
            raise ValueError(f"Medicine id={medicine_id} not found.")
        if med.stock_quantity < qty:
            logger.warning(
                "Stock deduction: medicine id=%s requested %s but only %s remain.",
                medicine_id, qty, med.stock_quantity,
            )
        med.stock_quantity = max(0, med.stock_quantity - qty)
        log = StockLog(medicine_id=medicine_id, change_qty=-qty, reason="dispense")
        db.add(log)
        db.flush()
        logger.debug(
            "Stock deducted: medicine id=%s new qty=%s", medicine_id, med.stock_quantity
        )
        return med

    def _check(self, db: Session) -> list[Medicine]:
        from app.models.schedule import Schedule  # noqa: PLC0415
        from app.services.alert_service import AlertService  # noqa: PLC0415

        low: list[Medicine] = (
            db.query(Medicine)
            .filter(Medicine.stock_quantity <= Medicine.low_stock_threshold)
            .all()
        )

        alert_svc = AlertService(db)
        for med in low:
            # Find patients currently scheduled for this medicine
            patient_ids = {
                row.patient_id
                for row in db.query(Schedule.patient_id)
                .filter(
                    Schedule.medicine_id == med.id,
                    Schedule.is_active.is_(True),
                )
                .all()
            }
            for pid in patient_ids:
                # Only create alert if one doesn't already exist
                from app.models.alert import Alert  # noqa: PLC0415
                existing = (
                    db.query(Alert)
                    .filter(
                        Alert.patient_id == pid,
                        Alert.medicine_id == med.id,
                        Alert.alert_type == AlertType.low_stock,
                        Alert.is_resolved.is_(False),
                    )
                    .first()
                )
                if existing is None:
                    alert_svc.create_alert(
                        patient_id=pid,
                        medicine_id=med.id,
                        alert_type=AlertType.low_stock,
                        message=(
                            f"Low stock for '{med.name}': "
                            f"{med.stock_quantity} {med.dosage_unit}(s) remaining "
                            f"(threshold: {med.low_stock_threshold})."
                        ),
                    )
                    logger.info(
                        "Low-stock alert created for patient=%s medicine=%s (%s left).",
                        pid, med.id, med.stock_quantity,
                    )

        return low

    @staticmethod
    def _status(db: Session, medicine_id: int) -> dict:
        med = db.get(Medicine, medicine_id)
        if med is None:
            raise ValueError(f"Medicine id={medicine_id} not found.")
        return {
            "medicine_id": med.id,
            "name": med.name,
            "stock_quantity": med.stock_quantity,
            "low_stock_threshold": med.low_stock_threshold,
            "is_low_stock": med.is_low_stock,
            "dosage_unit": med.dosage_unit,
        }
