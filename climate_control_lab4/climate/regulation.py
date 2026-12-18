"""Компонент Regulation: вибір дії з гістерезисом (FR-04, FR-05)."""

from __future__ import annotations

from typing import Optional

from climate.models import Action, Measurement, Setpoints


class TemperatureRegulator:
    """Регулятор температури із зоною нечутливості ±0,5 °C."""

    def __init__(self, hysteresis: float = 0.5) -> None:
        self.hysteresis = hysteresis
        self._active: Optional[Action] = None   # HEAT, COOL або None

    def decide(self, m: Measurement, sp: Setpoints) -> Action:
        """Повертає HEAT, COOL, IDLE або HOLD (зберегти поточний стан)."""
        t = m.temperature
        target = sp.target_temp
        if t < target - self.hysteresis:
            action = Action.HEAT
        elif t > target + self.hysteresis:
            action = Action.COOL
        elif self._active is Action.HEAT and t >= target:
            action = Action.IDLE
        elif self._active is Action.COOL and t <= target:
            action = Action.IDLE
        else:
            action = Action.HOLD
        self._remember(action)
        return action

    def reset(self) -> None:
        """Скидає пам'ять регулятора (після безпечного режиму)."""
        self._active = None

    def _remember(self, action: Action) -> None:
        if action in (Action.HEAT, Action.COOL):
            self._active = action
        elif action is Action.IDLE:
            self._active = None


class HumidityRegulator:
    """Регулятор вологості (зволожувач) із зоною нечутливості ±3 %."""

    def __init__(self, hysteresis: float = 3.0) -> None:
        self.hysteresis = hysteresis
        self._active = False

    def decide(self, m: Measurement, sp: Setpoints) -> Action:
        """Повертає HUMIDIFY, IDLE або HOLD."""
        h = m.humidity
        target = sp.target_humidity
        if h < target - self.hysteresis:
            action = Action.HUMIDIFY
        elif h > target + self.hysteresis:
            action = Action.IDLE
        elif self._active and h >= target:
            action = Action.IDLE
        else:
            action = Action.HOLD
        if action is Action.HUMIDIFY:
            self._active = True
        elif action is Action.IDLE:
            self._active = False
        return action

    def reset(self) -> None:
        """Скидає пам'ять регулятора."""
        self._active = False
