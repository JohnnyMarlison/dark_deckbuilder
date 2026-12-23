"""Основа экрана: виджеты, модальное окно и кнопка «Назад»."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING

import pygame

from engine.input_manager import Action, InputEvent
from engine.ui_forms import Dropdown, OptionList
from engine.ui_widgets import ModalFrame, Widget, WidgetGroup

if TYPE_CHECKING:
    from engine.app import Engine


class View:
    def __init__(self, engine: Engine):
        self.engine = engine
        self.ui = WidgetGroup()
        self.modal: ModalFrame | None = None
        self.popup: OptionList | None = None  # раскрытый Dropdown

    def on_quit(self) -> None:
        """Игрок закрывает окно программы."""
        self.engine.quit()

    def on_back(self) -> None:
        """Esc или системная «Назад». По умолчанию возвращает на прошлый экран."""
        self.engine.pop_view()

    def open_options(self, dropdown: Dropdown) -> None:
        self.popup = OptionList(dropdown)

    def ask(self, title: str, message: str, buttons: Sequence[tuple[str, Callable[[], None] | None, bool]],
            body: Sequence[Widget] = (), body_height: int = 0) -> None:  # fmt: skip
        """Открывает окно с вопросом. Любая кнопка его закрывает, None — без действия."""

        def closing(action: Callable[[], None] | None) -> Callable[[], None]:
            def run() -> None:
                self.modal = None
                if action:
                    action()

            return run

        self.ui.cancel()
        closing_buttons = [(label, closing(action), main) for label, action, main in buttons]
        self.modal = ModalFrame(title, message, closing_buttons, body, body_height)

    def handle(self, event: InputEvent) -> None:
        if self.modal:
            self.modal.handle(event)
        elif self.popup:
            popup = self.popup
            popup.handle(event)
            if popup.closed and self.popup is popup:
                self.popup = None
        elif not self.ui.handle(event) and event.action is Action.BACK:
            self.on_back()

    def update(self, dt: float) -> None:
        self.ui.update(dt)
        if self.popup:
            self.popup.update(dt)
        if self.modal:
            self.modal.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        self.draw_scene(surface)
        self.ui.draw(surface)
        if self.popup:
            self.popup.draw(surface)
        if self.modal:
            self.modal.draw(surface)

    def draw_scene(self, surface: pygame.Surface) -> None:
        """Всё, что лежит под виджетами."""
        raise NotImplementedError
