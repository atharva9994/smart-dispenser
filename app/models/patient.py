from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    dob: Mapped[date | None] = mapped_column(Date)
    contact: Mapped[str | None] = mapped_column(String(20))
    # Primary / default caregiver (optional convenience FK; many-to-many is in map table)
    caregiver_id: Mapped[int | None] = mapped_column(ForeignKey("caregivers.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    caregiver: Mapped["Caregiver | None"] = relationship("Caregiver", foreign_keys=[caregiver_id])  # noqa: F821
    caregiver_maps: Mapped[list["PatientCaregiverMap"]] = relationship(  # noqa: F821
        "PatientCaregiverMap", back_populates="patient", cascade="all, delete-orphan"
    )
    schedules: Mapped[list["Schedule"]] = relationship(  # noqa: F821
        "Schedule", back_populates="patient", cascade="all, delete-orphan"
    )
    dispense_events: Mapped[list["DispenseEvent"]] = relationship(  # noqa: F821
        "DispenseEvent", back_populates="patient"
    )
    alerts: Mapped[list["Alert"]] = relationship(  # noqa: F821
        "Alert", back_populates="patient", cascade="all, delete-orphan"
    )
    adherence_logs: Mapped[list["AdherenceLog"]] = relationship(  # noqa: F821
        "AdherenceLog", back_populates="patient", cascade="all, delete-orphan"
    )
    prediction_logs: Mapped[list["PredictionLog"]] = relationship(  # noqa: F821
        "PredictionLog", back_populates="patient", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Patient id={self.id} name={self.name!r}>"
