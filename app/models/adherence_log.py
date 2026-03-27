from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AdherenceLog(Base):
    """
    Daily adherence summary per patient.
    One row per (patient_id, date) — upserted at end-of-day or on demand.
    """

    __tablename__ = "adherence_logs"
    __table_args__ = (UniqueConstraint("patient_id", "date", name="uq_adherence_patient_date"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    total_doses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    taken_doses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    adherence_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    patient: Mapped["Patient"] = relationship("Patient", back_populates="adherence_logs")  # noqa: F821

    def __repr__(self) -> str:
        return (
            f"<AdherenceLog patient_id={self.patient_id} date={self.date} "
            f"pct={self.adherence_pct:.1f}%>"
        )
