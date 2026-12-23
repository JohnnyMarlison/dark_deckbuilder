"""Проверка карты: все слова из словаря, все ссылки существуют."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from core.cards.card import Card
from core.effects import vocabulary as words
from core.effects.checks import ID_PATTERN, check_block, check_condition
from core.effects.rules import check_modifier

if TYPE_CHECKING:
    from core.data_loader.card_library import CardLibrary

MAX_NAME = 40
MAX_COST = 10


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)  # с ними карту нельзя сохранить
    warnings: list[str] = field(default_factory=list)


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
    if card.requires:
        errors += [f"requires: {problem}" for problem in check_condition(card.requires, library)]
    for modifier in card.modifiers:
        errors += [f"modifiers: {problem}" for problem in check_modifier(modifier, library)]
        if isinstance(modifier, dict) and modifier.get("what") != words.FLAT_MODIFIED:
            errors.append(f"modifiers: у карты меняется только {words.FLAT_MODIFIED}")
    if not card.effects:
        errors.append("Нет ни одного эффекта")
    for number, block in enumerate(card.effects, 1):
        place = f"Блок {number}: " if len(card.effects) > 1 else ""
        errors += [place + problem for problem in check_block(block, library)]
    return report
