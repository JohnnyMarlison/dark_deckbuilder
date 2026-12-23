"""Просмотр карт: колода, сброс или набор героя."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

import pygame

from core.cards.card import Card
from core.cards.describe import describe
from core.data_loader.card_library import CardLibrary
from core.locale import tr
from engine import theme
from engine.anchors import SCREEN_RECT
from engine.app import Engine
from engine.ui_widgets import Button, ScrollPanel, Widget
from views.base_view import View
from views.battle.hand import card_image
from visuals.cards.card_face import CARD_SIZE

_COLUMNS = 6
_GAP = 18


class _Face(Widget):
    """Карта, на которую только смотрят."""

    def __init__(self, pos: tuple[int, int], card: Card, text: str, count: int):
        super().__init__((*pos, *CARD_SIZE))
        self.card, self.text, self.count = card, text, count

    def draw(self, surface, origin=(0, 0)):
        rect = self.rect.move(origin)
        image = card_image(self.card.name, self.card.type, self.card.cost, self.text)
        image.set_alpha(255)
        surface.blit(image, rect)
        if self.count > 1:
            mark = rect.right - 34, rect.bottom - 30
            theme.draw_centered(surface, theme.rhombus(56, theme.SLATE, theme.GOLD), mark)
            theme.draw_text(surface, f"×{self.count}", mark, 24, theme.GOLD_BRIGHT, theme.TITLE, "center")


class CardsView(View):
    def __init__(self, engine: Engine, library: CardLibrary, title: str, cards: Sequence[Card]):
        super().__init__(engine)
        self.title = title or tr("cards.deck")
        self.total = len(cards)
        counts = Counter(card.id for card in cards)
        # По цене и имени: порядок в стопке игроку знать не положено.
        kinds = sorted({card.id: card for card in cards}.values(), key=lambda card: (card.cost, card.name))
        step_x, step_y = CARD_SIZE[0] + _GAP, CARD_SIZE[1] + _GAP
        width = _COLUMNS * step_x - _GAP
        faces = [
            _Face((index % _COLUMNS * step_x, index // _COLUMNS * step_y), card, describe(card, library), counts[card.id])
            for index, card in enumerate(kinds)
        ]
        panel = pygame.Rect(0, 134, width + 60, 834)
        panel.centerx = SCREEN_RECT.centerx
        rows = -(-len(kinds) // _COLUMNS)
        self.ui.widgets = [
            ScrollPanel(panel, faces, max(0, rows * step_y - _GAP)),
            Button((SCREEN_RECT.centerx - 150, 984, 300, 68), tr("cards.back"), self.on_back, primary=True),
        ]

    def draw_scene(self, surface: pygame.Surface) -> None:
        surface.blit(theme.vertical_gradient(SCREEN_RECT.size, theme.SLATE_LIGHT, theme.OBSIDIAN), (0, 0))
        text = tr("cards.title", title=self.title, count=self.total)
        theme.draw_text(surface, text, (SCREEN_RECT.centerx, 80), 56, theme.GOLD_BRIGHT, theme.TITLE, "center")
        if not self.total:
            theme.draw_text(surface, tr("cards.empty"), SCREEN_RECT.center, 34, theme.ASH, align="center")
