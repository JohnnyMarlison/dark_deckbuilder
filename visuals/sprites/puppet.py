"""Существо на экране: скелет, облик, движения и падение после смерти."""

from __future__ import annotations

import math
from collections.abc import Callable
from functools import lru_cache

import pygame

from visuals.skeletons.animator import Animator
from visuals.skeletons.ragdoll import Ragdoll
from visuals.skeletons.rig import Joint, Point, Pose, Rig
from visuals.sprites.sketch import Part, Sketch
from visuals.sprites.skins import SKINS

_FLASH = 0.16  # секунд существо светится после удара


_drawn: dict[tuple[str, float, bool], dict[str, Part]] = {}  # облики рисуются один раз на размер и сторону


def _parts(creature_id: str, rig: Rig, scale: float, mirrored: bool) -> dict[str, Part]:
    key = creature_id, scale, mirrored
    if key not in _drawn:
        if mirrored:
            _drawn[key] = {name: _flip(part) for name, part in _parts(creature_id, rig, scale, False).items()}
        else:
            stance, brushes = rig.place(Pose()), {}

            def draw(bone: str) -> Sketch:
                if bone not in brushes:
                    brushes[bone] = Sketch(scale, stance[bone].angle)
                return brushes[bone]

            SKINS[creature_id].paint(draw)
            _drawn[key] = {name: brush.finish() for name, brush in brushes.items()}
    return _drawn[key]


def _flip(part: Part) -> Part:
    return Part(pygame.transform.flip(part.image, True, False), (part.image.get_width() - part.pivot[0], part.pivot[1]))


class Puppet:
    def __init__(self, creature_id: str, archetype: dict, scale: float, mirrored: bool = False):
        self.skin = SKINS[creature_id]
        self.rig = Rig(archetype, self.skin.lengths)
        self.animator = Animator(archetype["clips"])
        self.scale = scale = scale * self.skin.size
        self.mirrored = mirrored  # враги стоят справа и смотрят влево
        self.reach = 0.0  # сколько пикселей пробегает при ударе
        self.ragdoll: Ragdoll | None = None
        self._flash = 0.0
        self._flash_color = (255, 255, 255)
        self._parts = _parts(creature_id, self.rig, scale, mirrored)

    # --- движения ---

    def attack(self, on_impact: Callable[[], None]) -> None:
        self.animator.play("attack", on_impact=on_impact)

    def cast(self, on_impact: Callable[[], None]) -> None:
        self.animator.play("cast", on_impact=on_impact)

    def hurt(self, share: float) -> None:
        """share — какую долю здоровья снял удар: от неё зависит размах."""
        strength = min(1.5, 0.6 + share * 4)
        if not self.ragdoll:
            self.animator.play("hit", strength)
            self.animator.push(9 * strength)
        self.flash((255, 236, 220))

    def guard(self) -> None:
        if not self.ragdoll:
            self.animator.play("block")
            self.animator.push(5)
        self.flash((150, 180, 225))

    def flash(self, color: tuple[int, int, int]) -> None:
        self._flash, self._flash_color = _FLASH, color

    def die(self, share: float = 0.2) -> None:
        """share — доля здоровья, снятая последним ударом: слабый роняет на месте, сильный отбрасывает."""
        if not self.ragdoll:
            self.ragdoll = Ragdoll(self.rig, self.rig.place(self.animator.pose()), min(1.8, 1.2 + share))

    def settle(self) -> None:
        """Сразу укладывает упавшее тело: для игры без анимаций."""
        for _ in range(600):
            if self.ragdoll and not self.ragdoll.asleep:
                self.ragdoll.update(1 / 60)

    def revive(self) -> None:
        self.ragdoll = None

    @property
    def busy(self) -> bool:
        return self.animator.busy or bool(self.ragdoll and not self.ragdoll.asleep)

    def update(self, dt: float) -> None:
        self._flash = max(0.0, self._flash - dt)
        if self.ragdoll:
            self.ragdoll.update(dt)
        else:
            self.animator.update(dt)

    # --- рисование ---

    def _joints(self) -> tuple[dict[str, Joint], float]:
        """Кости и насколько существо выбежало вперёд."""
        if self.ragdoll:
            return self.ragdoll.joints(), 0.0
        pose = self.animator.pose()
        return self.rig.place(pose), pose.dash

    def screen(self, ground: Point, point: Point) -> Point:
        """Точка скелета в пикселях экрана."""
        side = -1 if self.mirrored else 1
        return ground[0] + side * point[0] * self.scale, ground[1] - point[1] * self.scale

    def spot(self, ground: Point, bone: str, along: float = 0.5) -> Point:
        """Где на экране середина кости: оттуда летят частицы и числа."""
        joints, dash = self._joints()
        x, y = self.screen(ground, joints[bone].at(0, self.rig.bones[bone].length * along))
        return x + (-1 if self.mirrored else 1) * dash * self.reach, y

    def draw(self, surface: pygame.Surface, ground: Point) -> None:
        joints, dash = self._joints()
        ground = ground[0] + (-1 if self.mirrored else 1) * dash * self.reach, ground[1]
        self._draw_shadow(surface, ground, joints)
        for name in self.rig.draw_order:
            part = self._parts.get(name)
            if part:
                self._draw_part(surface, ground, joints[name], part)

    def _draw_part(self, surface: pygame.Surface, ground: Point, joint: Joint, part: Part) -> None:
        angle = joint.angle if self.mirrored else -joint.angle
        image = pygame.transform.rotozoom(part.image, angle, 1)
        if self._flash:
            share = self._flash / _FLASH * 0.6
            image.fill(tuple(round(channel * share) for channel in self._flash_color), special_flags=pygame.BLEND_RGB_ADD)
        # rotozoom крутит вокруг центра картинки, а нам нужно начало кости.
        width, height = part.image.get_size()
        offset = pygame.Vector2(part.pivot[0] - width / 2, part.pivot[1] - height / 2).rotate(-angle)
        x, y = self.screen(ground, joint[:2])
        surface.blit(image, (round(x - offset.x - image.get_width() / 2), round(y - offset.y - image.get_height() / 2)))

    def _draw_shadow(self, surface: pygame.Surface, ground: Point, joints: dict[str, Joint]) -> None:
        xs = [joint.x for name, joint in joints.items() if name not in ("weapon", "offhand", "cape")]
        left, right = self.screen(ground, (min(xs), 0))[0], self.screen(ground, (max(xs), 0))[0]
        width = math.ceil((abs(right - left) + 60 * self.scale) / 8) * 8
        image = _shadow(width, round(26 * self.scale))
        surface.blit(image, image.get_rect(center=(round((left + right) / 2), round(ground[1] - 2 * self.scale))))


@lru_cache(maxsize=64)
def _shadow(width: int, height: int) -> pygame.Surface:
    small = pygame.Surface((64, 16), pygame.SRCALPHA)
    for ring in range(8):
        pygame.draw.ellipse(small, (0, 0, 0, 22 * (ring + 1)), (ring * 4, ring, 64 - ring * 8, 16 - ring * 2))
    return pygame.transform.smoothscale(small, (width, height))
