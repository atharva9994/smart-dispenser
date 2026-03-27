from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class StockLog(Base):
    """
    Audit trail for every stock change (dispense deduction or manual refill).
    change_qty is negative for deductions, positive for refills.
    """

    __tablename__ = "stock_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    medicine_id: Mapped[int] = mapped_column(ForeignKey("medicines.id"), nullable=False)
    change_qty: Mapped[int] = mapped_column(Integer, nullable=False)  # negative = used
    reason: Mapped[str | None] = mapped_column(String(200))           # "dispense", "refill", "correction"
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    medicine: Mapped["Medicine"] = relationship("Medicine", back_populates="stock_logs")  # noqa: F821

    def __repr__(self) -> str:
        return f"<StockLog medicine_id={self.medicine_id} change={self.change_qty} reason={self.reason!r}>"
