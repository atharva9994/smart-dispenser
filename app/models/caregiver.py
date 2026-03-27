from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Caregiver(Base):
    __tablename__ = "caregivers"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # back-references populated by Patient / PatientCaregiverMap
    patient_maps: Mapped[list["PatientCaregiverMap"]] = relationship(  # noqa: F821
        "PatientCaregiverMap", back_populates="caregiver", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Caregiver id={self.id} name={self.name!r}>"
