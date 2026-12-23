"""Помощники для тестов боя: существа и карты с простыми числами."""

from core.cards.card import Card
from core.combat.battle import Battle
from core.entities.creature import CardCopy, Creature, CreatureStats

SELF = {"selector": "self"}


def fighter(*tags, hp=100, stamina=10, block=0, cards=0, abilities=()) -> Creature:
    """cards — сколько пустых карт положить в колоду."""
    creature = Creature(CreatureStats("test", "Проба", frozenset(tags), hp, stamina, block), abilities)
    creature.draw_pile = [CardCopy(card(id=f"filler_{number}")) for number in range(cards)]
    return creature


def card(*actions, id="probe", type="spell", cost=0, **fields) -> Card:
    actions = actions or ({"type": "gain_stamina", "amount": 0},)
    return Card(id, "Проба", type, cost, ["warrior"], effects=[{"trigger": "on_play", "actions": list(actions)}], **fields)


def hit(amount, **fields) -> dict:
    return {"type": "deal_damage", "amount": amount, "damage_type": "physical", **fields}


def status(name, stacks=1, target=None) -> dict:
    return {"type": "apply_status", "status": name, "stacks": stacks, **({"target": target} if target else {})}


class Field(Battle):
    """Один на один, без локации или с ней."""

    def __init__(self, data, location=None, hero=None, enemy=None, seed=0):
        self.hero, self.enemy = hero or fighter(), enemy or fighter()
        super().__init__(data, [self.hero], [self.enemy], data.locations[location] if location else None, seed)

    def use(self, creature, *actions, target=None, **fields) -> None:
        """Даёт карту в руку и сразу играет её."""
        copy = CardCopy(card(*actions, **fields))
        creature.hand.append(copy)
        assert self.play(creature, copy, target), self.why_not(creature, copy)

    def kinds(self) -> list[str]:
        return [event.kind for event in self.events]
