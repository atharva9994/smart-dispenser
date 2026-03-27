"""
Dispense service — orchestrates the hardware dispense action, persistence,
stock deduction, and adherence tracking.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.db.session import db_session
from app.hardware import get_hardware
from app.models.adherence_log import AdherenceLog
from app.models.dispense_event import DispenseEvent, DispenseStatus
from app.models.schedule import Schedule

logger = logging.getLogger(__name__)


class DispenseService:
    def __init__(self, db: Optional[Session] = None) -> None:
        # Accept an injected session (FastAPI) or open one internally (scheduler).
        self._db = db

    # ── public API ────────────────────────────────────────────────────────────

    def trigger_dispense(
        self,
        *,
        schedule_id: Optional[int],
        patient_id: int,
        medicine_id: int,
        triggered_by: str = "scheduler",
        status: DispenseStatus = DispenseStatus.taken,
    ) -> DispenseEvent:
        """
        Actuate the dispenser, record the event, deduct stock, and update
        today's adherence log. Returns the saved DispenseEvent.
        """
        if self._db is not None:
            return self._do_dispense(
                self._db,
                schedule_id=schedule_id,
                patient_id=patient_id,
                medicine_id=medicine_id,
                triggered_by=triggered_by,
                status=status,
            )
        with db_session() as db:
            return self._do_dispense(
                db,
                schedule_id=schedule_id,
                patient_id=patient_id,
                medicine_id=medicine_id,
                triggered_by=triggered_by,
                status=status,
            )

    def get_next_dispense(self, patient_id: int) -> Optional[datetime]:
        """Return the next scheduled dispense datetime for *patient_id*."""
        if self._db is not None:
            return self._compute_next_dispense(self._db, patient_id)
        with db_session() as db:
            return self._compute_next_dispense(db, patient_id)

    def get_dispense_history(
        self, patient_id: int, limit: int = 20
    ) -> list[DispenseEvent]:
        """Return the *limit* most-recent dispense events for *patient_id*."""
        if self._db is not None:
            return self._fetch_history(self._db, patient_id, limit)
        with db_session() as db:
            return self._fetch_history(db, patient_id, limit)

    # ── internal helpers ──────────────────────────────────────────────────────

    def _do_dispense(
        self,
        db: Session,
        *,
        schedule_id: Optional[int],
        patient_id: int,
        medicine_id: int,
        triggered_by: str,
        status: DispenseStatus,
    ) -> DispenseEvent:
        logger.info(
            "Triggering dispense — patient=%s medicine=%s via '%s'",
            patient_id, medicine_id, triggered_by,
        )

        # 1. Actuate hardware
        hw = get_hardware()
        hw.dispense_medicine()

        # 2. Persist dispense event
        event = DispenseEvent(
            schedule_id=schedule_id,
            patient_id=patient_id,
            medicine_id=medicine_id,
            dispensed_at=datetime.now(timezone.utc),
            status=status,
            triggered_by=triggered_by,
        )
        db.add(event)
        db.flush()  # populate event.id before further writes

        # 3. Deduct stock (import here to avoid circular import)
        from app.services.stock_service import StockService  # noqa: PLC0415
        StockService(db).deduct_stock(medicine_id, qty=1)

        # 4. Update today's adherence log
        self._upsert_adherence(db, patient_id, schedule_id)

        logger.info("DispenseEvent id=%s committed.", event.id)
        return event

    def _upsert_adherence(
        self,
        db: Session,
        patient_id: int,
        schedule_id: Optional[int],
    ) -> None:
        today = date.today()

        # Determine total doses expected today from the patient's active schedules
        total_doses = (
            db.query(Schedule)
            .filter(Schedule.patient_id == patient_id, Schedule.is_active.is_(True))
            .with_entities(Schedule.times_per_day)
            .all()
        )
        expected = sum(row.times_per_day for row in total_doses) if total_doses else 1

        # Count taken doses today
        taken = (
            db.query(DispenseEvent)
            .filter(
                DispenseEvent.patient_id == patient_id,
                DispenseEvent.status == DispenseStatus.taken,
                DispenseEvent.dispensed_at >= datetime.combine(today, datetime.min.time()).replace(tzinfo=timezone.utc),
            )
            .count()
        ) + 1  # +1 for the event we just added (not yet committed)

        adherence_pct = min(round(taken / expected * 100, 2), 100.0)

        row = (
            db.query(AdherenceLog)
            .filter(AdherenceLog.patient_id == patient_id, AdherenceLog.date == today)
            .first()
        )
        if row is None:
            row = AdherenceLog(
                patient_id=patient_id,
                date=today,
                total_doses=expected,
                taken_doses=taken,
                adherence_pct=adherence_pct,
            )
            db.add(row)
        else:
            row.total_doses = expected
            row.taken_doses = taken
            row.adherence_pct = adherence_pct
            row.logged_at = datetime.now(timezone.utc)

    @staticmethod
    def _compute_next_dispense(db: Session, patient_id: int) -> Optional[datetime]:
        from app.services.schedule_service import ScheduleService  # noqa: PLC0415
        return ScheduleService(db).get_next_dispense_time(patient_id)

    @staticmethod
    def _fetch_history(db: Session, patient_id: int, limit: int) -> list[DispenseEvent]:
        return (
            db.query(DispenseEvent)
            .filter(DispenseEvent.patient_id == patient_id)
            .order_by(DispenseEvent.dispensed_at.desc())
            .limit(limit)
            .all()
        )
