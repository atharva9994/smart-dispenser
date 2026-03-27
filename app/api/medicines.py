from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import MedicineCreate, MedicineOut, StockStatusOut
from app.db.session import get_db
from app.models.medicine import Medicine
from app.services.stock_service import StockService

router = APIRouter(prefix="/medicines", tags=["medicines"])


@router.post("", response_model=MedicineOut, status_code=201)
def create_medicine(body: MedicineCreate, db: Session = Depends(get_db)) -> Medicine:
    medicine = Medicine(**body.model_dump())
    db.add(medicine)
    db.flush()
    return medicine


@router.get("", response_model=list[MedicineOut])
def list_medicines(db: Session = Depends(get_db)) -> list[Medicine]:
    return db.query(Medicine).order_by(Medicine.name).all()


@router.get("/{medicine_id}/stock", response_model=StockStatusOut)
def get_stock(medicine_id: int, db: Session = Depends(get_db)) -> StockStatusOut:
    try:
        status = StockService(db).get_stock_status(medicine_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return StockStatusOut(**status)
