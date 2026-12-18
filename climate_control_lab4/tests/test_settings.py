"""Модульні тести компонента Settings (CO-01, CO-02, FR-03)."""

import unittest

from climate.models import Setpoints
from climate.settings import InputValidator, SettingsManager


class InputValidatorTest(unittest.TestCase):

    def setUp(self) -> None:
        self.validator = InputValidator()

    def test_tc01_temperature_bounds(self) -> None:
        """TC-01: 15 -> false; 16 -> true; 30 -> true; 30,5 -> false."""
        results = [self.validator.validate_temp(v)
                   for v in (15, 16, 30, 30.5)]
        self.assertEqual(results, [False, True, True, False])

    def test_tc02_humidity_bounds(self) -> None:
        """TC-02: -1 -> false; 0 -> true; 100 -> true; 101 -> false."""
        results = [self.validator.validate_humidity(v)
                   for v in (-1, 0, 100, 101)]
        self.assertEqual(results, [False, True, True, False])

    def test_parse_number_accepts_comma(self) -> None:
        self.assertEqual(self.validator.parse_number("22,5"), 22.5)
        self.assertEqual(self.validator.parse_number(" 24 "), 24.0)

    def test_parse_number_rejects_text(self) -> None:
        self.assertIsNone(self.validator.parse_number("abc"))
        self.assertIsNone(self.validator.parse_number(""))


class SettingsManagerTest(unittest.TestCase):

    def setUp(self) -> None:
        self.manager = SettingsManager(InputValidator(), Setpoints(22, 45))

    def test_valid_update_is_saved(self) -> None:
        self.assertTrue(self.manager.update_setpoints(24.5, 50))
        self.assertEqual(self.manager.get_setpoints(), Setpoints(24.5, 50))

    def test_tc09_invalid_temperature_keeps_old(self) -> None:
        """TC-09: t = 35, h = 50 -> false; попередні уставки не змінено."""
        self.assertFalse(self.manager.update_setpoints(35, 50))
        self.assertEqual(self.manager.get_setpoints(), Setpoints(22, 45))

    def test_invalid_humidity_keeps_old(self) -> None:
        self.assertFalse(self.manager.update_setpoints(22, 110))
        self.assertEqual(self.manager.get_setpoints(), Setpoints(22, 45))


if __name__ == "__main__":
    unittest.main()
