"""Компонент ClimateControl: цикл керування та сповіщення спостерігачів.

Цикл виконується в окремому потоці з періодом 1 с (SR-07, PR-01, PR-02),
тому графічний інтерфейс не блокує керування (PR-03). Інтерфейс отримує
зміни лише через IClimateObserver (шаблон Observer).
"""

from __future__ import annotations

import logging
import threading
import time
from abc import ABC, abstractmethod
from typing import Callable, Dict, List, Optional

from climate.hal import ISensor, SensorError
from climate.models import (Action, ControlCommand, Device, DeviceState,
                            Measurement, SystemMode, SystemState)
from climate.regulation import HumidityRegulator, TemperatureRegulator
from climate.safety import ConflictGuard, SafetyMonitor
from climate.settings import SettingsManager

log = logging.getLogger(__name__)

SAFE_MODE_MESSAGE = ("Втрачено зв'язок з датчиками понад 3 с. Безпечний "
                     "режим: усі пристрої вимкнено.")
RECOVERED_MESSAGE = "Зв'язок з датчиками відновлено. Режим NORMAL."


class IClimateObserver(ABC):
    """Отримувач подій від рівня керування (реалізує GUI)."""

    @abstractmethod
    def on_state_changed(self, state: SystemState) -> None:
        """Новий стан системи після циклу керування."""

    @abstractmethod
    def on_error(self, message: str) -> None:
        """Помилка, про яку треба сповістити користувача (QA-02)."""

    @abstractmethod
    def on_info(self, message: str) -> None:
        """Інформаційна подія."""


class ClimateController:
    """Організація циклу «виміряти - порівняти - керувати»."""

    def __init__(self, temp_sensor: ISensor, humidity_sensor: ISensor,
                 heater: Device, air_conditioner: Device,
                 humidifier: Device, settings: SettingsManager,
                 safety: SafetyMonitor,
                 temp_regulator: Optional[TemperatureRegulator] = None,
                 humidity_regulator: Optional[HumidityRegulator] = None,
                 conflict_guard: Optional[ConflictGuard] = None,
                 period: float = 1.0,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._temp_sensor = temp_sensor
        self._humidity_sensor = humidity_sensor
        self._heater = heater
        self._ac = air_conditioner
        self._humidifier = humidifier
        self._settings = settings
        self._safety = safety
        self._temp_regulator = temp_regulator or TemperatureRegulator()
        self._humidity_regulator = humidity_regulator or HumidityRegulator()
        self._guard = conflict_guard or ConflictGuard()
        self.period = period
        self._clock = clock

        self._observers: List[IClimateObserver] = []
        self._mode = SystemMode.NORMAL
        self._last_measurement: Optional[Measurement] = None
        self._sensor_error_reported = False
        self._inject_conflict = False
        self._cycle_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.last_switch_time: Optional[float] = None

    # ------------------------------------------------------- IControlApi

    def attach(self, observer: IClimateObserver) -> None:
        """Підписує спостерігача на події."""
        self._observers.append(observer)

    def start(self) -> None:
        """Запускає цикл керування в окремому потоці."""
        if self._thread is None or not self._thread.is_alive():
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._loop,
                                            name="control-loop", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        """Зупиняє цикл і вимикає всі пристрої."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2 * self.period)
        self._safety.enter_safe_mode()

    @property
    def mode(self) -> SystemMode:
        """Поточний режим роботи."""
        return self._mode

    def inject_conflict(self) -> None:
        """Демонстрація QA-03: наступна команда міститиме конфлікт."""
        self._inject_conflict = True

    # ---------------------------------------------------- цикл керування

    def run_cycle(self) -> None:
        """Один цикл керування (метод runCycle з лабораторної роботи 3)."""
        with self._cycle_lock:
            if not self._safety.check_links():
                self._handle_link_loss()
            else:
                if (self._mode is SystemMode.SAFE
                        and self._safety.try_recover()):
                    self._mode = SystemMode.NORMAL
                    self._notify_info(RECOVERED_MESSAGE)
                if self._mode is SystemMode.NORMAL:
                    self._control_step()
            self._notify_state()

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            started = self._clock()
            try:
                self.run_cycle()
            except Exception as exc:  # стійкість до відмов: цикл не падає
                log.exception("Неочікувана помилка циклу керування")
                self._notify_error(f"Внутрішня помилка: {exc}")
            elapsed = self._clock() - started
            self._stop_event.wait(max(0.0, self.period - elapsed))

    def _handle_link_loss(self) -> None:
        if self._mode is not SystemMode.SAFE:
            self._safety.enter_safe_mode()
            self._temp_regulator.reset()
            self._humidity_regulator.reset()
            self._mode = SystemMode.SAFE
            self._last_measurement = None
            self._notify_error(SAFE_MODE_MESSAGE)

    def _control_step(self) -> None:
        measurement = self._read_measurement()
        if measurement is not None:
            setpoints = self._settings.get_setpoints()
            t_action = self._temp_regulator.decide(measurement, setpoints)
            h_action = self._humidity_regulator.decide(measurement, setpoints)
            command = self._build_command(t_action, h_action)
            command, error = self._guard.resolve(command)
            if error is not None:
                self._temp_regulator.reset()
                self._notify_error(error)
            self._apply(command)
            self._last_measurement = measurement

    def _read_measurement(self) -> Optional[Measurement]:
        measurement: Optional[Measurement] = None
        try:
            measurement = Measurement(self._temp_sensor.read(),
                                      self._humidity_sensor.read(),
                                      self._clock())
            self._sensor_error_reported = False
        except SensorError as exc:
            if not self._sensor_error_reported:
                self._notify_error(f"Помилка датчика: {exc}. "
                                   "Цикл пропущено.")
                self._sensor_error_reported = True
        return measurement

    def _build_command(self, t_action: Action,
                       h_action: Action) -> ControlCommand:
        heater_on = self._heater.is_on
        ac_on = self._ac.is_on
        humidifier_on = self._humidifier.is_on
        if t_action is Action.HEAT:
            heater_on, ac_on = True, False
        elif t_action is Action.COOL:
            heater_on, ac_on = False, True
        elif t_action is Action.IDLE:
            heater_on, ac_on = False, False
        if h_action is Action.HUMIDIFY:
            humidifier_on = True
        elif h_action is Action.IDLE:
            humidifier_on = False
        if self._inject_conflict:
            heater_on, ac_on = True, True
            self._inject_conflict = False
        return ControlCommand(heater_on, ac_on, humidifier_on)

    def _apply(self, command: ControlCommand) -> None:
        plan = ((self._heater, command.heater_on),
                (self._ac, command.ac_on),
                (self._humidifier, command.humidifier_on))
        for device, wanted_on in plan:
            if device.is_on != wanted_on:
                accepted = device.turn_on() if wanted_on else device.turn_off()
                self.last_switch_time = self._clock()
                if not accepted:
                    self._notify_error(f"{device.title} не відповідає на "
                                       "команду.")

    # ------------------------------------------------------------ події

    def device_states(self) -> Dict[str, DeviceState]:
        """Стан усіх пристроїв."""
        return {device.device_id: device.get_state()
                for device in (self._heater, self._ac, self._humidifier)}

    def snapshot(self) -> SystemState:
        """Поточний знімок стану системи."""
        return SystemState(self._last_measurement,
                           self._settings.get_setpoints(),
                           self.device_states(), self._mode)

    def _notify_state(self) -> None:
        state = self.snapshot()
        for observer in self._observers:
            observer.on_state_changed(state)

    def _notify_error(self, message: str) -> None:
        log.warning(message)
        for observer in self._observers:
            observer.on_error(message)

    def _notify_info(self, message: str) -> None:
        log.info(message)
        for observer in self._observers:
            observer.on_info(message)
