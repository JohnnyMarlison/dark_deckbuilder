"""Облики врагов. Рисунок и палитра идут от старой версии в legacy/visuals/sprites/."""

from __future__ import annotations

from engine.theme import Color
from visuals.sprites.sketch import INK, Sketch
from visuals.sprites.skin import Brushes, Skin, armour_limbs, both, cloth_limbs, dim, robe, staff

# --- Гоблин: зелёная кожа, красные подтяжки, широкий кинжал ---

_SKIN, _SKIN_LIGHT, _SKIN_DARK = (122, 160, 62), (150, 188, 82), (76, 108, 40)
_PANTS, _STRAP, _BRONZE = (84, 62, 46), (164, 50, 40), (170, 136, 74)


def _goblin_body(draw: Brushes) -> None:
    def thigh(brush, far):
        brush.shape([(-9, -5), (9, -5), (8, 27), (-8, 27)], dim(_PANTS, far), smooth=True)

    def shin(brush, far):
        brush.shape([(-5, 8), (5, 8), (4, 28), (-4, 28)], dim(_SKIN, far))
        brush.shape([(-7.5, -4), (7.5, -4), (7, 11), (3, 15), (0, 11), (-3, 15), (-7, 11)], dim(_PANTS, far))

    def foot(brush, far):
        brush.shape([(-7, -6), (6, -7), (7, 8), (6, 22), (-1, 30), (-3, 26), (1, 19), (-5, 7)], dim((100, 72, 50), far), smooth=True)

    def arm(brush, far):
        brush.shape([(-5.5, -4), (5.5, -4), (6, 12), (4, 29), (-4, 29), (-6, 12)], dim(_SKIN, far), smooth=True)

    def forearm(brush, far):
        brush.shape([(-4, -2), (4, -2), (6, 9), (4, 27), (-4, 27), (-6, 9)], dim(_SKIN, far), smooth=True)
        brush.shape([(-5.6, 15), (5.6, 15), (5, 25), (-5, 25)], dim(_PANTS, far), relief=1.6)
        for along in (18, 22):
            brush.line([(-5, along), (5, along)], INK, 0.8)

    def hand(brush, far):
        brush.ellipse((0, 5), (7, 7), dim(_SKIN_LIGHT, far))
        for along in (3, 6, 9):
            brush.line([(-6, along), (-2, along)], dim(_SKIN_DARK, far), 1)

    for bone, paint in (("thigh", thigh), ("shin", shin), ("foot", foot), ("arm", arm), ("forearm", forearm), ("hand", hand)):
        both(draw, bone, paint)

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
    head.shape(ear_far, dim(_SKIN, True))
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


def _paint_goblin(draw: Brushes) -> None:
    _goblin_body(draw)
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


def _bones(draw: Brushes) -> None:
    """Голый скелет без снаряжения."""
    both(draw, "thigh", lambda brush, far: _limb(brush, 41, dim(_BONE, far), 3.6))
    both(draw, "shin", lambda brush, far: _limb(brush, 40, dim(_BONE, far)))
    both(draw, "arm", lambda brush, far: _limb(brush, 29, dim(_BONE, far)))
    both(draw, "forearm", lambda brush, far: _limb(brush, 26, dim(_BONE, far), 2.8))

    def foot(brush, far):
        brush.shape([(-4, -5), (5, -6), (6, 20), (3, 21), (0, 8)], dim(_BONE, far), relief=1.8)
        for side in (1.5, 4):
            brush.line([(side, 11), (side + 0.6, 20)], INK, 0.9)

    def hand(brush, far):
        brush.shape([(-5, 0), (5, 0), (6, 7), (3, 12), (-4, 12), (-6, 6)], dim(_BONE, far), relief=1.8)
        for along in (4, 7, 10):
            brush.line([(-5, along), (0, along)], INK, 0.9)

    both(draw, "foot", foot)
    both(draw, "hand", hand)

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


def _paint_skeleton(draw: Brushes) -> None:
    _bones(draw)
    head = draw("head")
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


# --- Ночной вор: тёмный плащ с капюшоном, платок на лице, кинжал ---

_NIGHT, _NIGHT_DARK, _SCARF = (66, 74, 84), (36, 42, 52), (150, 84, 48)
_CAP, _FLESH, _IRON, _IRON_DARK = (108, 82, 66), (206, 166, 138), (120, 126, 138), (66, 70, 82)


def _paint_thief(draw: Brushes) -> None:
    cloth_limbs(draw, (58, 52, 56), (74, 52, 40), _NIGHT, (74, 52, 40), _FLESH)
    draw("cape").shape([(-9, -4), (9, -4), (14, 28), (18, 62), (8, 54), (0, 66), (-9, 56), (-17, 62), (-14, 26)], _NIGHT_DARK, relief=5)
    draw("spine").shape([(-12, -6), (12, -6), (14, 30), (-13, 30)], _NIGHT, relief=5)
    hips = draw("hips")
    hips.shape([(-14, 13), (14, 13), (17, -16), (6, -22), (0, -12), (-7, -24), (-17, -16)], _NIGHT, relief=4)
    hips.shape([(-14.5, 17), (14.5, 17), (15, 9), (-15, 9)], (74, 52, 40), relief=1.6)
    hips.ellipse((11, 6), (5, 6), (138, 104, 62), relief=2)
    chest = draw("chest")
    chest.shape([(-13, -5), (13, -5), (18, 12), (16, 27), (8, 33), (-9, 33), (-17, 27), (-17, 12)], _NIGHT, relief=6)
    chest.shape([(8, -5), (13, -5), (-8, 30), (-13, 28)], (96, 68, 48), relief=1.5, ink=0.9)
    for along in (4, 13, 22):
        chest.line([(9 - along * 0.6, along), (13 - along * 0.6, along + 3)], (190, 196, 206), 2)
    chest.shape([(-14, 26), (15, 25), (10, 37), (-9, 38)], _SCARF, relief=2.6)
    head = draw("head")
    head.shape([(-5, 8), (3, 3), (12, 7), (13, 17), (10, 29), (-4, 29)], _FLESH, smooth=True, relief=3)
    head.shape([(-6, 15), (13.6, 14.6), (11, 4), (3, -1), (-6, 4)], _SCARF, relief=2.4)
    head.shape([(3, 26), (13, 25), (13, 18), (3, 18)], (30, 26, 34), relief=0, ink=0)
    head.line([(5, 21), (7.6, 21)], (240, 236, 214), 2.2)
    head.line([(10.8, 21), (12.4, 21)], (240, 236, 214), 2)
    head.shape([(-15, 2), (-6, -3), (-4, 12), (0, 25), (8, 30), (16, 26), (12, 36), (3, 42), (-9, 39), (-16, 26)], _NIGHT, relief=4)
    dagger = draw("weapon")
    dagger.shape([(-3.4, 6), (3.4, 6), (4, 28), (0, 46), (-2.6, 30)], (184, 190, 200), relief=2.4)
    dagger.shape([(-9, 3), (-8, 7), (8, 7), (9, 3)], _IRON_DARK, relief=1.3)
    dagger.shape([(-2.4, 4), (2.4, 4), (2.4, -10), (-2.4, -10)], (74, 52, 40), relief=1.2)


# --- Чумной зомби: серо-зелёная гниль и лохмотья ---

_ROT, _ROT_DARK, _RAGS, _SORE = (134, 146, 104), (82, 94, 66), (98, 84, 72), (176, 72, 78)


def _paint_zombie(draw: Brushes) -> None:
    cloth_limbs(draw, _RAGS, _ROT_DARK, _ROT, _ROT_DARK, _ROT)
    for side in ("near", "far"):
        hand = draw(f"hand_{side}")
        for x in (-4, 0, 4):
            hand.line([(x, 9), (x - 1.4, 17)], dim((206, 200, 160), side == "far"), 2)
    draw("spine").shape([(-13, -8), (12, -8), (17, 6), (15, 28), (-13, 28), (-14, 10)], _ROT, smooth=True, relief=5)
    hips = draw("hips")
    hips.shape([(-14, 13), (14, 13), (16, -14), (10, -26), (5, -14), (0, -30), (-7, -16), (-13, -28), (-17, -10)], _RAGS, relief=4)
    hips.line([(-14, 9), (14, 10)], (142, 116, 80), 3)
    chest = draw("chest")
    chest.shape([(-14, -6), (13, -6), (18, 10), (15, 27), (6, 33), (-10, 33), (-18, 24), (-17, 10)], _ROT, smooth=True, relief=6)
    chest.shape([(-16, 6), (-6, 2), (-1, 12), (6, 33), (-10, 34), (-18, 26)], _RAGS, relief=3)
    for along, wide in ((8, 12), (14, 13), (20, 12)):
        chest.line([(3, along), (wide, along + 1)], INK, 3.4)
        chest.line([(3, along), (wide, along + 1)], _BONE, 1.8)
    head = draw("head")
    head.shape([(-11, 12), (-3, 3), (9, 2), (14, 10), (15, 24), (8, 36), (-5, 37), (-13, 27)], _ROT, smooth=True, relief=5)
    head.shape([(-12, 28), (-6, 38), (3, 39), (-2, 31)], (70, 74, 56), smooth=True, relief=2)
    head.shape([(3, 11), (13, 11), (11, 2), (4, 3)], (50, 18, 24), relief=0, ink=0.9)
    for x in (5, 8, 11):
        head.line([(x, 11), (x, 8.4)], _BONE, 1.8)
    for x, wide in ((5, 4), (12.6, 2.8)):
        head.ellipse((x, 22), (wide, 3.8), _HOLLOW, relief=0, ink=0.6)
        head.ellipse((x + 0.6, 22), (1.6, 1.6), (232, 226, 120), relief=0, ink=0)
    for x, y in ((-6, 20), (0, 30), (-3, 12)):
        head.ellipse((x, y), (2.4, 2), _SORE, relief=1, ink=0.6)


# --- Скелет-маг и Верховный лич: мантия на голых костях ---


def _hood(head: Sketch, color: Color, trim: Color) -> None:
    head.shape([(-15, -2), (-6, -6), (-6, 10), (-3, 25), (5, 33), (17, 29), (12, 39), (3, 46), (-10, 42), (-17, 26)], color, relief=4)
    head.line([(-6, -4), (-6, 10), (-3, 25), (5, 33), (16, 29.5)], trim, 1.7)


def _paint_skeleton_mage(draw: Brushes) -> None:
    _bones(draw)
    draw("cape").shape(
        [(-10, -4), (10, -4), (15, 30), (20, 78), (9, 70), (-2, 82), (-12, 72), (-20, 80), (-15, 30)], (30, 26, 40), relief=5
    )
    robe(draw, (54, 46, 72), (32, 27, 46), (128, 84, 160), (76, 60, 48))
    chest = draw("chest")
    chest.shape([(-7, 34), (8, 34), (3, 4)], _HOLLOW, relief=0, ink=0.8)
    for along in (14, 21, 28):
        chest.line([(-along * 0.18, along), (1 + along * 0.2, along)], _BONE, 2)
    _hood(draw("head"), (54, 46, 72), (128, 84, 160))
    rod = staff(draw, _BONE_DARK, 62)
    rod.shape([(-8, 66), (-6, 60), (6, 60), (8, 66), (9, 76), (0, 83), (-9, 76)], _BONE, smooth=True, relief=3)
    for x in (-3.6, 3.6):
        rod.ellipse((x, 71), (2.4, 2.8), (170, 110, 230), relief=0, ink=0.8)
    draw("offhand").ellipse((0, -14), (8, 8), (150, 92, 220), relief=2.4, ink=1)


def _paint_lich(draw: Brushes) -> None:
    _bones(draw)
    cape = draw("cape")
    cape.shape([(-12, -8), (12, -8), (18, 30), (26, 80), (12, 72), (0, 86), (-14, 74), (-26, 82), (-18, 30)], (22, 40, 52), relief=5)
    robe(draw, (34, 62, 78), (18, 32, 46), (120, 220, 210), (150, 128, 74))
    chest = draw("chest")
    chest.shape([(-18, 20), (-10, 35), (-24, 44), (-36, 40), (-27, 26)], _BONE, relief=3)
    chest.shape([(18, 20), (10, 34), (22, 42), (32, 37), (26, 24)], _BONE, relief=3)
    chest.shape([(0, 24), (6, 15), (0, 6), (-6, 15)], (120, 240, 220), relief=1.6)
    chest.line([(-13, 32), (0, 24), (13, 31)], (196, 164, 92), 2.2)
    head = draw("head")
    crown = [(-13, 27), (-15, 44), (-8, 36), (-4, 49), (2, 38), (8, 50), (11, 37), (18, 44), (15.6, 28), (4, 32)]
    head.shape(crown, (196, 164, 92), relief=2.6)
    head.ellipse((5, 34.6), (2.4, 2.4), (120, 240, 220), relief=0, ink=0.7)
    for x, size in ((6, 2.6), (13.8, 1.8)):
        head.ellipse((x, 22), (size, size), (140, 250, 232), relief=0, ink=0)
    rod = staff(draw, (72, 78, 92), 70)
    rod.shape([(-3, 66), (-16, 76), (-14, 96), (-8, 82), (0, 76), (8, 82), (14, 96), (16, 76), (3, 66)], _BONE, relief=2.4)
    rod.ellipse((0, 86), (6.5, 6.5), (120, 240, 220), relief=2.2, ink=1)
    draw("offhand").ellipse((0, -14), (9, 9), (120, 240, 220), relief=2.4, ink=1)


# --- Костяной страж: скелет в ржавых латах с секирой ---


def _paint_bone_guard(draw: Brushes) -> None:
    _bones(draw)
    both(draw, "shin", lambda brush, far: brush.shape([(-7, 2), (7, 2), (6, 38), (-6, 38)], dim(_IRON, far)))
    both(
        draw, "arm", lambda brush, far: brush.shape([(-12, 6), (-10, -8), (0, -12), (10, -8), (12, 6), (0, 11)], dim(_RUST, far), relief=3)
    )
    both(draw, "forearm", lambda brush, far: brush.shape([(-6, 6), (6, 6), (5, 25), (-5, 25)], dim(_IRON, far)))
    chest = draw("chest")
    chest.shape([(-15, 2), (15, 2), (20, 16), (16, 31), (0, 35), (-15, 31), (-19, 16)], _IRON, relief=5)
    chest.line([(1, 3), (2, 33)], _IRON_DARK, 1.6)
    for x, y in ((-12, 10), (-12, 24), (14, 10), (13, 24)):
        chest.ellipse((x, y), (1.8, 1.8), _RUST, relief=0, ink=0.7)
    hips = draw("hips")
    hips.shape([(-15, 13), (15, 13), (18, -16), (8, -22), (1, -14), (-8, -23), (-18, -15)], _RUST, relief=4)
    head = draw("head")
    head.shape([(-14, 24), (-10, 36), (3, 42), (14, 36), (16.4, 26), (4, 30), (-6, 29)], _IRON, relief=3)
    head.shape([(-9, 34), (-20, 40), (-27, 52), (-14, 47), (-3, 40)], _BONE_DARK, relief=2.4)
    head.shape([(7, 40), (16, 44), (22, 56), (22, 44), (14, 35)], _BONE_DARK, relief=2.4)
    axe = draw("weapon")
    axe.shape([(-2.6, -30), (2.6, -30), (2.6, 80), (-2.6, 80)], _WOOD, relief=1.6)
    axe.shape([(2, 48), (18, 38), (27, 56), (24, 74), (14, 84), (2, 72)], (150, 152, 158), relief=3.4)
    axe.shape([(-2, 52), (-14, 46), (-18, 60), (-13, 74), (-2, 69)], (150, 152, 158), relief=3)
    axe.line([(22, 46), (24, 58), (20, 74)], _RUST, 1.8)


# --- Король гоблинов: толстый гоблин в короне и с дубиной ---


def _paint_goblin_king(draw: Brushes) -> None:
    draw("cape").shape(
        [(-14, -8), (14, -8), (22, 26), (26, 64), (12, 56), (0, 70), (-14, 58), (-28, 66), (-20, 24)], (128, 34, 40), relief=5
    )
    _goblin_body(draw)
    belly = draw("spine")
    belly.shape([(-20, -12), (14, -14), (30, 0), (30, 18), (18, 32), (-14, 32), (-22, 12)], _SKIN, smooth=True, relief=7)
    belly.ellipse((21, 5), (2, 2.6), _SKIN_DARK, relief=0, ink=0.6)
    hips = draw("hips")
    hips.shape([(-19, 14), (22, 14), (22, 2), (13, -14), (-13, -14), (-20, 0)], _PANTS, smooth=True, relief=4)
    hips.shape([(-20, 15), (23, 15), (23, 8), (-20, 8)], _BRONZE, relief=1.8)
    chest = draw("chest")
    chest.shape([(-19, -8), (20, -8), (24, 8), (18, 26), (5, 32), (-12, 31), (-22, 16)], _SKIN, smooth=True, relief=7)
    chest.shape([(-26, 20), (-14, 34), (0, 37), (14, 34), (24, 22), (12, 26), (0, 28), (-13, 25)], (222, 212, 196), smooth=True, relief=3)
    chest.line([(-10, 26), (3, 14), (15, 25)], _BRONZE, 2.4)
    chest.ellipse((3, 12), (4.6, 4.6), (190, 46, 52), relief=1.6)
    head = draw("head")
    head.shape(
        [(-13, 31), (-17, 49), (-8, 41), (-3, 54), (3, 42), (10, 53), (13, 40), (21, 47), (18, 29), (3, 34)], (222, 178, 84), relief=2.6
    )
    head.ellipse((3, 38), (2.6, 2.6), (190, 46, 52), relief=0, ink=0.7)
    head.shape([(3, 8), (7, 8), (4, 17)], (236, 228, 196), relief=0.8, ink=0.7)
    head.shape([(12, 8), (16, 8), (15, 16)], (236, 228, 196), relief=0.8, ink=0.7)
    club = draw("weapon")
    club.shape([(-3.4, -12), (3.4, -12), (6, 24), (13, 48), (12, 74), (0, 82), (-12, 74), (-13, 48), (-6, 24)], (112, 80, 54), relief=5)
    for x, y in ((-12, 48), (12.4, 52), (-12, 66), (11.6, 68)):
        side = 1 if x > 0 else -1
        club.shape([(x - side * 3, y - 4), (x + side * 9, y + 2), (x - side * 3, y + 5)], (200, 204, 212), relief=1, ink=0.8)


# --- Тёмный рыцарь: воронёные латы, рваный плащ, пылающая булава ---

_BLACK, _BLACK_DARK, _CRIMSON = (74, 72, 88), (38, 36, 48), (134, 26, 38)


def _paint_dark_knight(draw: Brushes) -> None:
    cape = draw("cape")
    cape.shape(
        [(-11, -6), (11, -6), (17, 28), (24, 70), (14, 62), (8, 82), (-2, 66), (-10, 84), (-16, 66), (-24, 74), (-17, 28)],
        _CRIMSON,
        relief=5,
    )
    armour_limbs(draw, _BLACK, _BLACK_DARK, (52, 48, 60))
    for side in ("near", "far"):
        draw(f"arm_{side}").shape(
            [(-13, 0), (-16, -16), (-7, -9), (0, -20), (7, -9), (14, -14), (13, 0)], dim(_BLACK, side == "far"), relief=2.6
        )
    draw("spine").shape([(-14, -6), (14, -6), (17, 30), (-16, 30)], _BLACK, relief=5)
    hips = draw("hips")
    hips.shape([(-15, 15), (15, 15), (20, -18), (11, -34), (4, -20), (-4, -20), (-11, -36), (-20, -18)], _BLACK, relief=5)
    hips.shape([(-6, 15), (7, 15), (9, -30), (1, -44), (-7, -30)], _CRIMSON, relief=4)
    hips.shape([(-15.5, 17), (15.5, 17), (16, 9), (-16, 9)], _BLACK_DARK, relief=1.8)
    chest = draw("chest")
    chest.shape([(-15, -5), (15, -5), (22, 12), (19, 28), (9, 35), (-10, 35), (-19, 28), (-21, 12)], _BLACK, relief=6)
    chest.line([(4, 32), (4, 4)], _CRIMSON, 2.2)
    chest.line([(-5, 22), (4, 13), (13, 22)], _CRIMSON, 2.2)
    head = draw("head")
    head.shape([(-11, 6), (4, 1), (14, 6), (15, 26), (10, 37), (0, 41), (-10, 37), (-14, 25)], _BLACK, relief=5)
    head.shape([(-12, 30), (-20, 40), (-23, 56), (-12, 46), (-3, 38)], _BLACK_DARK, relief=2.6)
    head.shape([(6, 39), (15, 44), (20, 58), (23, 44), (13, 32)], _BLACK_DARK, relief=2.6)
    head.line([(3, 22), (14, 22)], INK, 4.4)
    head.line([(5, 22), (8, 22.4)], (255, 92, 62), 2.4)
    head.line([(11.6, 22.4), (13.4, 22)], (255, 92, 62), 2.2)
    for x in (4, 8, 12):
        head.line([(x, 8), (x, 15)], INK, 1.4)
    mace = draw("weapon")
    mace.shape([(-2.8, -16), (2.8, -16), (2.8, 58), (-2.8, 58)], _BLACK_DARK, relief=1.6)
    flame = [(-14, 56), (-19, 74), (-12, 82), (-10, 98), (-2, 88), (6, 102), (9, 86), (18, 90), (17, 72), (13, 56)]
    mace.shape(flame, (224, 92, 40), smooth=True, relief=0, ink=0)
    mace.shape([(x * 0.68, 56 + (y - 56) * 0.72) for x, y in flame], (255, 190, 86), smooth=True, relief=0, ink=0)
    mace.ellipse((0, 64), (11, 11), _BLACK, relief=3)
    for x, y in ((-14, 64), (14, 64), (0, 79), (-10, 74), (10, 74)):
        mace.line([(x * 0.7, 64 + (y - 64) * 0.7), (x, y)], (150, 150, 166), 3)


_GOBLIN_LENGTHS = {
    "thigh_near": 0.62, "thigh_far": 0.62, "shin_near": 0.66, "shin_far": 0.66, "spine": 0.86, "chest": 0.86,
    "arm_near": 0.94, "arm_far": 0.94, "weapon": 0.6, "head": 1.05,
}  # fmt: skip
_KING_LENGTHS = {
    "thigh_near": 0.68, "thigh_far": 0.68, "shin_near": 0.68, "shin_far": 0.68, "arm_near": 1.05, "arm_far": 1.05, "weapon": 0.9,
}  # fmt: skip
_ASH: Color = (190, 178, 150)

FOES: dict[str, Skin] = {
    "goblin": Skin(_paint_goblin, _GOBLIN_LENGTHS, blood=(96, 132, 40)),
    "thief": Skin(_paint_thief, {"weapon": 0.6}, size=0.98),
    "skeleton_warrior": Skin(_paint_skeleton, blood=_ASH),
    "zombie": Skin(_paint_zombie, blood=(110, 122, 60)),
    "skeleton_mage": Skin(_paint_skeleton_mage, blood=_ASH),
    "bone_guard": Skin(_paint_bone_guard, blood=_ASH, size=1.05),
    "goblin_king": Skin(_paint_goblin_king, _KING_LENGTHS, blood=(96, 132, 40), size=1.18),
    "dark_knight": Skin(_paint_dark_knight, size=1.08),
    "supreme_lich": Skin(_paint_lich, blood=(110, 210, 200), size=1.06),
}
