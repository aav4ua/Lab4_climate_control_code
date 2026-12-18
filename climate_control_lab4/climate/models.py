"""Рівень предметної області: дані та моделі пристроїв.

Структури даних виведено з моделі потоків даних (лабораторна робота 3):
D1 «Поточні вимірювання» -> Measurement,
D2 «Цільові налаштування» -> Setpoints,
D3 «Стан пристроїв»       -> Device / DeviceState.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional

from climate.hal import IActuator


class SystemMode(Enum):
    """Режим роботи системи."""

    NORMAL = "NORMAL"
    SAFE = "SAFE"
    ERROR = "ERROR"


class DeviceState(Enum):
    """Стан виконавчого пристрою."""

    ON = "ON"
    OFF = "OFF"
    ERROR = "ERROR"


class Action(Enum):
    """Рішення регулятора на поточному циклі."""

    HEAT = "HEAT"
    COOL = "COOL"
    HUMIDIFY = "HUMIDIFY"
    IDLE = "IDLE"
    HOLD = "HOLD"


@dataclass(frozen=True)
class Measurement:
    """Поточні показники датчиків (сховище D1)."""

    temperature: float
    humidity: float
    timestamp: float


@dataclass(frozen=True)
class Setpoints:
    """Цільові значення, задані користувачем (сховище D2)."""

    target_temp: float = 22.0
    target_humidity: float = 45.0


@dataclass(frozen=True)
class ControlCommand:
    """Набір команд, який буде передано виконавчим пристроям."""

    heater_on: bool
    ac_on: bool
    humidifier_on: bool


@dataclass(frozen=True)
class SystemState:
    """Знімок стану системи, який отримує графічний інтерфейс."""

    measurement: Optional[Measurement]
    setpoints: Setpoints
    devices: Dict[str, DeviceState]
    mode: SystemMode


class Device:
    """Базова модель виконавчого пристрою (сховище D3)."""

    device_id = "device"
    title = "Пристрій"

    def __init__(self, driver: IActuator) -> None:
        self._driver = driver
        self._state = DeviceState.OFF

    def turn_on(self) -> bool:
        """Передає пристрою команду ON. Повертає True, якщо її прийнято."""
        return self._switch("ON", DeviceState.ON)

    def turn_off(self) -> bool:
        """Передає пристрою команду OFF. Повертає True, якщо її прийнято."""
        return self._switch("OFF", DeviceState.OFF)

    def get_state(self) -> DeviceState:
        """Повертає останній відомий стан пристрою."""
        return self._state

    @property
    def is_on(self) -> bool:
        """True, якщо пристрій зараз увімкнено."""
        return self._state is DeviceState.ON

    def _switch(self, command: str, new_state: DeviceState) -> bool:
        accepted = self._driver.send(self.device_id, command)
        if accepted:
            self._state = new_state
        else:
            self._state = DeviceState.ERROR
        return accepted


class Heater(Device):
    """Обігрівач."""

    device_id = "heater"
    title = "Обігрівач"


class AirConditioner(Device):
    """Кондиціонер (охолодження)."""

    device_id = "ac"
    title = "Кондиціонер"


class Humidifier(Device):
    """Зволожувач повітря."""

    device_id = "humidifier"
    title = "Зволожувач"
