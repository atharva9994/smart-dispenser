"""
Hardware package — exposes a single factory function used throughout the app.

Usage:
    from app.hardware import get_hardware
    hw = get_hardware()          # reads HARDWARE_BACKEND from environment
    hw.dispense_medicine()
"""

from __future__ import annotations

from app.hardware.base import HardwareInterface


def get_hardware(mode: str | None = None) -> HardwareInterface:
    """
    Return the appropriate HardwareInterface implementation.

    Args:
        mode: "simulated" or "rpi". When omitted, falls back to the
              HARDWARE_BACKEND env var (default: "simulated").

    Raises:
        ValueError: if an unrecognised mode is requested.
    """
    if mode is None:
        from app.config import settings
        mode = settings.HARDWARE_BACKEND

    mode = mode.lower().strip()

    if mode == "simulated":
        from app.hardware.simulated_gpio import SimulatedGPIO
        return SimulatedGPIO()

    if mode == "rpi":
        from app.hardware.raspberry_pi_gpio import RaspberryPiGPIO
        return RaspberryPiGPIO()

    raise ValueError(
        f"Unknown HARDWARE_BACKEND '{mode}'. "
        "Valid values are 'simulated' or 'rpi'."
    )


__all__ = ["HardwareInterface", "get_hardware"]
