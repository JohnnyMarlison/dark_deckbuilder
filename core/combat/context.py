"""Условия и цели эффекта в конкретный момент боя."""

from __future__ import annotations

import operator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from core.combat.events import Event
from core.effects import vocabulary as words
from core.entities.creature import Creature

if TYPE_CHECKING:
    from core.combat.battle import Battle

_COMPARE = {"<": operator.lt, "<=": operator.le, "==": operator.eq, ">=": operator.ge, ">": operator.gt}
_EVENT_FLAGS = {
    "attack": "is_attack", "pierce": "pierce", "critical": "critical", "first_attack": "first_attack", "by_card": "card",
}  # fmt: skip


@dataclass(eq=False)
class Context:
    battle: Battle
    owner: Creature | None  # чей это эффект; None — общее событие локации
    event: Event
    cause: str = ""
    stacks: int = 0  # стаки статуса, чьё правило исполняется
    consumed: int = 0  # снято действиями consume_status
    lucky: bool = False  # удался ли последний roll
    upcoming: int = 0  # 1, если считаем цену карты, которую ещё не сыграли

    # --- числа ---

    def variables(self, target: Creature | None) -> dict[str, float]:
        """Переменные для core.effects.formula."""
        return {
            "max_hp": target.max_hp if target else 0,
            "max_stamina": target.max_stamina if target else 0,
            "block": target.block if target else 0,
            "stacks": self.stacks,
            "consumed_stacks": self.consumed,
            "event_amount": self.event.amount,
        }

    def stat(self, name: str, target: Creature | None) -> float:
        if name == "cards_played_this_turn":
            return self.owner.cards_played + self.upcoming if self.owner else 0
        who, _, what = name.partition(".")
        if who == "event":
            return getattr(self.event, what)
        creature = self.owner if who == "self" else target
        if creature is None:
            return 0
        if what == "hp_percent":
            return creature.hp * 100 / creature.max_hp
        if what == "missing_hp":
            return creature.max_hp - creature.hp
        return len(creature.hand) if what == "hand" else getattr(creature, what)

    # --- условия ---

    def holds(self, condition: dict | None, target: Creature | None = None) -> bool:
        """Выполнено ли условие. target — о ком спрашивает «target», по умолчанию цель события."""
        if not condition:
            return True
        target = target or self.event.target
        if "all" in condition:
            return all(self.holds(part, target) for part in condition["all"])
        if "any" in condition:
            return any(self.holds(part, target) for part in condition["any"])
        if "not" in condition:
            return not self.holds(condition["not"], target)
        kind = words.condition_kind(condition)
        if kind in _EVENT_FLAGS:
            return bool(getattr(self.event, _EVENT_FLAGS[kind]))
        return self._simple(kind, condition, target)

    def _simple(self, kind: str | None, condition: dict, target: Creature | None) -> bool:
        who = self.owner if condition.get("on") == "self" else target
        if kind == "stat":
            return _COMPARE[condition["op"]](self.stat(condition["stat"], target), condition["value"])
        if kind == "has_status":
            return bool(who) and who.stacks(condition["has_status"]) >= _number(condition.get("stacks", ">= 1"))
        if kind == "has_tag":
            return bool(who) and condition["has_tag"] in who.tags
        if kind == "cards_played":
            return self.stat("cards_played_this_turn", target) >= _number(condition["cards_played_this_turn"])
        if kind == "every_nth_card":
            played = self.stat("cards_played_this_turn", target)
            return played > 0 and played % _number(condition["cards_played_this_turn"]) == 0
        if kind == "round":
            return self.battle.round % _number(condition["round"]) == 0
        if kind == "active_stance":
            return bool(self.owner) and self.owner.stance == condition["active_stance"]
        if kind == "orbs":
            return bool(self.owner) and self.owner.orbs.count(condition["orbs"]) >= _number(condition["count"])
        if kind == "resonance":
            return self.event.status == condition["resonance"]
        if kind == "status_applied":
            return (target, condition["status_applied_this_turn"]) in self.battle.applied_this_turn
        if kind == "status_meets_status":
            return self.event.status == condition["status"] and bool(target) and target.stacks(condition["target_has"]) > 0
        if kind == "source":
            return self.event.damage_type == condition["source"]
        if kind == "phase":
            return bool(self.owner) and self.owner.phase == condition["phase"]
        if kind == "distinct":
            if not self.owner:
                return False
            stances = condition["count_distinct"] == "stances_activated_this_turn"
            return _COMPARE[condition["op"]](len(self.owner.stances_used if stances else self.owner.elements_used), condition["value"])
        raise ValueError(f"непонятное условие {condition}")

    # --- цели ---

    def targets(self, aim: dict) -> list[Creature]:
        """Живые существа, на которых направлено действие."""
        found = [creature for creature in self._select(aim["selector"]) if not creature.dead]
        if aim.get("exclude_self"):
            found = [creature for creature in found if creature is not (self.owner or self.event.target)]
        if "filter" in aim:
            rule, tags = aim["filter"], set(words.filter_tags(aim["filter"]))
            found = [creature for creature in found if (creature.tags & tags if tags else self.holds(rule, creature))]
        count = aim.get("count", 1 if aim["selector"].startswith("random_") else len(found))
        return self.battle.rng.sample(found, count) if count < len(found) else found

    def _select(self, selector: str) -> list[Creature]:
        battle, owner, event = self.battle, self.owner, self.event
        if selector == "self":
            return [owner] if owner else []
        if selector == "target" and event.target:
            return [event.target]
        if selector == "all":
            return battle.creatures
        if owner is None:
            return []
        enemies = [creature for creature in battle.enemies_of(owner) if not creature.dead]
        if selector in ("target", "opponent"):
            return enemies[:1]
        if selector in ("all_enemies", "random_enemy"):
            return enemies
        if selector in ("all_allies", "random_ally"):
            return battle.allies_of(owner)
        if selector == "all_summons":
            return [creature for creature in battle.allies_of(owner) if "summon" in creature.tags]
        if selector == "lowest_hp_enemy":
            return sorted(enemies, key=lambda creature: creature.hp)[:1]
        if selector == "highest_block_enemy":
            return sorted(enemies, key=lambda creature: -creature.block)[:1]
        if selector == "last_attacker":
            attacker = event.source if event.is_attack and event.target is owner else owner.last_attacker
            return [attacker] if attacker else []
        raise ValueError(f"непонятная цель {selector}")


def _number(comparison: str) -> int:
    """«>= 3» → 3."""
    return int(comparison.rpartition(" ")[2])
