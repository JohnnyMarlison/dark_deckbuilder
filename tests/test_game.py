"""Сквозные проверки: настоящий движок и экраны, вместо монитора — заглушка SDL."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pygame
import pytest

from engine.settings import GameSettings

ROOT = Path(__file__).resolve().parent.parent


def test_settings_screen_changes_are_applied_and_saved(player, storage):
    player.press("Настройки")
    assert player.screen == "SettingsView"
    view = player.engine.view
    view.fps._select(0)
    view.sfx.adjust(-1)
    player.frames()
    assert player.engine.settings.fps_limit == 30
    assert GameSettings.load(storage) == GameSettings(fps_limit=30, sfx_volume=0.6)
    player.key(pygame.K_ESCAPE)
    assert player.screen == "MainMenuView"


def test_reset_asks_first(player, storage):
    player.press("Настройки")
    player.engine.view.animations._select(1)
    player.press("Сбросить")
    player.key(pygame.K_ESCAPE)
    assert player.engine.settings.animations is False
    player.press("Сбросить")
    player.press("Сбросить")  # теперь это кнопка в окне с вопросом
    assert player.engine.settings == GameSettings.load(storage) == GameSettings()
    player.frames()
    assert player.engine.view.animations.value is True


def test_fullscreen_key_works_everywhere_and_is_remembered(player, storage):
    player.press("Настройки")
    for expected in (True, False, True):
        player.key(pygame.K_F11)
        assert pygame.display.is_fullscreen() is expected
        assert GameSettings.load(storage).fullscreen is expected
        assert player.engine.view.fullscreen.value is expected
        assert player.engine.running


def test_window_is_smaller_than_desktop(player):
    desktop = pygame.display.get_desktop_sizes()[0]
    window = pygame.display.get_window_size()
    assert window[0] < desktop[0] and window[1] < desktop[1]
    assert player.engine.display.surface.get_size() == (1920, 1080)


def test_disabled_items_do_nothing(player):
    for item in ("Экспедиция", "Кодекс"):
        player.press(item)
        assert player.screen == "MainMenuView" and player.engine.view.modal is None


def test_exit_needs_confirmation(player):
    player.key(pygame.K_ESCAPE)
    player.press("Остаться")
    assert player.engine.running and player.engine.view.modal is None
    player.press("Выход")
    player.press("Выйти")
    assert not player.engine.running


def test_animations_off_freezes_menu(player):
    player.engine.settings.animations = False
    player.frames()
    before = pygame.image.tobytes(player.engine.display.surface, "RGB")
    player.frames(20)
    assert pygame.image.tobytes(player.engine.display.surface, "RGB") == before
    player.engine.settings.animations = True
    player.frames(20)
    assert pygame.image.tobytes(player.engine.display.surface, "RGB") != before


def test_dev_overlay(player):
    import dev_tools

    dev_tools.install(player.engine)
    overlay = player.engine.overlay
    player.key(pygame.K_F1)
    assert overlay.visible
    player.click((overlay.rect.right - 60, overlay.rect.y + 202))
    assert overlay.god_mode.enabled
    player.click((overlay.rect.right - 60, overlay.rect.y + 274))
    assert overlay.show_grid
    player.press("Настройки")  # панель не мешает игре
    assert player.screen == "SettingsView"


@pytest.mark.skipif(sys.platform == "win32", reason="процесс закрывается сигналом POSIX")
@pytest.mark.parametrize("program", ["main.py --dev", "card_editor.py", "battle_sandbox.py"])
def test_real_process_and_second_copy(tmp_path, program):
    env = {**os.environ, "HCD_HOME": str(tmp_path), "PYTHONDONTWRITEBYTECODE": "1"}
    script, *keys = program.split()
    command = [sys.executable, str(ROOT / script), *keys]
    first = subprocess.Popen(command, cwd=tmp_path, env=env, stderr=subprocess.PIPE, text=True)
    try:
        deadline = time.monotonic() + 15
        while not list(tmp_path.rglob("*.lock")) and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(1)
        assert first.poll() is None, first.stderr.read()
        second = subprocess.run(command, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=20)
        assert second.returncode == 1 and "уже запущена" in second.stderr
    finally:
        first.send_signal(signal.SIGTERM)
        errors = first.communicate(timeout=10)[1]
    assert "Traceback" not in errors
    assert next(tmp_path.rglob("log.txt")).exists()


def test_sandbox_with_wrong_folder_explains_itself(tmp_path):
    env = {**os.environ, "HCD_HOME": str(tmp_path / "home")}
    command = [sys.executable, "-B", str(ROOT / "battle_sandbox.py"), "--data", str(tmp_path)]
    result = subprocess.run(command, env=env, capture_output=True, encoding="utf-8", timeout=20)
    assert result.returncode == 1
    assert "не хватает" in result.stderr and "Traceback" not in result.stderr


def test_broken_settings_file_does_not_stop_launch(tmp_path):
    from engine.app import Engine
    from engine.storage import StorageManager

    (tmp_path / "settings.json").write_text(json.dumps({"version": 1, "data": {"fps_limit": None}}), encoding="utf-8")
    assert Engine(StorageManager(tmp_path)).settings == GameSettings()
