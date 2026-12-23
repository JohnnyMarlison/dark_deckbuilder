import pytest

from engine.anchors import SAFE_AREA, UIAnchor
from engine.display import fit_window
from engine.input_manager import Action, InputEvent, InputKind
from engine.ui_widgets import Button, Choice, ScrollPanel, Slider, WidgetGroup


def at(kind, x, y, touch=False):
    return InputEvent(kind, (x, y), touch=touch)


def act(action):
    return InputEvent(InputKind.ACTION, action=action)


def test_anchors_respect_safe_margin():
    assert UIAnchor.TOP_LEFT.place((100, 50)).topleft == (48, 48)
    assert UIAnchor.BOTTOM_RIGHT.place((100, 50)).bottomright == (1872, 1032)
    assert UIAnchor.CENTER.place((100, 50), (10, -5)).center == (970, 535)
    for anchor in UIAnchor:
        assert SAFE_AREA.contains(anchor.place((300, 200)))


@pytest.mark.parametrize("desktop", [(1366, 768), (1920, 1080), (1280, 1024), (3840, 2160), (800, 600)])
def test_window_fits_desktop(desktop):
    width, height = fit_window(desktop)
    assert width < desktop[0] and height < desktop[1]
    assert width / height == pytest.approx(16 / 9, abs=0.01)


def test_button_fires_only_when_released_inside():
    clicks = []
    button = Button((0, 0, 100, 50), "Ок", lambda: clicks.append(1))
    button.handle(at(InputKind.DOWN, 50, 25))
    button.handle(at(InputKind.UP, 500, 25))
    assert clicks == []
    button.handle(at(InputKind.DOWN, 50, 25))
    button.handle(at(InputKind.UP, 60, 25))
    assert clicks == [1]
    button.enabled = False
    assert button.handle(at(InputKind.DOWN, 50, 25)) is False


def test_finger_gets_wider_target_than_mouse():
    button = Button((100, 100, 100, 50), "Ок", lambda: None)
    assert not button.hit(at(InputKind.DOWN, 92, 125))
    assert button.hit(at(InputKind.DOWN, 92, 125, touch=True))


def test_slider_drag_commit_and_cancel():
    changes, commits = [], []
    slider = Slider((0, 0, 624, 60), 0.5, changes.append, lambda: commits.append(slider.value))
    slider.handle(at(InputKind.DOWN, 264, 30))
    slider.handle(at(InputKind.MOVE, 9999, 30))
    assert slider.value == 1.0 and commits == []
    slider.handle(at(InputKind.UP, 9999, 30))
    assert commits == [1.0]
    slider.handle(at(InputKind.DOWN, 14, 30))
    assert slider.value == 0.0
    slider.handle(InputEvent(InputKind.CANCEL))
    assert slider.value == 1.0 and changes[-1] == 1.0 and commits == [1.0]


def make_panel():
    changes = []
    slider = Slider((0, 200, 500, 60), 0.5, changes.append, lambda: None)
    last = Button((0, 900, 200, 60), "Низ", lambda: changes.append("низ"))
    return ScrollPanel((100, 100, 600, 424), [slider, last], 1000), slider, last, changes


def test_panel_scrolls_by_finger_without_touching_slider():
    panel, slider, _, _ = make_panel()
    panel.handle(at(InputKind.DOWN, 200, 340, touch=True))
    assert slider.pressed
    panel.handle(at(InputKind.MOVE, 205, 240, touch=True))
    assert panel.offset == 100
    assert not slider.pressed and slider.value == 0.5
    panel.handle(at(InputKind.UP, 205, 240, touch=True))
    panel.handle(at(InputKind.MOVE, 205, 100, touch=True))
    assert panel.offset == 100


def test_panel_click_lands_on_scrolled_child_and_not_outside():
    panel, _, last, changes = make_panel()
    panel.scroll_to(9999, instant=True)
    assert panel.offset == panel.max_offset == 600
    y = panel.viewport.y + last.rect.centery - 600
    panel.handle(at(InputKind.DOWN, 150, y))
    panel.handle(at(InputKind.UP, 150, y))
    assert changes == ["низ"]
    panel.scroll_to(0, instant=True)
    assert panel.handle(at(InputKind.DOWN, 150, 1012)) is False  # кнопка за нижним краем


def test_keyboard_focus_reveals_and_activates():
    panel, slider, last, changes = make_panel()
    outside = Button((800, 800, 100, 50), "Рядом", lambda: changes.append("рядом"))
    group = WidgetGroup([panel, outside])
    group.handle(act(Action.DOWN))
    assert slider.focused
    group.handle(act(Action.RIGHT))
    assert slider.value == 0.55
    group.handle(act(Action.DOWN))
    assert last.focused and panel._target == 600
    group.handle(act(Action.CONFIRM))
    group.handle(act(Action.NEXT))
    group.handle(act(Action.CONFIRM))
    assert changes[-2:] == ["низ", "рядом"]
    group.handle(act(Action.NEXT))
    assert slider.focused  # по кругу
    group.handle(at(InputKind.DOWN, 5, 5))
    assert not slider.focused


def test_choice_selects_segment():
    picked = []
    choice = Choice((0, 0, 300, 50), [(30, "30"), (60, "60"), (120, "120")], 30, picked.append)
    choice.handle(at(InputKind.DOWN, 299, 25))
    choice.handle(at(InputKind.UP, 210, 25))
    assert picked == [120]
    choice.adjust(+1)
    assert picked == [120]
    choice.handle(at(InputKind.DOWN, 10, 25))
    choice.handle(at(InputKind.UP, 150, 25))
    assert picked == [120]  # отпустили на другом варианте
