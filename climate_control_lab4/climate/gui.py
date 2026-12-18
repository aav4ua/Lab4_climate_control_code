"""Рівень представлення: головне вікно програми (EI-01, SR-06, QA-04).

Усі показники, статуси пристроїв, форма уставок і сповіщення розміщено
в одному вікні. Вікно реалізує IClimateObserver; події з потоку керування
передаються в потік GUI через чергу, бо tkinter не є потокобезпечним.
"""

from __future__ import annotations

import queue
import time
import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, Tuple

from climate.controller import ClimateController, IClimateObserver
from climate.hal import SimulatedChannel
from climate.models import DeviceState, SystemMode, SystemState
from climate.settings import InputValidator, SettingsManager
from climate.simulator import RoomSimulator

POLL_MS = 100            # як часто GUI забирає події з черги
SIM_STEP_MS = 200        # крок емулятора кімнати

STATE_TEXT: Dict[DeviceState, Tuple[str, str]] = {
    DeviceState.ON: ("Ввімкнено", "#2e9d4f"),
    DeviceState.OFF: ("Вимкнено", "#9aa0a6"),
    DeviceState.ERROR: ("Помилка", "#d93025"),
}
MODE_COLORS = {
    SystemMode.NORMAL: "#2e9d4f",
    SystemMode.SAFE: "#d93025",
    SystemMode.ERROR: "#d93025",
}
DEVICE_TITLES = (("heater", "Обігрівач"), ("ac", "Кондиціонер"),
                 ("humidifier", "Зволожувач"))


def fmt(value: float, digits: int = 1) -> str:
    """Число з десятковою комою: 21.4 -> '21,4'."""
    return f"{value:.{digits}f}".replace(".", ",")


class NotificationService:
    """Журнал сповіщень у нижній частині вікна (QA-02)."""

    def __init__(self, listbox: tk.Listbox) -> None:
        self._listbox = listbox

    def show_error(self, message: str) -> None:
        """Додає повідомлення про помилку (червоним)."""
        self._add("⚠ " + message, "#d93025")

    def show_info(self, message: str) -> None:
        """Додає інформаційне повідомлення."""
        self._add("ℹ " + message, "#1a73e8")

    def _add(self, text: str, color: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self._listbox.insert(0, f"[{stamp}] {text}")
        self._listbox.itemconfig(0, foreground=color)


class MainWindow(IClimateObserver):
    """Головне вікно системи клімат-контролю."""

    def __init__(self, root: tk.Tk, controller: ClimateController,
                 settings: SettingsManager, validator: InputValidator,
                 simulator: RoomSimulator,
                 sensor_channel: SimulatedChannel) -> None:
        self._root = root
        self._controller = controller
        self._settings = settings
        self._validator = validator
        self._simulator = simulator
        self._sensor_channel = sensor_channel
        self._events: "queue.Queue[Tuple[str, object]]" = queue.Queue()
        self._device_labels: Dict[str, tk.Label] = {}

        root.title("Система клімат-контролю — прототип")
        root.minsize(780, 600)
        self._build_ui()
        self.notifications = NotificationService(self._log)
        controller.attach(self)
        root.after(POLL_MS, self._process_events)
        root.after(SIM_STEP_MS, self._step_simulator)

    # ----------------------------------------------- IClimateObserver
    # Ці методи викликаються з потоку керування: лише кладемо подію в чергу.

    def on_state_changed(self, state: SystemState) -> None:
        self._events.put(("state", state))

    def on_error(self, message: str) -> None:
        self._events.put(("error", message))

    def on_info(self, message: str) -> None:
        self._events.put(("info", message))

    # ------------------------------------------------------- побудова UI

    def _build_ui(self) -> None:
        style = ttk.Style(self._root)
        style.configure("Big.TLabel", font=("Segoe UI", 28, "bold"))
        style.configure("Head.TLabel", font=("Segoe UI", 15, "bold"))
        main = ttk.Frame(self._root, padding=12)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1, uniform="col")
        main.columnconfigure(1, weight=1, uniform="col")
        main.rowconfigure(3, weight=1)

        header = ttk.Frame(main)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(header, text="Клімат-контроль",
                  style="Head.TLabel").pack(side="left")
        self._mode_label = tk.Label(header, text=" NORMAL ", fg="white",
                                    bg=MODE_COLORS[SystemMode.NORMAL],
                                    font=("Segoe UI", 10, "bold"))
        self._mode_label.pack(side="right")
        ttk.Label(header, text="Режим: ").pack(side="right")

        self._build_readings(main)
        self._build_devices(main)
        self._build_setpoints_form(main)
        self._build_simulation_panel(main)
        self._build_log(main)

    def _build_readings(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text="Поточні показники", padding=10)
        box.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=4)
        ttk.Label(box, text="Температура").grid(row=0, column=0, sticky="w")
        ttk.Label(box, text="Вологість").grid(row=0, column=1, sticky="w",
                                              padx=(24, 0))
        self._temp_value = ttk.Label(box, text="— °C", style="Big.TLabel")
        self._temp_value.grid(row=1, column=0, sticky="w")
        self._hum_value = ttk.Label(box, text="— %", style="Big.TLabel")
        self._hum_value.grid(row=1, column=1, sticky="w", padx=(24, 0))
        self._updated = ttk.Label(box, text="Оновлено: —",
                                  foreground="#5f6368")
        self._updated.grid(row=2, column=0, columnspan=2, sticky="w",
                           pady=(6, 0))

    def _build_devices(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text="Статус пристроїв", padding=10)
        box.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=4)
        box.columnconfigure(1, weight=1)
        for row, (device_id, title) in enumerate(DEVICE_TITLES):
            ttk.Label(box, text=title).grid(row=row, column=0, sticky="w",
                                            pady=3)
            label = tk.Label(box, text="Вимкнено", width=11, fg="white",
                             bg=STATE_TEXT[DeviceState.OFF][1],
                             font=("Segoe UI", 10, "bold"))
            label.grid(row=row, column=1, sticky="e", pady=3)
            self._device_labels[device_id] = label

    def _build_setpoints_form(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text="Цільові значення", padding=10)
        box.grid(row=2, column=0, sticky="nsew", padx=(0, 6), pady=4)
        check = (self._root.register(self._allow_input), "%P")
        sp = self._settings.get_setpoints()

        ttk.Label(box, text="Температура, °C (16–30):").grid(
            row=0, column=0, sticky="w")
        self._temp_entry = ttk.Entry(box, width=8, validate="key",
                                     validatecommand=check)
        self._temp_entry.insert(0, fmt(sp.target_temp))
        self._temp_entry.grid(row=0, column=1, padx=6, pady=2)

        ttk.Label(box, text="Вологість, % (0–100):").grid(
            row=1, column=0, sticky="w")
        self._hum_entry = ttk.Entry(box, width=8, validate="key",
                                    validatecommand=check)
        self._hum_entry.insert(0, fmt(sp.target_humidity, 0))
        self._hum_entry.grid(row=1, column=1, padx=6, pady=2)

        ttk.Button(box, text="Застосувати",
                   command=self.on_setpoints_submitted).grid(
            row=0, column=2, rowspan=2, padx=(6, 0), sticky="ns")
        self._current_sp = ttk.Label(box, text="")
        self._current_sp.grid(row=2, column=0, columnspan=3, sticky="w",
                              pady=(6, 0))
        self._form_msg = ttk.Label(box, text="", foreground="#d93025",
                                   wraplength=330)
        self._form_msg.grid(row=3, column=0, columnspan=3, sticky="w")
        self._show_setpoints()

    def _build_simulation_panel(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text="Імітація середовища (тестування)",
                             padding=10)
        box.grid(row=2, column=1, sticky="nsew", padx=(6, 0), pady=4)
        box.columnconfigure(0, weight=1)
        box.columnconfigure(1, weight=1)
        actions: Tuple[Tuple[str, Callable[[], None]], ...] = (
            ("Температура −2 °C", lambda: self._simulator.disturb(-2.0)),
            ("Температура +2 °C", lambda: self._simulator.disturb(2.0)),
            ("Вологість −10 %", lambda: self._simulator.disturb(0, -10.0)),
            ("Конфлікт команд", self._controller.inject_conflict),
        )
        for index, (text, command) in enumerate(actions):
            ttk.Button(box, text=text, command=command).grid(
                row=index // 2, column=index % 2, sticky="ew", padx=2, pady=2)
        self._link_button = ttk.Button(
            box, text="Обірвати зв'язок з датчиками",
            command=self._toggle_link)
        self._link_button.grid(row=2, column=0, columnspan=2, sticky="ew",
                               padx=2, pady=2)

    def _build_log(self, parent: ttk.Frame) -> None:
        box = ttk.LabelFrame(parent, text="Сповіщення", padding=6)
        box.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(4, 0))
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        self._log = tk.Listbox(box, height=7, activestyle="none",
                               font=("Segoe UI", 9))
        self._log.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(box, orient="vertical",
                               command=self._log.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self._log.configure(yscrollcommand=scroll.set)

    # ------------------------------------------------- дії користувача

    @staticmethod
    def _allow_input(proposed: str) -> bool:
        """Блокує введення будь-чого, крім цифр, коми, крапки і мінуса."""
        allowed = set("0123456789.,-")
        return len(proposed) <= 5 and all(ch in allowed for ch in proposed)

    def on_setpoints_submitted(self) -> None:
        """Обробка натискання «Застосувати» (FR-03)."""
        temp = self._validator.parse_number(self._temp_entry.get())
        hum = self._validator.parse_number(self._hum_entry.get())
        if temp is None or hum is None:
            message = "Введіть числові значення."
        elif not self._validator.validate_temp(temp):
            message = (f"Температура {fmt(temp)} °C поза межами 16–30 °C. "
                       "Уставку не змінено.")
        elif not self._validator.validate_humidity(hum):
            message = (f"Вологість {fmt(hum, 0)} % поза межами 0–100 %. "
                       "Уставку не змінено.")
        elif self._settings.update_setpoints(temp, hum):
            message = ""
            self.notifications.show_info(
                f"Нові уставки: {fmt(temp)} °C, {fmt(hum, 0)} %.")
        else:
            message = "Не вдалося зберегти уставки."
        self._form_msg.configure(text=message)
        if message:
            self.notifications.show_error(message)
        self._show_setpoints()

    def _toggle_link(self) -> None:
        link_up = not self._sensor_channel.is_alive()
        self._sensor_channel.set_link(link_up)
        if link_up:
            self._link_button.configure(text="Обірвати зв'язок з датчиками")
        else:
            self._link_button.configure(text="Відновити зв'язок з датчиками")

    # ------------------------------------------------ оновлення вікна

    def _process_events(self) -> None:
        try:
            while True:
                kind, payload = self._events.get_nowait()
                if kind == "state":
                    self._render_state(payload)  # type: ignore[arg-type]
                elif kind == "error":
                    self.notifications.show_error(str(payload))
                else:
                    self.notifications.show_info(str(payload))
        except queue.Empty:
            pass
        self._root.after(POLL_MS, self._process_events)

    def _step_simulator(self) -> None:
        self._simulator.step(SIM_STEP_MS / 1000.0)
        self._root.after(SIM_STEP_MS, self._step_simulator)

    def _render_state(self, state: SystemState) -> None:
        m = state.measurement
        if m is None:
            self._temp_value.configure(text="— °C")
            self._hum_value.configure(text="— %")
        else:
            self._temp_value.configure(text=f"{fmt(m.temperature)} °C")
            self._hum_value.configure(text=f"{fmt(m.humidity, 0)} %")
            self._updated.configure(
                text="Оновлено: " + time.strftime("%H:%M:%S"))
        for device_id, label in self._device_labels.items():
            text, color = STATE_TEXT[state.devices[device_id]]
            label.configure(text=text, bg=color)
        self._mode_label.configure(text=f" {state.mode.value} ",
                                   bg=MODE_COLORS[state.mode])

    def _show_setpoints(self) -> None:
        current = self._settings.get_setpoints()
        self._current_sp.configure(
            text=(f"Поточні уставки: {fmt(current.target_temp)} °C, "
                  f"{fmt(current.target_humidity, 0)} %"))
