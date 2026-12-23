"""Фон главного меню: замок под луной и карты четырёх героев, воткнутые в землю.

Неподвижная часть рисуется один раз, каждый кадр двигаются только туман,
искры и свечение карт. При выключенных анимациях всё это замирает.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

import pygame

from config import VIRTUAL_SIZE
from engine import theme

WIDTH, HEIGHT = VIRTUAL_SIZE
_CARD = (140, 206)

# x, видимая высота над землёй, наклон, цвет героя, знак
_HERO_CARDS = (
    (1010, 158, 11, (190, 150, 74), "sword"),
    (1238, 184, -6, (226, 98, 40), "prism"),
    (1478, 176, 5, (226, 204, 116), "sun"),
    (1716, 160, -12, (92, 196, 130), "daggers"),
)


class MenuBackdrop:
    def __init__(self):
        rng = random.Random(7)  # пейзаж всегда одинаковый
        self._still = _paint_scene(rng)
        # Для вложенных экранов — тот же пейзаж, размытый и затемнённый.
        blurred = pygame.transform.smoothscale(self._still, (WIDTH // 40, HEIGHT // 40))
        self._dimmed = pygame.transform.smoothscale(blurred, VIRTUAL_SIZE)
        self._dimmed.fill((105, 105, 105), special_flags=pygame.BLEND_MULT)
        self._shade = _side_shade()
        # высота, скорость в пикселях за секунду, туман
        self._fog = [(560, 9.0, _fog(rng, 300, 70)), (770, -16.0, _fog(rng, 310, 95))]
        self._embers = [_Ember(rng) for _ in range(46)]
        self._time = 0.0

    def update(self, dt: float) -> None:
        self._time += dt
        for ember in self._embers:
            ember.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self._still, (0, 0))
        for index, (x, visible, _, color, _) in enumerate(_HERO_CARDS):
            pulse = 0.62 + 0.38 * math.sin(self._time * 1.3 + index * 1.7)
            glow = _glow(230, color)
            glow.set_alpha(round(92 * pulse))
            theme.draw_centered(surface, glow, (x, _ground(x) - visible * 0.5))
        for top, speed, image in self._fog:
            shift = int(self._time * speed) % WIDTH
            surface.blit(image, (shift - WIDTH, top))
            surface.blit(image, (shift, top))
        for ember in self._embers:
            ember.draw(surface)
        surface.blit(self._shade, (0, 0))

    def draw_dimmed(self, surface: pygame.Surface) -> None:
        """Неподвижный размытый фон для вложенных экранов."""
        surface.blit(self._dimmed, (0, 0))


@lru_cache(maxsize=1)
def menu_backdrop() -> MenuBackdrop:
    """Один фон на все экраны меню."""
    return MenuBackdrop()


class _Ember:
    """Искра. После угасания тот же объект начинает путь заново (пул частиц)."""

    def __init__(self, rng: random.Random):
        self._rng = rng
        self._spawn()
        self.age = rng.uniform(0, self.life)
        self.y -= self.age * self.rise

    def _spawn(self) -> None:
        rng = self._rng
        self.x, self.y = rng.uniform(820, WIDTH), rng.uniform(850, HEIGHT)
        self.rise, self.sway = rng.uniform(26, 70), rng.uniform(8, 26)
        self.size = rng.choice((6, 8, 8, 12))
        self.age, self.life = 0.0, rng.uniform(5, 10)

    def update(self, dt: float) -> None:
        self.age += dt
        self.y -= self.rise * dt
        if self.age >= self.life:
            self._spawn()

    def draw(self, surface: pygame.Surface) -> None:
        fade = math.sin(math.pi * min(1.0, self.age / self.life))
        image = _glow(self.size, (255, 150, 70))
        image.set_alpha(round(235 * fade))
        x = self.x + math.sin(self.age * 1.4 + self.sway) * self.sway
        theme.draw_centered(surface, image, (x, self.y))


@lru_cache(maxsize=32)
def _glow(radius: int, color: theme.Color) -> pygame.Surface:
    """Мягкое круглое свечение."""
    small = 32
    spot = pygame.Surface((small * 2, small * 2), pygame.SRCALPHA)
    for y in range(small * 2):
        for x in range(small * 2):
            distance = math.hypot(x + 0.5 - small, y + 0.5 - small) / small
            spot.set_at((x, y), (*color, round(255 * max(0.0, 1 - distance) ** 2)))
    return pygame.transform.smoothscale(spot, (radius * 2, radius * 2))


def _ground(x: float) -> float:
    """Высота ближнего холма в точке x."""
    return 905 - 46 * math.sin((x - 560) / 1360 * math.pi) + 9 * math.sin(x / 71)


def _ridge(rng: random.Random, base: float, height: float, rough: float = 0.52) -> list[tuple[float, float]]:
    """Ломаная линия гор: каждый отрезок делится пополам со случайным сдвигом."""
    points = [base - rng.uniform(0, height) for _ in range(5)]
    spread = height * 0.55
    for _ in range(6):
        halves = []
        for left, right in zip(points, points[1:]):
            halves += [left, (left + right) / 2 + rng.uniform(-spread, spread)]
        points = [*halves, points[-1]]
        spread *= rough
    step = WIDTH / (len(points) - 1)
    return [(0, HEIGHT), *((i * step, y) for i, y in enumerate(points)), (WIDTH, HEIGHT)]


def _paint_scene(rng: random.Random) -> pygame.Surface:
    scene = pygame.Surface(VIRTUAL_SIZE)
    scene.blit(theme.vertical_gradient((WIDTH, 420), (13, 12, 20, 255), (34, 25, 38, 255)), (0, 0))
    scene.blit(theme.vertical_gradient((WIDTH, 400), (34, 25, 38, 255), (112, 52, 36, 255)), (0, 420))
    for _ in range(150):
        shade = rng.randint(50, 130)
        scene.set_at((rng.randrange(WIDTH), rng.randrange(430)), (shade, shade, shade))
    _paint_moon(scene, rng, (1392, 292), 118)
    pygame.draw.polygon(scene, (54, 32, 38), _ridge(rng, 690, 150))
    pygame.draw.polygon(scene, (35, 24, 32), _ridge(rng, 760, 120))
    _paint_castle(scene, (1385, 742))
    pygame.draw.polygon(scene, (22, 17, 24), _ridge(rng, 850, 70))
    for x, visible, tilt, color, sign in _HERO_CARDS:
        card = pygame.transform.rotozoom(_hero_card(color, sign), tilt, 1)
        theme.draw_centered(scene, card, (x, _ground(x) - visible + _CARD[1] / 2))
    hill = [(x, _ground(x)) for x in range(0, WIDTH + 1, 8)]
    pygame.draw.polygon(scene, (10, 9, 13), [(0, HEIGHT), *hill, (WIDTH, HEIGHT)])
    for _ in range(520):  # сухая трава по гребню холма
        x = rng.uniform(0, WIDTH)
        y = _ground(x) + 3
        tip = (x + rng.uniform(-7, 7), y - rng.uniform(5, 21))
        pygame.draw.aaline(scene, (10, 9, 13), (x, y), tip)
    return scene


def _paint_moon(scene: pygame.Surface, rng: random.Random, center: tuple[int, int], radius: int) -> None:
    halo = _glow(430, (196, 150, 118))
    halo.set_alpha(120)
    theme.draw_centered(scene, halo, center)
    big = radius * 2
    disc = pygame.Surface((big * 2, big * 2), pygame.SRCALPHA)
    pygame.draw.circle(disc, (214, 198, 170), (big, big), big)
    seas = pygame.Surface((big * 2, big * 2))
    seas.fill((255, 255, 255))
    for _ in range(26):
        angle, distance = rng.uniform(0, math.tau), rng.uniform(0, big * 0.75)
        spot = (big + math.cos(angle) * distance, big + math.sin(angle) * distance)
        pygame.draw.circle(seas, (232, 226, 219), spot, rng.uniform(big * 0.06, big * 0.26))
    seas = pygame.transform.smoothscale(pygame.transform.smoothscale(seas, (30, 30)), disc.get_size())
    disc.blit(seas, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    theme.draw_centered(scene, pygame.transform.smoothscale(disc, (big, big)), center)


def _paint_castle(scene: pygame.Surface, base: tuple[int, int]) -> None:
    """Силуэт замка на фоне луны. Координаты башен — от середины основания."""
    stone, window = (24, 18, 26), (226, 160, 78)
    x0, y0 = base
    pygame.draw.polygon(scene, stone, [(x0 - 330, y0 + 90), (x0 - 175, y0 - 30), (x0 + 185, y0 - 34), (x0 + 350, y0 + 90)])
    # смещение, ширина, высота стены, высота крыши
    towers = ((-160, 44, 110, 62), (-92, 58, 190, 86), (-20, 74, 268, 118), (58, 50, 214, 92), (120, 60, 150, 70), (176, 36, 92, 54))
    pygame.draw.rect(scene, stone, (x0 - 160, y0 - 96, 340, 110))
    for x in range(x0 - 158, x0 + 176, 18):
        pygame.draw.rect(scene, stone, (x, y0 - 106, 10, 12))
    for dx, width, wall, roof in towers:
        left, top = x0 + dx - width // 2, y0 - wall
        pygame.draw.rect(scene, stone, (left, top, width, wall))
        pygame.draw.rect(scene, stone, (left - 5, top - 4, width + 10, 12))
        points = [(left - 7, top - 3), (x0 + dx, top - roof), (left + width + 7, top - 3)]
        pygame.draw.polygon(scene, stone, points)
        pygame.draw.aalines(scene, stone, True, points)
        for step in range(28, wall - 40, 52):
            pygame.draw.rect(scene, window, (x0 + dx - 3, top + step, 5, 12), border_top_left_radius=2, border_top_right_radius=2)


def _hero_card(color: theme.Color, sign: str) -> pygame.Surface:
    """Карта героя рубашкой к зрителю: тёмная, с золотой рамкой и знаком класса."""
    scale = 3
    width, height = _CARD[0] * scale, _CARD[1] * scale
    card = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.rect(card, (31, 25, 34), (0, 0, width, height), border_radius=14 * scale)
    pygame.draw.rect(card, theme.GOLD, (0, 0, width, height), 4 * scale, border_radius=14 * scale)
    inner = pygame.Rect(0, 0, width, height).inflate(-22 * scale, -22 * scale)
    pygame.draw.rect(card, theme.GOLD_DARK, inner, scale, border_radius=8 * scale)
    # Знак в верхней половине: низ карты скрыт землёй.
    _SIGNS[sign](card, pygame.Vector2(width / 2, height * 0.40), 40 * scale, color)
    return pygame.transform.smoothscale(card, _CARD)


def _blade(card: pygame.Surface, center: pygame.Vector2, size: float, color: theme.Color, angle: float) -> None:
    """Клинок остриём вверх, повёрнутый на angle градусов."""

    def turn(*points: tuple[float, float]) -> list[pygame.Vector2]:
        return [center + pygame.Vector2(x, y).rotate(angle) * size for x, y in points]

    pygame.draw.polygon(card, color, turn((0, -1.15), (0.13, -0.9), (0.13, 0.42), (-0.13, 0.42), (-0.13, -0.9)))
    pygame.draw.polygon(card, color, turn((-0.46, 0.42), (0.46, 0.42), (0.36, 0.58), (-0.36, 0.58)))
    pygame.draw.polygon(card, color, turn((-0.08, 0.58), (0.08, 0.58), (0.08, 1.0), (-0.08, 1.0)))


def _sign_sword(card, center, size, color):
    _blade(card, center, size, color, 0)


def _sign_daggers(card, center, size, color):
    _blade(card, center, size * 0.86, color, -34)
    _blade(card, center, size * 0.86, color, 34)


def _sign_prism(card, center, size, color):
    """Призма стихий: ромб из четырёх граней, по одной на стихию."""
    top, right, bottom, left = (center + pygame.Vector2(p) * size for p in ((0, -1.05), (0.72, 0), (0, 1.05), (-0.72, 0)))
    for shade, corners in ((1.0, (top, right)), (0.72, (right, bottom)), (0.5, (bottom, left)), (0.84, (left, top))):
        pygame.draw.polygon(card, tuple(int(c * shade) for c in color), [center, *corners])
    pygame.draw.polygon(card, theme.OBSIDIAN, [top, right, bottom, left], 4)


def _sign_sun(card, center, size, color):
    pygame.draw.circle(card, color, center, size * 0.42)
    for index in range(12):
        length = 1.05 if index % 3 == 0 else 0.78
        ray = [pygame.Vector2(x, y).rotate(index * 30) * size + center for x, y in ((-0.09, -0.52), (0, -length), (0.09, -0.52))]
        pygame.draw.polygon(card, color, ray)


_SIGNS = {"sword": _sign_sword, "daggers": _sign_daggers, "prism": _sign_prism, "sun": _sign_sun}


def _fog(rng: random.Random, height: int, strength: int) -> pygame.Surface:
    """Полоса тумана, которая без шва повторяется по горизонтали."""
    columns, rows = 14, 5
    values = [[rng.random() for _ in range(columns)] for _ in range(rows)]
    small = pygame.Surface((columns * 3, rows + 2), pygame.SRCALPHA)
    small.fill((150, 124, 128, 0))
    for y, row in enumerate(values):
        fade = math.sin(math.pi * (y + 1) / (rows + 1))
        for x in range(columns * 3):
            small.set_at((x, y + 1), (150, 124, 128, round(strength * fade * row[x % columns])))
    # Между соседними столбцами ровно WIDTH / columns, поэтому край сходится с началом.
    wide = pygame.transform.smoothscale(small, (round(WIDTH / columns * (columns * 3 - 1)) + 1, height))
    return wide.subsurface((WIDTH, 0, WIDTH, height)).copy().convert_alpha()


def _side_shade() -> pygame.Surface:
    """Тень слева, чтобы пункты меню читались поверх пейзажа."""
    shade = theme.vertical_gradient((HEIGHT, 1150), (*theme.OBSIDIAN, 0), (*theme.OBSIDIAN, 225))
    return pygame.transform.rotate(shade, -90).convert_alpha()
