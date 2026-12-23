"""Глобальные константы игры. Без pygame, чтобы их мог читать и core/."""

import sys
from pathlib import Path

GAME_TITLE = "Heroes Cards and Decks"
GAME_VERSION = "0.2.0 Alpha"
APP_ID = "HeroesCardsAndDecks"  # имя папки сохранений и Мьютекса

VIRTUAL_SIZE = (1920, 1080)
SAFE_MARGIN = 48
FPS_LIMITS = (30, 60)

IS_WEB = sys.platform == "emscripten"
IS_MOBILE = sys.platform in ("android", "ios")


def resource_path(relative: str) -> Path:
    """Путь к файлу игры: и при запуске из исходников, и внутри собранного .exe."""
    base = getattr(sys, "_MEIPASS", None) or Path(__file__).resolve().parent
    return Path(base) / relative


def data_root() -> Path:
    """Папка data/. В сборке она лежит рядом с .exe, чтобы карты можно было править и забирать."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "data"
    return resource_path("data")
