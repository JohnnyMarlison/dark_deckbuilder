"""Дорога похода: ромб на каждый бой, у босса он крупнее."""

from __future__ import annotations

from collections.abc import Sequence

import pygame

from core.modes.arcade_run import Level
from engine import theme

_STEP = 34


def road_width(road: Sequence[Level]) -> int:
    return _STEP * (len(road) - 1)


def draw_road(surface: pygame.Surface, road: Sequence[Level], current: int, left: tuple[int, int]) -> None:
    """left — середина первого ромба. Пройденное золотое, текущий бой красный."""
    x, y = left
    pygame.draw.line(surface, theme.OBSIDIAN, (x, y), (x + road_width(road), y), 6)
    pygame.draw.line(surface, theme.GOLD_DARK, (x, y), (x + road_width(road), y), 2)
    for index, level in enumerate(road):
        size = 34 if level.boss else 22
        fill = theme.GOLD if index < current else theme.BLOOD if index == current else theme.SLATE
        border = theme.GOLD_BRIGHT if index <= current else theme.GOLD_DARK
        theme.draw_centered(surface, theme.rhombus(size + 8 * (index == current), fill, border), (x + index * _STEP, y))
