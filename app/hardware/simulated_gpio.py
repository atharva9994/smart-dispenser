"""
Simulated hardware backend for development and testing.
All actions are logged to stdout; no physical GPIO access is required.
"""

from __future__ import annotations

import logging
import random
import time

from app.hardware.base import HardwareInterface

logger = logging.getLogger(__name__)


class SimulatedGPIO(HardwareInterface):
    """Prints human-readable messages and sleeps to mimic real hardware timing."""

    # Internal state
    _light_on: bool = False
    _button_pressed: bool = False

    # ── dispense ──────────────────────────────────────────────────────────────

    def dispense_medicine(self) -> None:
        logger.info("💊 [SIMULATED] Servo OPEN — dispensing medicine")
        time.sleep(random.uniform(1.0, 2.0))   # servo travel time
        logger.info("✅ [SIMULATED] Servo CLOSE — dose delivered")

    # ── indicator light ───────────────────────────────────────────────────────

    def set_indicator_light(self, on: bool) -> None:
        self._light_on = on
        state = "ON" if on else "OFF"
        logger.info("💡 [SIMULATED] Light %s", state)
        time.sleep(random.uniform(0.05, 0.1))  # GPIO write latency

    # ── button ────────────────────────────────────────────────────────────────

    def read_button_state(self) -> bool:
        # Randomly simulate a button press ~10 % of the time for demo purposes
        pressed = random.random() < 0.10
        if pressed:
            logger.info("🔘 [SIMULATED] Button PRESSED")
        self._button_pressed = pressed
        return pressed

    # ── sensors ───────────────────────────────────────────────────────────────

    def get_sensor_reading(self) -> dict:
        reading = {
            "stock_count": random.randint(0, 30),
            "tray_occupied": random.choice([True, False]),
            "temperature_c": round(random.uniform(20.0, 26.0), 1),
        }
        logger.debug("[SIMULATED] Sensor reading: %s", reading)
        return reading
