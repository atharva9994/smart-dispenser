from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum as PyEnum

from sqlalchemy import DateTime, Enum, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class RiskLabel(str, PyEnum):
    low = "low"
    medium = "medium"
    high = "high"


class PredictionLog(Base):
    """Stores each AI inference result for audit and dashboard display."""

    __tablename__ = "prediction_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), nullable=False)
    schedule_id: Mapped[int | None] = mapped_column(ForeignKey("schedules.id"), nullable=True)
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    miss_probability: Mapped[float] = mapped_column(Float, nullable=False)
    risk_label: Mapped[RiskLabel] = mapped_column(
        Enum(RiskLabel, name="risk_label"), nullable=False
    )

    patient: Mapped["Patient"] = relationship("Patient", back_populates="prediction_logs")  # noqa: F821
    schedule: Mapped["Schedule | None"] = relationship("Schedule", back_populates="prediction_logs")  # noqa: F821

    def __repr__(self) -> str:
        return (
            f"<PredictionLog patient_id={self.patient_id} "
            f"prob={self.miss_probability:.3f} risk={self.risk_label}>"
        )
