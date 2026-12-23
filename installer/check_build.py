"""Проверяет готовый архив на Windows: распаковывает, запускает обе программы и создаёт карту.

    python installer/check_build.py [папка для снимков экрана]

Окна управляются сообщениями Windows, как от настоящей клавиатуры.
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

from config import GAME_TITLE

WM_CLOSE, WM_KEYDOWN, WM_KEYUP, WM_CHAR = 0x0010, 0x0100, 0x0101, 0x0102
CONTROL = (0x11, 0x1D)  # виртуальный код и скан-код
KEY_N, KEY_S = (0x4E, 0x31), (0x53, 0x1F)
TIMEOUT = 40

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.FindWindowW.argtypes, user32.FindWindowW.restype = (wintypes.LPCWSTR, wintypes.LPCWSTR), wintypes.HWND
user32.PostMessageW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))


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

    def post(self, message: int, word: int, extra: int) -> None:
        assert user32.PostMessageW(self.window, message, word, extra)
        time.sleep(0.05)

    def key(self, key: tuple[int, int], *, up: bool = False) -> None:
        code, scan = key
        self.post(WM_KEYUP if up else WM_KEYDOWN, code, 1 | scan << 16 | (0xC0000000 if up else 0))

    def ctrl(self, key: tuple[int, int]) -> None:
        self.key(CONTROL)
        self.key(key)
        self.key(key, up=True)
        self.key(CONTROL, up=True)

    def type(self, text: str) -> None:
        for letter in text:
            self.post(WM_CHAR, ord(letter), 1)

    def screenshot(self, path: Path) -> None:
        rect = wintypes.RECT()
        user32.GetWindowRect(self.window, ctypes.byref(rect))
        image = ImageGrab.grab((max(0, rect.left), max(0, rect.top), rect.right, rect.bottom))
        image.save(path)
        assert len(image.convert("RGB").resize((160, 90)).getcolors(160 * 90)) > 200, "окно пустое"

    def close(self) -> None:
        self.post(WM_CLOSE, 0, 0)
        code = self.process.wait(TIMEOUT)
        log = next(self.log.rglob("log.txt")).read_text(encoding="utf-8")
        print(log)
        assert code == 0 and "ERROR" not in log, f"код выхода {code}"


def main() -> None:
    shots = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()).resolve()
    shots.mkdir(parents=True, exist_ok=True)
    (archive,) = (ROOT / "builds").glob("*-windows.zip")
    folder = Path(tempfile.mkdtemp(prefix="проверка сборки "))  # русские буквы и пробел в пути — обычное дело
    with zipfile.ZipFile(archive) as file:
        file.extractall(folder)
    folder /= "HeroesCardsAndDecks"

    game = Program(folder / "HeroesCardsAndDecks.exe", GAME_TITLE, Path(tempfile.mkdtemp()))
    game.screenshot(shots / "game.png")
    game.close()

    editor = Program(folder / "CardEditor.exe", "Редактор карт - Heroes Cards and Decks", Path(tempfile.mkdtemp()))
    editor.ctrl(KEY_N)
    editor.type("Проверка сборки")
    time.sleep(0.5)
    editor.screenshot(shots / "editor.png")
    editor.ctrl(KEY_S)
    time.sleep(1)
    editor.close()
    card = json.loads((folder / "data" / "cards" / "unassigned" / "proverka_sborki.json").read_text(encoding="utf-8"))
    assert card["name"] == "Проверка сборки"
    print("Архив проверен: обе программы открываются, карта создаётся и сохраняется")


if __name__ == "__main__":
    main()
