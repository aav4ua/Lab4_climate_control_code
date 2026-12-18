# Прототип системи клімат-контролю (ЛР 4, КПІ)

Вимоги: Python 3.8+ з модулем tkinter (у Windows і macOS входить до стандартного
встановлення Python; в Ubuntu: `sudo apt install python3-tk`). Сторонні бібліотеки
не потрібні.

Запуск програми (з цієї папки):

    python main.py

Запуск усіх тестів (37 модульних та інтеграційних):

    python -m unittest -v

Перевірка стилю кодування PEP 8 (необов'язково, потрібен flake8):

    pip install flake8
    python -m flake8 --max-line-length=79 .

Структура:

    main.py               точка входу, збирання компонентів
    climate/models.py     рівень предметної області
    climate/hal.py        рівень апаратної абстракції (канал, датчики, драйвер)
    climate/simulator.py  емулятор кімнати замість реального обладнання
    climate/settings.py   Settings: InputValidator, SettingsManager
    climate/regulation.py Regulation: регулятори з гістерезисом
    climate/safety.py     Safety: ConflictGuard, SafetyMonitor
    climate/controller.py ClimateControl: цикл керування, Observer
    climate/gui.py        рівень представлення: MainWindow
    tests/                модульні та інтеграційні тести (unittest)

Панель «Імітація середовища» у вікні програми потрібна для демонстрації:
нею можна різко змінити температуру/вологість, обірвати зв'язок з датчиками
(перевірка безпечного режиму) і згенерувати конфліктну команду (перевірка
блокування одночасного обігріву та охолодження).
