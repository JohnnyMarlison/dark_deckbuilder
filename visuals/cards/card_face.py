"""Лицевая сторона карты: стоимость, название, значок типа и текст."""

from __future__ import annotations

from functools import lru_cache

import pygame

from engine import theme

CARD_SIZE = (270, 390)

_TINTS: dict[str, theme.Color] = {
    "attack": (96, 28, 28),
    "defense": (42, 60, 84),
    "spell": (68, 46, 96),
    "heal": (40, 78, 54),
}
_LABELS = {"attack": "Атака", "defense": "Защита", "spell": "Заклинание", "heal": "Исцеление"}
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

    title = pygame.Rect(rect.x + 56, rect.y + 14, rect.width - 76, 54)
    theme.draw_centered(surface, _fitted(name or "Без названия", (26, 23, 20, 17), title.size, theme.PARCHMENT, theme.TITLE), title.center)

    art = pygame.Rect(rect.x + 18, rect.y + 76, rect.width - 36, 112)
    surface.blit(theme.plate(art.size, tint, theme.OBSIDIAN, theme.GOLD_DARK, 10), art)
    theme.draw_centered(surface, _glyph(kind, 78), art.center)
    theme.draw_text(surface, _LABELS.get(kind, kind), (rect.centerx, art.bottom + 16), 20, theme.ASH, align="center")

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
