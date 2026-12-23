"""Клипы движений: дыхание в стойке, удар, заклинание, реакции на урон и блок."""

from __future__ import annotations

import math
from collections.abc import Callable

from visuals.skeletons.rig import Point, Pose

_FADE = 0.12  # за сколько секунд новое движение вытесняет прежнее


def _mix(a: float, b: float, part: float) -> float:
    return a + (b - a) * part


class Clip:
    """Ключевые позы с плавным переходом между ними."""

    def __init__(self, data: dict):
        self.loop: bool = data.get("loop", False)
        self.impact: float = data.get("impact", 0.0)  # когда удар достигает цели
        self._keys = [
            (key["t"], Pose(dict(key.get("pose", {})), tuple(key.get("root", (0, 0))), _feet(key), key.get("dash", 0.0)))
            for key in data["keys"]
        ]
        self.duration: float = self._keys[-1][0]

    def pose(self, time: float) -> Pose:
        time = time % self.duration if self.loop else min(time, self.duration)
        index = max(i for i, (start, _) in enumerate(self._keys) if start <= time)
        start, a = self._keys[index]
        if index == len(self._keys) - 1:
            return a
        end, b = self._keys[index + 1]
        part = (time - start) / (end - start)
        part = part * part * (3 - 2 * part)
        angles = {name: _mix(a.angles.get(name, 0.0), b.angles.get(name, 0.0), part) for name in a.angles.keys() | b.angles.keys()}
        feet = {name: _between(a.feet.get(name, (0.0, 0.0)), b.feet.get(name, (0.0, 0.0)), part) for name in a.feet.keys() | b.feet.keys()}
        return Pose(angles, _between(a.root, b.root, part), feet, _mix(a.dash, b.dash, part))


def _feet(key: dict) -> dict[str, Point]:
    return {name: tuple(step) for name, step in key.get("feet", {}).items()}


def _between(a: Point, b: Point, part: float) -> Point:
    return _mix(a[0], b[0], part), _mix(a[1], b[1], part)


class Animator:
    """Стойка с дыханием, поверх неё одно движение и пружинящая отдача от ударов."""

    def __init__(self, clips: dict[str, dict]):
        self.clips = {name: Clip(data) for name, data in clips.items()}
        self.wounded = False  # раненый дышит чаще и тяжелее
        self._breath = 0.0
        self._clip: Clip | None = None
        self._time = 0.0
        self._strength = 1.0
        self._on_impact: Callable[[], None] | None = None
        self._leaving: Pose | None = None  # поза, из которой нас вырвало новое движение
        self._recoil = 0.0
        self._recoil_speed = 0.0

    @property
    def busy(self) -> bool:
        return self._clip is not None

    def play(self, name: str, strength: float = 1.0, on_impact: Callable[[], None] | None = None) -> None:
        """Начинает движение. on_impact вызывается один раз, когда удар достигает цели."""
        self._leaving = self._action_pose() if self._clip else None
        self._fire()
        self._clip, self._time, self._strength, self._on_impact = self.clips[name], 0.0, strength, on_impact

    def push(self, force: float) -> None:
        """Толчок назад: чем сильнее удар, тем дальше качнёт."""
        self._recoil_speed -= force

    def update(self, dt: float) -> None:
        self._breath += dt * (1.7 if self.wounded else 1.0)
        # Затухающая пружина. Мелкие шаги, чтобы на 30 FPS она не разболталась.
        for _ in range(max(1, math.ceil(dt * 120))):
            step = dt / max(1, math.ceil(dt * 120))
            self._recoil_speed += (-190.0 * self._recoil - 15.0 * self._recoil_speed) * step
            self._recoil += self._recoil_speed * step
        if self._clip:
            self._time += dt
            if self._time >= self._clip.impact:
                self._fire()
            if self._time >= self._clip.duration:
                self._clip = self._leaving = None

    def _fire(self) -> None:
        callback, self._on_impact = self._on_impact, None
        if callback:
            callback()

    def _action_pose(self) -> Pose:
        pose = Pose()
        pose.add(self._clip.pose(self._time), self._strength)
        if self._leaving and self._time < _FADE:
            pose.add(self._leaving, 1 - self._time / _FADE)
        return pose

    def pose(self) -> Pose:
        pose = Pose()
        pose.add(self.clips["idle"].pose(self._breath), (1.8 if self.wounded else 1.0) * (0.35 if self._clip else 1.0))
        if self.wounded:
            pose.add(Pose({"spine": 7, "chest": 6, "head": 8}, (0, -3)))
        if self._clip:
            pose.add(self._action_pose())
        lean = max(-1.4, min(1.4, self._recoil))
        pose.add(Pose({"spine": 7 * lean, "chest": 6 * lean, "head": -6 * lean, "cape": 12 * lean}, (7 * lean, 0)))
        return pose
