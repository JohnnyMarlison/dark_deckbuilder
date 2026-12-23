"""Общий запуск всех программ проекта: одна копия программы, журнал, движок."""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from pathlib import Path

import pygame

from core.locale import tr
from engine.app import Engine
from engine.instance_lock import SingleInstanceLock
from engine.storage import StorageManager

log = logging.getLogger("launcher")


class StartError(Exception):
    """Программа не может начать работу. Текст ошибки увидит человек."""


def _open_log(root: Path) -> None:
    """Пишет журнал последнего запуска в log.txt: у программы без консоли сообщения больше не увидеть."""
    handlers: list[logging.Handler] = [logging.StreamHandler()] if sys.stderr else []
    try:
        root.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(root / "log.txt", mode="w", encoding="utf-8"))
    except OSError as error:
        print(f"Журнал недоступен: {error}", file=sys.stderr)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s", handlers=handlers)


def _show_message(title: str, message: str) -> None:
    print(message, file=sys.stderr)
    try:
        pygame.display.message_box(title, message, "warn")
    except pygame.error:
        pass  # без графического экрана хватит сообщения в консоли


async def launch(title: str, app_id: str, root: Path, start: Callable[[Engine], None]) -> int:
    """Открывает окно и работает, пока его не закроют. start показывает первый экран."""
    lock = SingleInstanceLock(root, app_id)
    if not lock.acquire():
        _show_message(title, tr("app.already_running"))
        return 1
    try:
        _open_log(root)
        engine = Engine(StorageManager(root), title)
        start(engine)
        await engine.run()
    except StartError as error:
        log.error("%s", error)  # без места в коде: причина в данных, а не в программе
        _show_message(title, str(error))
        return 1
    except Exception:
        log.exception("Программа остановлена ошибкой")
        raise
    finally:
        lock.release()
    return 0
