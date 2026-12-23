"""Точка входа игры: движок и главное меню."""

from __future__ import annotations

import argparse
import asyncio
import importlib
import logging
import sys

from config import APP_ID, GAME_TITLE
from engine.app import Engine
from engine.launcher import launch
from engine.storage import default_root
from views.menu.main_menu_view import MainMenuView

log = logging.getLogger("game")


def _install_dev_tools(engine: Engine) -> None:
    """dev_tools подключается по имени: в релизной сборке этой папки нет."""
    try:
        importlib.import_module("dev_tools").install(engine)
    except ModuleNotFoundError:
        log.warning("dev_tools нет в этой сборке, ключ --dev пропущен")


async def main() -> int:
    parser = argparse.ArgumentParser(description=GAME_TITLE)
    parser.add_argument("--dev", action="store_true", help="панель разработчика по F1")
    options = parser.parse_args()

    def start(engine: Engine) -> None:
        engine.push_view(MainMenuView(engine))
        if options.dev:
            _install_dev_tools(engine)

    return await launch(GAME_TITLE, APP_ID, default_root(), start)


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:  # Ctrl+C в консоли — обычный выход
        sys.exit(130)
