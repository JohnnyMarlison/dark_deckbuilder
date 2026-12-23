"""Правила, которые живут в data/: статусы, реакции статусов и локации.

Каждый класс собирается из уже прочитанного JSON. check_* заранее объясняет, что в нём не так.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from core.effects import vocabulary as words
from core.effects.checks import ID_PATTERN, Names, check_actions, check_block, check_condition

_MODIFIER_KEYS = {"what", "percent", "amount", "per_stack", "crit", "additive", "once", "condition"}
_TRAIT_KEYS = {"tags", "except_tags", "immune", "heals_from", "always", "max_hp_percent"}
_STATUS_RULES = ("on_apply", "tick", "on_remove", "effects", "modifiers", "forbids", "ward")
_STATUS_KEYS = {"id", "polarity", "tags", "count", "max_stacks", "expires", "draft", *_STATUS_RULES}
_REACTION_KEYS = {"id", "with", "effects", "modifiers"}
_LOCATION_KEYS = {"id", "tier", "effects", "modifiers", "traits"}


@dataclass(frozen=True)
class Modifier:
    """Постоянная поправка: пока статус висит или пока бой идёт в этой локации."""

    what: str
    percent: int = 0
    amount: int = 0  # только для стоимости карт
    per_stack: bool = False
    crit: bool = False  # удар критический, множитель складывается с бонусами атакующего
    additive: bool = False  # складывается с бонусами атакующего, но удар не критический
    once: bool = False  # на одну карту атаки: после неё статус уходит
    condition: dict | None = None


@dataclass(frozen=True)
class StatusRules:
    id: str
    name: str
    about: str
    negative: bool
    draft: bool  # статус уже есть в картах, а его правила появятся вместе с героями
    turns: bool  # число рядом со статусом — это ходы, а не стаки
    max_stacks: int
    expires: str
    tags: tuple[str, ...]
    on_apply: tuple[dict, ...]
    on_remove: tuple[dict, ...]
    tick_on: str
    tick: tuple[dict, ...]
    effects: tuple[dict, ...]
    modifiers: tuple[Modifier, ...]
    forbids: str  # карты этого типа владелец не может сыграть
    ward: str  # absorb или reflect: что он делает с новым отрицательным статусом

    @property
    def instant(self) -> bool:
        """Срабатывает при наложении и на существе не остаётся."""
        return self.expires == words.INSTANT


@dataclass(frozen=True)
class Reaction:
    """Что происходит, пока на существе есть все статусы из with_."""

    id: str
    name: str
    about: str
    with_: tuple[str, ...]
    effects: tuple[dict, ...]
    modifiers: tuple[Modifier, ...]


@dataclass(frozen=True)
class Trait:
    """Что локация даёт существам с подходящими тегами."""

    tags: tuple[str, ...]
    except_tags: tuple[str, ...]
    immune: tuple[str, ...]
    heals_from: tuple[str, ...]  # урон этих статусов лечит
    always: tuple[str, ...]  # эти статусы не проходят
    max_hp_percent: int

    def suits(self, tags) -> bool:
        return (not self.tags or bool(tags & set(self.tags))) and not tags & set(self.except_tags)


@dataclass(frozen=True)
class Location:
    id: str
    name: str
    rule: str
    bonus: str
    tier: int
    effects: tuple[dict, ...]
    modifiers: tuple[Modifier, ...]
    traits: tuple[Trait, ...]
    visual: dict = field(default_factory=dict, compare=False)


def modifiers_of(data: dict) -> tuple[Modifier, ...]:
    return tuple(Modifier(**modifier) for modifier in data.get("modifiers", ()))


def status_from(data: dict, text) -> StatusRules:
    tick = data.get("tick", {})
    return StatusRules(
        id=data["id"],
        name=text(f"status.{data['id']}.name"),
        about=text(f"status.{data['id']}.about"),
        negative=data["polarity"] == "negative",
        draft=data.get("draft", False),
        turns=data.get("count") == "turns",
        max_stacks=data.get("max_stacks", 99),
        expires=data.get("expires", ""),
        tags=tuple(data.get("tags", ())),
        on_apply=tuple(data.get("on_apply", ())),
        on_remove=tuple(data.get("on_remove", ())),
        tick_on=tick.get("trigger", ""),
        tick=tuple(tick.get("actions", ())),
        effects=tuple(data.get("effects", ())),
        modifiers=modifiers_of(data),
        forbids=data.get("forbids", ""),
        ward=data.get("ward", ""),
    )


def reaction_from(data: dict, text) -> Reaction:
    key = f"reaction.{data['id']}"
    return Reaction(
        data["id"], text(f"{key}.name"), text(f"{key}.about"), tuple(data["with"]), tuple(data.get("effects", ())), modifiers_of(data)
    )


def location_from(data: dict, visual: dict, text) -> Location:
    key = f"location.{data['id']}"
    traits = tuple(
        Trait(
            tags=tuple(trait.get("tags", ())),
            except_tags=tuple(trait.get("except_tags", ())),
            immune=tuple(trait.get("immune", ())),
            heals_from=tuple(trait.get("heals_from", ())),
            always=tuple(trait.get("always", ())),
            max_hp_percent=trait.get("max_hp_percent", 0),
        )
        for trait in data.get("traits", ())
    )
    return Location(
        id=data["id"],
        name=text(f"{key}.name"),
        rule=text(f"{key}.rule"),
        bonus=text(f"{key}.bonus"),
        tier=data["tier"],
        effects=tuple(data.get("effects", ())),
        modifiers=modifiers_of(data),
        traits=traits,
        visual=visual,
    )


# --- проверки ---


def _check_keys(data: Any, known: set[str]) -> list[str]:
    if not isinstance(data, dict):
        return ["ожидался объект"]
    problems = [f"неизвестное поле «{key}»" for key in data if key not in known]
    if not isinstance(data.get("id", "ok"), str) or not ID_PATTERN.fullmatch(data.get("id", "ok")):
        problems.append("id: латинские буквы, цифры и _, первая — буква")
    return problems


def _listed(data: dict, key: str) -> list:
    value = data.get(key, [])
    return value if isinstance(value, list) else [value]


def check_blocks(data: dict, names: Names) -> list[str]:
    """Поля effects и modifiers: у статусов, реакций, локаций и существ они устроены одинаково."""
    problems = [
        f"эффект {number}: {text}" for number, block in enumerate(_listed(data, "effects"), 1) for text in check_block(block, names)
    ]
    for number, modifier in enumerate(_listed(data, "modifiers"), 1):
        problems += [f"модификатор {number}: {text}" for text in check_modifier(modifier, names)]
        if isinstance(modifier, dict) and modifier.get("once") and "polarity" not in data:
            problems.append(f"модификатор {number}: once бывает только у статуса")
    return problems


def check_modifier(modifier: Any, names: Names) -> list[str]:
    problems = _check_keys(modifier, _MODIFIER_KEYS)
    if not isinstance(modifier, dict):
        return problems
    what = modifier.get("what")
    if what not in dict(words.MODIFIED):
        return [*problems, f"неизвестно, что менять: «{what}»"]
    size, other = ("amount", "percent") if what == words.FLAT_MODIFIED else ("percent", "amount")
    if type(modifier.get(size)) is not int or not modifier[size] or other in modifier:
        problems.append(f"{what}: нужно целое число в поле {size}")
    problems += [
        f"{key} должно быть true или false"
        for key in ("per_stack", "crit", "additive", "once")
        if type(modifier.get(key, False)) is not bool
    ]
    if "condition" in modifier:
        problems += check_condition(modifier["condition"], names)
    return problems


def _check_statuses(data: dict, key: str, names: Names) -> list[str]:
    return [f"{key}: нет статуса «{status}»" for status in _listed(data, key) if status not in names.statuses]


def check_status(data: Any, names: Names) -> list[str]:
    problems = _check_keys(data, _STATUS_KEYS)
    if not isinstance(data, dict):
        return problems
    if data.get("polarity") not in ("negative", "positive"):
        problems.append("polarity: negative или positive")
    if type(data.get("max_stacks", 1)) is not int or data.get("max_stacks", 1) < 1:
        problems.append("max_stacks должно быть целым числом от 1")
    for key, allowed in (("expires", words.EXPIRY), ("count", words.COUNTS), ("forbids", words.CARD_TYPES), ("ward", words.WARDS)):
        if key in data and data[key] not in dict(allowed):
            problems.append(f"{key}: неизвестное значение «{data[key]}»")
    for key in ("on_apply", "on_remove"):
        if key in data:
            problems += [f"{key}: {text}" for text in check_actions(data[key], names)]
    if "tick" in data:
        problems += [f"tick: {text}" for text in check_block(data["tick"], names)]
    has_rules = any(key in data for key in _STATUS_RULES)
    if data.get("expires") == words.INSTANT and [key for key in _STATUS_RULES if key in data] != ["on_apply"]:
        problems.append(f"статус с expires: {words.INSTANT} живёт одно мгновение, ему подходит только on_apply")
    if data.get("draft", False) is has_rules:
        problems.append("нужны либо правила (on_apply, tick, effects, modifiers…), либо draft: true")
    return problems + check_blocks(data, names)


def check_reaction(data: Any, names: Names) -> list[str]:
    problems = _check_keys(data, _REACTION_KEYS)
    if not isinstance(data, dict):
        return problems
    if len(set(map(str, _listed(data, "with")))) < 2:
        problems.append("with: нужны хотя бы два разных статуса")
    if not data.get("effects") and not data.get("modifiers"):
        problems.append("нет ни эффектов, ни модификаторов")
    return problems + _check_statuses(data, "with", names) + check_blocks(data, names)


def _favours_tags(node: Any) -> bool:
    """Есть ли в правилах локации хоть что-то, что зависит от тега существа."""
    if isinstance(node, dict):
        return any((key in ("has_tag", "has_tag_any", "tags") and value) or _favours_tags(value) for key, value in node.items())
    return isinstance(node, list) and any(map(_favours_tags, node))


def check_location(data: Any, names: Names) -> list[str]:
    problems = _check_keys(data, _LOCATION_KEYS)
    if not isinstance(data, dict):
        return problems
    if data.get("tier") not in (1, 2, 3):
        problems.append("tier: 1, 2 или 3")
    if not _favours_tags(data):
        problems.append("нужен бонус для существ с определёнными тегами: он есть у каждой локации")
    for number, trait in enumerate(_listed(data, "traits"), 1):
        found = _check_keys(trait, _TRAIT_KEYS)
        if isinstance(trait, dict):
            for key in ("tags", "except_tags"):
                found += [f"{key}: нет тега «{tag}»" for tag in _listed(trait, key) if tag not in names.tags]
            for key in ("immune", "heals_from", "always"):
                found += _check_statuses(trait, key, names)
            if type(trait.get("max_hp_percent", 0)) is not int:
                found.append("max_hp_percent должно быть целым числом")
        problems += [f"черта {number}: {text}" for text in found]
    return problems + check_blocks(data, names)
