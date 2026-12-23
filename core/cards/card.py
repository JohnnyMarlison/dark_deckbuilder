"""Карта: то, что хранится в одном файле data/**/cards/<id>.json."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field

_BLOCK_ORDER = ("trigger", "target", "condition", "actions", "limit", "priority")
_FIELDS = ("id", "name", "type", "cost", "pools", "description", "exhaust", "limit", "requires", "modifiers", "effects")


@dataclass
class Card:
    id: str = ""
    name: str = ""
    type: str = "attack"
    cost: int = 1
    pools: list[str] = field(default_factory=list)  # у кого карта есть в пуле
    description: str = ""  # пусто — текст собирается из эффектов
    exhaust: bool = False
    per_turn: int = 0  # 0 — играть можно сколько угодно раз за ход
    effects: list[dict] = field(default_factory=list)  # блоки языка эффектов
    requires: dict | None = None  # без этого условия карту не сыграть
    modifiers: list[dict] = field(default_factory=list)  # когда меняется цена самой карты
    extra: dict = field(default_factory=dict)  # незнакомые поля: сохраняем как есть

    @classmethod
    def from_dict(cls, data: dict) -> Card:
        """Не проверяет значения, это работа validator. Бросает ValueError, если это не карта."""
        if not isinstance(data, dict) or not isinstance(data.get("id"), str):
            raise ValueError("нет поля id")
        pools, effects, limit = data.get("pools", []), data.get("effects", []), data.get("limit", {})
        if not isinstance(pools, list) or not isinstance(effects, list) or not isinstance(limit, dict):
            raise ValueError("pools и effects должны быть списками, limit — объектом")
        for name in ("name", "type", "description"):
            if not isinstance(data.get(name, ""), str):
                raise ValueError(f"{name} должно быть строкой")
        if not isinstance(data.get("requires", {}), dict) or not isinstance(data.get("modifiers", []), list):
            raise ValueError("requires должно быть объектом, modifiers — списком")
        for block in effects:
            actions = block.get("actions") if isinstance(block, dict) else None
            if not isinstance(actions, list) or not all(isinstance(action, dict) for action in actions):
                raise ValueError("у каждого эффекта должен быть список actions")
        extra = {key: value for key, value in data.items() if key not in _FIELDS}
        return cls(
            id=data["id"],
            name=data.get("name", ""),
            type=data.get("type", ""),
            cost=data.get("cost", 0),
            pools=list(pools),
            description=data.get("description", ""),
            exhaust=data.get("exhaust", False),
            per_turn=limit.get("per_turn", 0),
            effects=deepcopy(effects),
            requires=deepcopy(data.get("requires")),
            modifiers=deepcopy(data.get("modifiers", [])),
            extra=deepcopy(extra),
        )

    @property
    def elements(self) -> set[str]:
        """Какие сферы Призмы заряжает карта."""
        return {action["element"] for block in self.effects for action in block["actions"] if action.get("type") == "charge_orb"}

    def to_dict(self) -> dict:
        data: dict = {"id": self.id, "name": self.name, "type": self.type, "cost": self.cost, "pools": list(self.pools)}
        if self.description:
            data["description"] = self.description
        if self.exhaust:
            data["exhaust"] = True
        if self.per_turn:
            data["limit"] = {"per_turn": self.per_turn}
        if self.requires:
            data["requires"] = self.requires
        if self.modifiers:
            data["modifiers"] = self.modifiers
        # Порядок полей постоянный: правка в редакторе не перемешивает файл.
        effects = [{key: block[key] for key in (*_BLOCK_ORDER, *block) if key in block} for block in self.effects]
        return deepcopy({**data, "effects": effects, **self.extra})
