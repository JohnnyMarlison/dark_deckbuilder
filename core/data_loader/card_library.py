"""Все карты игры и их владельцы: чтение data/ и запись обратно.

Каждая карта хранится один раз. Кому она доступна, говорит поле pools, а папка
выбирается по первому владельцу: data/heroes/warrior/cards/warrior_sword.json.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from core.cards.card import Card
from core.effects.rules import StatusRules, status_from
from core.locale import Locale

OWNER_KINDS = {"hero": "Герои", "common": "Общие наборы", "mob": "Мобы", "elite": "Элита", "boss": "Боссы"}
_KIND_FOLDERS = {"hero": "heroes", "mob": "enemies/mobs", "elite": "enemies/elites", "boss": "enemies/bosses"}
_COMMON = {"neutrals": "Нейтральные", "rewarded": "Наградные", "crafted": "Крафтовые", "specials": "Особые"}
_WITHOUT_OWNER = "cards/unassigned"


@dataclass(frozen=True)
class Owner:
    id: str
    name: str
    kind: str

    @property
    def folder(self) -> str:
        """Папка карт относительно data/."""
        if self.kind == "common":
            return f"cards/{self.id}"
        return f"{_KIND_FOLDERS[self.kind]}/{self.id}/cards"


class CardLibrary:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.cards: dict[str, Card] = {}
        self.owners: dict[str, Owner] = {}
        self.statuses: dict[str, StatusRules] = {}
        self.tags: dict[str, str] = {}  # id → название
        self.text = Locale(self.root)
        self.problems: list[str] = []  # файлы, которые не удалось прочитать
        self._paths: dict[str, Path] = {}
        self.reload()

    def reload(self) -> None:
        self.problems = []
        self.text = Locale(self.root)
        self._load_statuses()
        self.tags = {tag: self.text(f"tag.{tag}") for tag in self.read("tags.json")}
        self._load_owners()
        self._load_cards()

    # --- чтение ---

    def read(self, relative: str) -> dict:
        path = self.root / relative
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("ожидался объект")
            return data
        except (OSError, ValueError) as error:
            self.problems.append(f"{relative}: {error}")
            return {}

    def _load_statuses(self) -> None:
        """Статус — это папка в data/effects/. Правила проверяет GameData, здесь нужен только сам список."""
        self.statuses = {}
        for path in sorted((self.root / "effects").glob("*/*_effect.json")):
            relative = path.relative_to(self.root).as_posix()
            data = self.read(relative)
            try:
                if data["id"] != path.parent.name:
                    raise ValueError("id должен совпадать с папкой")
                self.statuses[data["id"]] = status_from(data, self.text)
            except (KeyError, TypeError, ValueError, AttributeError) as error:
                self.problems.append(f"{relative}: {error!r}")

    def _load_owners(self) -> None:
        found = []
        for kind, folder in _KIND_FOLDERS.items():
            for path in sorted((self.root / folder).glob("*/*_main.json")):
                data = self.read(path.relative_to(self.root).as_posix())
                if data.get("id") != path.parent.name or not isinstance(data.get("name"), str):
                    self.problems.append(f"{path.name}: id должен совпадать с папкой, а name — быть строкой")
                    continue
                found.append(Owner(data["id"], data["name"], kind))
        found += [Owner(key, name, "common") for key, name in _COMMON.items()]
        order = list(OWNER_KINDS)
        self.owners = {owner.id: owner for owner in sorted(found, key=lambda owner: order.index(owner.kind))}

    def _load_cards(self) -> None:
        self.cards, self._paths = {}, {}
        for path in sorted(self.root.glob("**/cards/**/*.json")):
            relative = path.relative_to(self.root).as_posix()
            try:
                card = Card.from_dict(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError) as error:
                self.problems.append(f"{relative}: {error}")
                continue
            if card.id in self.cards:
                self.problems.append(f"{relative}: id «{card.id}» уже занят файлом {self.path_of(card.id)}")
                continue
            self.cards[card.id] = card
            self._paths[card.id] = path

    # --- запись ---

    def path_of(self, card_id: str) -> str:
        """Где лежит карта, относительно data/."""
        return self._paths[card_id].relative_to(self.root).as_posix()

    def sorted_pools(self, pools: list[str]) -> list[str]:
        """Без повторов и в порядке владельцев: от первого зависит папка карты."""
        order = list(self.owners)
        return sorted(set(pools), key=lambda pool: (order.index(pool) if pool in order else len(order), pool))

    def save(self, card: Card) -> str:
        """Записывает карту и возвращает её путь. OSError, если папка недоступна."""
        card.pools = self.sorted_pools(card.pools)
        home = next((self.owners[pool].folder for pool in card.pools if pool in self.owners), _WITHOUT_OWNER)
        path = self.root / home / f"{card.id}.json"
        _write_json(path, card.to_dict())
        old = self._paths.get(card.id)
        if old and old != path:
            old.unlink(missing_ok=True)  # владелец сменился, и карта переехала
        self._paths[card.id] = path
        self.cards[card.id] = Card.from_dict(card.to_dict())
        return self.path_of(card.id)

    def delete(self, card_id: str) -> None:
        self._paths[card_id].unlink(missing_ok=True)
        del self._paths[card_id], self.cards[card_id]

    def users_of(self, card_id: str) -> list[Card]:
        """Карты, которые добавляют эту карту в бою."""
        return [
            card
            for card in self.cards.values()
            for block in card.effects
            for action in block.get("actions", [])
            if action.get("card_id") == card_id and card.id != card_id
        ]

    def add_owner(self, name: str, kind: str) -> Owner:
        """Новый герой или враг: пока только имя, характеристики появятся вместе с боем."""
        owner = Owner(free_id(name, self.owners), name, kind)
        folder = self.root / _KIND_FOLDERS[kind] / owner.id
        _write_json(folder / f"{owner.id}_main.json", {"id": owner.id, "name": name})
        self._load_owners()
        return self.owners[owner.id]


def _write_json(path: Path, data: dict) -> None:
    """Через временный файл: сбой посреди записи не испортит прежнюю версию."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with open(temp, "w", encoding="utf-8", newline="\n") as file:
        file.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    os.replace(temp, path)


_LETTERS = dict(zip("абвгдезийклмнопрстуфхцыэё", "abvgdeziyklmnoprstufhcyee")) | {
    "ж": "zh", "ч": "ch", "ш": "sh", "щ": "sch", "ю": "yu", "я": "ya", "ъ": "", "ь": "",
}  # fmt: skip


def make_id(name: str) -> str:
    """«Меч воина» → «mech_voina»."""
    latin = "".join(_LETTERS.get(letter, letter) for letter in name.lower())
    parts = "".join(letter if letter.isascii() and letter.isalnum() else " " for letter in latin).split()
    result = "_".join(parts)
    return f"n_{result}" if result[:1].isdigit() else result


def free_id(name: str, taken) -> str:
    """id из названия, а если он занят — с номером на конце."""
    base = make_id(name) or "bez_nazvaniya"
    result, number = base, 2
    while result in taken:
        result, number = f"{base}_{number}", number + 1
    return result
