from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import NextDispenseOut, ScheduleCreate, ScheduleOut
from app.db.session import get_db
from app.models.patient import Patient
from app.services.schedule_service import ScheduleService

router = APIRouter(prefix="/schedules", tags=["schedules"])


@router.post("", response_model=ScheduleOut, status_code=201)
def create_schedule(body: ScheduleCreate, db: Session = Depends(get_db)) -> ScheduleOut:
    if db.get(Patient, body.patient_id) is None:
        raise HTTPException(status_code=404, detail=f"Patient {body.patient_id} not found.")
    try:
        schedule = ScheduleService(db).create_schedule(
            patient_id=body.patient_id,
            medicine_id=body.medicine_id,
            times_per_day=body.times_per_day,
            scheduled_times=body.scheduled_times,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return schedule


@router.get("/{patient_id}/next", response_model=NextDispenseOut)
def get_next_dispense(patient_id: int, db: Session = Depends(get_db)) -> NextDispenseOut:
    if db.get(Patient, patient_id) is None:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found.")
    next_dt = ScheduleService(db).get_next_dispense_time(patient_id)
    return NextDispenseOut(patient_id=patient_id, next_dispense_at=next_dt)
