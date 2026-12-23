"""Призма стихий: сферы, которые парят за спиной Элементалиста."""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache

import pygame

from engine import theme
from visuals.atmosphere import glow

ORB_COLORS: dict[str, theme.Color] = {
    "fire": (246, 130, 54),
    "frost": (120, 200, 250),
    "earth": (176, 140, 84),
    "air": (206, 190, 250),
}
_SIZE = 46
_STEP = 58


def draw_orbs(surface: pygame.Surface, top: tuple[int, int], orbs: Sequence[str], slots: int) -> None:
    """Столбик снизу вверх: новая сфера встаёт сверху. Пустые места видны кольцами."""
    x, y = top
    for index in range(slots):
        place = x + (12 if index % 2 else 0), y + (slots - 1 - index) * _STEP
        if index < len(orbs):
            theme.draw_centered(surface, glow(_SIZE, ORB_COLORS[orbs[index]]), place)
            theme.draw_centered(surface, _orb(ORB_COLORS[orbs[index]]), place)
        else:
            theme.draw_centered(surface, _slot(), place)


@lru_cache(maxsize=8)
def _orb(color: theme.Color) -> pygame.Surface:
    big = _SIZE * 4
    image = pygame.Surface((big, big), pygame.SRCALPHA)
    pygame.draw.circle(image, theme.OBSIDIAN, (big // 2, big // 2), big // 2)
    for step in range(12):
        share = step / 11
        tone = tuple(round(channel * (0.55 + 0.45 * share) + (255 - channel) * 0.75 * max(0.0, share - 0.45)) for channel in color)
        pygame.draw.circle(image, tone, (big * (0.5 + 0.12 * share), big * (0.5 - 0.14 * share)), big * (0.44 - 0.34 * share))
    return pygame.transform.smoothscale(image, (_SIZE, _SIZE))


@lru_cache(maxsize=1)
def _slot() -> pygame.Surface:
    big = _SIZE * 4
    image = pygame.Surface((big, big), pygame.SRCALPHA)
    pygame.draw.circle(image, (*theme.OBSIDIAN, 150), (big // 2, big // 2), big // 2 - 6)
    pygame.draw.circle(image, (*theme.GOLD_DARK, 255), (big // 2, big // 2), big // 2 - 6, 8)
    return pygame.transform.smoothscale(image, (_SIZE, _SIZE))
