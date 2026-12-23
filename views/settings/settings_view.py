"""Экран настроек. Изменения действуют сразу и сохраняются сами."""

from __future__ import annotations

from config import FPS_LIMITS, IS_MOBILE, IS_WEB
from engine import theme
from engine.anchors import SCREEN_RECT, UIAnchor
from engine.ui_widgets import Button, Choice, Divider, Label, ScrollPanel, Slider, Widget
from views.base_view import View
from visuals.main_menu.backdrop import menu_backdrop

_PANEL = (1240, 730)
_PAD = 44  # отступ строк от края панели
_ROW = 92
_CONTROL = (520, 60)

_KEYS = (
    ("Выбрать пункт", "Стрелки, Tab"),
    ("Подтвердить", "Enter, пробел"),
    ("Назад", "Esc"),
    ("Полный экран", "F11, Alt+Enter"),
)


class SettingsView(View):
    def __init__(self, engine):
        super().__init__(engine)
        settings = engine.settings
        panel_rect = UIAnchor.CENTER.place(_PANEL, (0, 20))
        self._rows: list[Widget] = []
        self._y = 20
        self._width = panel_rect.width - 24 - 2 * _PAD  # 24 — поля ScrollPanel
        save = engine.save_settings

        self._heading("Экран")
        self.fullscreen = Choice(self._control("Режим"), [(False, "В окне"), (True, "Полный экран")],
                                 settings.fullscreen, engine.set_fullscreen)  # fmt: skip
        self.fps = Choice(self._control("Кадров в секунду", "30 бережёт батарею"),
                          [(limit, str(limit)) for limit in FPS_LIMITS],
                          settings.fps_limit, lambda value: self._change("fps_limit", value))  # fmt: skip
        self.animations = Choice(self._control("Анимации"), [(True, "Включены"), (False, "Выключены")],
                                 settings.animations, lambda value: self._change("animations", value))  # fmt: skip
        self._heading("Звук")
        self.sfx = Slider(self._control("Громкость эффектов"), settings.sfx_volume,
                          lambda value: self._change("sfx_volume", value, save=False), save)  # fmt: skip
        self.music = Slider(self._control("Громкость музыки", "Музыки в этой версии ещё нет"), settings.music_volume,
                            lambda value: self._change("music_volume", value, save=False), save)  # fmt: skip
        if not IS_MOBILE:
            self._heading("Управление")
            for label, keys in _KEYS:
                self._row(label)
                at = (_PAD + self._width, self._y - _ROW // 2)
                self._rows.append(Label(at, keys, 28, theme.ASH, align="right"))

        self._rows += [self.fullscreen, self.fps, self.animations, self.sfx, self.music]
        if IS_WEB or IS_MOBILE:
            self.fullscreen.enabled = False
        self.panel = ScrollPanel(panel_rect, self._rows, self._y + 20)
        self.ui.widgets = [
            self.panel,
            Button(UIAnchor.BOTTOM_LEFT.place((280, 72)), "Назад", self.on_back),
            Button(UIAnchor.BOTTOM_RIGHT.place((280, 72)), "Сбросить", self._ask_reset),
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
        self.ask("Сброс настроек", "Вернуть экран и звук к исходным значениям?",
                 [("Сбросить", self.engine.reset_settings, True), ("Отмена", None, False)])  # fmt: skip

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
        theme.draw_text(surface, "Настройки", (SCREEN_RECT.centerx, 104), 84, theme.GOLD_BRIGHT, theme.TITLE, "center")
