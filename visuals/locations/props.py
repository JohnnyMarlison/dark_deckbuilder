"""Предметы, из которых data/locations/<id>/<id>_visual.json собирает фон.

Каждая функция — один вид из списка layers: draw(холст, случайность, цвет, параметры из JSON).
Чтобы добавить новый вид, достаточно написать функцию с пометкой @prop.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable

from engine.theme import Color
from visuals.atmosphere import HEIGHT, WIDTH
from visuals.atmosphere import ridge as ridge_line
from visuals.locations.canvas import HORIZON, Canvas, Light, Points, arch_points, color_of, mix, shade

PROPS: dict[str, Callable] = {}
_BONE: Color = (166, 156, 134)
_DARK: Color = (9, 8, 12)


def prop(draw: Callable) -> Callable:
    PROPS[draw.__name__] = draw
    return draw


def _around(rng: random.Random, x: float, y: float, radius: float, count: int = 7, flat: float = 0.8) -> Points:
    """Неровный камень или пролом."""
    points = []
    for index in range(count):
        angle = math.tau * index / count + rng.uniform(-0.25, 0.25)
        far = radius * rng.uniform(0.72, 1.12)
        points.append((x + math.cos(angle) * far, y + math.sin(angle) * far * flat))
    return points


# --- даль ---


@prop
def ridge(c: Canvas, rng, color, base: float = 600, height: float = 120):
    c.poly(ridge_line(rng, base, height), color)


@prop
def moon(c: Canvas, rng, color, x: float, y: float, radius: float = 60):
    c.glow((x, y), radius * 6, color, 0.4)
    c.ellipse((x, y), radius, radius, color)
    for _ in range(7):
        angle, far, size = rng.uniform(0, math.tau), rng.uniform(0, radius * 0.6), rng.uniform(0.08, 0.24) * radius
        c.ellipse((x + math.cos(angle) * far, y + math.sin(angle) * far), size, size, shade(color, 0.93))


@prop
def light(c: Canvas, rng, color, x: float, y: float, radius: float = 400, strength: float = 0.5):
    c.glow((x, y), radius, color, strength)


@prop
def treeline(c: Canvas, rng, color, base: float = HORIZON, height: float = 200, count: int = 60):
    """Дальний ельник."""
    for index in range(count):
        x = WIDTH * (index + rng.uniform(-0.3, 0.3)) / (count - 1)
        top, half = height * rng.uniform(0.55, 1.1), height * rng.uniform(0.13, 0.2)
        for tier in range(4):
            low, wide = base - top * tier * 0.22, half * (1 - tier * 0.21)
            c.poly([(x - wide, low), (x, low - top * 0.42), (x + wide, low)], color)
    c.rect(0, base - 6, WIDTH, 30, color)


@prop
def peaks(c: Canvas, rng, color, snow: str, base: float = HORIZON, tops: list | None = None):
    """Ледяные вершины: светлая грань слева, тень справа, снежная шапка. tops: [x, высота, ширина]."""
    white = color_of(snow)
    for x, height, width in tops or ():
        top, half = (x, base - height), width / 2
        spine = [(x + rng.uniform(-0.09, 0.09) * width, base - height * (1 - step / 5)) for step in range(1, 5)]
        c.poly([(x - half, base), top, *spine, (x + half * 0.1, base)], shade(color, 1.18))
        c.poly([top, (x + half, base), (x + half * 0.1, base), *reversed(spine)], shade(color, 0.74))
        for side, tone in ((-1, 1.0), (1, 0.72)):
            jag = [
                (x + side * half * part * 0.9, base - height * (1 - part) + drop * height)
                for part, drop in ((0.36, 0), (0.27, 0.1), (0.2, 0.02), (0.1, 0.13))
            ]
            c.poly([top, *jag, spine[0]], shade(white, tone))


# --- лес и деревня ---


@prop
def tree(c: Canvas, rng, color, x: list, base: float = HORIZON + 10, height: float = 330, width: float = 26):
    """Голые кривые деревья."""

    def branch(x0, y0, angle, length, thick, depth):
        x1 = x0 + math.sin(angle) * length
        y1 = y0 - math.cos(angle) * length
        side = math.cos(angle) * thick / 2, math.sin(angle) * thick / 2
        c.poly(
            [
                (x0 - side[0], y0 - side[1]),
                (x1 - side[0] * 0.66, y1 - side[1] * 0.66),
                (x1 + side[0] * 0.66, y1 + side[1] * 0.66),
                (x0 + side[0], y0 + side[1]),
            ],
            color,
        )
        c.ellipse((x1, y1), thick * 0.33, thick * 0.33, color)
        if depth:
            for turn in (rng.uniform(-0.75, -0.25), rng.uniform(0.2, 0.7)):
                branch(x1, y1, angle + turn, length * rng.uniform(0.6, 0.82), thick * 0.64, depth - 1)

    for place in x:
        size = rng.uniform(0.85, 1.15)
        for side in (-1, 1):
            c.poly([(place - width * 0.4, base - 34), (place + side * width * 1.7, base + 8), (place + width * 0.4, base - 34)], color)
        branch(place, base, rng.uniform(-0.09, 0.09), height * 0.36 * size, width * size, 6)


@prop
def web(c: Canvas, rng, color, x: float, y: float, size: float = 90, start: float = 0, sweep: float = 180):
    """Паутина между ветвями: нити от start на sweep градусов."""
    rays = [math.radians(start + sweep * index / 7) for index in range(8)]
    for angle in rays:
        c.line([(x, y), (x + math.cos(angle) * size * 1.1, y + math.sin(angle) * size * 1.1)], color, 0.8)
    for ring in range(1, 6):
        far = size * ring / 5.4
        for a, b in zip(rays, rays[1:]):
            middle = (a + b) / 2
            points = [
                (x + math.cos(turn) * reach, y + math.sin(turn) * reach) for turn, reach in ((a, far), (middle, far * 0.88), (b, far))
            ]
            c.line(points, color, 0.7)


@prop
def puddle(c: Canvas, rng, color, spots: list):
    """Болотные окна. spots: [x, y, ширина]."""
    for x, y, width in spots:
        c.ellipse((x, y + 3), width * 0.53, width * 0.082, shade(color, 0.45))
        c.ellipse((x, y), width / 2, width * 0.07, color)
        c.ellipse((x - width * 0.08, y - width * 0.012), width * 0.3, width * 0.028, shade(color, 1.35))


@prop
def grass(
    c: Canvas,
    rng,
    color,
    top: float = HORIZON,
    bottom: float = HORIZON + 30,
    count: int = 500,
    height: float = 26,
    spread: list | None = None,
):
    left, right = spread or (0, WIDTH)
    for _ in range(count):
        x, y = rng.uniform(left, right), rng.uniform(top, bottom)
        tip = height * rng.uniform(0.4, 1.1)
        c.poly([(x - 2, y), (x + rng.uniform(-9, 9), y - tip), (x + 2, y)], shade(color, rng.uniform(0.7, 1.25)))


@prop
def hut(c: Canvas, rng, color, x: float, width: float = 250, height: float = 140, base: float = HORIZON + 14, lean: float = 0):
    """Покосившаяся изба с провалившейся крышей."""
    left, right, top = x - width / 2, x + width / 2, base - height
    c.poly([(left, base), (left + lean, top), (right + lean, top), (right, base)], color)
    logs = max(4, round(height / 18))
    for row in range(logs):
        y = top + height * row / logs
        shift = lean * (1 - row / logs)
        c.line([(left + shift, y), (right + shift, y)], shade(color, 0.6), 1.6)
        c.line([(left + shift, y + 3), (right + shift, y + 3)], shade(color, 1.2), 1)
    c.poly([(x - 26, base), (x - 24 + lean * 0.5, base - 84), (x + 22 + lean * 0.5, base - 84), (x + 24, base)], _DARK)
    for side in (-0.33, 0.33):
        cx, cy = x + width * side + lean * 0.6, base - height * 0.56
        c.rect(cx - 17, cy - 16, 34, 32, _DARK)
        c.line([(cx - 20, cy + rng.uniform(-9, 9)), (cx + 20, cy + rng.uniform(-9, 9))], shade(color, 0.85), 5)
    peak = top - height * 0.78
    roof = [(left - 24 + lean, top + 6), (x - 22 + lean, peak), (x + 26 + lean, peak + 6), (right + 24 + lean, top + 8)]
    c.poly(roof, shade(color, 0.62))
    for row in range(1, 6):
        part = row / 6
        a = left - 24 + lean + (x - 2 - left) * part, top + 6 + (peak - top) * part
        b = right + 24 + lean + (x + 2 - right) * part, top + 8 + (peak - top) * part
        c.line([a, b], shade(color, 0.42), 2)
    hole = _around(rng, x + width * 0.16 + lean, (top + peak) / 2 + 12, 34, 8, 0.75)
    c.poly(hole, _DARK)
    for shift in (-14, 4, 20):
        c.line(
            [(x + width * 0.16 + lean + shift - 8, (top + peak) / 2 - 10), (x + width * 0.16 + lean + shift + 6, (top + peak) / 2 + 36)],
            shade(color, 0.75),
            4,
        )


@prop
def fence(c: Canvas, rng, color, spread: list, base: float = HORIZON + 22, height: float = 60):
    left, right = spread
    count = round((right - left) / 34)
    for level in (0.35, 0.75):
        points = [(left + (right - left) * step / 5, base - height * level + rng.uniform(-6, 6)) for step in range(6)]
        c.line(points[: rng.choice((4, 6, 6))], shade(color, 0.75), 6)
    for index in range(count):
        if rng.random() < 0.16:
            continue
        x, tilt, top = left + 34 * index, rng.uniform(-9, 9), height * rng.uniform(0.75, 1.15)
        c.poly(
            [(x - 6, base), (x - 5 + tilt, base - top), (x + tilt, base - top - 11), (x + 5 + tilt, base - top), (x + 6, base)],
            shade(color, rng.uniform(0.85, 1.15)),
        )


# --- лагерь ---


@prop
def tent(c: Canvas, rng, color, x: float, width: float = 280, height: float = 190, base: float = HORIZON + 16):
    half = width / 2
    top = x, base - height
    for side in (-1, 1):
        c.line([(x + side * half * 0.8, base - height * 0.22), (x + side * half * 1.32, base + 10)], shade(color, 0.5), 2)
    c.line([(x - 5, top[1] - 26), (x, base)], shade(color, 0.45), 6)
    c.poly([(x - half, base), top, (x + half, base)], color)
    c.poly([top, (x + half, base), (x + half * 0.34, base)], shade(color, 0.66))
    for part in (-0.62, -0.3, 0.55, 0.78):
        c.line([top, (x + half * part, base)], shade(color, 0.52 if part > 0 else 0.82), 1.6)
    c.poly([(x - half * 0.24, base), (x - 2, base - height * 0.7), (x + half * 0.26, base)], _DARK)
    c.poly([(x - half * 0.24, base), (x - 2, base - height * 0.7), (x - half * 0.46, base - 6)], shade(color, 1.25))
    patch = _around(rng, x + half * 0.5, base - height * 0.28, 17, 5, 1)
    c.poly(patch, shade(color, 0.85))
    c.line([*patch, patch[0]], shade(color, 0.4), 1.4)


@prop
def barrel(c: Canvas, rng, color, spots: list):
    """spots: [x, y, высота]."""
    for x, y, height in spots:
        half = height * 0.36
        body = [
            (x - half * 0.8, y),
            (x - half, y - height * 0.5),
            (x - half * 0.8, y - height),
            (x + half * 0.8, y - height),
            (x + half, y - height * 0.5),
            (x + half * 0.8, y),
        ]
        c.poly(body, color)
        c.poly([(x + half * 0.2, y), (x + half * 0.25, y - height), *body[3:]], shade(color, 0.7))
        c.ellipse((x, y - height), half * 0.8, half * 0.2, shade(color, 0.5))
        for level, wide in ((0.2, 0.92), (0.78, 0.93)):
            c.line([(x - half * wide, y - height * level), (x + half * wide, y - height * level)], shade(color, 0.42), 4)


@prop
def crate(c: Canvas, rng, color, spots: list):
    """spots: [x, y, сторона]."""
    for x, y, size in spots:
        c.rect(x - size / 2, y - size, size, size, color)
        for part in (0.33, 0.66):
            c.line([(x - size / 2, y - size * part), (x + size / 2, y - size * part)], shade(color, 0.6), 1.6)
        c.line([(x - size * 0.44, y - size * 0.06), (x + size * 0.44, y - size * 0.94)], shade(color, 0.72), 6)
        c.line(
            [(x - size / 2, y), (x - size / 2, y - size), (x + size / 2, y - size), (x + size / 2, y), (x - size / 2, y)],
            shade(color, 0.5),
            4,
        )


@prop
def banner(c: Canvas, rng, color, x: float, base: float = HORIZON + 14, height: float = 300, width: float = 90, drop: float = 150):
    """Шест с рваным полотнищем."""
    c.line([(x, base), (x, base - height)], (44, 34, 28), 8)
    c.line([(x - width * 0.62, base - height + 12), (x + width * 0.62, base - height + 12)], (44, 34, 28), 6)
    top = base - height + 14
    hem = [(x + width / 2 - width * index / 6, top + drop * rng.uniform(0.78, 1.04) * (1 if index % 2 else 0.86)) for index in range(7)]
    c.poly([(x - width / 2, top), (x + width / 2, top), *hem], color)
    for part in (-0.24, 0.12, 0.34):
        c.poly([(x + width * part, top), (x + width * part + 9, top), (x + width * part + 5, top + drop * 0.74)], shade(color, 0.7))
    _skull(c, x, top + drop * 0.4, width * 0.21, shade(_BONE, 0.85), shade(color, 0.6))


@prop
def campfire(c: Canvas, rng, color, x: float, y: float, size: float = 70):
    for angle in range(0, 360, 36):
        c.poly(
            _around(rng, x + math.cos(math.radians(angle)) * size * 0.8, y + math.sin(math.radians(angle)) * size * 0.2, 11, 6),
            shade((70, 64, 62), rng.uniform(0.7, 1)),
        )
    for side, tilt in ((-1, 0.2), (1, 0.24), (-0.4, 0.42), (0.5, 0.4)):
        c.line([(x + side * size * 0.6, y + 4), (x - side * size * 0.14, y - size * tilt)], (52, 34, 26), 9)
    c.glow((x, y - size * 0.3), size * 7, color, 0.34)
    c.lights.append(Light(x, y - 6, size * 1.25, round(size * 3.6), color, (255, 226, 150)))


# --- камень ---


@prop
def wall(c: Canvas, rng, color, top: float = 0, base: float = HORIZON, brick: list | None = None, spread: list | None = None,
         battlements: bool = False, breaches: list | None = None, contrast: float = 0.13):  # fmt: skip
    """Кладка. breaches: [x, y, радиус] — проломы, сквозь которые видно то, что нарисовано раньше."""
    (width, height), (left, right) = brick or (110, 44), spread or (0, WIDTH)
    sheet = c.layer()
    sheet.rect(left, top, right - left, base - top, shade(color, 0.62))
    rows = math.ceil((base - top) / height)
    for row in range(rows):
        y, x = base - height * (row + 1), left - (width / 2 if row % 2 else 0)
        while x < right:
            tone = shade(color, 1 + rng.uniform(-contrast, contrast))
            x0, x1 = max(x, left) + 1.5, min(x + width, right) - 1.5
            y0 = max(y, top) + 1.5
            if x1 > x0 and base > y0:
                sheet.rect(x0, y0, x1 - x0, y + height - 1.5 - y0, tone)
                sheet.rect(x0, y0, x1 - x0, 2, shade(tone, 1.18))
                if rng.random() < 0.07:
                    crack = x0 + rng.uniform(0.2, 0.8) * (x1 - x0)
                    sheet.line(
                        [(crack, y0), (crack + rng.uniform(-8, 8), y + height * 0.5), (crack + rng.uniform(-14, 14), y + height)],
                        shade(color, 0.5),
                        1.5,
                    )
            x += width
    if battlements:
        for x in range(round(left), round(right), 84):
            if rng.random() > 0.14:
                sheet.rect(x, top - 40, min(50, right - x), 42, shade(color, rng.uniform(0.9, 1.05)))
    for x, y, radius in breaches or ():
        hole = _around(rng, x, y, radius, 13, 1.0)
        sheet.poly([(x + (px - x) * 1.13, y + (py - y) * 1.13) for px, py in hole], shade(color, 0.5))
        sheet.cut(hole)
    c.paste(sheet)


@prop
def vault(c: Canvas, rng, color, x: list, width: float = 420, height: float = 560, base: float = HORIZON, inside: str = "#080a12"):
    """Стрельчатые своды на столбах: в глубине темно."""
    for place in x:
        for step, tone in ((1.0, 1.12), (0.93, 0.82), (0.86, 0.6)):
            c.poly(arch_points(place, base, width * step, height * (0.94 + 0.06 * step), 0.55), shade(color, tone))
        c.poly(arch_points(place, base, width * 0.8, height * 0.92, 0.55), color_of(inside))


@prop
def pillar(c: Canvas, rng, color, x: list, width: float = 60, base: float = HORIZON + 12, top: float = 0, cut: list | None = None):
    """Колонны. cut — высота обломков по порядку; 0 — колонна целая."""
    for index, place in enumerate(x):
        left, high = (cut or [0] * len(x))[index % len(cut or x)], top
        half = width / 2
        if left:
            high = base - left
            edge = [
                (place - half, high + 16),
                (place - half * 0.4, high - 4),
                (place, high + 12),
                (place + half * 0.5, high - 18),
                (place + half, high + 5),
            ]
        else:
            edge = [(place - half, high), (place + half, high)]
        c.poly([(place - half, base), *edge, (place + half, base)], color)
        for part, tone in ((-0.72, 1.22), (-0.3, 1.08), (0.16, 0.86), (0.56, 0.68)):
            c.rect(place + half * part, high + 22 if left else high, half * 0.3, base - high - (22 if left else 0), shade(color, tone))
        for grow, low, tall in ((1.42, 0, 14), (1.22, 14, 12)):
            c.rect(place - half * grow, base - low - tall, width * grow, tall, shade(color, 1.1 if low else 0.92))
        if not left:
            c.rect(place - half * 1.3, high, width * 1.3, 22, shade(color, 1.1))


@prop
def arcade(c: Canvas, rng, color, base: float = HORIZON, tiers: int = 3, height: float = 128, sag: float = 70, sky: str = "#0d0b0e"):
    """Трибуны амфитеатра: ярусы арок, изогнутые к зрителю, с обрушенным верхом."""
    dark = color_of(sky)

    def curve(x: float) -> float:
        return sag * (1 - ((x - WIDTH / 2) / (WIDTH / 2)) ** 2)  # середина дальше, поэтому ниже

    for tier in reversed(range(tiers)):
        low, high = base - height * tier, base - height * (tier + 1)
        tone = shade(color, 1 - tier * 0.13)
        step = 96
        ruined = [rng.uniform(0, 46) if tier == tiers - 1 and rng.random() < 0.6 else 0 for _ in range(WIDTH // step + 2)]
        for index in range(WIDTH // step + 1):
            x0, x1 = index * step, (index + 1) * step
            y0, y1 = curve(x0) * (tier + 1) / tiers, curve(x1) * (tier + 1) / tiers
            c.poly([(x0, base), (x0, high + y0 + ruined[index]), (x1 + 1, high + y1 + ruined[index + 1]), (x1 + 1, base)], tone)
            middle = x0 + step / 2
            drop = curve(middle) * (tier + 0.5) / tiers
            if ruined[index] < 30 and ruined[index + 1] < 30:
                c.arch(middle + 3, low + drop + 2, 52, height * 0.66, shade(tone, 1.2))
                c.arch(middle, low + drop + 2, 50, height * 0.64, dark)
        for part, tint in ((0, 1.25), (7, 0.7)):
            line = [(x, high + curve(x) * (tier + 1) / tiers + part + height * 0.12) for x in range(0, WIDTH + 1, 40)]
            c.line(line, shade(tone, tint), 3)


@prop
def gate(c: Canvas, rng, color, x: float, width: float = 260, height: float = 330, base: float = HORIZON + 6, door: str = "#3c2a1e"):
    """Проём ворот с выбитыми створками."""
    wood = color_of(door)
    c.arch(x, base, width * 1.3, height * 1.13, shade(color, 1.15))
    for index in range(13):
        angle = math.pi * index / 12
        spring = base - height * 1.13 + width * 0.65
        a = x - math.cos(angle) * width * 0.5, spring - math.sin(angle) * width * 0.5
        b = x - math.cos(angle) * width * 0.65, spring - math.sin(angle) * width * 0.65
        c.line([a, b], shade(color, 0.6), 2)
    c.arch(x, base, width, height, _DARK)
    for side, hang in ((-1, 0.86), (1, 0.62)):
        edge = x + side * width / 2
        inner = edge - side * width * 0.27
        c.poly(
            [
                (edge, base),
                (edge, base - height * hang * 0.8),
                (inner, base - height * hang * 0.7),
                (inner - side * 9, base - height * 0.3),
                (inner, base + 8),
            ],
            wood,
        )
        for part in (0.33, 0.66):
            c.line(
                [(edge - side * width * 0.27 * part, base), (edge - side * width * 0.27 * part, base - height * hang * 0.72)],
                shade(wood, 0.6),
                2,
            )
        for level in (0.16, 0.48):
            c.line([(edge, base - height * level), (inner, base - height * level)], (58, 60, 66), 6)


@prop
def cart(c: Canvas, rng, color, x: float, y: float = HORIZON + 40, size: float = 1.0):
    """Опрокинутая телега."""

    def at(*points):
        return [(x + px * size, y + py * size) for px, py in points]

    def wheel(px, py, radius):
        cx, cy = at((px, py))[0]
        radius *= size
        for thick, tone in ((radius, 0.5), (radius * 0.82, 0)):
            c.ellipse((cx, cy), thick * 0.86, thick, shade(color, tone) if tone else _DARK)
        for spoke in range(0, 180, 30):
            dx, dy = math.cos(math.radians(spoke)) * radius * 0.8, math.sin(math.radians(spoke)) * radius * 0.92
            c.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], shade(color, 0.6), 4 * size)
        c.ellipse((cx, cy), radius * 0.17, radius * 0.17, color)

    wheel(-62, -20, 40)
    c.poly(at((-104, -30), (92, 14), (106, -34), (-86, -88)), color)
    for part in (0.33, 0.66):
        c.line(at((-104 + 18 * part, -30 - 58 * part), (92 + 14 * part, 14 - 48 * part)), shade(color, 0.6), 2.4 * size)
    c.line(at((84, 8), (178, 26)), shade(color, 0.75), 8 * size)
    wheel(46, 6, 36)


@prop
def rubble(c: Canvas, rng, color, spots: list):
    """Каменные осыпи. spots: [x, y, ширина]."""
    for x, y, width in spots:
        stones = sorted(((rng.uniform(-0.5, 0.5), rng.random()) for _ in range(max(6, round(width / 9)))), key=lambda stone: -stone[1])
        for side, level in stones:
            size = width * rng.uniform(0.05, 0.11)
            top = y - level * width * 0.2 * (1 - abs(side) * 1.7)
            stone = _around(rng, x + side * width, top, size, 6)
            c.poly(stone, shade(color, rng.uniform(0.62, 0.9)))
            c.poly([(px - size * 0.12, x_y - size * 0.2) for px, x_y in _shrink(stone, 0.7)], shade(color, rng.uniform(0.98, 1.15)))


def _shrink(points: Points, part: float) -> Points:
    cx, cy = sum(x for x, _ in points) / len(points), sum(y for _, y in points) / len(points)
    return [(cx + (x - cx) * part, cy + (y - cy) * part) for x, y in points]


@prop
def statue(c: Canvas, rng, color, x: float, base: float = HORIZON, height: float = 330):
    """Страж гробницы в нише: платок, скрещённые руки, посох."""
    unit = height / 10
    c.arch(x, base, unit * 4.9, height * 1.14, shade(color, 1.05))
    c.arch(x, base, unit * 4.2, height * 1.08, shade(color, 0.3))

    def at(*points):
        return [(x + px * unit, base - py * unit) for px, py in points]

    c.poly(at((-1.7, 0), (-1.5, 1), (1.5, 1), (1.7, 0)), shade(color, 0.95))
    body = at((-1, 1), (-1.05, 4), (-1.45, 6.3), (-1, 7), (1, 7), (1.45, 6.3), (1.05, 4), (1, 1))
    c.poly(body, color)
    c.poly(at((0.25, 1), (0.25, 7), (1, 7), (1.45, 6.3), (1.05, 4), (1, 1)), shade(color, 0.72))
    c.poly(at((-0.45, 1), (-0.45, 4.6), (0.45, 4.6), (0.45, 1)), shade(color, 1.14))
    for level in (1.6, 2.3, 3, 3.7):
        c.line(at((-0.4, level), (0.4, level)), shade(color, 0.72), 2)
    for side in (-1, 1):
        c.line(at((side * 1.2, 6.1), (-side * 0.7, 5.3)), shade(color, 1.1 if side < 0 else 0.86), unit * 0.46)
        c.line(at((-side * 0.75, 4.4), (-side * 0.7, 6.9)), (120, 96, 52), unit * 0.17)
    c.poly(at((-0.62, 7), (-0.95, 7.1), (-0.86, 8.6), (0, 9.2), (0.86, 8.6), (0.95, 7.1), (0.62, 7)), shade(color, 0.86))
    c.poly(at((-0.5, 7.2), (-0.52, 8.3), (0, 8.7), (0.52, 8.3), (0.5, 7.2), (0, 6.9)), shade(color, 1.12))
    for side in (-0.24, 0.24):
        c.line(at((side - 0.1, 7.95), (side + 0.1, 7.95)), _DARK, 3)


@prop
def sarcophagus(c: Canvas, rng, color, x: float, y: float = HORIZON + 44, width: float = 260, ajar: float = 0):
    """ajar — насколько сдвинута крышка."""
    half, height = width / 2, width * 0.27
    c.ellipse((x, y + 2), half * 1.12, 13, shade(color, 0.28))
    c.poly([(x - half * 0.92, y), (x - half, y - height), (x + half, y - height), (x + half * 0.92, y)], shade(color, 0.76))
    for part in range(-3, 4):
        c.rect(x + part * half * 0.27 - half * 0.09, y - height * 0.78, half * 0.18, height * 0.56, shade(color, 0.56))
    if ajar:
        c.poly(
            [(x - half, y - height), (x + half, y - height), (x + half * 0.9, y - height - 12), (x - half * 0.9, y - height - 12)], _DARK
        )
    shift, lift = ajar * half, 8 if ajar else 0
    lid = [(-1.05, 0), (1.05, 0), (1.02, 0.24), (0.8, 0.4), (-0.8, 0.4), (-1.02, 0.24)]
    c.poly([(x + shift + px * half, y - height - lift * (1 + px) - py * height) for px, py in lid], shade(color, 1.05))
    c.line([(x + shift - half * 0.78, y - height * 1.36), (x + shift + half * 0.78, y - height * 1.36 - lift * 1.6)], shade(color, 1.3), 3)


# --- огни ---


@prop
def torch(c: Canvas, rng, color, spots: list, size: float = 34, radius: int = 190):
    """Факелы на стене. spots: [x, y]."""
    for x, y in spots:
        c.line([(x, y + 58), (x, y + 6)], (58, 48, 44), 8)
        c.line([(x - 13, y + 10), (x + 13, y + 10)], (84, 76, 72), 6)
        c.glow((x, y - 14), radius * 1.9, color, 0.3)
        c.lights.append(Light(x, y + 4, size, radius, color, mix(color, (255, 250, 225), 0.65)))


@prop
def candles(c: Canvas, rng, color, spots: list, wax: str = "#8c8272"):
    """Свечи на земле. spots: [x, y]."""
    tone = color_of(wax)
    for x, y in spots:
        for shift, height in ((-13, 20), (0, 34), (12, 14)):
            c.rect(x + shift - 4, y - height, 8, height, shade(tone, rng.uniform(0.7, 1)))
            c.lights.append(Light(x + shift, y - height, 13, 46 if shift else 110, color, mix(color, (255, 255, 235), 0.7)))
        c.glow((x, y - 20), 200, color, 0.24)


@prop
def brazier(c: Canvas, rng, color, spots: list, core: str = "", size: float = 74):
    """Жаровни. spots: [x, y]. core — цвет сердцевины пламени: у чёрного огня она тёмная."""
    metal = (52, 46, 54)
    for x, y in spots:
        for side in (-1, 0, 1):
            c.line([(x + side * 12, y - 60), (x + side * 32, y + 6 - abs(side) * 4)], shade(metal, 0.8), 6)
        c.glow((x, y - 110), 380, color, 0.36)
        c.poly([(x - 48, y - 92), (x + 48, y - 92), (x + 30, y - 58), (x - 30, y - 58)], metal)
        c.poly([(x + 8, y - 92), (x + 48, y - 92), (x + 30, y - 58), (x + 6, y - 58)], shade(metal, 0.6))
        c.line([(x - 52, y - 93), (x + 52, y - 93)], shade(metal, 1.5), 6)
        heart = color_of(core) if core else mix(color, (255, 250, 225), 0.6)
        c.lights.append(Light(x, y - 92, size, 230, color, heart))


@prop
def window(c: Canvas, rng, color, x: list, base: float = 470, width: float = 84, height: float = 290):
    """Стрельчатые окна, за которыми горит зарево."""
    for place in x:
        c.arch(place, base + 12, width * 1.36, height * 1.12, shade(color, 0.2), 1)
        c.arch(place, base, width, height, shade(color, 0.7), 1)
        c.glow((place, base - height * 0.3), width * 1.1, color, 0.5)
        c.line([(place, base), (place, base - height)], shade(color, 0.16), 5)
        for level in (0.24, 0.48, 0.7):
            c.line([(place - width / 2, base - height * level), (place + width / 2, base - height * level)], shade(color, 0.16), 4)
        c.glow((place, base - height * 0.3), 330, color, 0.16)


@prop
def shaft(c: Canvas, rng, color, beams: list, strength: float = 0.2):
    """Косые лучи света из пролома в потолке. beams: [x сверху, x снизу, ширина]."""
    sheet = c.layer()
    for top, bottom, width in beams:
        for step in range(6):
            part = 1 - step / 6
            tone = (*color, round(255 * strength * (step + 1) / 6))
            sheet.poly(
                [
                    (top - width * 0.3 * part, 0),
                    (top + width * 0.3 * part, 0),
                    (bottom + width * 0.5 * part, HEIGHT * 0.74),
                    (bottom - width * 0.5 * part, HEIGHT * 0.74),
                ],
                tone,
            )
    c.paste(sheet)


@prop
def runes(c: Canvas, rng, color, spots: list, size: float = 40):
    """Светящиеся знаки. spots: [x, y]."""
    for x, y in spots:
        c.glow((x, y), size * 2.6, color, 0.34)
        strokes = [[(0, -1), (0, 1)]]
        for _ in range(3):
            level, side = rng.uniform(-0.9, 0.5), rng.choice((-1, 1))
            strokes.append([(0, level), (side * 0.55, level + rng.choice((-0.4, 0.4)))])
        for stroke in strokes:
            points = [(x + px * size * 0.5, y + py * size * 0.5) for px, py in stroke]
            c.line(points, shade(color, 0.55), 6)
            c.line(points, color, 2.6)


# --- смерть и холод ---


def _skull(c: Canvas, x: float, y: float, size: float, color: Color, hollow: Color = _DARK) -> None:
    c.ellipse((x, y), size, size * 0.92, color)
    c.rect(x - size * 0.5, y + size * 0.5, size, size * 0.62, shade(color, 0.92))
    for side in (-1, 1):
        c.ellipse((x + side * size * 0.4, y + size * 0.12), size * 0.27, size * 0.29, hollow)
    c.poly([(x, y + size * 0.36), (x - size * 0.13, y + size * 0.62), (x + size * 0.13, y + size * 0.62)], hollow)
    for part in (-0.22, 0, 0.22):
        c.line([(x + part * size, y + size * 0.8), (x + part * size, y + size * 1.1)], hollow, size * 0.07)


@prop
def bones(c: Canvas, rng, color, spots: list):
    """Груды костей и черепов. spots: [x, y, ширина]."""
    for x, y, width in spots:
        c.ellipse((x, y + 4), width * 0.6, width * 0.09, shade(color, 0.22))
        for _ in range(round(width / 7)):
            side = rng.uniform(-0.5, 0.5)
            cx, cy = x + side * width, y - rng.uniform(0, 0.2) * width * (1 - abs(side) * 1.6)
            turn, half = rng.uniform(-0.7, 0.7), width * rng.uniform(0.08, 0.14)
            ends = [(cx + math.cos(turn) * half * end, cy + math.sin(turn) * half * end) for end in (-1, 1)]
            tone = shade(color, rng.uniform(0.55, 0.9))
            c.line(ends, tone, 4.5)
            for end in ends:
                c.ellipse(end, 4.2, 4.2, tone)
        for side, level in ((-0.32, 0.03), (0.3, 0.04), (-0.05, 0.13), (0.12, 0)):
            _skull(
                c,
                x + side * width,
                y - level * width - width * 0.07,
                width * rng.uniform(0.075, 0.095),
                shade(color, rng.uniform(0.85, 1.05)),
            )


@prop
def crystals(c: Canvas, rng, color, spots: list, edge: float = 1.5):
    """Острые грани льда или обсидиана. spots: [x, y, высота]."""
    for x, y, height in spots:
        for side, part in ((-0.36, 0.55), (0.38, 0.62), (-0.17, 0.82), (0.2, 0.9), (0, 1.0)):
            tall, half = height * part * rng.uniform(0.9, 1.08), height * 0.1 * rng.uniform(0.85, 1.2)
            foot, tip = x + side * height * 0.62, (x + side * height * 1.05, y - tall)
            c.poly([(foot - half, y), (foot - half * 0.9, y - tall * 0.5), tip, (foot, y)], shade(color, 1.25))
            c.poly([(foot, y), tip, (foot + half * 0.95, y - tall * 0.46), (foot + half, y)], shade(color, 0.66))
            c.line([(foot, y), tip], shade(color, edge), 1.6)


@prop
def drift(c: Canvas, rng, color, spots: list):
    """Сугробы и песчаные наносы. spots: [x, y, ширина]."""
    for x, y, width in spots:
        height = width * 0.13
        hill = [(x - width / 2 + width * step / 24, y - height * math.sin(math.pi * step / 24) ** 1.4) for step in range(25)]
        foot = [(px, y + height * 0.24 * math.sin(math.pi * step / 24)) for step, (px, _) in enumerate(hill)]
        c.poly([*hill, *reversed(foot)], shade(color, 0.86))
        c.poly([(px - width * 0.03, py + height * 0.1) for px, py in hill[3:17]], color)


@prop
def tiles(c: Canvas, rng, color, rows: int = 7, columns: int = 12):
    """Плиты пола, уходящие к горизонту."""
    depth = HEIGHT - HORIZON
    lines = [HORIZON + depth * (row / rows) ** 1.7 for row in range(rows + 1)]
    for row, y in enumerate(lines):
        c.line([(0, y), (WIDTH, y)], color, 1 + row * 0.35)
    for column in range(-columns, columns + 1):
        top, bottom = WIDTH / 2 + column * 104, WIDTH / 2 + column * 250
        c.line([(top, HORIZON), (bottom, HEIGHT)], color, 2)


@prop
def spears(c: Canvas, rng, color, spots: list, height: float = 150):
    """Воткнутое в землю оружие. spots: [x, y]."""
    for x, y in spots:
        lean = rng.uniform(-0.35, 0.35) * height
        c.line([(x, y), (x + lean, y - height)], color, 5)
        tip = x + lean, y - height
        dx, dy = lean / height, -1
        c.poly([(tip[0] - 7, tip[1]), (tip[0] + dx * 34, tip[1] + dy * 34), (tip[0] + 7, tip[1])], (134, 138, 146))
