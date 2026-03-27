from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Schedule(Base):
    """
    Defines how often and when a patient should take a specific medicine.

    scheduled_times: JSON list of "HH:MM" strings, e.g. ["08:00", "14:00", "20:00"]
    The scheduler service iterates this list to determine when to fire dispense events.
    """

    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), nullable=False)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    times_per_day: Mapped[int] = mapped_column(Integer, nullable=False)
    # ["08:00", "14:00", "20:00"]
    scheduled_times: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    patient: Mapped["Patient"] = relationship("Patient", back_populates="schedules")  # noqa: F821
    medicine: Mapped["Medicine"] = relationship("Medicine", back_populates="schedules")  # noqa: F821
    dispense_events: Mapped[list["DispenseEvent"]] = relationship(  # noqa: F821
        "DispenseEvent", back_populates="schedule"
    )
    prediction_logs: Mapped[list["PredictionLog"]] = relationship(  # noqa: F821
        "PredictionLog", back_populates="schedule", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<Schedule id={self.id} patient_id={self.patient_id} "
            f"medicine_id={self.medicine_id} times={self.scheduled_times}>"
        )
