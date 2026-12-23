"""InputManager: мышь, клавиатура и сенсорный экран в одном наборе событий.

Экраны игры не читают события pygame. Они получают InputEvent, поэтому
одинаково работают на ПК и телефоне.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from enum import Enum, auto

import pygame

from config import IS_MOBILE, VIRTUAL_SIZE

TAP_SLOP = 18  # на сколько пикселей может сместиться палец, чтобы это осталось касанием
LONG_PRESS_TIME = 0.45
SWIPE_DISTANCE = 120
SWIPE_TIME = 0.5
_REPEAT_DELAY = 0.35
_REPEAT_INTERVAL = 0.06


class InputDevice(Enum):
    MOUSE = auto()
    TOUCH = auto()
    KEYBOARD = auto()


class InputKind(Enum):
    DOWN = auto()  # нажали кнопку мыши или коснулись экрана
    MOVE = auto()
    UP = auto()
    CANCEL = auto()  # нажатие прервано: окно потеряло фокус или началась прокрутка
    TAP = auto()  # короткое нажатие без сдвига, приходит после UP
    LONG_PRESS = auto()
    SWIPE = auto()  # быстрый взмах пальцем, направление в delta
    SCROLL = auto()  # колесо мыши, delta в шагах колеса
    ACTION = auto()  # команда с клавиатуры, см. Action


class Action(Enum):
    BACK = auto()
    CONFIRM = auto()
    UP = auto()
    DOWN = auto()
    LEFT = auto()
    RIGHT = auto()
    NEXT = auto()
    PREVIOUS = auto()
    FULLSCREEN = auto()
    DEV = auto()


@dataclass(frozen=True)
class InputEvent:
    kind: InputKind
    pos: tuple[float, float] = (0, 0)
    delta: tuple[float, float] = (0, 0)
    action: Action | None = None
    touch: bool = False

    def shifted(self, dx: float, dy: float) -> InputEvent:
        return replace(self, pos=(self.pos[0] + dx, self.pos[1] + dy))


_KEYS = {
    pygame.K_ESCAPE: Action.BACK,
    pygame.K_AC_BACK: Action.BACK,  # системная «Назад» на Android
    pygame.K_RETURN: Action.CONFIRM,
    pygame.K_KP_ENTER: Action.CONFIRM,
    pygame.K_SPACE: Action.CONFIRM,
    pygame.K_UP: Action.UP,
    pygame.K_DOWN: Action.DOWN,
    pygame.K_LEFT: Action.LEFT,
    pygame.K_RIGHT: Action.RIGHT,
    pygame.K_TAB: Action.NEXT,
    pygame.K_F11: Action.FULLSCREEN,
    pygame.K_F1: Action.DEV,
}
_REPEATABLE = {Action.UP, Action.DOWN, Action.LEFT, Action.RIGHT, Action.NEXT, Action.PREVIOUS}


@dataclass
class _Press:
    start: tuple[float, float]
    time: float
    touch: bool
    still: bool = True
    held: bool = False


class InputManager:
    def __init__(self):
        # На ПК с сенсорным экраном режим сменится при первом касании.
        self.device = InputDevice.TOUCH if IS_MOBILE else InputDevice.MOUSE
        self.pointer: tuple[float, float] = (0, 0)
        self._press: _Press | None = None
        self._finger: int | None = None
        self._repeat: tuple[int, Action, float] | None = None

    def process(self, events: Iterable[pygame.event.Event], now: float) -> list[InputEvent]:
        """Переводит события кадра. now — время в секундах."""
        out: list[InputEvent] = []
        for event in events:
            self._translate(event, now, out)
        press = self._press
        if press and press.still and not press.held and now - press.time >= LONG_PRESS_TIME:
            press.held = True
            out.append(InputEvent(InputKind.LONG_PRESS, press.start, touch=press.touch))
        if self._repeat and now >= self._repeat[2]:
            key, action, _ = self._repeat
            self._repeat = (key, action, now + _REPEAT_INTERVAL)
            out.append(InputEvent(InputKind.ACTION, action=action))
        return out

    def reset(self) -> None:
        """Забывает незавершённые нажатия, например после пересоздания окна."""
        self._press = self._finger = self._repeat = None

    def _translate(self, event: pygame.event.Event, now: float, out: list[InputEvent]) -> None:
        kind = event.type
        if kind in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
            if getattr(event, "touch", False):
                return  # SDL дублирует касания событиями мыши
            self._translate_mouse(event, now, out)
        elif kind in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            self._translate_finger(event, now, out)
        elif kind == pygame.MOUSEWHEEL:
            self.device = InputDevice.MOUSE
            delta = (getattr(event, "precise_x", event.x), getattr(event, "precise_y", event.y))
            out.append(InputEvent(InputKind.SCROLL, self.pointer, delta))
        elif kind == pygame.KEYDOWN:
            self._key_down(event, now, out)
        elif kind == pygame.KEYUP:
            if self._repeat and self._repeat[0] == event.key:
                self._repeat = None
        elif kind == pygame.WINDOWFOCUSLOST:
            if self._press:
                out.append(InputEvent(InputKind.CANCEL, self.pointer, touch=self._press.touch))
            self.reset()

    def _translate_mouse(self, event: pygame.event.Event, now: float, out: list[InputEvent]) -> None:
        if event.type == pygame.MOUSEMOTION:
            if event.rel != (0, 0):
                self.device = InputDevice.MOUSE
            self._pointer_move(event.pos, False, out)
        elif event.button == pygame.BUTTON_LEFT:
            self.device = InputDevice.MOUSE
            if event.type == pygame.MOUSEBUTTONDOWN:
                self._pointer_down(event.pos, now, False, out)
            else:
                self._pointer_up(event.pos, now, False, out)

    def _translate_finger(self, event: pygame.event.Event, now: float, out: list[InputEvent]) -> None:
        self.device = InputDevice.TOUCH
        pos = (event.x * VIRTUAL_SIZE[0], event.y * VIRTUAL_SIZE[1])
        if event.type == pygame.FINGERDOWN:
            if self._finger is None:  # второй и следующие пальцы не учитываются
                self._finger = event.finger_id
                self._pointer_down(pos, now, True, out)
        elif event.finger_id == self._finger:
            if event.type == pygame.FINGERMOTION:
                self._pointer_move(pos, True, out)
            else:
                self._finger = None
                self._pointer_up(pos, now, True, out)

    def _pointer_down(self, pos, now: float, touch: bool, out: list[InputEvent]) -> None:
        self.pointer = pos
        self._press = _Press(pos, now, touch)
        out.append(InputEvent(InputKind.DOWN, pos, touch=touch))

    def _pointer_move(self, pos, touch: bool, out: list[InputEvent]) -> None:
        delta = (pos[0] - self.pointer[0], pos[1] - self.pointer[1])
        self.pointer = pos
        if self._press and pygame.Vector2(pos).distance_to(self._press.start) > TAP_SLOP:
            self._press.still = False
        out.append(InputEvent(InputKind.MOVE, pos, delta, touch=touch))

    def _pointer_up(self, pos, now: float, touch: bool, out: list[InputEvent]) -> None:
        self.pointer = pos
        press, self._press = self._press, None
        out.append(InputEvent(InputKind.UP, pos, touch=touch))
        if press is None:
            return
        path = pygame.Vector2(pos) - press.start
        if press.still and not press.held and path.length() <= TAP_SLOP:
            out.append(InputEvent(InputKind.TAP, pos, touch=touch))
        elif touch and path.length() >= SWIPE_DISTANCE and now - press.time <= SWIPE_TIME:
            out.append(InputEvent(InputKind.SWIPE, pos, (path.x, path.y), touch=True))

    def _key_down(self, event: pygame.event.Event, now: float, out: list[InputEvent]) -> None:
        action = _KEYS.get(event.key)
        if action is None:
            return
        modifiers = getattr(event, "mod", 0)
        if action is Action.CONFIRM and event.key != pygame.K_SPACE and modifiers & pygame.KMOD_ALT:
            action = Action.FULLSCREEN
        elif action is Action.NEXT:
            if modifiers & pygame.KMOD_ALT:
                return  # Alt+Tab переключает окна
            if modifiers & pygame.KMOD_SHIFT:
                action = Action.PREVIOUS
        self.device = InputDevice.KEYBOARD
        if action in _REPEATABLE:
            self._repeat = (event.key, action, now + _REPEAT_DELAY)
        out.append(InputEvent(InputKind.ACTION, action=action))
