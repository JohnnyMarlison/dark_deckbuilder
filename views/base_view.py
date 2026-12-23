"""Основа экрана: виджеты, модальное окно и кнопка «Назад»."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

import pygame

from engine.input_manager import Action, InputEvent
from engine.ui_widgets import ModalFrame, WidgetGroup

if TYPE_CHECKING:
    from engine.app import Engine


class View:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.ui = WidgetGroup()
        self.modal: ModalFrame | None = None

    def on_back(self) -> None:
        """Esc или системная «Назад». По умолчанию возвращает на прошлый экран."""
        self.engine.pop_view()

    def ask(self, title: str, message: str, buttons: Sequence[tuple[str, Callable[[], None] | None, bool]]) -> None:
        """Открывает окно с вопросом. Любая кнопка его закрывает, None — без действия."""

        def closing(action: Callable[[], None] | None) -> Callable[[], None]:
            def run() -> None:
                self.modal = None
                if action:
                    action()

            return run

        self.ui.cancel()
        self.modal = ModalFrame(title, message, [(label, closing(action), main) for label, action, main in buttons])

    def handle(self, event: InputEvent) -> None:
        if self.modal:
            self.modal.handle(event)
        elif not self.ui.handle(event) and event.action is Action.BACK:
            self.on_back()

    def update(self, dt: float) -> None:
        self.ui.update(dt)
        if self.modal:
            self.modal.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        self.draw_scene(surface)
        self.ui.draw(surface)
        if self.modal:
            self.modal.draw(surface)

    def draw_scene(self, surface: pygame.Surface) -> None:
        """Всё, что лежит под виджетами."""
        raise NotImplementedError
