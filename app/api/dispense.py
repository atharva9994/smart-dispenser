from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.schemas import DispenseEventOut, DispenseHistoryOut
from app.db.session import get_db
from app.models.dispense_event import DispenseStatus
from app.models.schedule import Schedule
from app.services.dispense_service import DispenseService

router = APIRouter(prefix="/dispense", tags=["dispense"])


@router.post("/manual/{schedule_id}", response_model=DispenseEventOut, status_code=201)
def manual_dispense(
    schedule_id: int,
    triggered_by: str = Query(default="manual_api", max_length=100),
    db: Session = Depends(get_db),
) -> DispenseEventOut:
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise HTTPException(status_code=404, detail=f"Schedule {schedule_id} not found.")
    if not schedule.is_active:
        raise HTTPException(status_code=409, detail=f"Schedule {schedule_id} is inactive.")
    try:
        event = DispenseService(db).trigger_dispense(
            schedule_id=schedule_id,
            patient_id=schedule.patient_id,
            medicine_id=schedule.medicine_id,
            triggered_by=triggered_by,
            status=DispenseStatus.manual,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return event


@router.get("/history/{patient_id}", response_model=DispenseHistoryOut)
def dispense_history(
    patient_id: int,
    limit: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> DispenseHistoryOut:
    events = DispenseService(db).get_dispense_history(patient_id, limit=limit)
    return DispenseHistoryOut(patient_id=patient_id, events=events)
