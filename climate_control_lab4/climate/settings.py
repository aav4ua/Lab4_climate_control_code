"""Компонент Settings: зберігання та валідація цільових значень."""

from __future__ import annotations

import threading
from typing import Optional

from climate.models import Setpoints


class InputValidator:
    """Перевірка діапазонів (обмеження CO-01, CO-02)."""

    TEMP_MIN = 16.0
    TEMP_MAX = 30.0
    HUMIDITY_MIN = 0.0
    HUMIDITY_MAX = 100.0

    def validate_temp(self, value: float) -> bool:
        """True, якщо температура в межах 16-30 °C."""
        return self.TEMP_MIN <= value <= self.TEMP_MAX

    def validate_humidity(self, value: float) -> bool:
        """True, якщо вологість у межах 0-100 %."""
        return self.HUMIDITY_MIN <= value <= self.HUMIDITY_MAX

    @staticmethod
    def parse_number(text: str) -> Optional[float]:
        """Перетворює введений текст на число; кома теж допускається.

        Повертає None, якщо текст не є числом.
        """
        result: Optional[float] = None
        try:
            result = float(text.strip().replace(",", "."))
        except ValueError:
            result = None
        return result


class SettingsManager:
    """Зберігає уставки і приймає їх лише після валідації."""

    def __init__(self, validator: InputValidator,
                 initial: Setpoints = Setpoints()) -> None:
        self._validator = validator
        self._setpoints = initial
        self._lock = threading.Lock()

    def update_setpoints(self, temp: float, humidity: float) -> bool:
        """Атомарно оновлює обидві уставки.

        Якщо хоч одне значення некоректне, жодне не змінюється
        і повертається False.
        """
        valid = (self._validator.validate_temp(temp)
                 and self._validator.validate_humidity(humidity))
        if valid:
            with self._lock:
                self._setpoints = Setpoints(temp, humidity)
        return valid

    def get_setpoints(self) -> Setpoints:
        """Повертає поточні уставки."""
        with self._lock:
            return self._setpoints
