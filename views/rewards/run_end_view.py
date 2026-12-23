"""Итог похода: победа над последним боссом или гибель героя."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from core.locale import tr
from core.modes.arcade_run import WON
from engine import theme
from engine.anchors import SCREEN_RECT
from engine.ui_widgets import Button
from views.base_view import View
from visuals.locations.scenery import Scenery
from visuals.sprites.puppet import Puppet
from visuals.ui.road import draw_road, road_width

if TYPE_CHECKING:
    from views.campaign import Campaign

_HERO = (560, 830)


class RunEndView(View):
    def __init__(self, trip: Campaign):
        super().__init__(trip.engine)
        self.trip = trip
        run, data = trip.run, trip.data
        self.won = run.step == WON
        stats = data.creatures[run.hero]
        self.scenery = Scenery(data.locations[run.current.location])
        self.puppet = Puppet(stats.id, data.skeletons[stats.skeleton], 2.6)
        if not self.won:
            self.puppet.die()
            self.puppet.settle()
        beaten = len(run.road) if self.won else run.level
        self.facts = [
            tr("run_end.beaten", count=beaten, total=len(run.road)),
            tr("run_end.rounds", count=run.rounds),
            tr("run_end.gold", count=run.gold),
            tr("run_end.deck", count=len(run.deck)),
        ]
        if not self.won:
            self.facts.insert(0, tr("run_end.killer", enemy=data.creatures[run.current.enemy].name))
        self.ui.widgets = [
            Button((1000, 780, 340, 78), tr("run_end.again"), self._again, primary=True),
            Button((1372, 780, 340, 78), tr("run_end.deck_button"), trip.open_deck),
            Button((1000, 876, 712, 78), tr("run_end.menu"), trip.leave),
        ]

    def _again(self) -> None:
        """Тот же герой, новая дорога."""
        trip = type(self.trip).begin(self.engine, self.trip.data, self.trip.run.hero)
        trip.show()

    def on_back(self) -> None:
        self.trip.leave()

    def update(self, dt: float) -> None:
        super().update(dt)
        if self.engine.settings.animations:
            self.scenery.update(dt)
            self.puppet.update(dt)

    def draw_scene(self, surface: pygame.Surface) -> None:
        run = self.trip.run
        self.scenery.draw(surface)
        self.puppet.draw(surface, _HERO)
        self.scenery.draw_front(surface)
        panel = pygame.Rect(940, 210, 832, 780)
        surface.blit(theme.plate(panel.size, theme.SLATE, theme.OBSIDIAN, theme.GOLD, 20, 225), panel)
        title = tr("run_end.won" if self.won else "run_end.lost")
        theme.draw_text(surface, title, (panel.centerx, 300), 72, theme.GOLD_BRIGHT if self.won else theme.EMBER, theme.TITLE, "center")
        draw_road(surface, run.road, len(run.road) if self.won else run.level, (panel.centerx - road_width(run.road) // 2, 390))
        for index, line in enumerate(self.facts):
            theme.draw_text(surface, line, (panel.centerx, 470 + index * 54), 34, theme.PARCHMENT, align="center")
        theme.draw_text(
            surface, self.trip.data.creatures[run.hero].name, (SCREEN_RECT.x + _HERO[0], 900), 40, theme.GOLD_BRIGHT, theme.TITLE, "center"
        )
