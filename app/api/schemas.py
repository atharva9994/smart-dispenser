"""
Pydantic schemas for all FastAPI request bodies and response models.
Kept in one file so routes stay lean and schemas are easy to find/reuse.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ── shared ────────────────────────────────────────────────────────────────────

class OrmBase(BaseModel):
    """Base with orm_mode enabled for all response schemas."""
    model_config = ConfigDict(from_attributes=True)


# ── patients ──────────────────────────────────────────────────────────────────

class PatientCreate(BaseModel):
    name: str = Field(..., max_length=120)
    dob: Optional[date] = None
    contact: Optional[str] = Field(None, max_length=20)
    caregiver_id: Optional[int] = None


class PatientOut(OrmBase):
    id: int
    name: str
    dob: Optional[date]
    contact: Optional[str]
    caregiver_id: Optional[int]
    created_at: datetime


# ── medicines ─────────────────────────────────────────────────────────────────

class MedicineCreate(BaseModel):
    name: str = Field(..., max_length=150)
    dosage_unit: str = Field(..., max_length=40)
    stock_quantity: int = Field(0, ge=0)
    low_stock_threshold: int = Field(5, ge=0)


class MedicineOut(OrmBase):
    id: int
    name: str
    dosage_unit: str
    stock_quantity: int
    low_stock_threshold: int
    is_low_stock: bool
    created_at: datetime


class StockStatusOut(BaseModel):
    medicine_id: int
    name: str
    stock_quantity: int
    low_stock_threshold: int
    is_low_stock: bool
    dosage_unit: str


# ── schedules ─────────────────────────────────────────────────────────────────

class ScheduleCreate(BaseModel):
    patient_id: int
    medicine_id: int
    times_per_day: int = Field(..., ge=1, le=24)
    scheduled_times: list[str] = Field(
        ...,
        description='List of "HH:MM" strings, length must equal times_per_day.',
    )


class ScheduleOut(OrmBase):
    id: int
    patient_id: int
    medicine_id: int
    times_per_day: int
    scheduled_times: list[str]
    is_active: bool
    created_at: datetime


class NextDispenseOut(BaseModel):
    patient_id: int
    next_dispense_at: Optional[datetime]


# ── dispense ──────────────────────────────────────────────────────────────────

class DispenseEventOut(OrmBase):
    id: int
    schedule_id: Optional[int]
    patient_id: int
    medicine_id: int
    dispensed_at: datetime
    status: str
    triggered_by: Optional[str]


class DispenseHistoryOut(BaseModel):
    patient_id: int
    events: list[DispenseEventOut]


# ── alerts ────────────────────────────────────────────────────────────────────

class AlertCreate(BaseModel):
    patient_id: int
    medicine_id: Optional[int] = None
    alert_type: str
    message: str


class AlertOut(OrmBase):
    id: int
    patient_id: int
    medicine_id: Optional[int]
    alert_type: str
    message: str
    is_resolved: bool
    created_at: datetime


# ── adherence ─────────────────────────────────────────────────────────────────

class AdherenceLogOut(OrmBase):
    id: int
    patient_id: int
    date: date
    total_doses: int
    taken_doses: int
    adherence_pct: float
    logged_at: datetime


class AdherenceSummaryOut(BaseModel):
    patient_id: int
    logs: list[AdherenceLogOut]
    average_adherence_pct: float


# ── prediction ────────────────────────────────────────────────────────────────

class PredictionOut(OrmBase):
    id: int
    patient_id: int
    schedule_id: Optional[int]
    predicted_at: datetime
    miss_probability: float
    risk_label: str
