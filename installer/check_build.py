"""Проверяет готовый архив на Windows: распаковывает, запускает все программы, начинает поход и создаёт карту.

    python installer/check_build.py [папка для снимков экрана]

Нажатия идут через SendInput, как от настоящей клавиатуры, поэтому во время проверки
компьютер трогать нельзя.
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from ctypes import wintypes
from pathlib import Path

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config import GAME_TITLE, GAME_VERSION

WM_CLOSE = 0x0010
KEYBOARD, KEY_UP, UNICODE, SCANCODE = 1, 0x0002, 0x0004, 0x0008  # тип ввода и флаги SendInput
CONTROL, KEY_N, KEY_S, TAB, ENTER = 0x1D, 0x31, 0x1F, 0x0F, 0x1C  # скан-коды: от раскладки не зависят
TIMEOUT = 40


class KeyInput(ctypes.Structure):
    _fields_ = (
        ("code", wintypes.WORD),
        ("scan", wintypes.WORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("extra", ctypes.c_size_t),
    )


class _AnyInput(ctypes.Union):
    _fields_ = (("key", KeyInput), ("size", ctypes.c_byte * 32))  # самый большой вариант — мышь


class Input(ctypes.Structure):
    _fields_ = (("kind", wintypes.DWORD), ("data", _AnyInput))


user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.FindWindowW.argtypes, user32.FindWindowW.restype = (wintypes.LPCWSTR, wintypes.LPCWSTR), wintypes.HWND
user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int)


def send_key(scan: int, flags: int) -> None:
    event = Input(KEYBOARD, _AnyInput(key=KeyInput(0, scan, flags, 0, 0)))
    assert user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(Input)) == 1, "Windows не приняла нажатие"
    time.sleep(0.05)


class Program:
    """Запущенный exe и его окно."""

    def __init__(self, exe: Path, title: str, home: Path):
        self.log = home
        self.process = subprocess.Popen([str(exe)], cwd=home, env={**os.environ, "HCD_HOME": str(home)})
        self.window = self._wait_window(title)
        time.sleep(3)
        assert self.process.poll() is None, f"{exe.name} закрылся сам с кодом {self.process.returncode}"

    def _wait_window(self, title: str) -> int:
        deadline = time.monotonic() + TIMEOUT
        while time.monotonic() < deadline:
            window = user32.FindWindowW(None, title)
            if window:
                return window
            assert self.process.poll() is None, f"процесс завершился с кодом {self.process.returncode} и не открыл окно"
            time.sleep(0.2)
        raise AssertionError(f"окно «{title}» не появилось")

    def activate(self) -> None:
        user32.SetForegroundWindow(self.window)
        time.sleep(0.5)
        assert user32.GetForegroundWindow() == self.window, "окно не удалось сделать активным"

    @staticmethod
    def ctrl(key: int) -> None:
        for scan, flags in ((CONTROL, 0), (key, 0), (key, KEY_UP), (CONTROL, KEY_UP)):
            send_key(scan, SCANCODE | flags)

    @staticmethod
    def press(*keys: int) -> None:
        for key in keys:
            send_key(key, SCANCODE)
            send_key(key, SCANCODE | KEY_UP)

    @staticmethod
    def type(text: str) -> None:
        for letter in text:
            send_key(ord(letter), UNICODE)
            send_key(ord(letter), UNICODE | KEY_UP)

    def screenshot(self, path: Path) -> None:
        rect = wintypes.RECT()
        user32.GetWindowRect(self.window, ctypes.byref(rect))
        image = ImageGrab.grab((max(0, rect.left), max(0, rect.top), rect.right, rect.bottom))
        image.save(path)
        assert len(image.convert("RGB").resize((160, 90)).getcolors(160 * 90)) > 200, "окно пустое"

    def close(self) -> None:
        assert user32.PostMessageW(self.window, WM_CLOSE, 0, 0)
        code = self.process.wait(TIMEOUT)
        log = next(self.log.rglob("log.txt")).read_text(encoding="utf-8")
        print(log)
        assert code == 0 and "ERROR" not in log, f"код выхода {code}"


def main() -> None:
    shots = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()).resolve()
    shots.mkdir(parents=True, exist_ok=True)
    (archive,) = (ROOT / "builds").glob(f"*-{GAME_VERSION.split()[0]}-windows.zip")
    folder = Path(tempfile.mkdtemp(prefix="проверка сборки "))  # русские буквы и пробел в пути — обычное дело
    with zipfile.ZipFile(archive) as file:
        file.extractall(folder)
    folder /= "HeroesCardsAndDecks"

    game = Program(folder / "HeroesCardsAndDecks.exe", GAME_TITLE, Path(tempfile.mkdtemp()))
    game.screenshot(shots / "game.png")
    game.activate()
    game.press(TAB, ENTER)  # «Поход»
    time.sleep(2)
    game.screenshot(shots / "heroes.png")
    game.press(*[TAB] * 5, ENTER)  # мимо четырёх героев на «В поход»
    time.sleep(4)
    game.screenshot(shots / "battle.png")
    run = json.loads(next(game.log.rglob("arcade_run.json")).read_text(encoding="utf-8"))
    print("Поход начат:", str(run)[:200])
    game.close()

    editor = Program(folder / "CardEditor.exe", "Редактор карт - Heroes Cards and Decks", Path(tempfile.mkdtemp()))
    editor.activate()
    editor.ctrl(KEY_N)
    editor.type("Проверка сборки")
    time.sleep(0.5)
    editor.screenshot(shots / "editor.png")
    editor.ctrl(KEY_S)
    time.sleep(1)
    editor.close()
    card = json.loads((folder / "data" / "cards" / "unassigned" / "proverka_sborki.json").read_text(encoding="utf-8"))
    assert card["name"] == "Проверка сборки"

    sandbox = Program(folder / "BattleSandbox.exe", "Полигон - Heroes Cards and Decks", Path(tempfile.mkdtemp()))
    sandbox.screenshot(shots / "sandbox.png")
    sandbox.close()
    print("Архив проверен: все программы открываются, поход начинается, карта создаётся и сохраняется")


if __name__ == "__main__":
    main()
