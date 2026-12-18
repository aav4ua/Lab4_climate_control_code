"""Модульні тести компонента Safety (QA-01, QA-03, SR-05)."""

import unittest

from climate.hal import (ActuatorDriver, SimulatedChannel, TemperatureSensor)
from climate.models import (AirConditioner, ControlCommand, DeviceState,
                            Heater)
from climate.safety import ConflictGuard, SafetyMonitor
from climate.simulator import RoomSimulator
from tests.helpers import FakeClock


class ConflictGuardTest(unittest.TestCase):

    def setUp(self) -> None:
        self.guard = ConflictGuard()

    def test_tc06_conflict_turns_both_off(self) -> None:
        """TC-06: обігрів + охолодження -> обидва OFF, подія помилки."""
        cmd, error = self.guard.resolve(ControlCommand(True, True, True))
        self.assertEqual(cmd, ControlCommand(False, False, True))
        self.assertIsNotNone(error)

    def test_safe_command_passes_unchanged(self) -> None:
        original = ControlCommand(True, False, False)
        cmd, error = self.guard.resolve(original)
        self.assertEqual(cmd, original)
        self.assertIsNone(error)


class SafetyMonitorTest(unittest.TestCase):

    def setUp(self) -> None:
        self.clock = FakeClock()
        simulator = RoomSimulator()
        self.sensor_channel = SimulatedChannel(simulator)
        actuator_channel = SimulatedChannel(simulator)
        self.sensor_channel.connect()
        actuator_channel.connect()
        driver = ActuatorDriver(actuator_channel)
        self.heater, self.ac = Heater(driver), AirConditioner(driver)
        self.monitor = SafetyMonitor(
            [TemperatureSensor(self.sensor_channel)],
            [self.heater, self.ac], timeout=3.0, clock=self.clock)

    def test_short_loss_is_tolerated(self) -> None:
        self.sensor_channel.set_link(False)
        self.clock.advance(2.0)
        self.assertTrue(self.monitor.check_links())

    def test_tc07_loss_longer_than_timeout(self) -> None:
        """TC-07: isAlive() = false довше 3 с -> false; усі пристрої OFF."""
        self.heater.turn_on()
        self.sensor_channel.set_link(False)
        self.clock.advance(3.5)
        self.assertFalse(self.monitor.check_links())
        self.assertTrue(self.monitor.enter_safe_mode())
        self.assertIs(self.heater.get_state(), DeviceState.OFF)
        self.assertIs(self.ac.get_state(), DeviceState.OFF)

    def test_recover_after_link_restored(self) -> None:
        self.sensor_channel.set_link(False)
        self.assertFalse(self.monitor.try_recover())
        self.sensor_channel.set_link(True)
        self.assertTrue(self.monitor.try_recover())


if __name__ == "__main__":
    unittest.main()
