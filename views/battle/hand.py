"""Карты в руке: веером у нижнего края, под указателем поднимаются целиком."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache
from typing import NamedTuple

import pygame

from core.cards.describe import describe
from core.combat.battle import Battle
from core.entities.creature import CardCopy, Creature
from engine.anchors import SCREEN_RECT
from engine.input_manager import InputEvent, InputKind
from engine.ui_widgets import Widget
from visuals.cards.card_face import CARD_SIZE, draw_card, ice

PEEK = 232  # видимая часть карты в руке, пока на неё не навели указатель
_SPREAD = 1400  # на такую ширину раскладывается рука


class Look(NamedTuple):
    """Как карта выглядит прямо сейчас: цена зависит от статусов и скидок."""

    cost: int
    text: str
    playable: bool
    frozen: bool = False


@lru_cache(maxsize=128)
def card_image(name: str, kind: str, cost: int, text: str) -> pygame.Surface:
    image = pygame.Surface(CARD_SIZE, pygame.SRCALPHA)
    draw_card(image, (0, 0), name, kind, cost, text)
    return image


class HandCard(Widget):
    focusable = True

    def __init__(self, copy: CardCopy, look: Callable[[CardCopy], Look], on_play: Callable[[CardCopy], None]):
        super().__init__((0, SCREEN_RECT.bottom - PEEK, *CARD_SIZE))
        self.copy, self._look, self._on_play = copy, look, on_play
        self.width = CARD_SIZE[0]  # сколько не закрыто следующей картой
        self.key = f"card{id(copy)}"
        self._lift = 0.0

    def hit(self, event: InputEvent) -> bool:
        """До самого низа экрана: поднявшись, карта не должна уходить из-под указателя."""
        return 0 <= event.pos[0] - self.rect.x < self.width and event.pos[1] >= self.rect.y

    @property
    def raised(self) -> bool:
        return self.hovered or self.focused

    def handle(self, event: InputEvent) -> bool:
        if event.kind is InputKind.MOVE:
            self.hovered = self.hit(event)
        elif event.kind is InputKind.DOWN and self.hit(event):
            self.pressed = True
            return True
        elif event.kind is InputKind.UP:
            clicked, self.pressed = self.pressed and self.hit(event), False
            if clicked:
                self.activate()
                return True
        elif event.kind is InputKind.CANCEL:
            self.hovered = self.pressed = False
        return False

    def activate(self) -> None:
        self.play_sound("ui_click")
        self._on_play(self.copy)

    def update(self, dt: float) -> None:
        goal = 1.0 if self.raised else 0.0
        self._lift += (goal - self._lift) * min(1.0, dt * 16) if self.animations else goal - self._lift
        self.rect.y = round(SCREEN_RECT.bottom - PEEK - (CARD_SIZE[1] - PEEK + 14) * self._lift)

    def draw(self, surface: pygame.Surface, origin=(0, 0)) -> None:
        if not self.raised:  # поднятую карту экран рисует последней, поверх соседних
            self.draw_face(surface)

    def draw_face(self, surface: pygame.Surface) -> None:
        card, look = self.copy.card, self._look(self.copy)
        image = card_image(card.name, card.type, look.cost, look.text)
        image.set_alpha(255 if look.playable or look.frozen else 120)
        surface.blit(image, self.rect)
        if look.frozen:
            surface.blit(ice(), self.rect)


def look_of(battle: Battle, hero: Creature, library, copy: CardCopy) -> Look:
    return Look(battle.cost_of(hero, copy), describe(copy.card, library), not battle.why_not(hero, copy), bool(copy.frozen))


def deal(shown: Iterable[Widget], hand: Sequence[CardCopy], center: int, make: Callable[[CardCopy], HandCard]) -> list[HandCard]:
    """Раскладывает руку. Уже лежащие карты остаются на месте, только сдвигаются."""
    old = {widget.copy: widget for widget in shown if isinstance(widget, HandCard)}
    step = min(CARD_SIZE[0] + 12, (_SPREAD - CARD_SIZE[0]) // max(1, len(hand) - 1))
    left = center - (step * (len(hand) - 1) + CARD_SIZE[0]) // 2
    cards = []
    for index, copy in enumerate(hand):
        widget = old.get(copy) or make(copy)
        widget.rect.x = left + index * step
        widget.width = CARD_SIZE[0] if copy is hand[-1] else step
        cards.append(widget)
    return cards


def draw_raised(surface: pygame.Surface, widgets: Iterable[Widget]) -> None:
    for widget in widgets:
        if isinstance(widget, HandCard) and widget.raised:
            widget.draw_face(surface)
