"""Автозагрузчик data/: читает всё, проверяет схемы и ссылки, отдаёт готовые правила.

Испорченный файл не роняет игру: он попадает в problems, а остальное продолжает работать.
Проверить данные без запуска игры: python -m core.data_loader.game_data
"""

from __future__ import annotations

import logging
import re
import sys
from pathlib import Path

from config import data_root
from core.cards.card import Card
from core.cards.validator import validate
from core.data_loader.card_library import CardLibrary
from core.effects.rules import (
    Location,
    Reaction,
    check_blocks,
    check_location,
    check_reaction,
    check_status,
    location_from,
    modifiers_of,
    reaction_from,
)
from core.effects.vocabulary import STANCES
from core.entities.ai_patterns import Pattern, check_pattern, pattern_from
from core.entities.creature import CardCopy, CreatureStats, Loot
from core.modes.arcade_run import check_campaign

log = logging.getLogger(__name__)

_COLOR = re.compile(r"#[0-9a-f]{6}")
_CLIPS = ("idle", "attack", "cast", "hit", "block")  # их ждёт visuals/sprites/puppet.py
_CREATURE_FOLDERS = ("heroes/*", "enemies/*/*")
_CREATURE_KEYS = {
    "id", "name", "tags", "skeleton", "max_hp", "stamina", "block", "gold", "bounty",
    "abilities", "modifiers", "stance", "orb_slots", "phases",
}  # fmt: skip


class GameData:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.library = CardLibrary(self.root)
        self.problems = list(self.library.problems)
        self.text = self.library.text
        if self.text.problem:
            self.problems.append(self.text.problem)
        self.cards = self.library.cards
        self.statuses = self.library.statuses
        self.tags = self.library.tags
        self.skeletons = self._load_skeletons()
        self.creatures = self._load_creatures()
        self.reactions = self._load_reactions()
        self.locations = self._load_locations()
        self._check_statuses()
        self._check_cards()
        self.patterns = self._load_patterns()
        self.loot = self._load_loot()
        self.campaign = self._load_campaign()
        for problem in self.problems:
            log.error("data/%s", problem)

    # --- чтение ---

    def _read(self, path: Path) -> tuple[str, dict]:
        """Путь относительно data/ и содержимое. О нечитаемом файле сообщит problems, содержимое тогда пустое."""
        relative = path.relative_to(self.root).as_posix()
        known = len(self.library.problems)
        data = self.library.read(relative)
        self.problems += self.library.problems[known:]
        return relative, data

    def _accept(self, relative: str, problems: list[str]) -> bool:
        self.problems += [f"{relative}: {problem}" for problem in problems]
        return not problems

    def _untranslated(self, prefix: str, fields: tuple[str, ...]) -> list[str]:
        return [f"в locales/ru.json нет «{prefix}.{name}»" for name in fields if not self.text.texts.get(f"{prefix}.{name}")]

    def _load_skeletons(self) -> dict[str, dict]:
        """Архетипы скелетов: кости и клипы. Как они двигаются, решает visuals/skeletons/."""
        found = {}
        for path in sorted((self.root / "sprite_skeletons").glob("archetype_*.json")):
            relative, data = self._read(path)
            if data and self._accept(relative, check_skeleton(data)):
                found[path.stem.removeprefix("archetype_")] = data
        return found

    def _load_creatures(self) -> dict[str, CreatureStats]:
        """Герои и враги с характеристиками. Созданных в редакторе карт, у которых есть только имя, пропускаем."""
        allowed = self.library.read("tags.json")
        found = {}
        for folder in _CREATURE_FOLDERS:
            for path in sorted(self.root.glob(f"{folder}/*_main.json")):
                relative, data = self._read(path)
                if set(data) <= {"id", "name"}:
                    continue
                if self._accept(relative, self._check_creature(data, allowed)):
                    bounty = data.get("bounty", {})
                    found[data["id"]] = CreatureStats(
                        data["id"], data["name"], frozenset(data["tags"]), data["max_hp"], data["stamina"],
                        data.get("block", 0), data.get("skeleton", ""), tuple(data.get("abilities", ())), modifiers_of(data),
                        data.get("stance", ""), data.get("orb_slots", 0), tuple(data.get("phases", ())), data.get("gold", 0),
                        (frozenset(bounty.get("tags", ())), bounty.get("percent", 0)),
                    )  # fmt: skip
        return found

    def _check_creature(self, data: dict, allowed: dict[str, list[str]]) -> list[str]:
        problems = [f"неизвестное поле «{key}»" for key in data if key not in _CREATURE_KEYS]
        for key, least in (("max_hp", 1), ("stamina", 1), ("block", 0), ("orb_slots", 0), ("gold", 0)):
            if type(data.get(key, 0)) is not int or data.get(key, 0) < least:
                problems.append(f"{key} должно быть целым числом от {least}")
        problems += check_blocks({"effects": data.get("abilities", []), "modifiers": data.get("modifiers", [])}, self.library)
        if data.get("stance", "") not in ("", *dict(STANCES)):
            problems.append(f"stance: нет Столпа «{data['stance']}»")
        phases = data.get("phases", [])
        if not isinstance(phases, list) or not all(type(edge) is int and 0 < edge < 100 for edge in phases):
            problems.append("phases: проценты здоровья от 1 до 99")
        bounty = data.get("bounty", {"tags": [], "percent": 0})
        if not isinstance(bounty, dict) or not isinstance(bounty.get("tags"), list) or type(bounty.get("percent")) is not int:
            problems.append("bounty: нужны tags и percent")
        tags = data.get("tags")
        if not isinstance(tags, list) or not tags:
            return [*problems, "tags: нужен список тегов"]
        problems += [f"нет тега «{tag}»" for tag in tags if tag not in allowed]
        skeleton = data.get("skeleton", "")
        if skeleton:
            if skeleton not in self.skeletons:
                problems.append(f"нет скелета «{skeleton}»")
            # Вид существа ограничивает скелет, а у ролей вроде «Разбойник» список пустой.
            problems += [f"скелет {skeleton} не подходит виду «{tag}»" for tag in tags if allowed.get(tag) and skeleton not in allowed[tag]]
        return problems

    def _load_reactions(self) -> dict[str, Reaction]:
        found = {}
        for path in sorted((self.root / "effects").glob("*/*_interaction.json")):
            relative, data = self._read(path)
            for reaction in data.get("reactions", []):
                problems = check_reaction(reaction, self)
                if not problems:
                    problems = self._untranslated(f"reaction.{reaction['id']}", ("name", "about"))
                if self._accept(relative, problems):
                    found[reaction["id"]] = reaction_from(reaction, self.text)
        return found

    def _load_locations(self) -> dict[str, Location]:
        found = {}
        for path in sorted((self.root / "locations").glob("*/*_rules.json")):
            relative, data = self._read(path)
            problems = check_location(data, self)
            if data.get("id") != path.parent.name:
                problems.append("id должен совпадать с папкой")
            else:
                problems += self._untranslated(f"location.{data['id']}", ("name", "rule", "bonus"))
            if self._accept(relative, problems):
                visual_path, visual = self._read(path.with_name(f"{data['id']}_visual.json"))
                if visual and self._accept(visual_path, check_visual(visual)):
                    found[data["id"]] = location_from(data, visual, self.text)
        return dict(sorted(found.items(), key=lambda item: -item[1].tier))

    # --- проверка того, что уже прочитал CardLibrary ---

    def _check_statuses(self) -> None:
        for path in sorted((self.root / "effects").glob("*/*_effect.json")):
            if path.parent.name in self.statuses:
                relative, data = self._read(path)
                self._accept(relative, check_status(data, self) + self._untranslated(f"status.{data['id']}", ("name", "about")))
        self._accept("tags.json", [f"нет названия тега «{tag}»" for tag in self.tags if f"tag.{tag}" not in self.text])

    def _check_cards(self) -> None:
        """Карта с ошибкой в бой не попадёт, но в редакторе её по-прежнему видно и можно починить."""
        for card in list(self.cards.values()):
            if not self._accept(self.library.path_of(card.id), validate(card, self.library).errors):
                self.cards = {key: other for key, other in self.cards.items() if other is not card}

    # --- враги и поход ---

    def _own_cards(self, creature_id: str) -> list[Card]:
        return [card for card in self.cards.values() if creature_id in card.pools]

    def deck_of(self, enemy: str) -> list[CardCopy]:
        """Колода врага. Карта, которую он получил в редакторе, попадает в неё сама."""
        return self.patterns.get(enemy, Pattern()).deck(self._own_cards(enemy))

    def _load_patterns(self) -> dict[str, Pattern]:
        found = {}
        for path in sorted(self.root.glob("enemies/*/*/*_cards.json")):
            relative, data = self._read(path)
            owner = path.stem.removesuffix("_cards")
            if data and self._accept(relative, check_pattern(data, {card.id for card in self._own_cards(owner)}, self.library)):
                found[owner] = pattern_from(data)
        return found

    def _load_loot(self) -> dict[str, Loot]:
        found = {}
        for path in sorted(self.root.glob("enemies/*/*/*_loot.json")):
            relative, data = self._read(path)
            gold, cards = data.get("gold"), data.get("cards", [])
            problems = [f"неизвестное поле «{key}»" for key in data if key not in ("gold", "cards")]
            if not _is_pair(gold, (int,)) or not 0 <= gold[0] <= gold[1]:
                problems.append("gold: от скольки и до скольки золота")
            if not isinstance(cards, list) or not all(card in self.cards for card in cards):
                problems.append("cards: список существующих карт")
            if data and self._accept(relative, problems):
                found[path.stem.removesuffix("_loot")] = Loot(tuple(gold), tuple(cards))
        return found

    def _load_campaign(self) -> dict:
        """Состав похода. Без него игра откроется, но в поход не выйти."""
        path = self.root / "campaign" / "arcade.json"
        relative, data = self._read(path)
        ready = {key for key, stats in self.creatures.items() if stats.skeleton and self._own_cards(key)}
        foes = {key for key in ready if key in self.loot}
        tiers = {location.tier for location in self.locations.values()}
        return data if data and self._accept(relative, check_campaign(data, ready, foes, tiers)) else {}


def _is_pair(value, kinds=(int, float)) -> bool:
    return isinstance(value, list) and len(value) == 2 and all(type(part) in kinds for part in value)


def check_skeleton(data: dict) -> list[str]:
    """Кости образуют одно дерево, родитель описан раньше потомка, клипы двигают только существующие кости."""
    bones = data.get("bones")
    if not isinstance(bones, list) or not bones or not all(isinstance(bone, dict) for bone in bones):
        return ["bones: нужен список костей"]
    problems, known = [], set()
    for number, bone in enumerate(bones):
        name = bone.get("name")
        if not isinstance(name, str) or name in known:
            problems.append(f"кость {number}: нужно своё имя")
            continue
        if (bone.get("parent") is None) != (number == 0) or (number and bone.get("parent") not in known):
            problems.append(f"{name}: родитель должен быть описан раньше, без родителя только первая кость")
        problems += [f"{name}: {key} должно быть числом" for key in ("length", "angle") if type(bone.get(key)) not in (int, float)]
        problems += [f"{name}: {key} — это два числа" for key in ("at", "limits") if key in bone and not _is_pair(bone[key])]
        known.add(name)
    if "at" not in bones[0]:
        problems.append("у первой кости нужно место at")
    order = data.get("draw_order")
    if not isinstance(order, list) or sorted(order) != sorted(known):
        problems.append("draw_order должен перечислять все кости по одному разу")
    legs = data.get("legs")
    if not isinstance(legs, list) or not legs:
        problems.append("legs: нужны ноги, на которых стоит существо")
    for leg in legs if isinstance(legs, list) else ():
        problems += [f"нога: нет кости «{leg.get(part)}»" for part in ("upper", "lower", "foot") if leg.get(part) not in known]
        if not _is_pair(leg.get("stand")):
            problems.append("нога: stand — это два числа")
    clips = data.get("clips")
    if not isinstance(clips, dict):
        return [*problems, "clips: нужны клипы движений"]
    problems += [f"нет клипа {clip}" for clip in _CLIPS if clip not in clips]
    for clip, body in clips.items():
        problems += [f"клип {clip}: {text}" for text in _check_clip(body, known)]
    return problems


def _check_clip(clip: dict, bones: set[str]) -> list[str]:
    frames = clip.get("keys") if isinstance(clip, dict) else None
    if not isinstance(frames, list) or not frames or not all(isinstance(frame, dict) for frame in frames):
        return ["нет ключевых поз"]
    times = [frame.get("t") for frame in frames]
    if not all(type(time) in (int, float) for time in times) or times != sorted(times) or times[0] != 0 or times[-1] <= 0:
        return ["время поз должно расти от 0"]
    problems = [
        f"нет кости «{bone}»" for frame in frames for bone in {**frame.get("pose", {}), **frame.get("feet", {})} if bone not in bones
    ]
    if not 0 <= clip.get("impact", 0) <= times[-1]:
        problems.append("impact должен попадать внутрь клипа")
    return problems


def check_visual(data: dict) -> list[str]:
    """Цвета и списки. Какие бывают предметы, знает visuals/locations/props.py."""
    problems = [
        f"{key}: нужны два цвета, сверху и снизу"
        for key in ("sky", "ground")
        if not _is_pair(data.get(key), (str,)) or not all(_COLOR.fullmatch(color) for color in data[key])
    ]
    for key in ("layers", "ambient"):
        items = data.get(key)
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            problems.append(f"{key}: нужен список")
            continue
        for item in items:
            if not isinstance(item.get("kind"), str) or not _COLOR.fullmatch(str(item.get("color"))):
                problems.append(f"{key}: у «{item.get('kind')}» нужны kind и color вида #rrggbb")
    return problems


if __name__ == "__main__":
    logging.basicConfig(level=logging.ERROR, format="%(message)s")
    result = GameData(Path(sys.argv[1]) if len(sys.argv) > 1 else data_root())
    print(f"Карт: {len(result.cards)}, статусов: {len(result.statuses)}, локаций: {len(result.locations)}, ошибок: {len(result.problems)}")
    sys.exit(bool(result.problems))
