"""Поход: цепочка боёв, между которыми сохраняются здоровье, золото и колода героя.

Из чего состоит поход, описывает data/campaign/arcade.json: главы, противники каждого боя и ярус локаций.
Сам поход хранит только id, поэтому его можно сохранить и продолжить после перезапуска.
"""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass, field, replace
from typing import TYPE_CHECKING, Any

from core.cards.card import Card
from core.combat.battle import Battle
from core.data_loader.save_migrator import SaveMigrator
from core.entities.creature import CardCopy, Creature

if TYPE_CHECKING:
    from core.data_loader.game_data import GameData

SAVE_NAME = "arcade_run"
MIGRATOR = SaveMigrator(version=1)

ROAD, REWARD, WON, LOST = "road", "reward", "won", "lost"  # на каком шаге поход
_RULES = {"rest_percent": 30, "boss_heal_percent": 35, "offer": 3}


@dataclass(frozen=True)
class Level:
    chapter: int
    enemy: str
    location: str
    hp_percent: int = 100  # насколько враг крепче обычного
    boss: bool = False


def check_campaign(data: Any, heroes: set[str], foes: set[str], tiers: set[int]) -> list[str]:
    """heroes и foes — у кого есть всё, чтобы выйти в поход: облик и карты, а у врагов ещё и добыча."""
    chapters = data.get("chapters") if isinstance(data, dict) else None
    if not isinstance(chapters, list) or not chapters:
        return ["chapters: нужен список глав"]
    problems = [f"неизвестное поле «{key}»" for key in data if key not in {"heroes", "chapters", *_RULES}]
    playable = data.get("heroes")
    if not isinstance(playable, list) or not playable or not all(hero in heroes for hero in playable):
        problems.append("heroes: список героев, у которых есть карты и облик")
    problems += [f"{key}: нужно целое число от 0" for key in _RULES if type(data.get(key, 0)) is not int or data.get(key, 0) < 0]
    for number, chapter in enumerate(chapters, 1):
        levels = chapter.get("levels") if isinstance(chapter, dict) else None
        if not isinstance(levels, list) or not levels or not all(isinstance(pool, list) and pool for pool in levels):
            problems.append(f"глава {number}: levels — это список боёв, у каждого список противников")
            continue
        if chapter.get("tier") not in tiers:
            problems.append(f"глава {number}: нет локаций яруса {chapter.get('tier')}")
        if type(chapter.get("hp_percent", 100)) is not int or chapter.get("hp_percent", 100) < 1:
            problems.append(f"глава {number}: hp_percent — целое число от 1")
        problems += [f"глава {number}: врагу «{enemy}» не хватает файлов" for pool in levels for enemy in pool if enemy not in foes]
    return problems


def starting_deck(data: GameData, hero: str) -> list[Card]:
    """Все карты героя, кроме наградных."""
    return [card for card in data.cards.values() if hero in card.pools and "rewarded" not in card.pools]


def reward_pool(data: GameData, hero: str) -> list[str]:
    """Нейтральные карты и наградные карты этого героя."""
    return [
        card.id
        for card in data.cards.values()
        if "neutrals" in card.pools or ("rewarded" in card.pools and (hero in card.pools or card.pools == ["rewarded"]))
    ]


def _plan_road(data: GameData, rng: random.Random) -> list[Level]:
    road = []
    for number, chapter in enumerate(data.campaign["chapters"], 1):
        places = [key for key, location in data.locations.items() if location.tier == chapter["tier"]]
        rng.shuffle(places)
        for index, pool in enumerate(chapter["levels"]):
            enemy = rng.choice([other for other in pool if not road or other != road[-1].enemy] or pool)
            boss = data.library.owners[enemy].kind == "boss"
            road.append(Level(number, enemy, places[index % len(places)], chapter.get("hp_percent", 100), boss))
    return road


@dataclass
class ArcadeRun:
    hero: str
    seed: int
    hp: int
    max_hp: int
    gold: int
    deck: list[str]
    road: list[Level]
    step: str = ROAD
    level: int = 0  # номер текущего боя от нуля
    offer: list[str] = field(default_factory=list)  # карты, из которых выбирают награду
    earned: int = 0  # золото за последний бой
    healed: int = 0  # здоровье, которое вернула победа над боссом
    rounds: int = 0  # всего раундов за поход

    @classmethod
    def start(cls, data: GameData, hero: str, seed: int) -> ArcadeRun:
        stats = data.creatures[hero]
        deck = [card.id for card in starting_deck(data, hero)]
        return cls(hero, seed, stats.max_hp, stats.max_hp, stats.gold, deck, _plan_road(data, random.Random(f"{seed}:road")))

    @property
    def current(self) -> Level:
        return self.road[self.level]

    @property
    def over(self) -> bool:
        return self.step in (WON, LOST)

    # --- бой ---

    def battle(self, data: GameData) -> Battle:
        """Бой текущего уровня. С одним и тем же seed он начинается одинаково, сколько ни перезапускай."""
        level = self.current
        hero = Creature(replace(data.creatures[self.hero], max_hp=self.max_hp))
        hero.hp = self.hp
        hero.draw_pile = [CardCopy(data.cards[card]) for card in self.deck]
        stats = data.creatures[level.enemy]
        enemy = Creature(replace(stats, max_hp=max(1, stats.max_hp * level.hp_percent // 100)))
        enemy.draw_pile = data.deck_of(level.enemy)
        return Battle(data, [hero], [enemy], data.locations[level.location], seed=f"{self.seed}:{self.level}")

    def finish(self, data: GameData, battle: Battle) -> None:
        """Записывает исход боя и готовит награду."""
        self.rounds += battle.round
        if battle.winner != 0:
            self.step, self.hp = LOST, 0
            return
        hero, level, rng = battle.sides[0][0], self.current, random.Random(f"{self.seed}:{self.level}:reward")
        self.hp = min(hero.hp, self.max_hp)
        loot = data.loot[level.enemy]
        self.earned = self._bounty(data, level, rng.randint(*loot.gold))
        self.gold += self.earned
        self.healed = self._heal(data.campaign.get("boss_heal_percent", _RULES["boss_heal_percent"])) if level.boss else 0
        if self.level + 1 == len(self.road):
            self.step = WON
            return
        self.step, self.offer = REWARD, self._make_offer(data, loot.cards, rng)

    def _bounty(self, data: GameData, level: Level, gold: int) -> int:
        """Ассасин получает больше золота за некоторых врагов."""
        tags, percent = data.creatures[self.hero].bounty
        return gold * (100 + (percent if tags & data.creatures[level.enemy].tags else 0)) // 100

    def _make_offer(self, data: GameData, trophies: tuple[str, ...], rng: random.Random) -> list[str]:
        """Трофейная карта побеждённого врага и случайные карты из набора героя."""
        size = data.campaign.get("offer", _RULES["offer"])
        offer = [rng.choice(trophies)] if trophies else []
        pool = [card for card in reward_pool(data, self.hero) if card not in offer]
        return [*offer, *rng.sample(pool, min(len(pool), size - len(offer)))]

    # --- награда ---

    def _heal(self, percent: int) -> int:
        healed = min(self.max_hp - self.hp, self.max_hp * percent // 100)
        self.hp += healed
        return healed

    def rest_amount(self, data: GameData) -> int:
        return min(self.max_hp - self.hp, self.max_hp * data.campaign.get("rest_percent", _RULES["rest_percent"]) // 100)

    def take(self, card_id: str) -> None:
        if card_id not in self.offer:
            raise ValueError(f"карту {card_id} не предлагали")
        self.deck.append(card_id)
        self._go_on()

    def rest(self, data: GameData) -> None:
        """Привал вместо карты."""
        self.hp += self.rest_amount(data)
        self._go_on()

    def _go_on(self) -> None:
        self.step, self.offer, self.level = ROAD, [], self.level + 1

    # --- сохранение ---

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, saved: dict, data: GameData) -> ArcadeRun | None:
        """None, если поход не продолжить: он закончен или в новой версии игры чего-то из него уже нет."""
        try:
            run = cls(**{**saved, "road": [Level(**level) for level in saved["road"]]})
            known = (
                run.hero in data.creatures
                and all(card in data.cards for card in (*run.deck, *run.offer))
                and all(level.enemy in data.loot and level.location in data.locations for level in run.road)
            )
            sane = 0 < run.hp <= run.max_hp and 0 <= run.level < len(run.road) and run.step in (ROAD, REWARD)
        except (KeyError, TypeError):
            return None
        return run if known and sane and bool(run.deck) and (run.step == ROAD or bool(run.offer)) else None
