"""Проверка карты: все слова из словаря, все ссылки существуют."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from core.cards import vocabulary as words
from core.cards.card import Card

if TYPE_CHECKING:
    from core.data_loader.card_library import CardLibrary

ID_PATTERN = re.compile(r"[a-z][a-z0-9_]*")
MAX_NAME = 40
MAX_COST = 10
_FORMULA = re.compile(r"\d+% max_hp|= *[a-z_]+( *[*+-] *\d+)?")
_COMMON_ACTION_KEYS = {"type", "target", "on_success", "ignore_block"}
_TARGET_KEYS = {"selector", "exclude_self", "filter", "count"}
_LIMITS = {"per_turn", "per_battle", "per_phase", "charges"}
_BLOCK_KEYS = {"trigger", "target", "condition", "actions", "limit", "priority"}


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)  # с ними карту нельзя сохранить
    warnings: list[str] = field(default_factory=list)


def is_amount(value: Any) -> bool:
    """Целое число или формула: «1% max_hp», «= consumed_stacks * 2»."""
    if isinstance(value, str):
        return bool(_FORMULA.fullmatch(value))
    return type(value) is int and value >= 0


def validate(card: Card, library: CardLibrary) -> Report:
    report = Report()
    errors = report.errors
    if not isinstance(card.name, str) or not card.name.strip():
        errors.append("Нет названия")
    elif len(card.name) > MAX_NAME:
        errors.append(f"Название длиннее {MAX_NAME} букв")
    if not ID_PATTERN.fullmatch(card.id):
        errors.append("id: латинские буквы, цифры и _, первая — буква")
    if card.type not in dict(words.CARD_TYPES):
        errors.append(f"Неизвестный тип карты «{card.type}»")
    if type(card.cost) is not int or not 0 <= card.cost <= MAX_COST:
        errors.append(f"Стоимость должна быть от 0 до {MAX_COST}")
    if type(card.per_turn) is not int or card.per_turn < 0:
        errors.append("Лимит за ход должен быть целым числом")
    errors += [f"Нет владельца «{pool}»" for pool in card.pools if pool not in library.owners]
    twin = next((other for other in library.cards.values() if other.name == card.name and other.id != card.id), None)
    if twin and card.name:
        report.warnings.append(f"Такое же название у карты {twin.id}")
    if not card.pools:
        report.warnings.append("Карты нет ни в одном пуле: игрок её не встретит")
    if not card.effects:
        errors.append("Нет ни одного эффекта")
    for number, block in enumerate(card.effects, 1):
        place = f"Блок {number}: " if len(card.effects) > 1 else ""
        errors += [place + problem for problem in _check_block(block, library)]
    return report


def _check_block(block: Any, library: CardLibrary) -> list[str]:
    if not isinstance(block, dict):
        return ["эффект должен быть объектом"]
    problems = [f"неизвестное поле «{key}»" for key in block if key not in _BLOCK_KEYS]
    if block.get("trigger") not in dict(words.TRIGGERS):
        problems.append(f"неизвестный триггер «{block.get('trigger')}»")
    if "target" in block:
        problems += _check_target(block["target"], library)
    if "condition" in block:
        problems += _check_condition(block["condition"], library)
    limit = block.get("limit", {})
    if not isinstance(limit, dict) or not set(limit) <= _LIMITS or not all(_is_count(value) for value in limit.values()):
        problems.append(f"limit: нужны целые числа от 1 в полях {', '.join(sorted(_LIMITS))}")
    if type(block.get("priority", 0)) is not int:
        problems.append("priority должен быть целым числом")
    actions = block.get("actions")
    if not isinstance(actions, list) or not actions:
        return [*problems, "нет действий"]
    rolled = False
    for action in actions:
        problems += _check_action(action, library)
        if isinstance(action, dict):
            if action.get("on_success") and not rolled:
                problems.append("«при удаче» стоит раньше броска")
            rolled = rolled or action.get("type") == "roll"
    return problems


def _check_action(action: Any, library: CardLibrary) -> list[str]:
    spec = words.ACTIONS.get(action.get("type")) if isinstance(action, dict) else None
    if spec is None:
        return [f"неизвестное действие «{action.get('type') if isinstance(action, dict) else action}»"]
    problems = _check_params(action, spec, library, _COMMON_ACTION_KEYS)
    if "target" in action:
        problems += _check_target(action["target"], library)
    if action["type"] == "deal_damage" and action.get("amount") == 0 and not action.get("bonus"):
        problems.append("урон равен 0")
    return [f"«{spec.label}»: {problem}" for problem in problems]


def _is_count(value: Any) -> bool:
    return type(value) is int and value >= 1


def _check_target(target: Any, library: CardLibrary) -> list[str]:
    if not isinstance(target, dict) or target.get("selector") not in dict(words.CREATURES):
        return [f"неизвестная цель «{target.get('selector') if isinstance(target, dict) else target}»"]
    problems = [f"неизвестное поле цели «{key}»" for key in target if key not in _TARGET_KEYS]
    if type(target.get("exclude_self", False)) is not bool:
        problems.append("exclude_self должно быть true или false")
    if not _is_count(target.get("count", 1)):
        problems.append("count цели должен быть целым числом от 1")
    if "filter" in target:
        tags = words.filter_tags(target["filter"])
        problems += [f"нет тега «{tag}»" for tag in tags if tag not in library.tags]
        if not tags:
            problems.append("filter цели: нужен has_tag или has_tag_any")
    return problems


def _check_condition(condition: Any, library: CardLibrary) -> list[str]:
    if not isinstance(condition, dict) or not condition:
        return ["условие должно быть объектом"]
    if len(condition) == 1:
        (key, inner), *_ = condition.items()
        if key == "not":
            return _check_condition(inner, library)
        if key in ("all", "any"):
            if not isinstance(inner, list) or not inner:
                return [f"условие {key} должно быть непустым списком"]
            return [problem for part in inner for problem in _check_condition(part, library)]
    kind = words.condition_kind(condition)
    if kind is None:
        return [f"неизвестное условие «{', '.join(condition)}»"]
    spec = words.CONDITIONS[kind]
    return [f"условие «{spec.label}»: {problem}" for problem in _check_params(condition, spec, library, set())]


def _check_params(data: dict, spec: words.ActionSpec, library: CardLibrary, common: set[str]) -> list[str]:
    known = {param.name for param in spec.params} | common
    problems = [f"неизвестное поле «{key}»" for key in data if key not in known]
    for param in spec.params:
        if param.name in data:
            problem = _check_value(param, data[param.name], library)
            if problem:
                problems.append(problem)
        elif not param.optional:
            problems.append(f"не задано «{param.label or param.name}»")
    return problems


def _check_value(param: words.Param, value: Any, library: CardLibrary) -> str | None:
    kind, label = param.kind, param.label
    if kind == "compare":
        prefix, _, number = str(value).rpartition(" ")
        value = int(number) if prefix == param.prefix and number.isdecimal() else None
        kind = "int"
    elif kind == "chance":
        value = round(value * 100) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
        kind = "int"
    if kind == "int":
        if type(value) is not int or not param.minimum <= value <= param.maximum:
            return f"«{label}» должно быть от {param.minimum} до {param.maximum}"
    elif kind == "amount":
        if not is_amount(value):
            return f"«{label}»: нужно число или формула, а не «{value}»"
    elif kind == "flag":
        if type(value) is not bool:
            return f"«{label}» должно быть true или false"
    elif kind == "always":
        if value is not True:
            return f"«{param.name}» должно быть true"
    elif kind == "choice":
        if value not in dict(param.options):
            return f"«{label}»: неизвестное значение «{value}»"
    elif kind == "bonus":
        if (
            not isinstance(value, dict)
            or set(value) != {"stat", "mult"}
            or value["stat"] not in dict(param.options)
            or isinstance(value["mult"], bool)
            or not isinstance(value["mult"], (int, float))
            or value["mult"] <= 0
        ):
            return f"«{label}»: нужны stat из словаря и mult больше 0"
    elif kind == "text":
        if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
            return f"«{label}» не заполнено (латиница, цифры и _)"
    elif kind in ("status", "removable_status"):
        cleanse = kind == "removable_status" and value in dict(words.CLEANSE)
        if not cleanse and value not in library.statuses:
            return f"нет статуса «{value}»"
    elif kind == "tag":
        if value not in library.tags:
            return f"нет тега «{value}»"
    elif kind == "card" and value not in library.cards:
        return f"нет карты «{value}»" if value else "не выбрана карта"
    return None
