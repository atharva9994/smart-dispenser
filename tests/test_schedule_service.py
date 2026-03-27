"""
test_schedule_service.py — ScheduleService unit tests.

get_due_schedules relies on datetime.now(); we patch it to a fixed instant
so tests aren't sensitive to the wall-clock second they run on.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Session

from app.models.medicine import Medicine
from app.models.patient import Patient
from app.models.schedule import Schedule
from app.services.schedule_service import ScheduleService

# A fixed "now" used in due-schedule tests
_FIXED_NOW = datetime(2026, 3, 27, 14, 30, 10, tzinfo=timezone.utc)  # 14:30:10
_SLOT_IN_WINDOW = "14:30"   # 14:30:00 — 10s before _FIXED_NOW → inside 20 s window
_SLOT_FUTURE    = "23:59"   # always in the future relative to _FIXED_NOW
_SLOT_PAST      = "08:00"   # well outside the window


class TestCreateSchedule:
    def test_creates_schedule(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        svc  = ScheduleService(db)
        sched = svc.create_schedule(
            patient_id=patient.id,
            medicine_id=medicine.id,
            times_per_day=2,
            scheduled_times=["08:00", "20:00"],
        )
        assert sched.id is not None
        assert sched.patient_id == patient.id
        assert sched.medicine_id == medicine.id
        assert sched.times_per_day == 2
        assert sched.scheduled_times == ["08:00", "20:00"]
        assert sched.is_active is True

    def test_mismatch_raises_value_error(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        with pytest.raises(ValueError, match="times_per_day=3"):
            ScheduleService(db).create_schedule(
                patient_id=patient.id,
                medicine_id=medicine.id,
                times_per_day=3,
                scheduled_times=["08:00"],  # only 1, not 3
            )

    def test_single_dose_schedule(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        sched = ScheduleService(db).create_schedule(
            patient_id=patient.id,
            medicine_id=medicine.id,
            times_per_day=1,
            scheduled_times=["12:00"],
        )
        assert sched.times_per_day == 1
        assert sched.scheduled_times == ["12:00"]

    def test_inactive_by_default_is_false(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        sched = ScheduleService(db).create_schedule(
            patient_id=patient.id,
            medicine_id=medicine.id,
            times_per_day=1,
            scheduled_times=["09:00"],
        )
        assert sched.is_active is True


class TestGetDueSchedules:
    def _make_schedule(
        self,
        db: Session,
        patient: Patient,
        medicine: Medicine,
        slots: list[str],
    ) -> Schedule:
        svc = ScheduleService(db)
        return svc.create_schedule(
            patient_id=patient.id,
            medicine_id=medicine.id,
            times_per_day=len(slots),
            scheduled_times=slots,
        )

    def test_due_slot_is_returned(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        self._make_schedule(db, patient, medicine, [_SLOT_IN_WINDOW, _SLOT_FUTURE])

        with patch(
            "app.services.schedule_service.datetime",
            wraps=datetime,
        ) as mock_dt:
            mock_dt.now.return_value = _FIXED_NOW
            due = ScheduleService(db).get_due_schedules()

        assert len(due) == 1
        sched, slot = due[0]
        assert slot == _SLOT_IN_WINDOW

    def test_future_slot_not_returned(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        self._make_schedule(db, patient, medicine, [_SLOT_FUTURE])

        with patch(
            "app.services.schedule_service.datetime",
            wraps=datetime,
        ) as mock_dt:
            mock_dt.now.return_value = _FIXED_NOW
            due = ScheduleService(db).get_due_schedules()

        assert due == []

    def test_past_slot_outside_window_not_returned(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        self._make_schedule(db, patient, medicine, [_SLOT_PAST])

        with patch(
            "app.services.schedule_service.datetime",
            wraps=datetime,
        ) as mock_dt:
            mock_dt.now.return_value = _FIXED_NOW
            due = ScheduleService(db).get_due_schedules()

        assert due == []

    def test_inactive_schedule_not_returned(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        sched = self._make_schedule(db, patient, medicine, [_SLOT_IN_WINDOW])
        sched.is_active = False
        db.flush()

        with patch(
            "app.services.schedule_service.datetime",
            wraps=datetime,
        ) as mock_dt:
            mock_dt.now.return_value = _FIXED_NOW
            due = ScheduleService(db).get_due_schedules()

        assert due == []

    def test_already_dispensed_slot_not_returned(
        self, db: Session, patient: Patient, medicine: Medicine, mock_hw
    ) -> None:
        from app.models.dispense_event import DispenseEvent, DispenseStatus

        sched = self._make_schedule(db, patient, medicine, [_SLOT_IN_WINDOW])

        # Record a dispense event inside the window
        ev = DispenseEvent(
            schedule_id=sched.id,
            patient_id=patient.id,
            medicine_id=medicine.id,
            dispensed_at=_FIXED_NOW - timedelta(seconds=5),
            status=DispenseStatus.taken,
            triggered_by="test",
        )
        db.add(ev)
        db.flush()

        with patch(
            "app.services.schedule_service.datetime",
            wraps=datetime,
        ) as mock_dt:
            mock_dt.now.return_value = _FIXED_NOW
            due = ScheduleService(db).get_due_schedules()

        assert due == []


class TestNextDispenseTime:
    def test_returns_future_datetime(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        ScheduleService(db).create_schedule(
            patient_id=patient.id,
            medicine_id=medicine.id,
            times_per_day=1,
            scheduled_times=["23:59"],
        )
        nxt = ScheduleService(db).get_next_dispense_time(patient.id)
        assert nxt is not None
        assert nxt > datetime.now(timezone.utc)

    def test_returns_none_for_no_schedules(
        self, db: Session, patient: Patient
    ) -> None:
        nxt = ScheduleService(db).get_next_dispense_time(patient.id)
        assert nxt is None

    def test_returns_tomorrow_for_past_slot(
        self, db: Session, patient: Patient, medicine: Medicine
    ) -> None:
        # slot 00:01 is already past for most of the day
        ScheduleService(db).create_schedule(
            patient_id=patient.id,
            medicine_id=medicine.id,
            times_per_day=1,
            scheduled_times=["00:01"],
        )
        nxt = ScheduleService(db).get_next_dispense_time(patient.id)
        assert nxt is not None
        # The returned datetime must be in the future
        assert nxt > datetime.now(timezone.utc)

    def test_update_next_dispense_returns_datetime(
        self, db: Session, patient: Patient, medicine: Medicine, schedule: Schedule
    ) -> None:
        nxt = ScheduleService(db).update_next_dispense(schedule.id)
        assert nxt is not None
        assert isinstance(nxt, datetime)
        assert nxt.tzinfo is not None

    def test_update_next_dispense_for_inactive_returns_none(
        self, db: Session, patient: Patient, medicine: Medicine, schedule: Schedule
    ) -> None:
        schedule.is_active = False
        db.flush()
        nxt = ScheduleService(db).update_next_dispense(schedule.id)
        assert nxt is None
