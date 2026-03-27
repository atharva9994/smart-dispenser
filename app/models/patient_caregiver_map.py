from __future__ import annotations

from sqlalchemy import ForeignKey, PrimaryKeyConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class PatientCaregiverMap(Base):
    """
    Many-to-many link between patients and caregivers.
    A patient may have multiple caregivers; a caregiver may manage multiple patients.
    """

    __tablename__ = "patient_caregiver_map"
    __table_args__ = (PrimaryKeyConstraint("patient_id", "caregiver_id"),)

    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), nullable=False)
    caregiver_id: Mapped[int] = mapped_column(ForeignKey("caregivers.id"), nullable=False)

    patient: Mapped["Patient"] = relationship("Patient", back_populates="caregiver_maps")  # noqa: F821
    caregiver: Mapped["Caregiver"] = relationship("Caregiver", back_populates="patient_maps")  # noqa: F821

    def __repr__(self) -> str:
        return f"<PatientCaregiverMap patient={self.patient_id} caregiver={self.caregiver_id}>"
