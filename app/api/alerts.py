from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import AlertCreate, AlertOut
from app.db.session import get_db
from app.models.alert import AlertType
from app.models.patient import Patient
from app.services.alert_service import AlertService

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.post("", response_model=AlertOut, status_code=201)
def create_alert(body: AlertCreate, db: Session = Depends(get_db)) -> AlertOut:
    try:
        alert_type = AlertType(body.alert_type)
    except ValueError:
        valid = [e.value for e in AlertType]
        raise HTTPException(
            status_code=422,
            detail=f"Invalid alert_type '{body.alert_type}'. Valid values: {valid}",
        )
    if db.get(Patient, body.patient_id) is None:
        raise HTTPException(status_code=404, detail=f"Patient {body.patient_id} not found.")
    alert = AlertService(db).create_alert(
        patient_id=body.patient_id,
        medicine_id=body.medicine_id,
        alert_type=alert_type,
        message=body.message,
    )
    return alert


@router.get("/{patient_id}", response_model=list[AlertOut])
def get_active_alerts(patient_id: int, db: Session = Depends(get_db)) -> list[AlertOut]:
    if db.get(Patient, patient_id) is None:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found.")
    return AlertService(db).get_active_alerts(patient_id)


@router.post("/{alert_id}/trigger", status_code=204)
def trigger_alert_dispense(alert_id: int, db: Session = Depends(get_db)) -> None:
    try:
        AlertService(db).trigger_remote_dispense(alert_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
