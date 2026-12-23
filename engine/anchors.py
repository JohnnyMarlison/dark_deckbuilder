"""UIAnchor: расстановка интерфейса от краёв и центра экрана."""

from __future__ import annotations

from enum import Enum

import pygame

from config import SAFE_MARGIN, VIRTUAL_SIZE

SCREEN_RECT = pygame.Rect((0, 0), VIRTUAL_SIZE)
SAFE_AREA = SCREEN_RECT.inflate(-2 * SAFE_MARGIN, -2 * SAFE_MARGIN)


class UIAnchor(Enum):
    """Точка привязки. Значение — доля ширины и высоты области."""

    TOP_LEFT = (0.0, 0.0)
    TOP = (0.5, 0.0)
    TOP_RIGHT = (1.0, 0.0)
    LEFT = (0.0, 0.5)
    CENTER = (0.5, 0.5)
    RIGHT = (1.0, 0.5)
    BOTTOM_LEFT = (0.0, 1.0)
    BOTTOM = (0.5, 1.0)
    BOTTOM_RIGHT = (1.0, 1.0)

    def place(
        self,
        size: tuple[int, int],
        offset: tuple[int, int] = (0, 0),
        area: pygame.Rect = SAFE_AREA,
    ) -> pygame.Rect:
        """Прямоугольник size внутри area. offset: вправо и вниз положительный."""
        fx, fy = self.value
        x = area.x + (area.width - size[0]) * fx + offset[0]
        y = area.y + (area.height - size[1]) * fy + offset[1]
        return pygame.Rect(round(x), round(y), *size)
