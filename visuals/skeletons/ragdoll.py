"""Падение тела: кости становятся связанными точками и оседают на землю (интегрирование Верле)."""

from __future__ import annotations

import math

from visuals.skeletons.rig import Joint, Rig

_GRAVITY = 900.0  # единиц скелета за секунду²; рост человека около 190
_STEP = 1 / 120
_PASSES = 8
_THICKNESS = 8.0
_CALM = 0.6  # секунд почти без движения, и тело засыпает


def _turn(angle: float, middle: float) -> float:
    """Тот же угол, но в ближайшем обороте к middle."""
    return (angle - middle + 180) % 360 - 180 + middle


class _Point:
    __slots__ = ("old_x", "old_y", "x", "y")

    def __init__(self, x: float, y: float, speed_x: float, speed_y: float):
        self.x, self.y = x, y
        self.old_x, self.old_y = x - speed_x * _STEP, y - speed_y * _STEP


class Ragdoll:
    def __init__(self, rig: Rig, joints: dict[str, Joint], force: float = 1.0):
        """Начинает с позы joints. force — сила последнего удара, он толкает тело назад."""
        self._rig = rig
        self._ends: dict[str, tuple[_Point, _Point]] = {}
        self._links: list[tuple[_Point, _Point, float]] = []
        self._limits: dict[str, tuple[float, float]] = {}
        self._pending = 0.0
        self._still = 0.0
        for bone in rig.bones.values():
            start, end = joints[bone.name][:2], joints[bone.name].at(0, bone.length)
            parent = None if bone.drops or not bone.parent else self._ends[bone.parent]
            # Крепление точно на конце родителя — общий сустав, иначе жёсткий треугольник.
            shared = parent is not None and bone.at[0] == 0 and math.isclose(bone.at[1], rig.bones[bone.parent].length)
            first = parent[1] if shared else self._point(start, force)
            last = self._point(end, force)
            self._ends[bone.name] = first, last
            self._links.append((first, last, bone.length))
            if parent:
                # Удар мог застать тело в позе за пределами limits: тогда она и есть предел.
                low, high = bone.limits
                angle = _turn(joints[bone.name].angle - joints[bone.parent].angle, (low + high) / 2)
                self._limits[bone.name] = min(low, angle), max(high, angle)
                if not shared:
                    self._links += [(first, other, math.hypot(first.x - other.x, first.y - other.y)) for other in parent]

    def _point(self, pos: tuple[float, float], force: float) -> _Point:
        height = pos[1] / 180  # голову и грудь отбрасывает сильнее, чем ноги
        return _Point(*pos, -150 * force * height, 40 * force * height)

    @property
    def asleep(self) -> bool:
        return self._still >= _CALM

    def update(self, dt: float) -> None:
        self._pending = min(self._pending + dt, 0.1)
        while self._pending >= _STEP and not self.asleep:
            self._pending -= _STEP
            self._advance()

    def _advance(self) -> None:
        points = {id(point): point for ends in self._ends.values() for point in ends}.values()
        fastest = 0.0
        for point in points:
            speed_x, speed_y = (point.x - point.old_x) * 0.995, (point.y - point.old_y) * 0.995
            if point.y <= _THICKNESS + 0.5:
                speed_x *= 0.86  # трение о землю
            point.old_x, point.old_y = point.x, point.y
            point.x += speed_x
            point.y += speed_y - _GRAVITY * _STEP**2
        for _ in range(_PASSES):
            for a, b, length in self._links:
                dx, dy = b.x - a.x, b.y - a.y
                gap = math.hypot(dx, dy) or 0.001
                shift = (gap - length) / gap / 2
                a.x += dx * shift
                a.y += dy * shift
                b.x -= dx * shift
                b.y -= dy * shift
            for name in self._limits:
                self._bend(name)
            for point in points:
                point.y = max(point.y, _THICKNESS)
        for point in points:
            fastest = max(fastest, abs(point.x - point.old_x), abs(point.y - point.old_y))
        self._still = self._still + _STEP if fastest < 0.12 else 0.0

    def _bend(self, name: str) -> None:
        """Не даёт суставу вывернуться: крутит кость и родителя навстречу друг другу.

        Обе пары точек расходятся поровну, поэтому сустав не добавляет телу скорости.
        """
        first, last = self._ends[name]
        base_a, base_b = self._ends[self._rig.bones[name].parent]
        base_x, base_y = base_b.x - base_a.x, base_b.y - base_a.y
        dx, dy = last.x - first.x, last.y - first.y
        low, high = self._limits[name]
        extra = _turn(math.degrees(math.atan2(dx, dy) - math.atan2(base_x, base_y)), (low + high) / 2)
        extra -= max(low, min(high, extra))
        if not extra:
            return
        length, base = dx * dx + dy * dy, base_x * base_x + base_y * base_y
        push = math.radians(extra) * 0.2 / (1 / length + 1 / base) / 2
        for a, b, x, y, square, sign in ((first, last, dx, dy, length, -1), (base_a, base_b, base_x, base_y, base, 1)):
            side_x, side_y = y * push / square * sign, -x * push / square * sign
            b.x += side_x
            b.y += side_y
            a.x -= side_x
            a.y -= side_y

    def joints(self) -> dict[str, Joint]:
        return {
            name: Joint(first.x, first.y, math.degrees(math.atan2(last.x - first.x, last.y - first.y)))
            for name, (first, last) in self._ends.items()
        }
