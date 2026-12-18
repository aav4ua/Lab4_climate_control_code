"""Прототип програмної системи клімат-контролю (лабораторна робота 4).

Пакет побудовано за шаровою архітектурою з лабораторної роботи 3:

* рівень представлення ......... gui
* рівень керування .............. controller, settings, regulation, safety
* рівень предметної області ..... models
* рівень апаратної абстракції ... hal (+ simulator як емулятор обладнання)
"""

__version__ = "0.1.0"

import logging as _logging

_logging.getLogger(__name__).addHandler(_logging.NullHandler())
