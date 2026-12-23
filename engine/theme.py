"""Оформление интерфейса: палитра, шрифты, текст и таблички.

Все готовые поверхности кэшируются (Surface Cache), поэтому рисовать их каждый кадр дёшево.
"""

from __future__ import annotations

from functools import lru_cache

import pygame

from config import resource_path

Color = tuple[int, int, int]

# Палитра старой версии игры
OBSIDIAN: Color = (14, 13, 18)
SLATE: Color = (24, 22, 30)
SLATE_LIGHT: Color = (44, 39, 50)
BLOOD: Color = (110, 26, 26)
BLOOD_DARK: Color = (52, 16, 20)
GOLD: Color = (168, 134, 62)
GOLD_BRIGHT: Color = (222, 188, 112)
GOLD_DARK: Color = (88, 70, 38)
PARCHMENT: Color = (224, 214, 195)
EMBER: Color = (222, 92, 62)
ASH: Color = (150, 141, 130)
ASH_DARK: Color = (92, 86, 86)

TITLE = "assets/fonts/AlegreyaSC-Bold.ttf"
BODY = "assets/fonts/AlegreyaSans-Medium.ttf"

_SMOOTH = 2  # во сколько раз крупнее рисуем фигуры перед сглаживанием


@lru_cache(maxsize=64)
def _font(path: str, size: int) -> pygame.font.Font:
    return pygame.font.Font(resource_path(path), size)


@lru_cache(maxsize=512)
def text(string: str, size: int, color: Color, font: str = BODY, wrap: int = 0, centered: bool = True) -> pygame.Surface:
    """Готовый текст. wrap — ширина, по которой строки переносятся, centered — их выравнивание."""
    face = _font(font, size)
    face.align = pygame.FONT_CENTER if wrap and centered else pygame.FONT_LEFT
    return face.render(string, True, color, None, wrap)


@lru_cache(maxsize=2048)
def text_width(string: str, size: int, font: str = BODY) -> int:
    return _font(font, size).size(string)[0]


def draw_text(
    surface: pygame.Surface,
    string: str,
    pos: tuple[int, int],
    size: int,
    color: Color,
    font: str = BODY,
    align: str = "left",
) -> pygame.Rect:
    """Строка с центром по вертикали в pos[1]; align: left, center или right."""
    image = text(string, size, color, font)
    # Центрируем по высоте прописной буквы, иначе строка кажется сдвинутой.
    face = _font(font, size)
    top = round(pos[1] - face.get_ascent() + face.size("Н")[1] * 0.245)
    rect = image.get_rect(top=top)
    if align == "left":
        rect.left = pos[0]
    elif align == "center":
        rect.centerx = pos[0]
    else:
        rect.right = pos[0]
    surface.blit(image, rect)
    return rect


def _chamfered(size: tuple[int, int], cut: int, inset: int = 0) -> list[tuple[int, int]]:
    """Прямоугольник со срезанными углами."""
    left = top = inset
    right, bottom = size[0] - 1 - inset, size[1] - 1 - inset
    return [
        (left + cut, top), (right - cut, top), (right, top + cut), (right, bottom - cut),
        (right - cut, bottom), (left + cut, bottom), (left, bottom - cut), (left, top + cut),
    ]  # fmt: skip


def vertical_gradient(size: tuple[int, int], top: tuple, bottom: tuple) -> pygame.Surface:
    """Плавный переход цвета сверху вниз, прозрачность тоже поддерживается."""
    strip = pygame.Surface((1, 2), pygame.SRCALPHA)
    strip.set_at((0, 0), top)
    strip.set_at((0, 1), bottom)
    return pygame.transform.scale(pygame.transform.smoothscale(strip, (1, size[1])), size)


@lru_cache(maxsize=128)
def plate(
    size: tuple[int, int],
    top: Color = SLATE_LIGHT,
    bottom: Color = SLATE,
    border: Color = GOLD_DARK,
    cut: int = 12,
    alpha: int = 255,
) -> pygame.Surface:
    """Кованая табличка: срезанные углы, внешняя кромка и тонкая линия внутри."""
    big = (size[0] * _SMOOTH, size[1] * _SMOOTH)
    image = vertical_gradient(big, (*top, alpha), (*bottom, alpha))
    mask = pygame.Surface(big, pygame.SRCALPHA)
    pygame.draw.polygon(mask, (255, 255, 255, 255), _chamfered(big, cut * _SMOOTH))
    image.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pygame.draw.polygon(image, border, _chamfered(big, cut * _SMOOTH, 2), 2 * _SMOOTH)
    inner = tuple((c + b) // 2 for c, b in zip(border, bottom))
    pygame.draw.polygon(image, inner, _chamfered(big, cut * _SMOOTH, 6 * _SMOOTH), _SMOOTH)
    return pygame.transform.smoothscale(image, size)


@lru_cache(maxsize=32)
def rhombus(size: int, fill: Color, border: Color | None = None) -> pygame.Surface:
    big = size * 4
    image = pygame.Surface((big, big), pygame.SRCALPHA)
    middle, edge = big // 2, big - 2
    points = [(middle, 1), (edge, middle), (middle, edge), (1, middle)]
    pygame.draw.polygon(image, border or fill, points)
    if border:
        rim = 10
        inner = [(middle, rim), (edge - rim, middle), (middle, edge - rim), (rim, middle)]
        pygame.draw.polygon(image, fill, inner)
    return pygame.transform.smoothscale(image, (size, size))


def draw_centered(surface: pygame.Surface, image: pygame.Surface, pos: tuple[float, float]) -> None:
    surface.blit(image, image.get_rect(center=(round(pos[0]), round(pos[1]))))


@lru_cache(maxsize=4)
def emblem(size: int) -> pygame.Surface:
    """Значок игры: карта с золотым ромбом."""
    image = pygame.Surface((size * 4, size * 4), pygame.SRCALPHA)
    card = pygame.Rect(0, 0, size * 2.6, size * 3.7)
    card.center = image.get_rect().center
    pygame.draw.rect(image, OBSIDIAN, card, border_radius=size // 3)
    pygame.draw.rect(image, GOLD, card, width=size // 5, border_radius=size // 3)
    draw_centered(image, pygame.transform.smoothscale(rhombus(64, BLOOD, GOLD_BRIGHT), (size * 1.5, size * 1.9)), card.center)
    return pygame.transform.smoothscale(image, (size, size))
