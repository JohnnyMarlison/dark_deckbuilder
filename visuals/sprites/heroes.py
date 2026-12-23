"""Облики героев. Рисунок и палитра идут от старой версии в legacy/visuals/sprites/."""

from __future__ import annotations

import math

from visuals.sprites.sketch import INK, Sketch
from visuals.sprites.skin import Brushes, Skin, armour_limbs, cloth_limbs, robe, staff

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

    armour_limbs(draw, _STEEL, _STEEL_DARK, _MAIL)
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


# --- Элементалист: сливовая мантия, бронзовый рогатый ворот, серебряные волосы, посох ---

_PLUM, _PLUM_DARK, _BRONZE = (92, 46, 78), (46, 24, 48), (196, 148, 92)
_SKIN, _HAIR, _WOOD = (224, 186, 160), (214, 214, 226), (96, 66, 50)
_FIRE, _ICE = (255, 158, 62), (120, 206, 255)


def _paint_elementalist(draw: Brushes) -> None:
    cloth_limbs(draw, _PLUM_DARK, (58, 38, 44), _PLUM, _BRONZE, _SKIN)
    cape = draw("cape")
    cape.shape([(-10, -6), (10, -6), (15, 30), (20, 82), (8, 76), (-4, 84), (-18, 78), (-15, 30)], _PLUM_DARK, relief=5)
    robe(draw, _PLUM, _PLUM_DARK, _BRONZE, (62, 32, 40))
    hips = draw("hips")
    hips.shape([(0, 18), (6, 12), (0, 6), (-6, 12)], (190, 46, 52), relief=1.4)
    hips.line([(4, -26), (10, -40), (4, -54), (-2, -40), (4, -26)], _BRONZE, 1.5)

    chest = draw("chest")
    chest.shape([(-9, 34), (9, 34), (5, 14), (2, 2), (-3, 14)], _PLUM_DARK, relief=2, ink=0.8)
    chest.line([(-9, 34), (-3, 14), (2, 2), (5, 14), (9, 34)], _BRONZE, 1.6)
    chest.shape([(-19, 22), (-12, 34), (-22, 50), (-33, 66), (-31, 44)], _PLUM, relief=3)
    chest.line([(-19, 22), (-31, 44), (-33, 66), (-22, 50), (-12, 34)], _BRONZE, 1.6)
    chest.shape([(12, 33), (18, 24), (29, 40), (31, 58), (20, 47)], _PLUM, relief=3)
    chest.line([(12, 33), (20, 47), (31, 58), (29, 40), (18, 24)], _BRONZE, 1.6)

    head = draw("head")
    head.shape(
        [(-11, 10), (-15, 22), (-10, 36), (2, 40), (11, 35), (12, 27), (-4, 4), (-7, -22), (-16, -28), (-14, -8)], _HAIR, smooth=True
    )
    head.shape([(-6, 10), (2, 4), (11, 7), (13, 17), (11, 30), (-2, 33), (-8, 24)], _SKIN, smooth=True, relief=4)
    head.shape([(-9, 34), (3, 40), (13, 33), (11, 27), (3, 32), (-4, 24), (-4, 8), (-9, 2), (-13, 16)], _HAIR, smooth=True, relief=3)
    head.line([(4, 20.5), (6.5, 20.5)], (120, 60, 140), 2.2)
    head.line([(10.4, 20.5), (11.6, 20.5)], (120, 60, 140), 2)
    head.line([(2.4, 24), (7, 24.6)], (150, 150, 164), 1.4)
    head.line([(6, 11), (10, 11.4)], (150, 86, 82), 1.3)
    head.line([(-8, 28), (4, 31), (12, 27.4)], _BRONZE, 1.8)

    rod = staff(draw, _WOOD, 66)
    rod.shape(
        [(-3, 62), (-12, 70), (-11, 84), (-6, 90), (-7, 78), (0, 70), (7, 78), (6, 90), (11, 84), (12, 70), (3, 62)], _BRONZE, relief=2
    )
    rod.shape([(0, 72), (5, 81), (0, 94), (-5, 81)], _FIRE, relief=1.6, ink=0.9)
    rod.line([(0, 76), (0, 88)], (255, 232, 180), 1.6)
    ball = draw("offhand")
    ball.ellipse((0, -13), (9, 9), _ICE, relief=2.6, ink=1)
    ball.ellipse((2, -15), (3, 3), (232, 248, 255), relief=0, ink=0)


# --- Паладин: золото и белое сукно, нимб, молот и ростовой щит ---

_GOLD, _GOLD_DARK, _IRON, _IRON_DARK = (222, 178, 84), (150, 108, 44), (106, 112, 126), (62, 68, 82)
_CLOTH, _CLOTH_SHADE = (238, 226, 200), (196, 176, 138)


def _sun(brush: Sketch, x: float, y: float, size: float, color=_GOLD) -> None:
    for step in range(8):
        turn = math.tau * step / 8
        brush.line([(x, y), (x + math.sin(turn) * size, y + math.cos(turn) * size)], color, 1.7)
    brush.ellipse((x, y), (size * 0.52, size * 0.52), color, relief=1, ink=0.8)


def _paint_paladin(draw: Brushes) -> None:
    cape = draw("cape")
    cape.shape([(-9, -4), (10, -4), (16, 30), (22, 70), (12, 82), (4, 74), (-5, 83), (-17, 78), (-16, 40)], _GOLD_DARK, relief=5)
    for x, bottom in ((-8, 70), (3, 68), (12, 72)):
        cape.line([(x * 0.4, 12), (x, bottom)], (104, 72, 32), 1.4)
    armour_limbs(draw, _GOLD, _IRON_DARK, _IRON)

    draw("spine").shape([(-13, -6), (13, -6), (16, 30), (-15, 30)], _IRON, relief=5)
    hips = draw("hips")
    hips.shape([(-15, 14), (-4, 15), (-7, -36), (-20, -26)], _IRON, relief=4)
    hips.shape([(4, 15), (15, 14), (21, -24), (9, -34)], _IRON, relief=4)
    hips.shape([(-7, 16), (9, 16), (12, -42), (3, -50), (-8, -42)], _CLOTH, relief=5)
    hips.line([(-6, -38), (3, -45), (10.6, -38)], _GOLD, 2)
    _sun(hips, 2, -16, 7)
    hips.shape([(-15, 17), (15, 17), (15.5, 9), (-15.5, 9)], _GOLD_DARK, relief=1.8)

    chest = draw("chest")
    chest.shape([(-14, -5), (14, -5), (20, 12), (18, 27), (9, 34), (-9, 34), (-18, 27), (-19, 12)], _IRON, relief=6)
    chest.shape([(-8, 34), (11, 33), (9, -5), (-4, -5)], _CLOTH, relief=3, ink=0.9)
    _sun(chest, 4, 15, 9)
    chest.shape([(-13, 27), (14, 26), (11, 37), (-8, 38)], _GOLD, relief=2.4)

    head = draw("head")
    ring = [(1 + 25 * math.sin(math.tau * step / 30), 24 + 25 * math.cos(math.tau * step / 30)) for step in range(31)]
    head.line(ring, _GOLD_DARK, 5)
    head.line(ring, (255, 222, 130), 2.6)
    head.shape([(-10, 6), (4, 2), (13, 6), (14, 26), (10, 36), (0, 41), (-10, 36), (-13, 25)], _GOLD, relief=5)
    head.shape([(3, 4), (14, 7), (14.6, 24), (3, 25)], _IRON_DARK, relief=2, ink=0.9)
    head.line([(4.4, 21), (13.4, 21)], (255, 236, 170), 2.4)
    head.shape([(6.6, 5), (9.4, 5.6), (9.4, 40), (6.6, 41)], (250, 214, 126), relief=1, ink=0.7)
    for y in (10, 14):
        head.line([(11.4, y), (13, y)], INK, 1.3)
    head.shape([(-12, 28), (13.6, 28), (13.4, 31), (-11.6, 31)], _GOLD_DARK, relief=1, ink=0.7)

    hammer = draw("weapon")
    hammer.shape([(-2.6, -20), (2.6, -20), (2.6, 62), (-2.6, 62)], (100, 70, 46), relief=1.6)
    hammer.ellipse((0, -21), (4, 4), _GOLD)
    hammer.shape([(-20, 52), (-17, 48), (17, 48), (20, 52), (20, 74), (17, 78), (-17, 78), (-20, 74)], _GOLD, relief=4)
    hammer.shape([(-7, 48), (7, 48), (7, 78), (-7, 78)], _IRON, relief=2, ink=0.9)
    _sun(hammer, 0, 63, 6)

    shield = draw("offhand")
    rim = [(-15, -34), (0, -38), (15, -34), (17, 4), (12, 32), (0, 50), (-12, 32), (-17, 4)]
    shield.shape(rim, _GOLD, relief=3.4, ink=1.6)
    shield.shape([(x * 0.76, y * 0.86) for x, y in rim], _CLOTH_SHADE, relief=3, ink=0.8)
    _sun(shield, 0, 0, 11)


# --- Ассасин: белый капюшон, красный кушак, две сабли ---

_WHITE, _WHITE_SHADE, _SASH = (222, 224, 230), (128, 146, 172), (168, 40, 38)
_HIDE, _BLADE, _DUSK = (70, 50, 40), (198, 216, 236), (150, 124, 150)


def _sabre(brush: Sketch) -> None:
    brush.shape([(-3, 6), (3, 6), (5, 30), (3, 52), (-4, 70), (-2, 48), (-1.6, 28)], _BLADE, relief=2.4)
    brush.line([(1, 12), (2, 44)], (124, 142, 168), 1.1)
    brush.shape([(-8, 3), (-7, 7), (7, 7), (8, 3)], (176, 146, 84), relief=1.3)
    brush.shape([(-2.4, 4), (2.4, 4), (2.4, -10), (-2.4, -10)], _HIDE, relief=1.2)


def _paint_assassin(draw: Brushes) -> None:
    cloth_limbs(draw, (92, 96, 112), _HIDE, _WHITE, _HIDE, _DUSK)
    cape = draw("cape")
    cape.shape([(-8, -2), (8, -2), (12, 26), (15, 56), (6, 50), (0, 60), (-8, 52), (-14, 58), (-12, 26)], _WHITE_SHADE, relief=4)
    draw("spine").shape([(-12, -6), (12, -6), (14, 30), (-13, 30)], _WHITE, relief=5)
    hips = draw("hips")
    hips.shape([(-13, 12), (0, 14), (-3, -40), (-13, -34), (-20, -40), (-18, -10)], _WHITE, relief=5)
    hips.shape([(1, 14), (13, 12), (18, -12), (19, -42), (10, -36), (5, -42)], _WHITE_SHADE, relief=4)
    hips.shape([(-14.5, 19), (14.5, 19), (15, 6), (-15, 6)], _SASH, relief=2.4)
    hips.line([(-14, 12), (14, 13)], (112, 24, 26), 1.2)
    hips.shape([(-10, 8), (-3, 8), (-5, -30), (-10, -38), (-14, -28)], _SASH, relief=2.4)

    chest = draw("chest")
    chest.shape([(-13, -5), (13, -5), (18, 12), (16, 27), (8, 33), (-9, 33), (-17, 27), (-17, 12)], _WHITE, relief=6)
    chest.shape([(2, -5), (8, -5), (12, 30), (4, 31)], _WHITE_SHADE, relief=2, ink=0.8)
    for low, high in ((-12, 14), (12, -14)):
        chest.shape([(low - 2.6, -5), (low + 2.6, -5), (high + 2.6, 29), (high - 2.6, 29)], _HIDE, relief=1.5, ink=0.9)
    chest.ellipse((0.5, 12), (4, 4), (186, 192, 204), relief=1.2)
    chest.shape([(-19, 22), (-6, 32), (-9, 38), (-20, 31)], _HIDE, relief=2.4)
    chest.shape([(19, 22), (8, 32), (10, 37), (20, 30)], _HIDE, relief=2.4)

    head = draw("head")
    head.shape([(-5, 8), (3, 3), (11, 7), (12, 17), (10, 28), (-4, 28)], _DUSK, smooth=True, relief=3)
    head.shape([(-4, 14), (12.4, 13), (10, 4), (2, 0), (-6, 4)], (60, 62, 78), relief=2, ink=0.9)
    head.shape([(2, 27), (12, 26), (12, 17.6), (2, 18)], (34, 28, 40), relief=0, ink=0)
    head.line([(4, 20.4), (6.6, 20)], (250, 224, 140), 2)
    head.line([(9.8, 20), (11.4, 20.2)], (250, 224, 140), 1.8)
    hood = [(-14, 2), (-6, -2), (-3, 10), (0, 24), (6, 29), (16, 23), (12, 34), (4, 42), (-8, 40), (-16, 28)]
    head.shape(hood, _WHITE, relief=4)
    head.line([(-4, 8), (-1, 23), (6, 28)], _WHITE_SHADE, 1.4)
    _sabre(draw("weapon"))
    blade = draw("offhand")
    _sabre(blade)


HEROES: dict[str, Skin] = {
    "warrior": Skin(_paint_warrior),
    "elementalist": Skin(_paint_elementalist, blood=(170, 34, 40)),
    "paladin": Skin(_paint_paladin, size=1.03),
    "assassin": Skin(_paint_assassin, {"thigh_near": 1.04, "thigh_far": 1.04}, size=0.97),
}
