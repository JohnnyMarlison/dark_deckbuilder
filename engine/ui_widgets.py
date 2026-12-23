"""Виджеты в стиле тёмного фэнтези: Button, Slider, Choice, ScrollPanel, ModalFrame.

Все координаты — в пикселях виртуального холста. Виджеты внутри ScrollPanel
заданы относительно начала её содержимого.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache
from typing import Any

import pygame

from engine import theme
from engine.anchors import SCREEN_RECT, UIAnchor
from engine.input_manager import TAP_SLOP, Action, InputEvent, InputKind

TOUCH_PADDING = 12  # запас вокруг виджета для пальца
_FAR_AWAY = (-10_000, -10_000)


class Widget:
    """Основа виджета. Движок задаёт play_sound и animations один раз для всех."""

    focusable = False
    takes_text = False  # щелчок по такому виджету оставляет на нём ввод с клавиатуры
    play_sound: Callable[[str], None] = staticmethod(lambda name: None)
    animations = True

    def __init__(self, rect: pygame.Rect | tuple[int, int, int, int]):
        self.rect = pygame.Rect(rect)
        self.enabled = True
        self.hovered = False
        self.focused = False
        self.pressed = False
        self.key = ""  # имя, по которому выбор находит виджет после перестройки экрана

    def hit(self, event: InputEvent) -> bool:
        area = self.rect.inflate(2 * TOUCH_PADDING, 2 * TOUCH_PADDING) if event.touch else self.rect
        return self.enabled and area.collidepoint(event.pos)

    def handle(self, event: InputEvent) -> bool:
        """True, если событие обработано и дальше его передавать не нужно."""
        return False

    def activate(self) -> None:
        """Enter или пробел на выбранном виджете."""

    def adjust(self, direction: int) -> bool:
        """Стрелка влево (−1) или вправо (+1). False, если виджет её не использует."""
        return False

    def on_blur(self) -> None:
        """Выбор ушёл на другой виджет."""

    def update(self, dt: float) -> None:
        pass

    def draw(self, surface: pygame.Surface, origin: tuple[int, int] = (0, 0)) -> None:
        raise NotImplementedError

    def _draw_focus(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        if self.focused:
            mark = theme.rhombus(18, theme.GOLD_BRIGHT)
            theme.draw_centered(surface, mark, (rect.left, rect.centery))
            theme.draw_centered(surface, mark, (rect.right - 1, rect.centery))


class Label(Widget):
    """Неподвижный текст. Нужен внутри ScrollPanel."""

    def __init__(self, pos, string: str, size: int, color: theme.Color, font: str = theme.BODY, align: str = "left"):
        super().__init__((*pos, 0, 0))
        self.string, self.size, self.color, self.font, self.align = string, size, color, font, align

    def draw(self, surface, origin=(0, 0)):
        pos = (self.rect.x + origin[0], self.rect.y + origin[1])
        theme.draw_text(surface, self.string, pos, self.size, self.color, self.font, self.align)


class Divider(Widget):
    """Тонкая линия между строками."""

    def draw(self, surface, origin=(0, 0)):
        pygame.draw.rect(surface, theme.SLATE_LIGHT, self.rect.move(origin))


class Button(Widget):
    """Кнопка срабатывает, когда палец или мышь отпущены на ней же."""

    focusable = True

    def __init__(self, rect, label: str, on_click: Callable[[], None], *, primary: bool = False,
                 enabled: bool = True, align: str = "center", note: str = "", size: int = 0):  # fmt: skip
        super().__init__(rect)
        self.label, self.on_click, self.primary = label, on_click, primary
        self.enabled, self.align, self.note = enabled, align, note  # note — пояснение у правого края
        self.size = size or min(36, round(self.rect.height * 0.46))

    def handle(self, event):
        if event.kind is InputKind.MOVE:
            self.hovered = self.hit(event)
        elif event.kind is InputKind.DOWN and self.hit(event):
            self.pressed = self.hovered = True
            return True
        elif event.kind is InputKind.UP:
            clicked = self.pressed and self.hit(event)
            self.pressed = False
            self.hovered = self.hit(event) and not event.touch
            if clicked:
                self.activate()
                return True
        elif event.kind is InputKind.CANCEL:
            self.pressed = self.hovered = False
        return False

    def activate(self):
        self.play_sound("ui_click")
        self.on_click()

    def draw(self, surface, origin=(0, 0)):
        rect = self.rect.move(origin)
        lit = self.enabled and (self.hovered or self.focused)
        if not self.enabled:
            colors, ink = (theme.SLATE, theme.OBSIDIAN, theme.SLATE_LIGHT), theme.ASH_DARK
        elif self.primary:
            colors = (theme.BLOOD, theme.BLOOD_DARK, theme.GOLD_BRIGHT if lit else theme.GOLD)
            ink = theme.PARCHMENT
        else:
            colors = (theme.SLATE_LIGHT, theme.SLATE, theme.GOLD_BRIGHT if lit else theme.GOLD_DARK)
            ink = theme.GOLD_BRIGHT if lit else theme.PARCHMENT
        if self.pressed and self.hovered:
            colors = (colors[1], colors[0], colors[2])  # свет снизу: табличка вдавлена
            rect = rect.move(0, 2)
        surface.blit(theme.plate(rect.size, *colors), rect)
        self._draw_focus(surface, rect)
        x = rect.centerx if self.align == "center" else rect.x + 32
        theme.draw_text(surface, self.label, (x, rect.centery), self.size, ink, theme.TITLE, self.align)
        if self.note:
            theme.draw_text(surface, self.note, (rect.right - 32, rect.centery), 24, theme.ASH_DARK, align="right")


class Slider(Widget):
    """Ползунок от 0 до 1. on_change зовётся при каждом сдвиге, on_commit — когда выбор закончен."""

    focusable = True
    STEP = 0.05
    _VALUE_WIDTH = 96  # место справа под проценты

    def __init__(self, rect, value: float, on_change: Callable[[float], None], on_commit: Callable[[], None]):
        super().__init__(rect)
        self.value, self.on_change, self.on_commit = value, on_change, on_commit
        self._before = value

    def _track(self) -> pygame.Rect:
        return pygame.Rect(self.rect.x + 14, self.rect.centery - 5, self.rect.width - self._VALUE_WIDTH - 28, 10)

    def _set(self, value: float) -> None:
        value = round(min(1.0, max(0.0, value)), 2)
        if value != self.value:
            self.value = value
            self.on_change(value)

    def _set_from(self, x: float) -> None:
        track = self._track()
        self._set((x - track.x) / track.width)

    def handle(self, event):
        if event.kind is InputKind.MOVE:
            self.hovered = self.hit(event)
            if self.pressed:
                self._set_from(event.pos[0])
        elif event.kind is InputKind.DOWN and self.hit(event):
            self.pressed = True
            self._before = self.value
            self._set_from(event.pos[0])
            return True
        elif event.kind is InputKind.UP and self.pressed:
            self.pressed = False
            self._commit()
            return True
        elif event.kind is InputKind.CANCEL:
            if self.pressed:
                self._set(self._before)
            self.pressed = self.hovered = False
        return False

    def adjust(self, direction):
        self._set(self.value + direction * self.STEP)
        self._commit()
        return True

    def _commit(self) -> None:
        self.on_commit()
        self.play_sound("ui_click")

    def draw(self, surface, origin=(0, 0)):
        lit = self.hovered or self.focused or self.pressed
        track = self._track().move(origin)
        pygame.draw.rect(surface, theme.OBSIDIAN, track, border_radius=5)
        filled = track.copy()
        filled.width = round(track.width * self.value)
        pygame.draw.rect(surface, theme.GOLD if lit else theme.GOLD_DARK, filled, border_radius=5)
        pygame.draw.rect(surface, theme.GOLD_DARK, track, width=1, border_radius=5)
        knob = theme.rhombus(38, theme.BLOOD, theme.GOLD_BRIGHT if lit else theme.GOLD)
        theme.draw_centered(surface, knob, (filled.right, track.centery))
        right = self.rect.right + origin[0]
        ink = theme.GOLD_BRIGHT if lit else theme.PARCHMENT
        theme.draw_text(surface, f"{round(self.value * 100)}%", (right, track.centery), 32, ink, align="right")


class Choice(Widget):
    """Выбор одного значения из нескольких, все варианты видны сразу."""

    focusable = True

    def __init__(self, rect, options: Sequence[tuple[Any, str]], value: Any, on_change: Callable[[Any], None]):
        super().__init__(rect)
        self.options, self.value, self.on_change = list(options), value, on_change
        self._hover_index: int | None = None
        self._press_index: int | None = None

    def _segment(self, index: int) -> pygame.Rect:
        width = self.rect.width / len(self.options)
        left = round(self.rect.x + index * width)
        right = round(self.rect.x + (index + 1) * width)
        return pygame.Rect(left, self.rect.y, right - left, self.rect.height)

    def _index_at(self, event: InputEvent) -> int | None:
        if not self.hit(event):
            return None
        index = int((event.pos[0] - self.rect.x) * len(self.options) / self.rect.width)
        return min(len(self.options) - 1, max(0, index))

    def _select(self, index: int) -> None:
        value = self.options[index][0]
        if value != self.value:
            self.value = value
            self.play_sound("ui_click")
            self.on_change(value)

    def handle(self, event):
        if event.kind is InputKind.MOVE:
            self._hover_index = self._index_at(event)
        elif event.kind is InputKind.DOWN and self.hit(event):
            self._press_index = self._index_at(event)
            self.pressed = True
            return True
        elif event.kind is InputKind.UP and self.pressed:
            index, self._press_index, self.pressed = self._press_index, None, False
            if index == self._index_at(event):
                self._select(index)
            return True
        elif event.kind is InputKind.CANCEL:
            self._press_index = self._hover_index = None
            self.pressed = False
        return False

    def adjust(self, direction):
        values = [value for value, _ in self.options]
        index = values.index(self.value) + direction
        if 0 <= index < len(values):
            self._select(index)
        return True

    def activate(self):
        values = [value for value, _ in self.options]
        self._select((values.index(self.value) + 1) % len(values))

    def draw(self, surface, origin=(0, 0)):
        rect = self.rect.move(origin)
        border = theme.GOLD_BRIGHT if self.focused else theme.GOLD_DARK
        surface.blit(theme.plate(rect.size, theme.OBSIDIAN, theme.SLATE, border, cut=8), rect)
        for index, (value, label) in enumerate(self.options):
            segment = self._segment(index).move(origin)
            if value == self.value:
                chosen = segment.inflate(-12, -12)
                surface.blit(theme.plate(chosen.size, theme.BLOOD, theme.BLOOD_DARK, theme.GOLD, cut=6), chosen)
                ink = theme.PARCHMENT
            else:
                ink = theme.GOLD_BRIGHT if index == self._hover_index else theme.ASH
            theme.draw_text(surface, label, segment.center, 28, ink, align="center")
        self._draw_focus(surface, rect)


class ScrollPanel(Widget):
    """Область с прокруткой: колесо, полоса справа, палец, выбор с клавиатуры."""

    WHEEL_STEP = 90
    _BAR_WIDTH = 10

    def __init__(self, rect, children: Iterable[Widget], content_height: int):
        super().__init__(rect)
        self.children = list(children)
        self.content_height = content_height
        self.viewport = self.rect.inflate(-24, -24)
        self.offset = 0.0
        self._target = 0.0
        self._touch_start: tuple[tuple[float, float], float] | None = None
        self._thumb_grab: tuple[float, float] | None = None
        self._dragging = False
        self._last_move: InputEvent | None = None

    @property
    def max_offset(self) -> float:
        return max(0, self.content_height - self.viewport.height)

    def scroll_to(self, value: float, *, instant: bool = False) -> None:
        self._target = min(self.max_offset, max(0.0, value))
        if instant or not self.animations:
            self._move_to(self._target)

    def set_content(self, children: Iterable[Widget], content_height: int) -> None:
        """Меняет содержимое на месте: прокрутка и курсор остаются где были."""
        self.children = list(children)
        self.content_height = content_height
        self.scroll_to(self.offset, instant=True)
        if self._last_move:
            self._send_move(self._last_move)

    def reveal(self, child: Widget) -> None:
        """Прокручивает так, чтобы виджет был виден целиком."""
        margin = 48
        if child.rect.top - margin < self._target:
            self.scroll_to(child.rect.top - margin)
        elif child.rect.bottom + margin > self._target + self.viewport.height:
            self.scroll_to(child.rect.bottom + margin - self.viewport.height)

    def _move_to(self, offset: float) -> None:
        if offset != self.offset:
            self.offset = offset
            if self._last_move:  # под неподвижным курсором теперь другой виджет
                self._send_move(self._last_move)

    def _local(self, event: InputEvent) -> InputEvent:
        return event.shifted(-self.viewport.x, round(self.offset) - self.viewport.y)

    def _send_move(self, event: InputEvent) -> None:
        inside = self.viewport.collidepoint(event.pos)
        local = self._local(event)
        away = InputEvent(event.kind, _FAR_AWAY, touch=event.touch)
        for child in self.children:
            child.handle(local if inside or child.pressed else away)

    def _thumb(self) -> pygame.Rect:
        track = self.viewport
        height = max(48, round(track.height * track.height / self.content_height))
        top = track.y + (track.height - height) * (self.offset / self.max_offset)
        return pygame.Rect(self.rect.right - self._BAR_WIDTH - 10, round(top), self._BAR_WIDTH, height)

    def handle(self, event):
        if event.kind is InputKind.SCROLL:
            if self.rect.collidepoint(event.pos):
                self.scroll_to(self._target - event.delta[1] * self.WHEEL_STEP)
                return True
        elif event.kind is InputKind.DOWN:
            return self._press(event)
        elif event.kind is InputKind.MOVE:
            self._move(event)
        elif event.kind in (InputKind.UP, InputKind.CANCEL):
            if not self._dragging and self._thumb_grab is None:
                local = self._local(event)
                for child in self.children:
                    child.handle(local)
            self._touch_start = self._thumb_grab = None
            self._dragging = False
        return False

    def _press(self, event: InputEvent) -> bool:
        if not self.rect.collidepoint(event.pos):
            return False
        if self.max_offset and self._thumb().inflate(16, 0).collidepoint(event.pos):
            self._thumb_grab = (event.pos[1], self.offset)
            return True
        if event.touch:
            self._touch_start = (event.pos, self.offset)
        if self.viewport.collidepoint(event.pos):
            local = self._local(event)
            for child in self.children:
                if child.handle(local):
                    break
        return True

    def _move(self, event: InputEvent) -> None:
        self._last_move = None if event.touch else event
        if self._thumb_grab:
            start, offset = self._thumb_grab
            free = self.viewport.height - self._thumb().height
            self.scroll_to(offset + (event.pos[1] - start) * self.max_offset / free, instant=True)
            return
        if self._touch_start:
            (x, y), offset = self._touch_start
            dx, dy = event.pos[0] - x, event.pos[1] - y
            if not self._dragging and abs(dy) > TAP_SLOP and abs(dy) > abs(dx) and self.max_offset:
                self._dragging = True
                for child in self.children:  # палец листает список, а не нажимает
                    child.handle(InputEvent(InputKind.CANCEL, touch=True))
            if self._dragging:
                self.scroll_to(offset - dy, instant=True)
                return
        self._send_move(event)

    def update(self, dt):
        if self.offset != self._target:
            step = (self._target - self.offset) * min(1.0, dt * 16)
            close = abs(self._target - self.offset) < 1
            self._move_to(self._target if close else self.offset + step)
        for child in self.children:
            child.update(dt)

    def draw(self, surface, origin=(0, 0)):
        surface.blit(theme.plate(self.rect.size, theme.SLATE, theme.OBSIDIAN, theme.GOLD_DARK, 18), self.rect)
        old_clip = surface.get_clip()
        surface.set_clip(self.viewport)
        shift = (self.viewport.x, self.viewport.y - round(self.offset))
        for child in self.children:
            if child.rect.bottom >= self.offset - 60 and child.rect.top <= self.offset + self.viewport.height + 60:
                child.draw(surface, shift)
        surface.set_clip(old_clip)
        if self.max_offset:
            track = pygame.Rect(self._thumb().x, self.viewport.y, self._BAR_WIDTH, self.viewport.height)
            pygame.draw.rect(surface, theme.OBSIDIAN, track, border_radius=5)
            pygame.draw.rect(surface, theme.GOLD if self._thumb_grab else theme.GOLD_DARK, self._thumb(), border_radius=5)


class WidgetGroup:
    """Раздаёт события виджетам экрана и ведёт выбор с клавиатуры."""

    def __init__(self, widgets: Iterable[Widget] = ()):
        self.widgets = list(widgets)
        self._focus: Widget | None = None

    def handle(self, event: InputEvent) -> bool:
        if event.kind is InputKind.ACTION:
            return self._handle_action(event.action)
        if event.kind is InputKind.DOWN:
            self._set_focus(None)
        if event.kind in (InputKind.TEXT, InputKind.KEY):
            return bool(self._focus and self._focus.handle(event))
        if event.kind in (InputKind.MOVE, InputKind.UP, InputKind.CANCEL):
            for widget in list(self.widgets):  # отпускание должны увидеть все
                widget.handle(event)
            return False
        handled = any(widget.handle(event) for widget in self.widgets)
        if handled and event.kind is InputKind.DOWN:
            pressed = next((widget for widget, _ in self._focusable() if widget.takes_text and widget.pressed), None)
            if pressed:
                self._set_focus(pressed)
        return handled

    @property
    def focus_key(self) -> str:
        return self._focus.key if self._focus else ""

    @property
    def is_typing(self) -> bool:
        return bool(self._focus and self._focus.takes_text)

    def focus_on(self, key: str) -> None:
        """Выбирает виджет по имени. Нужен после того, как экран собран заново."""
        self._set_focus(next((widget for widget, _ in self._focusable() if key and widget.key == key), None))

    def cancel(self) -> None:
        self.handle(InputEvent(InputKind.CANCEL))

    def update(self, dt: float) -> None:
        for widget in self.widgets:
            widget.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        for widget in self.widgets:
            widget.draw(surface)

    def _focusable(self) -> list[tuple[Widget, ScrollPanel | None]]:
        found: list[tuple[Widget, ScrollPanel | None]] = []
        for widget in self.widgets:
            if isinstance(widget, ScrollPanel):
                found += [(child, widget) for child in widget.children if child.focusable and child.enabled]
            elif widget.focusable and widget.enabled:
                found.append((widget, None))
        return found

    def _set_focus(self, widget: Widget | None, panel: ScrollPanel | None = None) -> None:
        if self._focus and self._focus is not widget:
            self._focus.focused = False
            self._focus.on_blur()
        self._focus = widget
        if widget:
            widget.focused = True
            if panel:
                panel.reveal(widget)

    def _move_focus(self, direction: int) -> bool:
        items = self._focusable()
        if not items:
            return False
        order = [widget for widget, _ in items]
        if self._focus in order:
            index = (order.index(self._focus) + direction) % len(items)
        else:
            index = 0 if direction > 0 else len(items) - 1
        self._set_focus(*items[index])
        return True

    def _handle_action(self, action: Action) -> bool:
        if action in (Action.DOWN, Action.NEXT):
            return self._move_focus(+1)
        if action in (Action.UP, Action.PREVIOUS):
            return self._move_focus(-1)
        if action in (Action.LEFT, Action.RIGHT):
            direction = 1 if action is Action.RIGHT else -1
            if self._focus and self._focus.adjust(direction):
                return True
            return self._move_focus(direction)
        if action is Action.CONFIRM and self._focus:
            self._focus.activate()
            return True
        return False


class ModalFrame:
    """Окно с вопросом поверх экрана. Пока оно открыто, экран под ним не реагирует.

    buttons: (подпись, действие, главная ли кнопка). Esc нажимает последнюю кнопку.
    body: виджеты между текстом и кнопками, координаты — от левого верхнего угла этого места.
    """

    WIDTH = 820
    _BUTTON = (300, 72)

    def __init__(self, title: str, message: str, buttons: Sequence[tuple[str, Callable[[], None], bool]],
                 body: Sequence[Widget] = (), body_height: int = 0):  # fmt: skip
        self.title = title
        width, height = self._BUTTON
        gap = 32
        full = max(self.WIDTH, len(buttons) * (width + gap) + 64)
        self._text = theme.text(message, 32, theme.PARCHMENT, wrap=full - 160)
        self.rect = UIAnchor.CENTER.place((full, 300 + self._text.get_height() + body_height))
        for widget in body:
            widget.rect.move_ip(self.rect.x + 80, self.rect.y + 146 + self._text.get_height())
        left = self.rect.centerx - (len(buttons) * width + (len(buttons) - 1) * gap) // 2
        top = self.rect.bottom - height - 48
        self.buttons = [
            Button((left + i * (width + gap), top, width, height), label, action, primary=primary)
            for i, (label, action, primary) in enumerate(buttons)
        ]
        self._group = WidgetGroup([*body, *self.buttons])
        if body:
            self._group.focus_on(body[0].key)

    def handle(self, event: InputEvent) -> None:
        if event.action is Action.BACK:
            self.buttons[-1].activate()
        elif event.action is Action.CONFIRM and not event.text and self._group.is_typing:
            self.buttons[0].activate()  # Enter в поле ввода подтверждает всё окно
        else:
            self._group.handle(event)

    def update(self, dt: float) -> None:
        self._group.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(_veil(), (0, 0))
        surface.blit(theme.plate(self.rect.size, theme.SLATE_LIGHT, theme.OBSIDIAN, theme.GOLD, 20), self.rect)
        theme.draw_text(surface, self.title, (self.rect.centerx, self.rect.y + 76), 48, theme.GOLD_BRIGHT, theme.TITLE, "center")
        surface.blit(self._text, self._text.get_rect(midtop=(self.rect.centerx, self.rect.y + 126)))
        self._group.draw(surface)


@lru_cache(maxsize=1)
def _veil() -> pygame.Surface:
    """Затемнение экрана под модальным окном."""
    veil = pygame.Surface(SCREEN_RECT.size, pygame.SRCALPHA)
    veil.fill((*theme.OBSIDIAN, 190))
    return veil
