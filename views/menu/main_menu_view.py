"""Главное меню."""

from __future__ import annotations

from config import GAME_VERSION, IS_MOBILE, IS_WEB, data_root
from core.data_loader.game_data import GameData
from core.locale import tr
from core.modes.arcade_run import REWARD
from engine import theme
from engine.anchors import SAFE_AREA, UIAnchor
from engine.ui_widgets import Button
from views.base_view import View
from views.campaign import Campaign, saved_run
from views.menu.hero_select_view import HeroSelectView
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
            ("menu.campaign", self._open_campaign),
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

    def _open_campaign(self) -> None:
        """Данные читаются заново: правки из редактора карт видны без перезапуска."""
        data = GameData(data_root())
        if not data.campaign:
            self.ask(tr("menu.campaign"), tr("menu.broken_data", problem="\n".join(data.problems[:4])), [(tr("menu.ok"), None, True)])
            return
        run = saved_run(self.engine, data)
        if run is None:
            self._choose_hero(data)
            return
        level = run.road[min(run.level + (run.step == REWARD), len(run.road) - 1)]
        note = tr("menu.saved_run", hero=data.creatures[run.hero].name, chapter=level.chapter, hp=run.hp, max_hp=run.max_hp)
        buttons = [
            (tr("menu.continue"), lambda: self._resume(Campaign(self.engine, data, run)), True),
            (tr("menu.new_run"), lambda: self._choose_hero(data), False),
            (tr("menu.cancel"), None, False),
        ]
        self.ask(tr("menu.campaign"), note, buttons)

    def _choose_hero(self, data: GameData) -> None:
        self.engine.push_view(HeroSelectView(self.engine, data))

    def _resume(self, trip: Campaign) -> None:
        self.engine.push_view(self)
        trip.show()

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
