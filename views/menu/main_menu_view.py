"""Главное меню."""

from __future__ import annotations

from config import GAME_VERSION, IS_MOBILE, IS_WEB
from core.locale import tr
from engine import theme
from engine.anchors import SAFE_AREA, UIAnchor
from engine.ui_widgets import Button
from views.base_view import View
from views.settings.settings_view import SettingsView
from visuals.main_menu.backdrop import menu_backdrop

_LEFT = 72  # отступ колонки меню от безопасной области
_BUTTON = (460, 78)
_GAP = 20


class MainMenuView(View):
    def __init__(self, engine):
        super().__init__(engine)
        self.backdrop = menu_backdrop()
        items = [
            ("menu.campaign", None),
            ("menu.expedition", None),
            ("menu.codex", None),
            ("menu.settings", self._open_settings),
        ]
        if not (IS_WEB or IS_MOBILE):  # на телефоне игру закрывает система
            items.append(("menu.exit", self._ask_exit))
        column = UIAnchor.LEFT.place((_BUTTON[0], len(items) * (_BUTTON[1] + _GAP) - _GAP), (_LEFT, 150))
        self.ui.widgets = [
            Button(
                (column.x, column.y + i * (_BUTTON[1] + _GAP), *_BUTTON),
                tr(key),
                action or (lambda: None),
                enabled=action is not None,
                align="left",
                note="" if action else tr("menu.soon"),
            )
            for i, (key, action) in enumerate(items)
        ]

    def _open_settings(self) -> None:
        self.engine.push_view(SettingsView(self.engine))

    def _ask_exit(self) -> None:
        buttons = [(tr("menu.exit_yes"), self.engine.quit, True), (tr("menu.exit_no"), None, False)]
        self.ask(tr("menu.exit"), tr("menu.exit_question"), buttons)

    def on_back(self) -> None:
        if not (IS_WEB or IS_MOBILE):
            self._ask_exit()

    def update(self, dt):
        super().update(dt)
        if self.engine.settings.animations:
            self.backdrop.update(dt)

    def draw_scene(self, surface):
        self.backdrop.draw(surface)
        x = SAFE_AREA.x + _LEFT
        theme.draw_text(surface, "Heroes", (x - 6, 176), 168, theme.GOLD_BRIGHT, theme.TITLE)
        theme.draw_text(surface, "Cards and Decks", (x, 290), 70, theme.PARCHMENT, theme.TITLE)
        corner = UIAnchor.BOTTOM_RIGHT.place((0, 0))
        theme.draw_text(surface, tr("app.version", version=GAME_VERSION), (corner.x, corner.y - 12), 24, theme.ASH, align="right")
