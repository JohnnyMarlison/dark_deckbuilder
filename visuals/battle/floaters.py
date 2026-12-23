"""Всплывающие числа, брызги и росчерк клинка."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from functools import lru_cache

import pygame

from engine import theme
from visuals.atmosphere import glow

_LIFE = 1.25
_GRAVITY = 1500


@lru_cache(maxsize=256)
def _outlined(string: str, size: int, color: theme.Color) -> pygame.Surface:
    """Текст с тёмной обводкой: читается на любом фоне."""
    ink, edge = theme.text(string, size, color, theme.TITLE), theme.text(string, size, theme.OBSIDIAN, theme.TITLE)
    image = pygame.Surface((ink.get_width() + 8, ink.get_height() + 8), pygame.SRCALPHA)
    for angle in range(0, 360, 30):
        image.blit(edge, (4 + 3 * math.cos(math.radians(angle)), 4 + 3 * math.sin(math.radians(angle))))
    image.blit(ink, (4, 4))
    return image


@dataclass
class _Floater:
    image: pygame.Surface
    x: float
    y: float
    age: float = 0.0


@dataclass
class _Drop:
    x: float
    y: float
    speed_x: float
    speed_y: float
    size: float
    color: theme.Color
    left: float


@dataclass
class _Slash:
    x: float
    y: float
    side: int
    age: float = 0.0


class Effects:
    """Всё, что вспыхивает поверх бойцов и быстро гаснет."""

    def __init__(self):
        self._rng = random.Random(3)
        self._floaters: list[_Floater] = []
        self._drops: list[_Drop] = []
        self._slashes: list[_Slash] = []

    def say(self, string: str, pos: tuple[float, float], color: theme.Color, size: int = 40) -> None:
        """Надпись над бойцом. Если место занято, встаёт выше уже показанных."""
        x, y = pos
        while any(abs(other.x - x) < 150 and abs(other.y - y) < 38 for other in self._floaters):
            y -= 40
        self._floaters.append(_Floater(_outlined(string, size, color), x, y))

    def burst(self, pos: tuple[float, float], color: theme.Color, count: int, side: int = 0) -> None:
        """Брызги. side — куда их отбрасывает: −1 влево, 1 вправо."""
        for _ in range(count):
            speed, angle = self._rng.uniform(120, 520), self._rng.uniform(0, math.tau)
            self._drops.append(_Drop(
                *pos, math.cos(angle) * speed + side * 220, math.sin(angle) * speed - 160,
                self._rng.uniform(2.5, 6.5), _tinted(color, self._rng.uniform(0.75, 1.3)), self._rng.uniform(0.35, 0.75),
            ))  # fmt: skip

    def slash(self, pos: tuple[float, float], side: int) -> None:
        self._slashes.append(_Slash(*pos, side))

    def update(self, dt: float) -> None:
        for floater in self._floaters:
            floater.age += dt
            floater.y -= 46 * dt
        for drop in self._drops:
            drop.left -= dt
            drop.speed_y += _GRAVITY * dt
            drop.x += drop.speed_x * dt
            drop.y += drop.speed_y * dt
        for slash in self._slashes:
            slash.age += dt
        self._floaters = [floater for floater in self._floaters if floater.age < _LIFE]
        self._drops = [drop for drop in self._drops if drop.left > 0]
        self._slashes = [slash for slash in self._slashes if slash.age < 0.2]

    def draw(self, surface: pygame.Surface) -> None:
        for slash in self._slashes:
            _draw_slash(surface, slash)
        for drop in self._drops:
            pygame.draw.circle(surface, drop.color, (drop.x, drop.y), drop.size * min(1.0, drop.left * 4))
        for floater in self._floaters:
            floater.image.set_alpha(round(255 * min(1.0, (_LIFE - floater.age) * 3)))
            grow = 1 + 0.35 * max(0.0, 1 - floater.age / 0.12)
            image = floater.image if grow == 1 else pygame.transform.smoothscale_by(floater.image, grow)
            theme.draw_centered(surface, image, (floater.x, floater.y))


def _tinted(color: theme.Color, factor: float) -> theme.Color:
    return tuple(min(255, round(channel * factor)) for channel in color)


def _draw_slash(surface: pygame.Surface, slash: _Slash) -> None:
    """Полумесяц, который раскрывается по ходу удара и сужается."""
    part = slash.age / 0.2
    reach, width = 150, 26 * (1 - part)
    outer, inner = [], []
    for step in range(17):
        along = step / 16
        if along > part * 2.4:
            break
        angle = math.radians(-70 + 150 * along)
        thick = width * math.sin(math.pi * along)
        x, y = math.cos(angle), math.sin(angle)
        center = slash.x - slash.side * reach * 0.72, slash.y
        outer.append((center[0] + slash.side * x * (reach + thick), center[1] + y * (reach + thick)))
        inner.append((center[0] + slash.side * x * (reach - thick * 0.4), center[1] + y * (reach - thick * 0.4)))
    if len(outer) > 1:
        pygame.draw.polygon(surface, (255, 246, 226), [*outer, *reversed(inner)])
    spark = glow(90, (255, 226, 180))
    spark.set_alpha(round(200 * (1 - part)))
    theme.draw_centered(surface, spark, (slash.x, slash.y))
