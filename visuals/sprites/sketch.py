"""Кисть для частей тела: контур тушью, тень с одной стороны и блик с другой.

Часть рисуется в координатах своей кости: (вбок, вдоль), кость смотрит вверх. Свет всегда
падает спереди и сверху, поэтому кисти нужен угол, под которым кость стоит в мире.
"""

from __future__ import annotations

import math
from typing import NamedTuple

import pygame

from engine.theme import Color
from visuals.skeletons.rig import Point

INK: Color = (13, 11, 16)
_FINE = 3  # во сколько раз крупнее рисуем перед сглаживанием
_LIGHT = 52  # откуда свет: градусы по часовой стрелке от вертикали


class Part(NamedTuple):
    image: pygame.Surface
    pivot: tuple[float, float]  # где на картинке начало кости


def _tint(color: Color, factor: float) -> Color:
    """Темнее при factor < 1, светлее при factor > 1. Тени холодные, блики тёплые."""
    if factor <= 1:
        return tuple(round(channel * factor + cool * (1 - factor)) for channel, cool in zip(color, (12, 12, 30)))
    share = min(1.0, factor - 1)
    return tuple(round(channel + (warm - channel) * share) for channel, warm in zip(color, (255, 236, 205)))


def _curve(points: list[Point], steps: int = 6) -> list[Point]:
    """Замкнутая плавная линия через все точки (сплайн Катмулла — Рома)."""
    result = []
    count = len(points)
    for i in range(count):
        a, b, c, d = (points[(i + shift) % count] for shift in (-1, 0, 1, 2))
        for step in range(steps):
            t = step / steps
            result.append(tuple(
                0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t**2
                       + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t**3)
                for k in (0, 1)
            ))  # fmt: skip
    return result


class Sketch:
    def __init__(self, scale: float, world_angle: float, size: float = 110):
        """size — на сколько единиц рисунок может отойти от начала кости."""
        self._zoom = scale * _FINE
        self._half = size * self._zoom
        self._scale = scale
        self._image = pygame.Surface((round(self._half * 2),) * 2, pygame.SRCALPHA)
        turn = math.radians(_LIGHT - world_angle)
        self._light = math.sin(turn), math.cos(turn)

    def _px(self, point: Point, shift: float = 0.0) -> tuple[float, float]:
        side, along = point[0] + self._light[0] * shift, point[1] + self._light[1] * shift
        return self._half + side * self._zoom, self._half - along * self._zoom

    def shape(self, points: list[Point], color: Color, smooth: bool = False, relief: float = 2.6, ink: float = 1.3) -> None:
        """Объёмная фигура. relief — ширина тени, ink — толщина контура."""
        points = _curve(points) if smooth else points
        solid = [self._px(point) for point in points]
        if ink:
            self._stroke([*solid, solid[0]], INK, ink * 2)
        left, top = math.floor(min(x for x, _ in solid)), math.floor(min(y for _, y in solid))
        size = math.ceil(max(x for x, _ in solid)) - left + 1, math.ceil(max(y for _, y in solid)) - top + 1

        def patch(shade: tuple[int, ...], shift: float = 0.0, hole: bool = False) -> pygame.Surface:
            """Фигура на отдельном листке, сдвинутая к свету. hole вырезает её вместо того, чтобы закрасить."""
            sheet = pygame.Surface(size, pygame.SRCALPHA)
            outline = [(x - left, y - top) for x, y in solid]
            moved = [(x - left, y - top) for x, y in (self._px(point, shift) for point in points)]
            pygame.draw.polygon(sheet, shade, outline if hole else moved)
            if hole:
                pygame.draw.polygon(sheet, (0, 0, 0, 0), moved)
            return sheet

        layer = patch(_tint(color, 0.5 if relief else 1.0))
        if relief:
            layer.blit(patch(color, relief), (0, 0))
            layer.blit(patch(_tint(color, 1.34), -relief * 0.42, hole=True), (0, 0))
            layer.blit(patch((255, 255, 255)), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        self._image.blit(layer, (left, top))

    def ellipse(self, center: Point, radius: Point, color: Color, relief: float = 2.2, ink: float = 1.2) -> None:
        points = [
            (center[0] + radius[0] * math.sin(math.radians(angle)), center[1] + radius[1] * math.cos(math.radians(angle)))
            for angle in range(0, 360, 15)
        ]
        self.shape(points, color, relief=relief, ink=ink)

    def line(self, points: list[Point], color: Color, width: float) -> None:
        self._stroke([self._px(point) for point in points], color, width)

    def _stroke(self, points: list[tuple[float, float]], color: Color, width: float) -> None:
        """Ломаная с круглыми стыками."""
        size = max(1, round(width * self._zoom))
        for a, b in zip(points, points[1:]):
            pygame.draw.line(self._image, color, a, b, size)
        for point in points:
            pygame.draw.circle(self._image, color, point, size / 2)

    def finish(self) -> Part:
        """Обрезает пустые края и уменьшает до нужного размера."""
        box = self._image.get_bounding_rect().inflate(2 * _FINE, 2 * _FINE).clip(self._image.get_rect())
        size = max(1, round(box.width / _FINE)), max(1, round(box.height / _FINE))
        image = pygame.transform.smoothscale(self._image.subsurface(box), size)
        return Part(image, ((self._half - box.x) * size[0] / box.width, (self._half - box.y) * size[1] / box.height))
