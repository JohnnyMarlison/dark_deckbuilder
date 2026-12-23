"""Точка входа: одна копия игры, движок, главное меню."""

from __future__ import annotations

import argparse
import asyncio
import importlib
import logging
import sys

import pygame

from config import GAME_TITLE
from engine.app import Engine
from engine.instance_lock import SingleInstanceLock
from engine.storage import StorageManager, default_root
from views.menu.main_menu_view import MainMenuView

log = logging.getLogger("game")


def _install_dev_tools(engine: Engine) -> None:
    """dev_tools подключается по имени: в релизной сборке этой папки нет."""
    try:
        importlib.import_module("dev_tools").install(engine)
    except ModuleNotFoundError:
        log.warning("dev_tools нет в этой сборке, ключ --dev пропущен")


def _show_already_running() -> None:
    message = "Игра уже запущена. Закройте другое окно игры и попробуйте снова."
    print(message, file=sys.stderr)
    try:
        pygame.display.message_box(GAME_TITLE, message, "warn")
    except pygame.error:
        pass  # без графического экрана хватит сообщения в консоли


async def main() -> int:
    parser = argparse.ArgumentParser(description=GAME_TITLE)
    parser.add_argument("--dev", action="store_true", help="панель разработчика по F1")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    root = default_root()
    lock = SingleInstanceLock(root)
    if not lock.acquire():
        _show_already_running()
        return 1
    try:
        engine = Engine(StorageManager(root))
        engine.push_view(MainMenuView(engine))
        if options.dev:
            _install_dev_tools(engine)
        await engine.run()
    finally:
        lock.release()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:  # Ctrl+C в консоли — обычный выход
        sys.exit(130)
