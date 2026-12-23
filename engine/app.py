"""Engine: запуск pygame, игровой цикл и стопка экранов."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Protocol

import pygame

from config import GAME_TITLE
from engine.audio.audio_manager import AudioManager
from engine.display import Display, configure_sdl
from engine.input_manager import Action, InputEvent, InputManager
from engine.settings import GameSettings
from engine.storage import StorageManager
from engine.ui_widgets import Widget

log = logging.getLogger(__name__)

_MAX_FRAME = 0.1  # после паузы (свернули окно, отладчик) анимации не прыгают


class Screen(Protocol):
    """То, что движок умеет показывать. Готовая основа — views.base_view.View."""

    def handle(self, event: InputEvent) -> None: ...
    def update(self, dt: float) -> None: ...
    def draw(self, surface: pygame.Surface) -> None: ...
    def on_quit(self) -> None: ...


class Overlay(Protocol):
    """Панель поверх экрана. handle возвращает True, если забрала событие себе."""

    def handle(self, event: InputEvent) -> bool: ...
    def update(self, dt: float) -> None: ...
    def draw(self, surface: pygame.Surface) -> None: ...


class Engine:
    def __init__(self, storage: StorageManager, title: str = GAME_TITLE):
        self.storage = storage
        self.settings = GameSettings.load(storage)
        configure_sdl()
        pygame.mixer.pre_init(44100, -16, 2, 512, allowedchanges=0)
        pygame.init()
        self.display = Display(self.settings.fullscreen, title)
        self.settings.fullscreen = self.display.fullscreen
        self.input = InputManager()
        self.audio = AudioManager(self.settings.sfx_volume, self.settings.music_volume)
        Widget.play_sound = staticmethod(self.audio.play)
        self.overlay: Overlay | None = None  # панель dev_tools, рисуется поверх экрана
        self.clock = pygame.time.Clock()
        self.running = False
        self._views: list[Screen] = []
        self.apply_settings()

    # --- экраны ---

    @property
    def view(self) -> Screen:
        return self._views[-1]

    def push_view(self, view: Screen) -> None:
        self._views.append(view)

    def pop_view(self) -> None:
        if len(self._views) > 1:
            self._views.pop()

    def replace_view(self, view: Screen) -> None:
        """Меняет верхний экран: «Назад» с нового ведёт туда же, куда вело со старого."""
        self._views[-1] = view

    def quit(self) -> None:
        self.running = False

    # --- настройки ---

    def apply_settings(self) -> None:
        """Применяет всё, кроме режима экрана: для него есть set_fullscreen."""
        self.audio.set_volumes(self.settings.sfx_volume, self.settings.music_volume)
        Widget.animations = self.settings.animations

    def save_settings(self) -> None:
        self.settings.save(self.storage)

    def reset_settings(self) -> None:
        defaults = GameSettings()
        fullscreen_changed = defaults.fullscreen != self.settings.fullscreen
        self.settings = defaults
        self.apply_settings()
        if fullscreen_changed:
            self.set_fullscreen(defaults.fullscreen)
        else:
            self.save_settings()

    def set_fullscreen(self, fullscreen: bool) -> None:
        self.display.set_fullscreen(fullscreen)
        self.input.reset()
        self.settings.fullscreen = self.display.fullscreen
        self.save_settings()

    # --- цикл ---

    async def run(self) -> None:
        self.running = True
        try:
            while self.running:
                dt = min(self.clock.tick(self.settings.fps_limit) / 1000, _MAX_FRAME)
                self.step(dt)
                await asyncio.sleep(0)  # в браузере отдаёт управление странице
        finally:
            pygame.quit()

    def step(self, dt: float) -> None:
        """Один кадр."""
        events = pygame.event.get()
        if any(event.type == pygame.QUIT for event in events):
            self.view.on_quit()
        self._dispatch(self.input.process(events, time.monotonic()))
        self.view.update(dt)
        if self.overlay:
            self.overlay.update(dt)
        self.view.draw(self.display.surface)
        if self.overlay:
            self.overlay.draw(self.display.surface)
        self.display.flip()

    def _dispatch(self, events: list[InputEvent]) -> None:
        view = self.view
        for event in events:
            if event.action is Action.FULLSCREEN:
                self.set_fullscreen(not self.settings.fullscreen)
                continue
            if self.overlay and self.overlay.handle(event):
                continue
            view.handle(event)
            if self.view is not view:
                break  # остаток нажатия не должен попасть на новый экран
