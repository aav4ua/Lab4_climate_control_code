"""Допоміжні засоби для тестів: керований годинник і зібрана система."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from climate.controller import ClimateController, IClimateObserver
from climate.hal import (ActuatorDriver, HumiditySensor, SimulatedChannel,
                         TemperatureSensor)
from climate.models import AirConditioner, Heater, Humidifier, SystemState
from climate.safety import SafetyMonitor
from climate.settings import InputValidator, SettingsManager
from climate.simulator import RoomSimulator


class FakeClock:
    """Годинник, час якого просувається вручну (тестова заглушка)."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class RecordingObserver(IClimateObserver):
    """Тестовий спостерігач: запам'ятовує всі події."""

    def __init__(self) -> None:
        self.states: List[SystemState] = []
        self.errors: List[str] = []
        self.infos: List[str] = []

    def on_state_changed(self, state: SystemState) -> None:
        self.states.append(state)

    def on_error(self, message: str) -> None:
        self.errors.append(message)

    def on_info(self, message: str) -> None:
        self.infos.append(message)


@dataclass
class System:
    """Повністю зібрана система з емулятором (тестовий драйвер)."""

    simulator: RoomSimulator
    sensor_channel: SimulatedChannel
    actuator_channel: SimulatedChannel
    settings: SettingsManager
    controller: ClimateController
    observer: RecordingObserver
    clock: FakeClock = field(default_factory=FakeClock)

    def tick(self, seconds: float = 1.0) -> None:
        """Просуває час, модель кімнати і виконує один цикл керування."""
        self.clock.advance(seconds)
        self.simulator.step(seconds)
        self.controller.run_cycle()


def build_system(temperature: float = 19.0, humidity: float = 45.0,
                 clock: object = None) -> System:
    """Збирає систему так само, як main.py, але з керованим годинником."""
    fake_clock = clock if clock is not None else FakeClock()
    simulator = RoomSimulator(temperature, humidity)
    sensor_channel = SimulatedChannel(simulator)
    actuator_channel = SimulatedChannel(simulator)
    sensor_channel.connect()
    actuator_channel.connect()
    temp_sensor = TemperatureSensor(sensor_channel)
    hum_sensor = HumiditySensor(sensor_channel)
    driver = ActuatorDriver(actuator_channel)
    heater, ac, humidifier = Heater(driver), AirConditioner(driver), \
        Humidifier(driver)
    settings = SettingsManager(InputValidator())
    safety = SafetyMonitor([temp_sensor, hum_sensor],
                           [heater, ac, humidifier], clock=fake_clock)
    controller = ClimateController(temp_sensor, hum_sensor, heater, ac,
                                   humidifier, settings, safety,
                                   clock=fake_clock)
    observer = RecordingObserver()
    controller.attach(observer)
    return System(simulator, sensor_channel, actuator_channel, settings,
                  controller, observer, fake_clock)
