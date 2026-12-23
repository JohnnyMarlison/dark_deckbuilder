"""Ведёт поход от экрана к экрану: бой, награда, снова бой и итог."""

from __future__ import annotations

import logging
import random
from collections.abc import Sequence

from core.cards.card import Card
from core.data_loader.game_data import GameData
from core.modes.arcade_run import LOST, MIGRATOR, REWARD, ROAD, SAVE_NAME, WON, ArcadeRun
from engine.app import Engine
from views.battle.battle_view import BattleView
from views.cards_view import CardsView
from views.rewards.reward_view import RewardView
from views.rewards.run_end_view import RunEndView

log = logging.getLogger(__name__)

_SCREENS = {ROAD: BattleView, REWARD: RewardView, WON: RunEndView, LOST: RunEndView}


def saved_run(engine: Engine, data: GameData) -> ArcadeRun | None:
    """Поход, который можно продолжить."""
    saved = engine.storage.load(SAVE_NAME, MIGRATOR)
    return ArcadeRun.from_dict(saved, data) if saved else None


class Campaign:
    """Экраны похода стоят на месте друг друга, поэтому выход из любого ведёт в меню."""

    def __init__(self, engine: Engine, data: GameData, run: ArcadeRun):
        self.engine, self.data, self.run = engine, data, run

    @classmethod
    def begin(cls, engine: Engine, data: GameData, hero: str) -> Campaign:
        trip = cls(engine, data, ArcadeRun.start(data, hero, random.getrandbits(32)))
        trip.save()
        return trip

    def show(self) -> None:
        """Ставит экран текущего шага вместо прошлого."""
        self.engine.replace_view(_SCREENS[self.run.step](self))

    def save(self) -> None:
        if self.run.over:
            self.engine.storage.delete(SAVE_NAME)
        elif not self.engine.storage.save(SAVE_NAME, self.run.to_dict(), MIGRATOR.version):
            log.warning("Поход не сохранён")

    def leave(self) -> None:
        self.engine.pop_view()

    def open_cards(self, title: str, cards: Sequence[Card]) -> None:
        self.engine.push_view(CardsView(self.engine, self.data.library, title, cards))

    def open_deck(self) -> None:
        self.open_cards("", [self.data.cards[card] for card in self.run.deck])
