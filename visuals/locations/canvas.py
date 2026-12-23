"""Холст, на котором собирается неподвижная часть локации."""

from __future__ import annotations

import math
from typing import NamedTuple

import pygame

from engine.theme import Color
from visuals.atmosphere import HEIGHT, WIDTH, glow

Points = list[tuple[float, float]]

HORIZON = 640  # где земля встречается со стеной или небом
_SMOOTH = 2  # рисуем крупнее и уменьшаем, чтобы края были гладкими


class Light(NamedTuple):
    """Живой огонь: он дрожит каждый кадр, поэтому рисуется поверх холста."""

    x: float
    y: float
    size: float  # высота языка пламени, 0 — только свечение
    radius: int
    color: Color
    core: Color


def color_of(value: str) -> Color:
    return tuple(pygame.Color(value))[:3]


def shade(color: Color, factor: float) -> Color:
    """Темнее при factor < 1, светлее при factor > 1."""
    return tuple(max(0, min(255, round(channel * factor))) for channel in color)


def mix(a: Color, b: Color, part: float) -> Color:
    return tuple(round(x + (y - x) * part) for x, y in zip(a, b))


class Canvas:
    def __init__(self):
        self.image = pygame.Surface((WIDTH * _SMOOTH, HEIGHT * _SMOOTH))
        self.lights: list[Light] = []

    @staticmethod
    def _up(points: Points) -> Points:
        return [(x * _SMOOTH, y * _SMOOTH) for x, y in points]

    def poly(self, points: Points, color: Color) -> None:
        pygame.draw.polygon(self.image, color, self._up(points))

    def line(self, points: Points, color: Color, width: float = 1.0) -> None:
        """Ломаная с круглыми стыками."""
        size = max(1, round(width * _SMOOTH))
        points = self._up(points)
        pygame.draw.lines(self.image, color, False, points, size)
        if size > 3:
            for point in points:
                pygame.draw.circle(self.image, color, point, size / 2)

    def ellipse(self, center: tuple[float, float], rx: float, ry: float, color: Color) -> None:
        box = ((center[0] - rx) * _SMOOTH, (center[1] - ry) * _SMOOTH, rx * 2 * _SMOOTH, ry * 2 * _SMOOTH)
        pygame.draw.ellipse(self.image, color, box)

    def rect(self, x: float, y: float, width: float, height: float, color: Color) -> None:
        pygame.draw.rect(self.image, color, (round(x * _SMOOTH), round(y * _SMOOTH), round(width * _SMOOTH), round(height * _SMOOTH)))

    def arch(self, x: float, base: float, width: float, height: float, color: Color, pointed: float = 0.0) -> None:
        """Проём с круглым (0) или стрельчатым (1) верхом. x — середина."""
        self.poly(arch_points(x, base, width, height, pointed), color)

    def glow(self, center: tuple[float, float], radius: float, color: Color, strength: float = 1.0) -> None:
        """Неподвижный свет: складывается с тем, что под ним."""
        size = round(radius * _SMOOTH)
        image = pygame.transform.smoothscale(glow(64, (255, 255, 255)), (size * 2, size * 2))
        lit = pygame.Surface(image.get_size())
        lit.blit(image, (0, 0))
        lit.fill(shade(color, strength), special_flags=pygame.BLEND_RGB_MULT)
        self.image.blit(lit, (center[0] * _SMOOTH - size, center[1] * _SMOOTH - size), special_flags=pygame.BLEND_RGB_ADD)

    def layer(self) -> Canvas:
        """Прозрачный лист, в котором можно прорезать дыры."""
        sheet = Canvas.__new__(Canvas)
        sheet.image = pygame.Surface(self.image.get_size(), pygame.SRCALPHA)
        sheet.lights = self.lights
        return sheet

    def cut(self, points: Points) -> None:
        pygame.draw.polygon(self.image, (0, 0, 0, 0), self._up(points))

    def paste(self, sheet: Canvas) -> None:
        self.image.blit(sheet.image, (0, 0))

    def finish(self) -> pygame.Surface:
        return pygame.transform.smoothscale(self.image, (WIDTH, HEIGHT)).convert()


def arch_points(x: float, base: float, width: float, height: float, pointed: float = 0.0) -> Points:
    half = width / 2
    spring = base - height + half * (1 + pointed * 0.7)  # отсюда начинается закругление
    points = [(x - half, base), (x - half, spring)]
    for step in range(1, 24):
        angle = math.pi * step / 24
        side, up = -math.cos(angle), math.sin(angle)
        points.append((x + half * side, spring - half * (up + pointed * 0.7 * (1 - abs(side)) ** 0.8)))
    return [*points, (x + half, spring), (x + half, base)]
