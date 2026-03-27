from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.schemas import AdherenceLogOut, AdherenceSummaryOut
from app.db.session import get_db
from app.models.adherence_log import AdherenceLog
from app.models.patient import Patient

router = APIRouter(prefix="/adherence", tags=["adherence"])


@router.get("/{patient_id}", response_model=AdherenceSummaryOut)
def get_adherence(
    patient_id: int,
    days: int = Query(default=30, ge=1, le=365, description="How many past days to include."),
    db: Session = Depends(get_db),
) -> AdherenceSummaryOut:
    if db.get(Patient, patient_id) is None:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found.")

    since = date.today() - timedelta(days=days)
    logs: list[AdherenceLog] = (
        db.query(AdherenceLog)
        .filter(AdherenceLog.patient_id == patient_id, AdherenceLog.date >= since)
        .order_by(AdherenceLog.date.desc())
        .all()
    )

    avg = (
        round(sum(l.adherence_pct for l in logs) / len(logs), 2) if logs else 0.0
    )
    return AdherenceSummaryOut(
        patient_id=patient_id,
        logs=logs,
        average_adherence_pct=avg,
    )
