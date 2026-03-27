"""
Raspberry Pi GPIO hardware backend.
This module is intentionally a stub — real implementation requires physical
hardware and the RPi.GPIO package, which is only available on a Raspberry Pi.
"""

from __future__ import annotations

from app.hardware.base import HardwareInterface

try:
    import RPi.GPIO as GPIO  # type: ignore[import]
    _RPI_AVAILABLE = True
except ImportError:
    GPIO = None  # type: ignore[assignment]
    _RPI_AVAILABLE = False

_NOT_IMPLEMENTED_MSG = (
    "RaspberryPiGPIO is a stub for real hardware only. "
    "Run on a Raspberry Pi with RPi.GPIO installed, or set "
    "HARDWARE_BACKEND=simulated to use the simulated backend."
)


class RaspberryPiGPIO(HardwareInterface):
    """Real GPIO backend — requires a Raspberry Pi with RPi.GPIO installed."""

    def __init__(self) -> None:
        if not _RPI_AVAILABLE:
            raise RuntimeError(
                "RPi.GPIO is not installed. " + _NOT_IMPLEMENTED_MSG
            )

    def dispense_medicine(self) -> None:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def set_indicator_light(self, on: bool) -> None:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def read_button_state(self) -> bool:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)

    def get_sensor_reading(self) -> dict:
        raise NotImplementedError(_NOT_IMPLEMENTED_MSG)
