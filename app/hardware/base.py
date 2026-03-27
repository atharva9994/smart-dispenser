"""
Abstract base class for all hardware backends.
Every backend (simulated, RPi, etc.) must implement this interface.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class HardwareInterface(ABC):
    """Defines the contract between application logic and physical hardware."""

    @abstractmethod
    def dispense_medicine(self) -> None:
        """Actuate the servo/dispenser mechanism to release one dose."""

    @abstractmethod
    def set_indicator_light(self, on: bool) -> None:
        """Turn the indicator LED on (True) or off (False)."""

    @abstractmethod
    def read_button_state(self) -> bool:
        """Return True if the confirmation button is currently pressed."""

    @abstractmethod
    def get_sensor_reading(self) -> dict:
        """
        Return a dict of sensor values, e.g.:
            {"stock_count": 12, "tray_occupied": True, "temperature_c": 24.5}
        Exact keys depend on the hardware configuration.
        """
