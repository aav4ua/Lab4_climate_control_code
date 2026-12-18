"""Інтеграційні тести: усі компоненти + емулятор кімнати.

Кожен тест відповідає варіанту використання (UC) з діаграми
варіантів використання лабораторної роботи 3.
"""

import time
import unittest

from climate.models import DeviceState, SystemMode
from tests.helpers import build_system


class UseCaseTest(unittest.TestCase):

    def test_uc1_user_sees_current_values(self) -> None:
        """UC-1 / FR-02: після циклу GUI отримує t° і вологість."""
        system = build_system(temperature=21.0, humidity=44.0)
        system.tick()
        state = system.observer.states[-1]
        self.assertIsNotNone(state.measurement)
        self.assertAlmostEqual(state.measurement.temperature, 21.0, delta=0.2)
        self.assertAlmostEqual(state.measurement.humidity, 44.0, delta=0.5)

    def test_uc2_new_setpoint_takes_effect(self) -> None:
        """UC-2 / FR-03: нова уставка 25 °C вмикає обігрів."""
        system = build_system(temperature=22.0)
        system.tick()
        self.assertIs(system.controller.device_states()["heater"],
                      DeviceState.OFF)
        self.assertTrue(system.settings.update_setpoints(25, 45))
        system.tick()
        self.assertIs(system.controller.device_states()["heater"],
                      DeviceState.ON)

    def test_uc3_device_status_reported(self) -> None:
        """UC-3 / FR-06: статуси всіх трьох пристроїв передаються в GUI."""
        system = build_system(temperature=19.0, humidity=30.0)
        system.tick()
        devices = system.observer.states[-1].devices
        self.assertEqual(devices, {"heater": DeviceState.ON,
                                   "ac": DeviceState.OFF,
                                   "humidifier": DeviceState.ON})

    def test_uc6_closed_loop_keeps_temperature(self) -> None:
        """UC-6 / SR-01, SR-04, QA-03: 10 хв роботи замкненого контуру."""
        system = build_system(temperature=18.0, humidity=35.0)
        both_on = False
        temps_after_settle = []
        for second in range(600):
            system.tick()
            devices = system.simulator.device_states()
            both_on = both_on or (devices["heater"] and devices["ac"])
            if second >= 120:
                temps_after_settle.append(system.simulator.read()[0])
        self.assertFalse(both_on)
        self.assertGreaterEqual(min(temps_after_settle), 21.0)
        self.assertLessEqual(max(temps_after_settle), 23.0)

    def test_uc8_safe_mode_and_recovery(self) -> None:
        """UC-8 / QA-01, SR-05: втрата зв'язку > 3 с і відновлення."""
        system = build_system(temperature=19.0)
        system.tick()
        system.sensor_channel.set_link(False)
        for _ in range(4):
            system.tick()
        self.assertIs(system.controller.mode, SystemMode.SAFE)
        self.assertTrue(all(state is DeviceState.OFF for state in
                            system.controller.device_states().values()))
        self.assertTrue(any("Безпечний режим" in e
                            for e in system.observer.errors))
        system.sensor_channel.set_link(True)
        system.tick()
        self.assertIs(system.controller.mode, SystemMode.NORMAL)
        self.assertIs(system.controller.device_states()["heater"],
                      DeviceState.ON)

    def test_uc4_conflict_is_blocked_and_reported(self) -> None:
        """UC-4 / QA-02, QA-03: конфліктна команда блокується."""
        system = build_system(temperature=19.0)
        system.controller.inject_conflict()
        system.tick()
        sim_devices = system.simulator.device_states()
        self.assertFalse(sim_devices["heater"] or sim_devices["ac"])
        self.assertTrue(any("конфліктну" in e for e in system.observer.errors))

    def test_actuator_failure_is_reported(self) -> None:
        """QA-02: пристрій не відповідає -> стан ERROR і сповіщення."""
        system = build_system(temperature=19.0)
        system.actuator_channel.set_link(False)
        system.tick()
        self.assertIs(system.controller.device_states()["heater"],
                      DeviceState.ERROR)
        self.assertTrue(any("не відповідає" in e
                            for e in system.observer.errors))


class ReactionTimeTest(unittest.TestCase):

    def test_tc08_reaction_time_real_clock(self) -> None:
        """TC-08 / PR-02: зміна t на 2 °C -> команда не пізніше ніж за 3 с."""
        system = build_system(temperature=22.0, clock=time.monotonic)
        system.controller.start()
        try:
            time.sleep(1.2)
            self.assertFalse(system.simulator.device_states()["heater"])
            changed_at = time.monotonic()
            system.simulator.disturb(-2.0)
            while (not system.simulator.device_states()["heater"]
                   and time.monotonic() - changed_at < 5.0):
                time.sleep(0.02)
            reaction = time.monotonic() - changed_at
        finally:
            system.controller.stop()
        print(f"\n    час реакції: {reaction:.2f} с", end=" ")
        self.assertLessEqual(reaction, 3.0)


if __name__ == "__main__":
    unittest.main()
