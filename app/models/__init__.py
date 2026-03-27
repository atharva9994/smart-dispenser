"""
Import all ORM models here so that SQLAlchemy's metadata is fully populated
before create_all() or Alembic autogenerate is called.
"""

from app.models.base import Base  # noqa: F401
from app.models.caregiver import Caregiver  # noqa: F401
from app.models.patient import Patient  # noqa: F401
from app.models.medicine import Medicine  # noqa: F401
from app.models.schedule import Schedule  # noqa: F401
from app.models.dispense_event import DispenseEvent, DispenseStatus  # noqa: F401
from app.models.alert import Alert, AlertType  # noqa: F401
from app.models.adherence_log import AdherenceLog  # noqa: F401
from app.models.stock_log import StockLog  # noqa: F401
from app.models.prediction_log import PredictionLog, RiskLabel  # noqa: F401
from app.models.patient_caregiver_map import PatientCaregiverMap  # noqa: F401

__all__ = [
    "Base",
    "Caregiver",
    "Patient",
    "Medicine",
    "Schedule",
    "DispenseEvent",
    "DispenseStatus",
    "Alert",
    "AlertType",
    "AdherenceLog",
    "StockLog",
    "PredictionLog",
    "RiskLabel",
    "PatientCaregiverMap",
]
