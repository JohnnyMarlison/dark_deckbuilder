"""Инструменты разработчика. Включаются ключом --dev, в релиз не входят.

Игра ничего отсюда не импортирует: main.py подключает пакет по имени.
"""

from dev_tools.overlay import DevOverlay


def install(engine) -> None:
    engine.overlay = DevOverlay(engine)
