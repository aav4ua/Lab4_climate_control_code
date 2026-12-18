"""Точка входу: збирає компоненти системи і запускає програму.

Запуск:  python main.py
Тести:   python -m unittest discover -s tests -v
"""

from __future__ import annotations

import logging
import tkinter as tk

from climate.controller import ClimateController
from climate.gui import MainWindow
from climate.hal import (ActuatorDriver, HumiditySensor, SimulatedChannel,
                         TemperatureSensor)
from climate.models import AirConditioner, Heater, Humidifier
from climate.safety import SafetyMonitor
from climate.settings import InputValidator, SettingsManager
from climate.simulator import RoomSimulator


def build_and_run() -> None:
    """Складає систему (composition root) і запускає головний цикл GUI."""
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    # Рівень апаратної абстракції (емульоване обладнання)
    simulator = RoomSimulator()
    sensor_channel = SimulatedChannel(simulator)
    actuator_channel = SimulatedChannel(simulator)
    sensor_channel.connect()
    actuator_channel.connect()
    temp_sensor = TemperatureSensor(sensor_channel)
    humidity_sensor = HumiditySensor(sensor_channel)
    driver = ActuatorDriver(actuator_channel)

    # Рівень предметної області
    heater, ac, humidifier = Heater(driver), AirConditioner(driver), \
        Humidifier(driver)

    # Рівень керування
    validator = InputValidator()
    settings = SettingsManager(validator)
    safety = SafetyMonitor([temp_sensor, humidity_sensor],
                           [heater, ac, humidifier])
    controller = ClimateController(temp_sensor, humidity_sensor, heater, ac,
                                   humidifier, settings, safety)

    # Рівень представлення
    root = tk.Tk()
    MainWindow(root, controller, settings, validator, simulator,
               sensor_channel)

    def on_close() -> None:
        controller.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    controller.start()
    root.mainloop()


if __name__ == "__main__":
    build_and_run()
