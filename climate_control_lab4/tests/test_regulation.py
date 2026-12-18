"""Модульні тести компонента Regulation (FR-04, SR-04)."""

import unittest

from climate.models import Action, Measurement, Setpoints
from climate.regulation import HumidityRegulator, TemperatureRegulator

SP = Setpoints(target_temp=22.0, target_humidity=45.0)


def m(temperature: float = 22.0, humidity: float = 45.0) -> Measurement:
    return Measurement(temperature, humidity, 0.0)


class TemperatureRegulatorTest(unittest.TestCase):

    def setUp(self) -> None:
        self.reg = TemperatureRegulator()

    def test_tc03_heat_when_cold(self) -> None:
        """TC-03: t = 21,4; ціль 22 -> HEAT."""
        self.assertIs(self.reg.decide(m(21.4), SP), Action.HEAT)

    def test_tc04_hold_inside_deadband(self) -> None:
        """TC-04: t = 21,8; ціль 22; обігрів вимкнено -> HOLD."""
        self.assertIs(self.reg.decide(m(21.8), SP), Action.HOLD)

    def test_tc05_cool_when_hot(self) -> None:
        """TC-05: t = 22,6; ціль 22 -> COOL."""
        self.assertIs(self.reg.decide(m(22.6), SP), Action.COOL)

    def test_heating_continues_until_target(self) -> None:
        self.reg.decide(m(21.0), SP)                       # HEAT
        self.assertIs(self.reg.decide(m(21.8), SP), Action.HOLD)
        self.assertIs(self.reg.decide(m(22.0), SP), Action.IDLE)

    def test_cooling_stops_at_target(self) -> None:
        self.reg.decide(m(23.0), SP)                       # COOL
        self.assertIs(self.reg.decide(m(22.3), SP), Action.HOLD)
        self.assertIs(self.reg.decide(m(21.9), SP), Action.IDLE)

    def test_reset_forgets_active_mode(self) -> None:
        self.reg.decide(m(21.0), SP)
        self.reg.reset()
        self.assertIs(self.reg.decide(m(22.1), SP), Action.HOLD)


class HumidityRegulatorTest(unittest.TestCase):

    def setUp(self) -> None:
        self.reg = HumidityRegulator()

    def test_humidify_when_dry(self) -> None:
        self.assertIs(self.reg.decide(m(humidity=40), SP), Action.HUMIDIFY)

    def test_hold_inside_deadband(self) -> None:
        self.assertIs(self.reg.decide(m(humidity=43), SP), Action.HOLD)

    def test_stop_at_target(self) -> None:
        self.reg.decide(m(humidity=40), SP)
        self.assertIs(self.reg.decide(m(humidity=45.5), SP), Action.IDLE)

    def test_off_when_too_humid(self) -> None:
        self.assertIs(self.reg.decide(m(humidity=49), SP), Action.IDLE)


if __name__ == "__main__":
    unittest.main()
