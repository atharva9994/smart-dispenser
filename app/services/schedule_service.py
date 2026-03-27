"""
Schedule service — creates schedules and determines which are due for dispensing.

Scheduled times are stored as a JSON list of "HH:MM" strings.
Due-schedule logic compares each HH:MM slot (in today's UTC date) against the
current time and checks that no dispense event has already fired in the
current SCHEDULER_INTERVAL_SECONDS window.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.db.session import db_session
from app.models.dispense_event import DispenseEvent, DispenseStatus
from app.models.schedule import Schedule

logger = logging.getLogger(__name__)

# A schedule slot is "due" when the wall-clock is within this window past it.
_GRACE_WINDOW = timedelta(seconds=settings.SCHEDULER_INTERVAL_SECONDS * 2)


class ScheduleService:
    def __init__(self, db: Optional[Session] = None) -> None:
        self._db = db

    # ── public API ────────────────────────────────────────────────────────────

    def create_schedule(
        self,
        *,
        patient_id: int,
        medicine_id: int,
        times_per_day: int,
        scheduled_times: list[str],
    ) -> Schedule:
        """
        Persist a new Schedule row.

        Args:
            scheduled_times: list of "HH:MM" strings, length must equal
                             times_per_day.
        """
        if len(scheduled_times) != times_per_day:
            raise ValueError(
                f"times_per_day={times_per_day} but {len(scheduled_times)} "
                "time strings were supplied."
            )
        schedule = Schedule(
            patient_id=patient_id,
            medicine_id=medicine_id,
            times_per_day=times_per_day,
            scheduled_times=scheduled_times,
            is_active=True,
        )
        if self._db is not None:
            self._db.add(schedule)
            self._db.flush()
            return schedule
        with db_session() as db:
            db.add(schedule)
            db.flush()
            return schedule

    def get_due_schedules(self) -> list[tuple[Schedule, str]]:
        """
        Return a list of (Schedule, "HH:MM") pairs where a slot's time has
        passed but no dispense event was recorded in the current window.
        """
        if self._db is not None:
            return self._find_due(self._db)
        with db_session() as db:
            return self._find_due(db)

    def update_next_dispense(self, schedule_id: int) -> Optional[datetime]:
        """
        Compute and log the next upcoming slot for *schedule_id*.
        Returns the computed next datetime (informational; the model has no
        dedicated column for this value).
        """
        if self._db is not None:
            return self._next_slot_for_schedule(self._db, schedule_id)
        with db_session() as db:
            return self._next_slot_for_schedule(db, schedule_id)

    def get_next_dispense_time(self, patient_id: int) -> Optional[datetime]:
        """Return the earliest future dispense slot across all of patient's schedules."""
        if self._db is not None:
            return self._earliest_slot(self._db, patient_id)
        with db_session() as db:
            return self._earliest_slot(db, patient_id)

    # ── internal helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _parse_hhmm(hhmm: str, ref: datetime) -> datetime:
        """Convert "HH:MM" to a timezone-aware datetime on ref's date."""
        h, m = map(int, hhmm.split(":"))
        return ref.replace(hour=h, minute=m, second=0, microsecond=0)

    def _find_due(self, db: Session) -> list[tuple[Schedule, str]]:
        now = datetime.now(timezone.utc)
        window_start = now - _GRACE_WINDOW

        active_schedules: list[Schedule] = (
            db.query(Schedule).filter(Schedule.is_active.is_(True)).all()
        )

        due: list[tuple[Schedule, str]] = []
        for sched in active_schedules:
            for slot in sched.scheduled_times:
                slot_dt = self._parse_hhmm(slot, now)
                if not (window_start <= slot_dt <= now):
                    continue  # slot not in the current window

                # Check whether we already fired for this slot today
                already_dispensed = (
                    db.query(DispenseEvent)
                    .filter(
                        DispenseEvent.schedule_id == sched.id,
                        DispenseEvent.status == DispenseStatus.taken,
                        DispenseEvent.dispensed_at >= window_start,
                        DispenseEvent.dispensed_at <= now,
                    )
                    .first()
                )
                if already_dispensed is None:
                    due.append((sched, slot))
                    logger.debug(
                        "Schedule id=%s slot=%s is due (patient=%s).",
                        sched.id, slot, sched.patient_id,
                    )

        return due

    def _next_slot_for_schedule(self, db: Session, schedule_id: int) -> Optional[datetime]:
        sched = db.get(Schedule, schedule_id)
        if sched is None or not sched.is_active:
            return None
        now = datetime.now(timezone.utc)
        candidates = []
        for slot in sched.scheduled_times:
            slot_dt = self._parse_hhmm(slot, now)
            if slot_dt > now:
                candidates.append(slot_dt)
            else:
                # Tomorrow
                candidates.append(slot_dt + timedelta(days=1))
        if not candidates:
            return None
        nxt = min(candidates)
        logger.debug("Schedule id=%s next slot: %s", schedule_id, nxt)
        return nxt

    def _earliest_slot(self, db: Session, patient_id: int) -> Optional[datetime]:
        schedules = (
            db.query(Schedule)
            .filter(Schedule.patient_id == patient_id, Schedule.is_active.is_(True))
            .all()
        )
        if not schedules:
            return None
        now = datetime.now(timezone.utc)
        candidates = []
        for sched in schedules:
            for slot in sched.scheduled_times:
                slot_dt = self._parse_hhmm(slot, now)
                if slot_dt <= now:
                    slot_dt += timedelta(days=1)
                candidates.append(slot_dt)
        return min(candidates) if candidates else None
