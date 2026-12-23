"""Лицевая сторона карты: стоимость, название, значок типа и текст."""

from __future__ import annotations

from functools import lru_cache

import pygame

from core.effects import vocabulary
from engine import theme
from visuals.battle.orbs import ORB_COLORS

CARD_SIZE = (270, 390)

_TINTS: dict[str, theme.Color] = {
    "attack": (96, 28, 28),
    "defense": (42, 60, 84),
    "spell": (68, 46, 96),
    "heal": (40, 78, 54),
}
_UNKNOWN: theme.Color = (60, 58, 66)

# Значки в сетке 100×100
_GLYPHS: dict[str, list[list[tuple[int, int]]]] = {
    "attack": [
        [(50, 4), (58, 16), (56, 64), (44, 64), (42, 16)],
        [(28, 64), (72, 64), (72, 71), (28, 71)],
        [(46, 71), (54, 71), (54, 88), (46, 88)],
        [(50, 84), (57, 91), (50, 98), (43, 91)],
    ],
    "defense": [[(50, 6), (86, 18), (83, 54), (68, 80), (50, 95), (32, 80), (17, 54), (14, 18)]],
    "spell": [
        [(50, 4), (59, 41), (96, 50), (59, 59), (50, 96), (41, 59), (4, 50), (41, 41)],
        [(80, 12), (84, 20), (92, 24), (84, 28), (80, 36), (76, 28), (68, 24), (76, 20)],
    ],
    "heal": [[(38, 8), (62, 8), (62, 38), (92, 38), (92, 62), (62, 62), (62, 92), (38, 92), (38, 62), (8, 62), (8, 38), (38, 38)]],
}


@lru_cache(maxsize=16)
def _glyph(kind: str, size: int) -> pygame.Surface:
    scale = size * 4 / 100
    image = pygame.Surface((size * 4, size * 4), pygame.SRCALPHA)
    for points in _GLYPHS.get(kind, []):
        shape = [(x * scale, y * scale) for x, y in points]
        pygame.draw.polygon(image, theme.GOLD_BRIGHT, shape)
        pygame.draw.polygon(image, theme.GOLD_DARK, shape, 6)
    return pygame.transform.smoothscale(image, (size, size))


@lru_cache(maxsize=256)
def _fitted(string: str, sizes: tuple[int, ...], box: tuple[int, int], color: theme.Color, font: str) -> pygame.Surface:
    """Самый крупный текст, который помещается в рамку."""
    image = theme.text(string, sizes[0], color, font, box[0])
    for size in sizes[1:]:
        if image.get_width() <= box[0] and image.get_height() <= box[1]:
            break
        image = theme.text(string, size, color, font, box[0])
    return image


def draw_card(surface: pygame.Surface, pos: tuple[int, int], name: str, kind: str, cost: int, text: str) -> None:
    rect = pygame.Rect(pos, CARD_SIZE)
    tint = _TINTS.get(kind, _UNKNOWN)
    surface.blit(theme.plate(rect.size, theme.SLATE_LIGHT, theme.OBSIDIAN, theme.GOLD, 16), rect)

    title = pygame.Rect(rect.x + 68, rect.y + 14, rect.width - 84, 54)
    theme.draw_centered(surface, _fitted(name or "Без названия", (26, 23, 20, 17), title.size, theme.PARCHMENT, theme.TITLE), title.center)

    art = pygame.Rect(rect.x + 18, rect.y + 76, rect.width - 36, 112)
    surface.blit(theme.plate(art.size, tint, theme.OBSIDIAN, theme.GOLD_DARK, 10), art)
    theme.draw_centered(surface, _glyph(kind, 78), art.center)
    theme.draw_text(
        surface, vocabulary.label_of(vocabulary.CARD_TYPES, kind), (rect.centerx, art.bottom + 16), 20, theme.ASH, align="center"
    )

    body = pygame.Rect(rect.x + 20, art.bottom + 32, rect.width - 40, rect.bottom - art.bottom - 48)
    if text:
        old_clip = surface.get_clip()
        surface.set_clip(body.clip(old_clip))
        words = _fitted(text, (23, 21, 19, 17, 15, 13), body.size, theme.PARCHMENT, theme.BODY)
        surface.blit(words, words.get_rect(midtop=body.midtop) if words.get_height() > body.height else words.get_rect(center=body.center))
        surface.set_clip(old_clip)

    gem = (rect.x + 32, rect.y + 34)
    theme.draw_centered(surface, theme.rhombus(66, theme.BLOOD, theme.GOLD_BRIGHT), gem)
    theme.draw_text(surface, str(cost), gem, 32, theme.PARCHMENT, theme.TITLE, "center")


# Осколки льда по краям карты: вершины в долях ширины и высоты, прозрачность
_SHARDS = (
    ([(0, 0), (0.46, 0), (0.16, 0.09), (0.2, 0.2), (0, 0.33)], 150),
    ([(0.4, 0), (1, 0), (1, 0.12), (0.8, 0.07), (0.62, 0.11)], 110),
    ([(1, 0.1), (1, 0.52), (0.88, 0.36), (0.93, 0.24)], 130),
    ([(0, 0.3), (0.09, 0.42), (0.05, 0.56), (0.14, 0.7), (0, 0.8)], 120),
    ([(0, 0.76), (0.2, 0.86), (0.36, 0.93), (0.5, 1), (0, 1)], 160),
    ([(0.44, 1), (0.6, 0.94), (0.78, 0.9), (0.86, 0.74), (1, 0.6), (1, 1)], 140),
)
_CRACKS = (((0.16, 0.09), (0.34, 0.24), (0.3, 0.38)), ((0.88, 0.36), (0.7, 0.46), (0.74, 0.6)), ((0.36, 0.93), (0.42, 0.76), (0.32, 0.64)))


@lru_cache(maxsize=1)
def ice() -> pygame.Surface:
    """Лёд поверх замороженной карты."""
    width, height = CARD_SIZE[0] * 2, CARD_SIZE[1] * 2
    color = ORB_COLORS["frost"]
    pale = tuple(channel + (255 - channel) * 2 // 3 for channel in color)
    image = pygame.Surface((width, height), pygame.SRCALPHA)
    image.fill((*color, 58))
    for shape, alpha in _SHARDS:
        points = [(x * width, y * height) for x, y in shape]
        shard = pygame.Surface((width, height), pygame.SRCALPHA)
        pygame.draw.polygon(shard, (*color, alpha), points)
        pygame.draw.lines(shard, (*pale, 230), False, points[1:], 5)
        image.blit(shard, (0, 0))
    for crack in _CRACKS:
        pygame.draw.lines(image, (*pale, 170), False, [(x * width, y * height) for x, y in crack], 4)
    cut = 32  # углы срезаны так же, как у самой карты
    right, bottom = width - cut, height - cut
    outline = [(cut, 0), (right, 0), (width, cut), (width, bottom), (right, height), (cut, height), (0, bottom), (0, cut)]
    mask = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), outline)
    image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pygame.draw.polygon(image, (*pale, 255), outline, 6)
    return pygame.transform.smoothscale(image, CARD_SIZE)
