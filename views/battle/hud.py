"""Надписи вокруг боя: стамина, подсказка к статусу, намерения врага."""

from __future__ import annotations

from collections.abc import Sequence

import pygame

from core.data_loader.game_data import GameData
from core.entities.ai_patterns import Intent
from core.entities.creature import Creature
from core.locale import tr
from engine import theme

_RED: theme.Color = (238, 92, 72)
_BLUE: theme.Color = (150, 182, 226)


def draw_stamina(surface: pygame.Surface, hero: Creature) -> None:
    theme.draw_centered(surface, theme.rhombus(118, theme.BLOOD, theme.GOLD_BRIGHT), (110, 960))
    amount = f"{hero.stamina}/{hero.max_stamina}" if hero.stamina <= hero.max_stamina else str(hero.stamina)
    theme.draw_text(surface, amount, (110, 960), 38, theme.PARCHMENT, theme.TITLE, "center")
    theme.draw_text(surface, tr("battle.stamina"), (110, 1034), 24, theme.ASH, align="center")


def about(key: str, data: GameData) -> str:
    """Подсказка к значку на табличке: статус или Столп."""
    if key.startswith("stance."):
        return tr(f"stance_about.{key.removeprefix('stance.')}")
    rules = data.statuses[key]
    return f"{rules.about} {tr('battle.draft')}" if rules.draft else rules.about


def draw_hint(surface: pygame.Surface, area: pygame.Rect, string: str) -> None:
    words = theme.text(string, 24, theme.PARCHMENT, theme.BODY, 420, False)
    box = words.get_rect().inflate(40, 30)
    box.midtop = area.centerx, area.bottom + 8
    surface.blit(theme.plate(box.size, theme.SLATE, theme.OBSIDIAN, theme.GOLD, 10, 245), box)
    surface.blit(words, words.get_rect(center=box.center))


def draw_place(surface: pygame.Surface, title: str, rule: str, bonus: str, center: int, top: int) -> None:
    """Где идёт бой и по каким правилам."""
    theme.draw_text(surface, title, (center, top), 32, theme.GOLD_BRIGHT, theme.TITLE, "center")
    top += 24
    for string, color in ((rule, theme.PARCHMENT), (bonus, theme.GOLD_BRIGHT)):
        if string:
            line = theme.text(string, 22, color, theme.BODY, 1020)
            surface.blit(theme.text(string, 22, theme.OBSIDIAN, theme.BODY, 1020), line.get_rect(midtop=(center + 1, top + 2)))
            surface.blit(line, line.get_rect(midtop=(center, top)))
            top += line.get_height() + 2


def draw_intents(surface: pygame.Surface, area: pygame.Rect, intents: Sequence[Intent], last: Sequence[Intent]) -> None:
    """Что враг задумал и что сделал в прошлый раз."""
    surface.blit(theme.plate(area.size, theme.SLATE, theme.OBSIDIAN, theme.GOLD_DARK, 10, 205), area)
    y = _section(surface, area, area.y + 30, tr("battle.intent"), theme.GOLD_BRIGHT, intents, tr("battle.intent_none"))
    _section(surface, area, y + 22, tr("battle.last_turn"), theme.ASH, last, tr("battle.last_none"))


def _section(surface, area: pygame.Rect, y: int, title: str, color: theme.Color, intents: Sequence[Intent], empty: str) -> int:
    theme.draw_text(surface, title, (area.x + 20, y), 26, color, theme.TITLE)
    y += 34
    if not intents:
        theme.draw_text(surface, empty, (area.x + 20, y), 22, theme.ASH_DARK)
        return y + 26
    for intent in intents:
        right = area.right - 20
        for text, tint in ((f"+{intent.block}" * bool(intent.block), _BLUE), (_damage(intent), _RED)):
            if text:
                right = theme.draw_text(surface, text, (right, y), 26, tint, theme.TITLE, "right").left - 10
        name, size = intent.card.name, 22
        while theme.text_width(name, size) > right - area.x - 24 and size > 15:
            size -= 1
        theme.draw_text(surface, name, (area.x + 20, y), size, theme.PARCHMENT)
        y += 30
    return y


def _damage(intent: Intent) -> str:
    if intent.missed and not intent.damage:
        return tr("battle.missed").lower()
    return f"−{intent.damage}" if intent.damage else ""
