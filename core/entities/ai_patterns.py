"""ИИ врагов: какую карту сыграть и что враг задумал на следующий ход.

Поведение описывает data/enemies/**/<id>_cards.json. Есть два вида:
chaotic  — берёт карты в том порядке, в каком они пришли в руку;
rotation — идёт по своему списку loop, у босса он может меняться с фазой. reactive перебивает список,
           когда выполнено условие.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from core.cards.card import Card
from core.combat.battle import Battle
from core.combat.context import Context
from core.combat.events import MISSED, Event
from core.effects.checks import Names, check_condition
from core.entities.creature import CardCopy, Creature

KINDS = ("chaotic", "rotation")
_COPIES = 2  # сколько раз карта лежит в колоде врага, если не сказано иное
_MAX_CARDS = 40  # предохранитель от карт, которые бесконечно возвращают стамину


@dataclass(frozen=True)
class Pattern:
    """Колода врага и порядок, в котором он её играет."""

    kind: str = "chaotic"
    loop: tuple[str, ...] = ()
    phases: dict[int, tuple[str, ...]] = field(default_factory=dict)  # свой список для фазы босса
    reactive: tuple[tuple[dict, str], ...] = ()  # условие и карта, которую оно выдвигает вперёд
    copies: dict[str, int] = field(default_factory=dict)

    def deck(self, cards: Sequence[Card]) -> list[CardCopy]:
        return [CardCopy(card) for card in cards for _ in range(self.copies.get(card.id, _COPIES))]


def pattern_from(data: dict) -> Pattern:
    ai = data.get("ai", {})
    return Pattern(
        ai.get("type", "chaotic"),
        tuple(ai.get("loop", ())),
        {int(phase): tuple(loop) for phase, loop in ai.get("phases", {}).items()},
        tuple((rule["if"], rule["weight_bonus"]) for rule in ai.get("reactive", ())),
        dict(data.get("copies", {})),
    )


def check_pattern(data: Any, own: set[str], names: Names) -> list[str]:
    """own — id карт этого врага: чужую карту он сыграть не может."""
    if not isinstance(data, dict) or not isinstance(data.get("ai", {}), dict) or not isinstance(data.get("copies", {}), dict):
        return ["ожидался объект с полями copies и ai"]
    ai = data.get("ai", {})
    problems = [f"неизвестное поле «{key}»" for key in {*data} - {"copies", "ai"} | {*ai} - {"type", "loop", "phases", "reactive"}]
    if ai.get("type", "chaotic") not in KINDS:
        problems.append(f"ai.type: {' или '.join(KINDS)}")
    phases, reactive = ai.get("phases", {}), ai.get("reactive", [])
    if not isinstance(phases, dict) or not all(key.isdecimal() for key in phases):
        return [*problems, "ai.phases: номер фазы и список карт"]
    loops = [ai.get("loop", []), *phases.values()]
    if not all(isinstance(loop, list) for loop in loops) or (ai.get("type") == "rotation" and not loops[0]):
        return [*problems, "ai.loop: нужен список карт"]
    if not isinstance(reactive, list) or not all(isinstance(rule, dict) and set(rule) == {"if", "weight_bonus"} for rule in reactive):
        return [*problems, "ai.reactive: нужны if и weight_bonus"]
    for rule in reactive:
        problems += [f"ai.reactive: {problem}" for problem in check_condition(rule["if"], names)]
    used = {*data.get("copies", {}), *(card for loop in loops for card in loop), *(rule["weight_bonus"] for rule in reactive)}
    problems += [f"нет такой карты у этого врага: «{card}»" for card in sorted(used - own)]
    problems += [f"copies: у «{card}» число от 0" for card, count in data.get("copies", {}).items() if type(count) is not int or count < 0]
    return problems


def next_card(battle: Battle, enemy: Creature) -> CardCopy | None:
    """Что враг сыграет сейчас. None — пора заканчивать ход."""
    playable = [held for held in enemy.hand if not battle.why_not(enemy, held)]
    if not playable:
        return None
    pattern = battle.data.patterns.get(enemy.stats.id, Pattern())
    victim = next((other for other in battle.enemies_of(enemy) if not other.dead), None)
    ctx = Context(battle, enemy, Event("ai", enemy, victim))
    for condition, card_id in pattern.reactive:
        if ctx.holds(condition):
            wanted = next((held for held in playable if held.card.id == card_id), None)
            if wanted:
                return wanted
    if pattern.kind == "rotation":
        loop = pattern.phases.get(enemy.phase, pattern.loop)
        last = enemy.last_played.id if enemy.last_played else ""
        start = loop.index(last) + 1 if last in loop else 0
        for card_id in (*loop[start:], *loop[:start]):
            wanted = next((held for held in playable if held.card.id == card_id), None)
            if wanted:
                return wanted
    return playable[0]


@dataclass
class Intent:
    """Одна карта из намерений врага и что она сделает, если игрок закончит ход сейчас."""

    card: Card
    damage: int = 0
    block: int = 0
    missed: bool = False


class _NoLuck(random.Random):
    """Броски на удачу всегда неудачны: намерение не должно выдавать, промахнётся ли враг.

    Остальной случай настоящий: какую карту враг потеряет от Заморозки, видно заранее.
    """

    def random(self) -> float:
        super().random()  # расходуем то же, что и настоящий бросок, иначе дальше всё разойдётся
        return 0.999999

    def getrandbits(self, k: int) -> int:
        """Без этого метода выбор карты шёл бы через random() и всегда падал на последнюю."""
        return super().getrandbits(k)


def foresee(battle: Battle) -> list[Intent]:
    """Намерения врага. Доигрывает его ход на копии боя, поэтому учитывает статусы, локацию и фазы."""
    if battle.finished or battle.active_side:
        return []
    future, intents = battle.clone(), []
    future.rng = _NoLuck()
    future.rng.setstate(battle.rng.getstate())
    future.end_turn()
    future.events.drain()
    while future.active_side == 1 and not future.finished and len(intents) < _MAX_CARDS:
        enemy = next(creature for creature in future.sides[1] if not creature.dead)
        chosen = next_card(future, enemy)
        if chosen is None:
            break
        intent = Intent(chosen.card)
        future.play(enemy, chosen)
        for event in future.events.drain():
            if event.kind == "on_damage_taken" and event.is_attack:
                intent.damage += event.amount
            elif event.kind == "on_block_gained" and event.target is enemy:
                intent.block += event.amount
            elif event.kind == MISSED:
                intent.missed = True
        intents.append(intent)
    return intents
