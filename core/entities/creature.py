"""Существо на поле боя: герой, враг или призыв.

Здоровье, Защита и стамина лежат в ProtectedInt. Менять их, накладывать статусы и двигать
карты должен только Battle: тогда о каждом изменении узнают и триггеры, и отрисовка.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import NamedTuple

from core.cards.card import Card
from core.effects.rules import Modifier
from core.protected_int import ProtectedInt

HAND_SIZE = 5


@dataclass(frozen=True)
class CreatureStats:
    """Описание из data/: <id>_main.json."""

    id: str
    name: str
    tags: frozenset[str]
    max_hp: int
    stamina: int
    block: int = 0  # с какой Защитой начинает бой
    skeleton: str = ""
    abilities: tuple[dict, ...] = ()  # врождённые способности, блоки языка эффектов
    modifiers: tuple[Modifier, ...] = ()  # врождённые поправки
    stance: str = ""  # с какого Столпа Паладин начинает бой
    orb_slots: int = 0  # сколько сфер помещается в Призму стихий
    phases: tuple[int, ...] = ()  # при скольких процентах здоровья босс меняет фазу
    gold: int = 0  # с каким золотом герой выходит в поход
    bounty: tuple[frozenset[str], int] = (frozenset(), 0)  # за врагов с этими тегами золота больше на столько процентов


@dataclass(frozen=True)
class Loot:
    """Что даёт победа над врагом: data/enemies/**/<id>_loot.json."""

    gold: tuple[int, int] = (0, 0)
    cards: tuple[str, ...] = ()  # трофейные карты


@dataclass
class StatusOn:
    """Статус, который висит на существе."""

    stacks: int
    since: int  # номер хода, в котором его наложили последний раз
    turns_left: int = 0  # срок из duration; 0 — срок задают правила самого статуса


@dataclass(eq=False)
class CardCopy:
    """Карта в бою. Одинаковых карт в колоде бывает несколько, а скидка у каждой своя."""

    card: Card
    discount: int = 0  # до конца боя
    turn_discount: int = 0  # до конца хода
    frozen: str = ""  # чьё правило не даёт сыграть карту в этом ходу


class Snapshot(NamedTuple):
    """Состояние существа в момент события: отрисовка отстаёт от мгновенного расчёта."""

    hp: int
    max_hp: int
    block: int
    stamina: int
    statuses: dict[str, int]
    stance: str = ""
    orbs: tuple[str, ...] = ()


@dataclass(eq=False)
class Creature:
    stats: CreatureStats
    abilities: tuple[dict, ...] = ()
    statuses: dict[str, StatusOn] = field(default_factory=dict)  # в порядке наложения
    flags: dict[str, bool] = field(default_factory=dict)
    stance: str = ""
    orbs: list[str] = field(default_factory=list)  # сферы Призмы, новая встаёт в конец
    phase: int = 1
    dead: bool = False
    draw_pile: list[CardCopy] = field(default_factory=list)
    hand: list[CardCopy] = field(default_factory=list)
    discard_pile: list[CardCopy] = field(default_factory=list)
    exhausted: list[CardCopy] = field(default_factory=list)
    next_card_discount: int = 0
    # счётчики текущего хода
    cards_played: int = 0
    attacks_made: int = 0
    copies_played: dict[str, int] = field(default_factory=dict)  # id карты → сколько раз сыграна
    stances_used: set[str] = field(default_factory=set)
    elements_used: set[str] = field(default_factory=set)
    last_played: Card | None = None
    last_attacker: Creature | None = None

    def __post_init__(self):
        self.abilities = self.abilities or self.stats.abilities
        self.stance = self.stats.stance
        self.max_hp = self.stats.max_hp
        self.max_stamina = self.stats.stamina
        self._hp = ProtectedInt(self.max_hp)
        self._block = ProtectedInt(self.stats.block)
        self._stamina = ProtectedInt(self.max_stamina)

    def __repr__(self) -> str:
        return f"<{self.stats.id} {self.hp}/{self.max_hp}>"

    @property
    def name(self) -> str:
        return self.stats.name

    @property
    def tags(self) -> frozenset[str]:
        return self.stats.tags

    @property
    def hp(self) -> int:
        return self._hp.get()

    @hp.setter
    def hp(self, value: int) -> None:
        self._hp.set(max(0, min(value, self.max_hp)))

    @property
    def block(self) -> int:
        return self._block.get()

    @block.setter
    def block(self, value: int) -> None:
        self._block.set(max(0, value))

    @property
    def stamina(self) -> int:
        return self._stamina.get()

    @stamina.setter
    def stamina(self, value: int) -> None:
        self._stamina.set(max(0, value))

    def stacks(self, status: str) -> int:
        found = self.statuses.get(status)
        return found.stacks if found else 0

    def start_turn(self) -> None:
        """Обнуляет счётчики хода."""
        self.cards_played = self.attacks_made = 0
        self.copies_played.clear()
        self.stances_used.clear()
        self.elements_used.clear()

    def snapshot(self) -> Snapshot:
        statuses = {key: status.stacks for key, status in self.statuses.items()}
        return Snapshot(self.hp, self.max_hp, self.block, self.stamina, statuses, self.stance, tuple(self.orbs))
