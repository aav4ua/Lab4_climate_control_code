"""Емулятор кімнати та обладнання.

Реальних датчиків і реле в прототипі немає, тому їх замінює проста фізична
модель приміщення. Емулятор знаходиться «за межами» програмної системи
(модель контексту, лабораторна робота 3) і доступний їй лише через канал
зв'язку SimulatedChannel.
"""

from __future__ import annotations

import threading
from typing import Dict, Tuple


class RoomSimulator:
    """Модель температури та вологості приміщення."""

    HEATER_RATE = 0.12      # °C за секунду, коли працює обігрівач
    COOLER_RATE = 0.15      # °C за секунду, коли працює кондиціонер
    HUMIDIFIER_RATE = 0.6   # % за секунду, коли працює зволожувач
    HEAT_LEAK = 0.005       # частка різниці з вулицею, що втрачається за 1 с
    MOISTURE_LEAK = 0.004

    def __init__(self, temperature: float = 19.0, humidity: float = 35.0,
                 outdoor_temp: float = 15.0,
                 outdoor_humidity: float = 30.0) -> None:
        self._lock = threading.Lock()
        self._temperature = temperature
        self._humidity = humidity
        self._outdoor_temp = outdoor_temp
        self._outdoor_humidity = outdoor_humidity
        self._devices: Dict[str, bool] = {
            "heater": False, "ac": False, "humidifier": False,
        }

    def step(self, dt: float) -> None:
        """Просуває модель на dt секунд."""
        with self._lock:
            delta_t = (self._outdoor_temp - self._temperature) * self.HEAT_LEAK
            if self._devices["heater"]:
                delta_t += self.HEATER_RATE
            if self._devices["ac"]:
                delta_t -= self.COOLER_RATE
            delta_h = ((self._outdoor_humidity - self._humidity)
                       * self.MOISTURE_LEAK)
            if self._devices["humidifier"]:
                delta_h += self.HUMIDIFIER_RATE
            self._temperature += delta_t * dt
            humidity = self._humidity + delta_h * dt
            self._humidity = min(100.0, max(0.0, humidity))

    def read(self) -> Tuple[float, float]:
        """Повертає (температура, вологість)."""
        with self._lock:
            return round(self._temperature, 2), round(self._humidity, 1)

    def set_device(self, device_id: str, on: bool) -> bool:
        """Вмикає / вимикає пристрій. False - невідомий пристрій."""
        with self._lock:
            known = device_id in self._devices
            if known:
                self._devices[device_id] = on
            return known

    def device_states(self) -> Dict[str, bool]:
        """Фактичний стан пристроїв у «кімнаті»."""
        with self._lock:
            return dict(self._devices)

    def disturb(self, d_temp: float = 0.0, d_humidity: float = 0.0) -> None:
        """Різка зміна умов (відчинили вікно, тощо) - для тестування."""
        with self._lock:
            self._temperature += d_temp
            self._humidity = min(100.0, max(0.0, self._humidity + d_humidity))
