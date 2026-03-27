"""
Alert service — creates, queries, and resolves alerts.
trigger_remote_dispense resolves a remote_trigger alert and fires a dispense.
"""

from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.db.session import db_session
from app.models.alert import Alert, AlertType
from app.models.dispense_event import DispenseStatus

logger = logging.getLogger(__name__)


class AlertService:
    def __init__(self, db: Optional[Session] = None) -> None:
        self._db = db

    # ── public API ────────────────────────────────────────────────────────────

    def create_alert(
        self,
        *,
        patient_id: int,
        medicine_id: Optional[int],
        alert_type: AlertType,
        message: str,
    ) -> Alert:
        alert = Alert(
            patient_id=patient_id,
            medicine_id=medicine_id,
            alert_type=alert_type,
            message=message,
            is_resolved=False,
        )
        if self._db is not None:
            self._db.add(alert)
            self._db.flush()
            logger.info("Alert created id=%s type=%s", alert.id, alert_type)
            return alert
        with db_session() as db:
            db.add(alert)
            db.flush()
            logger.info("Alert created id=%s type=%s", alert.id, alert_type)
            return alert

    def trigger_remote_dispense(self, alert_id: int) -> None:
        """
        Resolve *alert_id* and trigger a dispense for the patient/medicine on
        that alert. The alert must be of type remote_trigger.
        """
        if self._db is not None:
            self._resolve_and_dispense(self._db, alert_id)
        else:
            with db_session() as db:
                self._resolve_and_dispense(db, alert_id)

    def get_active_alerts(self, patient_id: int) -> list[Alert]:
        if self._db is not None:
            return self._fetch_active(self._db, patient_id)
        with db_session() as db:
            return self._fetch_active(db, patient_id)

    # ── internal helpers ──────────────────────────────────────────────────────

    def _resolve_and_dispense(self, db: Session, alert_id: int) -> None:
        alert = db.get(Alert, alert_id)
        if alert is None:
            raise ValueError(f"Alert id={alert_id} not found.")
        if alert.is_resolved:
            logger.warning("Alert id=%s is already resolved.", alert_id)
            return
        if alert.medicine_id is None:
            raise ValueError(
                f"Alert id={alert_id} has no medicine_id — cannot dispense."
            )

        # Resolve the alert
        alert.is_resolved = True
        db.flush()

        # Fire the dispense
        from app.services.dispense_service import DispenseService  # noqa: PLC0415
        DispenseService(db).trigger_dispense(
            schedule_id=None,
            patient_id=alert.patient_id,
            medicine_id=alert.medicine_id,
            triggered_by=f"remote_alert_{alert_id}",
            status=DispenseStatus.remote,
        )
        logger.info(
            "Remote dispense triggered for alert id=%s patient=%s medicine=%s",
            alert_id, alert.patient_id, alert.medicine_id,
        )

    @staticmethod
    def _fetch_active(db: Session, patient_id: int) -> list[Alert]:
        return (
            db.query(Alert)
            .filter(
                Alert.patient_id == patient_id,
                Alert.is_resolved.is_(False),
            )
            .order_by(Alert.created_at.desc())
            .all()
        )
