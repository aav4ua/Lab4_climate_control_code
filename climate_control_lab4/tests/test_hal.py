"""Модульні тести рівня апаратної абстракції (FR-01, FR-05, EI-02, EI-03)."""

import unittest
from typing import Dict

from climate.hal import (ActuatorDriver, HumiditySensor, ICommChannel,
                         SensorError, SimulatedChannel, TemperatureSensor)
from climate.models import DeviceState, Heater
from climate.simulator import RoomSimulator


class StubChannel(ICommChannel):
    """Заглушка каналу, що повертає заданий пакет."""

    def __init__(self, packet: Dict[str, float]) -> None:
        self.packet = packet

    def connect(self) -> bool:
        return True

    def send(self, data: Dict[str, str]) -> bool:
        return True

    def receive(self) -> Dict[str, float]:
        return self.packet

    def is_alive(self) -> bool:
        return True


class SensorTest(unittest.TestCase):

    def test_reads_values_from_channel(self) -> None:
        channel = StubChannel({"temperature": 21.5, "humidity": 40.0})
        self.assertEqual(TemperatureSensor(channel).read(), 21.5)
        self.assertEqual(HumiditySensor(channel).read(), 40.0)

    def test_missing_data_raises(self) -> None:
        with self.assertRaises(SensorError):
            TemperatureSensor(StubChannel({})).read()

    def test_out_of_physical_range_raises(self) -> None:
        with self.assertRaises(SensorError):
            HumiditySensor(StubChannel({"humidity": 140.0})).read()

    def test_disconnected_channel(self) -> None:
        channel = SimulatedChannel(RoomSimulator())
        sensor = TemperatureSensor(channel)
        self.assertFalse(sensor.is_connected())
        with self.assertRaises(SensorError):
            sensor.read()


class ActuatorTest(unittest.TestCase):

    def setUp(self) -> None:
        self.simulator = RoomSimulator()
        self.channel = SimulatedChannel(self.simulator)
        self.channel.connect()
        self.driver = ActuatorDriver(self.channel)

    def test_command_reaches_device(self) -> None:
        heater = Heater(self.driver)
        self.assertTrue(heater.turn_on())
        self.assertIs(heater.get_state(), DeviceState.ON)
        self.assertTrue(self.simulator.device_states()["heater"])

    def test_unknown_command_rejected(self) -> None:
        self.assertFalse(self.driver.send("heater", "BOOST"))

    def test_no_link_gives_error_state(self) -> None:
        heater = Heater(self.driver)
        self.channel.set_link(False)
        self.assertFalse(heater.turn_on())
        self.assertIs(heater.get_state(), DeviceState.ERROR)


if __name__ == "__main__":
    unittest.main()
