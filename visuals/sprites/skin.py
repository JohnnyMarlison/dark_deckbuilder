"""Основа облика: что рисовать и общие части, из которых собирают разных существ.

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
    size: float = 1.0  # рост относительно остальных


def both(draw: Brushes, bone: str, paint: Callable[[Sketch, bool], None]) -> None:
    """Рисует парную часть. Второй аргумент — дальняя ли она: дальняя темнее."""
    for side in ("far", "near"):
        paint(draw(f"{bone}_{side}"), side == "far")


def dim(color: Color, far: bool) -> Color:
    return tuple(round(channel * 0.68) for channel in color) if far else color


def armour_limbs(draw: Brushes, steel: Color, dark: Color, mail: Color) -> None:
    """Руки и ноги в латах поверх кольчуги."""

    def thigh(brush, far):
        brush.shape([(-9, -4), (9, -4), (7, 43), (-7, 43)], dim(mail, far))
        for row in range(4, 40, 5):
            brush.line([(-6, row), (6, row + 1)], dim(dark, True), 0.9)

    def shin(brush, far):
        brush.shape([(-6, -2), (6, -2), (8, 13), (5, 41), (-5, 41), (-7, 14)], dim(steel, far))
        brush.line([(-3, 8), (-2, 38)], dim((190, 196, 206), far), 1.1)
        brush.ellipse((-1.5, 0), (8, 7.5), dim(steel, far))

    def foot(brush, far):
        brush.shape([(-6, -6), (6.5, -7), (6.5, 24), (3, 24), (-3, 11)], dim(dark, far), relief=2)
        for along in (6, 12, 17):
            brush.line([(-3 + along * 0.15, along), (6, along)], INK, 0.9)

    def arm(brush, far):
        brush.shape([(-6, 0), (6, 0), (5.5, 31), (-5.5, 31)], dim(mail, far))
        for index, (along, wide) in enumerate(((13, 9.5), (6, 11.5), (-2, 12.5))):
            plate = [(-wide, along + 3), (-wide * 0.8, along - 8), (0, along - 11 + index), (wide * 0.8, along - 8), (wide, along + 3)]
            brush.shape(plate, dim(steel, far), relief=2)

    def forearm(brush, far):
        brush.shape([(-5.5, -1), (5.5, -1), (7, 8), (5, 28), (-5, 28), (-7, 8)], dim(steel, far))
        brush.line([(-6, 21), (6, 21)], INK, 0.9)
        brush.ellipse((0, 0), (7, 6.5), dim(steel, far))

    def hand(brush, far):
        brush.shape([(-6, -2), (6, -2), (6.5, 6), (3.5, 12), (-4.5, 12), (-6.5, 5)], dim(dark, far), relief=2)

    for bone, paint in (("thigh", thigh), ("shin", shin), ("foot", foot), ("arm", arm), ("forearm", forearm), ("hand", hand)):
        both(draw, bone, paint)


def cloth_limbs(draw: Brushes, legs: Color, boots: Color, sleeves: Color, cuffs: Color, hands: Color) -> None:
    """Штаны, сапоги, рукава и наручи. Подходит всем, кто не носит лат."""

    def thigh(brush, far):
        brush.shape([(-9, -4), (9, -4), (7, 22), (6, 43), (-6, 43), (-8, 22)], dim(legs, far), smooth=True)

    def shin(brush, far):
        brush.shape([(-6, -3), (6, -3), (7, 12), (4.5, 41), (-4.5, 41), (-7, 12)], dim(legs, far), smooth=True)
        brush.shape([(-7.5, 14), (7.5, 14), (5.5, 42), (-5.5, 42)], dim(boots, far), relief=2)
        for along in (20, 29):
            brush.line([(-6.4, along), (6, along + 1.5)], INK, 0.9)

    def foot(brush, far):
        brush.shape([(-6, -6), (6, -7), (6.5, 22), (3, 25), (-2, 16), (-5, 8)], dim(boots, far), relief=2)

    def arm(brush, far):
        brush.shape([(-7, -5), (7, -5), (7.5, 10), (5.5, 31), (-5.5, 31), (-7.5, 10)], dim(sleeves, far), smooth=True)

    def forearm(brush, far):
        brush.shape([(-5.5, -2), (5.5, -2), (6, 10), (4.6, 28), (-4.6, 28), (-6, 10)], dim(sleeves, far), smooth=True)
        brush.shape([(-6, 10), (6, 10), (5.2, 27), (-5.2, 27)], dim(cuffs, far), relief=1.8)
        brush.line([(-5.6, 18), (5.6, 18)], INK, 0.9)

    def hand(brush, far):
        brush.shape([(-5, -2), (5, -2), (6, 5), (3.5, 11), (-4, 11), (-6, 5)], dim(hands, far), relief=1.8)

    for bone, paint in (("thigh", thigh), ("shin", shin), ("foot", foot), ("arm", arm), ("forearm", forearm), ("hand", hand)):
        both(draw, bone, paint)


def robe(draw: Brushes, main: Color, dark: Color, trim: Color, belt: Color) -> None:
    """Длинная мантия до земли с каймой и поясом."""
    draw("spine").shape([(-13, -8), (13, -8), (15, 30), (-14, 30)], main, relief=5)
    hips = draw("hips")
    hem = [(-15, 14), (15, 14), (21, -30), (29, -72), (18, -78), (8, -73), (-4, -79), (-16, -74), (-27, -78), (-22, -36)]
    hips.shape(hem, main, relief=6)
    hips.shape([(-3, 14), (11, 14), (15, -34), (17, -74), (8, -73), (-4, -79), (-5, -36)], dark, relief=3, ink=0.9)
    hips.line([(28, -68), (18, -74), (8, -69), (-4, -75), (-16, -70), (-26, -74)], trim, 1.8)
    for x, low in ((-12, -66), (20, -62)):
        hips.line([(x * 0.7, 0), (x, low)], dark, 1.3)
    hips.shape([(-15.5, 16), (15.5, 16), (16, 8), (-16, 8)], belt, relief=1.8)
    draw("chest").shape([(-14, -6), (14, -6), (19, 12), (17, 27), (8, 34), (-9, 34), (-18, 27), (-18, 12)], main, relief=6)


def staff(draw: Brushes, wood: Color, top: float = 74) -> Sketch:
    """Посох в ближней руке. Навершие рисует сам облик."""
    brush = draw("weapon")
    brush.shape([(-2.4, -58), (2.4, -58), (2.8, top), (-2.8, top)], wood, relief=1.8)
    for along in (-6, 8):
        brush.shape([(-3.4, along), (3.4, along), (3.4, along + 4), (-3.4, along + 4)], dim(wood, True), relief=1)
    return brush
