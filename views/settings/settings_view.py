"""Экран настроек. Изменения действуют сразу и сохраняются сами."""

from __future__ import annotations

from config import FPS_LIMITS, IS_MOBILE, IS_WEB
from core.locale import tr
from engine import theme
from engine.anchors import SCREEN_RECT, UIAnchor
from engine.ui_widgets import Button, Choice, Divider, Label, ScrollPanel, Slider, Widget
from views.base_view import View
from visuals.main_menu.backdrop import menu_backdrop

_PANEL = (1240, 730)
_PAD = 44  # отступ строк от края панели
_ROW = 92
_CONTROL = (520, 60)

_KEYS = ("key_select", "key_confirm", "key_back", "key_fullscreen")


class SettingsView(View):
    def __init__(self, engine):
        super().__init__(engine)
        settings = engine.settings
        panel_rect = UIAnchor.CENTER.place(_PANEL, (0, 20))
        self._rows: list[Widget] = []
        self._y = 20
        self._width = panel_rect.width - 24 - 2 * _PAD  # 24 — поля ScrollPanel
        save = engine.save_settings

        self._heading(tr("settings.screen"))
        self.fullscreen = Choice(self._control(tr("settings.mode")), [(False, tr("settings.windowed")), (True, tr("settings.fullscreen"))],
                                 settings.fullscreen, engine.set_fullscreen)  # fmt: skip
        self.fps = Choice(self._control(tr("settings.fps"), tr("settings.fps_note")),
                          [(limit, str(limit)) for limit in FPS_LIMITS],
                          settings.fps_limit, lambda value: self._change("fps_limit", value))  # fmt: skip
        self.animations = Choice(self._control(tr("settings.animations")), [(True, tr("settings.on")), (False, tr("settings.off"))],
                                 settings.animations, lambda value: self._change("animations", value))  # fmt: skip
        self._heading(tr("settings.sound"))
        self.sfx = Slider(self._control(tr("settings.sfx")), settings.sfx_volume,
                          lambda value: self._change("sfx_volume", value, save=False), save)  # fmt: skip
        self.music = Slider(self._control(tr("settings.music"), tr("settings.music_note")), settings.music_volume,
                            lambda value: self._change("music_volume", value, save=False), save)  # fmt: skip
        if not IS_MOBILE:
            self._heading(tr("settings.controls"))
            for key in _KEYS:
                self._row(tr(f"settings.{key}"))
                at = (_PAD + self._width, self._y - _ROW // 2)
                self._rows.append(Label(at, tr(f"settings.{key}_keys"), 28, theme.ASH, align="right"))

        self._rows += [self.fullscreen, self.fps, self.animations, self.sfx, self.music]
        if IS_WEB or IS_MOBILE:
            self.fullscreen.enabled = False
        self.panel = ScrollPanel(panel_rect, self._rows, self._y + 20)
        self.ui.widgets = [
            self.panel,
            Button(UIAnchor.BOTTOM_LEFT.place((280, 72)), tr("settings.back"), self.on_back),
            Button(UIAnchor.BOTTOM_RIGHT.place((280, 72)), tr("settings.reset"), self._ask_reset),
        ]

    def _heading(self, title: str) -> None:
        self._y += 14
        self._rows.append(Label((_PAD, self._y + 34), title, 40, theme.GOLD_BRIGHT, theme.TITLE))
        self._y += 72

    def _row(self, label: str, note: str = "") -> None:
        """Подпись слева и линия под строкой."""
        middle = self._y + _ROW // 2
        self._rows.append(Label((_PAD, middle - (15 if note else 0)), label, 32, theme.PARCHMENT))
        if note:
            self._rows.append(Label((_PAD, middle + 19), note, 24, theme.ASH))
        self._y += _ROW
        self._rows.append(Divider((_PAD, self._y - 1, self._width, 1)))

    def _control(self, label: str, note: str = "") -> tuple[int, int, int, int]:
        """Добавляет строку и возвращает место для виджета справа."""
        self._row(label, note)
        width, height = _CONTROL
        return _PAD + self._width - width, self._y - _ROW + (_ROW - height) // 2, width, height

    def _change(self, name: str, value, *, save: bool = True) -> None:
        setattr(self.engine.settings, name, value)
        self.engine.apply_settings()
        if save:
            self.engine.save_settings()

    def _ask_reset(self) -> None:
        self.ask(tr("settings.reset_title"), tr("settings.reset_question"),
                 [(tr("settings.reset"), self.engine.reset_settings, True), (tr("settings.cancel"), None, False)])  # fmt: skip

    def update(self, dt):
        # Значения меняются и в обход виджетов: клавишей F11 и сбросом.
        settings = self.engine.settings
        self.fullscreen.value = settings.fullscreen
        self.fps.value = settings.fps_limit
        self.animations.value = settings.animations
        self.sfx.value = settings.sfx_volume
        self.music.value = settings.music_volume
        super().update(dt)

    def draw_scene(self, surface):
        menu_backdrop().draw_dimmed(surface)
        theme.draw_text(surface, tr("settings.title"), (SCREEN_RECT.centerx, 104), 84, theme.GOLD_BRIGHT, theme.TITLE, "center")
