"""Сцена боя: по одному забирает события из Battle.events и показывает их.

Расчёт боя мгновенный, а показ отстаёт, поэтому здоровье и статусы берутся не у самих существ,
а из снимка after, который лежит в каждом событии.
"""

from __future__ import annotations

from collections.abc import Callable

import pygame

from core.combat.battle import Battle
from core.combat.events import FROZEN, IMMUNE, MISSED, ORB, REACTION, SURVIVED, Event
from core.data_loader.game_data import GameData
from core.entities.creature import Creature, Snapshot
from core.locale import tr
from engine import theme
from visuals.battle.floaters import Effects
from visuals.battle.orbs import ORB_COLORS, draw_orbs
from visuals.battle.plate import draw_plate
from visuals.locations.scenery import Scenery
from visuals.sprites.puppet import Puppet

GROUND = 800
SCALE = 2.2  # пикселей экрана в единице скелета
_SIDES = (520, 1290)  # где стоит первый боец каждой стороны
_STEP = 230  # расстояние между союзниками
_ARM = 250  # на таком расстоянии от цели останавливается атакующий
_PLATE_Y = 282
_WOUNDED = 0.35

_RED: theme.Color = (238, 92, 72)
_BLUE: theme.Color = (150, 182, 226)
_GREEN: theme.Color = (128, 206, 122)
_AMBER: theme.Color = (244, 176, 78)


class BattleStage:
    def __init__(self, battle: Battle, data: GameData, animated: bool = True):
        self.battle, self.data = battle, data
        self.animated = animated
        self.on_event: Callable[[Event], None] = lambda event: None  # кто ещё хочет знать о показанных событиях
        self.scenery = Scenery(battle.location)
        self.effects = Effects()
        self.puppets: dict[Creature, Puppet] = {}
        self.spots: dict[Creature, tuple[int, int]] = {}
        self.shown: dict[Creature, Snapshot] = {}
        self.chips: list[tuple[pygame.Rect, str]] = []  # где нарисован каждый статус
        self._trail: dict[Creature, float] = {}
        for side, creatures in enumerate(battle.sides):
            for index, creature in enumerate(creatures):
                self.puppets[creature] = Puppet(creature.stats.id, data.skeletons[creature.stats.skeleton], SCALE, mirrored=side == 1)
                self.spots[creature] = _SIDES[side] + _STEP * index * (1 if side else -1), GROUND
                # События начала боя ещё не показаны, поэтому начинаем с исходного состояния.
                self.shown[creature] = battle.opening[creature]
                self._trail[creature] = self.shown[creature].hp
        self._views: dict[str, Callable[[Event], float]] = {
            "on_play": self._show_play,
            "on_damage_taken": self._show_damage,
            "on_death": self._show_death,
            "on_block_gained": self._show_block,
            "on_block_broken": self._show_block_broken,
            "on_heal": self._show_heal,
            "on_status_applied": self._show_status,
            "on_turn_start": lambda event: 0.3,
            "on_stance_swapped": lambda event: self._shout(event, tr(f"stance.{event.status}"), theme.GOLD_BRIGHT),
            "on_resonance": lambda event: self._shout(event, tr(f"resonance.{event.status}"), ORB_COLORS[event.status]),
            "on_phase_change": lambda event: self._shout(event, tr("battle.phase", phase=event.amount), _AMBER),
            SURVIVED: lambda event: self._shout(event, tr("battle.survived"), theme.GOLD_BRIGHT),
            ORB: self._show_orb,
            FROZEN: self._show_frozen,
            MISSED: self._show_missed,
            IMMUNE: self._show_immune,
            REACTION: self._show_reaction,
        }
        self._order = list(self.puppets)  # последний рисуется поверх остальных
        self._blow = 0.0  # какую долю здоровья снял последний удар
        self._pause = 0.0
        self._freeze = 0.0  # короткая остановка в момент удара
        self._swinging = False  # ждём, пока удар достигнет цели

    @property
    def busy(self) -> bool:
        """Есть непоказанные события."""
        return self._swinging or self._pause > 0 or len(self.battle.events) > 0

    # --- показ событий ---

    def update(self, dt: float) -> None:
        self.effects.update(dt)
        for creature, shown in self.shown.items():
            gap = self._trail[creature] - shown.hp
            self._trail[creature] = shown.hp if gap < 0.5 else self._trail[creature] - gap * min(1.0, dt * 3)
        if self.animated:
            self.scenery.update(dt)
            if self._freeze > 0:
                self._freeze -= dt
            else:
                for puppet in self.puppets.values():
                    puppet.update(dt)
        self._pause = max(0.0, self._pause - dt)
        while not self._swinging and self._pause <= 0:
            event = self.battle.events.pop()
            if event is None:
                break
            if event.after:
                self.shown[event.target] = event.after
                self.puppets[event.target].animator.wounded = event.after.hp < event.after.max_hp * _WOUNDED
            self._pause = self._show(event)
            self.on_event(event)

    def _show(self, event: Event) -> float:
        """Показывает событие и возвращает паузу после него в секундах. Незаметные события пропускает."""
        show = self._views.get(event.kind)
        return show(event) if show else 0.0

    def _show_play(self, event: Event) -> float:
        puppet, creature = self.puppets[event.source], event.source
        self.effects.say(event.card.name, self._over(creature), theme.GOLD_BRIGHT, 34)
        self._order.sort(key=lambda other: other is creature)
        if not self.animated:
            return 0.25
        self._swinging = True
        if event.card.type == "attack" and event.target and event.target is not creature:
            puppet.reach = max(0, abs(self.spots[event.target][0] - self.spots[creature][0]) - _ARM)
            puppet.attack(self._landed)
        else:
            puppet.cast(self._landed)
        return 0.0

    def _landed(self) -> None:
        self._swinging = False

    def _show_damage(self, event: Event) -> float:
        target, puppet = event.target, self.puppets[event.target]
        side = 1 if target in self.battle.sides[1] else -1
        chest = puppet.spot(self.spots[target], "chest")
        if event.is_attack:
            self.effects.slash(chest, side)
            self._freeze = 0.07
        if event.hp_lost:
            share = self._blow = event.hp_lost / event.after.max_hp
            puppet.hurt(share)
            self.effects.burst(chest, puppet.skin.blood, 8 + round(60 * min(0.5, share)), side)
            self.effects.say(f"−{event.hp_lost}", self._beside(target), _AMBER if event.critical else _RED, 72 if event.critical else 54)
        else:
            puppet.guard()
        if event.blocked:
            self.effects.burst(chest, _BLUE, 9, side)
            self.effects.say(tr("battle.blocked", amount=event.blocked), self._beside(target), _BLUE, 32)
        return 0.3

    def _show_death(self, event: Event) -> float:
        puppet = self.puppets[event.target]
        puppet.die(self._blow)
        if not self.animated:
            puppet.settle()
        return 0.9

    def _show_block(self, event: Event) -> float:
        self.puppets[event.target].flash(_BLUE)
        self.effects.say(tr("battle.block", amount=event.amount), self._beside(event.target), _BLUE, 40)
        return 0.22

    def _show_block_broken(self, event: Event) -> float:
        self.effects.burst(self.puppets[event.target].spot(self.spots[event.target], "chest"), _BLUE, 22)
        self.effects.say(tr("battle.block_broken"), self._beside(event.target), _BLUE, 34)
        return 0.2

    def _show_heal(self, event: Event) -> float:
        self.puppets[event.target].flash(_GREEN)
        self.effects.say(f"+{event.amount}", self._beside(event.target), _GREEN, 48)
        return 0.25

    def _show_status(self, event: Event) -> float:
        rules = self.data.statuses[event.status]
        color = _RED if rules.negative else _GREEN
        self.puppets[event.target].flash(color)
        self.effects.say(rules.name if rules.instant else f"{rules.name} +{event.amount}", self._beside(event.target), color, 34)
        return 0.25

    def _show_missed(self, event: Event) -> float:
        self.effects.say(tr("battle.missed"), self._beside(event.target), theme.PARCHMENT, 42)
        return 0.4

    def _show_immune(self, event: Event) -> float:
        self.effects.say(tr("battle.immune"), self._beside(event.target), theme.PARCHMENT, 36)
        return 0.3

    def _show_reaction(self, event: Event) -> float:
        if not event.target:
            return 0.0
        self.effects.burst(self.puppets[event.target].spot(self.spots[event.target], "chest"), _AMBER, 26)
        self.effects.say(self.data.reactions[event.status].name, self._over(event.target), _AMBER, 46)
        return 0.45

    def _shout(self, event: Event, words: str, color: theme.Color) -> float:
        """Важная перемена: вспышка и крупная надпись над бойцом."""
        self.puppets[event.target].flash(color)
        self.effects.burst(self.puppets[event.target].spot(self.spots[event.target], "chest"), color, 24)
        self.effects.say(words, self._over(event.target), color, 42)
        return 0.45

    def _show_frozen(self, event: Event) -> float:
        self.puppets[event.target].flash(ORB_COLORS["frost"])
        self.effects.say(tr("battle.frozen", card=event.card.name), self._over(event.target), ORB_COLORS["frost"], 34)
        return 0.4

    def _show_orb(self, event: Event) -> float:
        self.effects.burst(self.puppets[event.target].spot(self.spots[event.target], "chest"), ORB_COLORS[event.status], 10)
        return 0.12

    # --- рисование ---

    def _over(self, creature: Creature) -> tuple[int, int]:
        return self.spots[creature][0], _PLATE_Y - 74

    def _beside(self, creature: Creature) -> tuple[int, int]:
        """Числа летят сбоку, чтобы не закрывать табличку."""
        side = 1 if creature in self.battle.sides[1] else -1
        return self.spots[creature][0] + side * 96, GROUND - 330

    def draw(self, surface: pygame.Surface) -> None:
        self.scenery.draw(surface)
        for creature, (x, y) in self.spots.items():
            if creature.stats.orb_slots and self.shown[creature].hp:
                draw_orbs(surface, (x - 150, y - 250), self.shown[creature].orbs, creature.stats.orb_slots)
        for creature in self._order:
            self.puppets[creature].draw(surface, self.spots[creature])
        self.scenery.draw_front(surface)
        self.effects.draw(surface)
        self.chips = []
        for creature, (x, _) in self.spots.items():
            if self.shown[creature].hp:
                self.chips += draw_plate(
                    surface, (x, _PLATE_Y), creature.name, self.shown[creature], self._trail[creature], self.data.statuses
                )
