import pygame
import pytest

from engine.input_manager import Action, InputDevice, InputKind, InputManager


@pytest.fixture
def manager():
    return InputManager()


def finger(kind, x, y, finger_id=1):
    return pygame.event.Event(kind, x=x / 1920, y=y / 1080, dx=0, dy=0, finger_id=finger_id, touch_id=0)


def kinds(events):
    return [event.kind for event in events]


def test_mouse_click_is_tap(manager):
    down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(100, 100), button=1, touch=False)
    up = pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(104, 100), button=1, touch=False)
    assert kinds(manager.process([down], 0)) == [InputKind.DOWN]
    assert kinds(manager.process([up], 0.1)) == [InputKind.UP, InputKind.TAP]
    assert manager.device is InputDevice.MOUSE


def test_touch_uses_canvas_coordinates_and_ignores_mouse_copy(manager):
    copy = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(5, 5), button=1, touch=True)
    events = manager.process([finger(pygame.FINGERDOWN, 960, 540), copy], 0)
    assert kinds(events) == [InputKind.DOWN]
    assert events[0].pos == pytest.approx((960, 540)) and events[0].touch
    assert manager.device is InputDevice.TOUCH


def test_long_press_fires_once_and_is_not_a_tap(manager):
    manager.process([finger(pygame.FINGERDOWN, 300, 300)], 0)
    assert manager.process([], 0.3) == []
    assert kinds(manager.process([], 0.5)) == [InputKind.LONG_PRESS]
    assert manager.process([], 0.9) == []
    assert kinds(manager.process([finger(pygame.FINGERUP, 300, 300)], 1.0)) == [InputKind.UP]


def test_swipe_has_direction(manager):
    manager.process([finger(pygame.FINGERDOWN, 900, 500)], 0)
    manager.process([finger(pygame.FINGERMOTION, 700, 500)], 0.1)
    events = manager.process([finger(pygame.FINGERUP, 600, 510)], 0.2)
    assert kinds(events) == [InputKind.UP, InputKind.SWIPE]
    assert events[1].delta == pytest.approx((-300, 10))


def test_second_finger_is_ignored(manager):
    manager.process([finger(pygame.FINGERDOWN, 100, 100, 1)], 0)
    assert manager.process([finger(pygame.FINGERDOWN, 900, 900, 2), finger(pygame.FINGERUP, 900, 900, 2)], 0.1) == []
    assert kinds(manager.process([finger(pygame.FINGERUP, 100, 100, 1)], 0.2)) == [InputKind.UP, InputKind.TAP]


def test_keyboard_actions(manager):
    def press(key, mod=0):
        return [e.action for e in manager.process([pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod)], 0)]

    assert press(pygame.K_ESCAPE) == [Action.BACK]
    assert press(pygame.K_TAB, pygame.KMOD_LSHIFT) == [Action.PREVIOUS]
    assert press(pygame.K_TAB, pygame.KMOD_LALT) == []
    assert press(pygame.K_RETURN, pygame.KMOD_LALT) == [Action.FULLSCREEN]
    assert press(pygame.K_q) == []


def test_held_arrow_repeats_until_released(manager):
    manager.process([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT, mod=0)], 0)
    assert manager.process([], 0.2) == []
    assert [e.action for e in manager.process([], 0.4)] == [Action.RIGHT]
    manager.process([pygame.event.Event(pygame.KEYUP, key=pygame.K_RIGHT, mod=0)], 0.41)
    assert manager.process([], 2) == []


def test_losing_window_focus_cancels_press(manager):
    manager.process([pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(9, 9), button=1, touch=False)], 0)
    assert kinds(manager.process([pygame.event.Event(pygame.WINDOWFOCUSLOST)], 0.1)) == [InputKind.CANCEL]
    assert manager.process([], 5) == []
