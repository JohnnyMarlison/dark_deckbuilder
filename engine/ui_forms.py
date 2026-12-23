"""Виджеты для форм: TextField, NumberField, CheckBox, Dropdown."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

import pygame

from engine import theme
from engine.anchors import SCREEN_RECT
from engine.input_manager import Action, InputEvent, InputKind
from engine.ui_widgets import ScrollPanel, Widget, WidgetGroup

_DOUBLE_CLICK_MS = 350


class TextField(Widget):
    """Строка ввода: выделение мышью и Shift, буфер обмена, двойной щелчок выделяет всё."""

    focusable = True
    takes_text = True
    SIZE = 28

    def __init__(self, rect, value: str, on_change: Callable[[str], None], *, placeholder: str = "",
                 max_length: int = 80, align: str = "left"):  # fmt: skip
        super().__init__(rect)
        self.value, self.on_change = value, on_change
        self.placeholder, self.max_length, self.align = placeholder, max_length, align
        self.invalid = False
        self._caret = self._anchor = len(value)
        self._scroll = 0
        self._last_down = -_DOUBLE_CLICK_MS
        self._dragging = False  # после двойного щелчка дрожание мыши не сбивает выделение
        self._blink = 0.0

    # --- правка ---

    @property
    def selection(self) -> tuple[int, int]:
        return min(self._caret, self._anchor), max(self._caret, self._anchor)

    def select_all(self) -> None:
        self._dragging = False
        self._anchor, self._caret = 0, len(self.value)

    def _replace_selection(self, new: str) -> None:
        start, end = self.selection
        room = self.max_length - len(self.value) + end - start
        new = "".join(letter for letter in new if letter.isprintable())[:room]
        self.value = self.value[:start] + new + self.value[end:]
        self._caret = self._anchor = start + len(new)
        self._changed()

    def _changed(self) -> None:
        self.on_change(self.value)

    def _move(self, caret: int, keep_selection: bool) -> None:
        self._caret = min(len(self.value), max(0, caret))
        if not keep_selection:
            self._anchor = self._caret

    def _word_edge(self, direction: int) -> int:
        """Граница слова для Ctrl+стрелки и Ctrl+Backspace."""
        index = self._caret
        if direction < 0:
            while index > 0 and self.value[index - 1] == " ":
                index -= 1
            while index > 0 and self.value[index - 1] != " ":
                index -= 1
        else:
            while index < len(self.value) and self.value[index] != " ":
                index += 1
            while index < len(self.value) and self.value[index] == " ":
                index += 1
        return index

    def _handle_key(self, event: InputEvent) -> bool:
        start, end = self.selection
        key = event.text
        if key in ("left", "right"):
            direction = -1 if key == "left" else 1
            if start != end and not event.shift:
                self._move(start if direction < 0 else end, False)
            else:
                self._move(self._word_edge(direction) if event.ctrl else self._caret + direction, event.shift)
        elif key == "home":
            self._move(0, event.shift)
        elif key == "end":
            self._move(len(self.value), event.shift)
        elif key in ("backspace", "delete"):
            if start == end:
                direction = -1 if key == "backspace" else 1
                self._move(self._word_edge(direction) if event.ctrl else self._caret + direction, True)
            if self._caret != self._anchor:
                self._replace_selection("")
        elif key == "a":
            self.select_all()
        elif key in ("c", "x"):
            if start != end:
                pygame.scrap.put_text(self.value[start:end])
                if key == "x":
                    self._replace_selection("")
        elif key == "v":
            self._replace_selection(pygame.scrap.get_text())
        else:
            return False  # остальные сочетания (Ctrl+S) — дело экрана
        return True

    # --- события ---

    def handle(self, event):
        if event.kind is InputKind.MOVE:
            self.hovered = self.hit(event)
            if self.pressed and self._dragging:
                self._move(self._index_at(event.pos[0]), True)
        elif event.kind is InputKind.DOWN and self.hit(event):
            self.pressed = True
            now = pygame.time.get_ticks()
            if now - self._last_down < _DOUBLE_CLICK_MS:
                self.select_all()
            else:
                self._move(self._index_at(event.pos[0]), False)
                self._dragging = True
            self._last_down = now
            return True
        elif event.kind in (InputKind.UP, InputKind.CANCEL):
            self.pressed = False
        elif event.kind is InputKind.TEXT:
            self._blink = 0.0
            self._replace_selection(event.text)
            return True
        elif event.kind is InputKind.KEY:
            self._blink = 0.0
            return self._handle_key(event)
        return False

    def adjust(self, direction):
        return True  # стрелки двигают курсор, а не выбор

    def on_blur(self):
        self._anchor = self._caret
        self._scroll = 0

    def update(self, dt):
        self._blink = (self._blink + dt) % 1.0

    # --- отрисовка ---

    def _text_area(self) -> pygame.Rect:
        return self.rect.inflate(-32, -12)

    def _width(self, string: str) -> int:
        return theme.text_width(string, self.SIZE)

    def _left(self) -> int:
        """Где начинается текст с учётом выравнивания и прокрутки."""
        area = self._text_area()
        free = area.width - self._width(self.value)
        if self.align == "center" and free > 0:
            return area.x + free // 2
        return area.x - self._scroll

    def _index_at(self, x: float) -> int:
        offset = x - self._left()
        return min(range(len(self.value) + 1), key=lambda index: abs(self._width(self.value[:index]) - offset))

    def _keep_caret_visible(self) -> None:
        area, caret = self._text_area(), self._width(self.value[: self._caret])
        if not self.focused or self._width(self.value) <= area.width:
            self._scroll = 0
        else:
            self._scroll = max(caret - area.width + 4, min(self._scroll, caret))

    def draw(self, surface, origin=(0, 0)):
        self._keep_caret_visible()
        rect, area = self.rect.move(origin), self._text_area().move(origin)
        border = theme.EMBER if self.invalid else theme.GOLD_BRIGHT if self.focused else theme.GOLD_DARK
        surface.blit(theme.plate(rect.size, theme.OBSIDIAN, theme.OBSIDIAN, border, cut=8), rect)
        old_clip = surface.get_clip()
        surface.set_clip(area.clip(old_clip))
        left = self._left() + origin[0]
        start, end = self.selection
        if self.focused and start != end:
            x = left + self._width(self.value[:start])
            width = self._width(self.value[start:end])
            pygame.draw.rect(surface, theme.BLOOD, (x, area.y + 4, width, area.height - 8))
        if self.value:
            theme.draw_text(surface, self.value, (left, area.centery), self.SIZE, theme.PARCHMENT)
        elif not self.focused:
            theme.draw_text(surface, self.placeholder, (area.x, area.centery), self.SIZE, theme.ASH_DARK)
        if self.focused and self._blink < 0.55:
            x = left + self._width(self.value[: self._caret])
            pygame.draw.line(surface, theme.GOLD_BRIGHT, (x, area.y + 5), (x, area.bottom - 6), 2)
        surface.set_clip(old_clip)


class NumberField(TextField):
    """Число с кнопками − и +. Неверный ввод подсвечивается и не передаётся дальше."""

    _BUTTON = 48

    def __init__(self, rect, value: int | str, on_change: Callable[[int | str], None], *, minimum: int = 0,
                 maximum: int = 999, formula: Callable[[Any], bool] | None = None):  # fmt: skip
        super().__init__(rect, str(value), on_change, max_length=40 if formula else 5, align="center")
        self.minimum, self.maximum, self.formula = minimum, maximum, formula
        self._valid = value
        self._hover_side = 0
        self._selected_once = False

    def _parse(self) -> int | str | None:
        """Число, строка-формула или None, если введено что-то другое."""
        text = self.value.strip()
        if text.isdecimal():
            number = int(text)
            return number if self.minimum <= number <= self.maximum else None
        return text if self.formula and self.formula(text) else None

    def _changed(self) -> None:
        parsed = self._parse()
        self.invalid = parsed is None
        if parsed is not None and parsed != self._valid:
            self._valid = parsed
            self.on_change(parsed)

    def step(self, direction: int) -> None:
        if isinstance(self._valid, int):
            self.value = str(min(self.maximum, max(self.minimum, self._valid + direction)))
            self._caret = self._anchor = len(self.value)
            self._changed()

    def on_blur(self):
        self._selected_once = False
        self.value = str(self._valid)  # недописанное значение возвращается к прежнему
        self.invalid = False
        self._caret = self._anchor = len(self.value)

    def _side(self, event: InputEvent) -> int:
        if not self.hit(event):
            return 0
        if event.pos[0] < self.rect.x + self._BUTTON:
            return -1
        return 1 if event.pos[0] >= self.rect.right - self._BUTTON else 0

    def handle(self, event):
        side = self._side(event) if event.kind in (InputKind.MOVE, InputKind.DOWN) else 0
        if event.kind is InputKind.MOVE:
            self._hover_side = side
        elif event.kind is InputKind.DOWN and side:
            self.play_sound("ui_click")
            self.step(side)
            return True
        handled = super().handle(event)
        if event.kind is InputKind.DOWN and handled and not self._selected_once:
            self.select_all()  # первый щелчок выделяет число: можно сразу набирать новое
            self._selected_once = True
        return handled

    def _text_area(self):
        return self.rect.inflate(-2 * self._BUTTON - 8, -12)

    def draw(self, surface, origin=(0, 0)):
        super().draw(surface, origin)
        rect = self.rect.move(origin)
        for side, sign in ((-1, "−"), (1, "+")):
            x = rect.x + self._BUTTON // 2 if side < 0 else rect.right - self._BUTTON // 2
            ink = theme.GOLD_BRIGHT if self._hover_side == side else theme.GOLD
            theme.draw_text(surface, sign, (x, rect.centery), 34, ink, align="center")


class CheckBox(Widget):
    """Отметка с подписью."""

    focusable = True
    SIZE = 26
    _BOX = 30

    def __init__(self, rect, label: str, value: bool, on_change: Callable[[bool], None]):
        super().__init__(rect)
        self.label, self.value, self.on_change = label, value, on_change

    def handle(self, event):
        if event.kind is InputKind.MOVE:
            self.hovered = self.hit(event)
        elif event.kind is InputKind.DOWN and self.hit(event):
            self.pressed = True
            return True
        elif event.kind is InputKind.UP:
            clicked, self.pressed = self.pressed and self.hit(event), False
            if clicked:
                self.activate()
        elif event.kind is InputKind.CANCEL:
            self.pressed = self.hovered = False
        return False

    def activate(self):
        self.value = not self.value
        self.play_sound("ui_click")
        self.on_change(self.value)

    def draw(self, surface, origin=(0, 0)):
        rect = self.rect.move(origin)
        lit = self.hovered or self.focused
        box = pygame.Rect(rect.x, rect.centery - self._BOX // 2, self._BOX, self._BOX)
        border = theme.GOLD_BRIGHT if lit else theme.GOLD if self.value else theme.GOLD_DARK
        surface.blit(theme.plate(box.size, theme.OBSIDIAN, theme.OBSIDIAN, border, cut=5), box)
        if self.value:
            theme.draw_centered(surface, theme.rhombus(18, theme.GOLD_BRIGHT), box.center)
        ink = theme.GOLD_BRIGHT if lit else theme.PARCHMENT if self.value else theme.ASH
        theme.draw_text(surface, self.label, (box.right + 12, rect.centery), self.SIZE, ink)


class Dropdown(Widget):
    """Выбор из длинного списка. Сам список открывает экран: open_options из views.base_view."""

    focusable = True

    def __init__(self, rect, options: Sequence[tuple[Any, str]], value: Any, on_change: Callable[[Any], None],
                 open_options: Callable[[Dropdown], None]):  # fmt: skip
        super().__init__(rect)
        self.options, self.value, self.on_change = list(options), value, on_change
        self._open = open_options
        self.screen_rect = self.rect.copy()  # место на экране, даже внутри ScrollPanel

    @property
    def label(self) -> str:
        return next((label for value, label in self.options if value == self.value), str(self.value or "—"))

    def handle(self, event):
        if event.kind is InputKind.MOVE:
            self.hovered = self.hit(event)
        elif event.kind is InputKind.DOWN and self.hit(event):
            self.pressed = True
            return True
        elif event.kind is InputKind.UP:
            clicked, self.pressed = self.pressed and self.hit(event), False
            if clicked:
                self.activate()
        elif event.kind is InputKind.CANCEL:
            self.pressed = self.hovered = False
        return False

    def activate(self):
        self.play_sound("ui_click")
        self._open(self)

    def pick(self, value: Any) -> None:
        if value != self.value:
            self.value = value
            self.on_change(value)

    def draw(self, surface, origin=(0, 0)):
        rect = self.screen_rect = self.rect.move(origin)
        lit = self.hovered or self.focused
        border = theme.GOLD_BRIGHT if lit else theme.GOLD_DARK
        surface.blit(theme.plate(rect.size, theme.SLATE_LIGHT, theme.SLATE, border, cut=8), rect)
        old_clip = surface.get_clip()
        surface.set_clip(pygame.Rect(rect.x + 8, rect.y, rect.width - 48, rect.height).clip(old_clip))
        ink = theme.GOLD_BRIGHT if lit else theme.PARCHMENT
        theme.draw_text(surface, self.label, (rect.x + 16, rect.centery), 26, ink)
        surface.set_clip(old_clip)
        x, y = rect.right - 22, rect.centery + 4
        pygame.draw.polygon(surface, theme.GOLD, [(x - 7, y - 6), (x + 7, y - 6), (x, y + 4)])


class ListRow(Widget):
    """Строка списка, из которого выбирают одно. note — пояснение у правого края."""

    focusable = True

    def __init__(self, rect, label: str, chosen: bool, on_pick: Callable[[], None], note: str = ""):
        super().__init__(rect)
        self.label, self.chosen, self.on_pick, self.note = label, chosen, on_pick, note

    def handle(self, event):
        if event.kind is InputKind.MOVE:
            self.hovered = self.hit(event)
        elif event.kind is InputKind.DOWN and self.hit(event):
            self.pressed = True
            return True
        elif event.kind is InputKind.UP:
            clicked, self.pressed = self.pressed and self.hit(event), False
            if clicked:
                self.activate()
        elif event.kind is InputKind.CANCEL:
            self.pressed = False
        return False

    def activate(self):
        self.play_sound("ui_click")
        self.on_pick()

    def draw(self, surface, origin=(0, 0)):
        rect = self.rect.move(origin)
        if self.hovered or self.focused or self.chosen:
            pygame.draw.rect(surface, theme.BLOOD_DARK if self.chosen else theme.SLATE_LIGHT, rect, border_radius=6)
        ink = theme.GOLD_BRIGHT if self.chosen or self.focused else theme.PARCHMENT
        old_clip = surface.get_clip()
        surface.set_clip(rect.inflate(-28 if not self.note else -100, 0).move(0 if not self.note else -36, 0).clip(old_clip))
        theme.draw_text(surface, self.label, (rect.x + 14, rect.centery), 26, ink)
        surface.set_clip(old_clip)
        if self.note:
            theme.draw_text(surface, self.note, (rect.right - 16, rect.centery), 24, theme.ASH, align="right")


class OptionList:
    """Раскрытый Dropdown: поверх экрана, закрывается щелчком мимо или Esc. Буквы ищут вариант."""

    _ROW = 44
    _VISIBLE = 11

    def __init__(self, dropdown: Dropdown):
        self.closed = False
        self._dropdown = dropdown
        self._typed, self._typed_at = "", 0
        options = dropdown.options
        anchor = dropdown.screen_rect
        longest = max((theme.text_width(label, 26) for _, label in options), default=0)
        width = max(anchor.width, longest + 90)
        height = min(len(options), self._VISIBLE) * self._ROW + 24
        rect = pygame.Rect(anchor.x, anchor.bottom + 4, width, height)
        if rect.bottom > SCREEN_RECT.bottom - 8:
            rect.bottom = max(anchor.y - 4, height + 8)
        rect.clamp_ip(SCREEN_RECT.inflate(-16, -16))
        self._rows = [
            ListRow((0, index * self._ROW, width - 48, self._ROW), label, value == dropdown.value, self._picker(value))
            for index, (value, label) in enumerate(options)
        ]
        for index, row in enumerate(self._rows):
            row.key = str(index)
        self.panel = ScrollPanel(rect, self._rows, len(options) * self._ROW)
        self._group = WidgetGroup([self.panel])
        chosen = next((row for row in self._rows if row.chosen), None)
        if chosen:
            self._jump_to(chosen, instant=True)

    def _picker(self, value: Any) -> Callable[[], None]:
        def pick() -> None:
            self.closed = True
            self._dropdown.pick(value)

        return pick

    def _jump_to(self, row: ListRow, *, instant: bool = False) -> None:
        self._group.focus_on(row.key)
        self.panel.scroll_to(row.rect.centery - self.panel.viewport.height / 2, instant=instant)

    def _find(self, letters: str) -> None:
        now = pygame.time.get_ticks()
        self._typed = (self._typed if now - self._typed_at < 1000 else "") + letters.lower()
        self._typed_at = now
        match = next((row for row in self._rows if row.label.lower().startswith(self._typed)), None)
        if match:
            self._jump_to(match)

    def handle(self, event: InputEvent) -> None:
        if event.action is Action.BACK or (event.kind is InputKind.DOWN and not self.panel.rect.collidepoint(event.pos)):
            self.closed = True
        elif event.kind is InputKind.TEXT and event.text.strip():
            self._find(event.text)
        else:
            self._group.handle(event)

    def update(self, dt: float) -> None:
        self._group.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        self._group.draw(surface)
