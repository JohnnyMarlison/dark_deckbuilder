"""Панель разработчика: F1 открывает и закрывает."""

from __future__ import annotations

import pygame

from config import SAFE_MARGIN
from dev_tools.god_mode import GodMode
from engine import theme
from engine.anchors import SAFE_AREA, SCREEN_RECT, UIAnchor
from engine.input_manager import Action, InputEvent, InputKind
from engine.ui_widgets import Choice, WidgetGroup

_ON_OFF = [(False, "Выкл"), (True, "Вкл")]


class DevOverlay:
    def __init__(self, engine):
        self.engine = engine
        self.visible = False
        self.god_mode = GodMode()
        self.show_grid = False
        self.rect = UIAnchor.TOP_RIGHT.place((520, 330))
        left, top = self.rect.right - 284, self.rect.y + 176
        self._ui = WidgetGroup([
            Choice((left, top, 260, 52), _ON_OFF, False, self._set_god_mode),
            Choice((left, top + 72, 260, 52), _ON_OFF, False, self._set_grid),
        ])  # fmt: skip

    def _set_god_mode(self, enabled: bool) -> None:
        self.god_mode.enabled = enabled

    def _set_grid(self, enabled: bool) -> None:
        self.show_grid = enabled

    def handle(self, event: InputEvent) -> bool:
        """True, если событие забрала панель и экрану игры его не отдаём."""
        if event.action is Action.DEV:
            self.visible = not self.visible
            return True
        if not self.visible or event.kind is InputKind.ACTION:
            return False
        self._ui.handle(event)
        return event.kind is InputKind.DOWN and self.rect.collidepoint(event.pos)

    def update(self, dt: float) -> None:
        self._ui.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        if self.show_grid:
            self._draw_grid(surface)
        if not self.visible:
            return
        surface.blit(theme.plate(self.rect.size, theme.SLATE, theme.OBSIDIAN, theme.GOLD_DARK, 12, 240), self.rect)
        x, y = self.rect.x + 28, self.rect.y
        pointer = self.engine.input.pointer
        lines = (
            f"{self.engine.clock.get_fps():.0f} FPS из {self.engine.settings.fps_limit}",
            f"Ввод: {self.engine.input.device.name}, {pointer[0]:.0f} × {pointer[1]:.0f}",
            f"Экран: {type(self.engine.view).__name__}",
        )
        for index, line in enumerate(lines):
            theme.draw_text(surface, line, (x, y + 40 + index * 40), 26, theme.PARCHMENT)
        theme.draw_text(surface, "God-Mode", (x, y + 202), 28, theme.GOLD_BRIGHT)
        theme.draw_text(surface, "Сетка якорей", (x, y + 274), 28, theme.GOLD_BRIGHT)
        self._ui.draw(surface)

    @staticmethod
    def _draw_grid(surface: pygame.Surface) -> None:
        """Границы SAFE_MARGIN и девять точек UIAnchor."""
        color = (96, 190, 150)
        pygame.draw.rect(surface, color, SAFE_AREA, 1)
        pygame.draw.line(surface, color, SCREEN_RECT.midtop, SCREEN_RECT.midbottom)
        pygame.draw.line(surface, color, SCREEN_RECT.midleft, SCREEN_RECT.midright)
        for anchor in UIAnchor:
            pygame.draw.circle(surface, color, anchor.place((0, 0)).topleft, 8, 2)
        theme.draw_text(surface, f"SAFE_MARGIN {SAFE_MARGIN}", (SAFE_AREA.x + 16, SAFE_AREA.y + 22), 22, color)
