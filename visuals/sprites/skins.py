"""Облики существ на скелете humanoid. Рисунок и палитра перенесены из legacy/visuals/sprites/.

Функция облика рисует все части тела: draw(имя кости) возвращает кисть этой кости.
Напоминание о координатах: у кости, которая смотрит вниз (руки, ноги), перёд — это
отрицательное «вбок», а у ступни отрицательное «вбок» — это верх.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from engine.theme import Color
from visuals.sprites.sketch import INK, Sketch

Brushes = Callable[[str], Sketch]


@dataclass(frozen=True)
class Skin:
    paint: Callable[[Brushes], None]
    lengths: dict[str, float] = field(default_factory=dict)  # пропорции относительно архетипа
    blood: Color = (150, 28, 26)  # цвет частиц при ранении


def _both(draw: Brushes, bone: str, paint: Callable[[Sketch, bool], None]) -> None:
    """Рисует парную часть. Второй аргумент — дальняя ли она: дальняя темнее."""
    for side in ("far", "near"):
        paint(draw(f"{bone}_{side}"), side == "far")


def _dim(color: Color, far: bool) -> Color:
    return tuple(round(channel * 0.68) for channel in color) if far else color


# --- Воин: индиговое сюрко с серебряным орлом, топхельм, меч и щит ---

_INDIGO, _INDIGO_DARK, _INDIGO_LIGHT = (72, 74, 108), (40, 42, 66), (96, 100, 138)
_STEEL, _STEEL_DARK, _MAIL = (140, 147, 158), (84, 90, 101), (78, 82, 92)
_LEATHER, _SILVER = (78, 58, 44), (214, 220, 230)


def _eagle(brush: Sketch, x: float, y: float, size: float) -> None:
    """Серебряный орёл с раскинутыми крыльями, голова смотрит вперёд."""

    def at(*points):
        return [(x + side * size, y + along * size) for side, along in points]

    for side in (-1, 1):
        wing = at((side * 1, 3), (side * 5, 7), (side * 10, 8), (side * 9.4, 3), (side * 8, 0), (side * 6.6, -3), (side * 1.4, -2))
        brush.shape(wing, _SILVER, relief=0, ink=0)
    brush.shape(at((-2, 4), (2, 4), (2, -3), (4, -9), (0, -7), (-4, -9), (-2, -3)), _SILVER, relief=0, ink=0)
    brush.shape(at((-1.6, 5), (0, 8.6), (2, 8), (4.4, 6.6), (1.8, 5.4)), _SILVER, relief=0, ink=0)


def _paint_warrior(draw: Brushes) -> None:
    cape = draw("cape")
    cape.shape(
        [(-9, -4), (10, -4), (15, 30), (19, 66), (11, 80), (4, 73), (-3, 82), (-10, 74), (-18, 79), (-17, 44)], _INDIGO_DARK, relief=5
    )
    for x, bottom in ((-8, 70), (3, 68), (10, 72)):
        cape.line([(x * 0.4, 12), (x, bottom)], (28, 29, 47), 1.4)

    def thigh(brush, far):
        brush.shape([(-9, -4), (9, -4), (7, 43), (-7, 43)], _dim(_MAIL, far))
        for row in range(4, 40, 5):
            brush.line([(-6, row), (6, row + 1)], _dim(_STEEL_DARK, True), 0.9)

    def shin(brush, far):
        brush.shape([(-6, -2), (6, -2), (8, 13), (5, 41), (-5, 41), (-7, 14)], _dim(_STEEL, far))
        brush.line([(-3, 8), (-2, 38)], _dim((190, 196, 206), far), 1.1)
        brush.ellipse((-1.5, 0), (8, 7.5), _dim(_STEEL, far))

    def foot(brush, far):
        brush.shape([(-6, -6), (6.5, -7), (6.5, 24), (3, 24), (-3, 11)], _dim(_STEEL_DARK, far), relief=2)
        for along in (6, 12, 17):
            brush.line([(-3 + along * 0.15, along), (6, along)], INK, 0.9)

    def arm(brush, far):
        brush.shape([(-6, 0), (6, 0), (5.5, 31), (-5.5, 31)], _dim(_MAIL, far))
        for index, (along, wide) in enumerate(((13, 9.5), (6, 11.5), (-2, 12.5))):
            plate = [(-wide, along + 3), (-wide * 0.8, along - 8), (0, along - 11 + index), (wide * 0.8, along - 8), (wide, along + 3)]
            brush.shape(plate, _dim(_STEEL, far), relief=2)

    def forearm(brush, far):
        brush.shape([(-5.5, -1), (5.5, -1), (7, 8), (5, 28), (-5, 28), (-7, 8)], _dim(_STEEL, far))
        brush.line([(-6, 21), (6, 21)], INK, 0.9)
        brush.ellipse((0, 0), (7, 6.5), _dim(_STEEL, far))

    def hand(brush, far):
        brush.shape([(-6, -2), (6, -2), (6.5, 6), (3.5, 12), (-4.5, 12), (-6.5, 5)], _dim(_STEEL_DARK, far), relief=2)

    for bone, paint in (("thigh", thigh), ("shin", shin), ("foot", foot), ("arm", arm), ("forearm", forearm), ("hand", hand)):
        _both(draw, bone, paint)

    draw("spine").shape([(-13, -6), (13, -6), (15, 30), (-14, 30)], _INDIGO, relief=5)
    hips = draw("hips")
    hips.shape([(-13, 14), (0, 16), (0, -24), (-7, -37), (-17, -31), (-20, -22)], _INDIGO, relief=5)
    hips.shape([(-2, 16), (13, 14), (20, -20), (15, -34), (4, -28), (-1, -20)], _INDIGO, relief=5)
    _eagle(hips, -10, -16, 0.72)
    _eagle(hips, 9.5, -16, 0.72)
    hips.shape([(-14.5, 17), (14.5, 17), (15, 10), (-15, 10)], _LEATHER, relief=1.6)
    hips.shape([(2, 18.5), (9, 18.5), (9, 8.5), (2, 8.5)], (188, 158, 92), relief=1.4)
    hips.shape([(4, 16), (7, 16), (7, 11), (4, 11)], _LEATHER, relief=0, ink=0.6)

    chest = draw("chest")
    chest.shape([(-14, -4), (14, -4), (20, 12), (18, 27), (9, 33), (-9, 34), (-18, 27), (-19, 12)], _INDIGO, relief=6)
    _eagle(chest, 4, 13, 1.25)
    chest.shape([(-12, 27), (14, 26), (10, 37), (-7, 38)], _MAIL, relief=2.4)

    head = draw("head")
    head.shape([(-9, 2), (10, 2), (9, 12), (-8, 12)], _MAIL, relief=2)
    head.shape([(-10, 7), (4, 4), (13, 8), (13, 27), (10, 36), (-1, 40), (-9, 36), (-12, 26)], _STEEL, relief=5)
    head.shape([(-12, 25), (13, 26), (13, 29), (-12, 28)], _STEEL_DARK, relief=1, ink=0.8)
    head.shape([(5, 6), (8, 6.5), (8, 38), (5, 39)], (172, 178, 188), relief=1, ink=0.8)
    head.line([(-2, 23.5), (4, 23.5)], INK, 2.6)
    head.line([(9, 23.5), (12.6, 23.5)], INK, 2.6)
    for x in (-3, 0.5, 10.5):
        for y in (11, 14.5, 18):
            head.line([(x, y), (x, y + 0.1)], INK, 1.5)

    sword = draw("weapon")
    sword.shape([(-4.6, 6), (4.6, 6), (3.6, 72), (0, 86), (-3.6, 72)], (196, 203, 214), relief=3.2)
    sword.line([(0, 10), (0, 58)], (112, 119, 132), 1.3)
    sword.shape([(-15, 2.4), (-14, 6.4), (0, 7.4), (14, 6.4), (15, 2.4), (0, 3)], (150, 126, 78), relief=1.6)
    sword.shape([(-2.6, 3), (2.6, 3), (2.6, -15), (-2.6, -15)], _LEATHER, relief=1.4)
    sword.ellipse((0, -17.5), (4, 4), (166, 140, 86))

    shield = draw("offhand")
    shield.shape([(-13, -24), (0, -28), (13, -24), (15, -4), (11, 20), (0, 44), (-11, 20), (-15, -4)], _INDIGO_LIGHT, relief=3.4, ink=1.6)
    shield.shape([(0, -26), (-11.6, -22.6), (-13, -4), (-9.6, 19), (0, 40)], _INDIGO_DARK, relief=2.4, ink=0.4)
    # Щит смотрит вниз, поэтому орёл перевёрнут относительно кости.
    _eagle(shield, 0, -4, -1.15)


# --- Гоблин: зелёная кожа, красные подтяжки, широкий кинжал ---

_SKIN, _SKIN_LIGHT, _SKIN_DARK = (122, 160, 62), (150, 188, 82), (76, 108, 40)
_PANTS, _STRAP, _BRONZE = (84, 62, 46), (164, 50, 40), (170, 136, 74)


def _paint_goblin(draw: Brushes) -> None:
    def thigh(brush, far):
        brush.shape([(-9, -5), (9, -5), (8, 27), (-8, 27)], _dim(_PANTS, far), smooth=True)

    def shin(brush, far):
        brush.shape([(-5, 8), (5, 8), (4, 28), (-4, 28)], _dim(_SKIN, far))
        brush.shape([(-7.5, -4), (7.5, -4), (7, 11), (3, 15), (0, 11), (-3, 15), (-7, 11)], _dim(_PANTS, far))

    def foot(brush, far):
        brush.shape([(-7, -6), (6, -7), (7, 8), (6, 22), (-1, 30), (-3, 26), (1, 19), (-5, 7)], _dim((100, 72, 50), far), smooth=True)

    def arm(brush, far):
        brush.shape([(-5.5, -4), (5.5, -4), (6, 12), (4, 29), (-4, 29), (-6, 12)], _dim(_SKIN, far), smooth=True)

    def forearm(brush, far):
        brush.shape([(-4, -2), (4, -2), (6, 9), (4, 27), (-4, 27), (-6, 9)], _dim(_SKIN, far), smooth=True)
        brush.shape([(-5.6, 15), (5.6, 15), (5, 25), (-5, 25)], _dim(_PANTS, far), relief=1.6)
        for along in (18, 22):
            brush.line([(-5, along), (5, along)], INK, 0.8)

    def hand(brush, far):
        brush.ellipse((0, 5), (7, 7), _dim(_SKIN_LIGHT, far))
        for along in (3, 6, 9):
            brush.line([(-6, along), (-2, along)], _dim(_SKIN_DARK, far), 1)

    for bone, paint in (("thigh", thigh), ("shin", shin), ("foot", foot), ("arm", arm), ("forearm", forearm), ("hand", hand)):
        _both(draw, bone, paint)

    draw("spine").shape([(-13, -8), (12, -8), (18, 4), (17, 20), (12, 28), (-12, 28), (-14, 12)], _SKIN, smooth=True, relief=5)
    hips = draw("hips")
    hips.shape([(-13, 12), (13, 12), (14, 0), (9, -9), (-9, -9), (-14, 0)], _PANTS, smooth=True, relief=4)
    hips.shape([(-14, 13), (15, 13), (15, 8), (-14, 8)], (54, 40, 32), relief=1.4)
    hips.shape([(6, 14.5), (12, 14.5), (12, 6.5), (6, 6.5)], _BRONZE, relief=1.4)

    chest = draw("chest")
    chest.shape([(-12, -6), (14, -6), (17, 8), (14, 24), (4, 29), (-10, 28), (-15, 16)], _SKIN, smooth=True, relief=6)
    for low, high in ((9, 5), (-6, -7)):
        chest.shape([(low - 2.4, -7), (low + 2.4, -7), (high + 2.4, 28), (high - 2.4, 28)], _STRAP, relief=1.4, ink=0.9)

    head = draw("head")
    ear_far = [(8, 24), (17, 36), (32, 44), (26, 30), (14, 17)]
    head.shape(ear_far, _dim(_SKIN, True))
    head.shape([(-13, 8), (0, 1), (14, 3), (20, 12), (19, 27), (9, 36), (-6, 36), (-15, 26)], _SKIN, smooth=True, relief=6)
    head.shape([(-4, 26), (-20, 40), (-40, 47), (-30, 31), (-14, 17), (-5, 16)], _SKIN, relief=3)
    head.shape([(-9, 24), (-20, 35), (-31, 41), (-23, 29), (-12, 20)], (150, 96, 74), relief=1.6, ink=0.4)
    for x, wide in ((4, 4.6), (14, 3.6)):
        head.ellipse((x, 21), (wide, 3.7), (238, 214, 110), relief=0, ink=1)
        head.ellipse((x + 1.4, 20.8), (1.4, 2.6), INK, relief=0, ink=0)
    head.line([(-2, 25), (8, 23.6)], _SKIN_DARK, 3)
    head.line([(11, 23.6), (18, 26)], _SKIN_DARK, 3)
    head.shape([(6, 22), (12, 20), (19, 13), (15, 9), (7, 11)], _SKIN_LIGHT, smooth=True, relief=2)
    head.shape([(0, 9), (8, 7), (17, 9), (15, 4), (7, 2), (2, 4)], (44, 20, 22), relief=0, ink=0.9)
    for x in (3, 7.5, 12):
        head.shape([(x - 1.4, 8), (x + 1.6, 8), (x, 4.6)], (232, 224, 190), relief=0, ink=0)

    dagger = draw("weapon")
    dagger.shape([(-6, 7), (6, 7), (8, 26), (0, 50), (-5, 30)], (180, 186, 194), relief=3.4)
    dagger.line([(1, 11), (1, 36)], (108, 114, 124), 1.4)
    dagger.shape([(-10, 3), (-9, 8), (9, 8), (10, 3)], _BRONZE, relief=1.6)
    dagger.shape([(-3, 4), (3, 4), (3, -9), (-3, -9)], _PANTS, relief=1.4)
    dagger.ellipse((0, -10), (3.6, 3.6), _BRONZE)


# --- Скелет-воин: голые кости, ржавый меч и круглый щит ---

_BONE, _BONE_DARK, _RUST, _WOOD = (206, 194, 168), (146, 134, 112), (134, 88, 62), (92, 66, 46)
_HOLLOW, _GLOW = (24, 18, 22), (120, 220, 170)


def _limb(brush: Sketch, length: float, color: Color, thick: float = 3.2) -> None:
    """Кость с суставами на концах."""
    knob = thick * 1.7
    brush.shape(
        [(-thick, 2), (thick, 2), (thick * 0.75, length / 2), (thick, length - 2), (-thick, length - 2), (-thick * 0.75, length / 2)],
        color,
        relief=1.8,
    )
    for along in (0, length):
        brush.ellipse((-knob * 0.45, along), (knob * 0.75, knob * 0.8), color, relief=1.2)
        brush.ellipse((knob * 0.45, along), (knob * 0.75, knob * 0.8), color, relief=1.2)


def _paint_skeleton(draw: Brushes) -> None:
    _both(draw, "thigh", lambda brush, far: _limb(brush, 41, _dim(_BONE, far), 3.6))
    _both(draw, "shin", lambda brush, far: _limb(brush, 40, _dim(_BONE, far)))
    _both(draw, "arm", lambda brush, far: _limb(brush, 29, _dim(_BONE, far)))
    _both(draw, "forearm", lambda brush, far: _limb(brush, 26, _dim(_BONE, far), 2.8))

    def foot(brush, far):
        brush.shape([(-4, -5), (5, -6), (6, 20), (3, 21), (0, 8)], _dim(_BONE, far), relief=1.8)
        for side in (1.5, 4):
            brush.line([(side, 11), (side + 0.6, 20)], INK, 0.9)

    def hand(brush, far):
        brush.shape([(-5, 0), (5, 0), (6, 7), (3, 12), (-4, 12), (-6, 6)], _dim(_BONE, far), relief=1.8)
        for along in (4, 7, 10):
            brush.line([(-5, along), (0, along)], INK, 0.9)

    _both(draw, "foot", foot)
    _both(draw, "hand", hand)

    spine = draw("spine")
    for along in range(-2, 28, 6):
        spine.shape(
            [(-4.6, along), (4.6, along), (5.6, along + 2.4), (4, along + 5), (-4, along + 5), (-5.6, along + 2.4)], _BONE, relief=1.4
        )
    hips = draw("hips")
    hips.shape([(-13, 12), (-4, 8), (4, 8), (13, 12), (14, 2), (7, -7), (0, -3), (-7, -7), (-14, 2)], _BONE, smooth=True, relief=3)
    hips.ellipse((-6, 2.5), (3, 3.4), _HOLLOW, relief=0, ink=0.4)
    hips.ellipse((6, 2.5), (3, 3.4), _HOLLOW, relief=0, ink=0.4)
    hips.shape([(-13, 7), (-4, 4), (-6, -18), (-10, -12), (-14, -25), (-17, -8)], (86, 52, 48), relief=2.4)

    chest = draw("chest")
    chest.shape([(-13, 0), (13, 0), (18, 14), (14, 29), (0, 33), (-13, 29), (-17, 14)], _HOLLOW, smooth=True, relief=0, ink=1)
    chest.shape([(-3.4, -4), (3.4, -4), (3.4, 33), (-3.4, 33)], _BONE_DARK, relief=1.6)
    for along, wide in ((1, 12), (8, 16), (15, 18), (22, 17)):
        rib = [(-wide, along + 3), (-wide * 0.5, along + 5.4), (wide * 0.4, along + 4), (wide, along)]
        chest.line(rib, INK, 5)
        chest.line(rib, _BONE, 3)
    chest.shape([(-16, 28), (0, 30.5), (16, 28), (15, 32.5), (0, 35), (-15, 32.5)], _BONE, relief=1.6)

    head = draw("head")
    head.shape([(-3, -2), (3, -2), (3.6, 10), (-3.6, 10)], _BONE_DARK, relief=1.4)
    head.shape([(-3, 7), (6, 3), (14, 5), (14, 12), (0, 13)], _BONE, relief=2)
    head.shape([(-12, 22), (-9, 12), (2, 12), (13, 11), (16, 18), (14, 31), (4, 39), (-7, 36)], _BONE, smooth=True, relief=5)
    head.ellipse((5, 22), (4.4, 4.8), _HOLLOW, relief=0, ink=0.6)
    head.ellipse((13.4, 22), (2.6, 4.2), _HOLLOW, relief=0, ink=0.6)
    for x, size in ((6, 1.7), (13.8, 1.2)):
        head.ellipse((x, 22), (size, size), _GLOW, relief=0, ink=0)
    head.shape([(9.4, 17), (12, 17), (10.8, 14)], _HOLLOW, relief=0, ink=0)
    for x in (3.4, 6.2, 9, 11.8):
        head.line([(x, 7), (x, 12)], INK, 0.9)
    head.shape([(-13, 25), (-9, 35), (3, 41), (13, 35), (15.6, 27), (4, 31), (-6, 30)], (108, 82, 66), relief=3)
    head.line([(-9, 27.5), (4, 32.6), (15, 28.6)], INK, 1)

    sword = draw("weapon")
    blade = [(-4, 6), (4, 6), (4.6, 30), (2.6, 36), (4.2, 52), (0, 76), (-3.4, 60), (-4.4, 40), (-2.6, 30)]
    sword.shape(blade, (150, 138, 126), relief=2.8)
    for along in (18, 33, 49):
        sword.line([(-1, along), (1.4, along + 5)], _RUST, 2)
    sword.shape([(-12, 2), (-11, 7), (11, 7), (12, 2)], _RUST, relief=1.6)
    sword.shape([(-2.4, 3), (2.4, 3), (2.4, -13), (-2.4, -13)], _WOOD, relief=1.4)

    shield = draw("offhand")
    shield.ellipse((0, 0), (15, 23), _WOOD, relief=3.4, ink=1.6)
    for side in (-7, 0, 7):
        shield.line([(side, -20 + abs(side) * 0.5), (side, 20 - abs(side) * 0.5)], INK, 0.9)
    shield.shape([(-15, -3), (15, -3), (15, 3), (-15, 3)], _RUST, relief=1.6)
    shield.ellipse((0, 0), (6, 8), _RUST, relief=2.4)


_GOBLIN_LENGTHS = {
    "thigh_near": 0.62, "thigh_far": 0.62, "shin_near": 0.66, "shin_far": 0.66, "spine": 0.86, "chest": 0.86,
    "arm_near": 0.94, "arm_far": 0.94, "weapon": 0.6, "head": 1.05,
}  # fmt: skip

SKINS: dict[str, Skin] = {
    "warrior": Skin(_paint_warrior),
    "goblin": Skin(_paint_goblin, _GOBLIN_LENGTHS, blood=(96, 132, 40)),
    "skeleton_warrior": Skin(_paint_skeleton, blood=(190, 178, 150)),
}
