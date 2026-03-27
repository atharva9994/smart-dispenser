"""
Prediction endpoint.

Uses the trained MissedDosePredictor when the model file is present; falls
back to a simple heuristic (1 - mean adherence) otherwise so the API stays
functional before the first training run.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import PredictionOut
from app.db.session import get_db
from app.models.adherence_log import AdherenceLog
from app.models.dispense_event import DispenseEvent, DispenseStatus
from app.models.patient import Patient
from app.models.prediction_log import PredictionLog, RiskLabel
from app.models.schedule import Schedule

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/predict", tags=["prediction"])

_LOOKBACK_DAYS = 14


def _risk_enum(label: str) -> RiskLabel:
    return RiskLabel(label)


def _heuristic_prob(logs: list[AdherenceLog]) -> float:
    if not logs:
        return 0.50
    mean_adherence = sum(l.adherence_pct for l in logs) / len(logs) / 100.0
    return round(max(0.0, min(1.0, 1.0 - mean_adherence)), 4)


@router.post("/{patient_id}", response_model=PredictionOut, status_code=201)
def predict_miss(patient_id: int, db: Session = Depends(get_db)) -> PredictionLog:
    if db.get(Patient, patient_id) is None:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found.")

    since = date.today() - timedelta(days=_LOOKBACK_DAYS)
    logs: list[AdherenceLog] = (
        db.query(AdherenceLog)
        .filter(AdherenceLog.patient_id == patient_id, AdherenceLog.date >= since)
        .all()
    )

    latest_schedule: Schedule | None = (
        db.query(Schedule)
        .filter(Schedule.patient_id == patient_id, Schedule.is_active.is_(True))
        .order_by(Schedule.created_at.desc())
        .first()
    )

    # ── try ML model first ────────────────────────────────────────────────────
    miss_prob: float
    risk_label: RiskLabel

    try:
        from app.ml.inference import predictor  # noqa: PLC0415

        if not predictor.is_model_available():
            raise FileNotFoundError("Model not trained yet.")

        # Build the feature dict expected by the model
        now = datetime.now(timezone.utc)
        prev_missed = (
            db.query(DispenseEvent)
            .filter(
                DispenseEvent.patient_id == patient_id,
                DispenseEvent.status == DispenseStatus.missed,
                DispenseEvent.dispensed_at >= datetime.combine(
                    date.today() - timedelta(days=7),
                    datetime.min.time(),
                ).replace(tzinfo=timezone.utc),
            )
            .count()
        )
        last_event: DispenseEvent | None = (
            db.query(DispenseEvent)
            .filter(DispenseEvent.patient_id == patient_id)
            .order_by(DispenseEvent.dispensed_at.desc())
            .first()
        )
        last_delay = 0
        if last_event and latest_schedule:
            from app.services.schedule_service import ScheduleService  # noqa: PLC0415
            # approximate delay: minutes past the nearest scheduled slot
            slot_times = latest_schedule.scheduled_times
            if slot_times:
                disp_time = last_event.dispensed_at
                h, m = map(int, slot_times[0].split(":"))
                scheduled_dt = disp_time.replace(hour=h, minute=m, second=0, microsecond=0)
                delay_sec = (disp_time - scheduled_dt).total_seconds()
                last_delay = max(0, int(delay_sec / 60))

        features = {
            "hour_of_day":        now.hour,
            "day_of_week":        now.weekday(),
            "prev_missed_doses":  min(prev_missed, 5),
            "last_delay_minutes": min(last_delay, 120),
            "doses_per_day":      latest_schedule.times_per_day if latest_schedule else 1,
            "adherence_pct":      logs[-1].adherence_pct if logs else 50.0,
            "stock_level":        30,  # unknown at this layer — use safe default
        }
        result = predictor.predict(features)
        miss_prob  = result["probability"]
        risk_label = _risk_enum(result["risk_label"])
        logger.info("ML prediction for patient=%s: prob=%.4f risk=%s", patient_id, miss_prob, risk_label)

    except Exception as exc:
        logger.warning("ML model unavailable (%s) — using heuristic.", exc)
        miss_prob = _heuristic_prob(logs)
        if miss_prob < 0.30:
            risk_label = RiskLabel.low
        elif miss_prob < 0.60:
            risk_label = RiskLabel.medium
        else:
            risk_label = RiskLabel.high

    prediction = PredictionLog(
        patient_id=patient_id,
        schedule_id=latest_schedule.id if latest_schedule else None,
        predicted_at=datetime.now(timezone.utc),
        miss_probability=miss_prob,
        risk_label=risk_label,
    )
    db.add(prediction)
    db.flush()
    return prediction
