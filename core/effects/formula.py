"""Величины в эффектах: число, доля или выражение от счётчика.

5                         ровно 5
"1% max_hp"               доля максимального здоровья цели
"1% max_hp * stacks"      то же за каждый стак
"15% event_amount"        доля величины события: урона, лечения
"50% max_stamina"         доля максимальной стамины цели
"100% block"              доля нынешней Защиты цели
"= consumed_stacks * 2"   выражение от одной переменной
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

# Переменные и как назвать их игроку
VARIABLES = {
    "consumed_stacks": "снятые стаки",
    "stacks": "стаки статуса",
    "event_amount": "величина события",
}
_SHARES = {"max_hp": "макс. здоровья", "max_stamina": "макс. стамины", "block": "от Защиты", "event_amount": "от величины события"}
_SHARE = re.compile(rf"(\d+)% ({'|'.join(_SHARES)})( \* stacks)?")
_EXPRESSION = re.compile(rf"= *({'|'.join(VARIABLES)})(?: *([*+-]) *(\d+))?")


def is_amount(value: Any) -> bool:
    if isinstance(value, str):
        return bool(_SHARE.fullmatch(value) or _EXPRESSION.fullmatch(value))
    return type(value) is int and value >= 0


def evaluate(value: int | str, variables: Mapping[str, float]) -> float:
    """Точное значение, без округления. variables: всё, что есть в _SHARES и VARIABLES."""
    if not isinstance(value, str):
        return value
    share = _SHARE.fullmatch(value)
    if share:
        return int(share[1]) * variables[share[2]] * (variables["stacks"] if share[3] else 1) / 100
    expression = _EXPRESSION.fullmatch(value)
    if not expression:
        raise ValueError(f"непонятная величина «{value}»")
    name, operator, number = expression.groups()
    base = variables[name]
    if operator == "*":
        return base * int(number)
    if operator:
        return base + int(operator + number)
    return base


def spell(value: Any) -> str:
    """Величина словами для текста карты."""
    if not isinstance(value, str):
        return str(value)
    share = _SHARE.fullmatch(value)
    if share:
        return f"{share[1]}% {_SHARES[share[2]]}" + (" за стак" if share[3] else "")
    text = value.removeprefix("=").strip().replace("*", "×")
    for name, label in VARIABLES.items():
        text = text.replace(name, label)
    return text
