"""
FastAPI application entry point.

Startup:  mounts all routers, adds CORS middleware, launches the background
          scheduler thread.
Shutdown: signals the scheduler to stop and waits for it to finish.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import adherence, alerts, dispense, medicines, patients, prediction, schedules
from app.config import settings
from app.services.scheduler_service import SchedulerService

logger = logging.getLogger(__name__)

_scheduler = SchedulerService()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # ── startup ───────────────────────────────────────────────────────────────
    logging.basicConfig(
        level=settings.LOG_LEVEL,
        format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    )
    logger.info("Starting Smart Dispenser API (hardware=%s).", settings.HARDWARE_BACKEND)
    _scheduler.start()

    yield

    # ── shutdown ──────────────────────────────────────────────────────────────
    logger.info("Shutting down scheduler.")
    _scheduler.stop()


app = FastAPI(
    title="Smart Dispenser API",
    version="0.1.0",
    description="REST API for the IoT smart medicine dispenser.",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
# In production, replace ["*"] with the explicit dashboard origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── routers ───────────────────────────────────────────────────────────────────
app.include_router(patients.router)
app.include_router(medicines.router)
app.include_router(schedules.router)
app.include_router(dispense.router)
app.include_router(alerts.router)
app.include_router(adherence.router)
app.include_router(prediction.router)


# ── health-check ──────────────────────────────────────────────────────────────

@app.get("/health", tags=["meta"])
def health() -> dict:
    return {
        "status": "ok",
        "hardware_backend": settings.HARDWARE_BACKEND,
        "scheduler_running": _scheduler.is_running(),
    }
