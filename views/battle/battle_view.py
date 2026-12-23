"""Экран боя: герой против врага на уровне похода."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pygame

from core.combat.events import MISSED, Event
from core.entities.ai_patterns import Intent, foresee, next_card
from core.entities.creature import CardCopy
from core.locale import tr
from engine import theme
from engine.input_manager import InputEvent, InputKind
from engine.ui_widgets import Button
from views.base_view import View
from views.battle import hud
from views.battle.hand import HandCard, deal, draw_raised, look_of
from visuals.battle.stage import BattleStage
from visuals.ui.road import draw_road

if TYPE_CHECKING:
    from views.campaign import Campaign

_CENTER = 905  # середина поля между бойцами
_HAND_X = 890
_INTENTS = pygame.Rect(1544, 96, 340, 400)


class BattleView(View):
    def __init__(self, trip: Campaign):
        super().__init__(trip.engine)
        self.trip, self.data = trip, trip.data
        self.battle = trip.run.battle(self.data)
        self.hero, self.enemy = self.battle.sides[0][0], self.battle.sides[1][0]
        self.stage = BattleStage(self.battle, self.data, self.engine.settings.animations)
        self.stage.on_event = self._watch
        self.intents: list[Intent] = []
        self.last_turn: list[Intent] = []  # что враг сыграл в свой прошлый ход
        self._level = trip.run.current
        self._level_number = trip.run.level
        self._message, self._message_left = "", 0.0
        self._pointer = (0, 0)
        self._recorded = False
        self.end_button = Button((1620, 980, 260, 68), tr("battle.end_turn"), self.end_turn, primary=True)
        self.draw_button = Button((1620, 912, 126, 52), "", partial(self._open_pile, "draw"), size=24)
        self.discard_button = Button((1754, 912, 126, 52), "", partial(self._open_pile, "discard"), size=24)
        self.next_button = Button((_CENTER - 170, 520, 340, 78), tr("battle.next"), trip.show, primary=True)
        self._tools = [Button((36, 28, 150, 52), tr("battle.pause"), self.on_back, size=26), self.draw_button, self.discard_button]
        self._refresh()

    # --- ход игрока ---

    def _refresh(self) -> None:
        """Рука, кнопки и намерения после любого действия."""
        if self.battle.finished:
            self._record()
            self.ui.widgets = [*self._tools]
            return
        cards = deal(self.ui.widgets, self.hero.hand, _HAND_X, self._new_card)
        self.ui.widgets = [*self._tools, self.end_button, *cards]
        self.draw_button.label = tr("battle.draw_pile", count=len(self.hero.draw_pile))
        self.discard_button.label = tr("battle.discard_pile", count=len(self.hero.discard_pile))
        if self.battle.active_side == 0:
            self.intents = foresee(self.battle)

    def _new_card(self, copy: CardCopy) -> HandCard:
        return HandCard(copy, partial(look_of, self.battle, self.hero, self.data.library), self.play)

    def play(self, copy: CardCopy) -> None:
        if self.stage.busy:
            return
        reason = self.battle.why_not(self.hero, copy)
        if reason:
            self._message, self._message_left = tr(f"battle.why.{reason}"), 2.0
            return
        self.battle.play(self.hero, copy, self.enemy)
        self._refresh()

    def end_turn(self) -> None:
        if not self.stage.busy and self.battle.is_active(self.hero):
            self.battle.end_turn()
            self.last_turn = []
            self._refresh()

    def _enemy_acts(self) -> None:
        copy = next_card(self.battle, self.enemy)
        if copy:
            self.battle.play(self.enemy, copy, self.hero)
        else:
            self.battle.end_turn()
        self._refresh()

    def _record(self) -> None:
        """Исход записывается сразу: закрыв игру во время анимации, бой не переиграть."""
        if not self._recorded:
            self._recorded = True
            self.trip.run.finish(self.data, self.battle)
            self.trip.save()

    # --- окна ---

    def _open_pile(self, pile: str) -> None:
        cards = [copy.card for copy in (self.hero.draw_pile if pile == "draw" else self.hero.discard_pile)]
        self.trip.open_cards(tr(f"battle.{pile}_title"), cards)

    def on_back(self) -> None:
        if self._recorded:
            return
        buttons = [(tr("battle.leave"), self.trip.leave, False), (tr("battle.stay"), None, True)]
        self.ask(tr("battle.pause"), tr("battle.leave_note"), buttons)

    # --- кадр ---

    def _watch(self, event: Event) -> None:
        """Складывает показанные действия врага в «Прошлый ход»."""
        if event.kind == "on_play" and event.source is self.enemy:
            self.last_turn.append(Intent(event.card))
        if not self.last_turn:
            return
        latest = self.last_turn[-1]
        if event.kind == "on_damage_taken" and event.is_attack and event.source is self.enemy:
            latest.damage += event.amount
        elif event.kind == "on_block_gained" and event.target is self.enemy and event.cause == f"card.{latest.card.id}":
            latest.block += event.amount
        elif event.kind == MISSED and event.source is self.enemy:
            latest.missed = True

    def handle(self, event: InputEvent) -> None:
        if event.kind in (InputKind.MOVE, InputKind.DOWN):
            self._pointer = event.pos
        super().handle(event)

    def update(self, dt: float) -> None:
        super().update(dt)
        self.stage.animated = self.engine.settings.animations
        self.stage.update(dt)
        self._message_left = max(0.0, self._message_left - dt)
        self.end_button.enabled = self.battle.is_active(self.hero) and not self.stage.busy
        if self.stage.busy or self.modal:
            return
        if self.battle.finished:
            if self.next_button not in self.ui.widgets:
                self.ui.widgets = [self.next_button]
        elif self.battle.active_side == 1:
            self._enemy_acts()

    def draw_scene(self, surface: pygame.Surface) -> None:
        self.stage.draw(surface)
        location, run = self.data.locations[self._level.location], self.trip.run
        title = tr("battle.place", chapter=self._level.chapter, number=self._level_number + 1, total=len(run.road), place=location.name)
        hud.draw_place(surface, title, location.rule, location.bonus, _CENTER, 40)
        draw_road(surface, run.road, self._level_number, (110, 118))
        theme.draw_text(surface, tr("battle.gold", gold=run.gold), (206, 54), 26, theme.GOLD_BRIGHT)
        if self.battle.finished:
            if not self.stage.busy:
                title = tr({0: "battle.victory", 1: "battle.defeat"}.get(self.battle.winner, "battle.draw"))
                theme.draw_text(surface, title, (_CENTER, 420), 92, theme.GOLD_BRIGHT, theme.TITLE, "center")
            return
        hud.draw_intents(surface, _INTENTS, self.intents, self.last_turn)
        hud.draw_stamina(surface, self.hero)
        if self._message_left:
            theme.draw_text(surface, self._message, (_CENTER, 640), 34, theme.EMBER, align="center")

    def draw(self, surface: pygame.Surface) -> None:
        super().draw(surface)
        if self.modal:
            return
        draw_raised(surface, self.ui.widgets)
        for area, key in self.stage.chips:
            if area.collidepoint(self._pointer):
                hud.draw_hint(surface, area, hud.about(key, self.data))
