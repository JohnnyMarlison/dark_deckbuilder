"""Выбор героя перед походом."""

from __future__ import annotations

from functools import lru_cache, partial

import pygame

from core.data_loader.game_data import GameData
from core.locale import listed, tr
from core.modes.arcade_run import starting_deck
from engine import theme
from engine.anchors import SCREEN_RECT
from engine.app import Engine
from engine.ui_widgets import Button
from views.base_view import View
from views.campaign import Campaign
from views.cards_view import CardsView
from visuals.atmosphere import glow
from visuals.sprites.puppet import Puppet

_TOP, _HEIGHT, _GAP = 132, 500, 24
_PANEL = pygame.Rect(72, 660, 1776, 384)


class HeroTile(Button):
    """Герой под лучом света. Луч горит у выбранного."""

    def __init__(self, rect, name: str, style: str, puppet: Puppet, on_click):
        super().__init__(rect, name, on_click)
        self.style, self.puppet = style, puppet
        self.chosen = False

    def update(self, dt: float) -> None:
        if self.chosen and self.animations:
            self.puppet.update(dt)

    def draw(self, surface, origin=(0, 0)):
        rect = self.rect.move(origin)
        lit = self.hovered or self.focused
        border = theme.GOLD_BRIGHT if self.chosen else theme.GOLD if lit else theme.GOLD_DARK
        surface.blit(theme.plate(rect.size, theme.SLATE_LIGHT if self.chosen else theme.SLATE, theme.OBSIDIAN, border, 16), rect)
        ground = rect.centerx - 6, rect.bottom - 96
        if self.chosen or lit:
            beam = _beam((rect.width - 60, rect.height - 100))
            beam.set_alpha(255 if self.chosen else 110)
            surface.blit(beam, beam.get_rect(midbottom=(rect.centerx, ground[1] + 24)))
        self.puppet.draw(surface, ground)
        ink = theme.GOLD_BRIGHT if self.chosen or lit else theme.PARCHMENT
        theme.draw_text(surface, self.label, (rect.centerx, rect.bottom - 54), 38, ink, theme.TITLE, "center")
        theme.draw_text(surface, self.style, (rect.centerx, rect.bottom - 22), 21, theme.ASH, align="center")
        self._draw_focus(surface, rect)


@lru_cache(maxsize=2)
def _beam(size: tuple[int, int]) -> pygame.Surface:
    """Луч сверху и пятно света на полу."""
    image = theme.vertical_gradient(size, (*theme.GOLD_BRIGHT, 10), (*theme.GOLD_BRIGHT, 96))
    mask = pygame.Surface(size, pygame.SRCALPHA)
    width, height = size
    for step in range(12):  # края луча мягкие
        inset = step * 5
        shape = [(width * 0.34 + inset, 0), (width * 0.66 - inset, 0), (width - inset, height), (inset, height)]
        pygame.draw.polygon(mask, (255, 255, 255, 20 * (step + 1)), shape)
    image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    spot = pygame.transform.scale(glow(100, theme.GOLD_BRIGHT), (width, 90))
    spot.set_alpha(120)
    image.blit(spot, (0, height - 68))
    return image


class HeroSelectView(View):
    def __init__(self, engine: Engine, data: GameData):
        super().__init__(engine)
        self.data = data
        self.heroes = data.campaign["heroes"]
        width = (_PANEL.width - _GAP * (len(self.heroes) - 1)) // len(self.heroes)
        self.tiles = {}
        for index, hero in enumerate(self.heroes):
            stats = data.creatures[hero]
            rect = _PANEL.x + index * (width + _GAP), _TOP, width, _HEIGHT
            puppet = Puppet(hero, data.skeletons[stats.skeleton], 1.84)
            self.tiles[hero] = HeroTile(rect, stats.name, tr(f"hero.{hero}.style"), puppet, partial(self._choose, hero))
        side = _PANEL.right - 372
        self.ui.widgets = [
            *self.tiles.values(),
            Button((side, _PANEL.y + 42, 330, 84), tr("hero_select.start"), self._start, primary=True),
            Button((side, _PANEL.y + 146, 330, 68), tr("hero_select.cards"), self._show_cards),
            Button((side, _PANEL.y + 234, 330, 68), tr("hero_select.back"), self.on_back),
        ]
        self._choose(self.heroes[0])

    def _choose(self, hero: str) -> None:
        self.hero = hero
        for key, tile in self.tiles.items():
            tile.chosen = key == hero

    def _start(self) -> None:
        Campaign.begin(self.engine, self.data, self.hero).show()

    def _show_cards(self) -> None:
        name = self.data.creatures[self.hero].name
        self.engine.push_view(CardsView(self.engine, self.data.library, name, starting_deck(self.data, self.hero)))

    def draw_scene(self, surface: pygame.Surface) -> None:
        surface.blit(_background(), (0, 0))
        theme.draw_text(surface, tr("hero_select.title"), (SCREEN_RECT.centerx, 72), 64, theme.GOLD_BRIGHT, theme.TITLE, "center")
        surface.blit(theme.plate(_PANEL.size, theme.SLATE, theme.OBSIDIAN, theme.GOLD_DARK, 16), _PANEL)
        stats, x, y = self.data.creatures[self.hero], _PANEL.x + 40, _PANEL.y + 52
        name = theme.draw_text(surface, stats.name, (x, y), 48, theme.GOLD_BRIGHT, theme.TITLE)
        facts = tr("hero_select.stats", hp=stats.max_hp, block=stats.block, stamina=stats.stamina, gold=stats.gold)
        theme.draw_text(surface, facts, (name.right + 32, y + 4), 28, theme.PARCHMENT)
        theme.draw_text(surface, tr(f"hero.{self.hero}.about"), (x, y + 52), 28, theme.ASH)
        y += 92
        for line in listed(f"hero.{self.hero}.innate"):
            theme.draw_centered(surface, theme.rhombus(14, theme.GOLD_BRIGHT), (x + 8, y + 16))
            image = theme.text(line, 26, theme.PARCHMENT, theme.BODY, 1270, False)
            surface.blit(image, (x + 28, y))
            y += image.get_height() + 10


@lru_cache(maxsize=1)
def _background() -> pygame.Surface:
    return theme.vertical_gradient(SCREEN_RECT.size, theme.OBSIDIAN, theme.SLATE_LIGHT)
