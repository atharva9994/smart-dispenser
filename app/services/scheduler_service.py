"""
Background scheduler — polls for due schedules every SCHEDULER_INTERVAL_SECONDS
and triggers a dispense for each one.

Usage:
    from app.services.scheduler_service import SchedulerService
    svc = SchedulerService()
    svc.start()   # non-blocking; runs in a daemon thread
    ...
    svc.stop()
"""

from __future__ import annotations

import logging
import threading
import time

from app.config import settings

logger = logging.getLogger(__name__)


class SchedulerService:
    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            logger.warning("Scheduler already running — ignoring start().")
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="SchedulerThread",
            daemon=True,
        )
        self._thread.start()
        logger.info(
            "Scheduler started (interval=%ss).", settings.SCHEDULER_INTERVAL_SECONDS
        )

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=settings.SCHEDULER_INTERVAL_SECONDS + 5)
        logger.info("Scheduler stopped.")

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    # ── main loop ─────────────────────────────────────────────────────────────

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self._tick()
            except Exception:
                logger.exception("Unhandled error in scheduler tick — continuing.")
            self._stop_event.wait(timeout=settings.SCHEDULER_INTERVAL_SECONDS)

    def _tick(self) -> None:
        from app.services.dispense_service import DispenseService  # noqa: PLC0415
        from app.services.schedule_service import ScheduleService  # noqa: PLC0415
        from app.services.stock_service import StockService  # noqa: PLC0415

        logger.debug("Scheduler tick — checking due schedules.")

        due = ScheduleService().get_due_schedules()
        if not due:
            logger.debug("No due schedules.")
            return

        logger.info("%d due schedule slot(s) found.", len(due))

        for schedule, slot in due:
            try:
                DispenseService().trigger_dispense(
                    schedule_id=schedule.id,
                    patient_id=schedule.patient_id,
                    medicine_id=schedule.medicine_id,
                    triggered_by="scheduler",
                )
                logger.info(
                    "Dispensed for schedule id=%s slot=%s patient=%s medicine=%s",
                    schedule.id, slot, schedule.patient_id, schedule.medicine_id,
                )
            except Exception:
                logger.exception(
                    "Failed to dispense for schedule id=%s slot=%s.",
                    schedule.id, slot,
                )

        # Run low-stock check after every dispense cycle
        try:
            low = StockService().check_low_stock()
            if low:
                logger.info(
                    "Low-stock check: %d medicine(s) below threshold: %s",
                    len(low), [m.name for m in low],
                )
        except Exception:
            logger.exception("Low-stock check failed.")
