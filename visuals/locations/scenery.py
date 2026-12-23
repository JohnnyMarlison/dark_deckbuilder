"""Фон локации: картинка из слоёв, дрожащий огонь, туман и частицы.

Что где стоит, описано в data/locations/<id>/<id>_visual.json, а здесь только порядок рисования.
"""

from __future__ import annotations

import logging
import math
import random
from functools import lru_cache

import pygame

from config import VIRTUAL_SIZE
from core.effects.rules import Location
from engine import theme
from visuals.atmosphere import HEIGHT, WIDTH, Fog, Motes, glow
from visuals.locations.canvas import HORIZON, Canvas, Light, color_of, shade
from visuals.locations.props import PROPS

log = logging.getLogger(__name__)


class Scenery:
    def __init__(self, location: Location):
        look = location.visual
        rng = random.Random(location.id)  # фон всегда одинаковый
        self._still, self._lights = _paint(look, rng)
        self._fog, self._motes = [], []
        for item in look.get("ambient", ()):
            options = {key: value for key, value in item.items() if key not in ("kind", "color")}
            color = color_of(item["color"])
            if item["kind"] == "fog":
                self._fog.append(Fog(rng, options["top"], options["height"], color, options["strength"], options["speed"]))
            elif item["kind"] == "motes":
                self._motes.append(Motes(rng, color, **options))
            else:
                log.warning("Локация %s: неизвестный вид движения %s", location.id, item["kind"])
        self._time = 0.0

    def update(self, dt: float) -> None:
        self._time += dt
        for motes in self._motes:
            motes.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        """Всё, что позади бойцов."""
        surface.blit(self._still, (0, 0))
        for index, light in enumerate(self._lights):
            _draw_fire(surface, light, self._time + index * 1.7)

    def draw_front(self, surface: pygame.Surface) -> None:
        """Туман и частицы перед бойцами."""
        for fog in self._fog:
            fog.draw(surface, self._time)
        for motes in self._motes:
            motes.draw(surface)


def _paint(look: dict, rng: random.Random) -> tuple[pygame.Surface, list[Light]]:
    canvas = Canvas()
    width, height = canvas.image.get_size()
    line = height * HORIZON // HEIGHT
    sky, ground = [(*color_of(color), 255) for color in look["sky"]], [(*color_of(color), 255) for color in look["ground"]]
    canvas.image.blit(theme.vertical_gradient((width, line), *sky), (0, 0))
    canvas.image.blit(theme.vertical_gradient((width, height - line), *ground), (0, line))
    for layer in look["layers"]:
        options = {key: value for key, value in layer.items() if key not in ("kind", "color")}
        painter = PROPS.get(layer["kind"])
        if not painter:
            log.warning("Неизвестный предмет %s", layer["kind"])
        else:
            painter(canvas, rng, color_of(layer["color"]), **options)
    image = canvas.finish()
    _add_grit(image, rng, look.get("grit", 1500))
    image.blit(_vignette(), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    return image, canvas.lights


def _add_grit(image: pygame.Surface, rng: random.Random, count: int) -> None:
    """Камешки и неровности: без них земля выглядит пустой."""
    for _ in range(count):
        depth = rng.random() ** 0.7
        x, y = rng.randrange(WIDTH), round(HORIZON + 8 + (HEIGHT - HORIZON - 12) * depth)
        size = 1 + round(5 * depth * rng.random())
        base = image.get_at((x, y))[:3]
        pygame.draw.ellipse(image, shade(base, 0.72), (x, y, size * 3, size))
        pygame.draw.ellipse(image, shade(base, rng.uniform(1.05, 1.25)), (x, y - 1, size * 3, max(1, size - 1)))


@lru_cache(maxsize=1)
def _vignette() -> pygame.Surface:
    """Края темнее середины: взгляд остаётся на бойцах, а карты и счётчики читаются."""
    small = pygame.Surface((64, 36))
    for y in range(36):
        for x in range(64):
            far = math.hypot((x - 31.5) / 40, (y - 17) / 25)
            light = round(255 * max(0.3, 1 - max(0.0, far - 0.42) * 0.9))
            small.set_at((x, y), (light, light, light))
    return pygame.transform.smoothscale(small, VIRTUAL_SIZE)


def _draw_fire(surface: pygame.Surface, light: Light, time: float) -> None:
    flicker = 0.86 + 0.09 * math.sin(time * 9.1) + 0.05 * math.sin(time * 23.7)
    halo = glow(light.radius, light.color)
    halo.set_alpha(round(120 * flicker))
    theme.draw_centered(surface, halo, (light.x, light.y - light.size * 0.4))
    if not light.size:
        return
    for part, color in ((1.0, light.color), (0.66, shade(light.color, 1.25)), (0.4, light.core)):
        pygame.draw.polygon(surface, color, _tongue(light, part, time))


def _tongue(light: Light, part: float, time: float) -> list[tuple[float, float]]:
    """Язык пламени: чем выше, тем сильнее его качает."""
    height = light.size * part * (0.92 + 0.12 * math.sin(time * 11))
    half = light.size * 0.3 * part
    left, right = [], []
    for step in range(9):
        up = step / 8
        wide = half * math.sin(math.pi * (0.24 + 0.76 * up)) ** 0.9 * (1 - up * 0.25)
        sway = up * up * light.size * 0.13 * (math.sin(time * 7 - up * 3) + 0.5 * math.sin(time * 13.3 - up * 5))
        y = light.y - height * up
        left.append((light.x + sway - wide, y))
        right.append((light.x + sway + wide, y))
    return [*left, *reversed(right)]
