"""Награда между боями: одна карта из трёх или привал."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pygame

from core.cards.describe import describe
from core.locale import tr
from engine import theme
from engine.anchors import SCREEN_RECT
from engine.ui_widgets import Button
from views.base_view import View
from views.battle.hand import card_image
from visuals.cards.card_face import CARD_SIZE
from visuals.locations.scenery import Scenery
from visuals.ui.road import draw_road, road_width

if TYPE_CHECKING:
    from views.campaign import Campaign

_TOP = 330
_GAP = 70


class CardOffer(Button):
    """Карта, которую можно взять. Под указателем приподнимается."""

    def __init__(self, pos: tuple[int, int], image: pygame.Surface, on_click):
        super().__init__((*pos, *CARD_SIZE), "", on_click)
        self.image = image

    def draw(self, surface, origin=(0, 0)):
        rect = self.rect.move(origin)
        if self.hovered or self.focused:
            rect = rect.move(0, -14)
            surface.blit(theme.plate(rect.inflate(16, 16).size, theme.GOLD, theme.GOLD_DARK, theme.GOLD_BRIGHT, 20), rect.inflate(16, 16))
        self.image.set_alpha(255)
        surface.blit(self.image, rect)


class RewardView(View):
    def __init__(self, trip: Campaign):
        super().__init__(trip.engine)
        self.trip = trip
        run, data = trip.run, trip.data
        self.level, self.next = run.current, run.road[run.level + 1]
        self.scenery = Scenery(data.locations[self.next.location])
        cards = [data.cards[card] for card in run.offer]
        left = SCREEN_RECT.centerx - (len(cards) * (CARD_SIZE[0] + _GAP) - _GAP) // 2
        self.ui.widgets = [
            CardOffer(
                (left + index * (CARD_SIZE[0] + _GAP), _TOP),
                card_image(card.name, card.type, card.cost, describe(card, data.library)),
                partial(self._take, card.id),
            )
            for index, card in enumerate(cards)
        ]
        rest = run.rest_amount(data)
        label = tr("reward.rest", amount=rest) if rest else tr("reward.skip")
        self.ui.widgets += [
            Button((SCREEN_RECT.centerx - 430, 800, 420, 78), label, self._rest),
            Button((SCREEN_RECT.centerx + 10, 800, 420, 78), tr("reward.deck", count=len(run.deck)), trip.open_deck),
        ]

    def _take(self, card: str) -> None:
        self.trip.run.take(card)
        self._go_on()

    def _rest(self) -> None:
        self.trip.run.rest(self.trip.data)
        self._go_on()

    def _go_on(self) -> None:
        self.trip.save()
        self.trip.show()

    def on_back(self) -> None:
        self.ask(
            tr("battle.pause"), tr("reward.leave_note"), [(tr("battle.leave"), self.trip.leave, False), (tr("reward.stay"), None, True)]
        )

    def update(self, dt: float) -> None:
        super().update(dt)
        if self.engine.settings.animations:
            self.scenery.update(dt)

    def draw_scene(self, surface: pygame.Surface) -> None:
        run, data, middle = self.trip.run, self.trip.data, SCREEN_RECT.centerx
        self.scenery.draw(surface)
        self.scenery.draw_front(surface)
        surface.blit(_shade(), (0, 0))
        draw_road(surface, run.road, run.level + 1, (middle - road_width(run.road) // 2, 60))
        title = "reward.boss_title" if self.level.boss else "reward.title"
        theme.draw_text(surface, tr(title), (middle, 142), 72, theme.GOLD_BRIGHT, theme.TITLE, "center")
        facts = [tr("reward.gold", gold=run.earned, total=run.gold), tr("reward.hp", hp=run.hp, max_hp=run.max_hp)]
        if run.healed:
            facts.append(tr("reward.healed", amount=run.healed))
        theme.draw_text(surface, "   ·   ".join(facts), (middle, 212), 30, theme.PARCHMENT, align="center")
        theme.draw_text(surface, tr("reward.choose"), (middle, 276), 30, theme.ASH, align="center")
        enemy, place = data.creatures[self.next.enemy].name, data.locations[self.next.location]
        key = "reward.next_boss" if self.next.boss else "reward.next"
        theme.draw_text(surface, tr(key, enemy=enemy, place=place.name), (middle, 942), 34, theme.GOLD_BRIGHT, theme.TITLE, "center")
        for index, line in enumerate((place.rule, place.bonus)):
            theme.draw_text(surface, line, (middle, 984 + index * 32), 24, theme.PARCHMENT, align="center")


def _shade() -> pygame.Surface:
    """Затемняет фон, чтобы карты и текст читались."""
    return theme.plate(SCREEN_RECT.size, theme.OBSIDIAN, theme.OBSIDIAN, theme.OBSIDIAN, 0, 170)
