"""События боя и очередь, из которой их забирает отрисовка."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass, field

from core.cards.card import Card
from core.entities.creature import Creature, Snapshot

# События только для показа. Остальные названия совпадают с триггерами языка эффектов.
MISSED = "missed"  # атака отменена: Уклонение, мрак
IMMUNE = "immune"  # статус не подействовал
REACTION = "reaction"  # сработала реакция статусов, её id лежит в status
SURVIVED = "survived"  # смертельный удар пережит
FROZEN = "frozen"  # карта заморожена до конца хода
ORB = "orb"  # заряжена сфера, её стихия лежит в status
UNSUPPORTED = "unsupported"  # действие из более поздних этапов, его название лежит в status


@dataclass(eq=False)
class Event:
    kind: str
    source: Creature | None = None  # кто действует
    target: Creature | None = None  # с кем случилось
    amount: int = 0  # урон целиком, лечение, Защита, стаки
    blocked: int = 0  # сколько урона приняла Защита
    card: Card | None = None  # карта, из-за которой всё произошло
    status: str = ""
    cause: str = ""  # чьё это правило: status.bleed, reaction.execution, location.ice_crown, card.warrior_sword
    damage_type: str = ""
    is_attack: bool = False
    pierce: bool = False
    critical: bool = False
    first_attack: bool = False
    cancelled: bool = False
    depth: int = 0  # сколько триггеров подряд привело к этому событию
    struck: dict[Creature, bool] = field(default_factory=dict)  # кого карта уже атаковала и попала ли
    missed: set[Creature] = field(default_factory=set)  # мимо кого карта прошла целиком
    after: Snapshot | None = None  # состояние цели сразу после события

    @property
    def hp_lost(self) -> int:
        return self.amount - self.blocked


class CombatEventQueue:
    """Расчёт складывает события по порядку, отрисовка забирает их по одному."""

    def __init__(self):
        self._events: deque[Event] = deque()

    def __len__(self) -> int:
        return len(self._events)

    def __iter__(self) -> Iterator[Event]:
        return iter(self._events)

    def push(self, event: Event) -> None:
        self._events.append(event)

    def pop(self) -> Event | None:
        return self._events.popleft() if self._events else None

    def drain(self) -> list[Event]:
        events = list(self._events)
        self._events.clear()
        return events
