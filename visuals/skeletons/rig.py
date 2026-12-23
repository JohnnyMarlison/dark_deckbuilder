"""Скелет: дерево костей, поза и положение каждой кости.

Существо смотрит вправо, начало координат — земля под ним, x растёт вправо, y — вверх.
Угол 0 — кость направлена вверх, растёт по часовой стрелке. В экранные пиксели и отражение
для врагов всё переводит visuals.sprites.puppet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import NamedTuple

Point = tuple[float, float]


class Joint(NamedTuple):
    """Где кость начинается и куда направлена."""

    x: float
    y: float
    angle: float

    def at(self, side: float, along: float) -> Point:
        """Точка в системе координат кости: side вправо от неё, along вдоль."""
        turn = math.radians(self.angle)
        sin, cos = math.sin(turn), math.cos(turn)
        return self.x + side * cos + along * sin, self.y - side * sin + along * cos


@dataclass(frozen=True)
class Bone:
    name: str
    parent: str | None
    length: float
    angle: float  # относительно родителя
    at: Point  # где крепится к родителю: (вбок, вдоль)
    limits: tuple[float, float]  # насколько сгибается падающее тело
    drops: bool  # выпадает из руки при смерти


@dataclass
class Pose:
    """Отклонения от стойки. Позы складываются: дыхание + удар + отдача."""

    angles: dict[str, float] = field(default_factory=dict)
    root: Point = (0.0, 0.0)
    feet: dict[str, Point] = field(default_factory=dict)
    dash: float = 0.0  # 1 — существо добежало до противника

    def add(self, other: Pose, weight: float = 1.0) -> None:
        for name, angle in other.angles.items():
            self.angles[name] = self.angles.get(name, 0.0) + angle * weight
        self.root = self.root[0] + other.root[0] * weight, self.root[1] + other.root[1] * weight
        for name, (x, y) in other.feet.items():
            old = self.feet.get(name, (0.0, 0.0))
            self.feet[name] = old[0] + x * weight, old[1] + y * weight
        self.dash += other.dash * weight


class Rig:
    """Архетип из data/sprite_skeletons/ с пропорциями конкретного существа."""

    def __init__(self, archetype: dict, lengths: dict[str, float] | None = None):
        lengths = lengths or {}
        self.bones: dict[str, Bone] = {}
        for data in archetype["bones"]:
            name, parent = data["name"], self.bones.get(data.get("parent"))
            scale, grown = lengths.get(name, 1.0), lengths.get(parent.name, 1.0) if parent else 1.0
            side, along = data.get("at", (0, parent.length / grown if parent else 0))
            self.bones[name] = Bone(
                name, parent.name if parent else None, data["length"] * scale, data["angle"],
                (side, along * grown), tuple(data.get("limits", (-180, 180))), data.get("drops", False),
            )  # fmt: skip
        self.root = next(iter(self.bones.values()))
        self.draw_order: list[str] = archetype["draw_order"]
        self.legs: list[dict] = archetype["legs"]
        # Короткие ноги опускают всё тело.
        leg = self.legs[0]
        used = self.bones[leg["upper"]].length + self.bones[leg["lower"]].length
        full = sum(bone["length"] for bone in archetype["bones"] if bone["name"] in (leg["upper"], leg["lower"]))
        self.height = self.root.at[1] - (full - used)

    def place(self, pose: Pose) -> dict[str, Joint]:
        """Положение всех костей. Ступни стоят на земле, колени сгибаются сами."""
        joints = {self.root.name: Joint(self.root.at[0] + pose.root[0], self.height + pose.root[1], pose.angles.get(self.root.name, 0.0))}
        for bone in self.bones.values():
            if bone.parent:
                parent = joints[bone.parent]
                angle = parent.angle + bone.angle + pose.angles.get(bone.name, 0.0)
                joints[bone.name] = Joint(*parent.at(*bone.at), angle)
        for leg in self.legs:
            self._stand(leg, pose, joints)
        return joints

    def _stand(self, leg: dict, pose: Pose, joints: dict[str, Joint]) -> None:
        """Ставит ступню на место и подбирает углы бедра и голени (обратная кинематика)."""
        step = pose.feet.get(leg["foot"], (0.0, 0.0))
        foot_x, foot_y = leg["stand"][0] + step[0], leg["stand"][1] + step[1]
        hip = joints[leg["upper"]]
        upper, lower = self.bones[leg["upper"]].length, self.bones[leg["lower"]].length
        dx, dy = foot_x - hip.x, foot_y - hip.y
        reach = min(max(math.hypot(dx, dy), abs(upper - lower) + 0.1), upper + lower - 0.1)
        aim = math.degrees(math.atan2(dx, dy))
        bend = math.degrees(math.acos((upper**2 + reach**2 - lower**2) / (2 * upper * reach)))
        thigh = Joint(hip.x, hip.y, aim - bend)  # колено смотрит вперёд
        knee = thigh.at(0, upper)
        ankle_x, ankle_y = hip.x + dx * reach / math.hypot(dx, dy), hip.y + dy * reach / math.hypot(dx, dy)
        shin = Joint(*knee, math.degrees(math.atan2(ankle_x - knee[0], ankle_y - knee[1])))
        joints[leg["upper"]], joints[leg["lower"]] = thigh, shin
        # Приподнятая ступня опускает носок.
        joints[leg["foot"]] = Joint(ankle_x, ankle_y, 90 + min(35.0, step[1] * 2.5) + pose.angles.get(leg["foot"], 0.0))
