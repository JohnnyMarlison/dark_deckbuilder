"""Тесты идут без монитора и звуковой карты и не трогают настоящие сохранения."""

import os
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame
import pytest

from core.data_loader.game_data import GameData
from engine.app import Engine
from engine.storage import StorageManager
from engine.ui_widgets import Widget
from views.menu.main_menu_view import MainMenuView

DATA = Path(__file__).resolve().parent.parent / "data"


class Player:
    """Играет за человека: нажимает клавиши и кнопки мыши, смотрит на экран."""

    def __init__(self, engine: Engine):
        self.engine = engine

    @property
    def screen(self) -> str:
        return type(self.engine.view).__name__

    def frames(self, count: int = 1) -> None:
        for _ in range(count):
            self.engine.step(1 / 60)

    def _post(self, kind: int, **attributes) -> None:
        pygame.event.post(pygame.event.Event(kind, **attributes))
        self.frames()

    def key(self, key: int, mod: int = 0) -> None:
        self._post(pygame.KEYDOWN, key=key, mod=mod)
        self._post(pygame.KEYUP, key=key, mod=mod)

    def move(self, pos) -> None:
        self._post(pygame.MOUSEMOTION, pos=pos, rel=(1, 1), buttons=(0, 0, 0), touch=False)

    def click(self, pos) -> None:
        self.move(pos)
        self._post(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, touch=False)
        self._post(pygame.MOUSEBUTTONUP, pos=pos, button=1, touch=False)

    def button(self, label: str):
        view = self.engine.view
        widgets = view.modal.buttons if view.modal else view.ui.widgets
        return next(widget for widget in widgets if getattr(widget, "label", None) == label)

    def press(self, label: str) -> None:
        self.click(self.button(label).rect.center)


@pytest.fixture
def storage(tmp_path):
    return StorageManager(tmp_path)


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    """Engine меняет общие настройки виджетов: возвращаем их после каждого теста."""
    monkeypatch.setattr(Widget, "play_sound", Widget.__dict__["play_sound"])
    monkeypatch.setattr(Widget, "animations", True)
    yield
    if pygame.display.get_init():
        pygame.event.clear()


@pytest.fixture
def player(storage):
    engine = Engine(storage)
    engine.running = True
    engine.push_view(MainMenuView(engine))
    return Player(engine)


@pytest.fixture(scope="session")
def data():
    """Настоящие данные игры. Только для чтения."""
    return GameData(DATA)
