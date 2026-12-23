"""Окно игры и виртуальный холст 1920×1080."""

from __future__ import annotations

import logging
import os
import warnings

import pygame

from config import IS_MOBILE, IS_WEB, VIRTUAL_SIZE
from engine import theme

log = logging.getLogger(__name__)

_WINDOW_SHARE = 0.9  # какую часть рабочего стола занимает окно при запуске
_MIN_WINDOW = (960, 540)


def configure_sdl() -> None:
    """Настройки SDL, которые нужно задать до pygame.init()."""
    # Плавное масштабирование холста вместо «ступенек».
    os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "linear")
    # По этому имени pygame разрешает SCALED-окну дробный масштаб.
    # Без него на экранах меньше 1920×1080 холст обрезается.
    os.environ.setdefault("SDL_HINT_RENDER_SCALE_QUALITY", "1")
    # Чёткая картинка на Windows с масштабом экрана 125–150%.
    os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")


def fit_window(desktop: tuple[int, int]) -> tuple[int, int]:
    """Наибольшее окно с пропорциями холста, которое помещается на рабочий стол."""
    scale = min(desktop[0] / VIRTUAL_SIZE[0], desktop[1] / VIRTUAL_SIZE[1]) * _WINDOW_SHARE
    return round(VIRTUAL_SIZE[0] * scale), round(VIRTUAL_SIZE[1] * scale)


class Display:
    """Создаёт окно и отдаёт холст. Координаты мыши pygame.SCALED пересчитывает сам."""

    def __init__(self, fullscreen: bool, title: str):
        self._title = title
        self.fullscreen = False
        self.surface: pygame.Surface
        self.set_fullscreen(fullscreen)

    def set_fullscreen(self, fullscreen: bool) -> None:
        if pygame.display.get_surface():
            # Окно пересоздаётся целиком: повторный set_mode для SCALED
            # зависает на компьютерах без аппаратного ускорения.
            pygame.display.quit()
            pygame.display.init()
        pygame.display.set_caption(self._title)
        pygame.display.set_icon(theme.emblem(64))
        if fullscreen:
            try:
                self.surface = pygame.display.set_mode(VIRTUAL_SIZE, pygame.SCALED | pygame.FULLSCREEN)
                self.fullscreen = True
                return
            except pygame.error as error:
                log.warning("Полный экран недоступен: %s", error)
        self.surface = pygame.display.set_mode(VIRTUAL_SIZE, pygame.SCALED | pygame.RESIZABLE)
        self.fullscreen = False
        if not (IS_WEB or IS_MOBILE):
            self._fit_to_desktop()

    @staticmethod
    def _fit_to_desktop() -> None:
        # pygame запрещает SCALED-окну быть меньше холста, и на ноутбуке оно
        # уходит за край экрана. Снять запрет можно только через Window.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            window = pygame.Window.from_display_module()
        size = fit_window(pygame.display.get_desktop_sizes()[0])
        window.minimum_size = (min(_MIN_WINDOW[0], size[0]), min(_MIN_WINDOW[1], size[1]))
        window.size = size
        window.position = pygame.WINDOWPOS_CENTERED

    @staticmethod
    def flip() -> None:
        pygame.display.flip()
