"""Табличка над бойцом: имя, здоровье, Защита, стамина и статусы."""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache

import pygame

from core.effects.rules import StatusRules
from core.entities.creature import Snapshot
from core.locale import tr
from engine import theme

BAR = (280, 26)
_BLOCK: theme.Color = (150, 182, 226)
_HARM: theme.Color = (196, 82, 66)
_HELP: theme.Color = (104, 164, 104)


def draw_plate(surface: pygame.Surface, center: tuple[int, int], name: str, shown: Snapshot, trail: float,
               statuses: Mapping[str, StatusRules]) -> list[tuple[pygame.Rect, str]]:  # fmt: skip
    """center — середина полосы здоровья, trail — сколько здоровья было до удара.

    Возвращает, где на экране лежит каждый статус, чтобы показать подсказку. Столп лежит там же с ключом «stance.<id>».
    """
    bar = pygame.Rect(0, 0, *BAR)
    bar.center = center
    theme.draw_text(surface, name, (bar.centerx, bar.y - 22), 30, theme.PARCHMENT, theme.TITLE, "center")
    pygame.draw.rect(surface, theme.OBSIDIAN, bar.inflate(8, 8), border_radius=6)
    pygame.draw.rect(surface, theme.GOLD_DARK, bar.inflate(8, 8), 2, border_radius=6)
    for value, color in ((trail, (214, 190, 150)), (shown.hp, (150, 32, 32))):
        width = round(bar.width * min(1.0, value / shown.max_hp))
        if width > 0:
            pygame.draw.rect(surface, color, (bar.x, bar.y, width, bar.height), border_radius=3)
    pygame.draw.rect(surface, (196, 66, 58), (bar.x, bar.y, round(bar.width * shown.hp / shown.max_hp), 6), border_radius=3)
    theme.draw_text(surface, f"{shown.hp} / {shown.max_hp}", bar.center, 24, theme.PARCHMENT, align="center")
    if shown.block:
        badge = bar.x - 12, bar.centery
        theme.draw_centered(surface, _shield(56), badge)
        theme.draw_text(surface, str(shown.block), badge, 27, theme.OBSIDIAN, theme.TITLE, "center")
    for index in range(shown.stamina):
        theme.draw_centered(
            surface, theme.rhombus(16, theme.GOLD_BRIGHT), (bar.centerx + (index - (shown.stamina - 1) / 2) * 19, bar.bottom + 15)
        )
    return _draw_statuses(surface, bar.centerx, bar.bottom + 30, shown, statuses)


def _draw_statuses(surface: pygame.Surface, x: int, top: int, shown: Snapshot, rules: Mapping[str, StatusRules]):
    chips = [(f"stance.{shown.stance}", _chip(tr(f"stance.{shown.stance}"), theme.GOLD))] if shown.stance else []
    chips += [
        (status, _chip(f"{rules[status].name} {stacks}", _HARM if rules[status].negative else _HELP))
        for status, stacks in shown.statuses.items()
    ]
    places, row, width = [], [], 0
    for status, chip in [*chips, ("", None)]:
        if row and (chip is None or width + chip.get_width() + 6 > BAR[0] + 70):
            left = x - (width - 6) // 2
            for key, image in row:
                places.append((surface.blit(image, (left, top)), key))
                left += image.get_width() + 6
            top, row, width = top + 34, [], 0
        if chip:
            row.append((status, chip))
            width += chip.get_width() + 6
    return places


@lru_cache(maxsize=128)
def _chip(string: str, color: theme.Color) -> pygame.Surface:
    words = theme.text(string, 21, theme.PARCHMENT)
    image = theme.plate((words.get_width() + 22, 30), theme.SLATE, theme.OBSIDIAN, color, 6, 235).copy()
    image.blit(words, words.get_rect(center=image.get_rect().center))
    return image


@lru_cache(maxsize=4)
def _shield(size: int) -> pygame.Surface:
    scale = size * 4 / 100
    image = pygame.Surface((size * 4, size * 4), pygame.SRCALPHA)
    shape = [(x * scale, y * scale) for x, y in ((50, 4), (88, 16), (84, 54), (68, 80), (50, 96), (32, 80), (16, 54), (12, 16))]
    pygame.draw.polygon(image, _BLOCK, shape)
    pygame.draw.polygon(image, theme.OBSIDIAN, shape, 10)
    return pygame.transform.smoothscale(image, (size, size))
