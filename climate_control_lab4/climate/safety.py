"""Компонент Safety: блокування конфліктів і безпечний режим.

QA-01 - перехід у безпечний режим при втраті зв'язку понад 3 с;
QA-03 - неможливість одночасного обігріву та охолодження;
SR-05 - автоматичне відновлення роботи після повернення зв'язку.
"""

from __future__ import annotations

import time
from typing import Callable, Iterable, List, Optional, Tuple

from climate.hal import ISensor
from climate.models import ControlCommand, Device

CONFLICT_MESSAGE = ("Заблоковано конфліктну команду: обігрів і охолодження "
                    "одночасно. Обидва пристрої вимкнено.")


class ConflictGuard:
    """Не допускає одночасного ввімкнення обігрівача і кондиціонера."""

    def check(self, cmd: ControlCommand) -> bool:
        """True, якщо команда безпечна."""
        return not (cmd.heater_on and cmd.ac_on)

    def resolve(self, cmd: ControlCommand
                ) -> Tuple[ControlCommand, Optional[str]]:
        """Повертає безпечну команду і текст помилки (або None)."""
        safe_cmd = cmd
        error: Optional[str] = None
        if not self.check(cmd):
            safe_cmd = ControlCommand(heater_on=False, ac_on=False,
                                      humidifier_on=cmd.humidifier_on)
            error = CONFLICT_MESSAGE
        return safe_cmd, error


class SafetyMonitor:
    """Контроль зв'язку з датчиками та керування безпечним режимом."""

    def __init__(self, sensors: Iterable[ISensor], devices: Iterable[Device],
                 timeout: float = 3.0,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._sensors: List[ISensor] = list(sensors)
        self._devices: List[Device] = list(devices)
        self.timeout = timeout
        self._clock = clock
        self._last_ok = clock()

    def links_ok(self) -> bool:
        """True, якщо всі датчики на зв'язку саме зараз."""
        return all(sensor.is_connected() for sensor in self._sensors)

    def check_links(self) -> bool:
        """False, якщо зв'язку немає довше, ніж timeout секунд."""
        now = self._clock()
        if self.links_ok():
            self._last_ok = now
        return now - self._last_ok <= self.timeout

    def enter_safe_mode(self) -> bool:
        """Вимикає всі пристрої. True, якщо всі команди OFF прийнято."""
        results = [device.turn_off() for device in self._devices]
        return all(results)

    def try_recover(self) -> bool:
        """True, якщо зв'язок відновлено і можна повертатися в NORMAL."""
        return self.links_ok()
