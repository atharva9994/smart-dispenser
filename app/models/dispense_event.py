from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class DispenseStatus(str, PyEnum):
    taken = "taken"
    missed = "missed"
    manual = "manual"
    remote = "remote"


class DispenseEvent(Base):
    """
    Records every dispense attempt — automatic, manual, or remote-triggered.
    status distinguishes how the event was initiated and whether it was taken.
    """

    __tablename__ = "dispense_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    schedule_id: Mapped[int | None] = mapped_column(
        ForeignKey("schedules.id"), nullable=True
    )  # nullable for ad-hoc manual dispenses not tied to a schedule
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), nullable=False)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    dispensed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    status: Mapped[DispenseStatus] = mapped_column(
        Enum(DispenseStatus, name="dispense_status"),
        nullable=False,
    )
    # Free-text: "scheduler", "manual_button", "api_remote", caregiver name, etc.
    triggered_by: Mapped[str | None] = mapped_column(String(100))

    schedule: Mapped["Schedule | None"] = relationship("Schedule", back_populates="dispense_events")  # noqa: F821
    patient: Mapped["Patient"] = relationship("Patient", back_populates="dispense_events")  # noqa: F821
    medicine: Mapped["Medicine"] = relationship("Medicine", back_populates="dispense_events")  # noqa: F821

    def __repr__(self) -> str:
        return (
            f"<DispenseEvent id={self.id} patient_id={self.patient_id} "
            f"status={self.status} at={self.dispensed_at}>"
        )
