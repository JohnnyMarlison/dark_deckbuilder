"""Свет, туман, горы и летящие частицы: общие для меню и фонов локаций."""

from __future__ import annotations

import math
import random
from functools import lru_cache

import pygame

from config import VIRTUAL_SIZE
from engine import theme

WIDTH, HEIGHT = VIRTUAL_SIZE


@lru_cache(maxsize=96)
def glow(radius: int, color: theme.Color) -> pygame.Surface:
    """Мягкое круглое свечение."""
    small = 32
    spot = pygame.Surface((small * 2, small * 2), pygame.SRCALPHA)
    for y in range(small * 2):
        for x in range(small * 2):
            distance = math.hypot(x + 0.5 - small, y + 0.5 - small) / small
            spot.set_at((x, y), (*color, round(255 * max(0.0, 1 - distance) ** 2)))
    return pygame.transform.smoothscale(spot, (radius * 2, radius * 2))


def ridge(rng: random.Random, base: float, height: float, rough: float = 0.52) -> list[tuple[float, float]]:
    """Ломаная линия гор: каждый отрезок делится пополам со случайным сдвигом."""
    points = [base - rng.uniform(0, height) for _ in range(5)]
    spread = height * 0.55
    for _ in range(6):
        halves = []
        for left, right in zip(points, points[1:]):
            halves += [left, (left + right) / 2 + rng.uniform(-spread, spread)]
        points = [*halves, points[-1]]
        spread *= rough
    step = WIDTH / (len(points) - 1)
    return [(0, HEIGHT), *((i * step, y) for i, y in enumerate(points)), (WIDTH, HEIGHT)]


class Fog:
    """Полоса тумана, которая без шва повторяется по горизонтали и медленно плывёт."""

    def __init__(self, rng: random.Random, top: int, height: int, color: theme.Color, strength: int, speed: float):
        self.top, self.speed = top, speed
        columns, rows = 14, 5
        values = [[rng.random() for _ in range(columns)] for _ in range(rows)]
        small = pygame.Surface((columns * 3, rows + 2), pygame.SRCALPHA)
        small.fill((*color, 0))
        for y, row in enumerate(values):
            fade = math.sin(math.pi * (y + 1) / (rows + 1))
            for x in range(columns * 3):
                small.set_at((x, y + 1), (*color, round(strength * fade * row[x % columns])))
        # Между соседними столбцами ровно WIDTH / columns, поэтому край сходится с началом.
        wide = pygame.transform.smoothscale(small, (round(WIDTH / columns * (columns * 3 - 1)) + 1, height))
        self._image = wide.subsurface((WIDTH, 0, WIDTH, height)).copy().convert_alpha()

    def draw(self, surface: pygame.Surface, time: float) -> None:
        shift = int(time * self.speed) % WIDTH
        surface.blit(self._image, (shift - WIDTH, self.top))
        surface.blit(self._image, (shift, self.top))


class Motes:
    """Искры, снег, пыль, светлячки. Угасшая частица начинает путь заново (пул частиц)."""

    def __init__(self, rng: random.Random, color: theme.Color, count: int, area: tuple[float, float, float, float],
                 speed: tuple[float, float], size: tuple[int, int], life: tuple[float, float] = (5, 10),
                 sway: float = 17, strength: int = 235):  # fmt: skip
        """area: где рождаются (слева, сверху, справа, снизу). speed: пикселей за секунду, y вниз."""
        self._rng, self._color, self._area, self._speed = rng, color, area, speed
        self._size, self._life, self._sway, self._strength = size, life, sway, strength
        self._motes = [self._spawn(rng.random()) for _ in range(count)]

    def _spawn(self, passed: float = 0.0) -> list[float]:
        """[x, y, скорость x, скорость y, возраст, срок, размер, размах]"""
        rng, (left, top, right, bottom) = self._rng, self._area
        pace, life = rng.uniform(0.6, 1.45), rng.uniform(*self._life)
        age, size = passed * life, rng.randint(*self._size)
        speed_x, speed_y = self._speed[0] * pace, self._speed[1] * pace
        x, y = rng.uniform(left, right) + speed_x * age, rng.uniform(top, bottom) + speed_y * age
        return [x, y, speed_x, speed_y, age, life, size, self._sway * rng.uniform(0.5, 1.5)]

    def update(self, dt: float) -> None:
        for index, mote in enumerate(self._motes):
            mote[0] += mote[2] * dt
            mote[1] += mote[3] * dt
            mote[4] += dt
            if mote[4] >= mote[5]:
                self._motes[index] = self._spawn()

    def draw(self, surface: pygame.Surface) -> None:
        for x, y, _, _, age, life, size, sway in self._motes:
            image = glow(size, self._color)
            image.set_alpha(round(self._strength * math.sin(math.pi * age / life)))
            theme.draw_centered(surface, image, (x + math.sin(age * 1.4 + sway) * sway, y))
