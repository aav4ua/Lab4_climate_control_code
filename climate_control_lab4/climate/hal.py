"""Рівень апаратної абстракції (HAL).

Компоненти Communication, SensorAccess та ActuatorAccess з лабораторної
роботи 3. Логіка керування працює лише з інтерфейсами ICommChannel, ISensor
та IActuator, тому протокол обміну (Wi-Fi, Bluetooth, емулятор) можна
замінити, не змінюючи інших рівнів (обмеження CO-03).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, Tuple

from climate.simulator import RoomSimulator


class SensorError(Exception):
    """Не вдалося отримати коректне значення з датчика."""


# --------------------------------------------------------------- Communication


class ICommChannel(ABC):
    """Канал зв'язку з обладнанням (EI-02, EI-03)."""

    @abstractmethod
    def connect(self) -> bool:
        """Встановлює з'єднання. Повертає True у разі успіху."""

    @abstractmethod
    def send(self, data: Dict[str, str]) -> bool:
        """Надсилає пакет даних. Повертає True, якщо пакет доставлено."""

    @abstractmethod
    def receive(self) -> Dict[str, float]:
        """Повертає останній пакет даних від обладнання."""

    @abstractmethod
    def is_alive(self) -> bool:
        """True, якщо зв'язок з обладнанням є."""


class SimulatedChannel(ICommChannel):
    """Канал зв'язку з емулятором кімнати.

    Реалізує той самий інтерфейс, що й реальні Wi-Fi/Bluetooth канали,
    і дає змогу штучно «обірвати» зв'язок для тестування безпечного режиму.
    """

    def __init__(self, simulator: RoomSimulator) -> None:
        self._simulator = simulator
        self._link_up = False

    def connect(self) -> bool:
        self._link_up = True
        return True

    def send(self, data: Dict[str, str]) -> bool:
        delivered = False
        if self._link_up:
            device_id = data.get("device", "")
            command = data.get("cmd", "")
            delivered = self._simulator.set_device(device_id, command == "ON")
        return delivered

    def receive(self) -> Dict[str, float]:
        packet: Dict[str, float] = {}
        if self._link_up:
            temperature, humidity = self._simulator.read()
            packet = {"temperature": temperature, "humidity": humidity}
        return packet

    def is_alive(self) -> bool:
        return self._link_up

    def set_link(self, up: bool) -> None:
        """Вмикає / обриває зв'язок (використовується для тестування)."""
        self._link_up = up


# ---------------------------------------------------------------- SensorAccess


class ISensor(ABC):
    """Інтерфейс датчика."""

    @abstractmethod
    def read(self) -> float:
        """Повертає виміряне значення або породжує SensorError."""

    @abstractmethod
    def is_connected(self) -> bool:
        """True, якщо датчик на зв'язку."""


class ChannelSensor(ISensor):
    """Датчик, який отримує значення через канал зв'язку."""

    key = ""
    valid_range: Tuple[float, float] = (0.0, 0.0)

    def __init__(self, channel: ICommChannel) -> None:
        self._channel = channel

    def read(self) -> float:
        packet = self._channel.receive()
        if self.key not in packet:
            raise SensorError(f"немає даних від датчика «{self.key}»")
        value = float(packet[self.key])
        low, high = self.valid_range
        if not low <= value <= high:
            raise SensorError(f"значення {value} поза фізичним діапазоном")
        return value

    def is_connected(self) -> bool:
        return self._channel.is_alive()


class TemperatureSensor(ChannelSensor):
    """Датчик температури, °C."""

    key = "temperature"
    valid_range = (-40.0, 85.0)


class HumiditySensor(ChannelSensor):
    """Датчик відносної вологості, %."""

    key = "humidity"
    valid_range = (0.0, 100.0)


# -------------------------------------------------------------- ActuatorAccess


class IActuator(ABC):
    """Інтерфейс доступу до виконавчих пристроїв."""

    @abstractmethod
    def send(self, device_id: str, cmd: str) -> bool:
        """Передає команду ON/OFF пристрою. True - команду прийнято."""


class ActuatorDriver(IActuator):
    """Драйвер виконавчих пристроїв: формує пакет команди і передає його."""

    allowed_commands = ("ON", "OFF")

    def __init__(self, channel: ICommChannel) -> None:
        self._channel = channel

    def send(self, device_id: str, cmd: str) -> bool:
        accepted = False
        if cmd in self.allowed_commands and self._channel.is_alive():
            accepted = self._channel.send({"device": device_id, "cmd": cmd})
        return accepted
