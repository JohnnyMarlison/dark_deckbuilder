"""Учебные карты врагов. Настоящие появятся вместе с их ИИ на этапе 4."""

from __future__ import annotations

from core.cards.card import Card
from core.combat.battle import Battle
from core.entities.creature import CardCopy, Creature

_TARGET, _SELF = {"selector": "target"}, {"selector": "self"}


def _strike(amount: int, **fields) -> dict:
    return {"type": "deal_damage", "target": _TARGET, "amount": amount, "damage_type": "physical", **fields}


def _status(status: str, stacks: int) -> dict:
    return {"type": "apply_status", "target": _TARGET, "status": status, "stacks": stacks}


def _card(card_id: str, name: str, kind: str, cost: int, *actions: dict) -> Card:
    return Card(card_id, name, kind, cost, [], effects=[{"trigger": "on_play", "actions": list(actions)}])


_DECKS = {
    "goblin": (
        _card("sandbox_stab", "Удар исподтишка", "attack", 1, _strike(7)),
        _card("sandbox_venom", "Отравленный клинок", "attack", 2, _strike(6), _status("poison", 2)),
        _card("sandbox_duck", "Пригнуться", "defense", 1, {"type": "gain_block", "target": _SELF, "amount": 6}),
    ),
    "skeleton_warrior": (
        _card("sandbox_rust", "Ржавый меч", "attack", 1, _strike(8)),
        _card("sandbox_notch", "Зазубренный клинок", "attack", 2, _strike(7), _status("bleed", 2)),
        _card("sandbox_shield", "Круглый щит", "defense", 2, {"type": "gain_block", "target": _SELF, "amount": 10}),
    ),
}
IDS = tuple(_DECKS)


def deck_of(creature_id: str) -> list[CardCopy]:
    return [CardCopy(card) for card in _DECKS[creature_id] * 3]


def next_card(battle: Battle, enemy: Creature) -> CardCopy | None:
    """Случайная карта, на которую хватает стамины. None — пора заканчивать ход."""
    playable = [copy for copy in enemy.hand if not battle.why_not(enemy, copy)]
    return battle.rng.choice(playable) if playable else None
